# Lựa chọn Java, Spring Framework và Spring Data tương thích

Khi khởi tạo một dự án Spring Data KeyValue, quyết định phiên bản cần được thực hiện theo một bộ thống nhất. Java quyết định môi trường biên dịch và chạy ứng dụng; Spring Framework cung cấp container và các hạ tầng nền; Spring Data bổ sung mô hình repository, mapping và thao tác dữ liệu. Nếu các thành phần này lệch khỏi ma trận tương thích, dự án có thể không biên dịch, không khởi động hoặc gặp lỗi liên kết lớp khi chạy.

Cách dễ quản lý nhất trong một ứng dụng Spring Boot là chọn phiên bản Spring Boot trước, sau đó để dependency management của Boot quản lý Spring Framework và Spring Data. Với ứng dụng không dùng Spring Boot, cần chọn Spring Framework và Spring Data theo ma trận tương thích chính thức, rồi quản lý các phiên bản bằng BOM tương ứng.

## 1. Hiểu vai trò của từng phiên bản

Ba nhóm phiên bản có quan hệ với nhau nhưng giải quyết các vấn đề khác nhau:

| Thành phần | Vai trò trong dự án | Điều cần kiểm tra |
|---|---|---|
| Java JDK | Biên dịch mã nguồn, cung cấp runtime và API của ngôn ngữ | Phiên bản tối thiểu mà Spring Boot/Spring Framework đã chọn yêu cầu; JDK thực tế của Maven hoặc Gradle |
| Spring Framework | IoC container, dependency injection, application context, transaction và các API nền | Phiên bản được Spring Boot quản lý hoặc phiên bản tương thích với Spring Data |
| Spring Data | Mapping metadata, repository abstraction, template và tích hợp với kiểu lưu trữ | Release train tương thích với Spring Framework và Java; phiên bản module KeyValue |
| Spring Boot (nếu dùng) | Tập hợp cấu hình mặc định, dependency management và tích hợp ứng dụng | Phiên bản Boot hỗ trợ JDK đang dùng và quản lý đúng các module Spring cần thiết |

Spring Data KeyValue không thay thế Spring Framework. Nó sử dụng các hạ tầng Spring để tạo bean, quản lý repository và kết nối các thành phần. Tương tự, Spring Data KeyValue không phải là một JDK hoặc một database độc lập; đây là module cung cấp mô hình truy cập dữ liệu dạng key–value.

Một bộ phiên bản hợp lệ cần thỏa đồng thời các điều kiện:

1. JDK dùng để chạy ứng dụng đáp ứng yêu cầu tối thiểu của phiên bản Spring Boot hoặc Spring Framework.
2. Phiên bản Spring Data thuộc release train tương thích với phiên bản Spring Framework.
3. Các module Spring Data trong cùng ứng dụng được quản lý theo cùng một release train.
4. Công cụ build biên dịch mã nguồn với mức Java phù hợp với runtime mục tiêu.
5. Dependency không bị kéo về nhiều phiên bản xung đột do khai báo version thủ công hoặc do thư viện bên thứ ba.

## 2. Chọn Java trước khi khóa cấu hình build

Hãy phân biệt JDK cài trên máy, JDK mà Maven/Gradle thực sự sử dụng và mức Java mà bytecode được biên dịch ra. Ba giá trị này có thể khác nhau.

Ví dụ, máy có thể cài nhiều JDK. Lệnh `java -version` hiển thị runtime được tìm thấy qua PATH, nhưng Maven có thể được khởi chạy bằng một JDK khác do `JAVA_HOME` hoặc cấu hình IDE. Vì vậy, hãy kiểm tra cả công cụ build:

```bash
java -version
mvn -version
```

Với Gradle Wrapper:

```bash
./gradlew -version
```

Kết quả của Maven hoặc Gradle cho biết JVM đang chạy công cụ build. Đây là thông tin quan trọng khi xử lý lỗi phiên bản class hoặc lỗi plugin.

### 2.1. Dùng Java toolchain hoặc compiler release

Ví dụ cấu hình Maven để biên dịch với Java 17:

```xml
<properties>
    <java.version>17</java.version>
    <maven.compiler.release>${java.version}</maven.compiler.release>
</properties>
```

Với Gradle, có thể khóa toolchain:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

Java 17 là baseline thường gặp ở các dòng Spring Boot 3.x. Nếu chọn một major Spring Boot hoặc Spring Framework khác, hãy kiểm tra yêu cầu hệ thống của đúng phiên bản đó trước khi đặt toolchain. Không nên chỉ nâng JDK trên máy phát triển mà quên cập nhật JDK trong CI, container hoặc môi trường triển khai.

### 2.2. Phân biệt JDK chạy build và mức tương thích của ứng dụng

- **JDK chạy build** là JVM khởi chạy Maven hoặc Gradle.
- **Compiler release/toolchain** quyết định phiên bản ngôn ngữ và API mà mã nguồn được phép sử dụng.
- **JRE/JDK triển khai** là môi trường chạy ứng dụng sau khi đóng gói.

