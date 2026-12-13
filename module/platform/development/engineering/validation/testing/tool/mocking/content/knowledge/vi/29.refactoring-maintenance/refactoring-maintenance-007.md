# Nâng cấp Mockito, JUnit và JDK theo từng bước kiểm chứng

Một dự án Java có thể đang chạy ổn định với JUnit 4, một phiên bản Mockito cũ và JDK 11 hoặc 17. Khi cần dùng JUnit Jupiter, Mockito mới hơn và JDK hiện đại, việc thay cùng lúc nhiều dependency rồi chạy lại toàn bộ suite thường khiến nhóm không biết lỗi nằm ở **business logic, test fixture, test engine, bytecode instrumentation, build tool hay chính JDK**.

Một chiến lược an toàn hơn là **nâng cấp từng trục, ghi nhận kết quả từng bước và giữ đường quay lui rõ ràng**. Điều này đặc biệt quan trọng với module kiểm thử dùng test double và Mockito: thay đổi default answer, strict stubbing, mock maker, cách inject mock hoặc cách JUnit khởi tạo test có thể làm bài test đỏ dù chức năng ứng dụng chưa đổi.

> Quy tắc: **Giữ nguyên hành vi cần bảo vệ, đổi một nhóm nguyên nhân mỗi lượt, kiểm chứng trên đúng môi trường chạy và chỉ hợp nhất khi biết chính xác điều gì đã thay đổi.** Không coi “compile thành công” hay “số lượng test xanh bằng trước” là bằng chứng duy nhất.

Bài học thuộc chương **Tái cấu trúc và bảo trì**. Các ví dụ dùng Java 17, JUnit Jupiter và Mockito để kiểm thử một service thật; các đoạn JUnit 4 minh họa cách chuyển đổi có kiểm soát. Phiên bản library/JDK trong hệ thống thực tế phải được chọn theo tài liệu **của chính phiên bản đang triển khai**; không sao chép một danh sách “phiên bản mới nhất” đã có thể thay đổi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Tách riêng nâng cấp **JDK**, **JUnit Platform/Jupiter**, **Mockito** và **build plugins**.
2. Tạo đường cơ sở gồm toolchain, dependency graph, số test, thời gian chạy và các failure đã tồn tại.
3. Lập ma trận tương thích theo JDK, build tool, JUnit engine, Mockito và instrumentation.
4. Hiểu vai trò của `JUnit Platform`, `JUnit Jupiter`, `JUnit Vintage` và vì sao chỉ thay import `@Test` là chưa đủ.
5. Chuyển một test JUnit 4/Mockito runner sang JUnit Jupiter/`MockitoExtension` theo từng kịch bản.
6. Xử lý thay đổi `@Before`, `@Rule`, expected exceptions, timeout và parameterized tests.
7. Phân biệt lỗi strict stubbing, mock maker, agent và JPMS với regression nghiệp vụ.
8. Giữ mock, stub, fake, spy và static/construction mocks đúng ranh giới khi refactor.
9. Thiết lập kiểm chứng build/test/CI ở nhiều JDK mà không đổi nhiều yếu tố cùng lúc.
10. Đặt tiêu chí go/no-go, rollback và vệ sinh dependency trước khi hợp nhất.
11. Phân biệt unit test của service với integration/contract test của adapter sau nâng cấp.
12. Viết báo cáo migration có bằng chứng, giới hạn và việc còn phải kiểm tra.

## 2. Vì sao nâng cấp ba thứ cùng một lúc khó chẩn đoán?

Giả sử một lượt nâng cấp thay:

- JDK 17 → 21.
- JUnit 4 runner → JUnit Jupiter engine.
- Mockito 3/4 → Mockito 5 hoặc phiên bản mới hơn.
- Gradle/Maven plugin để chạy test.
- Byte Buddy, JaCoCo hoặc cấu hình Java agent.

Nếu CI báo:

```text
Tests run: 0
```

nguyên nhân thường thuộc **discovery/test engine hoặc cấu hình build**, không phải Mockito stubbing.

Nếu CI báo:

```text
UnnecessaryStubbingException
```

test **đã được chạy**, nhưng fixture có thể đang không phù hợp với strict stubbing được áp dụng.

Nếu CI báo:

```text
Could not initialize inline Byte Buddy mock maker
```

hãy kiểm tra tương thích JDK/instrumentation/agent, không vội sửa `when(...).thenReturn(...)`.

Nếu CI báo:

```text
expected: <255000> but was: <240000>
```

đây có thể là **regression nghiệp vụ**, cần xác minh kết quả thật trước khi đổ lỗi cho nâng cấp framework.

**Một pull request thay năm trục cùng lúc làm giảm khả năng xác định nguyên nhân.** Vì vậy nên chia thành các checkpoint có thể so sánh độc lập.

## 3. Các trục cần quản lý độc lập

| Trục | Thành phần | Rủi ro chính |
| --- | --- | --- |
| Ngôn ngữ & runtime | JDK biên dịch, `--release`, JDK chạy test | Bytecode không tương thích, access reflection, agent |
| Build | Gradle wrapper/Maven, compiler plugin, Surefire/Failsafe | Không discover test, classpath sai, toolchain không chạy |
| JUnit | Platform, Jupiter API/Engine, Vintage, extension | Test 0, lifecycle đổi, assertion/runner khác |
| Mockito | `mockito-core`, `mockito-junit-jupiter`, mock maker | Strictness, default answers, mock final/static, proxy |
| Bytecode/coverage | Byte Buddy, JaCoCo, ASM, agent config | Transform class thất bại, coverage khác, VM warnings |
| Framework ứng dụng | Spring TestContext/Boot version, AOP | Mock bean không đúng instance, context không khởi tạo |
| Test design | DI seam, matcher, captor, spy, global state | Test dễ vỡ khi refactor, false positive/negative |

Những trục này liên quan nhau, nhưng **không nên được coi là một thay đổi đơn nhất**. Có thể cần nâng một build plugin trước để nó hỗ trợ JDK mới; tuy nhiên, phải ghi rõ bước đó là **điều kiện tiên quyết** và chạy lại baseline ngay sau nó.

## 4. Các điều kiện tiên quyết không thể bù bằng “test vẫn xanh”

Trước khi chọn version, cần xác nhận:

1. **JDK tối thiểu của từng dependency**: có phiên bản Mockito/JUnit nào không hỗ trợ JDK cũ còn dùng để build hoặc test không?
2. **Build tool có chạy trên JDK đích không**: Gradle wrapper/Maven runtime và plugin đã được chứng minh tương thích chưa?
3. **Engine test có xuất hiện trên runtime classpath không**: Jupiter engine, Vintage khi còn JUnit 4?
4. **Byte Buddy/mock maker có hỗ trợ bytecode của JDK đích không**?
5. **CI có quyền sử dụng agent hoặc dynamic attach không** nếu có test inline/static/constructor mocking?
6. **JaCoCo hoặc agent khác** có xử lý được class file format mới không?
7. **Spring/test framework** có hỗ trợ chính xác những version đã chọn không?
8. **JPMS/module boundaries** có chặn runtime reflection/agent access không?

Một blocker thực sự ở đây phải được giải quyết trước khi nâng cấp; **không** lấy việc vài test đơn giản xanh làm bằng chứng rằng toàn bộ suite tương thích.

## 5. Sơ đồ nâng cấp có điểm kiểm soát

```mermaid
flowchart TD
    A["Ghi baseline trên stack cũ"] --> B{"Baseline đáng tin?"}
    B -- "Chưa" --> C["Phân loại failure/flaky, cố định fixture"]
    C --> B
    B -- "Có" --> D["Kiểm tra compatibility & build prerequisites"]
    D --> E["Chốt dependency & test engine, giữ JDK hiện tại"]
    E --> F["Chuyển một nhóm JUnit4 -> Jupiter"]
    F --> G{"Unit + integration + discovery PASS?"}
    G -- "Không" --> H["Sửa đúng nguyên nhân hoặc rollback checkpoint"]
    H --> F
    G -- "Có" --> I["Nâng Mockito, kiểm tra mock maker/strictness"]
    I --> J{"Các test mock/spy/static PASS?"}
    J -- "Không" --> H
    J -- "Có" --> K["Chạy trên JDK mới, chỉnh toolchain/agent"]
    K --> L{"CI matrix và test canary PASS?"}
    L -- "Không" --> H
    L -- "Có" --> M["Loại dependency cũ, báo cáo và hợp nhất"]
```

Đây là **thứ tự tham khảo**, không phải luật bắt buộc. Nếu dự án hiện tại quá cũ khiến JUnit Jupiter hoặc Mockito đích chưa hỗ trợ JDK đang dùng, hãy **nâng JDK/toolchain tối thiểu trước** theo yêu cầu tương thích và xác minh ngay sau mỗi đổi. Nguyên tắc bất biến là **mỗi checkpoint có phạm vi nhỏ và bằng chứng riêng**.

## 6. Ghi baseline trước khi thay dependency

Một baseline hữu ích chứa:

