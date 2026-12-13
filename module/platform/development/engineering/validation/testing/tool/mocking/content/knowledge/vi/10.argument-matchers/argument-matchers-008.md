# Đối sánh chuỗi bằng contains, startsWith, endsWith và matches

Trong unit test Java dùng Mockito, không phải lúc nào ta cũng muốn đối sánh một tham số `String` bằng **toàn bộ nội dung**. Ví dụ, một service gửi email xác nhận đơn hàng có thể thêm mã giao dịch, thay đổi cách xuống dòng hoặc bổ sung thông tin người nhận. Nếu hợp đồng của test chỉ yêu cầu email **có mã đơn** hay **kết thúc bằng trạng thái xác nhận**, so sánh chính xác cả nội dung có thể khiến test dễ vỡ khi chỉnh sửa câu chữ.

Mockito cung cấp các argument matcher chuyên cho chuỗi: `contains(...)`, `startsWith(...)`, `endsWith(...)` và `matches(...)`. Chúng có thể dùng khi **stubbing** phản hồi của dependency hoặc khi **verify** một lời gọi. Chọn matcher phù hợp giúp test kiểm tra đúng điều quan trọng mà không ràng buộc vào những ký tự không thuộc hợp đồng.

> Trọng tâm của bài: matcher được sử dụng **trong lời gọi tới mock**, không phải hàm assert cho `String`. Nếu chỉ kiểm tra kết quả do method thật trả về, hãy dùng assertion JUnit thông thường như `assertEquals(...)`, `assertTrue(text.contains(...))` hoặc `assertTrue(text.matches(...))`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt điều kiện khớp **chuỗi con**, **tiền tố**, **hậu tố** và **biểu thức chính quy**.
2. Dùng `contains`, `startsWith`, `endsWith` và `matches` trong `verify(...)` và `when(...).thenReturn(...)`.
3. Giải thích vì sao `matches("INV-\\d{4}")` kiểm tra **toàn chuỗi**, không phải một đoạn bất kỳ.
4. Viết đúng regex trong **Java string literal**, đặc biệt là `\\d`, dấu chấm `.` và ký tự `|`.
5. Kết hợp matcher với `eq(...)` khi mock method có nhiều đối số và tránh `InvalidUseOfMatchersException`.
6. Nhận biết cách các matcher này xử lý `null`, chữ hoa/chữ thường, khoảng trắng và regex có nội dung động.
7. Chọn matcher **đủ chặt để phát hiện lỗi nghiệp vụ** nhưng không quá chặt đến mức test hỏng vì thay đổi cách trình bày.

## 2. Bảng so sánh nhanh bốn matcher

Các matcher sau nằm trong `org.mockito.ArgumentMatchers`:

| Matcher | Điều kiện khớp với `String actual` | Ví dụ khớp | Ví dụ **không** khớp |
| --- | --- | --- | --- |
| `contains("ORDER-")` | `actual` chứa chuỗi con **nguyên văn** ở bất kỳ vị trí nào | `"Mã: ORDER-42"` | `"Mã: ORD-42"` |
| `startsWith("ORDER-")` | `actual` bắt đầu bằng tiền tố nguyên văn | `"ORDER-42 đã tạo"` | `"Mã ORDER-42"` |
| `endsWith(".csv")` | `actual` kết thúc bằng hậu tố nguyên văn | `"orders.csv"` | `"orders.csv.tmp"` |
| `matches("ORDER-\\d{2}")` | `actual` **khớp toàn bộ** biểu thức chính quy | `"ORDER-42"` | `"Mã: ORDER-42"` |

Các matcher `contains`, `startsWith` và `endsWith` **không hiểu ký tự regex**. Ví dụ `contains("a.b")` tìm đúng ba ký tự `a`, `.`, `b`; dấu chấm ở đây **không** có nghĩa “ký tự bất kỳ”.

`matches` nhận **regex**, nơi ký tự `.`, `*`, `+`, `[ ]`, `( )` và `|` có ý nghĩa đặc biệt. Trong các ví dụ source Java ở tài liệu này, chuỗi `"ORDER-\\d{2}"` là một literal Java; regex mà `matches` nhận được có dạng `ORDER-\d{2}`.

**Cả bốn matcher đều không khớp `null`.** Đó là điều có ích khi một tham số `null` phải được coi là dữ liệu không hợp lệ, nhưng cũng là bẫy nếu test thực sự cần cho phép hoặc xác nhận `null`.

