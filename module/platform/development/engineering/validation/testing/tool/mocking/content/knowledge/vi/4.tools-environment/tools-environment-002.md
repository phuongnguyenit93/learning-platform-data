# Khai báo `mockito-core` và `mockito-junit-jupiter` trong Gradle hoặc Maven

## 1. Mục tiêu và vai trò của từng thư viện

Để viết unit test Java cô lập các phụ thuộc bằng Mockito, dự án cần thư viện cho thao tác tạo test double và một test framework để chạy/assert kết quả. Khi dùng **JUnit Jupiter (JUnit 5)**, thường cần các thành phần sau:

| Artifact | Vai trò | Phạm vi dùng |
| --- | --- | --- |
| `org.mockito:mockito-core` | API `mock()`, `when()`, `thenReturn()`, `verify()`, `ArgumentCaptor`, `@Mock`, `@InjectMocks` và các cơ chế mocking cơ bản | Test |
| `org.mockito:mockito-junit-jupiter` | Tích hợp Mockito với JUnit Jupiter qua `MockitoExtension` để tạo và quản lý mock được đánh dấu bằng annotation, hỗ trợ mock làm tham số test và kiểm tra stubbing | Test |
| `org.junit.jupiter:junit-jupiter` | `@Test`, assertions, lifecycle và JUnit Jupiter test engine để thực thi test | Test |

`mockito-core` **không tự động chạy test JUnit**; `mockito-junit-jupiter` **không thay thế JUnit Jupiter**. Ngược lại, `mockito-junit-jupiter` có quan hệ phụ thuộc bắc cầu tới `mockito-core` trong các bản Mockito thông dụng. Bài này vẫn khai báo **cả hai** artifact một cách tường minh để dễ nhìn thấy sự phân công trách nhiệm và bảo đảm chúng sử dụng cùng phiên bản. Trong dự án đã quản lý dependency tập trung bằng BOM/platform, cần tuân theo BOM của dự án để tránh khai báo phiên bản xung đột.

Các ví dụ bên dưới dùng **Java 17**, **Mockito 5.20.0**, **JUnit Jupiter 5.12.2** và **Maven Surefire 3.5.3** làm bộ phiên bản minh họa, không nhằm khẳng định đây là bản mới nhất. Khi áp dụng vào dự án đang có, chọn các phiên bản tương thích với JDK, build tool và BOM của dự án; giữ `mockito-core` và `mockito-junit-jupiter` cùng phiên bản. Mockito 5 yêu cầu Java 11 trở lên, vì vậy Java 17 là lựa chọn phù hợp cho ví dụ.

## 2. Khai báo trong Gradle

### 2.1. Gradle Groovy DSL (`build.gradle`)

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.2'
    testImplementation 'org.mockito:mockito-core:5.20.0'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.20.0'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

`testImplementation` thêm thư viện vào classpath dành cho mã kiểm thử trong `src/test/java`, không đưa các dependency này vào classpath biên dịch mã sản phẩm theo cách `implementation` làm. `mavenCentral()` là nơi Gradle tải các artifact công khai; `useJUnitPlatform()` yêu cầu task `test` chạy theo JUnit Platform để nhận diện test JUnit Jupiter.

### 2.2. Gradle Kotlin DSL (`build.gradle.kts`)

Nếu dự án dùng Kotlin DSL, khai báo tương đương như sau:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.12.2")
    testImplementation("org.mockito:mockito-core:5.20.0")
    testImplementation("org.mockito:mockito-junit-jupiter:5.20.0")
}

tasks.test {
    useJUnitPlatform()
}
```

Chỉ dùng **một** cú pháp tương ứng với tập tin build hiện tại. Trong dự án lớn, nên gom các phiên bản vào version catalog hoặc cơ chế quản lý tập trung, nhưng mục đích vẫn là bảo đảm test classpath có JUnit Jupiter, Mockito core và phần tích hợp Jupiter.

Chạy test bằng wrapper của dự án:

```bash
# macOS hoặc Linux
./gradlew test

