# JUnit Platform, test engine và công cụ khởi chạy liên hệ thế nào

Khi chạy test Java bằng IDE, Gradle, Maven hoặc dòng lệnh, người học thường thấy cùng một test class có thể được thực thi từ nhiều nơi. Điều này dễ tạo cảm giác rằng IDE hoặc build tool trực tiếp hiểu annotation `@Test` và tự chạy từng method. Trong kiến trúc JUnit hiện đại, việc khám phá và thực thi test được phân chia giữa **JUnit Platform**, **TestEngine** và **công cụ khởi chạy (launcher client hoặc test runner integration)**.

Có thể hình dung ba vai trò chính như sau:

- **JUnit Platform** cung cấp nền tảng và hợp đồng để khám phá, lập kế hoạch, điều phối thực thi test và báo sự kiện.
- **TestEngine** hiểu một mô hình test cụ thể, tìm test phù hợp và thực thi chúng. Ví dụ, Jupiter Engine chạy test viết bằng JUnit Jupiter; Vintage Engine hỗ trợ test JUnit 3/4.
- **Công cụ khởi chạy** như IDE, Gradle, Maven Surefire hoặc ConsoleLauncher tạo yêu cầu chạy, gọi JUnit Platform Launcher và hiển thị kết quả theo cách phù hợp với môi trường đó.

Ba thành phần phối hợp để một lệnh như `./gradlew test` có thể tìm đúng test, chọn engine tương ứng, chạy test và trả kết quả về CI. Hiểu ranh giới này giúp chẩn đoán các lỗi như “không tìm thấy test”, “engine không được nạp”, “IDE chạy được nhưng CI không chạy” hoặc “test compile thành công nhưng không được thực thi”.

## 1. Kiến trúc tổng quan

JUnit được tổ chức thành các thành phần có trách nhiệm riêng. Trong cách gọi quen thuộc của JUnit 5, **JUnit Platform** là lớp nền, **JUnit Jupiter** là mô hình lập trình test thế hệ mới, còn **JUnit Vintage** hỗ trợ chạy test JUnit cũ trên nền Platform. TestEngine là điểm mở rộng để Platform có thể chạy nhiều mô hình test khác nhau.

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| JUnit Platform | Hạ tầng chung cho discovery, execution, test plan, listener và tích hợp công cụ | Platform Launcher, Engine API, ConsoleLauncher |
| TestEngine | Plugin hiểu một framework hoặc mô hình test và thực hiện discovery/execution | Jupiter Engine, Vintage Engine, engine của bên thứ ba |
| Launcher | API điều phối các engine theo một discovery request và gửi sự kiện thực thi | `Launcher`, `LauncherFactory`, `LauncherDiscoveryRequest` |
| Công cụ khởi chạy/tích hợp | Cung cấp lựa chọn test, cấu hình, lệnh chạy, giao diện và báo cáo | IntelliJ IDEA, Eclipse, Gradle Test, Maven Surefire, ConsoleLauncher |
| Test API | Annotation và API mà người viết test sử dụng | `@Test`, `@BeforeEach`, `Assertions`, `@ParameterizedTest` |

Điểm cần nhớ: `@Test` thuộc API của Jupiter; Jupiter Engine hiểu annotation này. Platform Launcher không tự diễn giải toàn bộ annotation của từng framework. Launcher gửi yêu cầu tới các engine đã được phát hiện; mỗi engine xử lý phần test thuộc mô hình mà nó hỗ trợ.

## 2. JUnit Platform: lớp nền chung

JUnit Platform là nền tảng để các công cụ bên ngoài giao tiếp với test engine. Nó định nghĩa những hợp đồng quan trọng để test có thể được khám phá và thực thi nhất quán từ IDE, build tool hoặc chương trình Java.

Các phần thường gặp của Platform gồm:

- **TestEngine API:** hợp đồng mà engine triển khai để đăng ký với Platform, khám phá test và thực thi cây descriptor.
- **Launcher API:** API mà công cụ khởi chạy hoặc ứng dụng tích hợp sử dụng để gửi discovery request, tạo test plan và điều phối execution.
- **ConsoleLauncher:** giao diện dòng lệnh để khám phá và chạy test qua Platform.
- **Suite support:** cơ chế khai báo và chạy test suite thông qua Platform, thường được cung cấp bởi suite engine và các annotation suite tương ứng.
- **Reporting và listener API:** cấu trúc sự kiện và dữ liệu để công cụ thu thập trạng thái test, lỗi, thông tin báo cáo và kết quả tổng hợp.

