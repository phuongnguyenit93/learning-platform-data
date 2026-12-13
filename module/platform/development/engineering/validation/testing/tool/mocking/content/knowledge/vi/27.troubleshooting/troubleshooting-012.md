# Lỗi khởi tạo MockMaker, Byte Buddy và Java agent

Trong chương **Chẩn đoán lỗi** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta thực hành nhận diện một nhóm lỗi khó hơn việc stubbing hay `verify` sai: Mockito **chưa khởi tạo được cơ chế tạo mock**, đặc biệt khi cần **inline mock maker**, **Byte Buddy** hoặc **Java agent** để sửa đổi bytecode lúc chạy. Khi ấy, test có thể thất bại **trước cả Arrange–Act–Assert**, dù mã Java của SUT và các expectation đều hợp lý.

Module này tập trung sử dụng **test double và Mockito** để cô lập phụ thuộc trong unit test Java: phân biệt mock, stub, fake, spy; dùng stubbing, argument matcher, `verify` và `ArgumentCaptor` vừa đủ, tránh khóa chặt chi tiết triển khai khi refactor. Với lỗi MockMaker, mục tiêu chẩn đoán cũng phải đúng tầng: **đừng sửa matcher hay thêm `lenient()` khi Mockito không thể tạo một mock ngay từ đầu**.

Các thông báo thường bắt đầu bằng những cụm như `Could not initialize plugin: interface org.mockito.plugins.MockMaker`, `Could not initialize inline Byte Buddy mock maker`, `Could not self-attach to current VM` hoặc `Java ... is not supported by the current version of Byte Buddy`. Câu đầu tiên chỉ là **triệu chứng**; chuỗi `Caused by` sâu hơn mới thường nêu nguyên nhân đủ cụ thể để xử lý.

> **Quy tắc quan trọng nhất:** xác định **test JVM**, **mock maker thực sự cần**, **phiên bản Mockito–Byte Buddy tương thích**, **khả năng instrumentation/agent của môi trường**, và **nguyên nhân gốc cuối cùng trong stack trace** trước khi thay đổi build, JVM flags hay test.

Bài tập sử dụng Java 17 và JUnit Jupiter để minh họa. Chi tiết phiên bản Java/Mockito/Byte Buddy thay đổi theo dự án; các hướng dẫn liên quan Java agent cần được kiểm tra với bộ thư viện đang sử dụng thay vì sao chép tham số từ một ví dụ bất kỳ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `MockMaker` là gì, vì sao `Mockito.mock(...)` có thể thất bại trước khi SUT chạy.
2. Phân biệt **subclass mock maker**, **inline mock maker**, Byte Buddy và **Java Instrumentation/agent** theo vai trò.
3. Đọc một chuỗi `MockitoException → MockitoInitializationException → cause kỹ thuật` và xác định điểm cần điều tra.
4. Tách lỗi tương thích bytecode/JDK với lỗi thiếu dependency, nhiều phiên bản thư viện, quyền attach hoặc môi trường JVM hạn chế.
5. Chạy các **probe test nhỏ** cho mock interface, mock class `final`, static mocking và constructor mocking để khoanh vùng.
6. Biết ý nghĩa của cảnh báo agent load động trên Java mới, đồng thời phân biệt **warning** với **test failure**.
7. Hiểu khi nào cấu hình Java agent từ lúc JVM khởi động có thể phù hợp và vì sao không nên thêm JVM flag một cách mò mẫm.
8. Đề xuất hướng thay thế bằng interface, constructor injection, `Clock` hoặc fake để tránh phụ thuộc instrumentation không cần thiết.
9. Tránh nhầm lỗi khởi tạo MockMaker với `UnnecessaryStubbingException`, `WantedButNotInvoked`, `TooManyActualInvocations` hoặc lỗi logic ứng dụng.

## 2. Bốn thành phần nằm trên một đường khởi tạo

Để Mockito tạo mock, nó cần một **MockMaker** được chọn theo cấu hình và phiên bản. Một cách nhìn đơn giản:

```mermaid
flowchart TD
    T["JUnit 5 test<br/>Mockito.mock / @Mock"] --> M["Mockito API + plugin MockMaker"]
    M --> K{"Cơ chế tạo mock"}
    K -->|"Subclass"| S["Tạo subclass/proxy phù hợp"]
    K -->|"Inline"| I["Byte Buddy instrumentation"]
    I --> J["java.lang.instrument.Instrumentation<br/>qua Java agent"]
    J --> V["JVM hỗ trợ redefine/retransform"]
    S --> O["Đối tượng mock"]
    V --> O
```

| Thành phần | Nhiệm vụ | Ví dụ lỗi có thể liên quan |
| --- | --- | --- |
| **Mockito API** | Cung cấp `mock`, `@Mock`, `when`, `verify`, `mockStatic`, `mockConstruction`. | Dùng API không có trong version đã chạy; xung đột classpath. |
| **MockMaker plugin** | Quyết định cách Mockito tạo mock cho một loại class. | Không tải được plugin, chọn maker không hỗ trợ tính năng. |
| **Byte Buddy** | Sinh, biến đổi bytecode cần thiết cho cơ chế mock. | Class file version không được hỗ trợ, dependency bị lệch/thiếu. |
| **Java agent / Instrumentation** | Cấp khả năng can thiệp bytecode ở mức JVM cho inline mocking. | JVM không cho attach hoặc agent không được nạp đúng. |
| **Test JVM và môi trường chạy** | Quy định JDK thực thi, nhà cung cấp VM, container, runtime image, startup flags. | IDE dùng JDK khác CI; attach API không có trong runtime thu gọn. |

Không phải mọi mock đều đòi **cơ chế inline**. Với interface hoặc class thông thường có thể tạo subclass, Mockito có thể hoạt động bằng cơ chế khác trong một cấu hình thích hợp. Nhưng trong nhiều bản Mockito hiện đại, **inline mock maker là lựa chọn mặc định**, nên lỗi instrumentation vẫn có thể xuất hiện ngay khi bạn chỉ gọi `mock(SomeInterface.class)` nếu plugin mặc định khởi tạo thất bại.

### Phân biệt từ vựng

- **MockMaker** là giao diện/điểm mở rộng của Mockito, không phải một “mock” mà người dùng viết cho SUT.
- **Byte Buddy** là công cụ tạo/biến đổi bytecode, không thay thế JUnit hay Mockito.
- **Java agent** là một JAR được JVM nạp để tham gia instrumentation; **agent** ở đây không phải test double, background worker hay “agent AI”.
- **Attach** là cơ chế đưa agent vào JVM đã chạy, khác với **startup agent** được truyền bằng `-javaagent` lúc khởi động.
- **Mock initialization** xảy ra trước phần lớn assertion; lỗi ở giai đoạn này không chứng minh logic nghiệp vụ sai.

## 3. Các MockMaker và khả năng khác nhau

Về mặt thiết kế, Mockito có nhiều cơ chế tạo mock. Tính khả dụng cụ thể phụ thuộc phiên bản và môi trường.

| Cơ chế | Khả năng thông thường | Giới hạn cần nhớ |
| --- | --- | --- |
| **Subclass mock maker** | Tạo mock cho nhiều interface và class có thể kế thừa. | Không thể sử dụng subclass để override một class/method `final`; không cung cấp static/constructor mocking kiểu inline. |
| **Inline mock maker** | Có thể mock nhiều class/method `final`, đồng thời hỗ trợ `mockStatic` và `mockConstruction` trong điều kiện phù hợp. | Cần instrumentation; không có nghĩa mock được mọi class JVM, native/VM intrinsic hoặc static initializer. |
| **Proxy-based mock maker** ở cấu hình hỗ trợ | Dựa trên Java proxy cho một số interface. | Không thích hợp cho class tùy ý; không hỗ trợ static/constructor mocking. |

