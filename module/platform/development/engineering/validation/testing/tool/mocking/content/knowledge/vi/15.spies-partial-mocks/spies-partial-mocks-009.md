# Rủi ro khi spy thực hiện truy cập mạng, cơ sở dữ liệu hoặc tệp

## 1. Tình huống: bài test tưởng dùng mock nhưng vẫn tạo I/O thật

Bạn muốn kiểm thử một lớp Java đọc tệp cấu hình. Vì chỉ muốn thay thế giá trị đọc, bạn tạo Mockito spy rồi viết:

~~~java
FileBackedTemplateReader readerSpy =
        spy(new FileBackedTemplateReader(path));

when(readerSpy.load())
        .thenReturn("TEMPLATE_FOR_TEST");
~~~

Nhìn giống một lệnh stub quen thuộc, nhưng **`readerSpy.load()` có thể chạy phương thức thật ngay khi thiết lập stubbing**. Nếu method thật đọc tệp, nó sẽ truy cập đĩa. Nếu nó dùng HTTP client, nó có thể gửi request. Nếu nó truy vấn JDBC, nó có thể chạm cơ sở dữ liệu.

Hậu quả có thể là:

- Test thất bại khi chưa tới bước **Act** vì tệp hoặc database chưa có.
- Test chạy chậm, treo do timeout mạng hoặc phụ thuộc vào VPN.
- Test tự ý tạo/sửa tệp và dữ liệu ngoài dự kiến.
- Test pass trên máy một người nhưng fail trong CI vì môi trường khác.
- Một thao tác không idempotent bị thực hiện **thêm một lần** ngay lúc thiết lập stub.
- Việc dùng `verify` và `ArgumentCaptor` khiến test trông có vẻ đơn vị, dù I/O thật vẫn xảy ra.

**Cốt lõi:** spy là **partial mock** có thể chạy code thật. Nó không phải hàng rào cô lập I/O.

Bài học thuộc chương **Spy và mock một phần** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, tập trung thực hành test double và Mockito để cô lập phụ thuộc trong unit test Java, phân biệt mock, stub, fake, spy, và kiểm tra tương tác vừa đủ để tránh test dễ vỡ khi refactor.

Sau bài học, bạn có thể:

1. Giải thích cách spy khác mock và vì sao `when(spy.method())` có thể tạo tác dụng phụ.
2. Nhận diện các rủi ro riêng của HTTP, JDBC, tệp, constructor và các phương thức chưa stub.
3. Dùng `doReturn`, `doThrow`, `doAnswer` đúng ngữ cảnh nhưng không ngộ nhận rằng chúng làm **toàn bộ spy** trở nên an toàn.
4. Viết test minh họa an toàn bằng `@TempDir`, không chạm mạng hay cơ sở dữ liệu thật.
5. Thiết kế test tốt hơn bằng **dependency injection** và `@Mock` trên các cổng I/O.
6. Biết khi nào một fake in-memory hoặc một spy trên logic thuần là phù hợp.
7. Tránh biến kiểm thử thành bản sao chi tiết nội bộ của implementation.

## 2. Phân biệt mock, stub, fake, spy và partial mock

Các thuật ngữ test double trả lời những câu hỏi khác nhau: *đối tượng thay thế làm gì?* và *test muốn kiểm tra điều gì?*

| Loại / vai trò | Ý nghĩa trong unit test | Nguy cơ I/O |
| --- | --- | --- |
| **Mock Mockito thông thường** | Đối tượng được Mockito tạo; phương thức chưa stub dùng phản hồi mặc định | Bản thân method mock không tự gọi implementation thật |
| **Stub** | Một đối tượng hoặc hành vi được cấu hình để trả dữ liệu đã biết, chẳng hạn `thenReturn` | Phụ thuộc bản chất đối tượng; stub trên spy cần cẩn thận |
| **Fake** | Implementation giản lược có hành vi thật trong bộ nhớ, ví dụ repository in-memory | Thường thấp nếu fake không dùng tài nguyên ngoài |
| **Spy Mockito** | Bọc/cấu hình một instance và mặc định chạy phương thức thật khi chưa stub | **Cao** nếu method thật làm I/O |
| **Partial mock** | Chỉ thay một số method, để những method còn lại chạy thật | **Cao** khi đường chạy thật chạm mạng/DB/tệp |

Ví dụ:

~~~java
RateClient mockClient = mock(RateClient.class);
// mockClient.rateFor(...) chưa stub thường trả null.

FileBackedTemplateReader readerSpy =
        spy(new FileBackedTemplateReader(path));
// readerSpy.load() chưa stub sẽ chạy logic đọc tệp thật.
~~~

Spy có thể hữu ích khi bạn đang làm việc với mã legacy hoặc một object có phần hành vi thuần muốn giữ lại. Nhưng **spy trên đối tượng chứa I/O không tương đương với thay thế phụ thuộc bằng mock**.

### 2.1. Một spy thường giữ bản sao trạng thái, không phải lớp proxy chuyển mọi thao tác về object gốc

Với:

~~~java
CounterService original = new CounterService();
CounterService counterSpy = spy(original);
~~~

Mockito thông thường tạo spy dựa trên trạng thái hiện tại của `original`, **không nên giả định** spy luôn ủy quyền cho đúng instance `original` để chia sẻ mọi thay đổi trạng thái. Nếu test sửa `original` sau khi tạo spy rồi chờ `counterSpy` thấy thay đổi, test có thể sai.

Khi cần kiểm tra trạng thái, đọc từ đúng object mà SUT đang sử dụng. Với tài nguyên ngoài, vấn đề còn nghiêm trọng hơn: copy reference đến `Connection`, `HttpClient` hay `Path` **không làm tài nguyên được cô lập**.

### 2.2. Mock một phần không có nghĩa là ít rủi ro hơn

Một test chỉ stub đúng **một** method của spy, nhưng SUT có thể gọi năm method khác. Một method chưa stub có thể ghi file, cập nhật DB hoặc tạo HTTP request. Số method được stub ít **không** đảm bảo số tác dụng phụ thật ít.

Hãy bắt đầu từ câu hỏi: **Đường gọi nào có thể đi từ SUT tới thế giới bên ngoài?** Đây mới là tiêu chí xác định vị trí cô lập.

## 3. Vì sao when(spy.method()).thenReturn(...) gọi code thật?

Xem hai biểu thức:

