# Xây dựng Answer có trạng thái và cô lập giữa các test

## 1. Khi một phản hồi cố định không đủ để kiểm thử

Trong các bài unit test Java cơ bản, Mockito thường được dùng để trả về một giá trị xác định cho phụ thuộc:

~~~java
when(catalog.fetch("BOOK-01"))
        .thenReturn(new CatalogItem(
                "BOOK-01", new BigDecimal("120.00")));
~~~

Cách này phù hợp khi kết quả của phụ thuộc **không thay đổi** trong kịch bản test. Nhưng có những tình huống mà phản hồi cần phụ thuộc vào **lần gọi, đối số hoặc trạng thái trước đó**:

- Lần tra cứu đầu tiên thất bại tạm thời; lần thứ hai thành công.
- Hai lần thất bại rồi thành công ở lần thứ ba để kiểm tra giới hạn retry.
- Một bộ đếm giả lập số lần đọc, mỗi lượt tăng thêm một.
- Cổng đọc dữ liệu lưu một trạng thái nhỏ trong bộ nhớ và trả phản hồi theo dữ liệu hiện có.
- Test phải ghi lại giá trị đối số ngay khi mock nhận lời gọi, trước khi SUT tiếp tục xử lý.

Mockito có giao diện **`Answer<T>`** để định nghĩa hành vi động khi một phương thức trên mock được gọi. Dạng đơn giản:

~~~java
when(mock.method(arguments))
        .thenAnswer(invocation -> {
            // Đọc đối số, cập nhật trạng thái và quyết định phản hồi.
            return calculatedValue;
        });
~~~

Mỗi lần một lời gọi **khớp stubbing** xảy ra, `Answer` được thực thi. Nếu `Answer` nắm giữ một bộ đếm hoặc tập dữ liệu, nó có thể đưa ra các phản hồi khác nhau qua thời gian. Tuy nhiên, **trạng thái này phải được cô lập giữa các test**, nếu không kết quả có thể phụ thuộc vào thứ tự chạy hoặc vào một test trước đó.

Bài thuộc chương **Answer tùy biến** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**. Module thực hành test double và Mockito để cô lập phụ thuộc trong unit test Java, từ stubbing, matcher đến `verify` và `ArgumentCaptor`, đồng thời phân biệt mock, stub, fake và spy. Bài này tập trung vào cách sử dụng `Answer` có trạng thái **vừa đủ, dễ đọc, tái lập được và không khiến test dễ vỡ khi refactor**.

Sau bài học, bạn có thể:

1. Giải thích khi nào nên dùng `thenAnswer` thay vì `thenReturn` hoặc `thenThrow` liên tiếp.
2. Tạo `Answer<T>` có bộ đếm, phản hồi theo lượt gọi hoặc theo đối số.
3. Đọc dữ liệu từ `InvocationOnMock` đúng kiểu và chỉ cập nhật trạng thái khi lời gọi khớp.
4. Viết test JUnit Jupiter cho service retry thật bằng một `Answer` có trạng thái.
5. Giữ trạng thái `Answer` độc lập cho từng test, kể cả khi sử dụng `MockitoExtension`.
6. Dùng `doAnswer` cho phương thức `void` và tạo snapshot dữ liệu tại thời điểm mock được gọi.
7. Nhận diện rủi ro khi lưu `Answer` dùng chung, dùng `reset` sai mục đích hoặc chia sẻ trạng thái giữa các thread.

## 2. Cơ chế hoạt động của Answer

Giao diện `org.mockito.stubbing.Answer<T>` có phương thức:

~~~java
public interface Answer<T> {
    T answer(InvocationOnMock invocation) throws Throwable;
}
~~~

Khi một lời gọi trên mock khớp với stubbing có `thenAnswer`, Mockito gọi phương thức `answer(...)`. `InvocationOnMock` cung cấp thông tin về **lời gọi đang diễn ra**, đặc biệt là đối số:

~~~java
when(catalog.fetch(anyString()))
        .thenAnswer(invocation -> {
            String sku = invocation.getArgument(0, String.class);
            return new CatalogItem(
                    sku, new BigDecimal("120.00"));
        });
~~~

Ở đây, `Answer` không cần biết trước toàn bộ SKU. Nó đọc SKU được truyền vào và tạo một `CatalogItem` có mã tương ứng.

### 2.1. Phân biệt lời gọi SUT với thời điểm khai báo stubbing

~~~mermaid
sequenceDiagram
    participant Test as JUnit test
    participant Mock as Mockito mock
    participant Ans as Stateful Answer
    participant SUT as CatalogService

    Test->>Mock: when(fetch("BOOK-01")).thenAnswer(answer)
    Note over Test,Mock: Chỉ đăng ký quy tắc stubbing
    Test->>SUT: loadWithRetry("BOOK-01", 3)
    SUT->>Mock: fetch("BOOK-01") lần 1
    Mock->>Ans: answer(invocation)
    Ans-->>SUT: Ném lỗi tạm thời
    SUT->>Mock: fetch("BOOK-01") lần 2
    Mock->>Ans: answer(invocation)
    Ans-->>SUT: Trả CatalogItem
    SUT-->>Test: Trả kết quả
    Test->>Test: assertEquals và verify
~~~

Với mock thông thường, việc đăng ký `thenAnswer` **không làm SUT chạy** và không tiêu thụ lượt đầu tiên của bộ đếm `Answer`. Bộ đếm chỉ thay đổi khi các lời gọi khớp thực sự đi vào `answer(...)`.

Không suy diễn quy tắc này sang `spy` một cách máy móc: `when(spy.realMethod())` có thể thực thi phương thức thật ngay trong quá trình stubbing. Với spy, nhóm API `doAnswer(...).when(spy).method(...)` thường thích hợp hơn nếu cần tránh gọi code thật lúc cấu hình.

### 2.2. Answer được phép có trạng thái gì?

Một số trạng thái thường gặp:

| Trạng thái | Cách dùng | Điểm cần cẩn thận |
| --- | --- | --- |
| `int callCount` | Lần thứ mấy mock được gọi | Không tự an toàn khi nhiều thread dùng chung |
| `Queue<Outcome>` | Tiêu thụ các phản hồi theo lịch | Khi hết queue phải quy định rõ hành vi |
| `Map<String, Item>` | Phản hồi dựa trên SKU | Có thể một fake in-memory sẽ dễ hiểu hơn |
| `List<RequestSnapshot>` | Ghi nhận payload ở thời điểm gọi | Cần snapshot thật, không chỉ lưu reference mutable |
| `AtomicInteger` | Đếm lời gọi xuyên thread | Chỉ bảo vệ biến đếm, không bảo vệ mọi trạng thái liên quan |

**Trạng thái của Answer là trạng thái của đối tượng Answer**, không phải tự động là “trạng thái của từng phương thức test”. Nếu một instance `Answer` được tái sử dụng qua nhiều test, bộ đếm và bộ nhớ của nó cũng có thể bị tái sử dụng.

