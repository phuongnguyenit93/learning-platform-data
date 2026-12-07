# Khai báo phụ thuộc Maven hoặc Gradle và cố định phiên bản

> **Chương:** Java Client  
> **Phạm vi:** Chọn đúng Java client theo thế hệ InfluxDB, khai báo artifact trong Maven hoặc Gradle, cố định phiên bản trực tiếp và kiểm soát dependency graph để build có thể tái lập. Bài tập trung vào tọa độ Maven, yêu cầu JDK, version property/catalog, dependency locking, kiểm tra xung đột và các lưu ý khi đóng gói ứng dụng.
>
> **Kết quả cần đạt:** Phân biệt được ba Java client cho InfluxDB 1.x, 2.x và 3.x; không nhầm tên artifact giữa các thế hệ; chọn được phiên bản phù hợp với JDK; khai báo dependency bằng Maven hoặc Gradle; và kiểm tra được phiên bản thực tế mà ứng dụng đưa vào classpath.

## 1. Bắt đầu từ phiên bản InfluxDB, không bắt đầu từ tên thư viện

InfluxData phát hành các Java client khác nhau cho từng thế hệ API. Tên artifact gần giống nhau nhưng package, giao thức và khả năng tương thích khác nhau.

| Máy chủ mục tiêu | Artifact Maven | Phiên bản ổn định được đối chiếu | JDK tối thiểu theo tài liệu client | Phạm vi chính |
| --- | --- | ---: | ---: | --- |
| InfluxDB 3 | **com.influxdb:influxdb3-java** | **1.11.0** | Java 17 | Client v3, ghi dữ liệu và truy vấn SQL/InfluxQL qua Flight SQL |
| InfluxDB 2.x | **com.influxdb:influxdb-client-java** | **8.0.0** | Java 17 | Query Flux/InfluxQL, write, bucket và API quản trị của v2 |
| InfluxDB 1.x | **org.influxdb:influxdb-java** | **2.25** | Java 8 | REST API và InfluxQL; cũng có thể dùng với API tương thích v1 của InfluxDB 2 |

Các phiên bản trên là các bản phát hành ổn định được tài liệu và Maven Central ghi nhận tại ngày 2026-12-07. Phiên bản client là số phiên bản riêng của thư viện, không phải phiên bản server. Ví dụ, client InfluxDB 3 hiện có version 1.11.0; không cần đổi thành 3.x chỉ vì server là InfluxDB 3.

### 1.1. InfluxDB 3: dùng influxdb3-java

Artifact:

~~~text
com.influxdb:influxdb3-java:1.11.0
~~~

Client v3 dùng package **com.influxdb.v3.client**. Nó hỗ trợ ghi dữ liệu và truy vấn SQL/InfluxQL; truy vấn sử dụng Apache Arrow Flight với gRPC. Không nhầm artifact này với **influxdb-client-java**, vốn là client chính cho InfluxDB 2.x.

Tài liệu hiện hành công bố 1.11.0 là phiên bản mới nhất của client v3 tại ngày 2026-08-27. README của dự án nêu yêu cầu Java 17 và tương thích đến hết Java 25.

### 1.2. InfluxDB 2.x: dùng influxdb-client-java

Artifact:

~~~text
com.influxdb:influxdb-client-java:8.0.0
~~~

Client này dành cho InfluxDB 2.x. Nó cung cấp API ghi, truy vấn Flux/InfluxQL và một số API quản trị như bucket, organization và authorization.

Bản 8.0.0 được phát hành ngày 2026-04-23. Từ dòng client 7.x trở lên, dự án yêu cầu Java 17+. Nếu ứng dụng vẫn chạy JDK cũ hơn, repository hướng dẫn dùng dòng 6.x tương thích; không ép dòng 8.x vào runtime Java 8 hoặc 11.

Lưu ý riêng cho module Spring: bản 8.0.0 của artifact tích hợp Spring nhắm tới Spring Boot 4.x. Ứng dụng chỉ dùng client Java lõi không tự động phải nâng Spring Boot chỉ vì thêm influxdb-client-java; yêu cầu Boot 4 áp dụng cho module Spring integration tương ứng.

