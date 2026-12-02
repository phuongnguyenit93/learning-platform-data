# Khai báo spring-data-keyvalue bằng Maven hoặc Gradle

Để sử dụng các API của Spring Data KeyValue trong ứng dụng Java, trước hết cần khai báo module `org.springframework.data:spring-data-keyvalue` trong cấu hình build. Maven và Gradle đều hỗ trợ khai báo dependency này trực tiếp. Điều cần quyết định trước khi thêm phiên bản là dự án đang dùng Spring Boot để quản lý dependency hay đang tự quản lý các phiên bản Spring Data.

Module `spring-data-keyvalue` cung cấp các thành phần nền tảng như `KeyValueTemplate`, `KeyValueOperations`, `KeyValueRepository` và các abstraction liên quan đến adapter. Dependency giúp mã nguồn biên dịch và chạy với các API đó; ứng dụng vẫn cần cấu hình loại kho lưu trữ, adapter và repository phù hợp với môi trường sử dụng.

## 1. Xác định cách quản lý phiên bản

Spring Data gồm nhiều module có quan hệ phiên bản với nhau. Các thư viện như Spring Data Commons và Spring Data KeyValue cần được dùng theo một bộ phiên bản tương thích. Tránh chọn phiên bản độc lập cho từng artifact vì có thể tạo ra xung đột ở runtime.

Có hai cách quản lý phổ biến:

- **Dự án dùng Spring Boot:** ưu tiên phiên bản do Spring Boot dependency management quản lý. Spring Boot BOM đã chọn một bộ phiên bản Spring Data tương thích với phiên bản Boot đó.
- **Dự án không dùng Spring Boot:** import Spring Data BOM (`org.springframework.data:spring-data-bom`) và khai báo phiên bản release train phù hợp với Spring Framework, Java và các thư viện còn lại của dự án.

Không sao chép một số phiên bản bất kỳ từ ví dụ trên mạng vào dự án. Hãy chọn phiên bản Spring Boot hoặc Spring Data release train theo ma trận tương thích của nền tảng đang dùng, sau đó để BOM quản lý các artifact trong cùng hệ sinh thái.

## 2. Khai báo bằng Maven

### Dự án Spring Boot đã quản lý dependency

Nếu dự án kế thừa `spring-boot-starter-parent`, hoặc đã import `spring-boot-dependencies` trong `dependencyManagement`, chỉ cần khai báo artifact mà không ghi phiên bản:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>
</dependencies>
~~~

Maven lấy phiên bản được quản lý từ cấu hình Spring Boot. Cách này giúp `spring-data-keyvalue` và các thư viện Spring Data liên quan dùng chung bộ phiên bản mà Boot đã kiểm thử tương thích.

Nếu dự án không kế thừa Spring Boot parent nhưng muốn dùng Spring Boot BOM, có thể import BOM trong `dependencyManagement`. Khi đó, phần khai báo dependency ở trên vẫn không cần trường `version`.

### Dự án Spring không dùng Spring Boot

Với dự án tự quản lý Spring Data, import Spring Data BOM trong `dependencyManagement`. Ví dụ dưới đây dùng property để người quản lý dự án điền release train đã chọn:

~~~xml
<properties>
    <spring-data-bom.version>YOUR_COMPATIBLE_SPRING_DATA_RELEASE_TRAIN</spring-data-bom.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-bom</artifactId>
            <version>${spring-data-bom.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>
</dependencies>
~~~

Thay `YOUR_COMPATIBLE_SPRING_DATA_RELEASE_TRAIN` bằng phiên bản release train phù hợp với nền tảng của dự án. Property chỉ được khai báo một lần; các module Spring Data được BOM quản lý sẽ dùng bộ phiên bản tương ứng.

Nếu dự án đã có BOM quản lý Spring Data, không cần import thêm một BOM khác chỉ để khai báo KeyValue. Trước khi thêm BOM mới, hãy kiểm tra dependency management hiện tại để tránh ghi đè phiên bản ngoài ý muốn.

## 3. Khai báo bằng Gradle

Gradle hỗ trợ khai báo dependency bằng DSL Groovy hoặc Kotlin. Trong cả hai trường hợp, cấu hình dùng `implementation` cho thư viện cần có trên compile classpath và runtime classpath của ứng dụng.

### Dự án Spring Boot

Có thể import Spring Boot BOM bằng Gradle platform rồi khai báo module KeyValue:

**Groovy DSL — build.gradle**

~~~groovy
dependencies {
    implementation platform("org.springframework.boot:spring-boot-dependencies:${springBootVersion}")
    implementation "org.springframework.data:spring-data-keyvalue"
}
~~~

**Kotlin DSL — build.gradle.kts**

~~~kotlin
dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:${springBootVersion}"))
    implementation("org.springframework.data:spring-data-keyvalue")
}
~~~

Trong ví dụ, `springBootVersion` là property do dự án định nghĩa, trỏ đến phiên bản Spring Boot đang sử dụng. Có thể khai báo property đó trong `gradle.properties`:

~~~properties
springBootVersion=YOUR_COMPATIBLE_SPRING_BOOT_VERSION
~~~

Nếu dự án đã dùng plugin quản lý dependency của Spring Boot hoặc đã import Boot BOM ở một nơi khác, không cần import platform lần thứ hai. Hãy giữ một nguồn quản lý phiên bản nhất quán.

### Dự án không dùng Spring Boot

Với dự án dùng Spring Framework và Spring Data trực tiếp, import Spring Data BOM bằng `platform`:

**Groovy DSL — build.gradle**

~~~groovy
dependencies {
    implementation platform("org.springframework.data:spring-data-bom:${springDataBomVersion}")
    implementation "org.springframework.data:spring-data-keyvalue"
}
~~~

**Kotlin DSL — build.gradle.kts**

~~~kotlin
dependencies {
    implementation(platform("org.springframework.data:spring-data-bom:${springDataBomVersion}"))
    implementation("org.springframework.data:spring-data-keyvalue")
}
~~~

Khai báo property `springDataBomVersion` trong `gradle.properties` theo release train đã chọn:

~~~properties
springDataBomVersion=YOUR_COMPATIBLE_SPRING_DATA_RELEASE_TRAIN
~~~

Gradle platform áp dụng quy tắc dependency management từ BOM. Các dependency thuộc Spring Data có thể được khai báo mà không lặp lại version trong từng dòng.

## 4. Chọn configuration phù hợp

Các cấu hình dependency Gradle và scope Maven thể hiện dependency được dùng ở giai đoạn nào:

| Nhu cầu | Maven | Gradle |
|---|---|---|
| Ứng dụng cần thư viện khi biên dịch và chạy | `compile` (mặc định khi bỏ scope) | `implementation` |
| Chỉ dùng thư viện trong mã kiểm thử | `test` | `testImplementation` |
| Quản lý phiên bản bằng BOM | `dependencyManagement` với `type=pom`, `scope=import` | `platform(...)` trong dependencies |

Với ứng dụng thực sự sử dụng KeyValue ở runtime, hãy khai báo dependency ở scope/configuration dành cho ứng dụng, thường là mặc định của Maven hoặc `implementation` trong Gradle. Chỉ dùng test scope khi mã sản xuất không tham chiếu đến module này.

Không cần khai báo thủ công tất cả dependency bắc cầu nếu chúng đã được artifact cung cấp. Nếu dự án có quy định dependency allowlist, kiểm tra dependency graph để biết thư viện nào được kéo vào và có cần khai báo trực tiếp thêm thành phần khác hay không.

## 5. Kiểm tra dependency sau khi khai báo

Sau khi sửa build file, chạy lệnh kiểm tra dependency để xác nhận module được resolve và phiên bản không bị ghi đè ngoài dự kiến.

