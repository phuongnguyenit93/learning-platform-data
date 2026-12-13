# Chạy cùng một bài kiểm thử từ IDE và Gradle

## 1. Mục tiêu và bối cảnh

Trong quá trình phát triển Java, lập trình viên thường nhấn nút **Run Test** ngay trong IDE để có phản hồi nhanh. Khi gửi pull request hoặc chạy CI, chính bài test đó lại được thực thi bởi **Gradle**. Nếu hai cách chạy dùng bộ phụ thuộc, JDK, test engine hoặc cấu hình khác nhau, một bài kiểm thử có thể “xanh” trên máy lập trình viên nhưng thất bại hoặc thậm chí không được chạy trong pipeline.

Bài học thuộc chương **Công cụ và môi trường** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, nơi thực hành test double và Mockito để cô lập phụ thuộc trong unit test Java. Ta sẽ dùng **một phương thức test duy nhất** để đối chiếu việc chạy bằng IDE và Gradle. Kết quả mong muốn là cả hai thực thi cùng hành vi nghiệp vụ, sử dụng cùng các mock và đưa ra cùng kết luận pass/fail.

Hoàn thành bài này, bạn sẽ biết:

- Tổ chức thư mục **src/main/java** và **src/test/java** theo chuẩn dự án Gradle Java.
- Cấu hình **JUnit Jupiter**, **Mockito** và **JUnit Platform** trong Gradle.
- Chạy đúng một phương thức test từ nút chạy của IDE và lệnh **Gradle --tests**.
- Phân biệt test thực sự chạy với tác vụ Gradle được đánh dấu **UP-TO-DATE** hoặc **FROM-CACHE**.
- So sánh kết quả, báo cáo XML/HTML, lỗi assertion và nguyên nhân IDE/Gradle chạy khác nhau.
- Giữ bài unit test độc lập với DB, mạng và môi trường bằng cách dùng stub và verify đúng các tương tác cần thiết.

**Giả định cho ví dụ:** Java 17 trở lên, dự án Java dùng Gradle và đã có **Gradle Wrapper** (cặp script **gradlew/gradlew.bat** cùng thư mục **gradle/wrapper**). Ví dụ dùng cú pháp **Groovy DSL** của file **build.gradle**. Các phiên bản phụ thuộc được cố định để người học có một cấu hình cụ thể có thể lặp lại; chúng không nhằm biểu thị bản phát hành mới nhất.

## 2. “Cùng một bài kiểm thử” nghĩa là gì?

Trong ví dụ, định danh bài test là:

**com.example.orders.OrderServiceTest.chargesAndNotifiesWithCalculatedTotal**

Đây là tên đầy đủ gồm package, lớp test và phương thức test. Ta sẽ chạy phương thức này bằng hai đường:

~~~mermaid
flowchart TD
    A["OrderServiceTest.chargesAndNotifiesWithCalculatedTotal"]
    A --> B["IDE: Run biểu tượng cạnh phương thức"]
    A --> C["Gradle Wrapper: test --tests FQCN.method"]
    B --> D["JUnit Jupiter thực thi test"]
    C --> E["Gradle test task dùng JUnit Platform"]
    E --> D
    D --> F["Mockito cung cấp mock và stubbing"]
    F --> G["Assertion + verify quyết định pass/fail"]
~~~

Một IDE có thể dùng **test runner riêng** hoặc **ủy quyền chạy test cho Gradle**. Vì vậy không nên mặc định rằng việc hai giao diện cùng hiện biểu tượng xanh đã chứng minh chúng dùng cùng JDK và cùng cách tạo classpath. Mục tiêu thực hành là xác nhận **đúng test được chọn, đúng test engine, các assertion và tương tác đều được thực thi**, sau đó kiểm tra sự khác biệt về cấu hình nếu có.

## 3. Chuẩn bị dự án Gradle

Cấu trúc tối thiểu của dự án:

~~~text
order-testing-demo/
├── build.gradle
├── settings.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    ├── main/
    │   └── java/
    │       └── com/example/orders/
    │           └── OrderService.java
    └── test/
        └── java/
            └── com/example/orders/
                └── OrderServiceTest.java