### 1.3. InfluxDB 1.x: dùng influxdb-java

Artifact:

~~~text
org.influxdb:influxdb-java:2.25
~~~

Đây là client đời cũ cho REST API của InfluxDB 1.x, dùng InfluxQL, hỗ trợ ghi đồng bộ/bất đồng bộ và batch. Repository cũng mô tả khả năng dùng với InfluxDB 2.x qua API tương thích v1.

Nếu ứng dụng cần đầy đủ tính năng đặc thù của InfluxDB 2.x như Flux và quản lý bucket, hãy dùng influxdb-client-java. influxdb-java không phải client thay thế đầy đủ cho API v2.

README của dự án ghi yêu cầu Java 1.8+. Phiên bản 2.25 có mặt trên Maven Central và là bản phát hành ổn định mới nhất được đối chiếu cho artifact này.

---

## 2. Đọc tọa độ Maven đúng cách

Một tọa độ dependency Maven có ba thành phần bắt buộc:

~~~text
groupId:artifactId:version
~~~

Ví dụ:

~~~text
com.influxdb:influxdb3-java:1.11.0
~~~

| Thành phần | Giá trị | Ý nghĩa |
| --- | --- | --- |
| groupId | com.influxdb | Nhóm phát hành |
| artifactId | influxdb3-java | Module client cụ thể |
| version | 1.11.0 | Bản phát hành cần dùng |

Chỉ đúng groupId nhưng sai artifactId vẫn có thể kéo nhầm client. Ví dụ hai artifact sau không tương đương:

~~~text
com.influxdb:influxdb3-java:1.11.0
com.influxdb:influxdb-client-java:8.0.0
~~~

Artifact thứ nhất nhắm InfluxDB 3; artifact thứ hai nhắm InfluxDB 2.x. Chọn theo API của server và ngôn ngữ truy vấn mà ứng dụng thực sự sử dụng.

### 2.1. Không dùng tên artifact phỏng đoán

Các tên thường bị nhầm:

| Tên | Dùng cho |
| --- | --- |
| influxdb3-java | Client InfluxDB 3 |
| influxdb-client-java | Client InfluxDB 2.x |
| influxdb-java | Client InfluxDB 1.x và API tương thích v1 |
| influxdb-client-flux | Module Flux riêng trong hệ client v2 |
| influxdb-client-reactive | Client reactive trong hệ client v2 |

Không thêm nhiều artifact chỉ vì chúng đều có chữ InfluxDB. Chỉ thêm module mà mã nguồn thực sự import và sử dụng.

### 2.2. Chọn đúng module khi ứng dụng dùng nhiều API

Nếu ứng dụng chỉ ghi và truy vấn InfluxDB 3, dependency trực tiếp thường là influxdb3-java.

Nếu ứng dụng InfluxDB 2 dùng client Java đồng bộ, dependency chính là influxdb-client-java. Chỉ thêm module reactive, Kotlin, Scala hoặc Flux DSL khi code sử dụng API tương ứng.

Nếu đang di chuyển từ InfluxDB 1.x lên 3.x, không nên thay version của cùng một artifact rồi kỳ vọng package và API tự tương thích. Hai client có package và mô hình API khác nhau; hãy thay dependency cùng phần code adapter, sau đó kiểm tra build.

---

## 3. Khai báo dependency trong Maven

### 3.1. Khai báo trực tiếp trong pom.xml

Ví dụ cho ứng dụng Java kết nối InfluxDB 3:

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <influxdb3-java.version>1.11.0</influxdb3-java.version>
  </properties>

  <dependencies>
    <dependency>
      <groupId>com.influxdb</groupId>
      <artifactId>influxdb3-java</artifactId>
      <version>${influxdb3-java.version}</version>
    </dependency>
  </dependencies>
</project>
~~~

Đặt version trong property giúp nâng cấp ở một nơi. maven.compiler.release xác định API Java mà mã nguồn được phép sử dụng; nó không tự cài JDK và không thay thế việc chọn JDK phù hợp khi chạy ứng dụng.