# Windows PowerShell
.\gradlew.bat test
```

Nếu dự án chưa có Gradle Wrapper, sử dụng lệnh `gradle test` khi Gradle đã được cài đặt, hoặc tạo wrapper theo quy trình của dự án. Không cần cài đặt Mockito như một chương trình riêng.

## 3. Khai báo trong Maven (`pom.xml`)

Với Maven, các artifact dành cho kiểm thử phải có `<scope>test</scope>`. Ví dụ một `pom.xml` tối giản cho dự án Java 17:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>mockito-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.jupiter.version>5.12.2</junit.jupiter.version>
        <mockito.version>5.20.0</mockito.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.jupiter.version}</version>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.mockito</groupId>
            <artifactId>mockito-core</artifactId>
            <version>${mockito.version}</version>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.mockito</groupId>
            <artifactId>mockito-junit-jupiter</artifactId>
            <version>${mockito.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.3</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Các property `junit.jupiter.version` và `mockito.version` giúp thay đổi phiên bản tại một vị trí. **Surefire** thực thi các test Maven; phiên bản hiện đại như ví dụ hỗ trợ JUnit Platform. **Compiler plugin** đọc cấu hình `maven.compiler.release` để biên dịch theo Java 17. Nếu dự án có `parent`, `dependencyManagement` hoặc `pluginManagement` thì cần kết hợp cấu hình với phần sẵn có, tránh chép đè toàn bộ `pom.xml` của dự án.

Chạy test từ thư mục chứa `pom.xml`:

```bash
mvn test
```

Với dự án đã có Maven Wrapper, có thể dùng `./mvnw test` trên macOS/Linux hoặc `.\mvnw.cmd test` trên Windows PowerShell.

## 4. Viết test xác nhận cấu hình hoạt động

Đặt mã ứng dụng trong `src/main/java` và test trong `src/test/java`. Với cả Gradle và Maven, cấu trúc Java thông dụng là:

```text
src/
  main/java/com/example/reservation/
    StockLookup.java
    ReservationPolicy.java
  test/java/com/example/reservation/
    ReservationPolicyTest.java
```

Tạo hai class đơn giản (trong ví dụ, mỗi class nằm ở file cùng tên dưới `src/main/java/com/example/reservation`):

```java
// StockLookup.java
package com.example.reservation;

public interface StockLookup {
    int availableUnits(String sku);
}
```

```java
// ReservationPolicy.java
package com.example.reservation;

public final class ReservationPolicy {
    private final StockLookup stockLookup;

    public ReservationPolicy(StockLookup stockLookup) {
        this.stockLookup = stockLookup;
    }

    public boolean canReserve(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        return stockLookup.availableUnits(sku) >= quantity;
    }
}
```

Lớp `ReservationPolicy` nhận `StockLookup` qua constructor, nên unit test có thể cô lập nguồn tồn kho mà không truy cập database. Tạo `ReservationPolicyTest.java` dưới `src/test/java/com/example/reservation`:

```java
package com.example.reservation;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ReservationPolicyTest {
    @Mock
    StockLookup stockLookup;

    @Test
    void permitsReservationWhenStockIsSufficient() {
        // Arrange: stub điều khiển dữ liệu đầu vào gián tiếp.
        when(stockLookup.availableUnits("BOOK-1")).thenReturn(5);
        ReservationPolicy policy = new ReservationPolicy(stockLookup);

        // Act & Assert: kiểm tra kết quả nghiệp vụ.
        assertTrue(policy.canReserve("BOOK-1", 2));
    }

    @Test
    void rejectsInvalidQuantityWithoutCallingStockLookup() {
        ReservationPolicy policy = new ReservationPolicy(stockLookup);

        assertThrows(IllegalArgumentException.class,
                () -> policy.canReserve("BOOK-1", 0));
    }
}
```

Ở test thứ nhất, `MockitoExtension` khởi tạo field `@Mock` trước khi test chạy; `when(...).thenReturn(...)` cấu hình stub; JUnit Jupiter thực thi phương thức `@Test` và kiểm tra assertion. Test thứ hai không cấu hình stub thừa vì SUT từ chối số lượng không hợp lệ trước khi tra kho. Cách viết này giúp phát hiện test phụ thuộc vào chi tiết không cần thiết.

### 4.1. Khi nào cần `MockitoExtension`?

Nếu tự tạo mock bằng `Mockito.mock(StockLookup.class)`, có thể dùng `mockito-core` mà **không cần** `@ExtendWith(MockitoExtension.class)`. Ví dụ:

```java
StockLookup lookup = org.mockito.Mockito.mock(StockLookup.class);
org.mockito.Mockito.when(lookup.availableUnits("BOOK-1")).thenReturn(5);
```

Khi muốn Mockito quản lý `@Mock`, `@Captor`, `@InjectMocks` hoặc tham số mock trong phương thức test, hãy dùng `@ExtendWith(MockitoExtension.class)` với JUnit Jupiter. Extension cũng hỗ trợ phát hiện stubbing dư thừa theo chế độ strict mặc định của nó. Không cần gọi thêm `MockitoAnnotations.openMocks(this)` khi đã dùng extension, vì điều đó khiến quá trình khởi tạo lặp lại và gây khó hiểu.

`@InjectMocks` có thể tự đưa các field `@Mock` vào SUT khi cấu trúc phù hợp, nhưng **constructor injection tường minh** như ví dụ thường dễ đọc và dễ kiểm soát hơn. `@InjectMocks` không phải dependency injection container đầy đủ; nó không bảo đảm mọi phụ thuộc đều được cấu hình hợp lệ.

### 4.2. Khi nào cần `verify()` và `ArgumentCaptor`?

`mockito-core` cũng cung cấp `verify(...)` để xác minh lời gọi và `ArgumentCaptor` để thu thập đối số truyền sang phụ thuộc. Chỉ dùng chúng khi **tương tác là yêu cầu nghiệp vụ**, chẳng hạn phải gửi đúng số tiền cho cổng thanh toán. Khi chỉ cần kiểm tra kết quả của `canReserve(...)`, assertion trên `true`/`false` đã đủ; kiểm tra số lần gọi `availableUnits(...)` một cách máy móc có thể khiến test dễ vỡ khi refactor.

## 5. Những lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân hay gặp | Cách kiểm tra và xử lý |
| --- | --- | --- |
| `package org.mockito.junit.jupiter does not exist` | Thiếu `mockito-junit-jupiter` trong test classpath | Thêm đúng artifact trong `testImplementation` hoặc `<scope>test</scope>`; đồng bộ lại dependency |
| `package org.mockito does not exist` | Thiếu `mockito-core` hoặc test đang được biên dịch với classpath sai | Kiểm tra dependencies, repository và vị trí file trong `src/test/java` |
| Không tìm thấy các test `@Test` | Chưa bật JUnit Platform cho Gradle, thiếu JUnit Jupiter engine hoặc Surefire quá cũ | Kiểm tra `useJUnitPlatform()`, `junit-jupiter` và phiên bản Surefire |
| Field `@Mock` là `null` | Annotation chưa được Mockito khởi tạo | Đặt `@ExtendWith(MockitoExtension.class)` trên class test (hoặc chọn cơ chế khởi tạo khác một cách nhất quán) |
| `UnnecessaryStubbingException` | Có `when(...)` không được dùng trong đường chạy test | Loại bỏ stubbing thừa hoặc cấu hình lại test đúng tình huống; hạn chế dùng `lenient()` để che lỗi |
| `NoSuchMethodError` hoặc xung đột runtime | Trộn các phiên bản Mockito/JUnit/extension do dependency bắc cầu | Xem dependency tree và thống nhất phiên bản theo BOM/platform |
| Maven báo lỗi Java release | JDK chạy Maven không hỗ trợ `maven.compiler.release` đã chọn | Kiểm tra `java -version`, `mvn -version` và JDK dự án quy định |

Có thể xem các dependency được chọn để phân tích xung đột:

```bash
# Gradle
./gradlew dependencies --configuration testRuntimeClasspath