~~~

Đây là bố cục mặc định của Gradle Java plugin. File test nằm dưới **src/test/java**. Package Java của cả hai file là **com.example.orders** để test truy cập được các kiểu package-private trong ví dụ.

### 3.1. File settings.gradle

~~~groovy
rootProject.name = 'order-testing-demo'
~~~

### 3.2. File build.gradle

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Ý nghĩa của từng phần:

| Cấu hình | Tác dụng |
| --- | --- |
| **id 'java'** | Cung cấp source set **main/test** và tác vụ **test** |
| **mavenCentral()** | Kho lấy thư viện JUnit và Mockito |
| **java.toolchain** | Yêu cầu compiler/runtime Java theo phiên bản đã cấu hình, trong khả năng hỗ trợ của Gradle và môi trường |
| **testImplementation** | Thư viện có mặt ở bước biên dịch và thực thi test |
| **junit-bom** | Đồng bộ phiên bản các module JUnit được quản lý bởi BOM |
| **mockito-junit-jupiter** | Tích hợp Mockito với Jupiter qua **MockitoExtension** và kéo các thành phần Mockito cần thiết |
| **testRuntimeOnly junit-platform-launcher** | Cung cấp launcher cho quá trình chạy test |
| **useJUnitPlatform()** | Chỉ thị Gradle chạy các test dùng JUnit Platform, trong đó có Jupiter |

**Chú ý:** **testImplementation** là phạm vi phụ thuộc của test; Mockito không cần xuất hiện trong mã production. Hãy dùng **Gradle Wrapper** của dự án để các thành viên và CI dùng phiên bản Gradle mà dự án quy định. Cấu hình toolchain cần một JDK phù hợp được cài sẵn hoặc được Gradle cung cấp theo cấu hình của dự án; tự khai báo phiên bản trong build.gradle không đảm bảo JDK luôn có sẵn trên mọi máy.

Nếu dự án đã dùng **build.gradle.kts** (Kotlin DSL), hãy chuyển cú pháp theo Kotlin DSL thay vì chép nguyên nội dung Groovy DSL vào file đó. Ví dụ trong bài chỉ dùng một kiểu DSL để dễ đối chiếu.

## 4. Viết một service có phụ thuộc cần cô lập

Đặt nội dung sau vào **src/main/java/com/example/orders/OrderService.java**:

~~~java
package com.example.orders;

import java.math.BigDecimal;
import java.util.Objects;

public final class OrderService {
    private final PriceCatalog catalog;
    private final PaymentGateway payments;
    private final ConfirmationSender confirmations;

    public OrderService(
            PriceCatalog catalog,
            PaymentGateway payments,
            ConfirmationSender confirmations) {
        this.catalog = Objects.requireNonNull(catalog);
        this.payments = Objects.requireNonNull(payments);
        this.confirmations = Objects.requireNonNull(confirmations);
    }

    public OrderReceipt place(OrderRequest request) {
        Objects.requireNonNull(request, "request");

        if (request.customerId() == null
                || request.customerId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid order request");
        }

        BigDecimal unitPrice = Objects.requireNonNull(
                catalog.unitPrice(request.sku()), "Unit price is required");

        BigDecimal total = unitPrice.multiply(
                BigDecimal.valueOf(request.quantity()));

        String paymentId = payments.charge(
                request.customerId(), total);

        confirmations.send(
                request.customerId(), paymentId, total);

        return new OrderReceipt(paymentId, total);
    }
}

record OrderRequest(String customerId, String sku, int quantity) {}

record OrderReceipt(String paymentId, BigDecimal total) {}

interface PriceCatalog {
    BigDecimal unitPrice(String sku);
}

interface PaymentGateway {
    String charge(String customerId, BigDecimal amount);
}

interface ConfirmationSender {
    void send(String customerId, String paymentId, BigDecimal amount);
}
~~~

**OrderService** là **system under test (SUT)**. Ba interface đại diện cho phụ thuộc bên ngoài:

- **PriceCatalog** cung cấp đơn giá. Test điều khiển giá bằng stubbing.
- **PaymentGateway** cung cấp mã thanh toán. Test chỉ kiểm tra lệnh gọi và phản hồi giả lập, không kết nối ngân hàng.
- **ConfirmationSender** có tác dụng phụ gửi xác nhận. Test verify yêu cầu gửi, không thực sự gửi thông báo.

Ví dụ tập trung vào công cụ chạy test và cách cô lập phụ thuộc; ứng dụng thực tế phải có nghiệp vụ kiểm tra tồn kho, xử lý thanh toán bất định, giao dịch lưu đơn và cơ chế phục hồi phù hợp. Không dùng service minh họa này làm quy trình thanh toán production.

## 5. Tạo bài test JUnit 5 và Mockito

Đặt nội dung sau vào **src/test/java/com/example/orders/OrderServiceTest.java**:

~~~java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderServiceTest {
    @Mock PriceCatalog catalog;
    @Mock PaymentGateway payments;
    @Mock ConfirmationSender confirmations;

    @Test
    void chargesAndNotifiesWithCalculatedTotal() {
        // Arrange: dữ liệu phản hồi được kiểm soát.
        when(catalog.unitPrice("BOOK-1"))
                .thenReturn(new BigDecimal("12.50"));
        when(payments.charge(
                "CUS-9", new BigDecimal("25.00")))
                .thenReturn("TX-17");

        OrderService service = new OrderService(
                catalog, payments, confirmations);

        // Act: chạy logic thật của lớp đang kiểm thử.
        OrderReceipt actual = service.place(
                new OrderRequest("CUS-9", "BOOK-1", 2));

        // Assert: kiểm tra kết quả và tương tác nghiệp vụ.
        assertEquals(
                new OrderReceipt("TX-17", new BigDecimal("25.00")),
                actual);

        verify(payments).charge(
                "CUS-9", new BigDecimal("25.00"));

        verify(confirmations).send(
                "CUS-9", "TX-17", new BigDecimal("25.00"));
    }
}
~~~

Đây là **cùng một phương thức test** mà ta sẽ gọi từ IDE và Gradle. Dòng **@Test** cho JUnit Jupiter biết đây là phương thức kiểm thử. **@ExtendWith(MockitoExtension.class)** quản lý các field **@Mock** và vòng đời mock cho bài test.

Test làm ba việc có chủ đích:

1. **Stubbing**: PriceCatalog trả **12.50**, PaymentGateway trả **TX-17**. Phản hồi xác định nên không phụ thuộc mạng hay dữ liệu thật.
2. **Assertion trạng thái/kết quả**: số lượng **2** nhân đơn giá **12.50** phải thành **25.00**, và receipt chứa mã giao dịch **TX-17**.
3. **Verify tương tác quan trọng**: OrderService yêu cầu thu **25.00** cho đúng khách và yêu cầu gửi xác nhận với đúng dữ liệu.

**BigDecimal** được so bằng **equals** trong ví dụ, nên lưu ý cả *scale*. Với dữ liệu này, phép nhân **12.50 × 2** tạo **25.00**, trùng scale của giá trị expected. Trong ứng dụng cần so giá trị số bất kể scale, cân nhắc **compareTo(...) == 0** và quy tắc làm tròn tiền phù hợp.

**Không** verify mọi lời gọi chỉ để tăng số assertion. Việc xác nhận tổng tiền thanh toán và nội dung xác nhận là những tương tác phản ánh quy tắc nghiệp vụ; kiểm tra chi tiết nội bộ không cần thiết có thể khiến test dễ vỡ khi refactor.

## 6. Chạy một phương thức test từ IDE

Các IDE Java hiện đại đều có cách chạy JUnit test trực tiếp. Dưới đây là thao tác điển hình trên **IntelliJ IDEA**; tên menu có thể khác theo phiên bản.

