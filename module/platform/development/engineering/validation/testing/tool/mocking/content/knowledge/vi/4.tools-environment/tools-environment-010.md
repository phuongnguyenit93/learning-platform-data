# Xác nhận môi trường bằng một bài kiểm thử độc lập tối giản

## 1. Mục tiêu của bài kiểm tra môi trường

Trước khi dùng **test double và Mockito** để cô lập repository, HTTP client hay các phụ thuộc khác trong unit test Java, cần xác nhận rằng bộ công cụ kiểm thử thực sự hoạt động. Một bài kiểm thử độc lập (*smoke test*) giúp phát hiện sớm lỗi JDK, dependency, test runner hoặc cấu hình Mockito.

Ở bài này, ta tạo một dự án Java cực nhỏ với **JUnit Jupiter (JUnit 5)**, **Mockito** và **Maven**, rồi chạy đúng **một test**. Test sẽ:

1. Được JUnit 5 phát hiện và thực thi.
2. Nhận một mock do `MockitoExtension` khởi tạo.
3. Dùng `when(...).thenReturn(...)` để stub kết quả từ phụ thuộc.
4. Gọi một lớp Java thật và dùng `assertTrue(...)` kiểm tra kết quả.
5. Dùng `verify(...)` xác nhận một tương tác có ý nghĩa.

Kết quả kỳ vọng là **một test chạy và pass**. Điều này xác nhận bộ công cụ có thể chạy một unit test cơ bản mà không cần Spring Boot, database, mạng dịch vụ hoặc mã nguồn của ứng dụng chính.

> Lưu ý: Maven cần tải dependency từ kho thư viện nếu máy chưa có bản cache; sau khi tải xong, **chính bài test không thực hiện lời gọi mạng hay truy cập hệ thống ngoài**.

## 2. Chuẩn bị công cụ

Ví dụ sử dụng Java 17 trở lên với một JDK được cài đặt và Maven có thể chạy từ terminal.

Kiểm tra ở terminal:

~~~powershell
java -version
javac -version
mvn -version
~~~

Màn hình cần cho thấy `java` và `javac` là phiên bản tương thích (ví dụ Java 17) và `mvn -version` báo Maven đang sử dụng đúng JDK. Nếu `mvn -version` trỏ đến một JDK cũ hơn JDK dự định dùng để biên dịch, hãy điều chỉnh `JAVA_HOME` và `PATH` trước khi tiếp tục.

Trong dự án thật, nên tuân thủ JDK, Maven/Gradle wrapper và phiên bản dependency được dự án quản lý. Các phiên bản bên dưới là **một bộ phiên bản mẫu được ghim để tái hiện**, không hàm ý đây là những phiên bản mới nhất.

## 3. Tạo dự án Maven tối giản, không phụ thuộc ứng dụng chính

Tạo thư mục mới, chẳng hạn `mockito-smoke-check`, với cấu trúc:

~~~text
mockito-smoke-check/
├── pom.xml
└── src/
    └── test/
        └── java/
            └── demo/
                └── MockEnvironmentSmokeTest.java
~~~

Không cần tạo `src/main/java` cho ví dụ này: lớp đơn giản cần kiểm tra sẽ được khai báo ngay bên trong file test. Cách làm đó chứng minh riêng việc JUnit và Mockito chạy được, tránh kết quả bị ảnh hưởng bởi cấu hình của ứng dụng hiện hữu.