Nếu build bằng JDK mới nhưng triển khai bằng JDK cũ hơn mức bytecode yêu cầu, ứng dụng có thể thất bại ngay khi khởi động. Cần bảo đảm môi trường triển khai đáp ứng mức Java mà ứng dụng đã biên dịch.

## 3. Chọn Spring Boot và để BOM quản lý Spring Framework, Spring Data

Nếu dự án sử dụng Spring Boot, hãy bắt đầu bằng việc chọn một phiên bản Boot còn được hỗ trợ và phù hợp với JDK, môi trường triển khai cùng các thư viện khác trong hệ thống.

Spring Boot cung cấp dependency management thông qua BOM `spring-boot-dependencies`. BOM này khóa một tập phiên bản đã được kiểm thử cùng nhau, bao gồm Spring Framework và các module Spring Data mà nó quản lý. Nhờ vậy, ứng dụng thường không cần chỉ định version riêng cho từng dependency Spring.

Một Maven cấu hình theo hướng dùng BOM có thể có dạng:

```xml
<properties>
    <java.version>17</java.version>
    <!-- Thay bằng phiên bản Spring Boot đã chọn và còn được hỗ trợ. -->
    <spring-boot.version>REPLACE_WITH_BOOT_VERSION</spring-boot.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Đây là phần cấu hình minh họa việc import BOM; cần thay `REPLACE_WITH_BOOT_VERSION` bằng phiên bản Boot cụ thể đã chọn. Nếu dự án dùng `spring-boot-starter-parent`, parent đã cung cấp dependency management của Boot và có thể không cần import BOM lần nữa.

Với Map repositories, dependency trực tiếp cần thiết là module `org.springframework.data:spring-data-keyvalue`. Không cần thêm driver của Redis hay một database bên ngoài nếu bài thực hành chỉ sử dụng Map adapter trong bộ nhớ. Hãy kiểm tra danh mục starter của phiên bản Boot đang dùng trước khi thêm một starter có tên tương tự; không nên tự suy ra tọa độ artifact từ tên module.

### 3.1. Vì sao không nên tự đặt version cho từng module Spring?

Giả sử dự án đang dùng BOM của Spring Boot nhưng lại ghi version thủ công cho `spring-data-keyvalue`, `spring-data-commons` hoặc `spring-context`. Khi đó dependency có thể bị tách khỏi bộ phiên bản mà Boot đã chọn. Một số lỗi chỉ xuất hiện lúc chạy, chẳng hạn `NoSuchMethodError`, `NoClassDefFoundError` hoặc lỗi tạo bean do API giữa các module không còn tương thích.

Khi dùng Boot:

- Khai báo dependency Spring mà không ghi version nếu BOM đã quản lý nó.
- Không ghi đè riêng Spring Framework hoặc Spring Data chỉ để xử lý một lỗi chưa rõ nguyên nhân.
- Nếu buộc phải override version, kiểm tra ma trận tương thích và dependency tree của toàn ứng dụng.
- Nâng phiên bản Boot theo một đợt có kiểm soát để các dependency được cập nhật đồng bộ.

## 4. Nếu không dùng Spring Boot

Một ứng dụng Spring Framework thuần vẫn có thể sử dụng Spring Data KeyValue. Tuy nhiên, nhóm phát triển phải tự chịu trách nhiệm chọn và quản lý phiên bản.

Spring Data phát hành các module theo **release train**. Các module trong cùng train được thiết kế để hoạt động cùng nhau. Hãy tra bảng tương thích của Spring Data để chọn train phù hợp với phiên bản Spring Framework và Java dự kiến. Không chọn train chỉ vì nó là bản mới nhất; phải kiểm tra yêu cầu của ứng dụng và các thư viện tích hợp đang dùng.

Có thể import BOM của Spring Data để quản lý các module Spring Data cùng release train:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-bom</artifactId>
            <version>${spring-data.version}</version>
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
```

Trong ví dụ này, `spring-data.version` phải được đặt thành một release train cụ thể đã xác minh tương thích. Spring Data BOM quản lý các module Spring Data; nhóm phát triển vẫn phải chọn phiên bản Spring Framework phù hợp theo ma trận tương thích và quản lý nó bằng cấu hình dependency management tương ứng.

Không trộn tùy tiện module từ nhiều release train, ví dụ một module Spring Data mới với một module Spring Data cũ chỉ vì cả hai đều phân giải được dependency. Việc phân giải thành công không chứng minh các API tương thích lúc chạy.

## 5. Chọn dependency đúng cho Spring Data KeyValue

Với bài thực hành sử dụng Map adapter, dependency cốt lõi là:

```xml
<dependency>
    <groupId>org.springframework.data</groupId>
    <artifactId>spring-data-keyvalue</artifactId>
</dependency>
```

Nếu dự án dùng Spring Boot, version của dependency nên được lấy từ BOM Boot. Nếu dự án không dùng Boot, version nên được quản lý bởi Spring Data BOM sau khi đã chọn release train phù hợp.