1. Mở thư mục gốc dự án chứa **build.gradle** như một dự án Gradle.
2. Đợi IDE đồng bộ mô hình Gradle và tải JUnit/Mockito. Kiểm tra IDE nhận ra **src/test/java** là nguồn test.
3. Mở **OrderServiceTest.java**.
4. Nhấn biểu tượng chạy cạnh phương thức **chargesAndNotifiesWithCalculatedTotal()**.
5. Chọn **Run 'chargesAndNotifiesWithCalculatedTotal()'**. Tránh chọn cả lớp nếu muốn so sánh đúng một phương thức.
6. Quan sát cửa sổ **Run/Test Results**: tên phương thức, trạng thái passed/failed, thời gian chạy, stack trace nếu có.

Ở **Eclipse** (có hỗ trợ dự án Gradle và JUnit 5) hoặc **VS Code** (với tiện ích Java Test Runner phù hợp), có thể chạy phương thức bằng menu **Run Test** tương ứng. Điều quan trọng là kiểm tra runner đã nhận đúng phương thức **@Test** và đúng các dependency từ mô hình Gradle.

### 6.1. Test runner của IDE và chế độ ủy quyền cho Gradle

Trong IntelliJ IDEA, phần cài đặt Gradle thường có lựa chọn tương tự **Run tests using: IntelliJ IDEA** hoặc **Gradle** tại **Settings → Build, Execution, Deployment → Build Tools → Gradle**. Tên và vị trí có thể khác giữa các bản IDE.

| Cách chạy | Ai điều phối việc thực thi? | Khi nào hữu ích? |
| --- | --- | --- |
| **IDE test runner** | IDE tạo classpath/test process dựa trên cấu hình dự án đã import | Chạy/debug nhanh trong lúc viết code |
| **IDE delegated to Gradle** | IDE gọi tác vụ Gradle để chạy test | Đối chiếu sát với hành vi Gradle CLI và build |
| **Gradle CLI** | Gradle Wrapper thực thi tác vụ **test** | Kiểm chứng cục bộ như pipeline CI |

Dù chọn runner nào, test vẫn phải được Jupiter nhận diện và thực thi. Nếu kết quả khác nhau giữa IDE runner và Gradle CLI, hãy so sánh JDK, phụ thuộc, biến môi trường, working directory, JVM arguments và cách IDE đồng bộ Gradle.

**Lưu ý quan trọng:** chạy IDE ở chế độ ủy quyền cho Gradle giúp giảm sai khác về cách thực thi nhưng không tự động loại bỏ mọi khác biệt cấu hình môi trường.

## 7. Chạy chính phương thức đó bằng Gradle Wrapper

Mở terminal tại **thư mục gốc dự án**, tức nơi có **gradlew.bat** và **build.gradle**.

### 7.1. Trên Windows PowerShell

~~~powershell
.\gradlew.bat test --tests "com.example.orders.OrderServiceTest.chargesAndNotifiesWithCalculatedTotal"
~~~

### 7.2. Trên macOS/Linux

~~~bash
./gradlew test --tests 'com.example.orders.OrderServiceTest.chargesAndNotifiesWithCalculatedTotal'
~~~

Trong hai lệnh, **test** là tác vụ Gradle; **--tests** chọn một phương thức theo tên lớp đầy đủ. Chuỗi đằng sau phải khớp với package, tên lớp và tên phương thức đang có trong code. Tên đầy đủ tránh chọn nhầm bài test có tên phương thức giống nhau ở package khác.

Nếu muốn chạy **cả lớp test**, bỏ phần tên phương thức:

~~~powershell
.\gradlew.bat test --tests "com.example.orders.OrderServiceTest"
~~~

Nếu muốn chạy **toàn bộ unit test trong source set mặc định**:

~~~powershell
.\gradlew.bat test
~~~

Kết quả thành công có thể xuất hiện theo dạng:

~~~text
> Task :compileJava
> Task :compileTestJava
> Task :test

BUILD SUCCESSFUL
~~~