**Maven:**

~~~bash
mvn dependency:tree -Dincludes=org.springframework.data:spring-data-keyvalue
~~~

Có thể xem toàn bộ cây dependency nếu cần kiểm tra các phiên bản Spring Data Commons hoặc Spring Framework liên quan:

~~~bash
mvn dependency:tree
~~~

**Gradle:**

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Để tìm lý do Gradle chọn một phiên bản cụ thể:

~~~bash
./gradlew dependencyInsight --dependency spring-data-keyvalue --configuration runtimeClasspath
~~~

Trên Windows, có thể chạy wrapper tương ứng là `gradlew.bat`. Nếu dependency không resolve, kiểm tra tọa độ group/artifact, cấu hình repository Maven, kết nối mạng và phiên bản BOM. Nếu dependency resolve nhưng ứng dụng gặp lỗi tương thích lúc khởi động, kiểm tra các phiên bản Spring Data Commons, Spring Framework và Spring Boot trong cùng cây dependency.

## 6. Dependency chưa phải cấu hình kho lưu trữ

Khai báo `spring-data-keyvalue` chỉ đưa module vào classpath. Nó không tự quyết định ứng dụng sẽ lưu dữ liệu ở đâu và không tự tạo mọi bean cần thiết cho một kho lưu trữ cụ thể.

Khi triển khai tiếp, cần xác định adapter sẽ sử dụng:

- Với ví dụ học tập hoặc dữ liệu tạm, có thể cấu hình adapter dựa trên Map nếu phù hợp với mục tiêu của ứng dụng.
- Với một kho lưu trữ bên ngoài, cần thêm module tích hợp tương ứng và cấu hình kết nối, thông tin xác thực cùng các thuộc tính vận hành của kho đó.
- Nếu dùng repository, cần bật cơ chế repository phù hợp và cung cấp các thành phần cấu hình mà loại adapter yêu cầu.
- Nếu thao tác trực tiếp, có thể cấu hình và sử dụng `KeyValueTemplate` hoặc `KeyValueOperations`.

Một ứng dụng Spring Boot có thể dùng parent/BOM của Boot để quản lý phiên bản, nhưng việc dùng Spring Boot không tự động có nghĩa mọi adapter KeyValue đều đã được cấu hình. Hãy kiểm tra tài liệu của adapter cụ thể trước khi viết cấu hình bean.

Đặc biệt, adapter dựa trên Map thường lưu dữ liệu trong bộ nhớ của tiến trình. Dependency được resolve thành công không làm dữ liệu tự tồn tại qua lần khởi động lại, cũng không khiến nhiều instance chia sẻ cùng một Map. Nếu cần độ bền, khả năng phục hồi hoặc chia sẻ dữ liệu, phải chọn kho lưu trữ và adapter đáp ứng các yêu cầu đó.

## 7. Checklist trước khi chuyển sang cấu hình

- [ ] Xác định dự án dùng Spring Boot hay tự quản lý Spring Data.
- [ ] Chọn phiên bản Boot hoặc Spring Data release train tương thích với Java và Spring Framework của dự án.
- [ ] Khai báo `org.springframework.data:spring-data-keyvalue` trong Maven hoặc Gradle.
- [ ] Dùng BOM hiện có để quản lý phiên bản và tránh khai báo version rời rạc.
- [ ] Đặt dependency ở scope/configuration phù hợp với việc sử dụng trong ứng dụng.
- [ ] Kiểm tra dependency tree hoặc dependency insight để phát hiện phiên bản xung đột.
- [ ] Xác định adapter, repository configuration và nơi lưu dữ liệu sẽ dùng ở bước tiếp theo.

Khi các bước trên hoàn tất, dự án đã có module Spring Data KeyValue trên classpath với phiên bản được quản lý nhất quán. Bước tiếp theo là cấu hình adapter và repository hoặc template để ứng dụng thực sự thao tác được với dữ liệu khóa–giá trị.