## 3. Argument matcher nằm ở đâu trong vòng đời của test?

Giả sử service thật gọi đến một port:

```java
interface OutboundMessagePort {
    void send(String recipient, String body);
}
```

Trong test, `OutboundMessagePort` là mock, còn service là đối tượng thật. Mockito ghi nhận lời gọi tới `send(...)`; khi verify, matcher sẽ quyết định tham số thực tế có thỏa điều kiện hay không.

```mermaid
flowchart TD
    A["Test tạo mock OutboundMessagePort"] --> B["Chạy service thật"]
    B --> C["Service gọi port.send(recipient, body)"]
    C --> D["Mockito ghi nhận lời gọi và đối số thực tế"]
    D --> E["verify(port).send(eq(...), contains/startsWith/endsWith/matches(...))"]
    E --> F{"Đối số thỏa matcher?"}
    F -- "Có" --> G["Verification thành công"]
    F -- "Không" --> H["Mockito báo verification failure"]
```

Trong stubbing, chiều sử dụng tương tự nhưng **mục đích khác**:

```java
when(repository.findByKey(startsWith("PROMO-")))
        .thenReturn(Optional.of(value));
```

Ví dụ trên là mã minh họa với `repository` và `value` được khai báo ở nơi khác. Mockito dùng matcher để chọn **khi nào** một stubbing phù hợp; nó **không** biến `startsWith(...)` thành chuỗi thật được truyền cho repository.

Chỉ dùng matcher **bên trong stubbing hoặc verification**. Các phương thức matcher đăng ký điều kiện đối sánh với Mockito và trả một giá trị giả để hoàn tất cú pháp Java, không phải `boolean` để gọi trực tiếp trong `if`.

## 4. Ví dụ xuyên suốt: kiểm tra nội dung thông báo đơn hàng

### 4.1. Production code

Service sau nhận một port gửi thông báo qua constructor. Để đơn giản hóa, nội dung thông báo được ghép thành một dòng. Khi viết unit test, ta muốn chạy logic của service thật nhưng **không gửi email hoặc SMS thật**.

```java
interface OutboundMessagePort {
    void send(String recipient, String body);
}

final class OrderConfirmationService {
    private final OutboundMessagePort messages;

    OrderConfirmationService(OutboundMessagePort messages) {
        this.messages = java.util.Objects.requireNonNull(messages);
    }

    void confirm(String email, String orderId, long totalVnd) {
        if (email == null || email.isBlank()
                || orderId == null || orderId.isBlank()
                || totalVnd <= 0) {
            throw new IllegalArgumentException("Thông tin đơn không hợp lệ");
        }

        String body = "Xác nhận đơn " + orderId
                + " | Số tiền: " + totalVnd + " VND"
                + " | Trạng thái: CONFIRMED";

        messages.send(email, body);
    }
}
```

Với lời gọi:

```java
service.confirm("lan@example.test", "O-123", 250_000L);
```

service sẽ yêu cầu port gửi body:

```text
Xác nhận đơn O-123 | Số tiền: 250000 VND | Trạng thái: CONFIRMED
```

Lưu ý: `example.test` là địa chỉ dùng làm dữ liệu test; code không kết nối tới hệ thống email thật. Mockito chỉ kiểm tra **lời gọi đến port**, không chứng minh thư đã được gửi thành công trên mạng.

### 4.2. Test JUnit 5 và Mockito với bốn matcher

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.contains;
import static org.mockito.ArgumentMatchers.endsWith;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.matches;
import static org.mockito.ArgumentMatchers.startsWith;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

@ExtendWith(MockitoExtension.class)
class OrderConfirmationServiceTest {
    @Mock
    OutboundMessagePort messages;

    OrderConfirmationService service;

    @BeforeEach
    void setUp() {
        service = new OrderConfirmationService(messages);
    }

    @Test
    void thongBaoChuaSoTienCanThongBao() {
        service.confirm("lan@example.test", "O-123", 250_000L);

        verify(messages).send(
                eq("lan@example.test"),
                contains("Số tiền: 250000 VND")
        );
    }

    @Test
    void thongBaoBatDauBangMaDon() {
        service.confirm("lan@example.test", "O-123", 250_000L);

        verify(messages).send(
                eq("lan@example.test"),
                startsWith("Xác nhận đơn O-123")
        );
    }

