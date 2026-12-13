# Chuỗi thenReturn, thenThrow và hành vi ở lần gọi tiếp theo

## 1. Bài toán: một phụ thuộc có thể phản hồi khác nhau qua các lần gọi

Trong unit test Java, đôi khi một lần gọi phụ thuộc luôn trả cùng dữ liệu là đủ:

~~~java
when(productGateway.fetch("BOOK-01")).thenReturn(snapshot);
~~~

Nhưng có những tình huống nghiệp vụ cần quan sát **nhiều lần gọi liên tiếp**: lần đầu API tạm mất kết nối, lần sau thành công; lần đầu trả một giá trị, lần sau trả giá trị đã cập nhật; hoặc sau vài lần thất bại hệ thống phải dừng thử lại. Trong các trường hợp này, Mockito cho phép khai báo một **chuỗi phản hồi** (*consecutive stubbing*) với `thenReturn` và `thenThrow`.

Bài học thuộc chương **Khai báo giá trị trả về** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**. Đây là phần thực hành Mockito để cô lập phụ thuộc trong unit test Java, đồng thời hiểu mối liên hệ giữa **stubbing**, argument matcher, `verify` và lựa chọn test double. Ta tập trung trả lời ba câu hỏi:

1. Khi một lời gọi mock xuất hiện lần thứ nhất, thứ hai, thứ ba, Mockito trả về hoặc ném điều gì?
2. Điều gì xảy ra sau khi test đã sử dụng hết các phản hồi được khai báo?
3. Làm sao kiểm thử logic thử lại (*retry*) của lớp thật mà không gắn test quá chặt với những lời gọi nội bộ không quan trọng?

Sau bài này, bạn có thể:

- Phân biệt `thenReturn(value)`, `thenReturn(a, b)`, `thenThrow(exception)` và chuỗi kết hợp.
- Dự đoán chính xác phản hồi của mock tại từng lượt gọi và sau lượt cuối.
- Viết test JUnit Jupiter + Mockito cho một service retry thành công và hết số lần thử.
- Phân biệt ngoại lệ được **mock ném ra** với ngoại lệ được **SUT xử lý**.
- Hiểu khi nào nên kiểm tra số lần gọi bằng `verify(..., times(n))`, và khi nào không nên làm vậy.
- Tránh những bẫy liên quan tới stub bị ghi đè, matcher không khớp, spy và phương thức `void`.

## 2. Quy tắc cốt lõi của chuỗi phản hồi

Cú pháp cơ bản:

~~~java
when(mock.method(arguments))
        .thenReturn(firstValue, secondValue);
~~~

Đối với **cùng một phương thức và cùng bộ tham số khớp stubbing**, Mockito tiêu thụ các phản hồi theo thứ tự xuất hiện trong chuỗi. **Sau phản hồi cuối cùng, Mockito tiếp tục dùng phản hồi cuối đó cho mọi lần gọi tiếp theo**, nếu không có stubbing khác thay thế.

### 2.1. Hai giá trị liên tiếp

~~~java
when(gateway.readCount("BOOK-01")).thenReturn(5, 3);
~~~

Giả sử `readCount(String sku)` là phương thức trả về `int` của một mock:

| Lượt gọi khớp | Kết quả |
| --- | --- |
| Lần 1 | `5` |
| Lần 2 | `3` |
| Lần 3 | `3` |
| Lần 4 và các lần sau | `3` |

Điều này **không phải vòng lặp** tự trở về giá trị `5`. Mockito không tự động quay lại đầu danh sách khi dùng hết chuỗi.

Cũng có thể viết dạng nối:

~~~java
when(gateway.readCount("BOOK-01"))
        .thenReturn(5)
        .thenReturn(3);
~~~

Hai ví dụ này có cùng ý nghĩa: lần đầu trả `5`, từ lần thứ hai trở đi trả `3`.

### 2.2. Kết hợp giá trị và ngoại lệ

Giả sử `ProductGateway.fetch(String sku)` trả một `ProductSnapshot`. Ta có thể trộn phản hồi thành công với lỗi tạm thời:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenThrow(new CatalogTemporaryException("Timeout"))
        .thenReturn(snapshot);
~~~

| Lượt gọi khớp | Hành vi |
| --- | --- |
| Lần 1 | Ném `CatalogTemporaryException("Timeout")` |
| Lần 2 | Trả `snapshot` |
| Lần 3 và các lần sau | Tiếp tục trả `snapshot` |

Đảo thứ tự cũng hợp lệ:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenReturn(snapshot)
        .thenThrow(new CatalogTemporaryException("Unavailable"));
~~~

Lần đầu trả `snapshot`; lần thứ hai và mọi lần tiếp theo ném ngoại lệ đã khai báo.

### 2.3. Khi phản hồi cuối cùng là ngoại lệ

~~~java
when(gateway.fetch("BOOK-01"))
        .thenThrow(
                new CatalogTemporaryException("First failure"),
                new CatalogTemporaryException("Second failure"));
~~~