**Mockito 5** chuyển inline mock maker thành mặc định trong cách phân phối Mockito thông thường; dự án Mockito 4 hoặc cũ hơn có cách bật inline khác. **Không suy ra** từ tên dependency rằng mọi runner hiện tại đang dùng maker nào: một file cấu hình plugin, phiên bản dependency hoặc runtime đặc thù có thể thay đổi kết quả.

Trong nhiều dự án cũ, cấu hình plugin nằm ở tài nguyên test runtime:

```text
mockito-extensions/org.mockito.plugins.MockMaker
```

Nội dung như:

```text
mock-maker-inline
```

có thể được dùng để chọn inline maker ở những phiên bản/cấu hình cần kích hoạt. Một số cấu hình chọn maker subclass bằng tên plugin tương ứng. **Đây là giải thích kiến trúc**, không phải yêu cầu tạo hay sửa file plugin khi gặp lỗi. Nếu cần xử lý thật, phải xác định ai đang cung cấp file resource này, version Mockito đang dùng và có nhiều bản trùng trên classpath hay không.

### Hai kết luận cần tránh

**Không đúng:** “Mockito báo lỗi với class `final` nên phải thêm Java agent trong mọi trường hợp.” Một dự án đang dùng subclass maker có thể thiếu khả năng mock final — đó là **chọn maker không phù hợp**, không nhất thiết là attach lỗi.

**Không đúng:** “Đã có inline maker thì mock được tất cả `System`, `Thread` hoặc mọi hành vi JVM.” Những lớp lõi JVM và thao tác khởi tạo tĩnh có giới hạn đặc biệt; dùng static mock bừa bãi còn có thể ảnh hưởng cơ chế chạy test.

## 4. Nhóm lỗi nào thực sự thuộc bài này?

Khi test fail, hãy phân loại **trước khi sửa**:

| Thông báo nổi bật | Nhóm nguyên nhân có thể | Cần điều tra gì trước? |
| --- | --- | --- |
| `Could not initialize plugin: interface org.mockito.plugins.MockMaker` | Mockito không khởi tạo được plugin. | Đọc **nested cause**: thiếu class, lỗi Byte Buddy hay agent? |
| `Could not initialize inline Byte Buddy mock maker` | Inline maker không có instrumentation cần thiết. | VM/JDK, attach/startup agent, Byte Buddy tương thích. |
| `Could not self-attach to current VM` | Nạp agent vào JVM đang chạy không thành công. | Runtime có Attach API không, quyền và chính sách VM. |
| `Java ... is not supported by the current version of Byte Buddy` | Byte Buddy hiện tại chưa hỗ trợ JDK/class file tương ứng. | Dependency graph, JDK test runtime và version Byte Buddy. |
| `Unsupported class file major version ...` | Công cụ đọc/biến đổi bytecode không hiểu class file version. | JDK biên dịch và chạy, thư viện nào ném lỗi, class nào bị transform. |
| `NoClassDefFoundError: net/bytebuddy/...` | Byte Buddy hoặc module phụ trợ thiếu/lệch trong runtime. | Đường dependency test runtime; version được resolve. |
| `NoSuchMethodError` / `IncompatibleClassChangeError` liên quan Mockito/Byte Buddy | Version skew hoặc classpath lẫn nhiều phiên bản. | Artifact được nạp ở runtime và dependency conflict. |
| `Cannot mock/spy ... final class` | Maker hiện tại có thể không hỗ trợ class final. | Xem maker đang chọn và nhu cầu mock final. |
| `The used MockMaker ... does not support ... static mocks` | Maker không hỗ trợ `mockStatic`. | Chọn maker đúng khả năng; cân nhắc tránh static mock. |
| `UnnecessaryStubbingException` | Stub không dùng trong test, **không** phải khởi tạo agent. | Xem stubbing/đường đi SUT. |
| `WantedButNotInvoked`, `TooManyActualInvocations` | Interaction không khớp verification, **không** phải MockMaker. | Xem `verify`, matcher, số lần gọi. |

Những dòng trên là **mẫu nhận diện**, không phải lời hứa rằng Mockito luôn dùng nguyên văn câu chữ trong mọi release. Nguyên nhân gốc có thể đến từ framework khác cùng dùng Byte Buddy, ví dụ một công cụ instrument code khác; cần nhìn lớp và artifact xuất hiện trong stack trace thay vì mặc định quy trách nhiệm cho Mockito.

## 5. Cách đọc stack trace: đi từ wrapper xuống root cause

Một trace rút gọn có thể có cấu trúc như sau:

```text
org.mockito.exceptions.base.MockitoException:
  Could not initialize plugin:
  interface org.mockito.plugins.MockMaker
    ...
Caused by: org.mockito.exceptions.base.MockitoInitializationException:
  Could not initialize inline Byte Buddy mock maker.
    ...
Caused by: java.lang.IllegalStateException:
  Could not self-attach to current VM ...
```

Đây là **ví dụ minh họa cấu trúc**, không phải log từ một phiên bản cụ thể.

Hãy đọc theo thứ tự:

1. **Dòng thất bại đầu tiên:** test nào và ở điểm nào? `@Mock` trong extension, `mock(...)` trực tiếp, hay lần gọi `mockStatic(...)`?
2. **MockitoException bên ngoài:** có thể chỉ nói rằng plugin không khởi tạo được, tức **triệu chứng**.
3. **MockitoInitializationException bên trong:** có thể chỉ rõ maker inline hoặc Byte Buddy.
4. **Cause sâu nhất có ý nghĩa:** lỗi attach, class file version, missing class, quyền JVM, native environment hay dependency mismatch.
5. **Bối cảnh runtime:** test chạy bằng IDE, Gradle/Maven, trên CI, JVM nào, test fork nào?
6. **Thao tác nhỏ nhất tái hiện:** mock interface cũng lỗi, chỉ mock final lỗi, hay chỉ `mockStatic` lỗi?

### Phân biệt root cause với dòng noise

Một log dài có thể chứa:

```text
WARNING: A Java agent has been loaded dynamically
WARNING: Dynamic loading of agents will be disallowed by default
         in a future release
```

Trên một số JDK mới, đó là **cảnh báo chính sách dynamic agent loading**, chưa phải bằng chứng Mockito tạo mock thất bại. Nếu test **vẫn pass**, nhiệm vụ là quản lý chính sách agent và độ tương thích về sau, không phải chữa một lỗi assertion không có thật.

Nếu test fail với `Could not initialize inline Byte Buddy mock maker` và cause là `AttachNotSupportedException`, cảnh báo agent gần đó có thể là ngữ cảnh hữu ích nhưng **không thay được cause**. Dừng ở chữ “WARNING” mà không đọc exception phía sau dễ dẫn tới thêm sai JVM flag.

## 6. Probe test tối thiểu: xác định lỗi xuất hiện ở tầng nào

Đừng bắt đầu chẩn đoán trong một test Spring Boot full context có hàng chục mock nếu có thể rút thành một probe nhỏ. Bộ sau dùng Java 17, JUnit 5 và Mockito. **Mỗi probe thử một năng lực khác nhau**.

### 6.1. Đối tượng nghiệp vụ nhỏ để thử tạo mock