    @Test
    void thongBaoKetThucBangTrangThai() {
        service.confirm("lan@example.test", "O-123", 250_000L);

        verify(messages).send(
                eq("lan@example.test"),
                endsWith("| Trạng thái: CONFIRMED")
        );
    }

    @Test
    void thongBaoTuanTheoDinhDangBatBuoc() {
        service.confirm("lan@example.test", "O-123", 250_000L);

        verify(messages).send(
                eq("lan@example.test"),
                matches(
                    "Xác nhận đơn O-\\d{3} \\| Số tiền: \\d+ VND"
                    + " \\| Trạng thái: CONFIRMED"
                )
        );
    }

    @Test
    void thongTinSaiThiKhongGui() {
        assertThrows(IllegalArgumentException.class,
                () -> service.confirm("lan@example.test", "", 250_000L));

        verifyNoInteractions(messages);
    }
}
```

**Cách đọc các test:**

- `contains(...)` bảo vệ việc thông báo có số tiền đúng; các phần nội dung khác không nhất thiết phải giống hệt.
- `startsWith(...)` bảo vệ prefix của thông báo, ví dụ quy ước phải thông báo mã đơn ngay đầu tiên.
- `endsWith(...)` bảo vệ suffix trạng thái xác nhận.
- `matches(...)` bảo vệ **toàn bộ cấu trúc** bao gồm định dạng mã đơn, số tiền và các dấu phân cách.
- `eq("lan@example.test")` bảo vệ người nhận và bảo đảm **mọi tham số** của `send(...)` dùng matcher trong cùng lời gọi.
- Test dữ liệu không hợp lệ không cần stubbing; nó kiểm tra không có tác dụng phụ.

Để học cơ chế, bốn test minh họa cùng một hành vi với bốn mức độ đối sánh. **Trong dự án thực tế, không nhất thiết giữ cả bốn bài test trùng ý nghĩa**: chọn một hoặc vài điều kiện thể hiện hợp đồng nghiệp vụ quan trọng, tránh lặp và tránh kiểm tra câu chữ không cần thiết.

## 5. contains: một đoạn nội dung phải xuất hiện

`contains(String substring)` dùng khi muốn xác nhận một chuỗi có chứa đoạn văn bản **nguyên văn** ở bất kỳ vị trí nào.

```java
verify(messages).send(
        eq("lan@example.test"),
        contains("O-123")
);
```

Điều kiện này vẫn khớp nếu nội dung là:

```text
Kính gửi khách hàng, đơn O-123 của bạn đã được ghi nhận.
```

Tuy nhiên, nó **không chứng minh vị trí** của `O-123` và cũng không chứng minh format tổng thể đúng. Ví dụ, chuỗi `"Lỗi: O-123 bị hủy"` vẫn chứa `O-123`.

Khi chọn `contains`, hãy tự hỏi:

1. Chỉ cần xuất hiện đoạn này là đủ cho yêu cầu nghiệp vụ chưa?
2. Có thể xuất hiện ở phần nội dung **sai ngữ cảnh** không?
3. Có cần xác nhận thêm trạng thái, người nhận hoặc loại sự kiện không?

Nếu hợp đồng cần **mã đơn ở ngay đầu**, `startsWith` diễn đạt ý định tốt hơn. Nếu cần cả cấu trúc, `matches` hoặc assertion trên đối tượng dữ liệu có cấu trúc có thể phù hợp hơn.

`contains` phân biệt hoa/thường: `contains("PAID")` không khớp `"paid"`. Nó cũng không tự xóa dấu cách hoặc chuẩn hóa Unicode.

## 6. startsWith: chỉ kiểm tra phần đầu

`startsWith(String prefix)` xác nhận chuỗi thực tế bắt đầu bằng một tiền tố cụ thể:

```java
verify(messages).send(
        eq("lan@example.test"),
        startsWith("Xác nhận đơn O-123")
);
```

Matcher này phù hợp khi hợp đồng yêu cầu phần đầu của thông báo có cấu trúc ổn định, trong khi phần sau có thể bổ sung chi tiết:

```text
Xác nhận đơn O-123 | Số tiền: 250000 VND | ...
```

**Cẩn thận với prefix quá ngắn:** `startsWith("X")` có thể khớp nhiều thông báo không liên quan. Ngược lại, prefix quá dài, bao trùm cả lời chào hoặc format dễ đổi, làm test khó bảo trì. Hãy chọn **phần đầu có ý nghĩa nghiệp vụ**, ví dụ mã loại giao dịch hay mã đơn cụ thể.

Một cách dùng khác là stubbing theo tiền tố định danh:

```java
interface LookupPort {
    java.util.Optional<String> load(String key);
}