Lần một ném ngoại lệ thứ nhất; lần hai ném ngoại lệ thứ hai; **lần ba trở đi tiếp tục ném ngoại lệ thứ hai**. Đây là chi tiết dễ nhầm: chuỗi không tự dừng ném lỗi và cũng không trả giá trị mặc định sau khi dùng hết các phần tử.

Một bảng ghi nhớ nhanh:

| Chuỗi stubbing | Lần 1 | Lần 2 | Lần 3 | Lần 4 |
| --- | --- | --- | --- | --- |
| `thenReturn(A, B)` | A | B | B | B |
| `thenReturn(A).thenThrow(E)` | A | Ném E | Ném E | Ném E |
| `thenThrow(E).thenReturn(A)` | Ném E | A | A | A |
| `thenReturn(A).thenThrow(E).thenReturn(B)` | A | Ném E | B | B |
| `thenThrow(E1, E2)` | Ném E1 | Ném E2 | Ném E2 | Ném E2 |

`A`, `B` là giá trị trả về tương thích với kiểu trả về của phương thức; `E`, `E1`, `E2` là các ngoại lệ hợp lệ đối với phương thức đang stub.

## 3. “Lần gọi tiếp theo” được tính như thế nào?

Các phản hồi liên tiếp gắn với **lời gọi phù hợp với cùng stubbing**, không gắn với thời gian thực, thread, số giây chờ hay vòng lặp trong lớp cần kiểm thử. Mỗi khi một lời gọi phù hợp xảy ra, Mockito chọn phản hồi kế tiếp trong chuỗi.

Ví dụ, hai SKU có hai bộ quy tắc độc lập:

~~~java
when(gateway.readCount("BOOK-01")).thenReturn(5, 3);
when(gateway.readCount("PEN-02")).thenReturn(9, 7);

// Gọi theo thứ tự:
// BOOK-01 → 5
// PEN-02  → 9
// BOOK-01 → 3
// PEN-02  → 7
// BOOK-01 → 3
~~~

Một lời gọi tới `PEN-02` không tiêu thụ phản hồi thứ hai của `BOOK-01`.

### 3.1. Một câu lệnh stubbing không phải là lần gọi của SUT

~~~java
when(gateway.fetch("BOOK-01"))
        .thenReturn(firstSnapshot, secondSnapshot);
~~~

Việc khai báo stubbing trên mock thông thường **không chạy** logic của service cần kiểm thử và không được tính là một lần service gọi gateway. Phản hồi đầu tiên dành cho lời gọi phù hợp xuất hiện sau đó.

Đặc biệt, đừng nhầm với **spy**: `when(spy.method())` có thể thực thi phương thức thật trong lúc cấu hình, nên cần thận trọng với tác dụng phụ; trường hợp này được giải thích ở phần lỗi thường gặp.

### 3.2. Mỗi test nên có trạng thái mock độc lập

Khi dùng `@ExtendWith(MockitoExtension.class)` cùng `@Mock`, Mockito quản lý mock cho từng lần thực thi test. Không thiết kế test A để “tiêu thụ” phản hồi thứ nhất rồi kỳ vọng test B nhận phản hồi thứ hai. JUnit có thể chạy test theo thứ tự khác; các test không nên chia sẻ trạng thái tiêu thụ của stubbing.

Nếu các bước gọi nối tiếp thật sự là một kịch bản nghiệp vụ, hãy thực hiện và assert chúng **trong cùng một phương thức test**.

## 4. Ví dụ thực tế: tra cứu sản phẩm với retry

Xét một ứng dụng Java cần đọc thông tin sản phẩm từ danh mục bên ngoài. Khi mạng tạm gián đoạn, ứng dụng thử lại, nhưng có giới hạn số lần gọi để tránh retry vô hạn. Ta muốn kiểm tra:

- Lần đầu gateway báo lỗi tạm thời, lần thứ hai thành công: service phải trả về sản phẩm.
- Hai lần gọi đều lỗi và giới hạn là 2: service phải ném lỗi cuối.
- Lần đầu thành công: không gọi gateway thêm lần nữa.
- Yêu cầu không hợp lệ: không gọi gateway.

Ranh giới của unit test:

~~~mermaid
flowchart TD
    A["ProductCatalogService.loadWithRetry"] --> B{"Đầu vào hợp lệ?"}
    B -- "Không" --> C["IllegalArgumentException"]
    B -- "Có" --> D["Gọi ProductGateway.fetch"]
    D --> E{"Kết quả"}
    E -- "ProductSnapshot" --> F["Trả kết quả ngay"]
    E -- "CatalogTemporaryException" --> G{"Còn lượt thử?"}
    G -- "Có" --> D
    G -- "Không" --> H["Ném lỗi tạm thời cuối"]
~~~

**ProductCatalogService** là system under test (SUT); **ProductGateway** là phụ thuộc được mock. Các lỗi tạm thời và phản hồi tiếp theo được cung cấp bằng `thenThrow` / `thenReturn`, nên unit test không cần truy cập mạng hay hệ thống danh mục thật.