Platform giúp IDE và build tool không phải tự xây một cơ chế riêng cho từng framework test. Khi có engine tương thích, công cụ có thể sử dụng cùng một hợp đồng để khám phá và chạy test.

Platform không thay thế test framework. Nó cung cấp lớp điều phối và tích hợp; quy tắc như `@BeforeEach`, `@ParameterizedTest`, extension model hay cách diễn giải assertion của Jupiter thuộc API và engine của Jupiter.

## 3. TestEngine: plugin hiểu và chạy một mô hình test

**TestEngine** là điểm mở rộng trung tâm của JUnit Platform. Mỗi engine chịu trách nhiệm nhận diện test thuộc mô hình của nó, tạo cây mô tả test và thực thi các node tương ứng.

Một engine thường thực hiện hai giai đoạn:

1. **Discovery:** đọc discovery request, áp dụng selector/filter phù hợp và tạo cây `TestDescriptor` mô tả các container và test có thể chạy.
2. **Execution:** nhận một cây descriptor đã được chọn và thực thi node theo quy tắc của engine, gửi trạng thái và sự kiện về Platform.

Engine có ID riêng để Platform và công cụ có thể lọc hoặc nhận diện. Một số engine thường gặp:

| Engine | Mô hình test | Dùng khi |
|---|---|---|
| `junit-jupiter` | JUnit Jupiter | Test dùng `org.junit.jupiter.api.Test`, lifecycle annotation, parameterized test và extension model của Jupiter. |
| `junit-vintage` | JUnit 3 và JUnit 4 | Dự án còn test cũ và muốn chạy chúng thông qua JUnit Platform. |
| `junit-platform-suite` | Suite được khai báo theo JUnit Platform Suite API | Muốn gom và khởi chạy các nhóm test bằng annotation suite. |
| Engine bên thứ ba | Mô hình test riêng của framework tương ứng | Khi dự án dùng framework đã cung cấp TestEngine tương thích. |

Jupiter Engine không phải là IDE hoặc build tool. Nó là thành phần runtime thực thi test Jupiter. Tương tự, Vintage Engine không phải một bộ test case; nó là engine giúp Platform chạy test theo mô hình JUnit cũ.

Một dự án có thể có nhiều engine trên test runtime classpath. Platform có thể khám phá các engine đó trong cùng một lần chạy. Bộ lọc engine có thể giới hạn chỉ chạy Jupiter hoặc Vintage nếu công cụ và cấu hình cho phép.

## 4. Test API và engine là hai dependency khác nhau

Người viết test thường import annotation và assertion từ một API. Để test thực sự chạy được, runtime cần có engine tương ứng. Vì vậy, compile thành công chưa chắc đồng nghĩa test được khám phá và thực thi.