### 3.2. Khai báo client InfluxDB 2.x

Nếu server là InfluxDB 2.x, thay tọa độ bằng artifact v2:

~~~xml
<properties>
  <maven.compiler.release>17</maven.compiler.release>
  <influxdb-client-java.version>8.0.0</influxdb-client-java.version>
</properties>

<dependencies>
  <dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>${influxdb-client-java.version}</version>
  </dependency>
</dependencies>
~~~

Không giữ đồng thời cả client v2 và v3 nếu module không có nhu cầu gọi cả hai thế hệ API.

### 3.3. Khai báo client InfluxDB 1.x

Với InfluxDB 1.x hoặc API tương thích v1:

~~~xml
<properties>
  <maven.compiler.release>8</maven.compiler.release>
  <influxdb-java.version>2.25</influxdb-java.version>
</properties>

<dependencies>
  <dependency>
    <groupId>org.influxdb</groupId>
    <artifactId>influxdb-java</artifactId>
    <version>${influxdb-java.version}</version>
  </dependency>
</dependencies>
~~~

Ví dụ này minh họa một ứng dụng cần giữ tương thích Java 8. Nếu dự án thực tế đã dùng JDK mới hơn, vẫn có thể đặt release phù hợp với baseline Java của sản phẩm; không hạ release chỉ vì client đời cũ hỗ trợ Java 8.

### 3.4. Dùng dependencyManagement trong dự án nhiều module

Với Maven multi-module, nên quản lý version ở parent POM để các module con dùng cùng một bản:

~~~xml
<properties>
  <maven.compiler.release>17</maven.compiler.release>
  <influxdb3-java.version>1.11.0</influxdb3-java.version>
</properties>

<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.influxdb</groupId>
      <artifactId>influxdb3-java</artifactId>
      <version>${influxdb3-java.version}</version>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

Module con chỉ cần khai báo:

~~~xml
<dependencies>
  <dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb3-java</artifactId>
  </dependency>
</dependencies>
~~~

Khi cần nâng cấp, thay property tại parent POM. Không đặt các version khác nhau rải rác ở từng module nếu chúng cùng dùng một client.

### 3.5. Phân biệt dependency trực tiếp và dependency bắc cầu

Dependency trực tiếp là artifact được khai báo trong POM của ứng dụng. Dependency bắc cầu là thư viện mà client kéo theo để hoạt động.

Client v3 sử dụng Apache Arrow Flight và gRPC cho truy vấn, do đó dependency graph có các thư viện như Arrow, gRPC và Netty. Client v2 có nhóm thư viện HTTP, JSON và các thành phần hỗ trợ tương ứng.

Không tự thêm một version Arrow, gRPC, Netty hoặc OkHttp chỉ vì thấy nó trong dependency tree. Override thư viện nền có thể gây lỗi binary compatibility dù Maven vẫn build thành công. Chỉ override khi đã kiểm tra ma trận tương thích của client và chạy test tích hợp.

---

## 4. Khai báo dependency trong Gradle

Gradle hỗ trợ Groovy DSL và Kotlin DSL. Tọa độ thư viện giống Maven; cách viết khác nhau tùy DSL.

### 4.1. Khai báo trực tiếp trong build.gradle

Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'com.influxdb:influxdb3-java:1.11.0'
}
~~~

Kotlin DSL trong build.gradle.kts:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation("com.influxdb:influxdb3-java:1.11.0")
}
~~~

Java toolchain giúp Gradle chọn JDK biên dịch theo yêu cầu dự án. Nó không tự đảm bảo máy triển khai production đang chạy đúng runtime; cần kiểm tra JRE/JDK thực tế ở môi trường chạy.

### 4.2. Dùng Gradle Version Catalog

Khi dự án có nhiều module, khai báo version ở file gradle/libs.versions.toml.

~~~toml
[versions]
influxdb3 = "1.11.0"

[libraries]
influxdb3-java = { module = "com.influxdb:influxdb3-java", version.ref = "influxdb3" }
~~~