~~~java
when(mockClient.rateFor("VND"))
        .thenReturn(new BigDecimal("24000"));
~~~

~~~java
when(spyClient.rateFor("VND"))
        .thenReturn(new BigDecimal("24000"));
~~~

Trong cú pháp Java, đối số của `when(...)` phải được **đánh giá trước khi `when` được gọi**. Trên mock thông thường, việc gọi method được Mockito điều khiển và không cần thực thi implementation gốc. Nhưng trên spy, khi method chưa được stub, Mockito có thể **gọi implementation thật**.

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant Spy as Spy của client
    participant Real as Method thật
    participant IO as HTTP / DB / File

    T->>Spy: Đánh giá spy.fetch(...) trong when(...)
    Spy->>Real: Thực thi method thật
    Real->>IO: Truy cập tài nguyên bên ngoài
    IO-->>Real: Dữ liệu hoặc lỗi
    Real-->>Spy: Giá trị hoặc exception
    Spy-->>T: Giá trị để đăng ký stubbing
    T->>Spy: thenReturn(testValue)
    Note over T,Spy: I/O có thể đã xảy ra trước khi test Act
~~~

Nếu method thật ném lỗi, `thenReturn(...)` thậm chí **chưa có cơ hội được chạy**.

### 3.1. Không chỉ đọc: method thật còn có thể ghi dữ liệu

Ví dụ minh họa một lớp legacy:

~~~java
class LegacyOrderStore {
    long save(Order order) {
        // Code thật ghi đơn hàng vào cơ sở dữ liệu.
        return insertIntoDatabase(order);
    }
}
~~~

Viết:

~~~java
when(spyStore.save(order)).thenReturn(100L);
~~~

có thể kích hoạt thao tác `insertIntoDatabase(order)` trong giai đoạn Arrange. Sau đó SUT còn có thể gọi lại `save`, dẫn tới trạng thái khó dự đoán. Đây không phải test cô lập và có thể làm dữ liệu test bị trùng, bị ghi lên môi trường sai hoặc gây lỗi khóa/constraint.

Trong code review, bất cứ lệnh `when(spy.someMethod(...))` nào liên quan I/O nên được xem là tín hiệu kiểm tra lại thiết kế test.

## 4. Ba nhóm rủi ro: mạng, cơ sở dữ liệu, tệp

| Phụ thuộc thật nằm trong spy | Rủi ro khi method thật chạy | Biểu hiện thường gặp |
| --- | --- | --- |
| HTTP, RPC, message broker | Request thật, timeout, auth, rate limit, gửi trùng, ghi sự kiện | Test phụ thuộc internet/VPN và môi trường |
| JDBC, ORM, repository | Mở kết nối, transaction, đọc/ghi dữ liệu, lock, conflict | Test đụng DB không mong muốn hoặc thay đổi dữ liệu |
| File, filesystem, stream | Đọc/ghi/xóa tệp, thay permission, giữ file handle, đụng đường dẫn thật | Test pass trên máy phát triển nhưng fail trên CI |
| Constructor / khởi tạo object | Tạo socket, mở file hoặc connection **trước khi** `spy(...)` được thiết lập | Chưa stubbing đã có tác dụng phụ |
| Unstubbed method trên spy | Tất cả code thật nằm trên đường gọi đó đều có thể chạy | Test tưởng chỉ dùng giá trị fake nhưng vẫn chạm I/O |
| `doCallRealMethod` hoặc `CALLS_REAL_METHODS` | Chủ động cho method thật chạy trong một phần test | I/O không mong muốn hoặc field chưa khởi tạo |

### 4.1. Truy cập mạng

Một phương thức có tên tưởng vô hại như `fetchPrice` có thể dùng `HttpClient.send` hoặc thư viện HTTP. Khi bị gọi trong stubbing trên spy, nó có thể thực hiện request thật **trước khi test bắt đầu gọi SUT**.

Ví dụ chỉ để nhận diện rủi ro, không chạy trong unit test:

~~~java
// Minh họa một method có I/O: httpClient là client thật.
BigDecimal fetchRate(String currency) {
    // Có thể gọi HTTP, timeout hoặc ném lỗi mạng.
    return remoteApiClient.getRate(currency);
}

// Nguy hiểm nếu remoteApiClient truy cập máy chủ thật:
when(spyRates.fetchRate("VND")).thenReturn(new BigDecimal("24000"));
~~~

Kể cả GET thường được xem là truy vấn, nó vẫn có thể gây rate limit, tăng số request bị tính phí hoặc tác động lên metric/log của hệ thống ngoài. Với POST thanh toán hay phát sự kiện, nguy cơ nghiêm trọng hơn.

### 4.2. Truy cập cơ sở dữ liệu

Repository thật có thể mở connection và truy vấn khi `findById` chạy. Với thao tác `save`, tác dụng phụ còn là ghi dữ liệu.

~~~java
// Không chạy trên DB thật trong unit test.
when(spyRepository.findById("ORD-42"))
        .thenReturn(Optional.of(order));
~~~

Nếu `findById` trên spy chạy thật, test phụ thuộc schema, migration, dữ liệu và transaction hiện có. Từ đó test có thể trông như pass nhưng thực chất đang dựa vào trạng thái DB trên máy người viết.

Một phương thức `@Transactional` hoặc ORM session có proxy riêng cũng có thể chịu các quy tắc riêng về lifecycle. Mockito spy không thay thế việc dựng transaction test có kiểm soát.

### 4.3. Truy cập hệ thống tệp

~~~java
// FileBackedTemplateReader.load() dùng Files.readString(...) thật.
when(readerSpy.load()).thenReturn("TEMPLATE_FOR_TEST");
~~~

Việc đọc có thể thất bại vì tệp không tồn tại. Với method ghi, việc thiết lập stub có thể ghi dữ liệu ra đĩa. Các lỗi path separator, permission, encoding và lock khiến test kém ổn định giữa Windows/Linux.

**Giải pháp:** nếu chủ đích kiểm tra filesystem thật, dùng một **integration test giới hạn trong thư mục tạm**; nếu chủ đích kiểm tra logic nghiệp vụ, mock một `TemplateReader` interface hoặc dùng fake in-memory.

## 5. doReturn, doThrow, doAnswer: tránh gọi code thật khi cấu hình

Mockito cung cấp nhóm cú pháp `doXxx().when(spy).method(...)` để thiết lập stubbing **không cần thực thi method thật tại thời điểm khai báo**.