Đây chỉ là **hình thức output minh họa**. Dòng cụ thể, thông tin cache, số lượng tác vụ và thời gian phụ thuộc dự án, phiên bản Gradle và những gì đã được biên dịch. Khi test thất bại, tác vụ **:test** thường thất bại, build trả mã thoát khác 0 và hiển thị đường dẫn đến báo cáo kiểm thử.

### 7.3. Xác minh test thực sự được thực thi

Gradle có cơ chế theo dõi input/output. Nếu không có gì thay đổi, tác vụ **test** có thể hiện **UP-TO-DATE** hoặc **FROM-CACHE**. Khi đó kết quả đã được dùng lại; không thể chỉ nhìn dòng **BUILD SUCCESSFUL** rồi khẳng định phương thức test vừa được thực thi ở lần gọi hiện tại.

Để buộc Gradle chạy lại trong lúc đối chiếu, dùng:

~~~powershell
.\gradlew.bat test --tests "com.example.orders.OrderServiceTest.chargesAndNotifiesWithCalculatedTotal" --rerun-tasks
~~~

**--rerun-tasks** buộc các tác vụ trong lệnh chạy lại dù đầu vào không thay đổi. Không cần dùng tùy chọn này cho mọi lần chạy thường ngày; nó phù hợp khi bạn đang xác minh một phương thức có thực sự chạy hay đang bị cơ chế cache bỏ qua.

Để xem thông tin nhiều hơn về quá trình thực thi, có thể thêm **--info**; khi cần tìm nguyên nhân lỗi trong build script hoặc plugin, dùng **--stacktrace**. Các tùy chọn này hỗ trợ chẩn đoán nhưng không sửa lỗi cấu hình thay cho bạn.

## 8. Đối chiếu kết quả từ hai môi trường

Sau khi chạy bằng IDE và Gradle, hãy ghi lại **định danh test, trạng thái và bằng chứng** thay vì chỉ so hai biểu tượng màu xanh.

| Tiêu chí | IDE | Gradle CLI | Kết luận mong đợi |
| --- | --- | --- | --- |
| Tên lớp và phương thức | **OrderServiceTest.chargesAndNotifiesWithCalculatedTotal** | Cùng FQCN trong **--tests** | Cùng bài test |
| Test engine | JUnit Jupiter | JUnit Platform chạy Jupiter | Cùng ngữ nghĩa **@Test** |
| Test double | MockitoExtension tạo **@Mock** | MockitoExtension tạo **@Mock** | Cùng stubbing và verify |
| Assertion nghiệp vụ | Receipt **TX-17**, tổng **25.00** | Cùng expectation | Cùng kết quả pass |
| Tương tác | Charge đúng tiền, send đúng dữ liệu | Cùng verify | Cùng hợp đồng nghiệp vụ |
| Môi trường chạy | JDK/classpath do IDE hoặc Gradle tạo | JDK/classpath của Gradle | Cần kiểm tra nếu khác biệt |

Một kết quả đáng tin cậy không chỉ là “IDE xanh và Gradle xanh”, mà còn là **cùng test thật sự được chạy** và các assertion của nó đều được thực thi.

### 8.1. Tìm báo cáo Gradle

Với dự án Gradle Java thông thường, tác vụ **test** tạo báo cáo tại:

~~~text
build/
├── reports/
│   └── tests/
│       └── test/
│           └── index.html
└── test-results/
    └── test/
        └── TEST-com.example.orders.OrderServiceTest.xml
~~~

Đường dẫn XML nêu trên là tên thường gặp cho một lớp test trong cấu hình mặc định; cấu hình report hoặc plugin của dự án có thể thay đổi đường dẫn và tên tệp.

Báo cáo HTML hữu ích để xem lớp, số test, số test lỗi và stack trace. Báo cáo XML hữu ích cho CI và các công cụ tổng hợp kết quả tự động.

### 8.2. Nếu hai cách chạy cho kết quả khác nhau

Giữ cùng mã nguồn, cùng câu lệnh chọn test và kiểm tra từng thành phần theo thứ tự:

1. IDE có import dự án từ **build.gradle** mới nhất chưa?
2. IDE đang dùng runner riêng hay đang ủy quyền cho Gradle?
3. Hai cách chạy có cùng JDK, phụ thuộc và JUnit Platform không?
4. Có biến môi trường, system property, đường dẫn file, locale, timezone hoặc working directory làm thay đổi logic không?
5. Test có vô tình gọi DB, HTTP, đồng hồ hệ thống hoặc dùng trạng thái static chia sẻ không?
6. Gradle có thực thi test ở lần chạy hiện tại không, hay **UP-TO-DATE/FROM-CACHE**?
7. Có chọn đúng phương thức hay chỉ chạy một lớp, một bộ lọc khác, hoặc không tìm thấy test nào?

Nếu lỗi đến từ phụ thuộc thật không ổn định, xem lại việc cô lập trong unit test. Nếu lỗi đến từ cấu hình chạy, sửa môi trường hoặc thiết lập build thay vì thêm stubbing tùy tiện.

## 9. Thử nghiệm một thất bại có kiểm soát

Để kiểm tra hai runner đều phát hiện assertion failure, thực hiện bài tập nhỏ trên **cùng phương thức test**:

1. Lưu mã test hiện tại hoặc sử dụng chức năng Undo của IDE để có thể khôi phục.
2. Tạm thay expected paymentId trong assertion của receipt từ **"TX-17"** thành **"TX-99"**, giữ nguyên stubbing và mã service.
3. Chạy riêng phương thức test trong IDE. Quan sát assertion failure: expected **TX-99**, actual **TX-17**.
4. Chạy lại cùng phương thức bằng Gradle với **--rerun-tasks**. Quan sát tác vụ **test** thất bại và tìm stack trace tại dòng assertion.
5. Khôi phục expected thành **"TX-17"** rồi chạy lại; cả hai cách phải pass.

Ví dụ thay đổi tạm thời:

~~~java
assertEquals(
        new OrderReceipt("TX-99", new BigDecimal("25.00")),
        actual);
~~~

Đây là một thao tác **cố tình làm test fail** để kiểm tra khả năng báo lỗi. Không giữ giá trị expected sai trong bản nộp cuối. Ngoài ra, test vẫn dùng mock nên không phát sinh giao dịch hay email thật khi thực hành.

Một bài tập nâng cao: tạm thay đổi tổng tiền mà OrderService truyền vào **PaymentGateway**. Khi đó, tùy mức thay đổi, stubbing có thể không khớp và mock trả giá trị mặc định; assertion receipt hoặc verify tương tác sẽ phát hiện khác biệt. Điều này cho thấy bài test bảo vệ hành vi nghiệp vụ, chứ không chỉ kiểm tra khả năng tìm thấy phương thức test.

## 10. Lỗi thường gặp khi chạy từ IDE và Gradle

| Dấu hiệu | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| IDE không hiện nút Run cạnh phương thức | Chưa nhận test source root, chưa import JUnit hoặc annotation **@Test** sai | Kiểm tra **src/test/java**, package, import **org.junit.jupiter.api.Test**, đồng bộ lại Gradle |
| Gradle báo không tìm thấy test theo **--tests** | Sai tên package/lớp/phương thức, sai bộ lọc hoặc test chưa được biên dịch | Đối chiếu FQCN với khai báo Java; chạy cả lớp để khoanh vùng |
| Test chạy bằng IDE nhưng Gradle không nhận JUnit 5 | Thiếu **useJUnitPlatform()** hoặc thiếu phụ thuộc JUnit phù hợp | Kiểm tra build.gradle và Gradle test task |
| **MockitoExtension** không tìm thấy | Thiếu **mockito-junit-jupiter** trong test classpath | Bổ sung dependency và đồng bộ project |
| **@Mock** là null | MockitoExtension không được đăng ký hoặc mock không được khởi tạo | Thêm đúng **@ExtendWith(MockitoExtension.class)** |
| Gradle không biên dịch được record | JDK dùng để biên dịch không phù hợp với cú pháp Java | Kiểm tra Java toolchain và Gradle/JDK hỗ trợ |
| IDE pass, Gradle fail vì đường dẫn file | Test phụ thuộc working directory | Dùng test fixture/resource từ classpath thay cho đường dẫn tương đối tùy runner |
| Kết quả khác nhau theo thời gian hoặc máy | Đọc đồng hồ, random, env hoặc trạng thái toàn cục | Tiêm **Clock**, ID generator, cấu hình bất biến hoặc cô lập phụ thuộc |
| Gradle báo **UP-TO-DATE** | Đầu vào không đổi nên kết quả tác vụ được dùng lại | Dùng **--rerun-tasks** nếu cần chứng minh test vừa chạy |
| **UnnecessaryStubbingException** | Mockito phát hiện stub không được dùng trong test | Đặt stubbing đúng nhánh cần kiểm tra; không che lỗi bằng cấu hình lenient đại trà |
| Test pass nhưng không kiểm tra điều quan trọng | Mock trả giá trị tự cấu hình, assertion quá ít hoặc matcher quá rộng | Assert kết quả và verify đối số thật sự có ý nghĩa nghiệp vụ |