### 4.1. Mã Java của lớp cần kiểm thử

Tạo tệp `src/main/java/com/example/catalog/ProductCatalogService.java`:

~~~java
package com.example.catalog;

import java.math.BigDecimal;
import java.util.Objects;

public final class ProductCatalogService {
    private final ProductGateway gateway;

    public ProductCatalogService(ProductGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    public ProductSnapshot loadWithRetry(String sku, int maxAttempts) {
        if (sku == null || sku.isBlank() || maxAttempts <= 0) {
            throw new IllegalArgumentException("Invalid lookup request");
        }

        CatalogTemporaryException lastError = null;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                return Objects.requireNonNull(
                        gateway.fetch(sku),
                        "Gateway returned null");
            } catch (CatalogTemporaryException ex) {
                lastError = ex;
            }
        }

        // Chỉ đến đây nếu mọi lần gọi đều ném lỗi tạm thời.
        throw lastError;
    }
}

record ProductSnapshot(String sku, BigDecimal unitPrice) {}

interface ProductGateway {
    ProductSnapshot fetch(String sku);
}

final class CatalogTemporaryException extends RuntimeException {
    CatalogTemporaryException(String message) {
        super(message);
    }
}
~~~

Trong ví dụ, `maxAttempts` là **tổng số lần gọi tối đa**, bao gồm lần gọi đầu tiên, chứ không phải “số lần retry bổ sung”. Vì vậy `maxAttempts = 2` cho phép **tối đa hai lời gọi** tới `gateway.fetch(sku)`.

Dịch vụ chỉ thử lại khi bắt đúng `CatalogTemporaryException`. Nếu gateway ném một ngoại lệ khác (ví dụ lỗi dữ liệu không hợp lệ), ngoại lệ đó sẽ được truyền ra ngay vì không nằm trong `catch`. Khi gateway trả `null`, `Objects.requireNonNull` tạo `NullPointerException`; ở đây lỗi này cũng không được thử lại. Những lựa chọn đó phản ánh hợp đồng nghiệp vụ của ví dụ.

Trong hệ thống thực, retry còn cần giới hạn thời gian, backoff, jitter, idempotency và chính sách xử lý lỗi theo từng loại. Ví dụ này chủ ý bỏ qua độ trễ và không dùng `Thread.sleep` để unit test có thể chạy nhanh và ổn định.

## 5. Viết unit test JUnit 5/Mockito với chuỗi phản hồi

Ví dụ dùng Java 17 trở lên, JUnit Jupiter và Mockito. Dự án Gradle dùng Groovy DSL có thể khai báo:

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

Phiên bản thư viện ở đây là **cấu hình ví dụ**, không nhằm khẳng định bản phát hành mới nhất. `MockitoExtension` tạo mock và kiểm tra việc dùng stub; `useJUnitPlatform()` cho phép Gradle chạy JUnit Jupiter.

Tạo `src/test/java/com/example/catalog/ProductCatalogServiceTest.java`:

~~~java
package com.example.catalog;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ProductCatalogServiceTest {
    @Mock ProductGateway gateway;

    private ProductCatalogService service;

    @BeforeEach
    void setUp() {
        service = new ProductCatalogService(gateway);
    }

    @Test
    void returnsProductAfterOneTemporaryFailure() {
        ProductSnapshot expected = new ProductSnapshot(
                "BOOK-01", new BigDecimal("120.00"));

        when(gateway.fetch("BOOK-01"))
                .thenThrow(new CatalogTemporaryException("Timeout"))
                .thenReturn(expected);

        ProductSnapshot actual =
                service.loadWithRetry("BOOK-01", 3);

        assertEquals(expected, actual);
        verify(gateway, times(2)).fetch("BOOK-01");
    }

    @Test
    void failsAfterMaximumNumberOfAttempts() {
        when(gateway.fetch("BOOK-01"))
                .thenThrow(
                        new CatalogTemporaryException("First timeout"),
                        new CatalogTemporaryException("Second timeout"));

        CatalogTemporaryException error = assertThrows(
                CatalogTemporaryException.class,
                () -> service.loadWithRetry("BOOK-01", 2));

        assertEquals("Second timeout", error.getMessage());
        verify(gateway, times(2)).fetch("BOOK-01");
    }

    @Test
    void returnsImmediatelyWhenFirstAttemptSucceeds() {
        ProductSnapshot expected = new ProductSnapshot(
                "PEN-02", new BigDecimal("15.00"));

        when(gateway.fetch("PEN-02")).thenReturn(expected);

        ProductSnapshot actual =
                service.loadWithRetry("PEN-02", 3);

        assertEquals(expected, actual);
        verify(gateway).fetch("PEN-02");
    }

    @Test
    void rejectsInvalidAttemptBudgetWithoutCallingGateway() {
        assertThrows(
                IllegalArgumentException.class,
                () -> service.loadWithRetry("BOOK-01", 0));

        verifyNoInteractions(gateway);
    }
}
~~~

### 5.1. Phân tích test retry thành công