## 3. So sánh thenReturn, thenThrow, thenAnswer và doAnswer

Chọn API đơn giản nhất mô tả đúng kịch bản.

| Cần làm gì? | API phù hợp | Ví dụ |
| --- | --- | --- |
| Cùng giá trị cho mọi lời gọi khớp | `thenReturn(value)` | Giá cố định của một SKU |
| Lần đầu A, lần sau B | `thenReturn(A, B)` | Hai ảnh chụp dữ liệu có sẵn |
| Lỗi tạm thời rồi thành công | `thenThrow(E).thenReturn(A)` | Retry đơn giản có hai phản hồi |
| Tính giá trị dựa vào đối số | `thenAnswer(inv -> ...)` | Mã sản phẩm trong dữ liệu trả về |
| Duy trì bộ đếm và phản hồi theo trạng thái | `thenAnswer(statefulAnswer)` | Thất bại `n` lần trước khi thành công |
| Tác động tùy biến cho phương thức `void` | `doAnswer(answer).when(mock).method(...)` | Ghi snapshot từng yêu cầu gửi |
| Tránh chạy phương thức thật khi stub spy | `doAnswer(...).when(spy).method(...)` | Giả lập thay vì chạm I/O thật |

Ví dụ `thenReturn` liên tiếp:

~~~java
when(catalog.fetch("BOOK-01"))
        .thenReturn(firstItem, updatedItem);
~~~

Mockito trả `firstItem` ở lần gọi khớp đầu, `updatedItem` ở lần hai và tiếp tục trả phản hồi cuối ở các lần tiếp theo. Nếu chỉ cần một chuỗi ngắn đã biết trước, **không cần** xây dựng lớp `Answer` riêng.

Ví dụ với `thenAnswer` có trạng thái:

~~~java
AtomicInteger calls = new AtomicInteger();

when(catalog.fetch("BOOK-01"))
        .thenAnswer(invocation -> {
            int attempt = calls.incrementAndGet();
            if (attempt <= 2) {
                throw new TemporaryCatalogException(
                        "Transient failure #" + attempt);
            }
            return expectedItem;
        });
~~~

Cách này thể hiện quy tắc “thất bại hai lần rồi thành công” bằng trạng thái. Nó đặc biệt hữu ích nếu số lần thất bại là một **tham số cấu hình của test**, hoặc test cần quan sát tổng số lượt gọi.

Không dùng `Answer` chỉ để làm điều `thenReturn(value)` có thể diễn đạt trong một dòng. Mỗi biến trạng thái thêm vào làm test cần được xem xét về vòng đời, khả năng thay đổi và thread safety.

## 4. Bài toán xuyên suốt: dịch vụ tra cứu catalog có retry

Ta xây dựng một dịch vụ đọc sản phẩm từ hệ thống catalog bên ngoài. Nếu catalog bị lỗi tạm thời, dịch vụ thử lại trong một ngân sách `maxAttempts`. Mỗi lỗi được ghi vào cổng audit để có thể kiểm tra số thứ tự lần thử. Thành công thì trả dữ liệu ngay; thất bại đến giới hạn thì truyền ngoại lệ cuối.

### 4.1. Quy tắc nghiệp vụ

1. SKU phải là chuỗi không rỗng và `maxAttempts` lớn hơn 0.
2. Mỗi lần gọi `CatalogGateway.fetch(sku)` có thể trả `CatalogItem` hoặc ném `TemporaryCatalogException`.
3. Khi lỗi tạm thời, ghi `FailureAudit.recordFailure(sku, attempt)`.
4. Nếu vẫn còn lượt thử, gọi lại `fetch(sku)`.
5. Nếu thành công, trả `CatalogItem` và **dừng ngay**.
6. Khi hết lượt mà vẫn lỗi, ném ngoại lệ tạm thời cuối cùng.
7. Các lỗi khác không thuộc chính sách retry sẽ truyền ra ngay.

~~~mermaid
flowchart TD
    A["CatalogService.loadWithRetry"] --> B{"SKU và maxAttempts hợp lệ?"}
    B -- "Không" --> C["IllegalArgumentException"]
    B -- "Có" --> D["CatalogGateway.fetch(sku)"]
    D --> E{"Kết quả"}
    E -- "CatalogItem" --> F["Trả kết quả, dừng"]
    E -- "TemporaryCatalogException" --> G["FailureAudit.recordFailure"]
    G --> H{"Còn lượt thử?"}
    H -- "Có" --> D
    H -- "Không" --> I["Ném lỗi cuối"]
    E -- "Lỗi khác" --> J["Truyền lỗi ngay"]
~~~

Ta dùng mock cho `CatalogGateway` và `FailureAudit` để không gọi HTTP/DB/log audit thật. **CatalogService là SUT**, vì vậy nó được tạo bằng constructor và chạy logic thật. Retry trên tra cứu **chỉ đọc** là ví dụ thuận tiện; với thanh toán hoặc thao tác ghi, retry còn đòi hỏi idempotency và hợp đồng tác dụng phụ rõ ràng.

### 4.2. Mã Java của SUT

Lưu vào `src/main/java/com/example/catalog/CatalogService.java`:

~~~java
package com.example.catalog;

import java.math.BigDecimal;
import java.util.Objects;

public final class CatalogService {
    private final CatalogGateway gateway;
    private final FailureAudit audit;

    public CatalogService(CatalogGateway gateway, FailureAudit audit) {
        this.gateway = Objects.requireNonNull(gateway);
        this.audit = Objects.requireNonNull(audit);
    }

    public CatalogItem loadWithRetry(String sku, int maxAttempts) {
        if (sku == null || sku.isBlank() || maxAttempts <= 0) {
            throw new IllegalArgumentException(
                    "SKU and retry budget must be valid");
        }

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                return Objects.requireNonNull(
                        gateway.fetch(sku),
                        "Catalog item must not be null");
            } catch (TemporaryCatalogException ex) {
                audit.recordFailure(sku, attempt);

                if (attempt == maxAttempts) {
                    throw ex;
                }
            }
        }

        // Không thể tới đây với maxAttempts > 0.
        throw new AssertionError("Unreachable retry state");
    }
}

record CatalogItem(String sku, BigDecimal unitPrice) {}

interface CatalogGateway {
    CatalogItem fetch(String sku);
}

interface FailureAudit {
    void recordFailure(String sku, int attempt);
}

final class TemporaryCatalogException extends RuntimeException {
    TemporaryCatalogException(String message) {
        super(message);
    }
}
~~~

Dịch vụ không xử lý lỗi từ `audit.recordFailure`; nếu audit cũng ném ngoại lệ, lời gọi đó sẽ truyền ra. Đây là lựa chọn đơn giản cho bài học, không phải chính sách production mặc định. Một ứng dụng thực cần quyết định audit failure có nên làm gián đoạn retry hay không.