| Loại thông tin | Ví dụ nên lưu | Tác dụng |
| --- | --- | --- |
| JDK | `java -version` và JDK trong CI | Biết VM nào thực thi test |
| Build tool | `./gradlew --version` hoặc `mvn -version` | Biết wrapper/runtime thực tế |
| Dependency graph | Mockito, Byte Buddy, JUnit, JaCoCo, Spring versions | Phát hiện version kéo transitively |
| Test discovery | Số lượt test/class phát hiện | Phát hiện “BUILD SUCCESSFUL nhưng 0 tests” |
| Unit test status | Green/red/disabled + lý do | Không gán nợ cũ cho nâng cấp |
| Integration test status | Database/HTTP/Spring test nào đang chạy | Không bỏ qua ranh giới quan trọng |
| Thời gian chạy | Mốc trung vị hoặc khoảng điển hình | Nhận ra suite chậm do agent/context |
| Flaky tests | Test không ổn định đã biết | Phân biệt mới/cũ |
| Coverage & quality gates | Cách thu và ngưỡng đang dùng | Tránh so số đo khác cấu hình |

**Không chỉ lưu số lượng test source.** Một source file `@Test` có thể không được phát hiện nếu engine/config sai; báo cáo **số test thực sự chạy** mới hữu ích.

### Những lệnh kiểm tra được đề xuất

```bash
# Chỉ là lệnh tham khảo cho người thực hiện migration;
# không phải bước cần chạy trong nội dung học.
java -version
./gradlew --version
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency mockito-core \
  --configuration testRuntimeClasspath
./gradlew test
```

Với Windows PowerShell có thể dùng `.\gradlew.bat` và viết cả lệnh trên **một dòng**. Với Maven, xem `mvn -version`, `mvn dependency:tree` và `mvn test`. Hãy chạy qua **wrapper đã khóa** để giảm khác biệt máy.

Trong nhiệm vụ viết nội dung này không cần chạy bất kỳ build/test script nào; đây là **quy trình dành cho nhóm triển khai nâng cấp thực tế**.

## 7. Ghi lại bằng chứng thay vì “ở máy tôi vẫn chạy”

Tạo một bảng so sánh sau mỗi checkpoint:

| Checkpoint | JDK | JUnit engine | Mockito | Tests discovered | Failures | Kết luận |
| --- | --- | --- | --- | ---: | ---: | --- |
| B0 — baseline | cũ | hiện tại | hiện tại | 315 | 0 | Mốc tin cậy |
| B1 — build/JUnit | cũ | Jupiter + Vintage | hiện tại | 315 | 0 | Discovery được giữ |
| B2 — Mockito | cũ | Jupiter + Vintage | mục tiêu | 315 | 1 | Chưa qua; chẩn đoán |
| B3 — JDK | mới | Jupiter + Vintage | mục tiêu | — | — | Chỉ bắt đầu khi B2 ổn |

**Số liệu trên là ví dụ giả định**, không phải kết quả của module hiện tại.

Nếu `B2` thất bại, hãy phân loại một test cụ thể, sửa hoặc rollback. Không tiếp tục nhảy sang `B3` để hy vọng thay JDK sẽ làm lỗi biến mất.

### Thế nào là một checkpoint tốt?

- Chỉ một nhóm version/config được thay đổi có chủ đích.
- Có log dependency graph và test discovery tương ứng.
- Có unit test, vài test đại diện và integration test liên quan.
- Có điểm rollback dễ thực hiện.
- Có ghi chú “đã biết nhưng chưa giải quyết” tách khỏi failure mới.

## 8. Hiểu kiến trúc JUnit trước khi migration

Trong hệ sinh thái JUnit hiện đại, các tên sau không đồng nghĩa:

| Thành phần | Vai trò |
| --- | --- |
| **JUnit Platform** | Nền tảng discovery/execution test engine, tích hợp build/IDE |
| **JUnit Jupiter** | API `org.junit.jupiter.api` và engine chạy test Jupiter |
| **JUnit Vintage** | Engine chạy test JUnit 3/4 trên Platform khi còn cần giai đoạn chuyển tiếp |
| **JUnit 4** | API/runner `org.junit.Test`, `@RunWith`, `@Rule`, `Assert` cũ |
| **MockitoExtension** | Jupiter extension tạo mock và quản lý strict stubbing trong test |
| **MockitoJUnitRunner** | JUnit 4 runner; không phải Jupiter extension |

Việc đổi một import từ `org.junit.Test` sang `org.junit.jupiter.api.Test` **không tự chuyển** runner, rule, parameterized test hoặc engine configuration.

Một class có code Jupiter đúng nhưng thiếu Jupiter engine/test task `useJUnitPlatform()` phù hợp vẫn có thể **không chạy** trong một số cấu hình build.

### Vì sao Vintage chỉ là cầu nối?

Khi chưa thể sửa hàng trăm test JUnit 4 cùng lúc, Vintage giúp chạy nhiều test cũ trên JUnit Platform trong giai đoạn chuyển tiếp. Nhưng giữ Vintage mãi khiến suite có hai mô hình lifecycle và hai họ annotation. Nên ghi rõ:

- Test cũ nào đang dùng JUnit 4.
- Ai sở hữu việc chuyển.
- Khi nào có thể gỡ Vintage và JUnit 4 khỏi graph.

Không xóa Vintage **trước khi** xác minh không còn test JUnit 4 cần nó.

## 9. Bản đồ chuyển JUnit 4 sang Jupiter

| JUnit 4 | JUnit Jupiter | Cần lưu ý |
| --- | --- | --- |
| `org.junit.Test` | `org.junit.jupiter.api.Test` | Hai annotation khác package/engine |
| `@Before` | `@BeforeEach` | Lifecycle mỗi lượt test |
| `@After` | `@AfterEach` | Dọn resource per test |
| `@BeforeClass` | `@BeforeAll` | Mặc định static, trừ khi dùng `@TestInstance(PER_CLASS)` |
| `@AfterClass` | `@AfterAll` | Tương tự |
| `@Ignore` | `@Disabled` | Lý do và chính sách skip nên rõ |
| `Assert.assertEquals` | `Assertions.assertEquals` | Jupiter có overload, thông báo ở tham số cuối |
| `@Test(expected=...)` | `assertThrows(...)` | Chỉ định rõ đoạn code phải ném |
| `@Test(timeout=...)` | `@Timeout` hoặc `assertTimeout(...)` | Semantics interrupt/preemptive khác nhau |
| `@RunWith(MockitoJUnitRunner.class)` | `@ExtendWith(MockitoExtension.class)` | Thay runner bằng extension đúng framework |
| `@Rule TemporaryFolder` | `@TempDir` | Thư mục tạm được quản lý lifecycle |
| `@Rule ExpectedException` | `assertThrows(...)` | Assert type/cause/message theo contract |
| `@RunWith(Parameterized.class)` | `@ParameterizedTest` + provider | Mỗi trường hợp là invocation khác |
| `@Category` | `@Tag` | Build filters/CI phải đổi theo |
| `@Rule TestName` | `TestInfo` được inject | Không thay đổi tên test khi không cần |

Không phải mọi JUnit 4 `@Rule` có bản Jupiter tương đương một-một. Với custom rule, có thể phải viết **Extension** hoặc thay bằng một helper/`@BeforeEach` đơn giản. Hãy chuyển **từng loại rule** và kiểm chứng test tương ứng.

## 10. Ví dụ nghiệp vụ xuyên suốt: phê duyệt đơn hàng

Ta sử dụng một SUT **thật** với ba collaborator ở ranh giới ngoài:

1. `CatalogPort` lấy đơn giá.
2. `RiskPort` quyết định có cho phép tổng thanh toán hay không.
3. `ApprovalEvents` phát thông báo khi được duyệt.

```java
record OrderRequest(
        String orderId,
        String customerId,
        String sku,
        int quantity) {}

record OrderDecision(
        String orderId,
        long totalMinor,
        boolean approved) {}

interface CatalogPort {
    long unitPriceMinor(String sku);
}

interface RiskPort {
    boolean allow(String customerId, long totalMinor);
}

interface ApprovalEvents {
    void approved(String orderId, long totalMinor);
}
```

Đây là ví dụ với tiền được biểu diễn bằng `long` đơn vị nhỏ nhất, không dùng `double`. Trong hệ thống đa tiền tệ cần mô hình currency và rounding riêng; bài chỉ tập trung việc **giữ nguyên behavior qua nâng cấp công cụ**.

## 11. Service thật: một hợp đồng ổn định khi đổi test framework

```java
import java.util.Objects;

final class OrderApprovalService {
    private final CatalogPort catalog;
    private final RiskPort risk;
    private final ApprovalEvents events;

    OrderApprovalService(
            CatalogPort catalog,
            RiskPort risk,
            ApprovalEvents events) {
        this.catalog = Objects.requireNonNull(catalog);
        this.risk = Objects.requireNonNull(risk);
        this.events = Objects.requireNonNull(events);
    }

    OrderDecision decide(OrderRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.customerId() == null
                || request.customerId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException(
                    "Yêu cầu phê duyệt không hợp lệ");
        }

        long unit = catalog.unitPriceMinor(request.sku());
        if (unit < 0) {
            throw new IllegalStateException(
                    "Catalog trả đơn giá âm");
        }

        long total = Math.multiplyExact(
                unit, request.quantity());
        boolean approved = risk.allow(
                request.customerId(), total);

        if (approved) {
            events.approved(request.orderId(), total);
        }

        return new OrderDecision(
                request.orderId(), total, approved);
    }
}
```

**Hợp đồng test phải tiếp tục được bảo vệ qua migration:**

- Input invalid → `IllegalArgumentException` và **không gọi bất kỳ port nào**.
- Đơn giá âm → `IllegalStateException`, không gọi risk/event.
- Tràn số ở phép nhân → `ArithmeticException`, không gọi risk/event.
- Risk cho phép → trả `approved=true` và phát event với **đúng tổng tiền**.
- Risk từ chối → trả `approved=false`, **không phát event duyệt**.
- Nếu Catalog hoặc Risk ném exception → không phát event thành công.