LookupPort lookup = org.mockito.Mockito.mock(LookupPort.class);

when(lookup.load(startsWith("order:")))
        .thenReturn(java.util.Optional.of("ORDER_DATA"));
```

Ở đây `when(...)` cần static import từ `Mockito`. Chỉ lời gọi có khóa bắt đầu bằng `"order:"` mới khớp stub đó; `"user:123"` sẽ theo default answer của mock nếu không có stub khác. Ví dụ này minh họa matcher trong **stubbing**, còn unit test nghiệp vụ nên đảm bảo service gọi khóa đúng nếu khóa là một phần của hợp đồng.

## 7. endsWith: chỉ kiểm tra phần cuối

`endsWith(String suffix)` xác nhận phần cuối của chuỗi:

```java
verify(messages).send(
        eq("lan@example.test"),
        endsWith("Trạng thái: CONFIRMED")
);
```

Ví dụ ứng dụng khác là xác nhận hậu tố định dạng tên file:

```java
interface UploadPort {
    void upload(String path, byte[] content);
}

UploadPort uploads = org.mockito.Mockito.mock(UploadPort.class);
// Giả sử code thật vừa gọi uploads.upload(...).
verify(uploads).upload(endsWith(".csv"), any(byte[].class));
```

Đoạn trên chỉ minh họa cú pháp verify với `UploadPort`; nó cần static import `verify` và `any`, và phải có **lời gọi upload thực sự trong Act** trước khi verify thì test mới thành công.

`endsWith(".csv")` sẽ khớp `"reports.csv"` nhưng không khớp `"reports.csv.tmp"`. Nó không kiểm tra path an toàn, nội dung file đúng CSV hay file thực sự đã được lưu. Đây là các hợp đồng khác cần kiểm thử riêng.

## 8. matches: đối sánh bằng regex trên toàn chuỗi

`matches(String regex)` sử dụng biểu thức chính quy Java. Khác với `contains`, regex có thể mô tả độ dài, tập ký tự, lựa chọn và cấu trúc nhiều thành phần.

Giả sử mã đơn phải có chữ `O-` rồi đúng ba chữ số:

```java
matches("O-\\d{3}")
```

Khớp:

```text
O-123
```

Không khớp:

```text
Mã O-123
O-1234
O-ABC
```

Điểm quan trọng: `matches` đòi regex **khớp toàn bộ chuỗi**, tương tự `Pattern.matches(regex, actual)` hoặc `actual.matches(regex)` của Java. Nó **không** tự tìm một đoạn thỏa regex ở giữa chuỗi theo hành vi `Matcher.find()`.

Muốn kiểm tra chuỗi có chứa một đoạn theo dạng regex, có thể dùng `.*` ở hai phía:

```java
matches(".*O-\\d{3}.*")
```

Tuy nhiên, nếu yêu cầu chỉ là xuất hiện đoạn **cố định** `"O-123"`, hãy ưu tiên `contains("O-123")` vì nó đơn giản và ít nhầm hơn.

### Regex thường dùng trong test

| Regex viết trong Java String | Ý nghĩa | Chuỗi mẫu khớp |
| --- | --- | --- |
| `"ORD-\\d{4}"` | `ORD-` và đúng 4 chữ số | `"ORD-0042"` |
| `"USER-[A-Z]{2}-\\d+"` | 2 chữ cái in hoa và ít nhất một chữ số | `"USER-VN-12"` |
| `"INV-\\d{4}\\.pdf"` | Tên file hóa đơn; dấu `.` là dấu chấm thật | `"INV-2026.pdf"` |
| `"A\\+B"` | Chuỗi cố định chứa dấu cộng `+` | `"A+B"` |
| `"(?i)paid"` | Khớp `paid` không phân biệt hoa/thường | `"PAID"` hoặc `"Paid"` |
| `"\\d{1,3}"` | Từ 1 đến 3 chữ số | `"42"` |

Các mẫu chỉ minh họa regex, **không thay thế validator email, URL, đường dẫn hoặc số tiền của ứng dụng**. Nếu regex là một hợp đồng quan trọng cần chia sẻ cho production và test, cân nhắc dùng một kiểu giá trị/validator thực sự, thay vì sao chép regex vào nhiều nơi và mặc định rằng test đang kiểm tra tính đúng đắn của validator.

## 9. Hai tầng escape: regex và Java String

Một lỗi rất phổ biến là viết:

```java
// Sai: Java không chấp nhận escape \d trong string literal.
matches("O-\d{3}")
```

Trong source Java, cần dùng **hai dấu gạch chéo ngược** để tạo một dấu gạch chéo ngược đưa vào regex:

```java
// Đúng: regex nhận được là O-\d{3}.
matches("O-\\d{3}")
```

Với ký tự có nghĩa đặc biệt trong regex, phải escape ở **cả tầng regex và tầng Java String**:

```java
// Dấu chấm thật, không phải "bất kỳ một ký tự".
matches("invoice-\\d+\\.pdf")