Đoạn stubbing:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenThrow(new CatalogTemporaryException("Timeout"))
        .thenReturn(expected);
~~~

Khi gọi `service.loadWithRetry("BOOK-01", 3)`:

| Bước | Hành động trong SUT | Phản hồi từ mock | Hệ quả |
| --- | --- | --- | --- |
| 1 | Gọi `fetch("BOOK-01")` lần 1 | Ném `CatalogTemporaryException` | `catch` giữ lỗi và vòng lặp tiếp tục |
| 2 | Gọi `fetch("BOOK-01")` lần 2 | Trả `expected` | Service trả kết quả ngay |
| 3 | Không thực hiện lần gọi thứ 3 | Không tiêu thụ thêm phản hồi | Kết thúc sớm sau thành công |

`assertEquals(expected, actual)` kiểm tra kết quả nghiệp vụ. `verify(gateway, times(2)).fetch("BOOK-01")` kiểm tra số lần gọi **vì giới hạn retry là một phần hợp đồng của service**. Ta không verify các chi tiết không quan trọng như số lần truy cập getter.

### 5.2. Phân tích test hết số lần thử

Với hai ngoại lệ liên tiếp và `maxAttempts = 2`, lần thứ hai ném lỗi `Second timeout`. Service thử đủ hai lần, giữ ngoại lệ cuối và ném nó ra sau vòng lặp. Test assert đúng loại và thông điệp lỗi, đồng thời xác minh `times(2)`.

Nếu service có lỗi off-by-one khiến gọi ba lần, test sẽ thất bại ở kiểm tra số lần. Trong trường hợp đã khai báo hai ngoại lệ, **lần gọi thứ ba vẫn ném ngoại lệ cuối**, nên chỉ assert loại lỗi có thể không phát hiện lỗi vượt ngân sách retry. Đây là ví dụ mà `verify(times(n))` thực sự có giá trị.

### 5.3. Phân tích test thành công ngay

`maxAttempts = 3` chỉ là **ngân sách tối đa**. Nếu lần đầu thành công, service phải dừng luôn; `verify(gateway).fetch("PEN-02")` mặc định kiểm tra đúng **một lần**. Việc có thể retry không có nghĩa service nên dùng hết mọi lần thử.

### 5.4. Vì sao mỗi test chỉ stub nhánh cần dùng?

Test đầu vào sai không gọi gateway, nên không cần `when(...)`. Với `MockitoExtension`, stub không dùng có thể bị phát hiện bởi **strict stubbing**, dẫn tới `UnnecessaryStubbingException`.

Tránh đặt chuỗi `thenReturn` / `thenThrow` dùng chung cho mọi test trong `@BeforeEach`; mỗi test nên thiết lập chính xác kịch bản cần kiểm tra.

## 6. Quan sát trực tiếp phản hồi thứ nhất, thứ hai và các lần sau

Để hiểu thuần cơ chế Mockito, có thể thêm một test minh họa vào **cùng lớp test**. Ví dụ này gọi mock trực tiếp để nghiên cứu thứ tự phản hồi, không thay cho các test nghiệp vụ ở mục 5:

~~~java
@Test
void demonstratesMixedConsecutiveAnswers() {
    ProductSnapshot first = new ProductSnapshot(
            "BOOK-01", new BigDecimal("100.00"));
    ProductSnapshot recovered = new ProductSnapshot(
            "BOOK-01", new BigDecimal("95.00"));

    when(gateway.fetch("BOOK-01"))
            .thenReturn(first)
            .thenThrow(new CatalogTemporaryException("Intermittent"))
            .thenReturn(recovered);

    assertEquals(first, gateway.fetch("BOOK-01"));

    assertThrows(
            CatalogTemporaryException.class,
            () -> gateway.fetch("BOOK-01"));

    assertEquals(recovered, gateway.fetch("BOOK-01"));
    assertEquals(recovered, gateway.fetch("BOOK-01"));
}
~~~

Cách đọc: lượt 1 trả `first`; lượt 2 ném lỗi; lượt 3 trả `recovered`; lượt 4 và các lượt sau vẫn trả `recovered`. **Không có** cơ chế tự động chuyển về `first` khi dùng hết chuỗi.

Để kiểm tra phản hồi cuối là lỗi, đổi chuỗi thành:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenReturn(first)
        .thenThrow(new CatalogTemporaryException("Offline"));
~~~

Lúc này, lượt 1 trả `first`, còn lượt 2, 3, 4… tiếp tục ném lỗi `Offline`. Nếu cần một hành vi khác ở lượt 3, phải khai báo nó:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenReturn(first)
        .thenThrow(new CatalogTemporaryException("Offline"))
        .thenReturn(recovered);
~~~

Đây cũng là cách mô phỏng API tạm lỗi rồi phục hồi trong một kịch bản có nhiều bước.

## 7. Chuỗi phản hồi và argument matcher

Một chuỗi phản hồi chỉ tiến lên khi lời gọi **khớp quy tắc stubbing**. Nếu dùng đối số cụ thể:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenThrow(new CatalogTemporaryException("Timeout"))
        .thenReturn(snapshot);