**Về `maxAttempts`:** giá trị `3` nghĩa là tối đa **ba lời gọi**, bao gồm lần đầu, không phải ba lần retry bổ sung. Vì vậy, nếu lần thứ ba thành công thì trả ngay; nếu cả ba lần đều lỗi tạm thời thì audit ghi ba lỗi và service ném lỗi cuối.

## 5. Tạo Answer có trạng thái dưới dạng lớp riêng

Ta cần một `Answer<CatalogItem>` mô phỏng các lỗi tạm thời đầu tiên rồi trả sản phẩm đã cấu hình. Mỗi đối tượng `CountingCatalogAnswer` giữ:

- `failuresBeforeSuccess`: số lần đầu tiên phải ném lỗi.
- `result`: sản phẩm trả về khi đã phục hồi.
- `calls`: số lời gọi đã thực sự đi vào `answer(...)`.
- `seenSkus`: các SKU đã được quan sát trong những lần gọi đó.

~~~java
package com.example.catalog;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.mockito.invocation.InvocationOnMock;
import org.mockito.stubbing.Answer;

final class CountingCatalogAnswer implements Answer<CatalogItem> {
    private final int failuresBeforeSuccess;
    private final CatalogItem result;
    private final List<String> seenSkus = new ArrayList<>();
    private int calls;

    CountingCatalogAnswer(
            int failuresBeforeSuccess, CatalogItem result) {
        if (failuresBeforeSuccess < 0) {
            throw new IllegalArgumentException(
                    "failuresBeforeSuccess cannot be negative");
        }
        this.failuresBeforeSuccess = failuresBeforeSuccess;
        this.result = Objects.requireNonNull(result);
    }

    @Override
    public CatalogItem answer(InvocationOnMock invocation) {
        String sku = invocation.getArgument(0, String.class);

        calls++;
        seenSkus.add(sku);

        if (calls <= failuresBeforeSuccess) {
            throw new TemporaryCatalogException(
                    "Transient failure on attempt " + calls);
        }

        return result;
    }

    int calls() {
        return calls;
    }

    List<String> seenSkus() {
        return List.copyOf(seenSkus);
    }
}
~~~

**Cần hiểu rõ:** `calls` không phải biến toàn cục của Mockito. Nó là field trong một **instance** của `CountingCatalogAnswer`. Mỗi instance mới bắt đầu ở `calls = 0`.

Khi được cấu hình:

~~~java
CountingCatalogAnswer answer =
        new CountingCatalogAnswer(2, expectedItem);

when(gateway.fetch("BOOK-01")).thenAnswer(answer);
~~~

hành vi qua các lần gọi khớp là:

| Lượt gọi đến `answer(...)` | `calls` sau tăng | Phản hồi |
| --- | ---: | --- |
| 1 | 1 | Ném `TemporaryCatalogException` |
| 2 | 2 | Ném `TemporaryCatalogException` |
| 3 | 3 | Trả `expectedItem` |
| 4 trở đi | 4, 5, ... | Tiếp tục trả `expectedItem` |

Khác với `thenReturn(A, B)`, cách viết này không cần khai báo trước từng phần tử. Nó dùng một quy tắc xác định theo số lần gọi.

### 5.1. Tại sao phải dùng getArgument đúng kiểu?

~~~java
String sku = invocation.getArgument(0, String.class);
~~~

Chỉ số `0` là **tham số đầu tiên** của phương thức `CatalogGateway.fetch(String)`. Biến `sku` được thêm vào `seenSkus` để test có thể kiểm tra các lời gọi. Cách lấy dữ liệu theo kiểu cụ thể giúp code trong `Answer` dễ hiểu hơn so với ép kiểu thủ công.

Nếu phương thức có nhiều tham số, lấy đúng vị trí và đúng kiểu:

~~~java
// Ví dụ với phương thức audit.recordFailure(String, int)
String key = invocation.getArgument(0, String.class);
int attempt = invocation.getArgument(1, Integer.class);
~~~

Giá trị `int` được Java boxing thành `Integer` khi đi qua đối số của lời gọi.

**Không cần** dùng `InvocationOnMock` để lấy mọi chi tiết metadata như tên method hoặc `getMock()` nếu bài test chỉ cần đối số và bộ đếm. Một `Answer` ngắn, tập trung vào một quy tắc thường dễ bảo trì hơn.

### 5.2. Không cho test sửa lịch sử quan sát

Trong lớp `CountingCatalogAnswer`:

~~~java
List<String> seenSkus() {
    return List.copyOf(seenSkus);
}
~~~

`List.copyOf` trả về một danh sách không chỉnh sửa được qua API của nó. Vì các phần tử ở đây là `String` bất biến, test không vô tình sửa lịch sử SKU mà `Answer` đang giữ.

Nếu `seenSkus` chứa các đối tượng **khả biến**, `List.copyOf` chỉ sao chép cấu trúc danh sách, không tự deep-copy từng object. Khi cần lịch sử thuộc tính ở **thời điểm gọi**, hãy tạo immutable snapshot ngay trong `answer(...)` thay vì chỉ lưu tham chiếu.

## 6. Test đầy đủ: stubbing bằng thenAnswer và kiểm tra retry

Với Gradle dùng Groovy DSL, ví dụ cấu hình JUnit Jupiter và Mockito:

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

Các phiên bản ở đây là bộ ví dụ cố định, không nhằm khẳng định phiên bản mới nhất. Cấu trúc tệp:

~~~text
src/
├── main/java/com/example/catalog/CatalogService.java
└── test/java/com/example/catalog/CatalogServiceTest.java
~~~

Để hai file Java có thể biên dịch trong ví dụ, đặt `CountingCatalogAnswer` là **lớp package-private thứ hai** trong `CatalogServiceTest.java`, sau dấu đóng của lớp `CatalogServiceTest`; không tạo thêm file ngoài cấu trúc trên.

### 6.1. Mã JUnit 5 hoàn chỉnh

Lưu vào `src/test/java/com/example/catalog/CatalogServiceTest.java`:

~~~java
package com.example.catalog;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.invocation.InvocationOnMock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.stubbing.Answer;

@ExtendWith(MockitoExtension.class)
class CatalogServiceTest {
    @Mock CatalogGateway gateway;
    @Mock FailureAudit audit;

    private CatalogService service;

    @BeforeEach
    void setUp() {
        service = new CatalogService(gateway, audit);
    }

    private CatalogItem item() {
        return new CatalogItem(
                "BOOK-01", new BigDecimal("120.00"));
    }