Kết quả đáng quan tâm là **behavior của service** chứ không phải số lần gọi helper, tên runner hoặc test framework.

## 12. Kịch bản trước migration: JUnit 4 + Mockito runner

Một bài test cũ thường có cấu trúc:

```java
import org.junit.Test;
import org.junit.runner.RunWith;
import org.mockito.Mock;
import org.mockito.junit.MockitoJUnitRunner;

import static org.junit.Assert.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@RunWith(MockitoJUnitRunner.class)
public class OrderApprovalServiceJunit4Test {
    @Mock public CatalogPort catalog;
    @Mock public RiskPort risk;
    @Mock public ApprovalEvents events;

    @Test
    public void approvedOrderHasCorrectTotal() {
        when(catalog.unitPriceMinor("SKU-1"))
                .thenReturn(120_000L);
        when(risk.allow("C-7", 240_000L))
                .thenReturn(true);

        OrderApprovalService service =
                new OrderApprovalService(catalog, risk, events);
        OrderDecision result = service.decide(
                new OrderRequest("O-7", "C-7", "SKU-1", 2));

        assertEquals(
                new OrderDecision("O-7", 240_000L, true),
                result);
        verify(events).approved("O-7", 240_000L);
    }
}
```

Đây là **phiên bản trước** của một kịch bản nhằm so sánh, không phải một test thêm vào cùng class Jupiter phía sau. Tên class/engine cần phân biệt trong giai đoạn hai hệ cùng tồn tại.

### Những điều cần giữ lại

1. Đầu vào `orderId=O-7, customerId=C-7, sku=SKU-1, quantity=2`.
2. Unit price `120_000`, total `240_000`.
3. Risk nhận đúng customer và tổng.
4. Event chỉ phát sau khi được duyệt.
5. Kết quả trả về đúng record.

### Những điều có thể thay

- Import `@Test` và assertion.
- Mockito runner → Jupiter extension.
- Vị trí tạo SUT, nếu cần chuẩn hóa fixture.
- Tên test theo cấu trúc dễ đọc.

**Không đổi business rule cùng lúc chỉ để hoàn thành migration**, trừ khi bug đã được phát hiện và có test tách riêng bảo vệ việc sửa.

## 13. Sau migration: JUnit Jupiter + MockitoExtension

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class OrderApprovalServiceTest {
    @Mock CatalogPort catalog;
    @Mock RiskPort risk;
    @Mock ApprovalEvents events;

    OrderApprovalService service;

    @BeforeEach
    void setUp() {
        service = new OrderApprovalService(
                catalog, risk, events);
    }

    @Test
    void decide_khiRiskChoPhep_traTongDungVaPhatEvent() {
        when(catalog.unitPriceMinor("SKU-1"))
                .thenReturn(120_000L);
        when(risk.allow("C-7", 240_000L))
                .thenReturn(true);

        OrderDecision actual = service.decide(
                new OrderRequest("O-7", "C-7", "SKU-1", 2));

        assertEquals(
                new OrderDecision("O-7", 240_000L, true),
                actual);
        verify(catalog).unitPriceMinor("SKU-1");
        verify(risk).allow("C-7", 240_000L);
        verify(events).approved("O-7", 240_000L);
    }

    @Test
    void decide_khiRiskTuChoi_khongPhatEvent() {
        when(catalog.unitPriceMinor("SKU-1"))
                .thenReturn(120_000L);
        when(risk.allow("C-7", 240_000L))
                .thenReturn(false);

        OrderDecision actual = service.decide(
                new OrderRequest("O-7", "C-7", "SKU-1", 2));

        assertEquals(
                new OrderDecision("O-7", 240_000L, false),
                actual);
        verifyNoInteractions(events);
    }

    @Test
    void decide_khiQuantityKhongHopLe_dungTruocIO() {
        assertThrows(IllegalArgumentException.class,
                () -> service.decide(
                        new OrderRequest("O-7", "C-7", "SKU-1", 0)));
        verifyNoInteractions(catalog, risk, events);
    }
}
```

Bài test tiếp tục **gọi SUT thật**, còn các port I/O được mock. MockitoExtension chuẩn bị `@Mock` trước `@BeforeEach`, nên constructor injection lúc này nhận đúng mock.

**Điểm kiểm chứng:** khi chuyển runner sang extension, test phải tiếp tục bắt được tình huống **total sai** hoặc **phát event khi bị từ chối**. Một migration chỉ giữ “test xanh” nhưng thay `assertEquals(...)` bằng `assertNotNull(...)` đã làm giảm độ bảo vệ.

## 14. Không dùng @Mock và @InjectMocks theo cách che phụ thuộc bị thiếu

`@InjectMocks` của Mockito có thể giúp tạo/inject SUT, nhưng nó **không phải container DI tổng quát** và không tự xây đầy đủ application graph.

Ví dụ rủi ro:

```java
@ExtendWith(MockitoExtension.class)
class IncompleteInjectionTest {
    @Mock CatalogPort catalog;
    // Không có @Mock RiskPort hay ApprovalEvents.
    @InjectMocks OrderApprovalService service;
}
```

Constructor của `OrderApprovalService` dùng `Objects.requireNonNull`, nên setup có thể fail sớm do thiếu dependency. Nếu constructor không kiểm tra null, lỗi có thể chỉ xuất hiện khi test chạy vào nhánh cần collaborator đó.

**Cách phòng tránh trong migration:** với service có vài port bắt buộc, constructor injection tường minh trong `@BeforeEach` thường dễ debug hơn việc trông cậy vào field/constructor matching của `@InjectMocks`. Không vì nâng Mockito mà thêm `@InjectMocks` vào mọi test.

### Vì sao tạo SUT ở field initializer có thể sai?

```java
@Mock CatalogPort catalog;
@Mock RiskPort risk;
@Mock ApprovalEvents events;

// SAI: field initializer chạy trước khi extension điền @Mock.
OrderApprovalService service =
        new OrderApprovalService(catalog, risk, events);
```

`@Mock` là annotation, không tự tạo giá trị trước khi JUnit/Mockito extension thực thi. Đưa việc khởi tạo service vào `@BeforeEach` hoặc dùng cách dựng constructor có kiểm soát.

## 15. Chuyển expected exception: không bắt quá rộng

Trong JUnit 4:

```java
@Test(expected = IllegalArgumentException.class)
public void rejectsZeroQuantity() {
    service.decide(
            new OrderRequest("O-7", "C-7", "SKU-1", 0));
}
```

Trong Jupiter:

```java
@Test
void decide_khiQuantityBangKhong_nemInvalidArgument() {
    IllegalArgumentException thrown = assertThrows(
            IllegalArgumentException.class,
            () -> service.decide(
                    new OrderRequest("O-7", "C-7", "SKU-1", 0)));

    assertEquals(
            "Yêu cầu phê duyệt không hợp lệ",
            thrown.getMessage());
    verifyNoInteractions(catalog, risk, events);
}
```

**Khác biệt quan trọng:**

- `assertThrows` giới hạn **đúng đoạn code** được phép ném.
- Có thể kiểm tra `getCause()`, mã lỗi và tác dụng phụ sau khi exception xảy ra.
- Với JUnit Jupiter, `assertThrows(BaseException.class, ...)` chấp nhận subtype; dùng `assertThrowsExactly(...)` nếu contract đòi đúng class và phiên bản Jupiter hỗ trợ.
- Không dùng `assertThrows(Exception.class, ...)` để bắt mọi thứ; một NPE do fixture hỏng có thể làm test xanh sai.

Nếu message phục vụ localization/copywriting và **không thuộc hợp đồng ổn định**, chỉ nên assert exception type hoặc error code thay vì nguyên câu chữ. Trong ví dụ ở trên, message được minh họa như một phần hợp đồng cụ thể.

## 16. Chuyển timeout: chú ý khác biệt semantics

JUnit 4 có thể dùng:

```java
@Test(timeout = 2000)
public void completesWork() {
    // ...
}
```

Trong Jupiter, có thể dùng `@Timeout`:

```java
@Test
@org.junit.jupiter.api.Timeout(
        value = 2,
        unit = java.util.concurrent.TimeUnit.SECONDS)
void completesWork() {
    // ...
}
```

Hoặc assert thời gian theo công việc cần kiểm tra:

```java
assertTimeout(
        java.time.Duration.ofSeconds(2),
        () -> service.compute());