Sau đó dùng trong build.gradle.kts:

~~~kotlin
dependencies {
    implementation(libs.influxdb3.java)
}
~~~

Hoặc Groovy DSL:

~~~groovy
dependencies {
    implementation libs.influxdb3.java
}
~~~

Version Catalog tập trung tên và version dependency để các module dùng cùng một tọa độ. Nó giúp quản lý version trực tiếp nhưng chưa tự khóa toàn bộ dependency bắc cầu.

### 4.3. Thay artifact theo thế hệ server

Nếu dự án kết nối InfluxDB 2.x, version catalog có thể khai báo:

~~~toml
[versions]
influxdb2 = "8.0.0"

[libraries]
influxdb-client-java = { module = "com.influxdb:influxdb-client-java", version.ref = "influxdb2" }
~~~

Nếu dự án cũ cần InfluxDB 1.x:

~~~toml
[versions]
influxdb1 = "2.25"

[libraries]
influxdb-java = { module = "org.influxdb:influxdb-java", version.ref = "influxdb1" }
~~~

Trong một module, chỉ khai báo những client thực sự cần. Nếu hệ thống đang chạy song song hai thế hệ server trong giai đoạn migration, nên cô lập integration vào module riêng để dễ kiểm soát package và dependency bắc cầu.

---

## 5. Cố định version để build có thể tái lập

### 5.1. Dùng phiên bản phát hành cụ thể

Một dependency pin tốt sử dụng số version cụ thể, ví dụ:

~~~text
com.influxdb:influxdb3-java:1.11.0
~~~

Tránh các dạng phụ thuộc động:

~~~text
com.influxdb:influxdb3-java:+
com.influxdb:influxdb3-java:latest.release
com.influxdb:influxdb3-java:1.+
com.influxdb:influxdb3-java:[1.10,2.0)
~~~

Các biểu thức động có thể resolve ra version khác ở lần build sau mà không có thay đổi trong repository. Build CI hôm nay và build production ngày mai vì thế có thể dùng hai bộ thư viện khác nhau.

Không dùng SNAPSHOT cho dependency production nếu không có quy trình quản lý snapshot riêng. Snapshot có thể thay đổi nội dung dù chuỗi version vẫn giống nhau.

### 5.2. Maven: quản lý version tập trung

Các thực hành nên áp dụng:

- Dùng property hoặc dependencyManagement cho version client.
- Quản lý version plugin Maven trong parent POM hoặc pluginManagement.
- Không bỏ version của plugin với hy vọng Maven tự chọn bản phù hợp.
- Không ghi đè dependency bắc cầu bằng version tùy ý.
- Dùng Maven Enforcer với quy tắc dependency convergence để phát hiện nhiều version xung đột.
- Kiểm tra effective POM và dependency tree trong CI.

Lệnh xem cây dependency:

~~~bash
mvn dependency:tree
~~~

Lọc các artifact liên quan đến InfluxDB:

~~~bash
mvn dependency:tree -Dincludes=com.influxdb,org.influxdb
~~~

Xem POM hiệu lực sau khi hợp nhất parent, profile và dependency management:

~~~bash
mvn help:effective-pom
~~~

Maven không tạo một lockfile mặc định tương đương Gradle dependency lock trong mỗi dự án. Vì vậy, hãy pin dependency trực tiếp, quản lý plugin, kiểm tra cây dependency và dùng repository nội bộ hoặc quy trình artifact promotion nếu tổ chức cần build tái lập chặt chẽ.

### 5.3. Gradle: bật dependency locking

Gradle dependency locking ghi lại version thực tế đã được resolve cho các configuration.

Trong build.gradle:

~~~groovy
dependencyLocking {
    lockAllConfigurations()
}
~~~

Trong build.gradle.kts:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Resolve và ghi lock state:

~~~bash
./gradlew build --write-locks
~~~

Gradle tạo lockfile cho dự án. Hãy commit lockfile cùng thay đổi dependency để các lần build tiếp theo dùng cùng dependency graph.

Khi cố ý nâng cấp, cập nhật version trong catalog, chạy lại build với --write-locks, xem diff của lockfile và chạy test trước khi commit.