### 10.1. Thực hành chẩn đoán có trình tự

Nếu IDE pass nhưng CLI fail, nên làm từ điều dễ xác minh nhất:

- **Đầu tiên**, kiểm tra đúng tên test trong IDE và **--tests**. Sai test thì việc so sánh không có ý nghĩa.
- **Tiếp theo**, đồng bộ dự án Gradle và kiểm tra runner/JDK. Dùng **--rerun-tasks** để xác minh Gradle đã chạy lại test.
- **Sau đó**, đọc stack trace của assertion hoặc lỗi khởi tạo. Phân biệt **lỗi test logic**, **lỗi thiếu dependency**, và **lỗi môi trường**.
- **Cuối cùng**, sửa nguyên nhân phù hợp: sửa assertion nếu kỳ vọng sai; sửa service nếu hành vi sai; sửa cấu hình nếu test engine không khởi chạy; thay phụ thuộc thật nếu unit test bị phụ thuộc I/O.

Tránh “chữa” một lỗi cấu hình runner bằng việc bỏ verify hoặc nới rộng matcher thành **any()**. Cách đó có thể làm bài test xanh nhưng che mất lỗi dữ liệu đầu vào.

## 11. Quy trình làm việc khuyến nghị khi phát triển và review

Một quy trình nhất quán có thể áp dụng cho unit test Java dùng Mockito:

1. Viết hoặc sửa một hành vi nghiệp vụ trong SUT.
2. Chạy **đúng phương thức test** bằng IDE để có vòng phản hồi nhanh và debug khi cần.
3. Xác nhận test cô lập phụ thuộc thật, có assertion kết quả và verify các tương tác nghiệp vụ quan trọng.
4. Chạy cùng phương thức bằng **Gradle Wrapper --tests**; khi cần bảo đảm nó được thực thi lại, thêm **--rerun-tasks**.
5. Trước khi gửi thay đổi, chạy cả lớp hoặc toàn bộ tác vụ **test** tùy phạm vi ảnh hưởng.
6. Xem báo cáo Gradle nếu có lỗi; sửa nguyên nhân thay vì vô hiệu hóa test.
7. Để CI chạy qua Gradle Wrapper với cấu hình dự án đã kiểm soát. Khi test thất bại trên CI, dùng tên test và báo cáo để tái hiện cục bộ.

Điểm thiết kế quan trọng của module mocking: **cùng một unit test** chỉ đáng tin khi các phụ thuộc được cô lập hợp lý. Mockito giúp đưa ra phản hồi xác định và xác minh hành động quan trọng; JUnit Jupiter thực thi assertion; IDE và Gradle là hai con đường để chạy chính bài test đó. Một test được thiết kế theo hợp đồng nghiệp vụ sẽ có khả năng sống sót tốt hơn khi refactor phần triển khai bên trong.

## 12. Bài tập thực hành và tự đánh giá

**Bài tập 1 — Chạy trùng khớp.** Tạo dự án theo cấu trúc trong bài, chạy **chargesAndNotifiesWithCalculatedTotal** từ IDE và Gradle CLI. Ghi lại tên test, trạng thái và đường dẫn báo cáo. Xác minh đây đúng là cùng một phương thức.