    @Test
    void recoversAfterTwoFailuresWithinRetryBudget() {
        CountingCatalogAnswer answer =
                new CountingCatalogAnswer(2, item());

        when(gateway.fetch("BOOK-01")).thenAnswer(answer);

        CatalogItem actual =
                service.loadWithRetry("BOOK-01", 3);

        assertEquals(item(), actual);
        assertEquals(3, answer.calls());
        assertEquals(
                List.of("BOOK-01", "BOOK-01", "BOOK-01"),
                answer.seenSkus());

        verify(gateway, times(3)).fetch("BOOK-01");
        verify(audit).recordFailure("BOOK-01", 1);
        verify(audit).recordFailure("BOOK-01", 2);
    }

    @Test
    void propagatesLastFailureWhenBudgetRunsOut() {
        // Tạo một Answer mới ngay trong test này.
        CountingCatalogAnswer answer =
                new CountingCatalogAnswer(5, item());

        when(gateway.fetch("BOOK-01")).thenAnswer(answer);

        TemporaryCatalogException error = assertThrows(
                TemporaryCatalogException.class,
                () -> service.loadWithRetry("BOOK-01", 2));

        assertEquals(
                "Transient failure on attempt 2",
                error.getMessage());
        assertEquals(2, answer.calls());

        verify(gateway, times(2)).fetch("BOOK-01");
        verify(audit, times(2))
                .recordFailure(eq("BOOK-01"), anyInt());
    }

    @Test
    void freshAnswerStartsAtFirstCallInAnotherTest() {
        CountingCatalogAnswer answer =
                new CountingCatalogAnswer(0, item());

        when(gateway.fetch("BOOK-01")).thenAnswer(answer);

        CatalogItem actual =
                service.loadWithRetry("BOOK-01", 3);

        assertEquals(item(), actual);
        assertEquals(1, answer.calls());
        assertEquals(List.of("BOOK-01"), answer.seenSkus());

        verify(gateway).fetch("BOOK-01");
        verifyNoInteractions(audit);
    }

    @Test
    void doAnswerCapturesAuditValuesAtInvocationTime() {
        List<AuditEvent> observed = new ArrayList<>();

        doAnswer(invocation -> {
            String sku = invocation.getArgument(0, String.class);
            int attempt = invocation.getArgument(1, Integer.class);
            observed.add(new AuditEvent(sku, attempt));
            return null; // recordFailure(...) là void.
        }).when(audit).recordFailure(eq("BOOK-01"), anyInt());

        CountingCatalogAnswer answer =
                new CountingCatalogAnswer(2, item());

        when(gateway.fetch("BOOK-01")).thenAnswer(answer);

        assertEquals(
                item(),
                service.loadWithRetry("BOOK-01", 3));

        assertEquals(
                List.of(
                        new AuditEvent("BOOK-01", 1),
                        new AuditEvent("BOOK-01", 2)),
                observed);
    }

    @Test
    void invalidRequestSkipsEveryDependency() {
        assertThrows(
                IllegalArgumentException.class,
                () -> service.loadWithRetry("  ", 3));

        verifyNoInteractions(gateway, audit);
    }
}

record AuditEvent(String sku, int attempt) {}

final class CountingCatalogAnswer implements Answer<CatalogItem> {
    private final int failuresBeforeSuccess;
    private final CatalogItem result;
    private final List<String> seenSkus = new ArrayList<>();
    private int calls;

    CountingCatalogAnswer(
            int failuresBeforeSuccess, CatalogItem result) {
        if (failuresBeforeSuccess < 0) {
            throw new IllegalArgumentException(
                    "failuresBeforeSuccess cannot be negative");
        }
        this.failuresBeforeSuccess = failuresBeforeSuccess;
        this.result = Objects.requireNonNull(result);
    }

    @Override
    public CatalogItem answer(InvocationOnMock invocation) {
        String sku = invocation.getArgument(0, String.class);

        calls++;
        seenSkus.add(sku);

        if (calls <= failuresBeforeSuccess) {
            throw new TemporaryCatalogException(
                    "Transient failure on attempt " + calls);
        }

        return result;
    }

    int calls() {
        return calls;
    }

    List<String> seenSkus() {
        return List.copyOf(seenSkus);
    }
}
~~~

Các test được viết **độc lập**, không dựa vào thứ tự phương thức chạy. `CountingCatalogAnswer` được tạo bằng `new` **bên trong từng test**, và `MockitoExtension` cung cấp mock riêng cho mỗi lần thực thi test theo vòng đời JUnit mặc định.

### 6.2. Phân tích test thành công sau hai lỗi

Khi `failuresBeforeSuccess = 2`:

| Bước | Thành phần | Kết quả |
| --- | --- | --- |
| 1 | SUT gọi gateway lần thứ nhất | `Answer` tăng `calls` lên 1 và ném lỗi tạm thời |
| 2 | SUT gọi audit | Ghi `recordFailure("BOOK-01", 1)` |
| 3 | SUT gọi gateway lần thứ hai | `calls = 2`, tiếp tục ném lỗi |
| 4 | SUT gọi audit | Ghi `recordFailure("BOOK-01", 2)` |
| 5 | SUT gọi gateway lần thứ ba | `calls = 3`, trả `CatalogItem` |
| 6 | SUT kết thúc | Trả kết quả; không gọi gateway lần bốn |

Bài test dùng ba loại kiểm tra, có mục đích khác nhau:

~~~java
assertEquals(item(), actual);                  // Kết quả nghiệp vụ.
assertEquals(3, answer.calls());              // Trạng thái Answer.
verify(gateway, times(3)).fetch("BOOK-01");    // Lịch sử tương tác.
~~~

`answer.calls()` giúp quan sát state của custom `Answer`; `verify(times(3))` xác minh số lần mock nhận lời gọi phù hợp. Trong một unit test production đơn giản, thường **không cần cả hai** nếu chúng chỉ khẳng định cùng điều. Ở bài này ta giữ cả hai để minh họa sự khác nhau giữa trạng thái do test double giữ và lịch sử tương tác Mockito quản lý.

### 6.3. Phân tích test hết ngân sách retry

Với `new CountingCatalogAnswer(5, item())` nhưng `maxAttempts = 2`, Answer được cấu hình để thất bại trong **năm** lượt đầu; tuy nhiên SUT chỉ được phép thử **hai** lượt. Vì vậy:

- Lần 1 ném lỗi và ghi audit.
- Lần 2 ném lỗi và ghi audit.
- Service truyền ngoại lệ của lần 2 ra ngoài.
- `Answer` chỉ ghi `calls = 2`, không tự chạy ba lượt còn lại.

**Đừng suy luận rằng một Answer tự thúc đẩy SUT gọi tiếp.** Nó chỉ phản hồi khi mock được gọi; số lần retry là quyết định của code thật trong SUT.

## 7. Cô lập trạng thái giữa các test

Đây là điều kiện quan trọng nhất khi sử dụng Answer có trạng thái. Một unit test đúng phải chạy độc lập, bất kể phương thức nào được thực thi trước và bất kể IDE/Gradle có thay đổi thứ tự test.