### 5.4. Dependency verification

Gradle có thể xác minh checksum hoặc chữ ký artifact bằng dependency verification metadata. Tính năng này bổ sung cho version locking:

- Version locking xác định version nào được resolve.
- Dependency verification xác định nội dung artifact có khớp checksum/chữ ký đã tin cậy hay không.

Khi bật verification, review thay đổi checksum như review source code. Không tự động chấp nhận checksum mới nếu chưa xác minh nguồn artifact.

### 5.5. Version pin không đồng nghĩa khóa mọi thứ

Một khai báo:

~~~text
com.influxdb:influxdb3-java:1.11.0
~~~

chỉ cố định version trực tiếp của client. Dependency graph còn có thư viện bắc cầu và plugin build.

Để build có thể tái lập, cần kết hợp:
- Version client cụ thể.
- Version JDK/toolchain.
- Version Maven hoặc Gradle wrapper.
- Version build plugins.
- Lock hoặc kiểm tra dependency graph.
- Kiểm tra checksum khi yêu cầu bảo đảm nguồn artifact.

---

## 6. Chọn JDK và cấu hình runtime theo client

Không nên chọn client trước rồi mới phát hiện runtime production không đáp ứng JDK tối thiểu.

| Client | Baseline JDK | Điểm cần lưu ý |
| --- | --- | --- |
| InfluxDB 3 Java client 1.11.0 | Java 17 đến Java 25 theo README hiện hành | Cần mở một số JDK internals cho Apache Arrow; Java 25 cần thêm cờ unsafe-memory-access |
| InfluxDB 2 Java client 8.0.0 | Java 17+ | Nếu dùng Spring integration của dòng 8, cần Spring Boot 4.x |
| InfluxDB 1 Java client 2.25 | Java 8+ | Phù hợp API v1/InfluxQL; không có đầy đủ tính năng client v2 |

### 6.1. Cấu hình JVM cho client InfluxDB 3

Client v3 sử dụng Apache Arrow Flight. README hiện hành yêu cầu mở package Java NIO cho các lớp Arrow.

Ví dụ chạy ứng dụng:

~~~bash
java \
  --add-opens=java.base/java.nio=ALL-UNNAMED \
  -jar target/application.jar
~~~

Với JDK 25, README còn yêu cầu:

~~~bash
java \
  --add-opens=java.base/java.nio=ALL-UNNAMED \
  --sun-misc-unsafe-memory-access=allow \
  -jar target/application.jar
~~~

Tài liệu client hiện công bố khả năng tương thích đến hết Java 25. Không suy ra rằng thêm cờ JVM sẽ làm client tương thích với JDK mới hơn phạm vi đã công bố.

Đưa JVM arguments vào cấu hình chạy của container, service hoặc application launcher. Không nhầm JVM arguments với compiler arguments trong Maven/Gradle.

### 6.2. Đóng gói executable JAR với Arrow Flight

Client v3 dùng gRPC và Apache Arrow Flight. Khi tạo một fat JAR bằng Maven Shade Plugin, phải gộp các file service provider trong META-INF/services; nếu transformer ghi đè thay vì hợp nhất, ứng dụng có thể chạy trong IDE nhưng lỗi khi chạy bằng java -jar.

Cấu hình transformer cần có trong Maven Shade Plugin:

~~~xml
<transformer implementation=
  "org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
~~~

Đặt cấu hình này trong plugin declaration có version được pin ở parent POM hoặc pluginManagement. Sau khi đóng gói, kiểm thử chính executable JAR trong môi trường tương tự production, không chỉ chạy test qua Maven classpath.

---

## 7. Kiểm tra dependency sau khi khai báo

Một build thành công chưa chứng minh ứng dụng đang dùng đúng client. Hãy kiểm tra tọa độ và runtime classpath.

### 7.1. Kiểm tra Maven

Xem dependency trực tiếp và bắc cầu:

~~~bash
mvn dependency:tree -Dincludes=com.influxdb,org.influxdb
~~~