Tạo file `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>mockito-smoke-check</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>

        <dependency>
            <groupId>org.mockito</groupId>
            <artifactId>mockito-junit-jupiter</artifactId>
            <version>5.15.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Các thành phần trong cấu hình:

| Thành phần | Vai trò trong smoke test |
| --- | --- |
| JDK và `maven-compiler-plugin` | Biên dịch mã kiểm thử Java; `release` xác định phiên bản ngôn ngữ/API mục tiêu. |
| `junit-jupiter` | Cung cấp `@Test`, các assertion và công cụ thực thi test JUnit Jupiter. |
| `mockito-junit-jupiter` | Cung cấp `MockitoExtension` và các dependency Mockito cần để dùng `@Mock`. |
| `maven-surefire-plugin` | Tìm và chạy test ở pha Maven `test`. |
| `failIfNoTests=true` | Làm lệnh kiểm thử thất bại nếu test runner không tìm thấy test; tránh hiểu nhầm “build xanh nhưng chạy 0 test”. |

Các dependency có `scope=test` chỉ cần cho bước biên dịch và chạy kiểm thử. Không cần thêm Spring, repository thật hay bất kỳ cơ sở dữ liệu nào.

## 4. Viết đúng một test tự chứa

Tạo file `src/test/java/demo/MockEnvironmentSmokeTest.java`:

~~~java
package demo;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class MockEnvironmentSmokeTest {

    interface StockPort {
        int available(String sku);
    }

    static final class ShippingDecision {
        private final StockPort stock;

        ShippingDecision(StockPort stock) {
            this.stock = stock;
        }

        boolean canShip(String sku, int requested) {
            return requested > 0 && stock.available(sku) >= requested;
        }
    }

    @Mock
    StockPort stock;

    @Test
    void junitAndMockitoWorkTogether() {
        // Arrange: giả lập kết quả từ cổng kiểm tra tồn kho.
        when(stock.available("BOOK-01")).thenReturn(5);
        ShippingDecision decision = new ShippingDecision(stock);

        // Act: chạy logic thật của đơn vị cần kiểm thử.
        boolean allowed = decision.canShip("BOOK-01", 3);

        // Assert: JUnit kiểm tra kết quả, Mockito xác nhận tương tác.
        assertTrue(allowed, "Đủ hàng phải cho phép giao");
        verify(stock).available("BOOK-01");
    }
}
~~~

Đây là test **độc lập, tối giản**:

- `ShippingDecision` là **đối tượng thật được kiểm thử** (*system under test*), thực hiện phép so sánh số lượng có sẵn và số lượng yêu cầu.
- `StockPort` đại diện cho phụ thuộc, nhưng không có database, API hay implementation thật.
- `@ExtendWith(MockitoExtension.class)` kích hoạt phần tích hợp Mockito với JUnit Jupiter và khởi tạo trường `@Mock StockPort stock` trước mỗi test.
- `when(stock.available("BOOK-01")).thenReturn(5)` thiết lập **stubbing**. Test chủ động quyết định kho “có 5 sản phẩm”.
- `assertTrue(allowed)` xác nhận hành vi của `ShippingDecision` khi đặt 3 sản phẩm.
- `verify(stock).available("BOOK-01")` xác nhận lớp đang kiểm thử đã hỏi đúng SKU. Nếu lớp không gọi cổng như dự kiến, Mockito sẽ báo test fail.

Ví dụ sử dụng một mock theo vai trò **stub** (cung cấp kết quả) và đồng thời dùng **verification** để kiểm tra tương tác. Nó đủ để xác nhận cú pháp và cấu hình Mockito cơ bản; chưa cần `ArgumentCaptor`, spy, fake hay nhiều matcher. Các kỹ thuật đó nên đưa vào test nghiệp vụ khi có lý do cụ thể.

## 5. Chạy test và đọc kết quả

Mở terminal tại thư mục chứa `pom.xml` và chạy:

~~~powershell
mvn -Dtest=MockEnvironmentSmokeTest test
~~~

Sau khi Maven hoàn tất việc tải thư viện và thực thi, một kết quả thành công sẽ có thông tin **tương tự**:

~~~text
Running demo.MockEnvironmentSmokeTest
Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

Thông điệp cụ thể, thời gian chạy và một số dòng log có thể khác nhau theo JDK, Maven và hệ điều hành. Hai điều cần xác nhận là:

1. **`Tests run: 1`:** test có được phát hiện và thực sự chạy, không chỉ biên dịch thành công.
2. **`Failures: 0, Errors: 0`:** JUnit assertion và Mockito stubbing/verification đều hoàn tất không lỗi.

Nếu chạy `mvn test` thay vì chỉ định `-Dtest`, Maven sẽ thực thi toàn bộ test phù hợp trong dự án; vì vậy ví dụ sử dụng `-Dtest` để cô lập đúng một smoke test.

### Tự kiểm chứng test runner thật sự báo lỗi

Để kiểm tra runner không bỏ qua assertion, **tạm thời** đổi `assertTrue(allowed, ...)` thành `assertFalse(allowed, ...)` (đồng thời import `assertFalse` từ JUnit), rồi chạy lại lệnh. Vì `allowed` đang là `true`, test phải fail và Maven phải báo `BUILD FAILURE`. Sau đó **khôi phục assertion ban đầu** và xác nhận test pass lại. Bước này không bắt buộc nhưng hữu ích khi thiết lập dự án kiểm thử lần đầu.

## 6. Nếu dự án dùng Gradle thay cho Maven

Không cần tạo cả hai cấu hình cho một smoke test. Với dự án Gradle dùng cú pháp Groovy DSL, phần kiểm thử tương ứng có thể được khai báo như sau:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Đặt cùng file Java ở đường dẫn `src/test/java/demo/MockEnvironmentSmokeTest.java`. Với Gradle Wrapper trên Windows, chạy:

~~~powershell
.\gradlew.bat test --tests demo.MockEnvironmentSmokeTest
~~~

Nếu dùng shell trên Linux/macOS, lệnh tương ứng là `./gradlew test --tests demo.MockEnvironmentSmokeTest`. Hãy sử dụng cấu hình và phiên bản do dự án quản lý nếu chúng đã được khai báo trước đó; không cần thêm dependency trùng lặp chỉ để làm theo ví dụ.

## 7. Xử lý các lỗi môi trường thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra và sửa |
| --- | --- | --- |
| `java`, `javac` hoặc `mvn` không được nhận diện | Chưa cài JDK/Maven hoặc `PATH` không đúng | Kiểm tra lệnh kiểm tra phiên bản, cấu hình `JAVA_HOME` và `PATH`; mở lại terminal. |
| `release version 17 not supported` | Maven đang chạy bằng JDK thấp hơn 17 | Đọc `mvn -version`; chọn đúng JDK rồi chạy lại. |
| `package org.junit.jupiter.api does not exist` | Chưa tải hoặc khai báo sai dependency JUnit | Kiểm tra `pom.xml`, `scope=test` và lỗi tải dependency trong log. |
| `package org.mockito... does not exist` | Thiếu `mockito-junit-jupiter` hoặc tải dependency không thành công | Kiểm tra tên artifact, dependency test và kết nối kho Maven. |
| `No tests were executed` hoặc `Tests run: 0` | Sai tên, vị trí file, annotation `@Test` hoặc cấu hình runner | Kiểm tra package `demo`, file `MockEnvironmentSmokeTest.java`, class/method và Surefire. |
| Lỗi khởi tạo mock hoặc `MockitoException` | Mockito/Byte Buddy không tương thích với runtime hiện tại hoặc JVM chặn instrumentation | Đọc nguyên nhân gốc trong stack trace; kiểm tra JDK, phiên bản Mockito và hướng dẫn agent của phiên bản đang dùng. |
| `AssertionFailedError` | Stub không khớp đối số, kết quả nghiệp vụ không đúng hoặc test được cố tình đổi assertion | Kiểm tra chuỗi SKU, giá trị stubbing và tính toán `5 >= 3`. |
| `Wanted but not invoked` | Lớp thật không gọi mock đúng như `verify(...)` mong đợi | Kiểm tra object đã được truyền đúng mock, nhánh điều kiện và đối số thực tế. |

Một số phiên bản JDK có thể in **cảnh báo** liên quan tới việc Mockito nạp Java agent động. Nếu test vẫn pass thì cảnh báo không tự động có nghĩa môi trường hỏng. Nếu JVM thực sự từ chối instrumentation, cần cấu hình Java agent theo hướng dẫn của Mockito và chính sách JVM đang sử dụng; không nên tắt các cơ chế bảo vệ một cách tùy tiện.

## 8. Smoke test này xác nhận được gì, và chưa xác nhận được gì?

| Đã xác nhận khi test pass | Chưa được xác nhận |
| --- | --- |
| Java compiler biên dịch được mã test. | Mã nguồn và cấu hình thực tế của ứng dụng đã đúng. |
| JUnit Jupiter nhận diện, chạy và đánh giá assertion. | Spring context, dependency injection và cấu hình sản phẩm chạy đúng. |
| Mockito tạo được mock thông qua extension. | Repository, database và transaction hoạt động đúng. |
| `when(...).thenReturn(...)` trả về dữ liệu stubbed. | API bên ngoài, network, timeout và serialization hoạt động đúng. |
| `verify(...)` phát hiện tương tác đã định. | Mock phản ánh đúng hợp đồng của mọi phụ thuộc trong hệ thống thật. |

Đây là phép kiểm tra **môi trường unit test**, không phải integration test. Với bài kiểm thử nghiệp vụ sau này, hãy dùng mock/stub/fake để cô lập đúng phụ thuộc cần thiết, dùng matcher hoặc `ArgumentCaptor` khi cần kiểm tra dữ liệu truyền vào, và chỉ xác minh những tương tác mang ý nghĩa. Việc kết nối với database, HTTP server hoặc broker thật phải được xác nhận bằng các test ở cấp tích hợp.

**Tiêu chí hoàn thành bài thực hành:** có một file test tự chứa, lệnh chạy chỉ thực thi đúng một test, kết quả `Tests run: 1, Failures: 0, Errors: 0`, và người học giải thích được vai trò của JUnit assertion, stubbing và `verify` trong ví dụ. Khi các điều kiện đó đạt, môi trường đã sẵn sàng để chuyển sang các bài Mockito có tình huống nghiệp vụ phức tạp hơn.