```

Ở đây `compute()` chỉ là method minh họa, không thuộc `OrderApprovalService`.

**Cẩn trọng:**

- `assertTimeout(...)` đo thời gian thực thi và **không tự hủy task** chỉ vì quá hạn.
- `assertTimeoutPreemptively(...)` thực thi trong một thread khác và có thể làm thay đổi semantics của `ThreadLocal`, transaction context hoặc security context.
- `@Timeout` có chính sách thread mode và cấu hình, không tự đóng executor, socket hoặc release latch do test tạo.
- Test bất đồng bộ nên dùng `Future.get(timeout, unit)` hoặc completion signal bao phủ đúng công việc; tránh `Thread.sleep(...)`.

Khi chuyển từ JUnit 4 timeout, **đừng chỉ đổi annotation**. Hãy xác minh công việc nào được giới hạn, có cơ chế cancel/cleanup không và có lệ thuộc thread-local hay không.

## 17. Chuyển @Rule, @ClassRule và fixture tài nguyên

Một số JUnit 4 rule có cách viết Jupiter tương ứng:

| Trước | Sau | Điều phải xác minh |
| --- | --- | --- |
| `TemporaryFolder` | `@TempDir Path` | Đường dẫn được tạo riêng và cleanup |
| `ExpectedException` | `assertThrows(...)` | Scope của đoạn code ném lỗi |
| `TestName` | `TestInfo` | Tên hiển thị và test method |
| Custom `TestRule` | Jupiter extension/helper | Hook chạy trước/sau và mức scope |
| `@ClassRule` | `@BeforeAll`/`@AfterAll` hoặc extension | Resource được chia sẻ có thread-safe không? |

Ví dụ Jupiter:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;

class FileExportTest {
    @TempDir Path tempDir;

    @Test
    void createsFile() throws Exception {
        Path output = tempDir.resolve("export.txt");
        Files.writeString(output, "ready");
        assertEquals("ready", Files.readString(output));
    }
}
```

Trong ví dụ, tài nguyên local được cô lập bằng `@TempDir`, không cần mock `Files` static. Với ứng dụng có adapter filesystem riêng, có thể unit test service bằng port và giữ một test integration nhỏ cho adapter thật.

## 18. Parameterized test: không giữ nguyên runner cũ

Trong JUnit 4, `@RunWith(Parameterized.class)` có thể tạo cả test class theo các bộ input. Trong Jupiter, dùng `@ParameterizedTest`:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;

@ParameterizedTest(name = "quantity={0} bị từ chối")
@ValueSource(ints = {-10, -1, 0})
void decide_rejectsNonPositiveQuantity(int quantity) {
    assertThrows(IllegalArgumentException.class,
            () -> service.decide(
                    new OrderRequest("O-7", "C-7", "SKU-1", quantity)));
    verifyNoInteractions(catalog, risk, events);
}
```

Method đặt bên trong lớp `OrderApprovalServiceTest` có mock fixture và service ở mục 13. Với Jupiter, mỗi bộ tham số là một lượt chạy có thể được báo riêng, giúp biết **input nào** thất bại.

Nếu test JUnit 4 có shared mutable fixture hoặc khởi tạo static theo cả class, hãy rà lại lifecycle của mỗi invocation. Đừng tự động đặt `@TestInstance(PER_CLASS)` chỉ để tiện giữ state: nó có thể làm các case ảnh hưởng nhau.

## 19. Chuyển Mockito runner và rule sang extension đúng cách

| Dự án JUnit 4 | Jupiter |
| --- | --- |
| `@RunWith(MockitoJUnitRunner.class)` | `@ExtendWith(MockitoExtension.class)` |
| `@Rule public MockitoRule rule = MockitoJUnit.rule();` | `@ExtendWith(MockitoExtension.class)` |
| `org.junit.Before` | `org.junit.jupiter.api.BeforeEach` |
| `MockitoAnnotations.initMocks(this)` hoặc setup cũ | Ưu tiên extension, hoặc `openMocks(this)` kèm đóng scope |

### Không kết hợp hai cơ chế khởi tạo tùy tiện

Sai:

```java
@ExtendWith(MockitoExtension.class)
class MixedLifecycleTest {
    @Mock CatalogPort catalog;

    @BeforeEach
    void init() {
        MockitoAnnotations.openMocks(this);
        // Có thể tạo mock lại và bỏ quên AutoCloseable.
    }
}
```

Nếu muốn tự quản lý annotation, **không dùng extension**:

```java
private AutoCloseable mockScope;

@BeforeEach
void init() {
    mockScope = MockitoAnnotations.openMocks(this);
}

@AfterEach
void closeMocks() throws Exception {
    mockScope.close();
}
```

Trong snippet này, cần các imports từ `org.junit.jupiter.api` và `org.mockito.MockitoAnnotations`. Không dùng `openMocks(this)` như phép thay thế vô điều kiện cho extension; nó tạo thêm trách nhiệm cleanup.

## 20. Mockito upgrade: strict stubbing có thể làm lộ lỗi fixture cũ

Một số suite cũ sử dụng stubbing chung:

```java
@BeforeEach
void setUp() {
    service = new OrderApprovalService(catalog, risk, events);

    when(catalog.unitPriceMinor("SKU-1"))
            .thenReturn(120_000L);
    when(risk.allow("C-7", 240_000L))
            .thenReturn(true);
}
```

Nhưng test invalid input dừng ở validation và **không gọi hai stub**:

```java
assertThrows(IllegalArgumentException.class,
        () -> service.decide(
                new OrderRequest("O-7", "C-7", "SKU-1", 0)));
```

Với `MockitoExtension` và strict stubbing, test có thể báo `UnnecessaryStubbingException`. Đây không nhất thiết là regression của service: nó cho biết **fixture đang tạo hành vi giả không được dùng**.

**Cách sửa đúng:** giữ `@BeforeEach` chỉ để tạo SUT, còn stubbing nằm trong từng `@Test`.

### PotentialStubbingProblem

Nếu test stub:

```java
when(catalog.unitPriceMinor("SKU-OTHER"))
        .thenReturn(120_000L);
```

nhưng service gọi `unitPriceMinor("SKU-1")`, có thể xuất hiện thông báo stubbing mismatch trong strict mode. Hãy kiểm tra **argument thực tế**, không đổi ngay mọi stub thành `anyString()`.

### Khi nào dùng lenient?

`lenient()` có thể hữu ích cho một stubbing có lý do chính đáng được dùng khác nhau qua nhiều nhánh hoặc fixture chung không dễ tách. Nhưng nó phải là ngoại lệ **được giải thích**, không phải cờ mặc định cho cả suite để hoàn tất nâng cấp.

## 21. Matcher và captor: giữ những assertion bảo vệ hợp đồng

Trong Mockito, khi dùng matcher cho một tham số trong cùng invocation, những tham số còn lại cũng cần matcher:

```java
// Không hợp lệ: trộn matcher với literal.
verify(risk).allow("C-7", anyLong());

// Hợp lệ: cả hai tham số dùng matcher.
verify(risk).allow(eq("C-7"), anyLong());
```

Nhưng nếu mục tiêu là bảo vệ **đúng tổng tiền**, tốt hơn là:

```java
verify(risk).allow("C-7", 240_000L);
```

Không nên thay hết verify cụ thể bằng matcher rộng chỉ vì sau nâng cấp test báo sai. Điều đó có thể che lỗi truyền `totalMinor` sai.

### ArgumentCaptor có thật sự cần thiết?

Với method có hai tham số đơn giản, literal verify ở trên rõ ràng. Nếu port nhận DTO lớn, có thể capture:

```java
record RiskCheck(
        String customerId,
        long totalMinor,
        String source) {}

interface RiskRequestPort {
    boolean allow(RiskCheck check);
}
```

Test có thể dùng `ArgumentCaptor<RiskCheck>` để assert `customerId`, `totalMinor` và `source` trên object thực tế do SUT gửi. Đừng chỉ verify một mock helper nội bộ; hãy bảo vệ dữ liệu qua **ranh giới có ý nghĩa**.

## 22. Default answers và Optional: đừng để test xanh nhờ giá trị ngẫu nhiên

Mockito mock chưa stub có thể trả `0` cho primitive, `false` cho boolean, `null` cho nhiều reference hoặc container rỗng theo return type/cấu hình.

Khi nâng Mockito, **không nên xây hợp đồng test trên những chi tiết default answer** nếu chúng không phải mục đích của bài test.

Ví dụ:

```java
interface UserRepository {
    java.util.Optional<String> findEmail(String userId);
}
```

Test “không tìm thấy” nên stub rõ:

```java
when(repository.findEmail("U-404"))
        .thenReturn(java.util.Optional.empty());
```

Nếu test bỏ stubbing và vô tình nhận `Optional.empty()` mặc định, nó có thể xanh dù setup thiếu kịch bản. Tương tự, mock `RiskPort.allow(...)` chưa stub thường trả `false`, khiến test “bị từ chối” xanh dù người viết quên mô tả phản hồi risk.

**Ranh giới rõ ràng + dữ liệu được khai báo tường minh** làm suite bền hơn trước sự thay đổi defaults giữa các phiên bản.

## 23. Spy trong upgrade: chú ý method thật chạy lúc Arrange

Một spy có thể thực thi method thật khi setup:

```java
class LocalRates {
    long lookup(String sku) {
        throw new IllegalStateException(
                "Không gọi hệ thống thật trong unit test");
    }
}

LocalRates spyRates = spy(new LocalRates());

// Rủi ro: khi(spy.method()) gọi method thật ngay lúc stub.
when(spyRates.lookup("SKU-1")).thenReturn(120_000L);
```

Nếu phải spy, dùng:

```java
doReturn(120_000L)
        .when(spyRates)
        .lookup("SKU-1");