// Dấu gạch đứng thật, không phải phép lựa chọn regex.
matches("PAID\\|CONFIRMED")
```

So sánh:

```java
contains("invoice-42.pdf")      // Toàn bộ là ký tự nguyên văn.
matches("invoice-\\d+\\.pdf") // Số hóa đơn thay đổi, đuôi .pdf cố định.
```

Đối với literal chứa ký tự đặc biệt do dữ liệu đầu vào cung cấp, `Pattern.quote(...)` giúp tránh coi nó là cú pháp regex:

```java
String extension = ".csv";
String regex = ".*" + java.util.regex.Pattern.quote(extension);

verify(uploads).upload(matches(regex), any(byte[].class));
```

Nhưng với mục tiêu **chỉ kiểm tra đuôi file**, `endsWith(".csv")` còn rõ hơn. Dùng regex khi mẫu thật sự có yếu tố biến đổi cần mô tả.

## 10. Quy tắc quan trọng: dùng matcher cho toàn bộ đối số

Khi kết hợp argument matcher trong một lời gọi tới mock, **tất cả đối số của lời gọi ấy phải được cung cấp bằng matcher**.

Ví dụ sai:

```java
// Sai: đối số 1 là String thường, đối số 2 là matcher.
verify(messages).send("lan@example.test", contains("O-123"));
```

Mockito có thể ném `InvalidUseOfMatchersException` vì số matcher đã đăng ký không bằng số tham số trong lời gọi.

Sửa bằng `eq(...)`:

```java
verify(messages).send(
        eq("lan@example.test"),
        contains("O-123")
);
```

Nguyên tắc tương tự khi stubbing:

```java
interface TemplatePort {
    String render(String templateCode, String locale);
}

TemplatePort templates = org.mockito.Mockito.mock(TemplatePort.class);

when(templates.render(startsWith("ORDER-"), eq("vi-VN")))
        .thenReturn("Mẫu tiếng Việt");
```

Nếu bạn muốn đối sánh chính xác **tất cả** đối số thì không nhất thiết dùng matcher:

```java
when(templates.render("ORDER-CONFIRMED", "vi-VN"))
        .thenReturn("Mẫu tiếng Việt");