```java
// RateGateway.java
interface RateGateway {
    long rateFor(String tier);
}

// QuoteService.java
final class QuoteService {
    private final RateGateway rates;

    QuoteService(RateGateway rates) {
        this.rates = rates;
    }

    long total(String tier, int quantity) {
        if (tier == null || tier.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid quote");
        }
        return Math.multiplyExact(rates.rateFor(tier), quantity);
    }
}

// FinalTaxPolicy.java
final class FinalTaxPolicy {
    int percent() {
        return 10;
    }
}

// IdGenerator.java
final class IdGenerator {
    static String next() {
        return java.util.UUID.randomUUID().toString();
    }
}

// CheckoutReferenceService.java
final class CheckoutReferenceService {
    String generate() {
        return IdGenerator.next();
    }
}
```

`QuoteService` là SUT thật; `RateGateway` là interface collaborator phù hợp để mock mà không cần sửa lớp nghiệp vụ. `FinalTaxPolicy` và `IdGenerator` chỉ dùng làm **probe khả năng instrumentation**; không phải ví dụ nên mock như mặc định trong thiết kế tốt.

### 6.2. Probe mock interface

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class InterfaceMockProbeTest {
    @Test
    void canMockInterfaceAndRunRealSut() {
        RateGateway gateway = mock(RateGateway.class);
        when(gateway.rateFor("GOLD")).thenReturn(125_000L);

        QuoteService sut = new QuoteService(gateway);

        assertEquals(250_000L, sut.total("GOLD", 2));
        verify(gateway).rateFor("GOLD");
    }
}
```

Nếu test **đã lỗi tại** `mock(RateGateway.class)`, vấn đề có thể nằm ở khởi tạo plugin/mock maker toàn cục hoặc dependency/runtime, **chưa cần** đổ lỗi cho logic tính giá hay matcher.

Một số môi trường có thể tạo mock interface bằng proxy/subclass maker mà không cần instrumentation inline; vì vậy probe này **không phải bảo đảm** agent đã hoạt động. Nó chỉ là điểm khởi đầu để so sánh.

### 6.3. Probe class final

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class FinalClassMockProbeTest {
    @Test
    void canMockFinalClassIfMakerSupportsIt() {
        FinalTaxPolicy policy = mock(FinalTaxPolicy.class);
        when(policy.percent()).thenReturn(15);

        assertEquals(15, policy.percent());
    }
}
```

Nếu mock interface thành công còn mock `final` thất bại, hãy kiểm tra **maker đang hoạt động và khả năng mock final**. Không tự suy ra nguyên nhân là Byte Buddy version; một subclass maker hợp lệ vốn không hỗ trợ class final.

### 6.4. Probe static mocking trên lớp do ứng dụng sở hữu

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

class StaticMockProbeTest {
    @Test
    void mocksOnlyApplicationOwnedStaticHelper() {
        CheckoutReferenceService sut =
                new CheckoutReferenceService();

        try (MockedStatic<IdGenerator> ids =
                mockStatic(IdGenerator.class)) {
            ids.when(IdGenerator::next).thenReturn("ORD-TEST");

            assertEquals("ORD-TEST", sut.generate());
            ids.verify(IdGenerator::next);
        }
    }
}
```

Probe này cần **mock maker hỗ trợ static mocks**, thường là inline maker. Luôn đóng `MockedStatic` bằng `try-with-resources` để không rò scope giữa các test cùng thread. Không sử dụng `mockStatic(System.class)` hoặc `mockStatic(Thread.class)` để làm probe: lớp lõi VM có giới hạn/ảnh hưởng đặc biệt, kết quả thất bại có thể **không đại diện** cho việc agent khởi tạo được hay không.

### 6.5. Probe constructor mocking

```java
// LegacyClient.java
class LegacyClient {
    LegacyClient(String endpoint) {}

    String fetch() {
        return "REAL";
    }
}

// LegacyFacade.java
class LegacyFacade {
    String load() {
        return new LegacyClient("test-endpoint").fetch();
    }
}
```

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedConstruction;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.when;

class ConstructionMockProbeTest {
    @Test
    void interceptsConstructionWhenMakerSupportsIt() {
        try (MockedConstruction<LegacyClient> clients =
                mockConstruction(LegacyClient.class,
                        (mock, context) ->
                                when(mock.fetch()).thenReturn("FAKE"))) {

            assertEquals("FAKE", new LegacyFacade().load());
            assertEquals(1, clients.constructed().size());
        }
    }
}
```

Constructor mocking không phải một cách **bỏ qua khởi tạo tĩnh** (`<clinit>`). Class initialization của JVM là cơ chế khác; Mockito không thể dùng `mockConstruction` để làm cho mọi static initializer lỗi biến mất.

**Quy tắc lựa chọn probe:** bắt đầu bằng interface, rồi class final, sau đó mới static/construction nếu ứng dụng **thật sự** cần các năng lực ấy. Không phải test suite nào cũng phải chạy tất cả những probe này.

## 7. Giải thích Byte Buddy và bytecode version một cách thực dụng

Java class file có một **major version** tăng theo phiên bản Java. Ví dụ phổ biến: Java 17 dùng major **61**, Java 21 dùng major **65**. Byte Buddy phải hiểu định dạng class đang cần sinh hoặc biến đổi.

Một lỗi dạng:

```text
Java 21 (65) is not supported by the current version of Byte Buddy
```

hoặc:

```text
Unsupported class file major version 65
```

gợi ý **thư viện xử lý bytecode trong runtime chưa hiểu class file đang gặp**. Nhưng không phải cứ thấy `Unsupported class file major version` là tự động lỗi do Mockito: công cụ khác như framework, compiler plugin hoặc bytecode library cũng có thể ném loại lỗi tương tự.

### Ba version cần phân biệt

1. **JDK dùng để chạy test:** `java.version` / `java.vm.name` trong **JVM test thật**, không chỉ từ terminal mặc định.
2. **Target bytecode của ứng dụng:** cấu hình `--release` hoặc compiler target có thể khác JDK chạy.
3. **Mockito–Byte Buddy được resolve ở test runtime:** version của các dependency thực sự nạp, không chỉ version được khai báo trực tiếp.

Ví dụ dự án có thể **biên dịch `--release 17` nhưng chạy test trên JDK 21**. Byte Buddy/agent vẫn phải phù hợp với JDK runtime và những class cần instrumentation. Không thể nhìn duy nhất `sourceCompatibility = 17` để kết luận đã an toàn.

### Không vội dùng flag “experimental”

Một số version Byte Buddy có tuỳ chọn bypass kiểm tra version class file trong trường hợp thử nghiệm. Việc thêm một system property không biến thư viện cũ thành phiên bản hỗ trợ đầy đủ JDK mới; có thể chỉ **dịch lỗi sang bước biến đổi bytecode tiếp theo**. Hướng sửa đầu tiên nên là **đồng bộ dependency tương thích** và kiểm tra JDK thực chạy.

## 8. Khi Byte Buddy, Byte Buddy Agent hoặc Mockito bị lệch dependency

Một số dự án gặp tình huống `mockito-core` phiên bản mới nhưng transitively bị ép dùng `byte-buddy` hoặc `byte-buddy-agent` phiên bản cũ bởi:

- Dependency constraint hoặc BOM nội bộ.
- Một thư viện test khác khai báo force/version override.
- Một dependency conflict resolution chọn version không phù hợp.
- IDE chạy với classpath khác build tool.
- Shading/relocation hoặc JAR đóng gói bỏ thiếu class.
- Nhiều bản Mockito/Byte Buddy cùng xuất hiện từ các test runner/plugin.

Ví dụ stack trace có thể chứa:

```text
java.lang.NoClassDefFoundError: net/bytebuddy/agent/ByteBuddyAgent
```

hoặc:

```text
java.lang.NoSuchMethodError: net.bytebuddy...
```

Thông điệp **missing class** và **missing method** không chỉ nói “thêm agent JVM”. Chúng có thể cho thấy **runtime classpath thiếu artifact** hoặc **binary incompatibility** giữa các thư viện.

### Cách kiểm tra dependency graph

Trong một dự án Gradle, xem **resolved test runtime classpath**, chẳng hạn:

```text
gradlew.bat dependencies --configuration testRuntimeClasspath
gradlew.bat dependencyInsight --dependency byte-buddy --configuration testRuntimeClasspath
gradlew.bat dependencyInsight --dependency mockito-core --configuration testRuntimeClasspath
```

Trong một dự án Maven, có thể dùng dependency tree theo nhóm:

```text
mvn dependency:tree -Dincludes=org.mockito,net.bytebuddy
```

Đây là **lệnh tham khảo cho người bảo trì**, không phải lệnh đã chạy trong quá trình soạn bài. Cú pháp có thể cần điều chỉnh nếu dự án có configuration riêng, module đa dự án hoặc plugin quản lý test classpath đặc thù.

**Điều cần ghi nhận:** version **resolved**, artifact xuất hiện bao nhiêu lần, do dependency nào kéo vào, và JVM test dùng artifact nào. Cách sửa có thể là bỏ override lỗi, đồng bộ BOM, nâng bộ Mockito/Byte Buddy theo matrix tương thích hoặc sửa dependency shading. Không nên ép nâng riêng một artifact Byte Buddy lên version bất kỳ mà không xét tương thích với Mockito đã chọn.

## 9. Java agent: tự attach khác nạp lúc khởi động

Inline mocking cần Java Instrumentation phù hợp. Một số cấu hình Mockito có thể lấy instrumentation bằng cách **đưa Java agent vào JVM đang chạy**. Điều này được gọi là **dynamic attachment** hoặc self-attachment tùy cơ chế.

Có hai đường triển khai khái niệm:

```mermaid
flowchart LR
    A["Khởi động test JVM"] --> B{"Cung cấp agent khi startup?"}
    B -->|"Có"| C["-javaagent:/path/to/agent.jar"]
    B -->|"Không"| D["Runtime thử dynamic attach nếu cần"]
    C --> E["Instrumentation có sẵn"]
    D --> F{"VM cho phép attach?"}
    F -->|"Có"| E
    F -->|"Không"| G["MockMaker initialization failure"]
    E --> H["Inline mock maker dùng instrumentation"]
```

**Startup agent:** JVM được truyền `-javaagent:/path/to/compatible-agent.jar` ngay từ đầu. Việc dùng **Mockito core JAR như startup agent** phụ thuộc phiên bản Mockito có hỗ trợ entry point Java agent trong manifest. Kiểm tra tài liệu và JAR đang sử dụng. Không nên trỏ bừa tới một JAR bất kỳ rồi giả định nó có `Premain-Class`.

**Dynamic attach:** agent được gắn vào VM sau lúc khởi động. Cơ chế này có thể bị hạn chế bởi JDK/runtime, quy tắc an ninh, container, loại VM, build tool hoặc những JVM flags được cấp.

### Vì sao dynamic attach có thể không chạy?

Những nguyên nhân phổ biến cần kiểm tra:

- Chạy bằng **runtime image thu gọn** thiếu khả năng attach cần thiết.
- Dùng một **VM/runtime đặc thù** không hỗ trợ cơ chế instrumentation mà Mockito mong đợi.
- Agent attach bị **chính sách JVM/security/container** chặn.
- JDK chạy test khác với JDK cài trên máy, khiến việc dùng công cụ attach/phụ trợ không như dự tính.
- Process permissions hoặc launcher/VM options không phù hợp.
- Có agent khác đang can thiệp class loading/transform khiến cơ chế của Mockito không hoạt động bình thường.
- Byte Buddy/Mockito quá cũ so với JDK đang chạy.

Không có một JVM flag duy nhất sửa được mọi trường hợp. Hãy đọc **cause** cụ thể như `AttachNotSupportedException`, lỗi class loader, thiếu Attach API hoặc không hỗ trợ VM hiện tại.

### Java 21 và cảnh báo dynamic agent loading

JDK 21 đưa ra cảnh báo đối với **nạp agent động** theo hướng thay đổi chính sách trong tương lai. Điều này có hai hệ quả:

- Một test có thể **pass** nhưng in warning: chưa phải lỗi xác nhận Mockito không hoạt động.
- Nếu môi trường chặn dynamic attach, hoặc phiên bản JDK có chính sách nghiêm hơn, test có thể thất bại: cần cân nhắc **startup agent hợp lệ** hoặc một thiết kế ít lệ thuộc inline instrumentation.

Một số JVM hỗ trợ cờ như `-XX:+EnableDynamicAgentLoading` để điều khiển/chấp nhận dynamic loading trong hoàn cảnh phù hợp. **Không dùng cờ đó như giải pháp mặc định hoặc thay thế việc hiểu root cause.** Cờ có thể chỉ ảnh hưởng chính sách/warning, không sửa version Byte Buddy, thiếu class, quyền attach hoặc một VM không hỗ trợ instrumentation.

Cũng không nên tự động thêm `--add-opens` cho mọi package. **Module access** có thể là một vấn đề riêng khi stack trace báo `InaccessibleObjectException`, nhưng mở package ngẫu nhiên không thể khắc phục thiếu plugin, thiếu agent hoặc class file version không tương thích.

## 10. Cấu hình startup agent: ví dụ và giới hạn

Khi bộ Mockito đang dùng **hỗ trợ startup Java agent** và dự án buộc phải dùng inline instrumentation, một chiến lược là cấu hình **test JVM** với đúng Mockito agent JAR (hoặc agent tương thích theo tài liệu chính thức của version đó).

Dạng JVM argument tổng quát:

```text
-javaagent:/absolute/path/to/compatible-mockito-agent.jar
```

Tên JAR ở đây là **placeholder**, không phải một artifact cụ thể. JVM đòi JAR đó có manifest entry point phù hợp. Trên Windows, nếu đường dẫn có khoảng trắng, cần truyền một argument được quote/escape đúng theo launcher và build tool; đừng chỉ copy trực tiếp một chuỗi có dấu cách vào terminal.

### Minh họa cấu hình Gradle Groovy DSL

Một **mẫu ý tưởng** cho dự án dùng Mockito core phiên bản hỗ trợ startup agent:

```groovy
configurations {
    mockitoAgent
}

dependencies {
    // Chọn một version Mockito thực, tương thích với JDK dự án.
    // Không dùng nguyên chuỗi <MOCKITO_VERSION> trong build thực tế.
    testImplementation "org.mockito:mockito-junit-jupiter:<MOCKITO_VERSION>"
    mockitoAgent "org.mockito:mockito-core:<MOCKITO_VERSION>"
}

tasks.withType(Test).configureEach {
    // Từ configuration riêng, tránh đoán đường dẫn trong Gradle cache.
    jvmArgs("-javaagent:" + configurations.mockitoAgent.singleFile)
}
```

**Đây là ví dụ cấu hình để hiểu đường đi**, chưa được chạy và chưa thay thế hướng dẫn của phiên bản Mockito/Gradle đang dùng. Nếu dự án đã có cấu hình agent/coverage (JaCoCo, tracing), phải xem cách các JVM arguments được hợp nhất; đừng vô tình ghi đè `argLine`/`jvmArgs` làm mất agent khác.