Ví dụ với Jupiter:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PriceCalculatorTest {
    @Test
    void appliesDiscountToEligibleOrder() {
        int total = PriceCalculator.totalAfterDiscount(100_000, 10);

        assertEquals(90_000, total);
    }
}
```

`org.junit.jupiter.api.Test` và `Assertions` là API để biên dịch test. Jupiter Engine là thành phần runtime phát hiện class/method theo quy tắc Jupiter và thực thi chúng. Dependency tổng hợp `junit-jupiter` thường được dùng để đưa các thành phần Jupiter cần thiết vào dự án; nếu cấu hình dependency tách rời, phải bảo đảm cả API lẫn engine có mặt ở đúng classpath.

Với test JUnit 4, annotation thường được import từ `org.junit.Test`. Để chạy loại test này qua Platform, dự án cần Vintage Engine cùng dependency JUnit 4 tương ứng. Chỉ thêm JUnit 4 API vào classpath không tự động khiến Jupiter Engine hiểu test JUnit 4.

## 5. Launcher: điều phối discovery và execution

**JUnit Platform Launcher** là API mà công cụ khởi chạy sử dụng để làm việc với các engine. Launcher nhận một `LauncherDiscoveryRequest`, khám phá test từ các engine có sẵn, tạo `TestPlan` và điều phối việc thực thi.

Các khái niệm chính:

- **LauncherDiscoveryRequest:** yêu cầu khám phá, chứa selectors, filters và configuration parameters.
- **DiscoverySelector:** chỉ định phạm vi cần tìm, ví dụ package, class, method hoặc unique ID.
- **PostDiscoveryFilter:** lọc các descriptor sau discovery, ví dụ theo tag hoặc loại test/container.
- **TestPlan:** mô hình cây test đã được khám phá, gồm các node có thể thực thi.
- **TestIdentifier:** định danh node trong test plan, dùng để liên kết sự kiện với container hoặc test cụ thể.
- **TestExecutionListener:** nhận các sự kiện bắt đầu, kết thúc, bỏ qua, lỗi và reporting entry.

Launcher là bộ điều phối chung. Nó không cần biết chi tiết cách Jupiter thực thi `@BeforeEach` hoặc cách một engine khác diễn giải test của riêng engine đó. Nó chuyển phần việc phù hợp tới engine và tổng hợp các sự kiện ở mức Platform.

## 6. Luồng từ lệnh chạy đến kết quả

Khi người dùng nhấn Run trong IDE hoặc chạy `gradle test`, công cụ tích hợp chuyển lựa chọn và cấu hình thành yêu cầu cho Platform. Luồng khái quát:

```mermaid
flowchart TD
    A[IDE / Gradle / Maven / ConsoleLauncher] --> B[Tạo LauncherDiscoveryRequest]
    B --> C[JUnit Platform Launcher]
    C --> D[Phát hiện TestEngine trên runtime classpath]
    D --> E[Jupiter Engine]
    D --> F[Vintage Engine]
    D --> G[Engine khác nếu có]
    E --> H[Discovery: TestDescriptor tree]
    F --> H
    G --> H
    H --> I[TestPlan sau selectors và filters]
    I --> J[Launcher điều phối execution]
    J --> K[Engine thực thi test và container]
    K --> L[TestExecutionListener nhận sự kiện]
    L --> M[IDE view / XML report / Console / CI result]