```

Trái lại, khi dùng một matcher cho `templateCode`, hãy dùng `eq("vi-VN")` cho tham số `locale`. `eq(...)` kiểm tra bằng cơ chế equality; với `String`, về cơ bản là kiểm tra nội dung. Nó không yêu cầu truyền hai object cùng tham chiếu.

### Matcher không phải dữ liệu để lưu trong biến

Không nên viết:

```java
// Sai về cách dùng: matcher không trả về giá trị String có ý nghĩa.
String desired = contains("O-123");
verify(messages).send(eq("lan@example.test"), desired);
```

`contains(...)` đăng ký matcher với Mockito và trả một giá trị giả phục vụ cú pháp. Hãy gọi matcher **ngay trong** biểu thức `when(...)` hoặc `verify(...)`. Nếu cần tái sử dụng điều kiện phức tạp, viết hàm trả về `ArgumentMatcher<String>` để dùng trong `argThat(...)`, hoặc dùng một helper tạo assertion/verification có tên rõ.

## 11. Null, chuỗi rỗng và chữ hoa/chữ thường

### 11.1. Null không khớp

Các matcher chuỗi chuyên biệt không chấp nhận đối số thực tế `null`:

```java
verify(messages).send(
        eq("lan@example.test"),
        contains("O-123")
);
```

Nếu service gửi `body == null`, matcher `contains(...)` sẽ không khớp. Khi hợp đồng cho phép hoặc yêu cầu `null`, dùng matcher có ý nghĩa tương ứng, ví dụ:

```java
verify(messages).send(eq("lan@example.test"), isNull());
```

Đoạn trên cần static import `org.mockito.ArgumentMatchers.isNull`. Nếu muốn chấp nhận cả `null` và chuỗi thỏa một điều kiện riêng, dùng `argThat(...)` với kiểm tra `null` tường minh:

```java
verify(messages).send(
        eq("lan@example.test"),
        argThat(body -> body == null || body.startsWith("Xác nhận đơn"))
);
```

Cần import `argThat`. **Đừng** tự nới matcher cho phép `null` trừ khi hợp đồng thực sự cho phép; thông báo gửi đi có body `null` thường là lỗi cần test phát hiện.

### 11.2. Chuỗi rỗng là một trường hợp riêng

Đừng dùng `contains("")`, `startsWith("")` hoặc `endsWith("")` để chứng minh nội dung hợp lệ. Trong Java, chuỗi không-null nào cũng chứa, bắt đầu và kết thúc bằng chuỗi rỗng. Nếu cần test chuỗi **không rỗng**, nên dùng:

```java
verify(messages).send(
        eq("lan@example.test"),
        argThat(body -> body != null && !body.isBlank())
);
```

Nếu chỉ muốn đối sánh chuỗi rỗng chính xác, `eq("")` diễn đạt ý định trực tiếp hơn.

### 11.3. Phân biệt hoa/thường và khoảng trắng

`contains`, `startsWith`, `endsWith` mặc định **phân biệt hoa/thường** và khoảng trắng. `matches` cũng phân biệt hoa/thường trừ khi regex bật cờ phù hợp.

```java
matches("(?i)confirmed")  // Khớp "CONFIRMED", "confirmed", "Confirmed".
```

Nếu body có nhiều dòng, chú ý regex `.` thông thường **không khớp ký tự xuống dòng** trừ khi bật DOTALL, chẳng hạn `(?s).*`. Nếu nghiệp vụ chỉ quan tâm một đoạn cố định giữa thông báo nhiều dòng, `contains(...)` sẽ đơn giản hơn một regex vừa dài vừa phụ thuộc format.

Đừng tự động `trim()` hoặc chuyển lowercase trong matcher trừ khi test chủ đích cho phép biến thể ấy. Khoảng trắng hay chữ hoa/thường đôi khi chính là yêu cầu hiển thị cần bảo vệ.

## 12. Regex quá rộng và regex quá chặt đều có vấn đề

Ví dụ `matches(".*")` hầu như không bảo vệ điều gì ngoài việc chuỗi không-null và có thể khớp regex. Ngược lại, một regex kiểm tra đầy đủ lời chào, tên khách hàng, khoảng trắng, dấu câu và footer có thể làm test đỏ chỉ vì thay đổi nội dung marketing.

| Điều test thật sự cần | Lựa chọn thường phù hợp | Tránh |
| --- | --- | --- |
| Body có mã đơn cụ thể | `contains("O-123")` | `matches(".*")` quá rộng |
| Body phải bắt đầu bằng định danh giao dịch | `startsWith("Xác nhận đơn O-123")` | `contains("O-123")` nếu vị trí quan trọng |
| Tên file phải kết thúc bằng `.csv` | `endsWith(".csv")` | Regex phức tạp cho hậu tố cố định |
| Mã có đúng ba chữ số | `matches("O-\\d{3}")` | `contains("O-")` không kiểm tra số |
| Toàn bộ câu hiển thị phải chính xác | `eq(expectedMessage)` hoặc assert trên dữ liệu trả về | Regex tùy tiện làm mất nghĩa |
| Điều kiện nghiệp vụ phức tạp nhiều field | Matcher trên DTO/`ArgumentCaptor` hoặc assert output | Regex trên chuỗi `toString()` của object |

Một regex do người dùng hoặc dữ liệu ngoài cung cấp có thể chứa metacharacter ngoài ý muốn hoặc mẫu gây **backtracking tốn CPU**. Không dựng regex tùy tiện từ chuỗi không tin cậy; dùng `Pattern.quote` cho các phần phải khớp nguyên văn và chọn mẫu đơn giản trong unit test.

## 13. Matcher khi stubbing: hiểu phạm vi phản hồi

Matcher không chỉ dùng trong `verify`; chúng cũng quyết định **lời gọi nào nhận kết quả stub**.

```java
import java.util.List;

interface TagSearch {
    List<String> search(String query);
}

TagSearch search = org.mockito.Mockito.mock(TagSearch.class);