### 7.1. Cách an toàn: tạo Answer mới trong từng phương thức test

~~~java
@Test
void firstScenario() {
    CountingCatalogAnswer answer =
            new CountingCatalogAnswer(1, item());

    when(gateway.fetch("BOOK-01")).thenAnswer(answer);

    // Gọi SUT, assert kết quả và verify.
}
~~~

Một test khác tự tạo `new CountingCatalogAnswer(...)`, nên mọi biến `calls`, `seenSkus` của nó bắt đầu lại từ đầu. Đây là cách dễ đọc nhất khi cấu hình stateful Answer ngắn và chỉ phục vụ một kịch bản.

### 7.2. Cách an toàn khác: dựng Answer mới trong BeforeEach

Khi nhiều test thực sự dùng cùng **cấu trúc** Answer, có thể khởi tạo một instance **mới** ở `@BeforeEach`:

~~~java
private CountingCatalogAnswer answer;

@BeforeEach
void setUp() {
    service = new CatalogService(gateway, audit);
    answer = new CountingCatalogAnswer(1, item());
}
~~~

`@BeforeEach` chạy trước **mỗi lần thực thi phương thức test**, kể cả các lần invocation của parameterized test. Vì vậy mỗi test có bộ đếm mới.

Tuy nhiên, tránh tự động stub mọi kịch bản trong `@BeforeEach`:

~~~java
// Không nên áp dụng cho mọi test khi một số nhánh không gọi gateway.
when(gateway.fetch("BOOK-01")).thenAnswer(answer);
~~~

Nếu test validation từ chối đầu vào trước khi gọi gateway, stub này không được dùng. Với `MockitoExtension` và strict stubbing, Mockito có thể báo `UnnecessaryStubbingException`. Nên tạo fixture/Answer ở setup khi cần, nhưng **khai báo stubbing ở test thực sự sử dụng nó**.

### 7.3. Phản ví dụ: một Answer static được chia sẻ

~~~java
// PHẢN VÍ DỤ: không chạy mô hình này trong các test độc lập.
private static final CountingCatalogAnswer SHARED =
        new CountingCatalogAnswer(
                1,
                new CatalogItem(
                        "BOOK-01", new BigDecimal("120.00")));

@Test
void scenarioA() {
    when(gateway.fetch("BOOK-01")).thenAnswer(SHARED);
    // Lần đầu trên SHARED thất bại; lần sau thành công.
}

@Test
void scenarioB() {
    when(gateway.fetch("BOOK-01")).thenAnswer(SHARED);
    // Không biết SHARED đã bị scenarioA tiêu thụ bao nhiêu lượt.
}
~~~

Dù `MockitoExtension` tạo **mock mới** cho mỗi test, cả hai mock đều được nối tới **cùng đối tượng `SHARED`**. Bộ đếm `calls` của Answer vẫn bị chia sẻ. Test B có thể nhận thành công ngay thay vì thất bại lần đầu, tùy test nào đã chạy trước.

Nếu JUnit chạy song song, tình huống còn có nguy cơ race condition. Không giải quyết bằng cách cố ép test chạy theo một thứ tự cố định; hãy **tách trạng thái theo từng test**.

### 7.4. MockitoExtension không reset mọi object do test tự tạo

`MockitoExtension` quản lý mock và tài nguyên Mockito phù hợp với vòng đời test. Nó **không tự reset field trong một Answer Java thông thường** được lưu ở static singleton, một registry chung hoặc một đối tượng do test chia sẻ.

Ngay cả khi bạn gọi `Mockito.reset(mock)`, hành động đó reset cấu hình stubbing và lịch sử tương tác của mock, **không tự biến đổi trạng thái bên trong object Answer đã tạo**. Nếu dùng lại cùng `Answer` sau đó, bộ đếm cũ vẫn tồn tại, trừ khi bạn chủ động tạo mới hoặc reset chính đối tượng đó.

`clearInvocations(mock)` chỉ dọn lịch sử tương tác của mock, không phải cơ chế làm sạch toàn bộ state của Answer. Nó cũng không thay cho việc thiết kế test độc lập.

**Nguyên tắc:** tạo mock và Answer mới cho mỗi kịch bản, không dùng reset như giải pháp mặc định để xóa ảnh hưởng của test trước đó.

## 8. JUnit lifecycle và phạm vi của stateful Answer

JUnit Jupiter mặc định sử dụng `@TestInstance(PER_METHOD)`: mỗi phương thức test được thực thi với một instance test class mới. Tuy nhiên, không nên dựa vào điều này để biện minh cho một Answer `static` hoặc trạng thái được chia sẻ bên ngoài test class.

Nếu dùng:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedInstanceExample {
    private int counter;
}
~~~

test class có thể được tái sử dụng cho nhiều phương thức test; field `counter` **không tự bắt đầu lại bằng 0** giữa mỗi test. Nếu field đó chứa stateful Answer, trạng thái có thể rò rỉ trừ khi được tạo mới ở `@BeforeEach`.

| Nơi đặt Answer | Mức độ cô lập | Khuyến nghị |
| --- | --- | --- |
| Biến local trong `@Test` | Rõ ràng nhất: một kịch bản sở hữu một instance | **Ưu tiên** |
| Field, được gán `new Answer(...)` trong `@BeforeEach` | Mới cho mỗi lần chạy test | Hợp lý nếu nhiều test dùng cấu trúc chung |
| Field khởi tạo một lần với `PER_CLASS` | Có nguy cơ chia sẻ giữa nhiều test | Tránh nếu state thay đổi |
| `static final Answer` có biến đếm bên trong | Chia sẻ giữa test, class, đôi khi cả luồng | **Không dùng** |
| Dùng Answer singleton từ helper/cache chung | Phụ thuộc tuổi thọ helper/cache | Chỉ an toàn khi thực sự không có mutable state |

Khi viết `@ParameterizedTest`, mỗi tập tham số là một lần thực thi riêng. Có thể tạo Answer trong thân phương thức test hoặc `@BeforeEach` để đảm bảo bộ đếm bắt đầu lại cho mỗi bộ dữ liệu. Không dùng giá trị `calls` của một bộ dữ liệu làm đầu vào ẩn cho bộ dữ liệu tiếp theo.

## 9. doAnswer cho phương thức void và quan sát tại thời điểm gọi

`thenAnswer` phù hợp với phương thức có giá trị trả về. Đối với phương thức `void`, dùng nhóm API:

~~~java
doAnswer(invocation -> {
    // Đọc đối số, ghi snapshot hoặc kiểm soát lỗi.
    return null;
}).when(mock).voidMethod(arguments);
~~~