Sau khi dependency được thêm vào, ứng dụng có thể cấu hình Map repositories:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.keyvalue.repository")
public class KeyValueConfiguration {
}
```

Package scan cần trỏ đến package chứa các interface repository. Ví dụ repository:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Ví dụ trên minh họa việc bật Map repositories trong một cấu hình Spring. Nó không tạo ra một database bên ngoài. Map adapter lưu dữ liệu trong bộ nhớ của tiến trình, vì vậy dữ liệu phù hợp cho thực hành, dữ liệu tạm thời hoặc trường hợp có thể tái tạo.

Nếu dự án chuyển sang một backend khác, cần chọn module Spring Data tích hợp dành cho backend đó hoặc một adapter được triển khai riêng. Việc backend có mô hình key–value không tự động làm cho nó tương thích với Map repositories.

## 6. Kiểm tra dependency sau khi cấu hình

Sau khi chọn phiên bản và khai báo dependency, hãy xác minh cây dependency thực tế thay vì chỉ nhìn vào file build.

Với Maven:

```bash
mvn dependency:tree
mvn help:effective-pom
```

Có thể lọc cây dependency theo các nhóm liên quan khi cần:

```bash
mvn dependency:tree -Dincludes=org.springframework,org.springframework.data,org.springframework.boot
```

Với Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-data-keyvalue --configuration runtimeClasspath
```

Các lệnh này giúp trả lời:

- Có đúng một phiên bản dự kiến của từng module Spring Data không?
- Spring Framework có đang được quản lý bởi cùng bộ dependency management không?
- Có dependency bắc cầu nào kéo một phiên bản khác vào không?
- Dependency `spring-data-keyvalue` có mặt trong classpath biên dịch và runtime không?

Tiếp theo, chạy build và kiểm tra việc tạo ApplicationContext:

```bash
mvn test
```

Một bài kiểm tra khởi động context có thể phát hiện sớm lỗi thiếu dependency, sai package scan hoặc cấu hình repository không hợp lệ. Nếu có repository, nên thêm một kiểm tra lưu rồi đọc entity để xác nhận hạ tầng Map repositories thực sự hoạt động.

## 7. Nhận biết và xử lý lỗi lệch phiên bản

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| `UnsupportedClassVersionError` | Runtime Java thấp hơn phiên bản bytecode | Kiểm tra JDK chạy ứng dụng và mức compiler release |
| `NoSuchMethodError` | Các module được biên dịch với API khác nhau hoặc có version bị ghi đè | Xem dependency tree, effective POM và BOM đang áp dụng |
| `ClassNotFoundException` hoặc `NoClassDefFoundError` | Thiếu artifact hoặc dependency không có trong runtime classpath | Kiểm tra dependency khai báo và scope |
| Không tìm thấy repository bean | Chưa bật repository hoặc package scan sai | Kiểm tra `@EnableMapRepositories` và package của repository |
| Lỗi tạo bean khi khởi động | Cấu hình trùng, dependency lệch hoặc thiếu thành phần cần thiết | Đọc nguyên nhân gốc trong stack trace và kiểm tra context configuration |

Không nên xử lý các lỗi này bằng cách thêm nhiều dependency ngẫu nhiên hoặc loại trừ thư viện theo cảm tính. Trước tiên hãy tìm module nào đưa phiên bản không mong muốn vào cây dependency, sau đó điều chỉnh BOM hoặc dependency management ở đúng cấp.

## 8. Quy trình lựa chọn trước khi bắt đầu viết mã

Có thể dùng quy trình sau cho một dự án Spring Data KeyValue mới:

1. **Xác định môi trường Java mục tiêu.** Ghi nhận JDK của máy phát triển, CI và môi trường triển khai.
2. **Chọn Spring Boot nếu dự án dùng Boot.** Chọn một phiên bản được hỗ trợ, phù hợp với JDK và hệ sinh thái thư viện hiện có.
3. **Để Boot BOM quản lý Spring Framework và Spring Data.** Tránh khai báo version thủ công cho các module mà BOM đã quản lý.
4. **Nếu không dùng Boot, chọn Spring Framework và Spring Data theo compatibility matrix.** Import Spring Data BOM để giữ các module cùng release train.
5. **Thêm `spring-data-keyvalue`.** Chỉ thêm các tích hợp khác khi ứng dụng thực sự cần backend tương ứng.
6. **Bật Map repositories và kiểm tra package scan.** Xác nhận repository được Spring tạo bean.
7. **Kiểm tra dependency tree và chạy test.** Xác nhận classpath nhất quán và thao tác lưu/đọc hoạt động.
8. **Ghi lại bộ phiên bản trong dự án.** Cập nhật cấu hình CI và môi trường triển khai để dùng cùng mức Java.

Khi hoàn thành các bước này, nhóm phát triển có một nền tảng phiên bản nhất quán để tiếp tục học entity, keyspace, KeyValueTemplate và repository. Đặc biệt, hãy nhớ rằng việc chọn đúng Java, Spring Framework và Spring Data chỉ bảo đảm nền tảng tương thích; nó không thay đổi đặc tính lưu trữ trong bộ nhớ của Map adapter và không tạo ra độ bền dữ liệu sau khi JVM dừng.