```

`doReturn(...)` không cần thực thi implementation `lookup(...)` tại lúc thiết lập stubbing. Tuy nhiên, **không dùng spy chỉ vì không thể test một collaborator**: nếu code gọi database/HTTP, hãy tách port và mock đúng dependency ngoài.

Trong migration, các test spy cũ nên được đánh dấu là **rủi ro cao**, nhất là khi real method có side effect, global state hoặc chạm thread.

## 24. Mockito 5, inline mock maker và Java agent

Một thay đổi quan trọng ở các dòng Mockito hiện đại: **Mockito 5 sử dụng inline mock maker theo mặc định trong nhiều cấu hình** và yêu cầu Java tối thiểu mới hơn Mockito cũ (Mockito 5 yêu cầu Java 11 trở lên). Inline mocking giúp hỗ trợ những khả năng như mock final class và scoped static/construction mocking, nhưng có phụ thuộc vào **instrumentation**.

**Không nên suy rằng bản nâng cấp chỉ là thay số version**:

- Mock maker có thể đổi cách tạo mock; các test final/static có thể bắt đầu hoạt động hoặc gặp vấn đề môi trường.
- Một môi trường CI khóa quyền attach agent có thể không cho phép một số thao tác inline.
- Java 21 và các JDK sau nó có chính sách/cảnh báo liên quan dynamic agent loading; JEP 451 là điểm cần xem khi thiết kế cấu hình test.
- Mockito, Byte Buddy, JaCoCo và JDK phải có tập phiên bản tương thích với nhau.
- Không thêm dependency `mockito-inline` cũ theo thói quen; hãy kiểm tra **hướng dẫn của đúng dòng Mockito** đang dùng.

### Cần làm gì?

1. Xác nhận mock maker đang có hiệu lực trong test runtime.
2. Thử ít nhất một test mock **interface** và, nếu thật sự dùng, một test mock **final/static/constructor**.
3. Kiểm tra VM warnings và stack trace trong CI, không chỉ laptop.
4. Nếu phiên bản Mockito khuyến nghị **explicit Java agent** ở JDK mới, cấu hình theo tài liệu phiên bản đó thay vì chỉ thêm `-XX:+EnableDynamicAgentLoading` để giấu cảnh báo.
5. Nếu CI không cho instrumentation, cân nhắc giảm yêu cầu inline bằng **port/factory/adapter**, hoặc cấu hình mock maker tương thích với nhu cầu.

Không có một dòng `jvmArgs(...)` chung bảo đảm chạy đúng cho mọi Mockito/JDK/Gradle/Maven. Ví dụ cấu hình agent ở mục sau chỉ là khung minh họa cần đối chiếu với thư viện cụ thể.

## 25. Scoped static/constructor mocks: những test cần chạy canary

Mockito hỗ trợ các API như:

```java
try (MockedStatic<LegacyTaxApi> api =
             Mockito.mockStatic(LegacyTaxApi.class)) {
    api.when(() -> LegacyTaxApi.rate("VN"))
            .thenReturn(10L);

    assertEquals(10L, LegacyTaxApi.rate("VN"));
}
```

`LegacyTaxApi` là class giả định minh họa; snippet yêu cầu import `MockedStatic`, `Mockito` và assertion JUnit. **Không dùng đoạn test chỉ gọi lại mock này làm bằng chứng business logic**; nó chỉ là smoke test của mock maker. Test thật phải gọi một **service production** có sử dụng `LegacyTaxApi`.

Các điều kiện cần kiểm tra:

- Scope đóng đúng bằng `try-with-resources`.
- Không để static mock mở xuyên nhiều test.
- Scoped mock gắn với thread tạo scope; nếu SUT chuyển sang worker khác, không giả định mock áp dụng ở worker.
- Không mở đồng thời nhiều scope xung đột trên cùng class/thread.
- Không xem static/constructor mocking là giải pháp lâu dài cho thiết kế có dependency ẩn.

**Khi refactor được**, cách bền vững là inject `Clock`, client factory hoặc interface port, giữ static API trong adapter. Test service không cần instrumentation đặc biệt.

## 26. JPMS và reflection: hiểu khi nào phải mở package

Nếu dự án dùng `module-info.java`, Java Platform Module System (JPMS) làm rõ ranh giới module. Khi nâng JDK hoặc mocking framework, một số reflective access có thể không còn hợp lệ.

```java
module example.checkout {
    exports example.checkout.api;
}
```

Đây chỉ là ví dụ cấu trúc module. Trong trường hợp thật:

- `requires` khai báo module dependency theo compile/module graph.
- `exports` cho phép module khác truy cập **public API** của package.
- `opens` cho phép reflective access sâu trong phạm vi quy định.
- Test trên module path khác test trên classpath/unnamed module.
- Một test được patch vào module đang test có thể có quyền truy cập khác test đặt ở module độc lập.

Các VM options như `--add-opens` hoặc `--patch-module` có thể là giải pháp **có giới hạn** cho test hoặc công cụ, nhưng phải biết **module và package nào cần mở, cho ai, vì sao**.

**Không thêm `--add-opens=ALL-UNNAMED` không có đích cụ thể**. `ALL-UNNAMED` là target của một tùy chọn mở package, không phải câu lệnh tự đủ; và mở rộng reflective access không thay thế việc thiết kế public port hoặc test boundary đúng.

Nếu test chỉ cần mock interface đã được inject, không nhất thiết phải mở cả module cho mọi class. Hãy ưu tiên bề mặt truy cập tối thiểu.

## 27. Cấu hình Gradle Kotlin DSL có thể kiểm chứng

Đây là **khung tham khảo**, không phải script chạy nguyên văn vì version placeholders cần thay:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:<junit-version>"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")

    testImplementation("org.mockito:mockito-core:<mockito-version>")
    testImplementation(
        "org.mockito:mockito-junit-jupiter:<mockito-version>"
    )
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

**Ghi chú:**

- `<junit-version>` và `<mockito-version>` phải thay bằng version đã chọn và kiểm tra compatibility; code block không chạy nguyên văn.
- Dùng **JUnit BOM** để giảm rủi ro lẫn nhiều phiên bản Platform/Jupiter/Engine.
- Hai module Mockito `mockito-core` và `mockito-junit-jupiter` nên dùng version tương thích/cùng dòng do dependency management giải quyết.
- Nếu còn JUnit 4, cần dependency JUnit 4 và **Vintage engine** phù hợp với dòng JUnit Platform đang dùng, và phải đo test discovery trước khi gỡ.
- Plugin Gradle và wrapper có thể cần nâng **trước khi chạy JDK mới**; toolchain không thay thế điều kiện đó.
- Spring Boot có dependency management riêng; tránh cưỡng ép các version xung đột với BOM của Boot mà không đánh giá.

### Một cấu hình chuyển tiếp có Vintage

```kotlin
dependencies {
    // Khi còn test JUnit 4 trong giai đoạn migration:
    testImplementation("junit:junit:4.13.2")
    testRuntimeOnly("org.junit.vintage:junit-vintage-engine")
}
```

Đoạn bổ sung này được đặt cùng BOM và `useJUnitPlatform()` ở block trên. Vintage là cầu nối cho các test cũ, **không phải lý do giữ hai engine mãi**.

## 28. Maven: kiểm soát BOM, compiler và Surefire

Với Maven, cần kiểm tra ít nhất:

1. `maven-compiler-plugin` và `maven.compiler.release` có phù hợp JDK chạy build không?
2. `maven-surefire-plugin` phiên bản đã chọn có hỗ trợ JUnit Platform trên stack đó không?
3. `maven-failsafe-plugin` có cấu hình integration test và engine tương ứng chưa?
4. Dependency JUnit Jupiter/Mockito có bị override bởi BOM ứng dụng không?
5. Dependency `junit-jupiter-engine`/Platform runtime có sẵn nếu cấu hình không dùng aggregate?

Khung minh họa:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <junit.version>REPLACE_WITH_VERIFIED_VERSION</junit.version>
    <mockito.version>REPLACE_WITH_VERIFIED_VERSION</mockito.version>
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
```

**Chú ý:** đây là **một phần `pom.xml`**, không bao gồm cấu hình plugins/Surefire cụ thể. Để chạy thật cần chọn phiên bản `maven-surefire-plugin` hỗ trợ dòng JUnit Platform hiện tại, rồi kiểm tra test discovery từ report. Nếu dependency là Spring Boot starter test, hãy đối chiếu BOM của ứng dụng trước khi khai báo thủ công.

### Không để hai cơ chế quản lý version mâu thuẫn

Một Spring Boot BOM, một JUnit BOM và các version tường minh có thể dẫn tới **resolution khó đoán nếu không kiểm tra effective dependency tree**. Chỉ dùng BOM phù hợp với chính sách dự án, kiểm tra artifact thực tế được chọn và ghi lại quyết định; không ghép mọi dependencyManagement block theo hướng “càng nhiều càng an toàn”.

## 29. JDK toolchain khác JDK chạy build

Một nhầm lẫn quan trọng:

```text
JDK chạy Gradle/Maven
    khác có thể với
JDK compiler do toolchain chọn
    khác có thể với
JDK chạy unit/integration tests
```

Với Gradle, Java Toolchains giúp chỉ định compiler/runtime cho task được cấu hình tương ứng. Nhưng **Gradle daemon** vẫn cần một JDK mà chính phiên bản Gradle hỗ trợ. Với Maven, toolchains và Surefire JVM forks cũng cần kiểm tra riêng.

### Lộ trình an toàn khi hướng đến Java 21 từ 17

1. Giữ `--release 17` hoặc toolchain Java 17 cho code production, trước tiên chạy test trên JDK runtime tương thích mới (nếu build tool hỗ trợ).
2. Xác minh agent/Mockito/coverage trên runtime mới.
3. Chỉ sau đó cân nhắc đổi target/release sang 21 nếu ứng dụng thực sự cần bytecode/API của Java 21.
4. Nếu vẫn phát hành artifact cho Java 17, **không** tăng `--release` lên 21 chỉ vì CI đã có JDK 21.