### 5.1. doReturn cho method có giá trị trả về

~~~java
doReturn(new BigDecimal("24000"))
        .when(spyRates)
        .fetchRate("VND");
~~~

Ý nghĩa: khi lời gọi `fetchRate("VND")` phù hợp xảy ra sau đó, spy trả giá trị test đã đặt; **lúc setup**, Mockito không gọi method thật để lấy kết quả.

### 5.2. doThrow để mô phỏng lỗi

~~~java
doThrow(new IllegalStateException("Rate service unavailable"))
        .when(spyRates)
        .fetchRate("VND");
~~~

Lời gọi phù hợp sẽ ném lỗi đã khai báo mà không phải gọi remote service thật. Với checked exception, Mockito vẫn kiểm tra ngoại lệ có phù hợp với chữ ký method hay không.

### 5.3. doAnswer khi cần hành vi tùy chỉnh

~~~java
doAnswer(invocation -> {
    String currency = invocation.getArgument(0, String.class);
    return "VND".equals(currency)
            ? new BigDecimal("24000")
            : BigDecimal.ONE;
}).when(spyRates).fetchRate(anyString());
~~~

`doAnswer` là một callback chạy khi mock/spy nhận lời gọi khớp, thay vì gọi logic thật. Nó có thể tính giá trị từ đối số hoặc lưu snapshot phục vụ test. Khi đã dùng matcher ở một lời gọi có nhiều tham số, các tham số còn lại cũng phải dùng matcher.

### 5.4. doNothing cho phương thức void

~~~java
doNothing()
        .when(spyAudit)
        .writeAudit(anyString());
~~~

Nếu `writeAudit` là `void` và implementation thật ghi file/DB, `doNothing` ngăn method thật chạy cho lời gọi phù hợp. Với mock `void` thông thường, `doNothing` thường thừa vì hành vi mặc định đã không làm gì.

### 5.5. Bảng so sánh các cú pháp

| Cú pháp | Nguy cơ chạy real method **khi stub** | Khi lời gọi phù hợp xảy ra |
| --- | --- | --- |
| `when(spy.fetch()).thenReturn(v)` | **Có** nếu method chưa stub | Trả `v` |
| `doReturn(v).when(spy).fetch()` | Không gọi implementation thật để cấu hình | Trả `v` |
| `doThrow(e).when(spy).fetch()` | Không gọi implementation thật để cấu hình | Ném `e` |
| `doAnswer(a).when(spy).fetch()` | Không gọi implementation thật để cấu hình | Chạy callback `a` |
| `doNothing().when(spy).voidMethod()` | Không gọi implementation thật để cấu hình | Bỏ qua thân `voidMethod` |
| Gọi method **chưa stub** trên spy | Không liên quan setup | **Có thể chạy method thật** |
| `doCallRealMethod().when(spy).method()` | Không cần gọi khi setup | **Cố ý chạy method thật** khi invocation |

**Giới hạn quan trọng:** `doReturn` chỉ chặn method/bộ đối số đã stub. Nó **không** chặn constructor trước đó, method khác, overload khác, hoặc một lời gọi với đối số không khớp. Spy vẫn cần được đánh giá như một object có thể chạy I/O.

## 6. Thực hành an toàn: minh họa bằng tệp tạm, không truy cập dữ liệu thật

Để quan sát chính xác hiện tượng `when(spy.load())`, ta dùng một lớp đọc tệp nhỏ và JUnit Jupiter `@TempDir`. Test **không cần mạng, không cần DB**, và chỉ thao tác trong vùng tệp tạm của test.

### 6.1. Lớp FileBackedTemplateReader

Đặt vào `src/main/java/com/example/invoices/FileBackedTemplateReader.java`:

~~~java
package com.example.invoices;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;

public class FileBackedTemplateReader {
    private final Path templatePath;
    private int realReads;

    public FileBackedTemplateReader(Path templatePath) {
        // Constructor chỉ nhận path; KHÔNG đọc tệp ở đây.
        this.templatePath = Objects.requireNonNull(templatePath);
    }

    public String load() {
        realReads++;
        return readText(templatePath);
    }

    public String loadMetadata() {
        realReads++;
        return readText(templatePath.resolveSibling("metadata.txt"));
    }

    public int realReads() {
        return realReads;
    }