Trong test `doAnswerCapturesAuditValuesAtInvocationTime`, mock `FailureAudit.recordFailure` nhận SKU và số thứ tự lần retry. `doAnswer` đọc cả hai ngay khi mock được gọi và tạo `AuditEvent` mới:

~~~java
List<AuditEvent> observed = new ArrayList<>();

doAnswer(invocation -> {
    String sku = invocation.getArgument(0, String.class);
    int attempt = invocation.getArgument(1, Integer.class);

    observed.add(new AuditEvent(sku, attempt));
    return null;
}).when(audit).recordFailure(eq("BOOK-01"), anyInt());
~~~

Ở đây `AuditEvent` là một record chỉ chứa `String` và `int`, nên snapshot có nội dung ổn định. `return null` là giá trị của callback Mockito dành cho phương thức `void`, không phải một kết quả nghiệp vụ được trả về từ audit.

### 9.1. Vì sao lưu reference chưa chắc là snapshot?

Nếu một `doAnswer` chỉ đưa DTO mutable vào `List`:

~~~java
doAnswer(invocation -> {
    observedObjects.add(invocation.getArgument(0));
    return null;
}).when(publisher).publish(any());
~~~

danh sách lưu **tham chiếu**, không nhất thiết ghi lại trạng thái lúc gọi. Nếu SUT sửa DTO đó về sau, test đọc lại có thể thấy trạng thái mới ở mọi phần tử. Để kiểm tra lịch sử, hãy tạo DTO snapshot bất biến **bên trong callback**.

Điều này cũng áp dụng với `ArgumentCaptor`: captor thu thập đối số từ các tương tác, nhưng không tự sao chép sâu dữ liệu mutable. Lựa chọn giữa `doAnswer`, `ArgumentCaptor` và fake phải xuất phát từ câu hỏi “test muốn biết dữ liệu tại thời điểm nào?”.

### 9.2. Không trộn matcher với giá trị thô trong cùng lời gọi

Cú pháp:

~~~java
doAnswer(invocation -> null)
        .when(audit)
        .recordFailure(eq("BOOK-01"), anyInt());
~~~

đúng vì cả hai tham số của lời gọi đều được biểu diễn bằng matcher. Viết `recordFailure("BOOK-01", anyInt())` trong lời gọi có matcher là sai quy tắc và có thể gây `InvalidUseOfMatchersException`.

Với `when(gateway.fetch("BOOK-01")).thenAnswer(answer)`, không có matcher nào, nên giá trị cố định `"BOOK-01"` là hợp lệ.

## 10. Answer có trạng thái và argument matcher

Matcher quyết định **lời gọi nào được đi vào Answer**. Nếu chỉ stub:

~~~java
when(gateway.fetch("BOOK-01")).thenAnswer(answer);
~~~

thì lời gọi `gateway.fetch("PEN-02")` không khớp quy tắc đó. `Answer` không được chạy cho `PEN-02`, bộ đếm trong `answer` không tăng vì lời gọi ấy.

Nếu muốn áp dụng cùng một Answer cho mọi SKU không null:

~~~java
when(gateway.fetch(anyString())).thenAnswer(answer);
~~~

`anyString()` khớp những đối số String không null. Các SKU khác nhau sẽ **chia sẻ bộ đếm của cùng Answer**:

~~~text
fetch("BOOK-01") -> calls = 1, ném lỗi
fetch("PEN-02")  -> calls = 2, ném lỗi
fetch("BOOK-01") -> calls = 3, trả dữ liệu
~~~

Cách này có thể gây sai nghiệp vụ nếu bạn thực sự muốn bộ đếm **riêng theo từng SKU**. Khi cần như vậy, có thể giữ một `Map<String, Integer>` trong Answer:

~~~java
Map<String, Integer> callsBySku = new HashMap<>();

when(gateway.fetch(anyString()))
        .thenAnswer(invocation -> {
            String sku = invocation.getArgument(0, String.class);

            int count = callsBySku.merge(sku, 1, Integer::sum);

            if (count == 1) {
                throw new TemporaryCatalogException(
                        "First request for " + sku);
            }

            return new CatalogItem(
                    sku, new BigDecimal("120.00"));
        });
~~~

Trong đoạn này, `callsBySku` phải được tạo **mới cho từng test**, không dùng map static. Mỗi SKU độc lập về lượt gọi. Đồng thời, dữ liệu trả về được tạo dựa trên SKU thực tế, tránh vô tình trả một `CatalogItem` có SKU khác.

**Lưu ý:** `anyString()` không khớp `null`. Nếu muốn bao gồm null thì cần chọn matcher phù hợp như `any()` hoặc `nullable(String.class)`, nhưng tốt nhất là xác định trước liệu null có hợp lệ theo hợp đồng hay không. Trong `CatalogService` của bài, null là đầu vào không hợp lệ, nên test phải kiểm tra SUT từ chối trước khi chạm gateway.

## 11. Khi nào một Fake có trạng thái tốt hơn Answer?

Có trạng thái không phải lý do bắt buộc dùng Mockito `Answer`. Một **fake** bằng Java thông thường đôi khi dễ hiểu hơn:

~~~java
final class InMemoryCatalogGateway implements CatalogGateway {
    private final Map<String, CatalogItem> items = new HashMap<>();

    void put(CatalogItem item) {
        items.put(item.sku(), item);
    }

    @Override
    public CatalogItem fetch(String sku) {
        return items.get(sku);
    }
}
~~~

Với fake trên, test có thể đặt dữ liệu vào map và kiểm tra kết quả đọc theo trạng thái in-memory. Nó không cần Mockito để tính phản hồi. Tuy nhiên, để mô phỏng các lỗi transient theo lần gọi, bạn vẫn phải thêm cơ chế lỗi vào fake hoặc dùng Answer.

| Mục tiêu test | Công cụ thường phù hợp |
| --- | --- |
| Một phản hồi cố định | `thenReturn` |
| Hai hoặc ba phản hồi đã biết trước | Chuỗi `thenReturn` / `thenThrow` |
| Lỗi theo số lần gọi hoặc dữ liệu động từ đối số | `thenAnswer` có state local |
| Một bản lưu in-memory có thể đọc/ghi | Fake class với collection riêng |
| Ghi snapshot đầu vào khi phương thức void được gọi | `doAnswer` |
| Kiểm tra object đã được truyền sau khi chạy | `ArgumentCaptor` |
| Kiểm tra thứ tự tương tác giữa nhiều cổng | `InOrder` khi thứ tự là hợp đồng |

Chọn cách **đơn giản nhất vẫn biểu đạt đúng quy tắc nghiệp vụ**. Nếu một Answer bắt đầu có nhiều map, queue, timer và nhánh đặc biệt, có thể bạn đang xây dựng một fake phức tạp bên trong lambda khó đọc. Khi ấy chuyển sang một fake có tên rõ ràng có thể tốt hơn.

### 11.1. Spy có trạng thái khác mock thế nào?