Các lưu ý khi áp dụng:

1. **Chọn cùng bộ version** cho Mockito dùng bởi test và JAR agent hỗ trợ.
2. **Kiểm tra JAR có hỗ trợ startup agent.** Nếu không, JVM có thể từ chối trước khi chạy bất kỳ test nào.
3. **Gắn argument vào đúng test task/fork**, không chỉ main application run.
4. **Kiểm tra IDE**: chạy test trực tiếp từ IDE có thể không đi qua Gradle test task đã cấu hình.
5. **Cẩn trọng đa module:** testRuntimeClasspath và agent configuration có thể khác nhau giữa module.
6. **Không thay thế coverage agent** hoặc tool instrumentation khác một cách vô ý.
7. **Không dùng “bật agent” làm cách che một dependency graph sai.** Nếu version bị lệch, phải sửa lệch version.

Với Maven Surefire/Failsafe, ý tưởng tương tự là đưa agent argument vào **JVM của test fork** và bảo toàn các argument hiện có, đặc biệt khi có JaCoCo hoặc plugin khác quản lý `argLine`. Cú pháp cấu hình đúng phụ thuộc plugin/version, nên không thể lấy một dòng `-javaagent` và coi như đủ cho mọi pom.

### Nếu dự án không cần inline thì sao?

Nếu SUT chỉ phụ thuộc interface và không có nhu cầu mock final/static/constructor, có thể cân nhắc **mock maker không cần inline instrumentation** nếu phiên bản Mockito và policy runtime cho phép. Tuy nhiên, việc đổi maker có thể làm những test khác đang dùng static/final/constructor mocking thất bại. Đây là **quyết định về toàn bộ test suite**, không phải hotfix nên áp dụng mù quáng cho một test.

## 11. @Mock, MockitoExtension và lifecycle: đâu không phải nguyên nhân?

Một test có thể viết:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock RateGateway gateway;

    @Test
    void calculatesQuoteWithoutRealGateway() {
        when(gateway.rateFor("GOLD")).thenReturn(125_000L);

        QuoteService sut = new QuoteService(gateway);
        assertEquals(250_000L, sut.total("GOLD", 2));
    }
}
```

`MockitoExtension` giúp JUnit 5 quản lý mock annotations và một số hành vi lifecycle/strictness. Nếu plugin MockMaker không khởi tạo, extension có thể báo lỗi **trước khi phương thức test bắt đầu**. Khi đó:

- **Thêm `@ExtendWith(MockitoExtension.class)` lần nữa** không sửa Byte Buddy/agent.
- **Chuyển `@Mock` thành `Mockito.mock(...)`** có thể giúp cô lập vị trí lỗi, nhưng thường không sửa nguyên nhân plugin.
- **Bật `lenient()`** chỉ liên quan strict stubbing, không làm agent attach được.
- **Thay `any()` bằng `eq()`** không liên quan khởi tạo mock.
- **Bỏ `verifyNoMoreInteractions`** không tác động tới plugin initialization.

Ngược lại, nếu `@Mock` chưa được JUnit/Mockito khởi tạo, SUT có thể nhận `null` và test ném `NullPointerException` khi dùng collaborator. Đó là lỗi **test fixture/lifecycle**, không nhất thiết là lỗi `MockMaker`. Hãy phân biệt **lỗi khi tạo mock** với **không tạo mock vì annotation chưa được xử lý**.

## 12. Nếu mock final/static/constructor thất bại riêng lẻ

Ba tình huống khác nhau cần cách giải thích riêng:

### 12.1. Interface mock pass, final class mock fail

Có thể maker hiện tại là subclass maker hoặc platform không hỗ trợ inline. Hướng xử lý:

- Xem lựa chọn mock maker theo version/cấu hình đang chạy.
- Xác minh có cần mock class final đó không; ưu tiên một interface port.
- Nếu bắt buộc, dùng maker hỗ trợ tính năng và bảo đảm instrumentation hợp lệ.
- Đừng sửa `final` của production chỉ để làm test chạy nếu tính bất biến là quyết định thiết kế có lý do.

### 12.2. Interface/final pass, mockStatic fail

Có thể maker không cung cấp static mocking, hoặc class static được chọn không thể instrument an toàn. Hãy thử **static helper nhỏ do ứng dụng sở hữu** như `IdGenerator` ở mục 6, thay vì `System`, `Thread` hoặc một class thư viện lõi.

Nếu dùng `MockedStatic`:

```java
try (MockedStatic<IdGenerator> ids = mockStatic(IdGenerator.class)) {
    ids.when(IdGenerator::next).thenReturn("ORD-TEST");
    // Act và assertions.
}
```

Luôn đóng scope. Cần hiểu rằng `mockStatic` không **chạy lại** static initializer, không **reset** JVM class initialization, và không tự thay toàn bộ luồng/worker khác.

### 12.3. MockConstruction thất bại

`MockedConstruction` phụ thuộc cơ chế phù hợp để intercept construction. Nó không bảo đảm thay thế mọi đường khởi tạo class hoặc sửa lỗi xảy ra từ JVM **trước khi constructor chạy**, chẳng hạn exception trong static initializer.

Cách bền vững hơn khi có thể: thay `new LegacyClient(...)` bên trong SUT bằng constructor injection hoặc một factory port. Như vậy test chỉ mock interface/factory, không cần interception constructor.

## 13. Ví dụ refactor tránh MockMaker phức tạp

Giả sử code cũ gắn trực tiếp `System.currentTimeMillis()` và `UUID.randomUUID()`:

```java
final class LegacyInvoiceService {
    String issue() {
        return java.util.UUID.randomUUID() + "-"
                + System.currentTimeMillis();
    }
}
```

Người mới có thể định mock static `UUID` và `System` để điều khiển thời gian/ID. Điều này vừa mở rộng nhu cầu instrumentation vừa đụng tới class lõi VM.

Một thiết kế dễ test hơn tiêm hai phụ thuộc nhỏ:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

interface InvoiceIdSource {
    String nextId();
}

record IssuedInvoice(String id, Instant createdAt) {}

final class InvoiceService {
    private final InvoiceIdSource ids;
    private final Clock clock;

    InvoiceService(InvoiceIdSource ids, Clock clock) {
        this.ids = Objects.requireNonNull(ids);
        this.clock = Objects.requireNonNull(clock);
    }

    IssuedInvoice issue() {
        return new IssuedInvoice(
                ids.nextId(), Instant.now(clock));
    }
}
```