    private String readText(Path path) {
        try {
            return Files.readString(path, StandardCharsets.UTF_8);
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    }
}
~~~

`realReads` tăng mỗi lần chạy thân method `load` hoặc `loadMetadata` thật. Nó là bộ đếm quan sát cho ví dụ, không phải logic production được khuyến khích thêm chỉ để phục vụ unit test.

### 6.2. JUnit 5: bốn tình huống quan trọng

Đặt vào `src/test/java/com/example/invoices/FileBackedTemplateReaderTest.java`:

~~~java
package com.example.invoices;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class FileBackedTemplateReaderTest {
    @Test
    void whenOnSpyReadsRealFileDuringSetup(@TempDir Path dir)
            throws IOException {
        Path file = dir.resolve("template.txt");
        Files.writeString(file, "REAL", StandardCharsets.UTF_8);

        FileBackedTemplateReader readerSpy =
                spy(new FileBackedTemplateReader(file));

        // Chưa gọi SUT, nhưng load() thật đã đọc tệp.
        when(readerSpy.load()).thenReturn("STUBBED");

        assertEquals(1, readerSpy.realReads());
        assertEquals("STUBBED", readerSpy.load());
        assertEquals(1, readerSpy.realReads());
    }

    @Test
    void whenOnSpyFailsIfRealFileIsMissing(@TempDir Path dir) {
        Path missing = dir.resolve("missing.txt");

        FileBackedTemplateReader readerSpy =
                spy(new FileBackedTemplateReader(missing));

        assertThrows(
                UncheckedIOException.class,
                () -> when(readerSpy.load()).thenReturn("STUBBED"));

        // Phương thức thật đã thử đọc và ném lỗi ở setup.
        assertEquals(1, readerSpy.realReads());
    }

    @Test
    void doReturnDoesNotReadMissingFile(@TempDir Path dir) {
        Path missing = dir.resolve("missing.txt");

        FileBackedTemplateReader readerSpy =
                spy(new FileBackedTemplateReader(missing));

        doReturn("STUBBED").when(readerSpy).load();

        // Không có lượt đọc thật trong bước cấu hình.
        assertEquals(0, readerSpy.realReads());
        assertEquals("STUBBED", readerSpy.load());
        assertEquals(0, readerSpy.realReads());
    }

    @Test
    void unstubbedMethodStillPerformsRealIO(@TempDir Path dir) {
        Path missing = dir.resolve("missing.txt");

        FileBackedTemplateReader readerSpy =
                spy(new FileBackedTemplateReader(missing));

        doReturn("STUBBED").when(readerSpy).load();

        // loadMetadata() KHÔNG được stub: vẫn gọi Files.readString.
        assertThrows(
                UncheckedIOException.class,
                readerSpy::loadMetadata);

        assertEquals(1, readerSpy.realReads());
    }
}
~~~

### 6.3. Giải thích bốn kết quả

| Test | Khi thiết lập stubbing | Khi thực thi hành vi | Bài học |
| --- | --- | --- | --- |
| `whenOnSpyReadsRealFileDuringSetup` | `load()` thật đã đọc tệp tạm | Lời gọi sau trả dữ liệu stub | `when` không tránh I/O lúc Arrange |
| `whenOnSpyFailsIfRealFileIsMissing` | `load()` thật ném `UncheckedIOException` | Không tới phần Act dự kiến | Setup có thể thất bại trước cả test nghiệp vụ |
| `doReturnDoesNotReadMissingFile` | Không chạy `load()` thật | Lời gọi khớp trả `STUBBED` | `doReturn` an toàn hơn cho stub method trên spy |
| `unstubbedMethodStillPerformsRealIO` | `load` được stub an toàn | `loadMetadata` vẫn đọc tệp thật và ném lỗi | Spy **không** được cô lập toàn bộ |

Ví dụ này thực hiện việc đọc chỉ trên đường dẫn tạm do JUnit cấp. **Không thay path bằng tệp cấu hình người dùng, tệp hệ thống hay kho dữ liệu thật** chỉ để thử lại hiện tượng.

### 6.4. Vì sao đây là minh họa, không phải lựa chọn mặc định để test logic nghiệp vụ?

Nếu mục tiêu bài test là xác minh `FileBackedTemplateReader` đọc đúng UTF-8, việc dùng tệp tạm và gọi **object thật** đã đủ — không cần spy. Nếu mục tiêu là kiểm tra dịch vụ ghép nội dung từ template, không nên kéo thao tác đọc tệp thật vào test service. Hãy đưa `TemplateReader` vào constructor rồi mock interface đó.

Spy ở đây chỉ phục vụ **thí nghiệm về hành vi Mockito**, không phải lời khuyên thêm spy vào mọi test có tệp.

## 7. Thiết kế tốt hơn: cô lập HTTP, DB và filesystem bằng ba interface

Một dịch vụ tạo hóa đơn có thể cần:

- `RateClient`: lấy tỷ giá qua API bên ngoài.
- `InvoiceRepository`: ghi hóa đơn vào cơ sở dữ liệu.
- `ReceiptWriter`: xuất biên nhận ra tệp.

Thay vì spy từng implementation `HttpRateClient`, `JdbcInvoiceRepository`, `FileReceiptWriter`, ta cho service phụ thuộc vào **interface** và dùng Mockito mock ở những ranh giới đó.

### 7.1. Mã Java production cần kiểm thử

Đặt vào `src/main/java/com/example/invoices/InvoiceService.java`:

~~~java
package com.example.invoices;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public final class InvoiceService {
    private final RateClient rates;
    private final InvoiceRepository repository;
    private final ReceiptWriter receipts;

    public InvoiceService(
            RateClient rates,
            InvoiceRepository repository,
            ReceiptWriter receipts) {
        this.rates = Objects.requireNonNull(rates);
        this.repository = Objects.requireNonNull(repository);
        this.receipts = Objects.requireNonNull(receipts);
    }

    public Invoice issue(
            String invoiceId, String currency, BigDecimal amountUsd) {

        if (invoiceId == null || invoiceId.isBlank()
                || currency == null || currency.isBlank()
                || amountUsd == null || amountUsd.signum() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid invoice request");
        }

        BigDecimal rate = Objects.requireNonNull(
                rates.rateFor(currency), "Rate is required");

        BigDecimal converted = amountUsd.multiply(rate)
                .setScale(2, RoundingMode.HALF_UP);

        Invoice invoice = new Invoice(
                invoiceId, currency, converted);

        repository.save(invoice);
        receipts.write(invoice);
        return invoice;
    }
}

record Invoice(
        String invoiceId,
        String currency,
        BigDecimal convertedAmount) {}

interface RateClient {
    BigDecimal rateFor(String currency);
}

interface InvoiceRepository {
    void save(Invoice invoice);
}

interface ReceiptWriter {
    void write(Invoice invoice);
}
~~~

Đây là ví dụ dạy cô lập phụ thuộc, không phải quy trình tài chính production: nếu ghi tệp sau khi lưu DB thất bại, ứng dụng thật cần chính sách nhất quán và bù trừ riêng. Chúng ta không mô phỏng toàn bộ giao dịch phân tán trong một unit test.

### 7.2. Test JUnit Jupiter với mock tại ranh giới

Đặt vào `src/test/java/com/example/invoices/InvoiceServiceTest.java`:

~~~java
package com.example.invoices;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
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
class InvoiceServiceTest {
    @Mock RateClient rates;
    @Mock InvoiceRepository repository;
    @Mock ReceiptWriter receipts;

    private InvoiceService service;

    @BeforeEach
    void setUp() {
        service = new InvoiceService(rates, repository, receipts);
    }

    @Test
    void convertsAndRequestsSaveAndReceiptWrite() {
        when(rates.rateFor("VND"))
                .thenReturn(new BigDecimal("24000"));

        Invoice result = service.issue(
                "INV-7", "VND", new BigDecimal("10.00"));

        Invoice expected = new Invoice(
                "INV-7",
                "VND",
                new BigDecimal("240000.00"));

        assertEquals(expected, result);
        verify(repository).save(expected);
        verify(receipts).write(expected);
    }

    @Test
    void invalidRequestDoesNotTouchAnyIOBoundary() {
        assertThrows(
                IllegalArgumentException.class,
                () -> service.issue(
                        "INV-7", "VND", BigDecimal.ZERO));

        verifyNoInteractions(rates, repository, receipts);
    }