`spy(realObject)` giữ khả năng chạy phương thức thật của object, kể cả khi bạn không định làm vậy. Nếu cấu hình:

~~~java
when(spyGateway.fetch("BOOK-01")).thenAnswer(answer);
~~~

phương thức `fetch` thật trên spy **có thể chạy lúc stubbing**. Với phụ thuộc ngoài như HTTP/DB, đây là tác dụng phụ nguy hiểm.

Khi cần stub spy mà không chạy phương thức thật ở thời điểm cấu hình, dùng:

~~~java
doAnswer(answer)
        .when(spyGateway)
        .fetch("BOOK-01");
~~~

Trong bài về retry, nên ưu tiên mock `CatalogGateway` thông thường. Không cần spy một client thật để tạo lỗi tạm thời.

## 12. Thread safety và nguy cơ chia sẻ state khi chạy song song

Lớp `CountingCatalogAnswer` trong ví dụ dùng:

~~~java
private int calls;
private final List<String> seenSkus = new ArrayList<>();
~~~

Thiết kế này **phù hợp cho bài test đồng bộ** có một luồng gọi gateway. Nó **không tự an toàn cho nhiều thread**. Nếu nhiều thread cùng vào `answer(...)`:

- Các thao tác `calls++` có thể mất cập nhật.
- `ArrayList` có thể bị thay đổi đồng thời không an toàn.
- Thứ tự các lời gọi có thể không xác định nếu không có điểm đồng bộ.

Nếu bài test buộc phải mô phỏng lời gọi đồng thời, có thể dùng `AtomicInteger` cho bộ đếm và collection phù hợp với concurrency; nhưng **một AtomicInteger không tự làm cho cả quy tắc trạng thái gồm nhiều biến trở nên nguyên tử**.

Ví dụ một Answer tối giản chỉ có bộ đếm:

~~~java
AtomicInteger calls = new AtomicInteger();

when(gateway.fetch("BOOK-01"))
        .thenAnswer(invocation -> {
            int number = calls.incrementAndGet();
            return new CatalogItem(
                    "BOOK-01", BigDecimal.valueOf(number));
        });
~~~

Lệnh `incrementAndGet()` là nguyên tử đối với biến đếm. Nhưng thứ tự thread nào nhận số 1, 2, 3 phụ thuộc lịch chạy. Nếu nghiệp vụ yêu cầu thứ tự xác định, cần thiết kế scheduler, synchronization hoặc barrier thích hợp.

Đối với test bất đồng bộ, không dùng `Thread.sleep` tùy ý để chờ `verify`. Hãy có điểm hoàn tất rõ ràng như future, completion stage, latch hoặc một executor được điều khiển trong test. Không biến một unit test tuần tự thành bài test concurrency không ổn định chỉ vì Answer có thể giữ state.

## 13. Các lỗi thường gặp và cách khắc phục

| Dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Test B chạy riêng pass nhưng chạy cả lớp fail | Một `Answer` static/shared đã bị Test A thay đổi | Tạo Answer mới trong từng test hoặc `@BeforeEach` |
| Mock được tạo mới nhưng số lượt trong Answer không về 0 | Đối tượng Answer cũ vẫn được dùng lại | Khởi tạo lại Answer, không chỉ reset mock |
| `clearInvocations` không làm bộ đếm Answer về 0 | Nó dọn lịch sử mock, không dọn field Java trong Answer | Không dùng API đó như cơ chế reset state |
| `UnnecessaryStubbingException` | Stub ở setup nhưng một số test không gọi gateway | Đưa stubbing về test thực sự cần nó |
| Stub không kích hoạt, bộ đếm vẫn bằng 0 | Lời gọi thực tế không khớp tham số hoặc SUT dùng mock khác | Kiểm tra `when`/matcher và constructor injection |
| Answer tăng bộ đếm ngoài dự kiến | Có thêm lời gọi khớp trong kịch bản | Kiểm tra hợp đồng retry; đừng sửa Answer để che lỗi |
| `anyString()` khiến các SKU chia sẻ cùng bộ đếm | Một instance Answer áp dụng cho nhiều SKU | Dùng map theo SKU hoặc stub riêng nếu đó là hợp đồng |
| `InvalidUseOfMatchersException` | Trộn matcher với tham số thô | Dùng `eq` cho các đối số cố định |
| `NullPointerException` khi đọc DTO | SUT hoặc mock trả null ngoài hợp đồng | Xác định dữ liệu và validation, không dựa vào default của mock |
| `when(spy.method())` gọi code thật trong setup | Spy thực thi phương thức thật khi đánh giá biểu thức | Dùng `doAnswer(...).when(spy)` khi phù hợp |
| `doAnswer` lưu tham chiếu mutable, dữ liệu lịch sử sai | Không chụp snapshot tại thời điểm callback | Tạo immutable DTO trong callback |
| Test lúc pass lúc fail khi chạy song song | Answer dùng `int`/`ArrayList` chung không đồng bộ | Cô lập mỗi test, đồng bộ theo yêu cầu, kiểm soát concurrency |
| Test chỉ assert `answer.calls()` | Đang kiểm tra test double thay vì hành vi SUT | Assert kết quả công khai, dùng verify khi số lần là hợp đồng |

### 13.1. Không dựa vào thứ tự chạy của test

Hai test phải độc lập có nghĩa:

- Chạy riêng Test A phải được cùng kết quả như khi chạy cả lớp.
- Đổi thứ tự chạy A và B không thay đổi kết quả.
- Chạy lại test trong IDE hoặc Gradle không cần “dọn bộ đếm” từ lần chạy trước.
- Chạy parameterized test với tập dữ liệu khác không nhận trạng thái cũ.

Đừng thêm `@TestMethodOrder` chỉ để test B nhận trạng thái mà test A đã tạo. Điều đó biến unit test thành kịch bản phụ thuộc thứ tự và làm các failure khó tái lập.

### 13.2. Không lạm dụng lenient hoặc reset

Nếu một stub không được dùng, kiểm tra nhánh và xóa stub thừa; không bật `lenient()` đại trà. Nếu một Answer có trạng thái rò rỉ, tạo lại Answer thay vì dùng `Mockito.reset` để che cấu trúc fixture không rõ ràng.

`MockitoExtension` và strict stubbing giúp phát hiện một số vấn đề cấu hình; chúng **không thay thế thiết kế dữ liệu test độc lập**.

## 14. Thiết kế test bền vững với refactor

Một custom `Answer` có thể biết từng lời gọi và từng đối số. Nhưng biết nhiều không có nghĩa test nên xác minh **mọi chi tiết nội bộ** của SUT.

Ví dụ, trong test `recoversAfterTwoFailuresWithinRetryBudget`, các kiểm tra quan trọng nhất là:

~~~java
assertEquals(expectedItem, service.loadWithRetry("BOOK-01", 3));
verify(gateway, times(3)).fetch("BOOK-01");
~~~