Unit test với **mock interface** và **Clock thật nhưng cố định**:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class InvoiceServiceTest {
    @Test
    void issuesDeterministicInvoiceWithoutStaticMocking() {
        InvoiceIdSource ids = mock(InvoiceIdSource.class);
        when(ids.nextId()).thenReturn("INV-101");

        Instant fixed = Instant.parse("2026-10-15T09:30:00Z");
        Clock clock = Clock.fixed(fixed, ZoneOffset.UTC);

        InvoiceService sut = new InvoiceService(ids, clock);

        assertEquals(
                new IssuedInvoice("INV-101", fixed),
                sut.issue());
        verify(ids).nextId();
    }
}
```

**Giá trị của refactor:**

- SUT vẫn chạy logic thật; test không mock chính `InvoiceService`.
- Không cần mock static `System`, `UUID` hay intercept constructor.
- Không phụ thuộc timestamp từ máy chạy CI.
- `InvoiceIdSource` là collaborator có thể mock bằng cơ chế đơn giản.
- Test verify một tương tác quan trọng và assert giá trị nghiệp vụ; không kiểm tra implementation nội bộ của `Clock.fixed`.

Tuy nhiên, nếu môi trường hiện tại **không khởi tạo nổi bất kỳ Mockito mock nào** vì plugin inline mặc định lỗi, thậm chí test interface trên vẫn có thể thất bại. Refactor làm giảm **nhu cầu kỹ thuật phức tạp**; nó không thần kỳ khắc phục classpath hoặc JVM không tương thích. Khi cần, một **fake** thay interface là lựa chọn không phụ thuộc Mockito:

```java
final class FixedInvoiceIds implements InvoiceIdSource {
    @Override
    public String nextId() {
        return "INV-101";
    }
}
```

Một test dùng `new FixedInvoiceIds()` và `Clock.fixed(...)` có thể thực thi logic SUT mà không cần tạo Mockito mock.

## 14. Tại sao mock lớp hệ thống và static initializer nguy hiểm?

Inline instrumentation không phải quyền năng vô hạn. Hai nhóm hành vi cần tách:

**Static method:** một số method của lớp do ứng dụng sở hữu có thể được mock bằng `mockStatic(...)` nếu maker và JVM hỗ trợ.

**Static initializer (`static { ... }` hoặc quá trình khởi tạo static field):** được JVM xử lý khi class initialization. Mockito không cung cấp một cơ chế chung để chạy lại `<clinit>` hoặc hoàn tác trạng thái static đã khởi tạo. Một lỗi `ExceptionInInitializerError` có thể dẫn đến `NoClassDefFoundError` ở các lần sử dụng tiếp theo trong cùng JVM; thêm `mockStatic` không làm class được “khởi động lại” an toàn.

Ví dụ phản diện:

```java
final class GlobalConfiguration {
    static final String ENDPOINT = loadConfigAtClassInit();

    private static String loadConfigAtClassInit() {
        // Ví dụ một nguồn cấu hình gây lỗi.
        throw new IllegalStateException("Configuration unavailable");
    }
}
```

Nếu JVM không khởi tạo được `GlobalConfiguration`, vấn đề chính là **side effect trong class initialization**, không phải một missing matcher của Mockito. Để test dễ kiểm soát, đưa nguồn cấu hình thành interface/provider tiêm vào SUT thay vì lấy từ static initializer có tác dụng phụ khó hoàn tác.

Lớp lõi như `System` hoặc `Thread` tham gia vào cơ chế hoạt động của JVM và thư viện test. Static mocking trên các lớp đó có thể bị Mockito từ chối hoặc gây recursion/ảnh hưởng nền tảng. Dùng **Clock**, configuration adapter và injectable gateway thay cho việc cố mock mọi hàm hệ thống.

## 15. IDE pass, CI fail: lập bảng sự khác biệt trước khi sửa

Một lỗi khởi tạo MockMaker thường **phụ thuộc môi trường**. Có thể IDE dùng JDK đầy đủ, nhưng CI chạy runtime thu gọn hoặc test fork có policies khác.

| Chiều so sánh | Cần thu thập | Vì sao có ích |
| --- | --- | --- |
| **JDK test runtime** | `java.version`, `java.vendor`, `java.vm.name` | Biết đúng VM chạy test, không chỉ phiên bản compiler. |
| **Test launcher** | IDE, Gradle, Maven Surefire/Failsafe, custom runner | Mỗi launcher có thể cấp classpath và JVM args khác. |
| **Mockito/Byte Buddy** | Version resolved, dependency conflict, duplicate JAR | Khắc phục lỗi thiếu class/bytecode incompatibility. |
| **Agent startup flags** | Có `-javaagent` không? Có kế thừa qua test fork không? | Instrumentation có thể phụ thuộc startup. |
| **Dynamic attach policy** | VM options, container policy, runtime image có Attach API | Giải thích attach thất bại. |
| **Framework/agent khác** | Coverage, profiler, tracing, application agent | Có thể xung đột transformer hoặc thứ tự nạp. |
| **Kiểu test** | Interface/final/static/construction; chạy riêng/cả suite | Giúp phân biệt maker limitation với test state leak. |
| **JVM chạy unit test** | Test task/fork/subprocess cụ thể | Một command `java -version` bên ngoài có thể không cùng VM. |

Một snippet Java **tạm dùng cho chẩn đoán runtime**:

```java
System.out.println("java.version = "
        + System.getProperty("java.version"));
System.out.println("java.vendor = "
        + System.getProperty("java.vendor"));
System.out.println("java.vm.name = "
        + System.getProperty("java.vm.name"));
```

Không cần giữ các dòng `println` trong toàn bộ test suite. Có thể chuyển thành log build hoặc thông tin issue chẩn đoán. Một phiên bản JDK khác hoàn toàn có thể là đầu mối dù test code không thay đổi.

### Build tool cũng có thể mở nhiều fork JVM

Cấu hình `-javaagent` cho main application **không đảm bảo** các test fork của Gradle/Maven nhận được nó. Nếu một nhóm test chạy bằng task khác hoặc trên một plugin worker, cần cấu hình đúng nơi. Khi test pass trong IDE nhưng fail ở CI, so sánh **JVM arguments của test process thực** thay vì chỉ so sánh file build.

## 16. Khi nào một lỗi không liên quan đến agent?

Một số thông báo phát sinh sau khi mock đã tạo thành công:

| Lỗi | Dấu hiệu | Hướng kiểm tra |
| --- | --- | --- |
| `UnnecessaryStubbingException` | Stub được tạo nhưng SUT không dùng. | Bỏ stub dư; kiểm tra nhánh test, không sửa agent. |
| `PotentialStubbingProblem` | Invocation không khớp stub theo strictness. | Xem matcher/đối số/stubbing setup. |
| `WantedButNotInvoked` | Verification yêu cầu một interaction nhưng không có. | SUT có chạy nhánh đó không, mock có đúng instance không? |
| `TooManyActualInvocations` | Lời gọi khớp nhiều hơn `times(n)`. | Vòng lặp, retry, callback, test đếm sai. |
| `TooFewActualInvocations` | Lời gọi khớp ít hơn kỳ vọng. | Filter, return sớm, callback chưa hoàn tất. |
| `InvalidUseOfMatchersException` | Trộn matcher và đối số thô trong cùng invocation. | Dùng `eq(...)` cho tham số còn lại. |
| `NotAMockException` | `verify(...)` hoặc stubbing nhận đối tượng không phải mock. | Kiểm tra fixture và biến truyền cho Mockito. |
| `NullPointerException` do field `@Mock` còn null | Annotation chưa được xử lý hoặc lifecycle sai. | Kiểm tra MockitoExtension/MockitoAnnotations. |

**Không dùng cùng một biện pháp cho mọi lỗi Mockito.** Lỗi Matchers/verification thường được xử lý ở mã test; lỗi MockMaker/Byte Buddy/agent thường nằm ở runtime, dependency hoặc khả năng instrumentation.

## 17. Các cách sửa sai hay gặp

### “Cứ thêm mọi JVM flag cho chắc”

Việc sao chép `--add-opens`, `-XX:+EnableDynamicAgentLoading`, `-Djdk.attach.allowAttachSelf=true` hoặc một agent JAR không xác định có thể khiến môi trường trở nên khó tái hiện mà vẫn không giải quyết cause. Mỗi flag có tác dụng riêng, phụ thuộc VM/version. Hãy chỉ thêm khi **stack trace và tài liệu phiên bản** cho thấy cần.

### “Cứ nâng Byte Buddy một mình lên mới nhất”

Mockito và Byte Buddy có ràng buộc tương thích. Nâng riêng một phần có thể tạo `NoSuchMethodError` hoặc lỗi khởi tạo khác. Ưu tiên một **bộ dependency được kiểm chứng** và xem ai đang ép version.

### “Đổi sang @MockBean/@MockitoBean là xong”

Trong web slice hoặc Spring context, annotation mock bean thay thế collaborator **trong Spring ApplicationContext**; nó không sửa JVM instrumentation nếu Mockito không thể tạo mock. Hai vấn đề là **bean registration** và **mock creation**, cần chẩn đoán riêng.

### “Bỏ tất cả final”

`final` có thể phản ánh API hoặc invariant có ý nghĩa. Nếu chỉ có một collaborator final khó mock, cân nhắc interface/adapter. Nhưng đừng xóa `final` hàng loạt hoặc biến thiết kế production thành dễ kế thừa chỉ để chữa cấu hình test sai.

### “Reset Mockito framework hoặc mocks”

`Mockito.reset(mock)` chỉ xử lý trạng thái stubbing/invocation của một mock đã tồn tại; nó **không sửa** thiếu agent, Byte Buddy version hoặc plugin loading. Nếu plugin chưa khởi tạo, đôi khi bạn **chưa có mock để reset**.

### “Cho test pass bằng @Disabled”

Vô hiệu hóa test chỉ để bỏ qua lỗi môi trường che mất khả năng kiểm tra hồi quy. Nếu cần tạm phân loại feature không được hỗ trợ trên một runtime đặc biệt, phải có chính sách test matrix rõ ràng; không nên âm thầm bỏ kiểm tra static/final behavior quan trọng.

## 18. Quy trình khoanh vùng theo thứ tự có hiệu quả

```mermaid
flowchart TD
    A["Test fail khi tạo mock"] --> B["Đọc root cause sâu nhất"]
    B --> C{"Thiếu class / NoSuchMethod?"}
    C -->|"Có"| D["Kiểm tra test runtime dependency graph"]
    C -->|"Không"| E{"Unsupported class file / Java version?"}
    E -->|"Có"| F["Đồng bộ Mockito–Byte Buddy với test JDK"]
    E -->|"Không"| G{"Agent attach / instrumentation?"}
    G -->|"Có"| H["Kiểm tra VM, Attach API, policy,<br/>startup agent hợp lệ"]
    G -->|"Không"| I["Probe interface/final/static,<br/>xem MockMaker plugin"]
    D --> J["Chạy lại probe tối thiểu"]
    F --> J
    H --> J
    I --> J
    J --> K{"Probe pass?"}
    K -->|"Có"| L["Chạy lại test SUT và suite liên quan"]
    K -->|"Không"| B