**Bài tập 2 — Cố tình làm đỏ.** Đổi expected paymentId thành **TX-99**, chạy lại ở cả hai môi trường, đọc thông báo expected/actual. Khôi phục và xác nhận cả hai trở lại trạng thái pass.

**Bài tập 3 — Chọn phạm vi.** Chạy một phương thức bằng **--tests**, rồi chạy cả lớp, cuối cùng chạy toàn bộ tác vụ **test**. Quan sát số lượng test thực thi và giải thích tại sao các phạm vi khác nhau.

**Bài tập 4 — Kiểm tra cache.** Chạy cùng một lệnh hai lần, quan sát trạng thái **UP-TO-DATE/FROM-CACHE** nếu xuất hiện. Sau đó thêm **--rerun-tasks** và giải thích khác biệt giữa “build thành công” và “test vừa được chạy lại”.

**Bài tập 5 — Điều tra sai lệch.** Giả sử IDE chạy JUnit Jupiter thành công nhưng Gradle báo không tìm thấy test. Xác định ba thông tin sẽ kiểm tra đầu tiên và cách dùng chúng để định vị lỗi.

**Bài tập 6 — Củng cố Mockito.** Thay phần xác minh **ConfirmationSender** bằng **ArgumentCaptor<BigDecimal>** để lấy tổng tiền thực sự được gửi; so giá trị này với **25.00**. Giải thích khi nào captor hữu ích hơn so đối số trực tiếp và vì sao không cần kiểm tra mọi lời gọi nội bộ.

Ví dụ mở rộng cho bài tập 6 (thay cho lệnh verify gửi xác nhận trong phương thức test):

~~~java
org.mockito.ArgumentCaptor<BigDecimal> amountCaptor =
        org.mockito.ArgumentCaptor.forClass(BigDecimal.class);

verify(confirmations).send(
        org.mockito.ArgumentMatchers.eq("CUS-9"),
        org.mockito.ArgumentMatchers.eq("TX-17"),
        amountCaptor.capture());

assertEquals(
        0,
        amountCaptor.getValue().compareTo(new BigDecimal("25.00")));
~~~

Dùng **eq(...)** cho hai tham số đầu vì trong cùng một lời gọi Mockito, các tham số cần được khai báo matcher nhất quán khi đã dùng **capture()**. **ArgumentCaptor** hữu ích nhất khi bạn cần kiểm tra dữ liệu SUT tự tạo và truyền ra ngoài. Trong test đơn giản này, **verify** với đối số trực tiếp vẫn rõ ràng và hoàn toàn đủ.

### Checklist cuối bài

- [ ] File nguồn thuộc **src/main/java**, file JUnit test thuộc **src/test/java**.
- [ ] **build.gradle** khai báo JUnit Jupiter, Mockito và **useJUnitPlatform()**.
- [ ] IDE nhận diện đúng **@Test** và **@ExtendWith(MockitoExtension.class)**.
- [ ] Chạy đúng **OrderServiceTest.chargesAndNotifiesWithCalculatedTotal** từ IDE.
- [ ] Chạy cùng phương thức qua **Gradle Wrapper test --tests**.
- [ ] Hiểu khi nào Gradle chỉ dùng lại kết quả tác vụ và cách dùng **--rerun-tasks**.
- [ ] Kiểm tra được assertion và verify; test không truy cập thanh toán hoặc email thật.
- [ ] Biết tìm báo cáo HTML/XML và điều tra khác biệt giữa IDE, CLI và CI.

Khi hoàn thành những bước này, bạn đã có một cách chạy và kiểm chứng **cùng một bài unit test Java sử dụng Mockito** từ môi trường phát triển cá nhân đến công cụ build. Khả năng tái hiện đáng tin cậy đến từ cả cấu hình test runner lẫn việc thiết kế test cô lập phụ thuộc, dùng stubbing và kiểm thử tương tác vừa đủ.