~~~

thì lần gọi `fetch("PEN-02")` không dùng phản hồi của chuỗi `BOOK-01`. Đối với mock trả về object, lời gọi không có stub phù hợp thường trả `null`; trong cấu hình strict stubbing, sự không khớp đối số còn có thể bị Mockito cảnh báo hoặc báo lỗi.

Khi đầu vào thay đổi nhưng vẫn muốn chung một chuỗi, Mockito hỗ trợ **argument matcher**:

~~~java
import static org.mockito.ArgumentMatchers.anyString;

when(gateway.fetch(anyString()))
        .thenThrow(new CatalogTemporaryException("Temporary outage"))
        .thenReturn(snapshot);
~~~

Với matcher này, các lời gọi `fetch` nhận **chuỗi không null** phù hợp sẽ sử dụng cùng một chuỗi phản hồi. Điều đó có thể hữu ích khi giá trị SKU không phải nội dung đang kiểm tra. Tuy nhiên, dùng matcher rộng như `anyString()` có thể che lỗi truyền nhầm SKU trong logic nghiệp vụ.

Một ví dụ có hai tham số:

~~~java
interface RemoteInventory {
    int stockAt(String sku, String warehouse);
}

// inventory là mock của RemoteInventory.
when(inventory.stockAt(
        org.mockito.ArgumentMatchers.eq("BOOK-01"),
        org.mockito.ArgumentMatchers.anyString()))
        .thenReturn(5, 3);
~~~

Khi đã dùng matcher cho một tham số của cùng lời gọi, các tham số còn lại cũng phải khai báo bằng matcher, ví dụ `eq("BOOK-01")`. Không trộn matcher với giá trị thô trong cùng lời gọi vì dễ gây `InvalidUseOfMatchersException`.

**Lưu ý:** stubbing theo chuỗi dựa trên số lần **khớp**; nó không biểu diễn “sau 5 giây trả giá mới”. Muốn mô phỏng logic theo đồng hồ, nên đưa `Clock` hoặc abstraction thời gian vào SUT thay vì làm test phụ thuộc thời gian thực.

## 8. Dùng thenThrow đúng loại ngoại lệ

### 8.1. Ngoại lệ không kiểm tra (*unchecked exception*)

Với phương thức `ProductGateway.fetch(String)` không khai báo `throws`, ta dùng ngoại lệ kế thừa `RuntimeException`:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenThrow(new CatalogTemporaryException("Gateway timeout"));
~~~

Cách viết này hợp lệ, đồng thời diễn tả đúng lỗi tạm thời mà `ProductCatalogService` có trách nhiệm bắt và retry.

### 8.2. Ngoại lệ có kiểm tra (*checked exception*)

Nếu muốn stub một checked exception như `IOException`, phương thức phải khai báo loại ngoại lệ đó (hoặc một siêu loại phù hợp) trong chữ ký:

~~~java
interface FileReaderPort {
    String read(String path) throws java.io.IOException;
}

// reader là mock của FileReaderPort.
when(reader.read("catalog.csv"))
        .thenThrow(new java.io.IOException("Read failed"));
~~~

Đoạn trên phải nằm trong phương thức test có khai báo `throws IOException` hoặc xử lý checked exception theo quy tắc Java; riêng việc thiết lập stubbing qua `when(reader.read(...))` vẫn là một biểu thức chịu kiểm tra ngoại lệ ở thời điểm biên dịch.

Nếu phương thức **không** khai báo checked exception phù hợp, Mockito có thể từ chối cấu hình `thenThrow` với checked exception đó. Đừng sửa bằng cách thay ngoại lệ tùy ý chỉ để test chạy; hãy đối chiếu hợp đồng interface và loại lỗi thực tế.

### 8.3. thenThrow một instance hay một class?

Mockito hỗ trợ cả việc truyền **đối tượng ngoại lệ** và một số overload nhận **class ngoại lệ**, ví dụ:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenThrow(CatalogTemporaryException.class);
~~~

Với overload nhận class, Mockito tự tạo instance ngoại lệ khi phương thức được gọi; test không nên dựa vào thông điệp hoặc danh tính của instance đó. Nếu muốn kiểm tra thông điệp cụ thể như trong ví dụ retry, nên truyền **instance** được tạo rõ ràng:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenThrow(new CatalogTemporaryException("Timeout"));
~~~

Cách dùng instance giúp điều khiển message, loại ngoại lệ và dữ liệu lỗi rõ ràng.

## 9. Phương thức void cần doThrow, không dùng when(...).thenReturn(...)

`thenReturn` áp dụng cho phương thức **có giá trị trả về**. Một phương thức `void` không tạo biểu thức để truyền vào `when(...)`. Nếu muốn mô phỏng tác dụng phụ bị lỗi:

~~~java
interface NotificationSender {
    void send(String orderId);
}
~~~

Ta dùng cú pháp **doThrow**:

~~~java
import static org.mockito.Mockito.doThrow;