Kiểm tra:
- Chỉ có artifact phù hợp thế hệ server.
- Không có version cũ bị kéo vào từ module khác.
- Không có nhiều version của thư viện nền quan trọng.
- Scope là compile/runtime đúng mục đích; không đặt client runtime thành provided nếu ứng dụng cần tự đóng gói nó.

### 7.2. Kiểm tra Gradle

Xem dependency tree:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Xem lý do một dependency được chọn:

~~~bash
./gradlew dependencyInsight \
  --dependency influxdb3-java \
  --configuration runtimeClasspath
~~~

Nếu có xung đột version, đọc lý do Gradle chọn version hiện tại thay vì ép version bằng resolution strategy ngay lập tức.

### 7.3. Kiểm tra Java runtime

Trong CI và production, ghi nhận:

~~~bash
java -version
~~~

Đối chiếu:
- JDK build.
- JDK test.
- JRE/JDK chạy container.
- Java toolchain mà Gradle/Maven sử dụng.

Một dự án biên dịch với JDK 21 nhưng triển khai trên Java 11 vẫn có thể thất bại dù dependency đã được pin chính xác.

### 7.4. Smoke test kết nối

Sau khi build:
1. Khởi tạo client với endpoint và token lấy từ secret/environment.
2. Gửi một point thử vào database test.
3. Truy vấn lại bằng ngôn ngữ mà client hỗ trợ.
4. Đóng client đúng lifecycle.
5. Xác nhận không có lỗi class loading, gRPC/Arrow hoặc TLS.

Không đặt token thật trong POM, build.gradle, version catalog hoặc source control. Dependency declaration chỉ mô tả thư viện; credential thuộc cấu hình runtime.

---

## 8. Nâng cấp client có kiểm soát

Không nên nâng version client chỉ vì Maven Central có bản mới. Một lần nâng cấp cần được xem như thay đổi dependency có kiểm soát.

### Bước 1 — Ghi nhận trạng thái hiện tại

Lưu lại:
- InfluxDB server version và loại API đang dùng.
- Java client artifact và version.
- JDK build/runtime.
- Dependency tree hoặc Gradle lockfile.
- Phiên bản Spring Boot nếu dùng Spring integration.

### Bước 2 — Đọc release notes và compatibility

Kiểm tra:
- Java baseline có tăng không.
- Package hoặc method có thay đổi không.
- Transitive dependency như Arrow, gRPC, Netty, OkHttp có nâng major không.
- Spring integration có yêu cầu Spring Boot mới không.
- Server API và query language có còn tương thích không.

### Bước 3 — Thay một version có chủ đích

Cập nhật property trong POM hoặc version catalog. Không đồng thời đổi server, JDK, client và hàng loạt dependency nền nếu không cần thiết; khi có lỗi sẽ khó xác định nguyên nhân.

### Bước 4 — Cập nhật lock state và kiểm tra diff

Với Gradle, cập nhật lockfile. Với Maven, lưu dependency tree trước/sau và kiểm tra các version bắc cầu đã thay đổi.

### Bước 5 — Build và kiểm thử

Chạy:
- Compile và unit tests.
- Integration test với server đúng thế hệ.
- Write/query smoke test.
- Test đóng gói executable JAR nếu có.
- Kiểm tra startup bằng đúng JDK production.

### Bước 6 — Ghi lại quyết định

Ghi lý do nâng cấp, artifact/version cũ và mới, JDK yêu cầu, thay đổi transitive và kết quả kiểm thử. Việc này giúp nhóm khác hiểu vì sao version được pin và cách tái hiện build.

---