Đây là một ví dụ có chủ đích cho **phân tách compile target và test runtime**. Không phải mọi dự án đều có thể chạy một binary 17 trên 21 mà không thay đổi config/module/agent; phải kiểm chứng trên suite thật.

## 30. CI matrix: chạy trên môi trường có ý nghĩa

Một ma trận migration có thể chia:

| Trục | Giá trị minh họa | Lý do |
| --- | --- | --- |
| OS | Linux runner chính, Windows nếu release hỗ trợ | Phát hiện khác biệt filesystem/process |
| JDK | 17 và 21 trong thời gian chuyển tiếp | Xác minh backward compatibility |
| Test engine | Jupiter; Vintage tạm thời | Phát hiện test bị bỏ qua |
| Test nhóm | Unit, adapter, Spring, integration | Không chỉ bảo vệ logic thuần |
| Agent configuration | Có/không quyền attach tùy CI chính thức | Phát hiện giới hạn inline mocking |
| Parallelism | Test suite normal và một job chạy song song | Phát hiện shared state, scope rò rỉ |

**Không cần nhân tất cả chiều thành một ma trận khổng lồ.** Chọn các ô đại diện cho môi trường đang hỗ trợ và các rủi ro đã biết. Job CI quan trọng phải chạy **đúng image, JDK và quyền** được phép dùng ở production pipeline.

### Lệnh tham khảo

```bash
# Chạy test tổng thể.
./gradlew test

# Chạy một test canary cụ thể.
./gradlew test --tests '*OrderApprovalServiceTest'

# Kiểm tra version Mockito được resolve.
./gradlew dependencyInsight \
  --dependency mockito-core \
  --configuration testRuntimeClasspath

# Maven tương ứng:
mvn -version
mvn dependency:tree
mvn test
```

**Không coi `BUILD SUCCESSFUL` là đủ:** kiểm tra HTML/XML report, số test đã chạy, skipped/disabled, và dấu hiệu engine không discover được test cũ. Với JUnit Platform, lỗi `0 tests` là tín hiệu migration cần xử lý ngay.

## 31. Test canary nên có những loại nào?

Trước khi chạy hàng nghìn test, chọn một nhóm nhỏ có nhiều hình thái:

| Canary | Xác minh gì? | Lỗi thường bắt được |
| --- | --- | --- |
| Mock interface + stubbing | Mockito cơ bản và Jupiter extension | Mock chưa init, wrong engine |
| Invalid input không có interactions | Fixture và strict stubbing | Unnecessary stubs |
| `ArgumentCaptor` | Matcher và verify object thực tế | Wrong argument, API overload |
| Spy `doReturn(...)` | Partial mock có kiểm soát | Real method bị gọi lúc setup |
| Scoped `mockStatic` nếu cần | Inline mock maker và agent | Agent attach/class transformation |
| Constructor mock nếu cần | Mock maker và scope | Unsupported transformation |
| Test `CompletableFuture` | Exception/completion đúng | Flaky verify quá sớm |
| Jupiter parameterized test | Params engine và discovery | Không tìm thấy test cases |
| Test JUnit 4 qua Vintage | Engine chuyển tiếp | Test cũ biến mất |
| Spring bean override | Đúng bean được inject | Mock fixture khác bean context |
| JPMS test | Module exports/opens | `InaccessibleObjectException` |
| Integration adapter | JDBC/HTTP/serialization | Unit xanh nhưng mapping hỏng |

**Cách dùng:** chạy canary đầu tiên sau mỗi checkpoint để định vị lỗi nhanh. Sau khi canary xanh, chạy suite rộng và CI matrix; canary **không thay thế** full suite.

## 32. Test migration bằng cách chứng minh assertion còn “cắn”

Một bài test chuyển framework có thể xanh nhưng đã mất ý nghĩa nếu trong quá trình sửa test người ta:

- Bỏ `assertEquals(expectedTotal, actualTotal)`.
- Thay `verify(events).approved("O-7", 240_000L)` bằng `verify(events).approved(anyString(), anyLong())`.
- Thay `assertThrows(IllegalArgumentException.class, ...)` bằng `assertThrows(Exception.class, ...)`.
- Dùng `lenient` hoặc `niceMock` để cho phép mọi interaction.
- Mock luôn **chính SUT** thay vì các dependency ngoài.

Hãy tự hỏi test còn bắt được **mutation có chủ đích** nào:

| Mutation vào `OrderApprovalService` | Test phải fail |
| --- | --- |
| Không nhân với quantity | Happy path `totalMinor` |
| Truyền sai customerId sang RiskPort | Verify `risk.allow("C-7",240000)` |
| Phát event khi risk từ chối | `verifyNoInteractions(events)` |
| Không phát event khi cho phép | Verify event success |
| Bỏ validation quantity | Invalid input test |
| Cho phép đơn giá âm | Negative price test |
| Dùng phép nhân không kiểm tra overflow | Overflow test |

Không nhất thiết chạy mutation testing tool tại mỗi migration, nhưng **lập luận bằng mutation** giúp phát hiện test bị yếu đi do sửa cho xanh.

## 33. Nâng JDK: phân biệt compile-time, runtime và reflection

Khi chuyển JDK, lỗi có thể xuất hiện ở các lớp khác nhau:

| Dấu hiệu | Nơi cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Bytecode target vs runtime | Dùng runtime phù hợp hoặc giảm `--release` |
| Compiler báo API không tồn tại | `--release`, source/target | Không dùng Java API mới khi target thấp |
| `InaccessibleObjectException` | JPMS/reflection | Mở đúng package/đổi thiết kế theo module |
| `Could not initialize mock maker` | Mockito + Byte Buddy + agent | Xem hỗ trợ JDK/attach/config |
| Class transformation lỗi | JaCoCo/Byte Buddy/ASM | Nâng component hỗ trợ bytecode mới |
| `NoClassDefFoundError`/`NoSuchMethodError` | Dependency conflict | Kiểm tra runtime classpath và BOM |
| Test dùng thời gian/hệ thống khác | Clock/locale/zone | Inject `Clock`, tạo dữ liệu cố định |
| Test async flaky | Scheduling/thread policy | Future/latch, không sleep đoán |
| `Tests run: 0` | JUnit/runner/provider | Kiểm tra engine, test task, filters |

**Không sửa tất cả bằng JVM flags.** Một `--add-opens` có thể giải quyết lỗi reflection ở một package cụ thể nhưng **không** sửa JUnit discovery, thiếu test engine, hoặc version Byte Buddy không hiểu class file mới.

## 34. Spring context và MockitoBean khi đổi Spring cùng lúc

Nếu dự án dùng Spring Boot, có thêm một trục migration:

```java
@Mock InventoryPort inventory; // Mockito fixture field.
```

không đồng nghĩa:

```java
@MockitoBean InventoryPort inventory; // Spring TestContext bean override.
```

`@MockitoBean` là annotation thuộc Spring TestContext trong các phiên bản hỗ trợ (Spring Framework 6.2+); trong Spring Boot 3.x cũ có thể gặp `@MockBean`. Boot 3.4 đã deprecated annotation Boot này, còn Boot 4 chuyển sang cơ chế Spring TestContext. Khi nâng ứng dụng, kiểm tra **package import, bean selection, qualifier và context caching**.

**Cách cô lập rủi ro:**

1. Migration JUnit/Mockito cho **unit test thuần** không khởi động Spring trước.
2. Giữ riêng nhóm test Spring slice/context.
3. Chạy một canary bean override khi cập nhật Spring Test.
4. Không kết luận Mockito hỏng chỉ vì Spring đang inject **bean thật khác với field `@Mock`**.
5. Tránh nâng Spring major version trong cùng checkpoint với JDK/JUnit/Mockito khi không bắt buộc.

## 35. Test parallel và state được chia sẻ

Nâng JUnit hoặc thay cấu hình CI có thể làm cách chạy test đổi từ tuần tự sang song song. Những test có:

- Static mutable map.
- Mock lưu ở field static.
- Fake repository dùng chung.
- Scoped static mock không đóng.
- Local port/socket dùng chung.
- Clock/system property thay đổi toàn cục.

có thể bắt đầu thất thường **dù framework mocking không có bug**.

Trong Jupiter, test chạy song song phụ thuộc cấu hình `junit-platform.properties`/build. Trước khi bật parallelism:

1. Bảo đảm mỗi test tạo fixture riêng.
2. Đóng scoped static/construction mock và executor.
3. Reset database/port/cached state an toàn.
4. Không thay đổi system properties toàn cục không có đồng bộ.
5. Dùng `Future.get(timeout)` và tín hiệu completion cho async tests.

Nếu mục tiêu migration chỉ là nâng version, giữ **chính sách song song cũ** ở checkpoint đầu. Bật parallelism có thể là một thay đổi độc lập sau khi suite đã tương thích.

## 36. Làm thế nào chẩn đoán một failure mới?

Theo thứ tự:

1. **Xác nhận test có được chạy không.** Nếu không, bắt đầu ở JUnit engine/test filtering.
2. **Xem frame lỗi đầu tiên thuộc code của mình.** Lỗi ở Arrange, Act hay Verify?
3. **Kiểm tra category**: compile/discovery, mock maker/agent, strict stubs, interaction mismatch, assertion behavior, integration environment.
4. **So sánh cùng test ở checkpoint trước.**
5. **Kiểm tra dependency resolution** xem đã dùng đúng version dự kiến chưa.
6. **Thử reproduction nhỏ** trên JDK/CI image đang lỗi.
7. **Sửa ở đúng tầng**: fixture, build config, adapter hoặc production bug.
8. Chạy lại canary → suite → CI matrix và ghi báo cáo.