when(search.search(startsWith("sku:")))
        .thenReturn(List.of("BOOK-001"));
```

Ví dụ này có hai kết quả:

```java
// Có khớp matcher -> nhận kết quả đã stub.
List<String> bySku = search.search("sku:BOOK-001");

// Không khớp matcher -> dùng default answer của mock (thường List rỗng).
List<String> byTitle = search.search("title:Java");
```

Đây là **minh họa cơ chế matcher**, không phải một bài kiểm tra logic tìm kiếm thật. Khi dùng trong test service, hãy:

1. Chạy **service thật**.
2. Stub dependency chỉ theo những truy vấn mà kịch bản cần.
3. Assert kết quả nghiệp vụ, không chỉ assert chính mock trả dữ liệu đã cấu hình.
4. Khi nội dung query là hợp đồng quan trọng, verify đúng query hoặc dùng matcher đủ chặt.

### Phạm vi matcher và strict stubbing

Giả sử test stub:

```java
when(search.search(startsWith("sku:")))
        .thenReturn(List.of("BOOK-001"));
```

nhưng service gọi `search("title:Java")`. Stubbing không khớp; tùy strictness và ngữ cảnh, Mockito có thể báo vấn đề đối số hoặc trả default answer. **Đừng sửa bằng cách đổi ngay thành `anyString()`**: trước hết phải xác định service có thực sự cần tìm theo tiền tố `sku:` không. Matcher quá rộng dễ làm test xanh dù code gọi sai.

## 14. Khi nào dùng eq, argThat hoặc ArgumentCaptor thay vì bốn matcher này?

Bốn matcher chuỗi là lựa chọn tốt nếu hợp đồng của tham số thật sự liên quan đến các quan hệ ký tự đơn giản. Nhưng có những trường hợp công cụ khác rõ hơn:

- **`eq(expected)`:** khi toàn bộ chuỗi là giao thức hoặc mã bắt buộc phải giống chính xác.
- **`argThat(predicate)`:** khi logic đối sánh phức tạp, ví dụ chuỗi không rỗng và chứa hai trường khác nhau.
- **`ArgumentCaptor<String>`:** khi muốn xem nội dung thực tế rồi dùng nhiều assertion JUnit với thông báo lỗi dễ đọc.
- **Đối tượng có cấu trúc:** nếu có thể gửi `NotificationPayload` gồm `orderId`, `amount` và `status` thay vì ghép một chuỗi rồi parse ngược bằng regex, test thường dễ bảo trì hơn.

Ví dụ với `ArgumentCaptor`:

```java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<String> bodyCaptor = ArgumentCaptor.forClass(String.class);

service.confirm("lan@example.test", "O-123", 250_000L);
verify(messages).send(eq("lan@example.test"), bodyCaptor.capture());