```

Checklist thực hành:

1. **Chụp đầy đủ thông báo lỗi** từ lần thất bại đầu tiên, không chỉ dòng `Could not initialize plugin`.
2. **Tìm nguyên nhân gốc** ở các khối `Caused by`: classpath, VM, attach hay bytecode version.
3. **Đọc test JVM thực**: version/vendor/VM, classpath, agent args và cách khởi động test.
4. **Tách probe nhỏ nhất**: `mock(Interface.class)`, rồi mock `final`, `mockStatic` hoặc `mockConstruction` nếu nhu cầu có thật.
5. **Kiểm tra MockMaker được chọn** theo version/configuration/plugin resource, tránh suy từ một dòng import.
6. **Kiểm tra dependency graph đã resolve**, đặc biệt Mockito, Byte Buddy và Byte Buddy Agent.
7. **Nếu agent/attach lỗi**, xác định runtime có hỗ trợ instrumentation không; nếu cần dùng startup agent hãy kiểm tra JAR/manifest/version và test fork.
8. **Nếu Byte Buddy/JDK lỗi**, đồng bộ dependency thay vì thêm matcher hay random flags.
9. **Ưu tiên thiết kế ít cần instrumentation**: interface port, constructor injection, `Clock`, fake.
10. **Chạy lại probe, test SUT và một nhóm test đại diện**, không kết luận chỉ từ một test vừa pass.
11. **Ghi lại root cause và thay đổi nhỏ nhất** trong báo cáo để CI/đồng đội tái hiện được.
12. **Phân biệt technical validation với QA nội dung/hành vi**: khởi tạo mock thành công chưa có nghĩa các assertion nghiệp vụ đúng.

### Mẫu ghi nhận incident cho nhóm phát triển

```text
Test: FinalClassMockProbeTest.canMockFinalClassIfMakerSupportsIt
Where: Mockito.mock(FinalTaxPolicy.class)
Test JVM: JDK <version>, <vendor>, <VM name>
Runner: IDE / Gradle test / Maven Surefire
Mockito: <resolved version>
Byte Buddy + Agent: <resolved versions>
Selected maker/config: <evidence>
Root cause: <deepest relevant Caused by>
Minimal reproducer: interface PASS/FAIL; final PASS/FAIL;
                   static PASS/FAIL (if relevant)
Resolution: <dependency alignment / VM config / valid startup agent /
             redesign boundary>