### Ví dụ phân loại nhanh

```text
Lỗi A: No tests found for given includes
→ Xem test engine, @Test import, Gradle filters.

Lỗi B: Wanted but not invoked
→ Xem mock instance, đối số, điểm đồng bộ async.

Lỗi C: UnnecessaryStubbingException
→ Dời stub về test thực sự dùng; tránh lenient toàn cục.

Lỗi D: Cannot mock/inline mock maker failure
→ Xem Mockito/Byte Buddy/JDK agent và module access.

Lỗi E: expected 240000 but actual 120000
→ Xem thuật toán tính tiền; kiểm tra đây có phải bug thật.
```

Không xử lý mọi failure sau upgrade bằng cách tăng timeout hoặc làm matcher lỏng hơn. **Mỗi loại lỗi cần một nguyên nhân được kiểm chứng**.

## 37. Một thay đổi dependency nhỏ nhưng kết quả có thể thay khác

Ví dụ giả định, test có:

```java
when(catalog.unitPriceMinor("SKU-1"))
        .thenReturn(120_000L);
when(risk.allow("C-7", 240_000L))
        .thenReturn(true);
```

Sau refactor, một nhánh `quantity=0` đã bị chặn trước khi gọi port. Một phiên bản Mockito/extension có strictness mới hơn có thể làm test báo unused stub nếu hai `when` nằm trong setup chung.

**Sửa phù hợp:** không giảm mức validation, cũng không bỏ hết strictness; chuyển stubs vào từng test có sử dụng.

Ngược lại, nếu đổi mock maker gây `InaccessibleObjectException` với một final/internal JDK class, không thể giải quyết bằng cách dời stubbing. Phải thay cách mock hoặc cấu hình module/instrumentation.

**Đó là giá trị của nâng cấp từng bước:** biết failure nằm ở trục nào trước khi sửa.

## 38. Tiêu chí go/no-go cho mỗi checkpoint

### Có thể đi tiếp khi

- Build compile và test runtime dùng **đúng dependency/JDK** theo thiết kế.
- Test engine discover số test kỳ vọng; test cũ qua Vintage không bị bỏ quên.
- Canary của Mockito interface, spy, static/constructor (nếu dùng), params và async đều chạy trên CI.
- Những failure baseline đã biết được tách khỏi failure mới.
- Business assertions và verify quan trọng vẫn giữ nguyên khả năng phát hiện bug.
- Logs không có cảnh báo instrumentation chưa được giải thích hoặc blocker bảo mật.
- Integration/contract test liên quan không bị thay bằng mock khiến bằng chứng mất đi.
- Có checkpoint rollback có thể tái hiện.

### Phải dừng khi

- Test count bất ngờ giảm hoặc runner báo 0 tests.
- Mockito mock maker chỉ chạy trên laptop mà CI không có agent/attach.
- JUnit 4 test mất engine trước khi được chuyển xong.
- Bài test chỉ xanh sau khi bỏ assertions hoặc đổi mọi matcher thành `any()`.
- JDK mới không tương thích build tool, JaCoCo, Spring hoặc native runtime đã chọn.
- Cấu hình `--add-opens`/agent được thêm không rõ mục đích và phạm vi.
- Không xác định được vì sao một test đỏ hoặc xanh sau đổi version.

**Go/no-go phải dựa trên bằng chứng, không dựa trên deadline cảm tính.** Nếu không đủ điều kiện, rollback bước nhỏ sẽ ít rủi ro hơn để suite ở trạng thái không hiểu được.

## 39. Chiến lược rollback theo đơn vị thay đổi

Một migration đáng tin có thể có các commit/checkpoint:

```text
C0  Baseline và tài liệu hóa version/test count.
C1  Chuẩn hóa Gradle/Maven/JUnit Platform.
C2  Giữ Vintage và chuyển một nhóm JUnit 4 sang Jupiter.
C3  Chuyển phần lớn unit tests, dọn Rule/Runner cũ.
C4  Nâng Mockito + mock maker + kiểm tra agent.
C5  Chạy thử JDK mới, tách runtime/target khi cần.
C6  Mở rộng CI matrix và integration checks.
C7  Bỏ Vintage/runner/dependency legacy sau khi xác minh.
```

Đây là **lịch trình ví dụ**, không phải yêu cầu số commit cố định. Nếu C4 lỗi, có thể quay về C3 mà không phải hoàn tác hàng loạt business refactor của C2.

### Ghi chú rollback nên bao gồm

1. Version trước/sau của các dependency quan trọng.
2. Cấu hình agent/module/build tool đã đổi.
3. Test nào bắt đầu thất bại và thông điệp.
4. Có dữ liệu migration ngoài test nào đã chạy không.
5. CI image/cache nào liên quan.
6. Bước quay lui ít ảnh hưởng nhất.

Không coi rollback là thất bại của nhóm; nó là cơ chế bảo đảm người dùng không nhận một bản phát hành với suite đã mất độ tin cậy.

## 40. Khử trùng lặp và dọn sau nâng cấp

Khi migration đã ổn, nên dọn những gì **không còn cần**:

- JUnit 4 runner/rule và `junit:junit` nếu không còn test cần.
- Vintage engine khi toàn bộ suite đã được chuyển.
- Mockito dependency trùng/lệch version.
- Cấu hình `MockitoAnnotations.openMocks(...)` nếu đã chuyển thống nhất sang `MockitoExtension`.
- Global `lenient()` từng thêm để chữa tạm.
- Static mocks được thay bằng port/adapter.
- `--add-opens` hoặc VM flags không còn cần và đã được chứng minh có thể bỏ.
- Test utility cũ lặp hành vi đã có trong JUnit Jupiter.
- Suppression/bỏ qua flaky tests đã có cách sửa.

**Cẩn trọng:** không xóa `--add-opens`, agent hoặc JUnit 4 dependency chỉ vì “không còn thấy trong một class”. Cần kiểm tra **toàn bộ test runtime graph và CI scenarios** trước khi loại.

## 41. Bảng anti-pattern khi nâng cấp

| Anti-pattern | Hậu quả | Cách tốt hơn |
| --- | --- | --- |
| Đổi JDK, JUnit, Mockito, Spring cùng một commit | Khó quy nguyên nhân failure | Checkpoint riêng, giữ baseline |
| Dùng version “mới nhất” không kiểm tra hỗ trợ | Build/mock maker lỗi | Chọn version đã xác minh stack |
| Chỉ xem `BUILD SUCCESSFUL` | Có thể test không chạy | Kiểm tra discovered/executed count |
| Chỉ chạy một unit test nhỏ | Bỏ sót static/JPMS/Spring/agent | Canary theo loại + full suite |
| Xóa Vintage sớm | Test JUnit 4 biến mất | Chuyển hết test và kiểm tra count |
| Trộn `@RunWith` và `@ExtendWith` không chủ đích | Lẫn hai engine/lifecycle | Mỗi test dùng đúng framework |
| Dùng `@Mock` thay `@MockitoBean` trong Spring context | SUT vẫn dùng bean khác | Bean override đúng version |
| Bật `lenient` toàn suite | Che setup sai và unused stubs | Stub theo kịch bản |
| Dùng `any()` để sửa mọi mismatch | Mất khả năng bắt sai dữ liệu | Verify giá trị hợp đồng |
| Mock chính SUT | Không chạy logic | Tạo SUT thật, mock dependency |
| Dùng spy như cách chặn mọi I/O | Gọi real method bất ngờ | Inject port hoặc dùng `doReturn` có chủ đích |
| Thêm `--add-opens`/agent theo kiểu thử may | Mở quyền rộng, khó bảo trì | Chẩn đoán module/agent cụ thể |
| Không đóng `MockedStatic` | Rò rỉ scope sang test khác | `try-with-resources` |
| Chuyển `@Test(timeout)` sang sleep | Chậm và flaky | Timeout/completion signal phù hợp |
| Vừa upgrade vừa bật parallel tests | Lẫn bug version với shared state | Tách thay đổi |
| Xóa test cũ để CI xanh | Giảm coverage thực | Giữ behavior hoặc thay test tương đương |
| Không có rollback | Khó phục hồi branch ổn định | Checkpoint và báo cáo đổi |

## 42. Bài tập 1 — Migration một lớp JUnit 4

Cho một test JUnit 4:

```java
@RunWith(MockitoJUnitRunner.class)
public class InventoryOrderTest {
    @Mock CatalogPort catalog;

    @Before
    public void setup() {
        // Khởi tạo OrderApprovalService.
    }

    @Test(expected = IllegalArgumentException.class)
    public void invalidQuantity() {
        // Gọi service với quantity 0.
    }
}
```

Yêu cầu:

1. Chuyển `org.junit.Test`, `@Before` và runner sang Jupiter/MockitoExtension.
2. Tạo đủ `@Mock CatalogPort`, `RiskPort`, `ApprovalEvents` và inject bằng constructor.
3. Dùng `assertThrows(IllegalArgumentException.class, ...)` cho input sai.
4. `verifyNoInteractions(catalog, risk, events)` sau khi method bị từ chối.
5. Thêm happy path với giá `120_000L`, quantity `2`, total `240_000L`.
6. Giữ assertion trên `OrderDecision` và sự kiện approved; không thay bằng `assertNotNull`.
7. Liệt kê engine/dependencies cần có để test Jupiter được phát hiện trong build.
8. Nếu suite còn JUnit 4, giải thích vai trò tạm thời của Vintage.