doThrow(new IllegalStateException("Notification unavailable"))
        .when(notifier)
        .send("ORD-01");
~~~

Trong đó `notifier` là mock của `NotificationSender`. Với mock thông thường, lời gọi `void` mặc định không làm gì; chỉ stub lỗi nếu tình huống test yêu cầu.

Có thể khai báo chuỗi hành vi cho `void` bằng nhóm API `doNothing` / `doThrow`:

~~~java
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.doThrow;

doNothing()
        .doThrow(new IllegalStateException("Unavailable"))
        .when(notifier)
        .send("ORD-01");
~~~

Lần gọi đầu không làm gì, lần thứ hai và những lần tiếp theo ném ngoại lệ. Cách này chỉ phù hợp khi **thứ tự tương tác thật sự liên quan nghiệp vụ**; không cần thêm chuỗi chỉ để mô phỏng chi tiết không quan trọng.

## 10. Tránh nhầm ghi đè stubbing với khai báo phản hồi liên tiếp

Hai đoạn dưới **khác nhau**:

~~~java
// A: hai phản hồi liên tiếp.
when(gateway.fetch("BOOK-01"))
        .thenReturn(first)
        .thenReturn(second);
~~~

~~~java
// B: thiết lập stubbing mới cho cùng lời gọi.
when(gateway.fetch("BOOK-01")).thenReturn(first);
when(gateway.fetch("BOOK-01")).thenReturn(second);
~~~

Ở đoạn **A**, lượt gọi đầu trả `first`, lượt tiếp theo trả `second`.

Ở đoạn **B**, lần thiết lập sau ghi đè hành vi đang áp dụng cho lời gọi phù hợp, nên khi test bắt đầu gọi mock sau hai lệnh cấu hình, kết quả theo stubbing mới là `second`; đây **không phải** một chuỗi `first` rồi `second`.

Còn một bẫy với việc **stub lại một lời gọi đã được cấu hình ném lỗi**:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenThrow(new CatalogTemporaryException("Always fails"));

// Nguy hiểm: câu lệnh when(...) mới lại gọi gateway.fetch(...)
// trong lúc xây dựng stubbing, có thể gặp ngoại lệ cũ.
when(gateway.fetch("BOOK-01")).thenReturn(recovered);
~~~

Với cách viết `when(mock.method())`, phần đối số của `when` được đánh giá trước. Nếu phương thức mock đã có stub ném lỗi, lời gọi trong quá trình thiết lập stub mới có thể ném lỗi trước khi `thenReturn` kịp chạy.

Khi thực sự cần thay thế một stubbing cũ, dùng nhóm **doReturn** hoặc **doThrow**:

~~~java
org.mockito.Mockito.doReturn(recovered)
        .when(gateway)
        .fetch("BOOK-01");
~~~

Dù vậy, trong test thông thường nên **cấu hình một chuỗi duy nhất** mô tả kịch bản từ đầu, thay vì ghi đè qua nhiều bước. Điều đó giúp người đọc dự đoán được phản hồi ở từng lượt gọi.

## 11. Spy và cách cấu hình chuỗi an toàn

**Spy** bọc đối tượng thật và có thể chạy phương thức thật nếu lời gọi chưa được stub. Vì vậy:

~~~java
// Với spy, biểu thức spy.fetch(...) có thể chạy code thật
// ngay trong quá trình thiết lập stubbing.
when(spy.fetch("BOOK-01")).thenReturn(snapshot);
~~~

Nếu phương thức thật gọi mạng, chạm DB hoặc có tác dụng phụ, điều đó là điều không mong muốn trong unit test. Mockito cung cấp cú pháp:

~~~java
org.mockito.Mockito.doReturn(firstSnapshot)
        .doThrow(new CatalogTemporaryException("Offline"))
        .doReturn(recoveredSnapshot)
        .when(spy)
        .fetch("BOOK-01");
~~~

Cú pháp `doReturn(...).doThrow(...).doReturn(...)` có thể mô tả chuỗi phản hồi mà không cần gọi phương thức thật khi cấu hình.

Chỉ sử dụng spy khi có lý do cụ thể để giữ phần hành vi thật và quan sát/thay đổi một số điểm. Đối với phụ thuộc hạ tầng như gateway, mock thông thường thường đơn giản và an toàn hơn. Với một fake in-memory đã có trạng thái rõ ràng, có thể test qua trạng thái thật thay vì buộc phải spy từng lời gọi.

## 12. Verify số lần gọi và tránh test dễ vỡ khi refactor

Chuỗi `thenReturn` / `thenThrow` làm dữ liệu test dễ điều khiển, nhưng bản thân stubbing **không chứng minh** SUT đã gọi gateway số lần mong đợi. Phải chạy code thật của SUT rồi xác minh kết quả.

Với dịch vụ retry:

~~~java
ProductSnapshot actual =
        service.loadWithRetry("BOOK-01", 3);

assertEquals(expected, actual);
verify(gateway, times(2)).fetch("BOOK-01");
~~~