```

Các bước theo thứ tự:

1. Người dùng hoặc pipeline chọn task, class, package, tag hay method cần chạy.
2. Công cụ khởi chạy tạo discovery request với selectors, filters và cấu hình.
3. Platform tìm các engine khả dụng trên runtime classpath, thường thông qua cơ chế đăng ký engine của Java `ServiceLoader`.
4. Mỗi engine nhận phần discovery request phù hợp và trả về cây descriptor.
5. Platform tổng hợp kết quả discovery thành `TestPlan`.
6. Launcher điều phối execution; engine thực thi các container và test đã chọn.
7. Engine gửi sự kiện về Launcher; listener của công cụ thu trạng thái và lỗi.
8. Công cụ chuyển kết quả thành giao diện IDE, console output, XML report hoặc trạng thái job CI.

Sơ đồ là mô hình khái niệm. Chi tiết nội bộ như discovery theo engine, xử lý unique ID, parallel execution hoặc cách adapter nhận sự kiện phụ thuộc phiên bản Platform, engine và công cụ tích hợp.

## 7. Discovery request: chọn test nào để chạy?

Launcher không nhất thiết chạy toàn bộ test trên classpath. Nó nhận yêu cầu mô tả phạm vi và quy tắc lọc.

**Selectors** xác định nơi tìm test:

- Package selector: khám phá test trong một package.
- Class selector: khám phá một class cụ thể.
- Method selector: chọn method cụ thể.
- Unique ID selector: chọn node đã được nhận diện trong một lần discovery trước đó hoặc bởi công cụ.
- Classpath root selector: tìm test trong một vùng classpath.

**Filters** thu hẹp phạm vi đã chọn:

- Engine filter: chỉ nhận engine có ID được chỉ định hoặc loại trừ engine khác.
- Tag filter: include/exclude tag, ví dụ chỉ chạy `smoke` hoặc loại trừ `slow`.
- Class name filter: chọn class theo mẫu tên mà công cụ hỗ trợ.
- Các filter khác tùy công cụ và API.

Ví dụ, một discovery request có thể chọn package `com.example.orders` và chỉ giữ test có tag `smoke`. Engine Jupiter sau đó khám phá các test phù hợp trong package và áp dụng tag metadata theo yêu cầu.

Điều này giải thích vì sao test có thể tồn tại trong source nhưng không xuất hiện khi chạy: package selector không bao phủ class, tag bị exclude, engine bị lọc, tên class không khớp quy tắc discovery hoặc runtime classpath thiếu engine.

## 8. TestDescriptor và TestPlan

Engine mô tả cấu trúc test bằng cây `TestDescriptor`. Một descriptor có thể đại diện cho engine, class, nested container, test method hoặc một test động. Các descriptor có unique ID để nhận diện trong cây.

Platform sử dụng discovery result để tạo `TestPlan`, là góc nhìn thống nhất về các node được phát hiện. Công cụ có thể duyệt test plan để hiển thị cây test trong IDE hoặc quyết định cách báo cáo.

Phân biệt hai loại node thường gặp:

- **Container:** node chứa các node con, ví dụ engine, class test hoặc nested test class. Container có thể có lifecycle riêng và có thể báo trạng thái thực thi.
- **Test:** node đại diện cho một đơn vị kiểm thử có kết quả cuối như successful, failed hoặc aborted.

Không phải mọi container đều là test method, và số lượng container không đồng nghĩa số lượng assertion. Khi đọc báo cáo, hãy xem cả test và container failure. Ví dụ, `@BeforeAll` hoặc setup ở cấp class có thể thất bại trước khi các method test bắt đầu; công cụ có thể báo lỗi ở container class thay vì một test method cụ thể.

## 9. TestExecutionListener và kết quả thực thi

`TestExecutionListener` cho phép công cụ nhận các sự kiện trong vòng đời test plan. Các callback thường gặp gồm:

- `testPlanExecutionStarted`: bắt đầu thực thi một test plan.
- `executionStarted`: một test hoặc container bắt đầu.
- `executionSkipped`: node bị bỏ qua và có thể kèm lý do.
- `executionFinished`: node kết thúc với trạng thái và thông tin lỗi nếu có.
- `reportingEntryPublished`: engine công bố thông tin báo cáo bổ sung.
- `testPlanExecutionFinished`: toàn bộ plan kết thúc.

Trạng thái thực thi thường được biểu diễn bằng:

| Trạng thái | Ý nghĩa |
|---|---|
| `SUCCESSFUL` | Node thực thi hoàn tất thành công. |
| `FAILED` | Node thực thi thất bại; có thể kèm exception hoặc failure detail. |
| `ABORTED` | Node bị hủy có chủ đích hoặc không thể hoàn tất theo cách được engine biểu diễn. |

`ABORTED` không nên tự động được diễn giải giống `FAILED`. Ví dụ, assumption không thỏa có thể làm test bị abort theo quy tắc của framework. Công cụ báo cáo có thể ánh xạ trạng thái này sang cách hiển thị riêng; cần hiểu quy ước của báo cáo đang dùng.

Listener không nhất thiết là nơi quyết định expected result của nghiệp vụ. Nó nhận sự kiện từ engine và giúp công cụ ghi nhận kết quả. Assertion trong test và quy tắc của engine quyết định một test thành công, thất bại hay bị hủy.

## 10. Công cụ khởi chạy: IDE, Gradle, Maven và ConsoleLauncher

Các công cụ này có thể khởi chạy cùng một test qua Platform nhưng khác nhau về cách cấu hình, lựa chọn test và trình bày kết quả.

| Công cụ | Vai trò trong luồng chạy | Khi thường dùng |
|---|---|---|
| IntelliJ IDEA / Eclipse | Tích hợp test runner trong IDE, cho phép chạy class/method/tag và xem kết quả tương tác | Phát triển và debug cục bộ. |
| Gradle Test task | Build tool adapter cấu hình test runtime, lựa chọn engine/filter và tạo report | Build, CI và chạy test theo task. |
| Maven Surefire | Plugin thực thi test trong Maven lifecycle và tích hợp báo cáo | Build Maven và CI. |
| Maven Failsafe | Plugin thường dùng cho integration test ở các phase integration-test/verify | Tách integration test khỏi unit test trong Maven lifecycle. |
| ConsoleLauncher | Giao diện dòng lệnh của JUnit Platform | Chạy trực tiếp từ terminal hoặc script. |
| Launcher API trong code | Chương trình Java tự tạo request, gọi Launcher và nhận listener event | Công cụ test nội bộ hoặc tích hợp đặc thù. |

IDE và build tool không phải engine. Chúng là client hoặc adapter của Platform. ConsoleLauncher cũng không phải một engine; nó là ứng dụng dòng lệnh sử dụng Launcher API.

Một điểm vận hành quan trọng là classpath runtime có thể khác giữa IDE và CI. IDE có thể tự cấu hình test runtime, trong khi build tool dùng dependency scope hoặc plugin riêng. Vì vậy, “IDE chạy được” chưa chứng minh pipeline có đủ engine và launcher dependency.

## 11. Cấu hình dependency cho Gradle

Với Gradle, cần có API và engine của framework muốn chạy, đồng thời dùng phiên bản tương thích giữa các thành phần JUnit. BOM giúp quản lý các phiên bản cùng dòng.

Ví dụ với Gradle Kotlin DSL:

```kotlin
dependencies {
    testImplementation(platform("org.junit:junit-bom:$junitVersion"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
```

`junitVersion` nên được khai báo tập trung trong version catalog hoặc `gradle.properties` theo chính sách dự án. `useJUnitPlatform()` yêu cầu Gradle Test task sử dụng JUnit Platform. Dependency launcher runtime giúp tích hợp có đủ thành phần Launcher phù hợp; kiểm tra hướng dẫn của phiên bản Gradle đang dùng vì một số phiên bản hoặc plugin có thể tự cung cấp/điều phối dependency này.

Nếu dự án cần chạy test JUnit 4 qua Platform, thêm Vintage Engine và JUnit 4 vào test runtime/compile classpath theo cách quản lý dependency của dự án:

```kotlin
dependencies {
    testImplementation("junit:junit:4.13.2")
    testRuntimeOnly("org.junit.vintage:junit-vintage-engine")
}
```

Ví dụ trên giả định BOM đã được khai báo ở phần dependency trước. Giữ phiên bản Vintage tương thích với JUnit Platform/JUnit BOM đang dùng; không trộn các phiên bản tùy ý.

## 12. Cấu hình dependency cho Maven

Với Maven, khai báo JUnit Jupiter API/engine qua dependency tổng hợp hoặc các artifact tương ứng, sau đó dùng phiên bản Surefire tương thích với JUnit Platform.

Ví dụ cấu hình cơ bản:

```xml
<properties>
    <junit.version>YOUR_JUNIT_VERSION</junit.version>
    <maven-surefire.version>YOUR_SUREFIRE_VERSION</maven-surefire.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-bom</artifactId>
            <version>${junit.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>${maven-surefire.version}</version>
        </plugin>
    </plugins>
</build>
```

Thay các placeholder bằng phiên bản đã được dự án chọn và xác nhận tương thích. Với integration test, Maven Failsafe thường được cấu hình riêng để chạy ở các phase phù hợp. Nếu cần test JUnit 4, khai báo JUnit 4 và Vintage Engine trong scope phù hợp; không kỳ vọng Jupiter Engine tự chạy test cũ.

Không nên sao chép số phiên bản từ một dự án khác mà không kiểm tra yêu cầu Java, Gradle/Maven, engine và plugin. Dùng BOM hoặc version catalog để tránh Platform, Jupiter và Vintage bị lệch phiên bản ngoài ý muốn.

## 13. Chạy test qua ConsoleLauncher

ConsoleLauncher cung cấp giao diện CLI trên JUnit Platform. Nó hữu ích khi muốn kiểm tra discovery và execution mà không phụ thuộc vào giao diện IDE.

Ví dụ lệnh khái niệm:

```bash
java -jar junit-platform-console-standalone.jar execute \
  --select-package com.example.orders \
  --include-tag smoke \
  --details tree
```

Tên file JAR ở đây là placeholder; dùng artifact/version phù hợp với dự án. ConsoleLauncher cần có engine muốn chạy trên runtime classpath hoặc trong gói standalone tương ứng. `--select-package` chọn phạm vi discovery; `--include-tag` lọc theo tag; `--details tree` yêu cầu hiển thị cây kết quả ở mức chi tiết phù hợp với phiên bản ConsoleLauncher.

CLI giúp tách lỗi tích hợp IDE khỏi lỗi discovery/runtime của Platform. Nếu chạy bằng ConsoleLauncher cũng không thấy test, hãy kiểm tra selectors, engine dependency, classpath và tag trước khi điều tra logic test.

## 14. Gọi Launcher API từ chương trình Java

Một chương trình Java có thể tự tạo discovery request, gọi Launcher và đăng ký listener. Cách này thường dùng khi xây dựng công cụ test nội bộ hoặc cần tích hợp kết quả vào một hệ thống riêng.

Ví dụ với một class Jupiter:

```java
import org.junit.platform.launcher.Launcher;
import org.junit.platform.launcher.LauncherDiscoveryRequest;
import org.junit.platform.launcher.LauncherFactory;
import org.junit.platform.launcher.LauncherSession;
import org.junit.platform.launcher.core.LauncherDiscoveryRequestBuilder;
import org.junit.platform.launcher.listeners.SummaryGeneratingListener;

import java.io.PrintWriter;

import static org.junit.platform.engine.discovery.DiscoverySelectors.selectClass;
import static org.junit.platform.launcher.TagFilter.includeTags;

public class TestLauncherExample {
    public static void main(String[] args) {
        LauncherDiscoveryRequest request = LauncherDiscoveryRequestBuilder.request()
            .selectors(selectClass("com.example.orders.PriceCalculatorTest"))
            .filters(includeTags("smoke"))
            .build();

        try (LauncherSession session = LauncherFactory.openSession()) {
            Launcher launcher = session.getLauncher();
            SummaryGeneratingListener listener = new SummaryGeneratingListener();
            launcher.registerTestExecutionListeners(listener);
            launcher.execute(request);

            var summary = listener.getSummary();
            summary.printTo(new PrintWriter(System.out, true));
            summary.printFailuresTo(new PrintWriter(System.err, true));
        }
    }
}
```

Chương trình cần có `junit-platform-launcher`, engine tương ứng và test classes trên runtime classpath. Các static import selector/filter được cung cấp bởi Platform Engine/Launcher API tương ứng. Trong ứng dụng tích hợp thực tế, nên quản lý `LauncherSession` nếu cần vòng đời session và tài nguyên discovery được kiểm soát; không tạo launcher/session lặp lại tùy tiện mà không đóng tài nguyên theo API của phiên bản đang dùng.

Ví dụ này minh họa API điều phối. Trong phần lớn dự án ứng dụng, hãy để Gradle, Maven hoặc IDE thực hiện việc khởi chạy; chỉ tự gọi Launcher khi có nhu cầu tích hợp cụ thể.

## 15. LauncherSession và vòng đời tài nguyên

`LauncherSession` cung cấp một phạm vi vòng đời cho các hoạt động discovery và execution liên quan. API này hữu ích với công cụ tích hợp cần khởi tạo hoặc giải phóng tài nguyên gắn với một phiên làm việc của launcher.

Phân biệt:

- **Launcher:** đối tượng điều phối discovery và execution.
- **LauncherSession:** phạm vi quản lý vòng đời launcher session và các listener liên quan.
- **TestPlan:** mô hình test được khám phá cho một yêu cầu chạy cụ thể.
- **TestExecutionListener:** nhận sự kiện của quá trình thực thi plan.

Không nên nhầm `LauncherSession` với lifecycle của test class hoặc test method. `@BeforeAll`, `@BeforeEach`, `@AfterEach` và `@AfterAll` thuộc lifecycle model của Jupiter Engine; LauncherSession thuộc lớp tích hợp và điều phối của Platform.

## 16. Suite Engine và việc gom nhóm test

JUnit Platform Suite Engine cho phép định nghĩa suite bằng annotation và chạy suite đó thông qua Platform. Đây là một engine có vai trò khám phá và điều phối các test được chọn vào suite.

Ví dụ:

```java
import org.junit.platform.suite.api.IncludeTags;
import org.junit.platform.suite.api.SelectPackages;
import org.junit.platform.suite.api.Suite;

@Suite
@SelectPackages("com.example.orders")
@IncludeTags("regression")
class OrderRegressionSuite {
}
```

Dự án cần dependency suite API và Suite Engine tương ứng. Suite class là entry point để gom các test theo package/tag; test bên trong vẫn được engine phù hợp như Jupiter thực thi. Suite Engine không thay thế Jupiter Engine.

## 17. Tương thích phiên bản và runtime classpath

JUnit Platform, Jupiter và Vintage được phát hành thành các artifact riêng nhưng cần phiên bản tương thích. Một số lỗi chỉ xuất hiện ở runtime vì compile classpath và test runtime classpath khác nhau.

Khi quản lý dependency:

- Dùng JUnit BOM hoặc version catalog để căn chỉnh phiên bản các artifact JUnit.
- Đảm bảo engine nằm trên test runtime classpath, không chỉ có API ở compile classpath.
- Kiểm tra Gradle/Maven plugin đủ khả năng chạy JUnit Platform.
- Tránh để nhiều phiên bản `junit-platform-*` hoặc engine cùng xuất hiện ngoài ý muốn.
- Khi nâng cấp JUnit, kiểm tra yêu cầu Java và compatibility của IDE/build plugin.
- Nếu chạy song song nhiều engine, xác định rõ engine filter và tag filter để không vô tình bỏ sót test.

Không cần thêm Vintage nếu dự án chỉ có test Jupiter. Không cần thêm Suite Engine nếu không dùng suite API. Chỉ thêm engine cho mô hình test mà dự án thực sự sử dụng.

## 18. Chẩn đoán khi test không được khám phá hoặc không chạy

Khi test không xuất hiện hoặc CI báo không có test, kiểm tra theo lớp để tìm đúng điểm đứt:

| Triệu chứng | Lớp cần kiểm tra | Câu hỏi chẩn đoán |
|---|---|---|
| Test compile nhưng không xuất hiện | Engine/runtime classpath | Jupiter/Vintage Engine có ở runtime không? |
| JUnit 4 test không được chạy | Vintage Engine | Dự án có JUnit 4 và Vintage Engine tương thích không? |
| “No tests found” | Discovery request | Selector có trỏ đúng package/class/method? Class có được compile vào test output? |
| Một số test bị bỏ qua | Filters | Tag, engine, class name hoặc method filter có loại chúng không? |
| IDE chạy được nhưng CI không chạy | Tool integration/classpath | Plugin, JDK, test task và dependency runtime có giống nhau không? |
| Không tìm thấy engine | Engine registration | Engine JAR có trên runtime classpath và có thể được phát hiện không? |
| Suite class không chạy | Suite API/engine | Có Suite API và Suite Engine tương ứng không? |
| Lỗi `NoSuchMethodError` hoặc `ClassNotFoundException` | Version alignment | Các artifact Platform/Jupiter/engine có lệch phiên bản hoặc thiếu dependency không? |
| Container/class setup fail trước test method | Engine lifecycle/test setup | Có lỗi ở `@BeforeAll`, extension hoặc container callback không? |

Một quy trình kiểm tra hữu ích:

1. Xác nhận test class được compile vào test output.
2. Xác nhận annotation import đúng framework (`org.junit.jupiter.api.Test` hay `org.junit.Test`).
3. Xem dependency tree/runtime classpath để xác nhận engine.
4. Kiểm tra task/plugin đang dùng JUnit Platform.
5. Chạy một class cụ thể bằng công cụ khác như ConsoleLauncher để tách lỗi discovery khỏi adapter.
6. Kiểm tra selectors, tag filters, engine filters và naming convention.
7. Kiểm tra report discovery và lỗi ở container/lifecycle callback.

Không nên vội sửa tên method hoặc thêm annotation ngẫu nhiên trước khi biết engine nào đang được nạp. Sai khác giữa API, engine và launcher thường là nguyên nhân gốc của việc test không được chạy.

## 19. Ví dụ xuyên suốt: cùng một suite chạy local và CI

Giả sử dự án có test Jupiter trong package `com.example.orders`, một số test JUnit 4 cũ trong `com.example.legacy` và một suite regression theo tag.

1. **Khai báo test API:** code mới dùng Jupiter API; test cũ tiếp tục dùng JUnit 4 API.
2. **Khai báo engine:** Jupiter Engine chạy test mới; Vintage Engine cho phép Platform khám phá và chạy test cũ.
3. **Cấu hình build tool:** Gradle Test task bật `useJUnitPlatform()`; dependency engine được đưa vào runtime classpath.
4. **Discovery:** người phát triển chọn package hoặc class trong IDE; CI chạy suite/tag theo task đã cấu hình.
5. **Điều phối:** Platform Launcher tạo TestPlan từ các engine có sẵn và thực thi các node được chọn.
6. **Thu sự kiện:** listener của IDE hoặc Gradle nhận test start/finish/failure và tạo giao diện hoặc XML report.
7. **Phân tích khác biệt:** nếu IDE chạy test cũ nhưng CI bỏ qua, kiểm tra Vintage Engine và runtime dependency của CI trước khi sửa test code.

Khi các lớp được cấu hình nhất quán, cùng một test suite có thể được chạy từ IDE, command line và CI mà vẫn giữ cùng ngữ nghĩa discovery/execution. Khác biệt còn lại thường nằm ở selectors, filters, môi trường, JDK hoặc cấu hình của adapter và cần được ghi nhận trong run metadata.

## 20. Những nhầm lẫn thường gặp

- **Coi JUnit Platform là một test engine:** Platform điều phối và cung cấp hợp đồng; engine mới hiểu và chạy một mô hình test cụ thể.
- **Coi Jupiter API là engine:** annotation cho phép biên dịch test; Jupiter Engine chịu trách nhiệm discovery và execution.
- **Coi IDE hoặc Gradle là engine:** chúng tích hợp với Platform Launcher và trình bày kết quả.
- **Cho rằng thêm JUnit API là đủ:** nếu thiếu engine trên runtime classpath, test có thể compile nhưng không được chạy.
- **Cho rằng Jupiter chạy được JUnit 4:** test JUnit 4 cần Vintage Engine khi chạy qua Platform.
- **Coi ConsoleLauncher là engine:** đây là giao diện CLI sử dụng Platform Launcher.
- **Nhầm TestPlan với test result:** TestPlan mô tả cây test được khám phá; kết quả xuất hiện trong sự kiện execution.
- **Chỉ kiểm tra test method:** lỗi container hoặc lifecycle setup có thể xảy ra trước khi method bắt đầu.
- **Trộn phiên bản dependency:** Platform, Jupiter, Vintage và launcher không tương thích có thể gây lỗi runtime.
- **Đổ lỗi cho test code khi selector/filter sai:** test có thể không được chọn dù code hợp lệ.

## 21. Checklist khi cấu hình và vận hành JUnit Platform

**Dependency và engine**

- [ ] Xác định test framework đang dùng: Jupiter, JUnit 4 hay framework khác.
- [ ] Có API đúng để biên dịch test.
- [ ] Có TestEngine tương ứng trên runtime classpath.
- [ ] Chỉ thêm Vintage hoặc Suite Engine khi dự án có nhu cầu.
- [ ] Căn chỉnh phiên bản bằng BOM/version catalog và kiểm tra JDK tương thích.

**Launcher và công cụ chạy**

- [ ] Gradle/Maven/IDE được cấu hình để dùng JUnit Platform khi cần.
- [ ] Launcher dependency/runtime integration phù hợp với phiên bản công cụ.
- [ ] Selector chọn đúng package/class/method.
- [ ] Tag và engine filter không loại test ngoài ý muốn.
- [ ] Có thể chạy một test cụ thể bằng công cụ độc lập khi cần chẩn đoán.

**Discovery, execution và báo cáo**

- [ ] Test được phát hiện trong TestPlan.
- [ ] Phân biệt container với test method khi đọc report.
- [ ] Listener/report ghi nhận start, finish, skip và failure.
- [ ] Lỗi setup/lifecycle ở cấp container được điều tra.
- [ ] Build, JDK, engine, config và run ID được lưu để tái lập.

Khi phân biệt rõ Platform, TestEngine và công cụ khởi chạy, việc vận hành JUnit trở nên dễ dự đoán hơn. Platform cung cấp giao thức chung, engine hiểu và thực thi loại test tương ứng, còn IDE hoặc build tool tạo yêu cầu và trình bày kết quả. Kiểm tra đúng dependency runtime, discovery request, filter và phiên bản tích hợp giúp nhóm tìm nhanh nguyên nhân test không được phát hiện, bảo đảm cùng suite có thể chạy nhất quán trên máy phát triển và CI/CD.