**Câu hỏi:** nếu test mới compile nhưng báo “0 tests”, bạn sẽ kiểm tra điều gì trước khi mở Mockito stubbing?

## 43. Bài tập 2 — Phân biệt strict stubs với regression

Một lớp test có `@BeforeEach`:

```java
@BeforeEach
void setUp() {
    service = new OrderApprovalService(catalog, risk, events);
    when(catalog.unitPriceMinor("SKU-1")).thenReturn(120_000L);
    when(risk.allow("C-7", 240_000L)).thenReturn(true);
}
```

Các test:

- `decide(quantity=2)` được duyệt.
- `decide(quantity=0)` ném `IllegalArgumentException`.
- `decide(sku blank)` ném `IllegalArgumentException`.

Yêu cầu:

1. Dự đoán test nào **không gọi stub**.
2. Giải thích `UnnecessaryStubbingException` là tín hiệu gì.
3. Chuyển stubbing tới test happy path, chỉ giữ constructor setup chung.
4. Giữ strictness, không dùng `lenient()` để làm tất cả xanh.
5. Thêm test `risk=false` và verify không phát event.
6. Thay `risk.allow("C-7",240000)` bằng một stubbing có amount sai; giải thích `PotentialStubbingProblem` và cách tìm actual value.

**Tiêu chí:** test vẫn bắt được lỗi business logic, không chỉ hết exception của Mockito.

## 44. Bài tập 3 — Ma trận tương thích và canary CI

Giả sử một nhóm đang dùng Java 17 + JUnit 4 + Mockito cũ và muốn sử dụng JDK 21 + Jupiter + Mockito hiện đại.

### Phần A — Lập ma trận

Điền các câu hỏi:

| Thành phần | Hiện tại | Mục tiêu | Cách kiểm chứng |
| --- | --- | --- | --- |
| JDK runtime | 17 | 21 | `java -version` trên CI job |
| Compile target | 17 | 17 hoặc 21? | `--release`/toolchain + deploy target |
| Gradle/Maven | Phiên bản hiện hành | Phiên bản hỗ trợ runtime | Wrapper/build smoke |
| JUnit 4 | Còn test | Vintage tạm hoặc đã chuyển | Số test discovered |
| Jupiter | Chưa có | Có engine và API | Canary `@Test` |
| Mockito | Phiên bản cũ | Phiên bản tương thích JDK | Mock interface + final/static nếu cần |
| Byte Buddy/JaCoCo | Theo dependency graph | Hỗ trợ bytecode mới | Coverage/instrumentation job |
| JPMS | Có/không | Module graph rõ | Runtime reflective access |
| Spring | Có/không | Bean override đúng version | Context test |

Không điền version cụ thể dựa vào đoán: **chọn theo tài liệu và kết quả build thực tế**.

### Phần B — Chọn canary

Viết ít nhất một test:

1. Mock interface và `@ExtendWith(MockitoExtension.class)`.
2. `assertThrows` cho input invalid.
3. `ArgumentCaptor` cho DTO truyền ra.
4. Test static mock được đóng scope nếu dự án còn dùng.
5. Test async với `CompletableFuture.get(timeout)` nếu hệ thống có worker.
6. Một test JUnit 4 còn lại qua Vintage.
7. Một Spring context/HTTP/DB test nếu module phụ thuộc các thành phần đó.

### Phần C — Báo cáo

Giả lập kết quả: Java 17 xanh, Java 21 có cảnh báo agent và một test static mock lỗi. Viết báo cáo phân biệt **cảnh báo** với **failure thực**, nêu bước chẩn đoán và điều kiện không tiếp tục upgrade. Không khẳng định “mọi static mock đều không chạy Java 21”.

## 45. Bài tập 4 — Tái cấu trúc thay cho phụ thuộc instrumentation

Một class cũ:

```java
final class LegacyOrderService {
    long total(String sku, int quantity) {
        return LegacyPriceSdk.currentPrice(sku) * quantity;
    }
}
```

`LegacyPriceSdk` là API giả định trong bài tập. Hãy:

1. Liệt kê rủi ro của phép nhân không kiểm tra overflow.
2. Viết characterization test bảo vệ total hiện tại; dùng scoped static mock nếu môi trường hỗ trợ.
3. Tạo interface `PricePort` với `long unitPriceMinor(String sku)`.
4. Refactor service nhận `PricePort` qua constructor; dùng `Math.multiplyExact` nếu phù hợp hợp đồng.
5. Viết unit test mới với Mockito mock port và assert total chính xác.
6. Tạo `LegacyPriceAdapter` duy nhất gọi static SDK; test adapter/contract riêng.
7. Chỉ ra test nào tiếp tục xanh khi SDK đổi API nhưng port giữ nguyên.
8. So sánh rủi ro agent/classloader/JPMS trước và sau.

**Mục tiêu:** giảm coupling của test với SDK, không chỉ đổi `mockStatic` thành một câu lệnh Mockito khác.

## 46. Checklist bàn giao nâng cấp

Trước khi báo hoàn thành một migration Mockito/JUnit/JDK:

1. Có **baseline** version, test count, status và CI image rõ ràng?
2. Build tool và test runtime thực sự hỗ trợ JDK mới?
3. Compile `--release` phù hợp hệ thống triển khai?
4. JUnit Platform/Jupiter/Engine được resolve đúng version?
5. Test JUnit 4 còn lại có Vintage phù hợp và được đếm đủ?
6. Mọi `@RunWith`/`@Rule` có được chuyển hoặc giữ có chủ đích?
7. Mockito runner/extension và lifecycle `@Mock` rõ ràng?
8. `@InjectMocks` có che dependency bị thiếu không?
9. Strict stubbing được xử lý đúng nguyên nhân thay vì tắt hàng loạt?
10. Matcher/captor còn bảo vệ đúng dữ liệu hợp đồng?
11. Test spy có tránh gọi real method ở Arrange khi không cần?
12. Static/constructor mocks (nếu dùng) có scope và canary thực tế?
13. Agent/Byte Buddy/JaCoCo tương thích JDK/CI?
14. JPMS access mở **đúng package và đúng phạm vi**?
15. Spring context/bean override đúng annotation và version?
16. Async/parallel tests có completion signal và state cô lập?
17. Unit, adapter, integration, contract tests có đủ ranh giới?
18. Số lượng tests được **discover và execute** có được so với baseline?
19. Failure/flaky đã có từ trước được phân biệt với lỗi mới?
20. Có log, cách tái hiện và bước rollback của từng checkpoint?
21. Dependencies JUnit 4/Vintage/Mockito legacy/VM flags đã được dọn khi an toàn?
22. Assertions quan trọng còn đủ mạnh để bắt regression nghiệp vụ?
23. Những cảnh báo môi trường chưa giải quyết có được nêu minh bạch?
24. Report cuối nêu **đã kiểm chứng**, **chưa kiểm chứng** và **rủi ro tồn tại**?

Nếu không biết chính xác test nào **đã chạy** trên runtime nào, đừng kết luận migration hoàn tất chỉ vì compiler không báo lỗi.

## 47. Mẫu ghi kết quả migration

Một báo cáo có thể dùng cấu trúc ngắn:

```text
MODULE: checkout/order-approval
BASELINE:
  JDK=17, JUnit=4, Mockito=<old>, tests_executed=315

CHECKPOINT:
  JUnit=Jupiter+Vintage, Mockito=<target>, JDK=17
  tests_executed=315
  failures=0, skipped=<known baseline>

CANARIES:
  mock-interface=PASS
  strict-stubbing=PASS
  static-mock=NOT_APPLICABLE
  parameterized=PASS
  integration-adapter=PASS

NEXT:
  Try JDK 21 runtime job; keep compile target 17.

RISKS:
  JVM agent config must be verified in CI.

ROLLBACK:
  Restore prior dependency lock/config checkpoint.
```

**Dữ liệu này là mẫu minh họa**, không phải kết quả thực tế của module. Báo cáo tốt nên thêm link tới CI run, dependency diff và lỗi cụ thể khi có; tránh ghi secret hoặc token trong artifact.

## 48. Tổng kết

**Nâng cấp Mockito, JUnit và JDK an toàn là một chuỗi kiểm chứng, không phải một lần thay version.** Bắt đầu bằng baseline có số test thực chạy và dependency graph; chuyển test engine/lifecycle với JUnit Jupiter có kiểm soát; nâng Mockito cùng strictness/mock maker và kiểm tra agent; sau đó chạy trên JDK mục tiêu với build tool, Byte Buddy, JaCoCo, JPMS và CI phù hợp.

Với mỗi checkpoint, hãy **giữ SUT thật, mock đúng dependency ngoài, bảo vệ đầu ra và các tác dụng phụ quan trọng**. Nếu test đỏ, xác định lỗi ở discovery, fixture, matcher, instrumentation, module access hay nghiệp vụ trước khi sửa. Nếu test chỉ xanh sau khi bỏ assertion, nới toàn bộ stubbing hoặc giảm test count, migration đã đánh mất mục tiêu.

Một bộ test tốt sau nâng cấp không chỉ sử dụng API mới hơn: nó **vẫn bắt được bug thật, chạy ổn định trên môi trường được hỗ trợ, dễ chẩn đoán và có chi phí bảo trì thấp**. Đó mới là kết quả cần bàn giao.