Số lần gọi là một phần của hợp đồng vì hệ thống **không được vượt quá ngân sách retry**. Ở đây `times(2)` mang giá trị nghiệp vụ.

Ngược lại, với một service chỉ đọc danh mục một lần để tính giá, việc verify mọi lời gọi nội bộ hoặc dùng `verifyNoMoreInteractions` khắp test có thể khiến test vỡ khi refactor hợp lệ. Chỉ xác minh thứ tự/số lần ở nơi chúng thật sự quan trọng.

### 12.1. Khi nào dùng ArgumentCaptor?

Nếu hệ thống retry với một request phức tạp, mỗi lần thử có thể mang **mã yêu cầu idempotency**, thông số hoặc metadata cần kiểm tra. Khi đó `ArgumentCaptor` thu thập các đối số đã truyền qua nhiều lượt gọi:

~~~java
org.mockito.ArgumentCaptor<String> skuCaptor =
        org.mockito.ArgumentCaptor.forClass(String.class);

verify(gateway, times(2)).fetch(skuCaptor.capture());

assertEquals(
        java.util.List.of("BOOK-01", "BOOK-01"),
        skuCaptor.getAllValues());
~~~

Đây chỉ là minh họa kỹ thuật capture nhiều lời gọi. Trong ví dụ một SKU đơn giản, `verify(gateway, times(2)).fetch("BOOK-01")` đã đủ rõ. Captor hữu ích hơn khi cần kiểm tra nhiều trường của một request được SUT tạo bên trong.

### 12.2. Chỉ kiểm tra tương tác quan trọng

Các câu hỏi giúp giới hạn test:

- **Có giới hạn số lần retry thật không?** Nếu có, verify số lần gọi phù hợp.
- **Có yêu cầu trả đúng giá trị sau khi lỗi được phục hồi không?** Nếu có, assert giá trị SUT trả.
- **Có yêu cầu không retry lỗi không thể phục hồi không?** Nếu có, test ngoại lệ và số lần gọi một.
- **Thứ tự gọi hai helper nội bộ có phải yêu cầu nghiệp vụ không?** Nếu không, tránh verify thứ tự đó.

Một test tốt kết hợp **đầu ra** và một số tương tác ở ranh giới với mục đích rõ ràng; không cần mô tả toàn bộ cách service vận hành từng dòng code.

## 13. Những lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Lần gọi thứ ba vẫn trả giá trị thứ hai | Mockito lặp lại phản hồi cuối sau khi hết chuỗi | Đó là hành vi đúng; khai báo phần tử thứ ba nếu cần khác |
| Lần thứ ba tiếp tục ném cùng ngoại lệ | `thenThrow` là phản hồi cuối | Thêm `thenReturn` phía sau nếu muốn mô phỏng phục hồi |
| Service nhận `null` ngoài dự kiến | SKU không khớp stub, hoặc chưa stub | Kiểm tra tham số thực tế và matcher; không dùng `any()` để che lỗi |
| Kết quả thay đổi giữa các test | Dùng chung trạng thái/mocks ngoài vòng đời test | Tạo mock và cấu hình chuỗi riêng cho từng test |
| Test pass dù service retry quá nhiều | Chỉ assert loại ngoại lệ; phản hồi cuối lặp lại | Verify số lần gọi khi ngân sách retry là hợp đồng |
| `UnnecessaryStubbingException` | Stub không được gọi trong nhánh đang chạy | Bỏ stub thừa; tránh `lenient()` đại trà |
| `InvalidUseOfMatchersException` | Trộn matcher và tham số thô | Dùng `eq(...)` cho các tham số còn lại |
| `thenReturn` không dùng được | Phương thức trả `void` hoặc kiểu giá trị không tương thích | Với `void` dùng `doThrow` hoặc verify; với giá trị thì stub đúng kiểu |
| Thiết lập stub mới bỗng ném lỗi | Stub cũ của chính lời gọi đó có `thenThrow` | Dùng `doReturn(...).when(...)` khi cần thay |
| Spy chạy phương thức thật lúc khai báo stub | `when(spy.method())` có thể gọi code thật | Cân nhắc `doReturn` / `doThrow` hoặc dùng mock |
| Lỗi checked exception khi stub | Phương thức không cho phép loại ngoại lệ đó | Kiểm tra chữ ký `throws` và hợp đồng lỗi |
| Test chạy chậm hoặc không ổn định | Retry dùng thời gian/mạng thật trong unit test | Stub gateway, cô lập clock/scheduler và tránh sleep thật |

### 13.1. Không giả định strict stubbing kiểm tra từng phần tử của chuỗi

`MockitoExtension` với strict stubbing có thể phát hiện **một stubbing hoàn toàn không được sử dụng**. Tuy nhiên, đừng suy luận rằng việc test không tiêu thụ phần tử thứ ba trong `thenReturn(a, b, c)` chắc chắn sẽ tự phát sinh lỗi “unused stubbing” cho phần tử đó. Một chuỗi vẫn thuộc cùng quy tắc stubbing; muốn xác minh ngân sách gọi hoặc nhánh dừng sớm, hãy dùng assertion/verification nghiệp vụ tương ứng.