String body = bodyCaptor.getValue();
assertTrue(body.contains("O-123"));
assertTrue(body.endsWith("Trạng thái: CONFIRMED"));
```

Đoạn code trên cần `import static org.junit.jupiter.api.Assertions.assertTrue;`. Nếu chỉ có **một** điều kiện chuỗi, `contains` hoặc `endsWith` ngay trong `verify` thường ngắn hơn. Dùng captor khi nhiều assertion trên cùng một tham số tạo thêm giá trị hoặc khi cần quan sát chi tiết object gửi đi.

Hãy nhớ: **verification không chứng minh hệ thống ngoài đã xử lý thành công yêu cầu**. Muốn kiểm tra SMTP, HTTP hoặc message broker thật, cần integration/contract test ở tầng adapter.

## 15. Những lỗi hay gặp và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| `InvalidUseOfMatchersException` | Trộn `contains(...)` với đối số String thường trong cùng lời gọi | Đổi đối số còn lại thành `eq(...)` hoặc dùng matcher cho toàn bộ |
| `matches("O-\\d{3}")` không khớp `"Mã O-123"` | Regex mặc định yêu cầu **khớp toàn chuỗi** | Dùng `contains` nếu chỉ cần đoạn cố định, hoặc `.*...*` nếu cần đoạn regex |
| `matches("a.b")` khớp ngoài dự tính | `.` trong regex là ký tự bất kỳ | Dùng `"a\\.b"` trong Java hoặc `contains("a.b")` |
| Regex không biên dịch trong Java | Dùng `"\d"` thay vì `"\\d"` | Escape hai tầng: string literal `"\\d"` |
| Verify thất bại khi đối số là `null` | Matcher chuỗi không khớp `null` | Xem lại hợp đồng; dùng `isNull` hoặc `argThat` nếu thật sự cần |
| Verify hỏng khi đổi cách viết câu chữ | Matcher kiểm tra quá nhiều chi tiết format | Chỉ kiểm tra đoạn/prefix/suffix là hợp đồng, hoặc dùng payload có cấu trúc |
| Test xanh dù service dùng sai query | `anyString()` hoặc regex quá rộng | Chọn matcher chính xác hơn, thêm nhánh đối lập |
| Dùng matcher ngoài `when`/`verify` | Matcher trả giá trị giả, không phải predicate bình thường | Dùng `String.contains` hoặc `Pattern` khi kiểm tra dữ liệu trực tiếp |
| Regex dùng dấu gạch đứng nhưng kết quả lạ | Dấu gạch đứng là phép lựa chọn trong regex | Escape dấu gạch đứng ở cả regex và Java string; xem mục 9 |

Trước khi đổi một matcher đang thất bại, hãy xem **đối số thực tế Mockito báo ra**. Có thể test đang bắt được lỗi thật như gửi sai người nhận, thiếu mã đơn hoặc sai trạng thái; không nên nới matcher cho test xanh mà chưa hiểu khác biệt.

## 16. Bài tập thực hành

Giả sử hệ thống có port:

```java
interface AuditPort {
    void record(String category, String detail);
}
```

Service thật ghi audit sau khi tạo đơn, với nội dung đại loại:

```text
order=O-804 | action=CREATED | actor=user-42 | result=SUCCESS
```

Hãy viết unit test Mockito cho bốn yêu cầu độc lập:

1. **Chuỗi con:** detail phải chứa `"action=CREATED"`.
2. **Tiền tố:** detail phải bắt đầu bằng `"order=O-804"`.
3. **Hậu tố:** detail phải kết thúc bằng `"result=SUCCESS"`.
4. **Regex:** detail phải tuân theo cấu trúc `order=O-` + đúng ba chữ số + `" | action=CREATED | actor=user-"` + một hay nhiều chữ số + `" | result=SUCCESS"`.

Với tất cả test, `category` phải đúng `"ORDER"`. Dùng `eq("ORDER")` kết hợp matcher cho `detail`. Không stub `record(...)` vì đó là method `void` trên mock; chỉ verify tương tác thực sự diễn ra.

### Gợi ý lời giải matcher

```java
verify(audit).record(eq("ORDER"), contains("action=CREATED"));

verify(audit).record(eq("ORDER"), startsWith("order=O-804"));

verify(audit).record(eq("ORDER"), endsWith("result=SUCCESS"));

verify(audit).record(
        eq("ORDER"),
        matches(
            "order=O-\\d{3} \\| action=CREATED"
            + " \\| actor=user-\\d+ \\| result=SUCCESS"
        )
);
```

Các dòng trên là **gợi ý độc lập**, cần được đặt trong những test đã thực sự gọi service để `audit.record(...)` xảy ra; `audit` là mock của `AuditPort`. Trong thực tế có thể chọn ít matcher hơn nếu chỉ một số điều kiện thuộc hợp đồng.

Thử thay body bằng `"order=O-804 | action=FAILED | actor=user-42 | result=SUCCESS"` và dự đoán matcher nào còn khớp. Sau đó thử đổi `category` thành `"USER"`: tất cả lệnh verify dùng `eq("ORDER")` phải thất bại. Bài tập này giúp thấy **mức độ mạnh/yếu của từng điều kiện đối sánh**.

## 17. Ghi nhớ

**`contains`, `startsWith` và `endsWith` đối sánh ký tự nguyên văn**, lần lượt theo chuỗi con, tiền tố và hậu tố. **`matches` đối sánh regex trên toàn bộ chuỗi**, cần cẩn thận với cú pháp regex và escape trong Java string literal. Cả bốn không khớp `null`.

Trong Mockito, matcher phải nằm trong **stubbing hoặc verification** và **tất cả đối số trong cùng lời gọi** phải dùng matcher nếu đã dùng bất kỳ matcher nào; `eq(...)` giải quyết các tham số cần khớp chính xác. Hãy chọn matcher thể hiện đúng yêu cầu nghiệp vụ, kết hợp assert kết quả và verify tác dụng phụ vừa đủ — không nới điều kiện đến mức che bug, cũng không mô tả quá chi tiết những đoạn văn bản dễ thay đổi khi refactor.