Nếu quy tắc retry quy định phải ghi đúng số thứ tự lỗi, thêm verification audit cho lượt 1 và 2 là hợp lý. Nếu hệ thống chỉ cần trả đúng sản phẩm và giới hạn ba lần đọc, việc test khẳng định cả mọi lần vào `Answer` và mọi nhánh helper có thể là kiểm tra lặp lại.

Một phép thử tư duy trước khi thêm `verify`:

> Nếu đổi cách triển khai nhưng vẫn giữ kết quả, giới hạn retry và tác dụng bên ngoài đúng, test này có nên tiếp tục pass không?

Nếu câu trả lời là **có**, đừng ràng buộc test vào trình tự hoặc số lần của helper không thuộc hợp đồng.

### 14.1. Đừng dùng Answer để giả lập toàn bộ SUT

Nếu viết:

~~~java
when(service.loadWithRetry("BOOK-01", 3))
        .thenAnswer(invocation -> expectedItem);
~~~

trên một **mock của chính `CatalogService`**, test sẽ không thực thi logic retry thật. Nó chỉ kiểm tra Mockito trả về dữ liệu đã khai báo. Hãy mock **`CatalogGateway`**, không mock lớp cần kiểm thử.

### 14.2. Test double không thay thế integration test

Test với Answer có trạng thái chứng minh SUT phản ứng theo tình huống được mô phỏng. Nó không chứng minh HTTP client thật ném đúng ngoại lệ, database phản hồi đúng, audit thật ghi dữ liệu hoặc retry ngoài production có idempotency. Cần integration/contract test bổ sung cho các ranh giới đó.

## 15. Bài tập thực hành

### Bài 1 — Trả giá trị tăng dần

Dùng `AtomicInteger` và `thenAnswer` để mock một `CounterGateway.next()` trả lần lượt 1, 2, 3. Viết test gọi ba lần và assert các kết quả. Sau đó tạo Answer mới ở test khác để chứng minh bộ đếm bắt đầu lại từ 1.

### Bài 2 — Một lỗi rồi thành công

Tạo `CountingCatalogAnswer(1, item)`, dùng `when(gateway.fetch("BOOK-01")).thenAnswer(answer)`, gọi `loadWithRetry("BOOK-01", 2)` và kiểm tra kết quả, `calls = 2`, audit ghi lỗi ở lượt 1.

### Bài 3 — Hết lượt trước khi phục hồi

Đặt `failuresBeforeSuccess = 4`, `maxAttempts = 3`. Dự đoán ngoại lệ cuối, `answer.calls()` và số lần audit. Giải thích vì sao Answer không tự chạy lượt thứ tư.

### Bài 4 — Làm lộ lỗi chia sẻ Answer

Cố tình đặt `CountingCatalogAnswer` trong một static field và dùng nó ở hai test. Quan sát sự khác nhau giữa chạy riêng và chạy cả lớp. Sửa bằng cách đặt Answer trong từng phương thức test hoặc khởi tạo lại ở `@BeforeEach`.

### Bài 5 — Hai SKU, hai bộ đếm

Dùng `when(gateway.fetch(anyString())).thenAnswer(...)` với `Map<String,Integer>`. Cho `BOOK-01` và `PEN-02` cùng lỗi ở lần gọi đầu của từng SKU, rồi thành công từ lượt thứ hai của mỗi SKU. Assert bộ đếm riêng; tránh sử dụng map static.

### Bài 6 — doAnswer và dữ liệu audit

Stub `FailureAudit.recordFailure` bằng `doAnswer`, tạo danh sách `AuditEvent` ở thời điểm gọi. Dùng kịch bản hai lần lỗi rồi thành công và assert các sự kiện `(BOOK-01, 1)`, `(BOOK-01, 2)`.

### Bài 7 — Khi nào nên dùng thenReturn thay cho Answer?

Viết lại một kịch bản có đúng hai phản hồi cố định bằng chuỗi `thenReturn(first, second)`. So sánh với một lớp Answer chứa bộ đếm. Chọn cách ít code hơn mà vẫn thể hiện đúng hợp đồng.

### Bài 8 — Thay Answer bằng fake in-memory

Tạo `InMemoryCatalogGateway` có `put(item)`, `fetch(sku)`. Kiểm tra service khi dữ liệu luôn có sẵn. Giải thích vì sao fake phù hợp với state theo SKU, còn Answer phù hợp khi cần mô phỏng lỗi theo lượt.

### Bài 9 — Phân tích concurrency

Giả sử nhiều thread cùng gọi `answer(...)`. Chỉ ra nguy cơ với `calls++` và `ArrayList`. Đề xuất cách đồng bộ thích hợp, và giải thích vì sao chỉ thay `int` bằng `AtomicInteger` chưa bảo đảm mọi trạng thái phối hợp đúng.

## 16. Checklist hoàn thành bài

- [ ] Hiểu `Answer<T>` được thực thi khi một lời gọi mock khớp stubbing.
- [ ] Biết dùng `thenAnswer(invocation -> ...)` và lấy đối số qua `getArgument(...)`.
- [ ] Phân biệt `thenReturn`, `thenThrow`, `thenAnswer` và `doAnswer`.
- [ ] Đã tạo được Answer có `calls`, `failuresBeforeSuccess` và lịch sử đối số.
- [ ] Đã chạy SUT thật với mock ở ranh giới `CatalogGateway`.
- [ ] Biết mỗi Answer được tạo mới theo từng test và vì sao `static` nguy hiểm.
- [ ] Hiểu `MockitoExtension` không tự reset field mutable trong Answer do test chia sẻ.
- [ ] Không dựa vào `Mockito.reset`, `clearInvocations` hoặc thứ tự test để che rò rỉ state.
- [ ] Biết dùng `doAnswer` cho phương thức `void` và chụp dữ liệu tại invocation.
- [ ] Biết matcher quyết định lời gọi nào tiêu thụ state của Answer.
- [ ] Hiểu test đồng bộ dùng `int`/`ArrayList` không tự an toàn khi chạy song song.
- [ ] Chỉ kiểm chứng số lần và tương tác thực sự thuộc hợp đồng nghiệp vụ.
- [ ] Biết khi nào nên chọn fake in-memory thay cho custom Answer phức tạp.

**Ghi nhớ:** `Answer` có trạng thái giúp mock phản hồi linh hoạt theo lượt gọi hoặc đối số, nhưng **trạng thái phải thuộc về một kịch bản test cụ thể**. Hãy tạo Answer mới cho mỗi test, chạy SUT thật, assert kết quả nghiệp vụ và kiểm tra tương tác vừa đủ. Một test double tinh vi không có giá trị nếu nó khiến các test phụ thuộc lẫn nhau hoặc trở nên mong manh trước refactor hợp lệ.