    @Test
    void repositoryFailurePreventsReceiptWrite() {
        when(rates.rateFor("VND"))
                .thenReturn(new BigDecimal("24000"));

        doThrow(new IllegalStateException("DB unavailable"))
                .when(repository)
                .save(any(Invoice.class));

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.issue(
                        "INV-7", "VND", new BigDecimal("10.00")));

        assertEquals("DB unavailable", error.getMessage());
        verifyNoInteractions(receipts);
    }
}
~~~

Ở các test này, **không có instance** của HTTP client, JDBC repository hay file writer thật. Cả ba collaborator do Mockito tạo. Vì vậy các lời gọi từ SUT chỉ chạy trong bộ nhớ test, không cần API key, database, filesystem hoặc service hạ tầng.

### 7.3. Assertion và verify cần kiểm tra gì?

- `assertEquals(expected, result)`: hóa đơn tính đúng số tiền.
- `verify(repository).save(expected)`: SUT yêu cầu lưu đúng dữ liệu.
- `verify(receipts).write(expected)`: SUT yêu cầu tạo biên nhận đúng dữ liệu.
- `verifyNoInteractions(...)`: dữ liệu không hợp lệ không chạm bất kỳ ranh giới I/O.
- `verifyNoInteractions(receipts)` trong nhánh DB lỗi: không ghi biên nhận khi lưu DB không thành công.

Đây là những tương tác có ý nghĩa nghiệp vụ. Không cần `verifyNoMoreInteractions` trên mọi mock hoặc kiểm chứng thứ tự của các phép tính thuần. Nếu quy tắc nghiệp vụ đòi hỏi **lưu trước khi xuất biên nhận**, có thể dùng `InOrder(repository, receipts)`; chỉ thêm khi thứ tự là hợp đồng thật.

## 8. Constructor, setter và trạng thái bên trong spy cũng có thể gây I/O

Dùng `doReturn` không đảm bảo bạn đã tránh mọi tác dụng phụ. Ví dụ:

~~~java
// Trong class legacy: constructor chủ động mở kết nối.
class LegacyDbClient {
    LegacyDbClient() {
        connectToDatabase();  // Có thể chạm DB ngay tại đây.
    }

    String load(String id) {
        return queryDatabase(id);
    }
}
~~~

Code:

~~~java
LegacyDbClient clientSpy = spy(new LegacyDbClient());
doReturn("TEST").when(clientSpy).load("A-1");
~~~

**Không an toàn:** `new LegacyDbClient()` đã gọi constructor trước khi Mockito nhận instance để spy. `doReturn` chỉ áp dụng sau thời điểm đó.

Tương tự, một setter tưởng để chuẩn bị test có thể kết nối thật:

~~~java
spyClient.setEndpoint("https://remote.example");
~~~

Nếu setter thực hiện ping hoặc khởi tạo kết nối, vì chưa stub nó nên code thật vẫn chạy.

### 8.1. Không giả định lifecycle/transaction của spy giống mock

Một spy được tạo từ repository có `Connection`, `EntityManager` hoặc client có thread nội bộ có thể giữ reference đến tài nguyên thật. Tự tạo spy không mở “database giả” hay thay thế transaction manager. Nếu mục đích là unit test, nên inject mock/fake ở **cổng tương tác**, thay vì spy trực tiếp object hạ tầng.

### 8.2. Lưu ý về mock dùng CALLS_REAL_METHODS

Mockito hỗ trợ cấu hình gọi implementation thật mặc định:

~~~java
LegacyDbClient partial =
        mock(LegacyDbClient.class, CALLS_REAL_METHODS);
~~~

Đây **không phải** cách an toàn để tránh constructor I/O rồi vẫn kiểm thử repository: method thật có thể chạy trên một instance chưa được khởi tạo đầy đủ theo quy trình thông thường và chạm vào các field null hoặc tài nguyên ngoài.

Mock một phần cần được cân nhắc cẩn thận vì nó trộn hành vi stub với code thật. Với I/O boundary, **mock interface thuần** thường dễ hiểu và ít rủi ro hơn.

## 9. Đừng dùng spy để test chính SUT khi có thể thay collaborator

Một dấu hiệu thiết kế test khó bảo trì:

~~~java
OrderService serviceSpy = spy(realService);

doReturn(BigDecimal.TEN)
        .when(serviceSpy)
        .callExternalPriceApi("BOOK-1");

serviceSpy.placeOrder(request);
~~~

Test này buộc biết `placeOrder` sẽ gọi một method nội bộ có tên `callExternalPriceApi`. Nếu refactor tách lớp khác, đổi tên method hoặc chuyển qua một API mới nhưng hợp đồng nghiệp vụ vẫn đúng, test có thể vỡ.

Thiết kế dễ kiểm thử hơn:

~~~java
interface PriceGateway {
    BigDecimal priceFor(String sku);
}

final class OrderService {
    private final PriceGateway prices;

    OrderService(PriceGateway prices) {
        this.prices = prices;
    }

    BigDecimal total(String sku, int quantity) {
        return prices.priceFor(sku)
                .multiply(BigDecimal.valueOf(quantity));
    }
}
~~~

Test chỉ mock `PriceGateway`, còn `OrderService` chạy code thật:

~~~java
PriceGateway prices = mock(PriceGateway.class);
when(prices.priceFor("BOOK-1")).thenReturn(new BigDecimal("15.00"));

OrderService service = new OrderService(prices);

assertEquals(
        new BigDecimal("30.00"),
        service.total("BOOK-1", 2));
~~~

**Lợi ích:** không cần biết service gọi helper nào bên trong. Bài test bảo vệ **kết quả và ranh giới phụ thuộc**, nên vẫn ổn khi refactor logic nội bộ mà không đổi hợp đồng.

## 10. Khi nào spy vẫn có ích?

Không phải mọi spy đều cần tránh. Spy có thể hữu ích với một **đối tượng thuần**, không có I/O và có một method khó kiểm soát trong một hệ thống legacy.

Ví dụ một bộ tính có `baseAmount`, `serviceFee` và `total`:

~~~java
class LegacyAmountCalculator {
    BigDecimal baseAmount(BigDecimal price, int quantity) {
        return price.multiply(BigDecimal.valueOf(quantity));
    }

    BigDecimal serviceFee(BigDecimal subtotal) {
        return new BigDecimal("5.00");
    }

    BigDecimal total(BigDecimal price, int quantity) {
        BigDecimal subtotal = baseAmount(price, quantity);
        return subtotal.add(serviceFee(subtotal));
    }
}
~~~