### 13.2. Đừng dùng thứ tự phản hồi để mô phỏng dữ liệu phức tạp không cần thiết

Nếu test cần nhiều SKU với giá khác nhau, nên stub theo **đối số SKU**. Nếu test muốn chứng minh cơ chế retry, nên stub theo **lần gọi liên tiếp**. Trộn hai mục đích mà không giải thích sẽ làm test khó đọc và khó bảo trì.

Với luồng có nhiều trạng thái nghiệp vụ phức tạp, một **fake có trạng thái** hoặc một đối tượng điều khiển được đầu vào có thể dễ hiểu hơn chuỗi hàng chục phản hồi.

## 14. Bài tập thực hành

### Bài 1 — Dự đoán từng lượt gọi

Với cấu hình:

~~~java
when(gateway.fetch("BOOK-01"))
        .thenReturn(first)
        .thenThrow(new CatalogTemporaryException("E"))
        .thenReturn(second);
~~~

Hãy ghi kết quả của các lượt gọi 1, 2, 3, 4, 5 trước khi chạy thử. Giải thích vì sao lượt 4 không tự quay lại `first`.

### Bài 2 — Retry thành công ở lần thứ ba

Thêm test vào `ProductCatalogServiceTest`: lần một và hai ném `CatalogTemporaryException`, lần ba trả `expected`. Gọi `loadWithRetry("BOOK-01", 3)`, assert kết quả và dùng `verify(gateway, times(3))`.

### Bài 3 — Không vượt ngân sách retry

Stub ba lần liên tiếp đều ném lỗi, nhưng đặt `maxAttempts = 2`. Dự đoán ngoại lệ được truyền ra, kiểm tra số lần gọi và giải thích vì sao phản hồi thứ ba không được tiêu thụ.

### Bài 4 — Lỗi không được retry

Thêm một lỗi `IllegalArgumentException` do gateway ném ra, rồi kiểm tra service truyền lỗi ra ngay và gọi `fetch` đúng một lần. Điều này có thể khác chính sách production, nhưng phản ánh hợp đồng `catch` hiện tại.

### Bài 5 — Stubbing theo đối số khác với theo lượt gọi

Khai báo chuỗi hai phản hồi cho `BOOK-01`, một phản hồi độc lập cho `PEN-02`. Gọi theo thứ tự `BOOK-01`, `PEN-02`, `BOOK-01`, `BOOK-01`. Dự đoán cả bốn kết quả và giải thích cách mỗi quy tắc được áp dụng.

### Bài 6 — Dừng sớm khi thành công

Stub `thenReturn(snapshot).thenThrow(new CatalogTemporaryException("Should not run"))`; gọi `loadWithRetry("BOOK-01", 3)`, assert kết quả và verify gateway chỉ được gọi một lần. Giải thích vì sao đoạn test không cần cố tiêu thụ lỗi thứ hai.

### Bài 7 — So sánh mock, fake và spy

Thử viết một fake `ProductGateway` cho phép cấu hình danh sách phản hồi trong bộ nhớ. So sánh mức rõ ràng của fake với `thenReturn` / `thenThrow` cho kịch bản retry hai lần. Chỉ cân nhắc spy khi bạn thực sự cần chạy hành vi thật của fake và đồng thời theo dõi lời gọi.

## 15. Checklist cuối bài

- [ ] Phân biệt `thenReturn(a, b)` với việc khai báo lại `when(...).thenReturn(...)` hai lần.
- [ ] Biết **phản hồi cuối được lặp lại** sau khi dùng hết chuỗi.
- [ ] Biết `thenThrow` có thể đứng trước, giữa hoặc sau `thenReturn`.
- [ ] Giải thích được vì sao lời gọi với tham số không khớp không tiêu thụ chuỗi mong muốn.
- [ ] Dùng `MockitoExtension` và stub chỉ các phản hồi nhánh test cần.
- [ ] Đã viết test retry thành công, hết lượt thử và dừng sớm.
- [ ] Dùng `verify(times(n))` khi số lần gọi là phần quan trọng của quy tắc retry.
- [ ] Không nhầm `thenThrow` trên phương thức có giá trị trả về với `doThrow` dành cho `void`.
- [ ] Biết rủi ro của `when(spy.method())` và cách dùng nhóm `doReturn` khi cần.
- [ ] Không phụ thuộc vào phản hồi mặc định của mock hay dùng matcher rộng để che lỗi.
- [ ] Hiểu rằng unit test có mock không thay thế integration/contract test với API và hạ tầng thật.

**Ghi nhớ:** chuỗi `thenReturn` / `thenThrow` là công cụ để thiết lập kịch bản **phản hồi qua các lượt gọi** của phụ thuộc. Test vẫn phải chạy logic thật của SUT và assert hành vi nghiệp vụ; chỉ verify những tương tác cần thiết để bảo vệ đúng hợp đồng, nhất là giới hạn retry và dừng sớm.