## 9. Các lỗi dependency thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Không resolve được artifact | Sai groupId/artifactId hoặc version không có trên repository | Đối chiếu tọa độ với Maven Central và tài liệu client |
| Build báo class không tồn tại | Import package của client thế hệ khác | Kiểm tra artifact và package tương ứng v1/v2/v3 |
| Unsupported class version | JDK runtime thấp hơn JDK baseline của client | Nâng runtime hoặc chọn dòng client tương thích |
| NoSuchMethodError hoặc ClassNotFoundException | Dependency bắc cầu xung đột hoặc bị loại khỏi fat JAR | Kiểm tra dependency tree, exclusions và packaging |
| Client v3 lỗi Arrow/Flight khi chạy | Thiếu JVM add-opens hoặc service provider bị ghi đè | Bổ sung JVM flag và merge META-INF/services |
| Gradle build hôm nay khác hôm qua | Dùng version động hoặc chưa bật dependency locking | Pin version và commit lockfile |
| Maven resolve ra version ngoài dự kiến | Parent POM, profile hoặc dependencyManagement thay version | Xem effective POM và dependency tree |
| Client v2 không tương thích JDK cũ | Dùng client 8.x với JDK dưới 17 | Dùng dòng 6.x tương thích nếu phải giữ JDK cũ, hoặc nâng JDK |
| Spring startup lỗi sau nâng client 2.x | Module Spring 8.x yêu cầu Spring Boot 4.x | Đồng bộ phiên bản Spring integration và Spring Boot |
| Ứng dụng kết nối được nhưng query lỗi | Chọn nhầm client/API hoặc ngôn ngữ truy vấn | Xác nhận server generation, endpoint và query language |

---

## 10. Bài thực hành: Pin client InfluxDB 3 cho ứng dụng Java

Giả sử một dịch vụ Java 17 ghi CPU metrics vào InfluxDB 3 Core. Nhóm muốn dùng Maven và có thể tái lập dependency graph trên CI.

### Bước 1 — Chọn artifact

Chọn:

~~~text
com.influxdb:influxdb3-java:1.11.0
~~~

Giải thích vì sao không chọn influxdb-client-java của InfluxDB 2.x hoặc influxdb-java của InfluxDB 1.x.

### Bước 2 — Khai báo trong parent POM

~~~xml
<properties>
  <maven.compiler.release>17</maven.compiler.release>
  <influxdb3-java.version>1.11.0</influxdb3-java.version>
</properties>

<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.influxdb</groupId>
      <artifactId>influxdb3-java</artifactId>
      <version>${influxdb3-java.version}</version>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

Module sử dụng client chỉ khai báo dependency không có version vì version đã được quản lý ở parent.

### Bước 3 — Kiểm tra runtime

Xác nhận CI và container dùng Java 17 hoặc runtime được client công bố tương thích. Chuẩn bị JVM flag cho Apache Arrow theo tài liệu client v3.

### Bước 4 — Kiểm tra dependency graph

~~~bash
mvn dependency:tree -Dincludes=com.influxdb,org.influxdb
~~~

Đọc các dependency liên quan Arrow, gRPC và Netty. Không override chúng nếu chưa có bằng chứng về xung đột và compatibility.

### Bước 5 — Kiểm tra executable JAR

Nếu dùng Maven Shade Plugin:
- Cố định version của plugin.
- Thêm ServicesResourceTransformer.
- Đóng gói.
- Chạy JAR bằng đúng JDK và JVM arguments.
- Xác nhận ứng dụng khởi động và gọi được query/write.

### Bước 6 — Ghi quyết định version

Lưu trong tài liệu kỹ thuật của dự án:
- Artifact: com.influxdb:influxdb3-java.
- Version: 1.11.0.
- Java baseline: 17.
- Server: InfluxDB 3 Core.
- Query: SQL hoặc InfluxQL.
- Các JVM arguments và cấu hình packaging cần thiết.

### Tiêu chí hoàn thành

- [ ] Chọn đúng artifact theo InfluxDB 1.x, 2.x hoặc 3.x.
- [ ] Đọc đúng groupId, artifactId và version.
- [ ] Biết JDK baseline của client được chọn.
- [ ] Khai báo được dependency trong Maven POM.
- [ ] Khai báo được dependency trong Gradle DSL hoặc Version Catalog.
- [ ] Dùng version cụ thể thay vì dynamic version hoặc SNAPSHOT.
- [ ] Biết quản lý dependency trực tiếp và bắc cầu.
- [ ] Biết bật Gradle dependency locking hoặc kiểm tra Maven dependency tree.
- [ ] Biết cấu hình JVM và packaging riêng của client v3.
- [ ] Kiểm tra được runtime classpath và smoke test kết nối.