Test minh họa:

~~~java
LegacyAmountCalculator calculator =
        spy(new LegacyAmountCalculator());

doReturn(BigDecimal.ZERO)
        .when(calculator)
        .serviceFee(any(BigDecimal.class));

BigDecimal result = calculator.total(
        new BigDecimal("12.00"), 2);

assertEquals(new BigDecimal("24.00"), result);
~~~

Ở đây `total` và `baseAmount` thật vẫn chạy; `serviceFee` được stub. Vì lớp **không chạm I/O**, rủi ro nhỏ hơn. Dù vậy, nếu `serviceFee` là một policy ổn định có thể trừu tượng hóa, inject một `FeePolicy` riêng thường giúp test rõ ràng và ít lệ thuộc implementation hơn.

### 10.1. Khi nào dùng fake thay spy?

Một fake repository in-memory:

~~~java
class InMemoryInvoiceRepository implements InvoiceRepository {
    private final List<Invoice> saved = new ArrayList<>();

    @Override
    public void save(Invoice invoice) {
        saved.add(invoice);
    }

    List<Invoice> savedInvoices() {
        return List.copyOf(saved);
    }
}
~~~

cho phép kiểm tra **trạng thái đã lưu** mà không cần verify mọi lời gọi. Với các thao tác đơn giản, fake có thể diễn đạt mục tiêu test trực tiếp hơn. Nó cũng an toàn nếu không cất reference tới file/db thật và không dùng trạng thái static chia sẻ giữa test.

Chỉ dùng fake khi chi phí bảo trì thấp và hành vi của fake không giả vờ mô phỏng chính xác mọi quy tắc khó của DB thật (transaction, isolation, locking, constraint). Những phần đó cần integration test.

## 11. Spy với phương thức void và tác dụng phụ

Với phương thức `void` như:

~~~java
void writeAudit(String line);
~~~

không thể dùng `when(spy.writeAudit(...)).thenReturn(...)` vì lời gọi trả `void`. Nếu muốn mô phỏng lỗi hoặc bỏ qua thao tác thật:

~~~java
doThrow(new IllegalStateException("Audit unavailable"))
        .when(spyAudit)
        .writeAudit("ORDER_CREATED");
~~~

hoặc:

~~~java
doNothing()
        .when(spyAudit)
        .writeAudit("ORDER_CREATED");
~~~

Chỉ lời gọi khớp stubbing mới bị thay thế. Nếu code thật gọi `writeAudit("ORDER_CANCELLED")` mà bạn chỉ stub `"ORDER_CREATED"`, phương thức thật có thể chạy.

Khi muốn ghi lại dữ liệu tại **thời điểm lời gọi**:

~~~java
List<String> auditLines = new ArrayList<>();

doAnswer(invocation -> {
    String line = invocation.getArgument(0, String.class);
    auditLines.add(line);
    return null;
}).when(spyAudit).writeAudit(anyString());
~~~

Ví dụ này phù hợp với test đồng bộ; nếu nhiều thread cùng ghi vào `auditLines`, cần cấu trúc dữ liệu và đồng bộ hóa thích hợp. Không tự cho rằng `doAnswer` làm spy an toàn ở những method khác.

## 12. verify không chứng minh rằng spy không gọi I/O thật

Một ví dụ dễ gây hiểu lầm:

~~~java
verify(spyRepository).save(order);
~~~

Verification xác nhận lời gọi `save(order)` được Mockito ghi nhận. Nó **không khẳng định** `save` là stub hay implementation thật, và không chứng minh không có database write.

Tương tự, `verifyNoMoreInteractions(spy)` chỉ nói về **lịch sử tương tác được Mockito ghi nhận**, không thể đảo ngược việc đã gửi request HTTP hoặc ghi file.

### 12.1. Vai trò của ArgumentCaptor

Nếu SUT tạo một DTO mới rồi truyền vào mock:

~~~java
ArgumentCaptor<Invoice> captor =
        ArgumentCaptor.forClass(Invoice.class);

verify(repository).save(captor.capture());

Invoice saved = captor.getValue();
assertEquals("INV-7", saved.invoiceId());
~~~

Captor hữu ích để kiểm tra dữ liệu đã truyền ở ranh giới. Nhưng **captor không đảm bảo đó là mock thuần**: nếu `repository` là spy và `save` không được stub, real save có thể đã ghi DB.

Đồng thời, nếu DTO có trạng thái khả biến và bị sửa sau lời gọi, captor giữ tham chiếu đối số chứ không tự snapshot mọi trường. Khi cần kiểm tra thuộc tính tại thời điểm gọi, dùng `doAnswer` ghi một immutable snapshot hoặc thiết kế DTO bất biến.

### 12.2. verify thứ tự không giải quyết vấn đề môi trường

`InOrder` có thể bảo vệ “giữ hàng trước khi thanh toán” hoặc “lưu trước khi gửi sự kiện”, nhưng nếu các collaborator là spy quanh client thật, test vẫn có thể thực hiện các tác dụng phụ đó. Chỉ thêm `InOrder` khi thứ tự nghiệp vụ quan trọng; **cô lập I/O** là trách nhiệm riêng của cấu trúc fixture.

## 13. Test đáng tin cậy cần tách unit và integration rõ ràng

Hai mục tiêu thường bị trộn lẫn:

| Mục tiêu | Cách phù hợp | Tài nguyên được sử dụng |
| --- | --- | --- |
| Test logic của service tính tiền và quyết định gọi repo | Mock các interface I/O | Bộ nhớ của test |
| Test `FileBackedTemplateReader` thật đọc UTF-8 | Test object thật với `@TempDir` | File tạm có kiểm soát |
| Test JDBC repository với schema/constraint thật | Integration test dùng DB test riêng, migration, dữ liệu tự dọn | DB phục vụ test |
| Test HTTP client serialization/auth/retry | Contract/integration test với server giả lập hoặc môi trường test rõ ràng | Endpoint được kiểm soát |
| Test hành vi thuần của calculator legacy | Object thật hoặc spy có chủ đích | Không có I/O |
| Test queue xử lý dữ liệu bất đồng bộ | Integration test với broker test hoặc hạ tầng cô lập | Tài nguyên test được quản lý |

Đừng thay một integration test thiếu hạ tầng bằng spy truy cập production “cho nhanh”. Ngay cả khi môi trường hiện tại có quyền truy cập, một unit test tự ý gửi thông điệp hoặc ghi dữ liệu ngoài là không nên.