# Maven
mvn dependency:tree
```

Trên Windows, thay `./gradlew` bằng `.\gradlew.bat` như phần trên. Khi test chạy, báo cáo Gradle thường nằm dưới `build/reports/tests/test/`, còn báo cáo Maven Surefire nằm dưới `target/surefire-reports/`. Nếu dùng JDK mới và thấy cảnh báo liên quan đến dynamic agent attachment của Mockito, hãy phân biệt **cảnh báo JVM** với lỗi biên dịch/thiếu dependency; cách cấu hình Java agent phụ thuộc bản Mockito và build tool đang dùng.

## 6. Thực hành và checklist

Sau khi khai báo xong, hãy tự thực hiện các bước sau:

1. Chạy test `ReservationPolicyTest` với Gradle hoặc Maven; kiểm tra có **hai test được nhận diện và chạy thành công**.
2. Thay `thenReturn(5)` bằng `thenReturn(1)` trong test đầu, đổi assertion thành `assertFalse(...)`, rồi xác nhận điều kiện từ chối khi tồn kho không đủ. Việc sửa test này không cần chỉnh database.
3. Thử bỏ `@ExtendWith(MockitoExtension.class)` nhưng giữ `@Mock`: xác định vì sao field chưa được khởi tạo trước khi SUT sử dụng.
4. Khôi phục extension và loại bỏ các `when(...)` không được dùng; chạy lại test để hiểu cơ chế kiểm tra stubbing thừa.

Trước khi kết thúc bài học, hãy xác nhận: `mockito-core` và `mockito-junit-jupiter` có cùng phiên bản không? Cả ba dependency JUnit/Mockito có phạm vi **test** không? Gradle đã bật `useJUnitPlatform()` hoặc Maven đã có Surefire tương thích chưa? Test có dùng `org.junit.jupiter.api.Test` và `org.mockito.junit.jupiter.MockitoExtension` đúng gói không?

**Ghi nhớ:** `mockito-core` mang các API tạo/stub/verify test double; `mockito-junit-jupiter` cung cấp `MockitoExtension` để tích hợp với vòng đời JUnit Jupiter. Khai báo chúng trong test scope, đồng bộ phiên bản, bật test engine phù hợp và dùng extension khi cần annotation. Cấu hình đúng giúp unit test Java chạy độc lập và tập trung vào hành vi của lớp đang kiểm thử.