---

## 11. Checklist production

### Chọn artifact

- [ ] Đã xác nhận server generation và API đang dùng.
- [ ] Artifact đúng: influxdb3-java, influxdb-client-java hoặc influxdb-java.
- [ ] Không nhầm version client với version server.
- [ ] Chỉ thêm module Java/Reactive/Flux cần thiết.

### Cố định version

- [ ] Version là release cụ thể.
- [ ] Không dùng +, latest.release, version range hoặc SNAPSHOT cho production.
- [ ] Maven dùng property/dependencyManagement.
- [ ] Gradle dùng Version Catalog hoặc khai báo tập trung.
- [ ] Build plugins và wrapper cũng được pin.
- [ ] Dependency graph được kiểm tra và lock/verify theo chính sách dự án.

### JDK và packaging

- [ ] JDK build và runtime đều đáp ứng yêu cầu client.
- [ ] Client v3 có JVM flags Arrow cần thiết.
- [ ] Nếu dùng JDK 25, có cờ unsafe-memory-access theo README.
- [ ] Executable JAR gộp service provider files đúng cách.
- [ ] Kiểm thử JAR đóng gói, không chỉ classpath của IDE.

### CI và vận hành

- [ ] Dependency tree không có client thế hệ sai.
- [ ] Không có xung đột transitive chưa được giải thích.
- [ ] Có smoke test write/query với server đúng thế hệ.
- [ ] Token và endpoint lấy từ secret/runtime config.
- [ ] Có quy trình nâng version và review lockfile/effective POM.

**Ghi nhớ:** Chọn Java client theo thế hệ API của InfluxDB trước khi khai báo dependency. Pin một version cụ thể giúp ổn định dependency trực tiếp; lock hoặc kiểm tra dependency graph giúp phát hiện thay đổi ở thư viện bắc cầu. Với client InfluxDB 3, phải kiểm tra thêm JDK, Arrow Flight và cách đóng gói executable JAR. Build chỉ được xem là sẵn sàng khi artifact, runtime và server đã được kiểm tra cùng nhau.

## Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/) — artifact v3, phiên bản, Maven/Gradle, API và Java package.
2. [InfluxDB 3 Java Client — README](https://github.com/InfluxCommunity/influxdb3-java) — Java 17–25, JVM flags, Maven/Gradle coordinates và executable JAR service transformer.
3. [InfluxDB 2 Java Client — README](https://github.com/influxdata/influxdb-client-java) — artifact v2, phiên bản 8.0.0, khả năng và yêu cầu Java 17+.
4. [InfluxDB 2 Java Client — Releases](https://github.com/influxdata/influxdb-client-java/releases) — lịch sử phát hành và thay đổi version.
5. [InfluxDB 1 Java Client — README](https://github.com/influxdata/influxdb-java) — artifact v1, API tương thích và Java 8+.
6. [Maven Central — influxdb3-java](https://central.sonatype.com/artifact/com.influxdb/influxdb3-java) — tọa độ và version được publish.
7. [Maven Central — influxdb-client-java](https://central.sonatype.com/artifact/com.influxdb/influxdb-client-java) — tọa độ và version v2 được publish.
8. [Maven Central — influxdb-java](https://central.sonatype.com/artifact/org.influxdb/influxdb-java) — tọa độ và version v1 được publish.
9. [Gradle User Manual — Dependency locking](https://docs.gradle.org/current/userguide/dependency_locking.html) — khóa version dependency đã resolve.
10. [Gradle User Manual — Version catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html) — quản lý version và alias tập trung.
11. [Maven Enforcer Plugin — Dependency convergence](https://maven.apache.org/enforcer/enforcer-rules/dependencyConvergence.html) — phát hiện dependency graph có version xung đột.
12. [Apache Arrow — Java installation](https://arrow.apache.org/docs/java/install.html) — yêu cầu truy cập JDK internals và cấu hình runtime.