### 13.1. Thiết lập an toàn khi thật sự cần đọc tệp

- Dùng `@TempDir`, ghi tệp mẫu do test tạo rồi đọc qua object thật.
- Tránh đường dẫn tuyệt đối đến tệp hệ thống, thư mục người dùng và dữ liệu doanh nghiệp.
- Không dùng tệp dùng chung cho nhiều test chạy song song.
- Chỉ xóa/sửa những tệp do fixture của test sở hữu.
- Assert nội dung hoặc ngoại lệ theo hợp đồng, không lệ thuộc thứ tự thực thi không liên quan.

### 13.2. Thiết lập an toàn khi thật sự cần DB hoặc mạng

- Dùng test container, DB tạm hoặc server giả lập trong integration test được cấu hình rõ.
- Chỉ dùng thông tin xác thực dành cho test; không chia sẻ secret production.
- Đặt timeout và điểm đồng bộ phù hợp; không chờ tùy ý bằng `Thread.sleep`.
- Đảm bảo cleanup/isolation, và phân biệt test unit nhanh với test tích hợp chậm.
- Không xây dựng test phụ thuộc sự sẵn có của một API ngoài ý muốn.

Bài học hiện tại **không yêu cầu chạy bất kỳ truy cập mạng/DB thật nào**. Mã `@TempDir` chỉ minh họa tác dụng của spy trong vùng filesystem tạm.

## 14. Những bẫy cấu hình thường gặp

### 14.1. Stubbing thiếu tham số hoặc sai overload

~~~java
doReturn("STUBBED")
        .when(spyReader)
        .load("template-A");
~~~

Chỉ khi lời gọi khớp đúng method và đối số thì quy tắc mới được áp dụng. Nếu SUT gọi `load("template-B")` hoặc một overload khác, method thật có thể chạy.

Dùng matcher có chủ đích:

~~~java
doReturn("STUBBED")
        .when(spyReader)
        .load(anyString());
~~~

Nhưng matcher rộng có thể che lỗi truyền nhầm tên tệp. Nếu đường dẫn hay mã tài nguyên là hợp đồng quan trọng, dùng giá trị cụ thể hoặc `eq(...)`.

### 14.2. Bật lenient hoặc reset không xóa tác dụng phụ

`lenient()` có thể nới một số kiểm tra strict stubbing, nhưng **không ngăn network/DB/file I/O**. `reset(spy)` hoặc `clearInvocations(spy)` tác động đến cấu hình/lịch sử Mockito, **không đảo ngược** request đã gửi hay dữ liệu đã ghi.

Nếu spy đã gọi code thật ở giai đoạn Arrange, sửa nguyên nhân cấu trúc test, không chỉ làm sạch dấu vết verification.

### 14.3. Dùng doReturn không biến toàn bộ spy thành mock

~~~java
doReturn("TEST").when(spyClient).readValue();
~~~

Điều này chỉ thay một lời gọi. Nếu service tiếp tục gọi `spyClient.initialize()`, `spyClient.refresh()` hoặc `spyClient.close()`, các method chưa stub vẫn có thể thực thi code thật, bao gồm mở/kết thúc tài nguyên ngoài.

### 14.4. Constructor hoặc static initializer có tác dụng phụ

Nếu object thật khởi tạo socket/tệp ngay khi `new`, đó là tác dụng phụ xảy ra **trước** khi Mockito kịp stub method. Static initializer cũng có thể có tác dụng phụ khi class được nạp. Giải pháp là **tách việc khởi tạo hạ tầng khỏi logic nghiệp vụ**, không phải cố thêm nhiều lời `doReturn`.

### 14.5. Spy lên hệ thống bất đồng bộ có thể tiếp tục công việc sau test

Nếu implementation thật tạo thread, lập lịch background task hoặc đưa dữ liệu vào queue, việc method trả về không đồng nghĩa công việc đã hoàn tất. Unit test có thể pass rồi hoạt động tiếp tục ảnh hưởng test sau. Hãy mock cổng khởi phát I/O, hoặc trong integration test quản lý lifecycle và đồng bộ hóa rõ ràng.

## 15. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Test lỗi khi vừa gọi `when(spy.load())` | Real method chạy ngay lúc stubbing | Dùng `doReturn(...).when(spy)` hoặc mock interface |
| Khi stub vẫn thấy HTTP request | Spy chạy implementation thật, hoặc constructor đã kết nối | Tách gateway/transport, mock ở ranh giới; kiểm tra constructor |
| CI fail vì không có DB | Spy repository mở kết nối thật | Mock `Repository` interface hoặc dùng integration DB riêng |
| Test làm thay đổi file ngoài project | Method thật ghi/xóa file, hoặc path trỏ ra ngoài | Chỉ dùng `@TempDir` cho filesystem test; mock writer trong unit |
| Dùng `doReturn` rồi vẫn thấy I/O | Method khác/chữ ký khác chưa stub chạy thật | Xác định toàn bộ call path, chuyển sang mock/fake collaborator |
| `when(spy.method())` ném lỗi trước `thenReturn` | Evaluation đã chạy real method | Dùng `doReturn`; không kỳ vọng `thenReturn` chữa lỗi xảy ra trước |
| Dữ liệu gốc và spy không đồng bộ | Spy không bảo đảm chia sẻ mọi mutation với original | Đọc từ đúng instance SUT dùng; tránh giả định spy là wrapper delegate |
| `UnnecessaryStubbingException` | Stub không được SUT gọi ở nhánh này | Xóa stub thừa, không bật lenient đại trà |
| Test chỉ pass khi có mạng | Ranh giới I/O chưa được cô lập | Mock client interface, fake hoặc server test có kiểm soát |
| `verify` pass nhưng dữ liệu DB bị ghi | Spy nhận invocation và chạy method thật | Nhận diện verification không đồng nghĩa cô lập |
| Test flaky theo thứ tự chạy | Tài nguyên/DB/tệp dùng chung hoặc state static | Tạo fixture độc lập, không phụ thuộc test trước |
| `CALLS_REAL_METHODS` gây lỗi null | Real method chạy với field chưa khởi tạo như object thường | Tránh partial mock hạ tầng; cấu trúc lại dependency |

### 15.1. Quy trình chẩn đoán ngắn

Khi thấy unit test bất ngờ chạm mạng, DB hoặc file:

1. Tìm nơi khởi tạo `spy(realObject)` hoặc partial mock.
2. Kiểm tra constructor, static initializer và bất kỳ setup method nào trước stubbing.
3. Tìm `when(spy.someMethod(...))`; xác định liệu method đó có I/O không.
4. Liệt kê các lời gọi **không có stubbing** mà SUT có thể thực hiện.
5. Kiểm tra stubbing có khớp đúng đối số/overload không.
6. Xác định mục tiêu test: unit logic hay integration với adapter.
7. Nếu là unit, mock ranh giới I/O và giữ SUT thật; nếu là integration, dùng tài nguyên test có kiểm soát.

Không cần chạy lại với endpoint production để “xem cụ thể nó làm gì”. Có thể xác định call path bằng code và test cô lập.

## 16. Bài tập thực hành

### Bài 1 — Phân tích thời điểm real method chạy

Cho `FileBackedTemplateReader` với tệp trong `@TempDir`. Dự đoán số lần `realReads` sau câu `when(readerSpy.load()).thenReturn("STUBBED")`, sau đó gọi `readerSpy.load()` lần nữa. Giải thích vì sao số lần đọc thật không tăng ở lần gọi sau.

### Bài 2 — Tệp không tồn tại

Tạo một `Path` chưa có file trong `@TempDir`. Viết test cho `when(spy.load()).thenReturn("STUB")`, kiểm tra `UncheckedIOException` xảy ra trong Arrange. Đổi thành `doReturn` và xác minh không có I/O thật.

### Bài 3 — Unstubbed method

Chỉ stub `load()` trên `FileBackedTemplateReader` spy. Gọi `loadMetadata()` với metadata file không tồn tại. Giải thích vì sao `doReturn` trên method đầu không giúp method thứ hai an toàn.

### Bài 4 — Ba cổng I/O

Viết lại một `InvoiceService` legacy đang tự tạo HTTP client, JDBC repository và file writer bên trong method. Thay chúng bằng ba interface được constructor inject, rồi mock tất cả trong unit test. Assert số tiền và verify dữ liệu đưa vào repository/writer.

### Bài 5 — Lỗi DB và hành vi bị cấm

Stub `InvoiceRepository.save` bằng `doThrow`. Gọi `InvoiceService.issue`, assert lỗi và `verifyNoInteractions(receipts)`. Giải thích vì sao không cần spy trên repository thật.

### Bài 6 — Spy thuần có chủ đích

Dùng `LegacyAmountCalculator` không có I/O. Stub `serviceFee` bằng `doReturn(BigDecimal.ZERO)` và kiểm tra `total` vẫn chạy phần phép tính thật. Thử viết lại thiết kế bằng `FeePolicy` được inject và so sánh độ bền của test.

### Bài 7 — Matcher quá rộng

Stub một spy qua `doReturn(...).when(spy).load(anyString())`. Thử trường hợp SUT truyền sai tên tệp. Test có thể che lỗi gì? Đề xuất matcher hẹp hoặc đối số cụ thể.

### Bài 8 — Constructor có I/O

Giả sử constructor `LegacyDbClient` mở kết nối DB. Giải thích vì sao `doReturn` không ngăn được kết nối xảy ra lúc `new`. Đề xuất cách đưa một `ConnectionFactory` hoặc `OrderRepository` abstraction vào thiết kế để unit test không khởi tạo client thật.

### Bài 9 — Phân loại unit và integration

Với ba yêu cầu “đọc UTF-8 chính xác”, “tính tiền không cần mạng”, “xác minh câu lệnh INSERT đúng trên DB”, chọn test unit mock, test dùng `@TempDir`, hay integration test DB. Giải thích tài nguyên nào được phép truy cập trong từng loại.

### Bài 10 — Review một test nguy hiểm

Đọc mã:

~~~java
LegacyOrderStore spyStore = spy(new LegacyOrderStore());
when(spyStore.save(order)).thenReturn(42L);

service.place(order);
verify(spyStore).save(order);
~~~

Liệt kê ít nhất bốn rủi ro có thể xảy ra: I/O trong constructor, ghi DB lúc stubbing, I/O do method chưa stub, verify không bảo đảm cô lập. Viết lại test bằng mock interface `OrderRepository` và `assertEquals` / `verify` phù hợp.

## 17. Checklist hoàn thành bài

- [ ] Biết **spy mặc định chạy method thật** khi chưa stub.
- [ ] Hiểu `when(spy.method())` có thể gọi method thật trong giai đoạn Arrange.
- [ ] Biết `doReturn`, `doThrow`, `doAnswer`, `doNothing` có thể tránh real method lúc setup đối với lời gọi được stub.
- [ ] Không nhầm `doReturn` trên một method với cô lập toàn bộ spy.
- [ ] Nhận diện rủi ro HTTP, JDBC, filesystem, constructor và lời gọi không khớp matcher.
- [ ] Biết spy có thể giữ bản sao trạng thái thay vì luôn delegate về original.
- [ ] Dùng `@TempDir` khi chủ đích kiểm tra filesystem thật.
- [ ] Biết cô lập các cổng HTTP, DB và file bằng interface + constructor injection.
- [ ] Biết giữ SUT thật, mock collaborator, tránh spy trực tiếp SUT nếu không cần.
- [ ] Chọn fake in-memory hoặc object thuần khi phù hợp hơn spy.
- [ ] Không xem `verify` hay `ArgumentCaptor` là bằng chứng “không có I/O”.
- [ ] Không dùng `reset`, `clearInvocations`, `lenient` để che tác dụng phụ của spy.
- [ ] Phân biệt unit test logic với integration/contract test cho adapter thật.
- [ ] Viết verification vừa đủ theo hợp đồng nghiệp vụ, tránh ràng buộc vào helper nội bộ.

**Ghi nhớ:** Mockito spy là công cụ kiểm thử một phần hành vi thật, không phải cơ chế cách ly tài nguyên. Nếu method có thể chạm mạng, cơ sở dữ liệu hoặc tệp, **`when(spy.method())` có thể thực thi I/O ngay lúc setup**. `doReturn` và các API `doXxx` giúp tránh điều đó cho lời gọi được stub, nhưng cách thiết kế an toàn hơn cho unit test thường là **inject các cổng I/O rồi mock chúng**, để logic SUT thật chạy nhanh, xác định và không có tác dụng phụ ngoài ý muốn.