Remaining gaps: <integration tests / JDK matrix / runtime restrictions>
```

Mẫu dùng **placeholder** để ghi nhận thông tin thật; không nên bịa số version hoặc tuyên bố mock maker thực tế khi chưa xác minh.

## 19. Tình huống chẩn đoán điển hình

### Tình huống A — Java mới, Byte Buddy cũ

**Hiện tượng:** test khởi động, Mockito thử tạo mock và có cause `Java ... is not supported by the current version of Byte Buddy`.

**Định hướng:** xem test runtime JDK và dependency graph; chọn bộ Mockito/Byte Buddy có hỗ trợ Java class file hiện tại. Đừng thay `@Mock` bằng `mock(...)` hay `lenient()`, vì cả hai vẫn dùng infrastructure tương tự.

### Tình huống B — Chạy trên JDK đầy đủ pass, runtime thu gọn fail

**Hiện tượng:** IDE pass nhưng CI có `Could not self-attach` hoặc lỗi không có Attach API.

**Định hướng:** so runtime image và launcher. Nếu cần inline, xem khả năng cung cấp startup agent được hỗ trợ hoặc dùng JDK/test JVM thích hợp. Nếu dự án chỉ mock interface, cân nhắc maker không cần instrumentation hoặc fake. Không mặc định một JVM flag sẽ bổ sung module/cơ chế bị lược bỏ khỏi image.

### Tình huống C — CI chỉ in warning nạp agent động

**Hiện tượng:** toàn bộ test pass nhưng log có cảnh báo dynamic agent loading.

**Định hướng:** đây là vấn đề **độ tương thích/chính sách sắp tới**, không phải assertion failure. Cần kế hoạch startup agent phù hợp hoặc thay đổi cấu trúc test theo chiến lược của dự án; không tắt warning bằng mọi giá mà bỏ qua hướng dẫn về agent.

### Tình huống D — Interface pass nhưng final fail

**Hiện tượng:** `mock(RateGateway.class)` pass; `mock(FinalTaxPolicy.class)` fail vì final không được hỗ trợ.

**Định hướng:** kiểm tra mock maker đang dùng; có thể là subclass maker. Dùng interface port nếu nghiệp vụ cho phép, hoặc maker hỗ trợ final với instrumentation hợp lệ. Không kết luận mặc định rằng Byte Buddy không hiểu JDK.

### Tình huống E — Mockito class thiếu Byte Buddy Agent

**Hiện tượng:** `NoClassDefFoundError` hoặc `ClassNotFoundException` liên quan `net.bytebuddy.agent`.

**Định hướng:** resolved test runtime classpath thiếu dependency hoặc bị loại/đè version. Kiểm tra BOM/constraints/packaging, không khởi động một agent JAR bất kỳ để che lỗi thiếu class.

### Tình huống F — Chỉ static mock lớp JVM lõi bị từ chối

**Hiện tượng:** mock interface/final và static helper ứng dụng pass, nhưng cố mock `System` hoặc `Thread` lỗi.

**Định hướng:** đây có thể là **giới hạn của lớp đích**, không phải agent toàn cục. Dùng abstraction thời gian/cấu hình hoặc adapter. Không lấy thử nghiệm trên lớp lõi JVM làm bài kiểm tra duy nhất cho khả năng inline.

### Tình huống G — Test pass riêng nhưng fail khi suite chạy song song

**Hiện tượng:** `mockStatic` mở scope rồi một task khác không thấy mock hoặc test khác bị ảnh hưởng.

**Định hướng:** kiểm tra **scope gắn với thread**, đóng `MockedStatic`, thứ tự và concurrency. Không nhầm mọi vấn đề scope static mock với lỗi khởi tạo Byte Buddy. Nếu test suite chung dùng static mutable state, cần cô lập test thay vì reset plugin tùy ý.

### Tình huống H — Test khởi tạo mock thành công nhưng stubbing lỗi

**Hiện tượng:** mock được tạo và test chạy, rồi báo `UnnecessaryStubbingException`.

**Định hướng:** đã đi qua MockMaker. Vấn đề nằm ở stubbing không dùng hoặc sai nhánh; sửa Arrange/test, không thêm agent.

## 20. Bài tập tự kiểm tra

**Bài 1.** `Mockito.mock(Interface.class)` ném `Could not initialize plugin: MockMaker` trước khi bất kỳ `when` nào chạy. Có nên sửa matcher trước không?

**Đáp án:** Không. Lỗi xuất hiện ở tầng tạo mock/plugin, cần đọc nested cause và kiểm tra Mockito–Byte Buddy–JVM/agent.

**Bài 2.** Một test chỉ báo `A Java agent has been loaded dynamically` nhưng vẫn pass. Đó có phải bằng chứng Byte Buddy đang thất bại không?

**Đáp án:** Không. Đây có thể chỉ là cảnh báo chính sách dynamic attach. Cần kế hoạch tương thích nhưng không được xem warning tự nó là Mockito exception.

**Bài 3.** Test chạy JDK 21 nhưng một Byte Buddy cũ báo không hỗ trợ class file major 65. Có cần `--add-opens` trước tiên không?

**Đáp án:** Không. Dấu hiệu chính là version class file/bytecode support. Kiểm tra dependency resolution và nâng/đồng bộ bộ thư viện tương thích.

**Bài 4.** Vì sao `@ExtendWith(MockitoExtension.class)` không tự chữa lỗi agent attach?

**Đáp án:** Extension quản lý lifecycle Mockito trong JUnit; nó vẫn phụ thuộc MockMaker/Instrumentation đang hoạt động để tạo mock.

**Bài 5.** Mock interface pass nhưng mock final class fail. Một hướng giải thích hợp lệ là gì?

**Đáp án:** Maker hiện tại có thể không hỗ trợ final, ví dụ subclass maker. Kiểm tra maker và nhu cầu kỹ thuật trước khi sửa JVM.

**Bài 6.** Với `MockedStatic<IdGenerator>`, vì sao nên dùng `try-with-resources`?

**Đáp án:** Để đóng scope static mock, tránh rò behavior vào các test tiếp theo chạy trên cùng thread. Nó không giải quyết lỗi JVM class initialization.

**Bài 7.** Nếu test dùng `Clock.fixed` và `InvoiceIdSource` thay vì mock static `System`/`UUID`, có nghĩa JVM hoàn toàn không cần Mockito/Byte Buddy nữa không?

**Đáp án:** Không nếu vẫn dùng Mockito mock interface và maker mặc định cần khởi tạo. Nhưng thiết kế này giảm nhu cầu static instrumentation phức tạp; có thể dùng fake thay mock khi cần.

**Bài 8.** `NoSuchMethodError` liên quan `net.bytebuddy` gợi ý kiểm tra gì?

**Đáp án:** Binary incompatibility/version skew hoặc classpath mismatch; xem resolved artifacts, không chỉ flag attach.

**Bài 9.** Vì sao chạy `java -version` từ terminal chưa đủ để xác định JDK mà JUnit dùng?

**Đáp án:** IDE/build tool/test fork có thể dùng JDK khác. Cần xác minh phiên bản trong **JVM test thực**.

**Bài 10.** Mockito báo `WantedButNotInvoked` sau khi tạo mock thành công. Có nên gắn Java agent?

**Đáp án:** Không phải phản ứng đầu tiên. Đây là lỗi verification; kiểm tra nhánh SUT, mock instance, đối số và thời điểm callback.

**Bài 11.** `mockConstruction` có thể làm JVM bỏ qua static initializer đã thất bại không?

**Đáp án:** Không. Constructor interception và class initialization là những cơ chế khác; lỗi `<clinit>` cần xử lý ở thiết kế/khởi tạo class.

**Bài 12.** Vì sao một JAR bất kỳ không thể dùng ngay với `-javaagent`?

**Đáp án:** JVM đòi agent JAR có entry point/manifest tương thích; phải chọn artifact phù hợp với phiên bản Mockito và test runtime, không đoán từ tên file.

**Bài 13.** Nếu một test pass ở IDE và fail ở CI với lỗi attach, ba thông tin đầu tiên nên so sánh là gì?

**Gợi ý:** Test JVM/runtime image, Mockito–Byte Buddy resolved versions và JVM args/policy attach của **test process**.

**Bài 14.** Một thư viện khác cũng dùng Byte Buddy và ném `Unsupported class file major version`. Có nên quy ngay cho Mockito không?

**Đáp án:** Không. Đọc stack trace sâu, class đang bị transform và artifact thực sự ném lỗi trước khi kết luận.

**Bài 15.** Trong một test Spring, mock bean không xuất hiện trong context. Có nhất thiết là lỗi MockMaker không?

**Đáp án:** Không. Có thể là lỗi đăng ký bean hoặc slice configuration. Chỉ khi Mockito không tạo được object mock, kèm cause plugin/Byte Buddy/agent, mới điều tra theo nhóm lỗi bài này.

## Ghi nhớ

**Lỗi khởi tạo `MockMaker` là vấn đề ở tầng tạo test double, không phải một verification thất bại.** Muốn sửa đúng, hãy đọc **nested root cause**; xác định Mockito–Byte Buddy runtime versions, JDK/VM đang chạy test, maker được chọn và cách cung cấp Java Instrumentation. Phân biệt **dependency mismatch**, **bytecode version không hỗ trợ**, **attach bị hạn chế**, **maker không hỗ trợ final/static/constructor** và **cảnh báo dynamic agent load**. Dùng probe mock interface → final → static/construction khi phù hợp để khoanh vùng, không thử lớp lõi `System`/`Thread` làm probe. Chỉ cấu hình `-javaagent` khi JAR/version/test fork được hỗ trợ, không thêm JVM flags mò mẫm. Khi có thể, dùng interface, dependency injection, `Clock` và fake để giảm phụ thuộc instrumentation; sau khi mock hoạt động, tiếp tục kiểm tra **hợp đồng nghiệp vụ** với stubbing/`verify` vừa đủ thay vì khóa chặt chi tiết triển khai.
