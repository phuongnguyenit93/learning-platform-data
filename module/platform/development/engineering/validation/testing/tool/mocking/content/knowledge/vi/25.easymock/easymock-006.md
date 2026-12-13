# Đối sánh và thu thập tham số trong EasyMock

Khi kiểm thử Java với test double, không phải lúc nào đối số thật truyền vào dependency cũng giống hệt đối tượng được dựng sẵn trong test. Một service có thể chuẩn hóa email, tạo một DTO mới, thêm thời điểm đăng ký, hoặc gửi nhiều sự kiện đến một cổng ngoài. Để biết service **đã gửi dữ liệu nào**, EasyMock cung cấp hai nhóm công cụ:

- **Argument matcher:** mô tả điều kiện để một lời gọi mock được chấp nhận, ví dụ `eq("VN")`, `anyInt()`, `isA(AccountDraft.class)` hoặc `and(geq(1), leq(10))`.
- **Capture:** giữ lại đối số thực tế khi mock nhận lời gọi, sau đó test dùng `getValue()` hoặc `getValues()` để assert dữ liệu nghiệp vụ.

Điểm khác biệt đáng nhớ so với Mockito là EasyMock thường vận hành qua **ba pha: record → replay → verify**. Ta ghi kỳ vọng trong pha record; bật mock bằng `replay(mock)`; gọi **SUT thật** trong pha replay; cuối cùng `verify(mock)` để xác nhận các lời gọi kỳ vọng đã xuất hiện.

> Matcher giúp xác định lời gọi nào phù hợp; Capture giúp xem **đối tượng thực sự được truyền qua ranh giới**. Đừng dùng matcher rộng để che một bug, cũng đừng capture tất cả khi một `eq(...)` đơn giản đã bảo vệ đúng hợp đồng.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài này, bạn có thể:

1. Nêu vai trò của `expect(...)`, `expectLastCall()`, `replay(...)` và `verify(...)` trong EasyMock.
2. Dùng `eq`, `same`, `isA`, `anyObject`, `anyString`, `startsWith`, `contains`, `matches` và matcher cho số.
3. Tuân thủ quy tắc **khi một đối số dùng matcher thì mọi đối số của cùng lời gọi phải dùng matcher**.
4. Ghép các điều kiện bằng `and(...)`, `or(...)` và `not(...)` khi cần.
5. Tạo `Capture<T>` bằng `newCapture()` hoặc `Capture.newInstance()`, rồi dùng `capture(...)` trong kỳ vọng.
6. Phân biệt `CaptureType.LAST`, `FIRST`, `ALL` và `NONE` cùng cách đọc dữ liệu an toàn.
7. Thu thập tham số nguyên thủy bằng `captureInt(...)`, `captureLong(...)` và các phương thức phù hợp.
8. Dùng matcher và Capture để kiểm tra DTO được tạo trong SUT mà không khóa test vào quá nhiều chi tiết nội bộ.
9. Biết khi nào `IArgumentMatcher` hoặc `IAnswer` thực sự cần thiết.
10. So sánh EasyMock Capture với Mockito `ArgumentCaptor`, giữ test dễ bảo trì khi refactor.

## 2. EasyMock khác Mockito ở vòng đời kiểm thử thế nào?

Trong Mockito, bạn thường stub bằng `when(mock.method(...)).thenReturn(...)` rồi gọi service và `verify(mock)`. EasyMock có **record mode** và **replay mode** phân biệt rõ:

```java
import static org.easymock.EasyMock.*;

PricePort prices = mock(PricePort.class);

// RECORD: ghi lời gọi mong đợi và phản hồi.
expect(prices.lookup("BOOK-1")).andReturn(120_000L);

// Chuyển sang REPLAY trước khi gọi SUT.
replay(prices);

// ACT: code thật có thể gọi prices.lookup("BOOK-1").
long amount = prices.lookup("BOOK-1");

// VERIFY: xác nhận kỳ vọng đã được sử dụng.
verify(prices);
```

Ví dụ này chỉ minh họa API:

```java
interface PricePort {
    long lookup(String sku);
}
```

Trong bài test nghiệp vụ, **không nên tự gọi `prices.lookup(...)` trong phần Act chỉ để “ăn” kỳ vọng**. Hãy gọi một `PriceService` thật sử dụng `PricePort`, rồi assert đầu ra. Bài sẽ làm như vậy ở mục 6–10.

### Lời gọi nào thuộc từng pha?

| Pha | Làm gì? | Dấu hiệu |
| --- | --- | --- |
| Tạo mock | Tạo test double cho interface/class phù hợp | `mock(Port.class)` |
| Record | Đăng ký method, đối số, phản hồi, số lần gọi | `expect(...).andReturn(...)` |
| Replay | Kích hoạt kiểm tra khi SUT gọi mock | `replay(mock)` |
| Act + Assert | Gọi **SUT thật**, assert dữ liệu/exception | `service.execute(...)`, `assertEquals(...)` |
| Verify | Xác nhận đủ các kỳ vọng đã ghi | `verify(mock)` |

Với `mock(...)` thông thường, EasyMock không mặc định bắt buộc mọi lời gọi phải theo đúng thứ tự ghi expectation; `strictMock(...)` dùng khi **thứ tự thực sự là một phần hợp đồng**. `niceMock(...)` cho phép một số lời gọi ngoài kỳ vọng với phản hồi mặc định và do đó có nguy cơ che tương tác sai. Đối với unit test nghiệp vụ, thường nên bắt đầu bằng `mock(...)`.

## 3. Thiết lập JUnit Jupiter và EasyMock

Bạn có thể dùng EasyMock trực tiếp trong phương thức `@Test` của JUnit 5, không cần extension nếu muốn tự quản lý mock:

```kotlin
// build.gradle.kts - thay version cho phù hợp dự án.
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:<junit-version>")
    testImplementation("org.easymock:easymock:<easymock-version>")
}

tasks.test {
    useJUnitPlatform()
}
```

`<junit-version>` và `<easymock-version>` là chỗ điền phiên bản thật, **không phải chuỗi version để chạy nguyên văn**. Dự án có thể quản lý versions qua catalog/BOM.

Các import thường gặp:

```java
import org.easymock.Capture;
import org.easymock.CaptureType;
import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.*;
import static org.junit.jupiter.api.Assertions.*;
```

Trong ví dụ người học nên cân nhắc **import tường minh** những static method đã dùng khi đưa vào code production/test thật; wildcard `*` ở đây nhằm giữ ví dụ ngắn.

EasyMock cũng có `EasyMockExtension` cho JUnit Jupiter (từ các dòng EasyMock hỗ trợ JUnit 5), nhưng **extension chỉ hỗ trợ chuẩn bị annotation/fixture**, không có nghĩa mọi mock tự động chuyển sang replay hoặc tự verify thay test. Khi học matcher và capture, gọi `mock(...)`, `replay(...)` và `verify(...)` tường minh sẽ dễ quan sát hơn.

## 4. Lời gọi thông thường dùng equals() trước khi thêm matcher

Ví dụ:

```java
expect(prices.lookup("BOOK-1")).andReturn(120_000L);
```

Không có matcher, EasyMock so sánh đối số object bằng **`equals(...)`** theo quy tắc mặc định. Lời gọi `lookup("BOOK-2")` không phải kỳ vọng đã ghi cho `"BOOK-1"`.

Nếu bạn muốn nhấn mạnh so sánh giá trị:

```java
expect(prices.lookup(eq("BOOK-1")))
        .andReturn(120_000L);
```

Hai cách đều biểu diễn cùng ý nghĩa trong trường hợp này. **Không cần dùng `eq(...)` cho mọi tham số khi không có matcher khác trong cùng lời gọi**.

Khi so sánh reference type:

- `eq(expected)` dùng **equality**.
- `same(expected)` yêu cầu **đúng cùng object instance**.
- `isA(Type.class)` yêu cầu tham số là instance của kiểu mong đợi (và subtype), không khớp `null`.
- `notNull()`/`isNull()` diễn đạt yêu cầu có hoặc không có đối tượng.

Nếu SUT tự tạo DTO mới nhưng có cùng dữ liệu, `same(...)` thường **quá chặt**. Nó khiến test phụ thuộc việc service có giữ đúng object reference hay không, thay vì kết quả nghiệp vụ.

## 5. Quy tắc quan trọng: tất cả đối số cùng lời gọi phải dùng matcher

Giả sử interface:

```java
interface AccountDirectory {
    String create(String tenantId, AccountDraft draft);
}
```

Đây là **cách viết sai** khi chỉ một đối số dùng matcher:

```java
// SAI: trộn đối số literal với matcher trong cùng lời gọi.
expect(directory.create("tenant-vn", capture(draftCapture)))
        .andReturn("A-42");
```

Khi đã dùng `capture(draftCapture)`, đó là **một argument matcher**. Đối số tenant cũng phải được biểu diễn bằng matcher:

```java
// ĐÚNG: mỗi đối số đều là matcher.
expect(directory.create(eq("tenant-vn"), capture(draftCapture)))
        .andReturn("A-42");
```

Quy tắc này áp dụng tương tự:

```java
// SAI:
expect(rate.quote("HCM", anyInt())).andReturn(20_000L);

// ĐÚNG:
expect(rate.quote(eq("HCM"), anyInt())).andReturn(20_000L);
```

Trong snippet cuối, `rate` là đối tượng kiểu `RatePort` với `long quote(String zone, int packages)`. Đừng dán từng snippet vào cùng class test nếu chưa khai báo các biến và interface tương ứng.

**Lý do:** matcher của EasyMock được đăng ký trong quá trình record. Khi lời gọi mock có một số tham số dùng matcher và một số tham số dùng literal, framework không có mô tả đối sánh nhất quán cho toàn bộ argument list. Hãy diễn đạt **toàn bộ** kỳ vọng dưới dạng matcher, ví dụ `eq(...)` cho giá trị cố định.

## 6. Ví dụ xuyên suốt: service đăng ký tài khoản

Ta kiểm thử một use case **thật**: người dùng đăng ký tài khoản; service kiểm tra input, chuẩn hóa email, tạo `AccountDraft`, gọi directory và phát sự kiện sau khi nhận được account ID. Hai dependency ngoài được thay bằng EasyMock.

### 6.1. Model và port

```java
import java.time.Instant;

record RegistrationRequest(
        String tenantId,
        String email,
        String plan) {
}

record AccountDraft(
        String normalizedEmail,
        String plan,
        String source,
        Instant createdAt) {
}

record AccountRegistered(
        String accountId,
        String normalizedEmail,
        String plan) {
}

record RegistrationReceipt(
        String accountId,
        String normalizedEmail) {
}

interface AccountDirectory {
    String create(String tenantId, AccountDraft draft);
}

interface AccountEvents {
    void published(AccountRegistered event);
}
```

`AccountDirectory` đại diện cho thao tác lưu trữ hoặc API quản lý tài khoản. `AccountEvents` đại diện cho cổng phát sự kiện. Vì hai port có thể chạm database/message broker, unit test sẽ dùng EasyMock; những `record` thuần là **object thật**, không cần mock.

### 6.2. SUT thật

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Locale;
import java.util.Objects;

final class RegistrationService {
    private final AccountDirectory directory;
    private final AccountEvents events;
    private final Clock clock;

    RegistrationService(
            AccountDirectory directory,
            AccountEvents events,
            Clock clock) {
        this.directory = Objects.requireNonNull(directory);
        this.events = Objects.requireNonNull(events);
        this.clock = Objects.requireNonNull(clock);
    }

    RegistrationReceipt register(RegistrationRequest request) {
        if (request == null
                || request.tenantId() == null
                || request.tenantId().isBlank()
                || request.email() == null
                || request.email().isBlank()
                || request.plan() == null
                || (!"BASIC".equals(request.plan())
                    && !"PRO".equals(request.plan()))) {
            throw new IllegalArgumentException("Yêu cầu đăng ký không hợp lệ");
        }

        String email = request.email()
                .strip()
                .toLowerCase(Locale.ROOT);
        if (!email.contains("@")) {
            throw new IllegalArgumentException("Email không hợp lệ");
        }

        AccountDraft draft = new AccountDraft(
                email, request.plan(), "SELF_SERVICE", clock.instant());

        String accountId = directory.create(
                request.tenantId(), draft);
        if (accountId == null || accountId.isBlank()) {
            throw new IllegalStateException("Không tạo được account ID");
        }

        events.published(new AccountRegistered(
                accountId, email, request.plan()));

        return new RegistrationReceipt(accountId, email);
    }
}
```

Hợp đồng trong bài:

1. Input sai bị từ chối **trước mọi I/O**.
2. Email được `strip()` và `toLowerCase(Locale.ROOT)` theo quy tắc đơn giản của ví dụ.
3. `AccountDraft` được gắn `source = "SELF_SERVICE"` và thời gian từ `Clock` được inject.
4. Directory nhận đúng tenant và draft, trả ID.
5. Khi ID hợp lệ, service phát đúng một `AccountRegistered` rồi trả `RegistrationReceipt`.
6. Nếu ID rỗng, service không phát sự kiện thành công.

**Giới hạn:** kiểm tra email bằng `contains("@")` chỉ minh họa, không phải bộ xác thực email production. Trong hệ thống thật, việc chuẩn hóa địa chỉ email, tenant và chính sách định danh phải được quyết định theo hợp đồng cụ thể; không nên làm mất thông tin quan trọng của địa chỉ.

## 7. Thu thập AccountDraft thực tế bằng Capture<T>

Khi SUT **tạo DTO mới**, test có thể capture nó để assert các field quan trọng. Dùng `newCapture()` của EasyMock hoặc `Capture.newInstance()`.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.easymock.Capture;
import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.*;
import static org.junit.jupiter.api.Assertions.*;

class RegistrationServiceEasyMockTest {

    @Test
    void captureDraftDuocTaoTuInput() {
        AccountDirectory directory = mock(AccountDirectory.class);
        AccountEvents events = mock(AccountEvents.class);

        Instant fixedTime = Instant.parse("2026-08-01T08:30:00Z");
        Clock clock = Clock.fixed(fixedTime, ZoneOffset.UTC);
        RegistrationService service =
                new RegistrationService(directory, events, clock);

        Capture<AccountDraft> draftCapture = newCapture();

        // RECORD: capture() đóng vai trò argument matcher.
        expect(directory.create(
                eq("tenant-vn"),
                capture(draftCapture)))
                .andReturn("A-42");

        events.published(eq(new AccountRegistered(
                "A-42", "lan@example.test", "PRO")));

        // REPLAY cả hai port trước khi gọi service thật.
        replay(directory, events);

        RegistrationReceipt receipt = service.register(
                new RegistrationRequest(
                        "tenant-vn", " LAN@EXAMPLE.TEST ", "PRO"));

        assertEquals(
                new RegistrationReceipt("A-42", "lan@example.test"),
                receipt);

        verify(directory, events);

        // Kiểm tra dữ liệu thực sự đã truyền sang directory.
        assertTrue(draftCapture.hasCaptured());
        assertEquals(new AccountDraft(
                "lan@example.test",
                "PRO",
                "SELF_SERVICE",
                fixedTime), draftCapture.getValue());
    }
}
```

Đây là một test **đầy đủ về vòng đời**:

- `mock(...)` tạo dependency giả, service vẫn là object thật.
- `expect(directory.create(...))` ghi lời gọi trả ID, trong đó `capture(...)` tiếp nhận DTO ở replay.
- Method `void` `events.published(...)` được ghi trực tiếp trong record, không dùng `expect(...)`.
- `replay(...)` chuyển cả hai mock sang chế độ kiểm tra lời gọi.
- `service.register(...)` chạy validation, chuẩn hóa email, tạo DTO và phát sự kiện.
- `verify(...)` xác nhận các expectation đã xảy ra theo số lần mặc định.
- `draftCapture.getValue()` cho phép assert **nội dung AccountDraft**, bao gồm thời điểm do test kiểm soát.

Điểm quan trọng: **Capture không thực hiện assert thay bạn.** Nó chỉ giữ dữ liệu; test phải kiểm tra các trường cần bảo vệ. Cũng không cần capture `AccountRegistered` ở test này vì có thể so sánh trực tiếp record bằng `eq(new AccountRegistered(...))`.

## 8. Capture được ghi ở lúc nào và đọc lúc nào?

`capture(draftCapture)` đặt vào **pha record** như một matcher, nhưng giá trị mà test quan tâm là **đối số thật từ lời gọi trong pha replay**.

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant M as AccountDirectory mock
    participant S as RegistrationService thật
    participant C as Capture<AccountDraft>
    T->>M: RECORD expect(create(eq(tenant), capture(C)))
    T->>M: replay(mock)
    T->>S: register(request)
    S->>M: create(tenant, draftThuc)
    M->>C: lưu draftThuc
    M-->>S: "A-42"
    S-->>T: RegistrationReceipt
    T->>M: verify(mock)
    T->>C: getValue()
    C-->>T: draftThuc
```

Đừng gọi `getValue()` **trước khi SUT thực sự đi qua lời gọi khớp**. Nếu chưa capture gì, `getValue()` có thể báo `AssertionError`. Để kiểm tra trước khi lấy, dùng `hasCaptured()`.

`Capture` có thể ghi được `null`. Khi đó `hasCaptured()` có thể là `true` trong khi `getValue()` là `null`. Vì vậy **“chưa từng capture” khác “đã capture một đối số null”**.

**Không tái sử dụng một Capture có state từ test trước** nếu không cố ý kiểm tra nhiều lượt. Mỗi test nên tạo `Capture` mới; nếu thật sự cần dùng lại trong cùng test, `Capture.reset()` đưa nó về trạng thái chưa capture.

## 9. Capture không tự bảo đảm đối số hợp lệ

Trong ví dụ mục 7, một `capture(draftCapture)` riêng lẻ có thể chấp nhận nhiều giá trị, kể cả đối số không đáp ứng điều kiện nghiệp vụ. Test phát hiện sai bằng **assertion sau Act**.

Nếu muốn yêu cầu ngay từ đầu rằng đối số phải là một `AccountDraft` không-null, có thể kết hợp matcher:

```java
Capture<AccountDraft> draftCapture = newCapture();

expect(directory.create(
        eq("tenant-vn"),
        and(isA(AccountDraft.class), capture(draftCapture))))
        .andReturn("A-42");
```

`isA(AccountDraft.class)` mô tả type; `capture(...)` thu đối số thực tế. `and(...)` yêu cầu hai matcher cùng thỏa.

**Chỉ làm vậy nếu yêu cầu non-null/type là quan trọng ngay ở ranh giới**. Với Java method nhận `AccountDraft`, compiler thường đã kiểm tra type tĩnh; assertion `assertNotNull(draftCapture.getValue())` hoặc so sánh record sau Act có thể dễ hiểu hơn.

Đặc biệt, **đừng dùng `and(...)` để nhồi mọi validation nghiệp vụ vào matcher**. Nếu một DTO có bảy trường, capture nó và assert những trường cần thiết thường cho thông báo lỗi rõ hơn.

## 10. Những matcher cơ bản: lựa chọn theo ý nghĩa

| Matcher | Điều kiện | Dùng khi |
| --- | --- | --- |
| `eq("VN")` | Đối số bằng giá trị mong đợi theo equality | Tenant/currency/ID phải chính xác |
| `same(reference)` | Cùng object instance, không chỉ bằng giá trị | Hợp đồng yêu cầu truyền nguyên object, không sao chép |
| `anyString()` | Chấp nhận đối số String theo matcher thư viện | Giá trị không thuộc hợp đồng của test hiện tại |
| `anyInt()`, `anyLong()` | Chấp nhận giá trị primitive tương ứng | Muốn kiểm tra nhánh bất kể số cụ thể |
| `anyObject()`, `anyObject(T.class)` | Chấp nhận đối số object theo matcher | Không cần ràng buộc nội dung |
| `isA(AccountDraft.class)` | Object là instance của kiểu/subtype, không chấp nhận `null` | Yêu cầu một DTO thuộc kiểu xác định |
| `isNull()`, `notNull()` | Kiểm tra null/non-null | Phân biệt input thiếu và hiện diện |
| `startsWith("ORD-")` | Chuỗi bắt đầu bằng prefix | Kiểm tra tiền tố ID |
| `endsWith("@example.test")` | Chuỗi kết thúc theo suffix | Chỉ khi suffix là hợp đồng |
| `contains("ERROR")` | Chuỗi chứa đoạn con | Kiểm tra thông điệp/lý do |
| `matches("[A-Z]{2}-[0-9]+")` | Chuỗi khớp regex | Kiểm tra cấu trúc chuỗi |
| `find("[0-9]+")` | Regex xuất hiện trong chuỗi con | Khi không cần khớp toàn bộ |
| `geq(1)`, `leq(10)` | Số >= 1 hoặc <= 10 | Khoảng giá trị của tham số |
| `aryEq(expectedArray)` | So sánh nội dung mảng | API cũ nhận array thay vì collection |

EasyMock hỗ trợ nhiều overload primitive và reference cho một số matcher. Khi dùng mã thật, chọn overload phù hợp với **kiểu khai báo của method** để Java không suy luận sai type hoặc phát sinh lỗi compile.

### eq khác same ra sao?

```java
record CustomerKey(String value) {}

CustomerKey first = new CustomerKey("C-42");
CustomerKey second = new CustomerKey("C-42");

assertEquals(first, second); // record so sánh bằng nội dung.
assertNotSame(first, second);
```

Nếu port nhận `CustomerKey`, `eq(first)` khớp một `CustomerKey` khác có cùng value; `same(first)` chỉ khớp chính instance `first`. Đừng chọn `same(...)` chỉ vì bạn muốn test “chặt”: nó có thể làm test đỏ khi SUT tạo bản sao hợp lệ.

## 11. Matcher chuỗi: tránh chấp nhận dữ liệu quá rộng

Giả sử SUT gọi:

```java
interface EmailDirectory {
    boolean exists(String tenantId, String email);
}
```

Nếu test cần bảo vệ **đúng email sau chuẩn hóa**:

```java
expect(directory.exists(
        eq("tenant-vn"),
        eq("lan@example.test")))
        .andReturn(false);
```

Không nên mặc định dùng:

```java
expect(directory.exists(anyString(), anyString()))
        .andReturn(false);
```

vì nó có thể cho phép SUT gửi nhầm tenant hoặc email mà test vẫn xanh. Trong nghiệp vụ phân tách khách hàng theo tenant, **tenant ID sai có thể là bug nghiêm trọng**.

Matcher chuỗi có giá trị khi **hình dạng** mới là hợp đồng:

```java
expect(directory.exists(
        eq("tenant-vn"),
        matches("[a-z0-9._%+-]+@example[.]test")))
        .andReturn(false);
```

Tuy nhiên regex có thể quá chặt hoặc quá rộng so với quy tắc email thật. Hãy dùng matcher chỉ cho những điều **hợp đồng mong muốn**, không biến matcher thành một hệ thống validation riêng biệt vô tình khác production.

## 12. Matcher khoảng giá trị và phép kết hợp logic

EasyMock hỗ trợ `and(...)`, `or(...)` và `not(...)` để kết hợp các matcher.

Ví dụ port báo giá:

```java
interface RatePort {
    long quote(String zone, int packages);
}
```

Ta muốn chấp nhận hai khu vực và số kiện trong khoảng 1–5:

```java
RatePort rates = mock(RatePort.class);

expect(rates.quote(
        or(eq("HCM"), eq("HN")),
        and(geq(1), leq(5))))
        .andReturn(20_000L)
        .times(2);

replay(rates);

assertEquals(20_000L, rates.quote("HCM", 2));
assertEquals(20_000L, rates.quote("HN", 4));

verify(rates);
```

Ví dụ gọi trực tiếp mock để làm rõ **hành vi matcher và số lần**, không phải một unit test đầy đủ của service nghiệp vụ.

Với `not(...)`:

```java
expect(rates.quote(
        not(eq("HCM")),
        geq(1)))
        .andReturn(25_000L);
```

**Lưu ý:** đoạn `not(...)` là kỳ vọng minh họa **trong pha record của một mock riêng/chưa replay**. Nếu dán nó sau `replay(rates)` của snippet trước sẽ sai vòng đời EasyMock. Hãy đặt expectation trước `replay(...)` trong test thực.

Không nên lạm dụng `or(and(...), not(...))` nhiều tầng nếu một `eq(...)` hoặc nhiều test riêng diễn đạt nghiệp vụ rõ hơn.

## 13. Một số matcher về số và Comparable

Ngoài các matcher so sánh `lt`, `leq`, `geq`, `gt`, EasyMock hỗ trợ:

- `eq(expected, delta)` cho `float`/`double` trong sai số cho phép.
- `cmpEq(value)` so sánh qua `Comparable.compareTo(...) == 0`.
- `cmp(value, comparator, operator)` cho phép so sánh bằng comparator và toán tử logic.

### BigDecimal: equals và compareTo không giống nhau

`BigDecimal` có scale. Ví dụ:

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("10.0");
BigDecimal b = new BigDecimal("10.00");

assertNotEquals(a, b); // equals xét cả scale.
assertEquals(0, a.compareTo(b));
```

Nếu contract mong muốn **giá trị số học tương đương bất kể scale**, `cmpEq(...)` có thể phù hợp:

```java
interface CreditLimitPort {
    boolean accept(BigDecimal amount);
}

CreditLimitPort limit = mock(CreditLimitPort.class);

expect(limit.accept(cmpEq(new BigDecimal("10.0"))))
        .andReturn(true);
replay(limit);

assertTrue(limit.accept(new BigDecimal("10.00")));
verify(limit);
```

Nếu scale **thuộc hợp đồng** (ví dụ lưu số chữ số thập phân theo đơn vị tiền), `eq(...)` có thể đúng hơn. Hãy chọn theo domain, không phải “matcher nào làm test xanh”.

Trong module mocking, đặc biệt tránh dùng `double` cho số tiền tài chính nếu có thể sử dụng đơn vị tiền nhỏ nhất bằng `long` hoặc `BigDecimal`.

## 14. Thu thập tham số của method void

EasyMock **không bọc lời gọi `void` trong `expect(...)`**. Ta ghi trực tiếp lời gọi của mock, rồi `expectLastCall()` nếu muốn ràng buộc số lần hoặc exception.

Ví dụ service thật công bố sự kiện:

```java
interface EventPublisher {
    void publish(AccountRegistered event);
}
```

Test:

```java
EventPublisher publisher = mock(EventPublisher.class);
Capture<AccountRegistered> eventCapture = newCapture();

// RECORD: phương thức void.
publisher.publish(capture(eventCapture));
expectLastCall().once();

replay(publisher);

// Trong test nghiệp vụ, SUT thật sẽ gọi publish(...).
publisher.publish(new AccountRegistered(
        "A-42", "lan@example.test", "PRO"));

verify(publisher);
assertEquals(
        new AccountRegistered("A-42", "lan@example.test", "PRO"),
        eventCapture.getValue());
```

Ở đây dòng gọi `publisher.publish(...)` trong pha replay **chỉ minh họa cơ chế capture void**. Test hoàn chỉnh nên gọi service thật để tạo event, không nên viết một bài test chỉ chứng minh mock khớp với expectation do chính test tạo.

`expectLastCall().once()` làm tần suất kỳ vọng hiển thị rõ; nếu bỏ nó, EasyMock mặc định cũng đợi **một lần gọi** cho kỳ vọng thông thường.

## 15. CaptureType: LAST, FIRST, ALL và NONE

`Capture<T>` có thể được cấu hình để giữ một hoặc nhiều đối số của những lời gọi khớp:

| CaptureType | Dữ liệu giữ lại | Khi phù hợp |
| --- | --- | --- |
| `LAST` | Lần capture cuối, mặc định của `newCapture()` | Một lời gọi hoặc chỉ cần giá trị gần nhất |
| `FIRST` | Lần capture đầu tiên | Cần kiểm chứng lệnh/sự kiện mở đầu |
| `ALL` | Tất cả giá trị được capture **theo thứ tự** | Một batch nhiều sự kiện |
| `NONE` | Không lưu giá trị | Khi cần cơ chế matcher/cấu hình chung nhưng không cần dữ liệu |

Tạo:

```java
Capture<AccountRegistered> last = newCapture();
Capture<AccountRegistered> first =
        newCapture(CaptureType.FIRST);
Capture<AccountRegistered> all =
        newCapture(CaptureType.ALL);
Capture<AccountRegistered> none =
        newCapture(CaptureType.NONE);
```

`Capture.newInstance()` và `Capture.newInstance(CaptureType.ALL)` là cách viết tương ứng bằng factory trên chính class `Capture`.

**Lưu ý về cách đọc:**

- Với một capture, `getValue()` trả giá trị được giữ.
- Với nhiều capture trong `ALL`, dùng `getValues()`. Theo API, `getValue()` có thể ném `AssertionError` nếu không có giá trị hoặc có **nhiều hơn một** giá trị.
- `hasCaptured()` giúp phân biệt chưa capture với trường hợp đã capture một giá trị `null`.
- `getValues()` trả về danh sách mà API cho phép truy cập; test nên **đọc/snapshot**, không sửa danh sách nội bộ nếu không có lý do rõ ràng.

Chỉ dùng `ALL` khi thứ tự các sự kiện **có ý nghĩa với kết quả cần kiểm chứng** hoặc khi cần assert tập các giá trị đã gửi. Với các sự kiện độc lập chạy đa luồng, thứ tự capture có thể phụ thuộc scheduling; đừng khẳng định thứ tự trừ khi hợp đồng yêu cầu.

## 16. Ví dụ CaptureType.ALL: thu thập nhiều message trong một lần gọi service

Ta tạo một service khác gửi nhiều thông báo qua một port. Nó kiểm tra toàn bộ danh sách input **trước khi** phát bất kỳ message nào.

### 16.1. Model và service thật

```java
import java.util.List;
import java.util.Objects;

record OutboundMessage(
        String campaignId,
        String recipient,
        int sequence) {
}

interface MessagePublisher {
    void publish(OutboundMessage message);
}

final class CampaignService {
    private final MessagePublisher publisher;

    CampaignService(MessagePublisher publisher) {
        this.publisher = Objects.requireNonNull(publisher);
    }

    int dispatch(String campaignId, List<String> recipients) {
        if (campaignId == null || campaignId.isBlank()
                || recipients == null || recipients.isEmpty()
                || recipients.stream().anyMatch(
                        email -> email == null || email.isBlank())) {
            throw new IllegalArgumentException(
                    "Chiến dịch hoặc danh sách người nhận không hợp lệ");
        }

        int sequence = 0;
        for (String recipient : recipients) {
            publisher.publish(new OutboundMessage(
                    campaignId, recipient, ++sequence));
        }
        return sequence;
    }
}
```

### 16.2. Test thu thập cả hai message

```java
import java.util.List;
import org.easymock.Capture;
import org.easymock.CaptureType;
import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.*;
import static org.junit.jupiter.api.Assertions.*;

class CampaignServiceEasyMockTest {

    @Test
    void captureTatCaMessageTheoThuTuPhat() {
        MessagePublisher publisher = mock(MessagePublisher.class);
        Capture<OutboundMessage> captured =
                newCapture(CaptureType.ALL);

        publisher.publish(capture(captured));
        expectLastCall().times(2);

        replay(publisher);

        CampaignService service = new CampaignService(publisher);
        int result = service.dispatch(
                "WEL-01",
                List.of("a@example.test", "b@example.test"));

        assertEquals(2, result);
        verify(publisher);

        assertEquals(
                List.of(
                    new OutboundMessage(
                            "WEL-01", "a@example.test", 1),
                    new OutboundMessage(
                            "WEL-01", "b@example.test", 2)),
                captured.getValues());
    }
}
```

Test này kiểm tra **SUT thật** đã tạo hai `OutboundMessage`, đánh số 1 và 2, truyền đúng người nhận theo thứ tự danh sách. `CaptureType.ALL` hợp lý vì nghiệp vụ của `CampaignService.dispatch` cố ý phát theo thứ tự input.

**Không cần dùng `CaptureType.ALL` để đếm mọi lời gọi nếu chỉ quan tâm số lượng.** `expectLastCall().times(2)` đã mô tả số lần; capture có thêm ý nghĩa khi cần kiểm tra **nội dung của từng message**.

### Test input sai không gửi message

```java
@Test
void recipientRongKhongDuocPhatBatKyMessageNao() {
    MessagePublisher publisher = mock(MessagePublisher.class);
    CampaignService service = new CampaignService(publisher);

    // Không ghi expectation publish nào.
    replay(publisher);

    assertThrows(IllegalArgumentException.class,
            () -> service.dispatch(
                    "WEL-01", List.of("a@example.test", " ")));

    verify(publisher);
}
```

Đoạn test thứ hai được đặt trong `CampaignServiceEasyMockTest` ở trên. Với `mock(...)` thông thường, nếu service gọi `publish(...)` khi không có expectation, EasyMock sẽ phản ánh **lời gọi không mong đợi**; nếu không gọi gì, verify hoàn tất.

## 17. Thu thập đối số primitive bằng captureInt/captureLong

`capture(Capture<T>)` dành cho reference type; các tham số primitive có các matcher capture riêng để tránh sai kiểu hoặc auto-boxing không phù hợp.

Ví dụ:

```java
interface QuotePort {
    long quote(String zone, int packages);
}

QuotePort quotePort = mock(QuotePort.class);
Capture<Integer> packagesCapture = newCapture();

expect(quotePort.quote(
        eq("HCM"),
        captureInt(packagesCapture)))
        .andReturn(20_000L);

replay(quotePort);

long result = quotePort.quote("HCM", 3);

verify(quotePort);
assertEquals(20_000L, result);
assertEquals(Integer.valueOf(3), packagesCapture.getValue());
```

Ví dụ gọi trực tiếp mock để minh họa **API capture primitive**. Trong test nghiệp vụ, hãy để một service thật gọi `quote(...)`.

Các phương thức tương ứng gồm `captureLong(Capture<Long>)`, `captureBoolean(Capture<Boolean>)`, `captureDouble(...)`, `captureFloat(...)` và các primitive khác mà EasyMock hỗ trợ.

**Cảnh báo:** đừng dùng `Capture<Integer>` rồi truyền thẳng `capture(capture)` vào method yêu cầu `int` mà không kiểm tra overload/API; dùng `captureInt(...)` để thể hiện rõ loại tham số.

## 18. Khi nào cần kết hợp Capture với matcher khác?

Một Capture đơn thuần diễn đạt: **“tôi muốn lấy đối số thực tế ra sau”**. Nhưng đôi khi test cần **lọc các lời gọi khớp** theo điều kiện khác để tránh bắt nhầm.

Ví dụ cùng một port xử lý nhiều loại sự kiện:

```java
interface AuditPort {
    void record(String category, AccountRegistered event);
}

Capture<AccountRegistered> captured = newCapture();

audit.record(
        eq("ACCOUNT_CREATED"),
        and(isA(AccountRegistered.class), capture(captured)));
expectLastCall().once();
```

Trong ví dụ này, `audit` là mock đang ở pha record. Kỳ vọng chỉ chấp nhận category `"ACCOUNT_CREATED"` với event đúng kiểu. Sau `replay(audit)`, khi SUT thật gọi `record(...)`, Capture giữ lại event để assert.

**Nhắc lại:** `eq("ACCOUNT_CREATED")` là bắt buộc ở đây vì tham số thứ hai dùng matcher. Nếu viết literal trực tiếp thì không tuân thủ quy tắc all-matchers.

### Đừng biến matcher thành nơi chứa mọi nghiệp vụ

Một số bài test viết matcher rất phức tạp để kiểm tra từng field của event ngay trong lúc match. Nếu bạn muốn một failure message cho từng field cụ thể, thường tốt hơn:

1. Record kỳ vọng với `eq(category)` và `capture(captured)`.
2. Replay và gọi SUT thật.
3. `verify(audit)`.
4. `assertEquals(...)` hoặc assert các field của `captured.getValue()`.

Với DTO lớn, cách này dễ đọc và dễ chẩn đoán hơn một matcher lồng nhiều biểu thức.

## 19. Custom matcher bằng IArgumentMatcher

Matcher dựng sẵn không phải lúc nào cũng biểu diễn đúng một quy tắc miền. EasyMock cho phép định nghĩa `IArgumentMatcher` với:

- `matches(Object actual)`: quyết định giá trị có phù hợp không.
- `appendTo(StringBuffer buffer)`: mô tả expectation để lỗi kiểm thử dễ hiểu.

Ví dụ muốn một `AccountDraft` có đúng email/plan, **không ràng buộc thời gian**:

```java
import org.easymock.IArgumentMatcher;

import static org.easymock.EasyMock.reportMatcher;

static AccountDraft draftWith(
        String expectedEmail, String expectedPlan) {

    reportMatcher(new IArgumentMatcher() {
        @Override
        public boolean matches(Object actual) {
            if (!(actual instanceof AccountDraft draft)) {
                return false;
            }
            return expectedEmail.equals(draft.normalizedEmail())
                    && expectedPlan.equals(draft.plan());
        }

        @Override
        public void appendTo(StringBuffer buffer) {
            buffer.append("AccountDraft(email=")
                    .append(expectedEmail)
                    .append(", plan=")
                    .append(expectedPlan)
                    .append(")");
        }
    });

    // Matcher trả giá trị giả phù hợp chữ ký để EasyMock record.
    return null;
}
```

Khi đặt helper trên **trong class test hoặc lớp utility thích hợp**, có thể record:

```java
expect(directory.create(
        eq("tenant-vn"),
        draftWith("lan@example.test", "PRO")))
        .andReturn("A-42");
```

`reportMatcher(...)` **đăng ký matcher với EasyMock**; nó không có nhiệm vụ khởi tạo một DTO có dữ liệu thật. Giá trị trả `null` là placeholder cho lời gọi ở pha record. Vì vậy không được dùng `draftWith(...)` như một constructor nghiệp vụ trong production.

**Cân nhắc trước khi tạo matcher custom:** nếu test cần assert thêm thời gian, source hoặc nhiều field, `Capture<AccountDraft>` thường rõ hơn. Custom matcher phù hợp khi quy tắc lặp lại ở nhiều test và mô tả lỗi của matcher cung cấp giá trị thực.

## 20. IAnswer và EasyMock.getCurrentArgument khác Capture ra sao?

`Capture` thích hợp khi test muốn **quan sát đối số sau Act**. Một số trường hợp, **phản hồi của mock phụ thuộc ngay vào đối số** của lời gọi.

EasyMock hỗ trợ `andAnswer(...)` với `IAnswer<T>`:

```java
interface DiscountPort {
    long discountFor(String plan, long subtotalVnd);
}

DiscountPort discount = mock(DiscountPort.class);

expect(discount.discountFor(
        eq("PRO"),
        anyLong()))
        .andAnswer(() -> {
            long subtotal = getCurrentArgument(1);
            return subtotal / 10;
        });

replay(discount);

assertEquals(20_000L,
        discount.discountFor("PRO", 200_000L));

verify(discount);
```

`getCurrentArgument(1)` đọc **tham số thứ hai** của lời gọi đang được trả lời bởi `IAnswer`. Trong code thực, cân nhắc viết `long subtotal = (Long) getCurrentArgument(1);` nếu Java không suy luận được generic type theo ngữ cảnh. Đây là ví dụ minh họa phản hồi động, không phải yêu cầu phải dùng IAnswer cho mọi stub.

| Nhu cầu | Công cụ |
| --- | --- |
| Cho mock trả giá trị cố định | `expect(...).andReturn(value)` |
| Cho mock ném exception | `expect(...).andThrow(error)` |
| Đọc đối số **sau khi SUT gọi** để assert | `Capture<T>` |
| Tạo phản hồi dựa vào đối số **ngay trong cuộc gọi** | `andAnswer(...)` và `getCurrentArgument(...)` |
| Dùng hành vi thật đơn giản thay vì stub từng lời gọi | Fake hoặc delegate theo kiến trúc |

**Rủi ro của `getCurrentArgument(index)`:** khi method đổi thứ tự tham số, callback dễ bị sai hoặc vỡ khi refactor. Nếu logic phản hồi giả đã phức tạp, một fake triển khai interface với tham số có tên rõ ràng thường dễ bảo trì hơn.

## 21. Số lần gọi và capture nhiều lượt

Mặc định một expectation thường được yêu cầu **một lần**. EasyMock hỗ trợ điều chỉnh:

```java
expect(port.find(eq("C-42")))
        .andReturn(customer)
        .times(2);
```

Hoặc:

```java
events.published(capture(eventCapture));
expectLastCall().times(3);
```

Hai snippet giả định biến `port`, `customer`, `events` và `eventCapture` đã được khai báo, đồng thời đang ở **pha record**. `times(2)`/`times(3)` xác định số lời gọi mà `verify(...)` sẽ kiểm tra.

Các lựa chọn khác có `anyTimes()`, `atLeastOnce()` và `times(min,max)`. Chúng hữu ích khi tần suất có biên độ được phép, nhưng **đừng chọn `anyTimes()` để làm test xanh khi không biết tần suất mong đợi**.

### ALL capture không tự đặt số lần gọi

`CaptureType.ALL` chỉ điều khiển **cách lưu giá trị**, không tự bảo đảm lời gọi phải xảy ra hai hoặc ba lần. Vẫn cần expectation về số lần, chẳng hạn:

```java
publisher.publish(capture(allMessages));
expectLastCall().times(2);
```

Sau khi SUT chạy và `verify(publisher)`, `allMessages.getValues()` mới là tập dữ liệu để assert từng message.

## 22. EasyMockExtension và các annotation khi dùng JUnit 5

Nếu muốn dùng annotation thay vì `mock(...)` trong từng test, EasyMock cung cấp extension cho JUnit Jupiter:

```java
import org.easymock.EasyMockExtension;
import org.easymock.Mock;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import static org.easymock.EasyMock.*;
import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(EasyMockExtension.class)
class RegistrationWithExtensionTest {
    @Mock AccountDirectory directory;
    @Mock AccountEvents events;

    @Test
    void taoAccountDauVaoHopLe() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-08-01T08:30:00Z"),
                ZoneOffset.UTC);
        RegistrationService service =
                new RegistrationService(directory, events, clock);

        expect(directory.create(
                eq("tenant-vn"),
                isA(AccountDraft.class)))
                .andReturn("A-42");
        events.published(isA(AccountRegistered.class));

        replay(directory, events);

        RegistrationReceipt result = service.register(
                new RegistrationRequest(
                        "tenant-vn", "lan@example.test", "PRO"));

        assertEquals("A-42", result.accountId());
        verify(directory, events);
    }
}
```

Snippet này cần imports `java.time.Clock`, `Instant` và `ZoneOffset` như mục 7. `@Mock` ở đây là **`org.easymock.Mock`**, **khác** `org.mockito.Mock`. Extension của EasyMock hỗ trợ việc tạo mock field trong test; bạn vẫn gọi `replay(...)` và `verify(...)` để kiểm chứng expectations.

Tránh gắn đồng thời `MockitoExtension` và `EasyMockExtension` lên cùng một lớp test chỉ vì hai thư viện cùng tên `@Mock`. Với mỗi mock, cần rõ nó thuộc framework nào, lifecycle nào và ai chịu trách nhiệm xác minh. Khi học riêng EasyMock, nên giữ test nhất quán trong một framework.

## 23. So sánh Capture của EasyMock với ArgumentCaptor của Mockito

Hai thư viện đều cho phép quan sát dữ liệu thực tế được SUT gửi tới dependency, nhưng **điểm thao tác điển hình** khác nhau.

| Tiêu chí | EasyMock Capture | Mockito ArgumentCaptor |
| --- | --- | --- |
| Tạo | `Capture<T> c = newCapture();` | `ArgumentCaptor<T> c = forClass(T.class);` hoặc `@Captor` |
| Đăng ký | `expect(port.call(capture(c)))` trong **record** | `verify(port).call(c.capture())` thường **sau Act** |
| Kích hoạt mock | `replay(mock)` | Không có bước replay riêng |
| Xác minh expectation | `verify(mock)` | `verify(mock)` diễn đạt lời gọi kỳ vọng |
| Một giá trị | `c.getValue()` | `c.getValue()` |
| Nhiều giá trị | `CaptureType.ALL`, `c.getValues()` | `getAllValues()` sau verification phù hợp |
| Kết hợp matcher | `eq(...), capture(c)` cho mọi đối số | `eq(...), c.capture()` theo quy tắc matcher Mockito |
| Ràng buộc số lần | `expectLastCall().times(n)` hoặc `expect(...).times(n)` | `verify(mock, times(n))` |

Ví dụ cùng một mục đích:

**EasyMock:**

```java
Capture<AccountDraft> c = newCapture();
expect(directory.create(eq("tenant-vn"), capture(c)))
        .andReturn("A-42");
replay(directory);

// service thật được gọi ở đây.
// ...
verify(directory);
AccountDraft observed = c.getValue();
```

**Mockito:**

```java
ArgumentCaptor<AccountDraft> c =
        ArgumentCaptor.forClass(AccountDraft.class);
when(directory.create(eq("tenant-vn"), any(AccountDraft.class)))
        .thenReturn("A-42");

// service thật được gọi ở đây.
// ...
verify(directory).create(eq("tenant-vn"), c.capture());
AccountDraft observed = c.getValue();
```

Hai snippet là **đối chiếu cách dùng**, không phải code chạy chung trong cùng lớp test. Static imports của EasyMock và Mockito có các method **trùng tên** như `eq`, `verify`; khi thực hành, import đúng một framework hoặc dùng tên class đầy đủ để tránh nhầm.

Mục tiêu không phải “framework nào dài code hơn”, mà là **test có mô tả đúng dữ liệu, đúng số lần gọi và đúng nhánh nghiệp vụ** hay không.

## 24. Những lỗi thường gặp khi dùng matcher

| Triệu chứng | Nguyên nhân thường gặp | Cách sửa |
| --- | --- | --- |
| Framework báo số lượng matcher không hợp lệ | Trộn literal và matcher trong một method call | Đổi mọi đối số trong lời gọi thành matcher: `eq(...)`, `capture(...)` |
| Lời gọi không khớp expectation | Đối số actual khác dữ liệu đã record | So sánh expected/actual; xác minh SUT có truyền đúng dữ liệu không |
| `same(...)` thất bại dù hai DTO “giống nhau” | Object khác reference, bằng nội dung | Dùng `eq(...)` hoặc Capture để assert fields |
| `anyString()` làm test xanh dù tenant sai | Matcher quá rộng, không bảo vệ dữ liệu trọng yếu | Dùng `eq(tenant)` cho ID quan trọng |
| `isA(Type.class)` không khớp null | `isA` loại null | Dùng `isNull()` nếu kịch bản chủ đích là null |
| Regex matcher từ chối chuỗi hợp lệ | Regex trong test không khớp domain | Rà soát yêu cầu thực, không ép matcher mạnh hơn hợp đồng |
| `BigDecimal` khác scale bị từ chối bằng `eq` | `equals` xét scale | Nếu hợp đồng so sánh số học, dùng `cmpEq` |
| Exception xuất hiện khi gọi `expect(...)` | Ghi kỳ vọng ở sai pha hoặc kết hợp matcher sai | Record hết trước `replay(...)` |
| Một test dùng `niceMock` che tương tác sai | Nice mock không bắt hết lời gọi ngoài kỳ vọng | Bắt đầu bằng `mock(...)` thông thường |
| `verify(...)` thất bại sau khi assert output đúng | Thiếu lời gọi bắt buộc hoặc sai số lần | Đối chiếu contract tương tác, đừng bỏ verify tùy tiện |

### Đọc lỗi trước khi sửa matcher

Khi thấy lỗi mismatch, hãy hỏi:

1. Service đang truyền **đúng dữ liệu nghiệp vụ** không?
2. Expectation có ghi quá chi tiết so với contract không?
3. Matcher có che hoặc vô tình từ chối trường hợp hợp lệ không?
4. Test đang record trên đúng mock và gọi `replay(...)` trước Act không?
5. Có một lời gọi thêm thực sự được phép nhưng `mock(...)` thường từ chối không?

Đừng đổi ngay toàn bộ matcher thành `anyObject()` hoặc tạo `niceMock`: cách đó có thể làm test xanh bằng cách **bỏ qua bug cần bắt**.

## 25. Những lỗi thường gặp khi dùng Capture

| Triệu chứng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| `getValue()` lỗi vì chưa capture | SUT chưa gọi method khớp, hoặc test đọc quá sớm | Gọi SUT ở replay, `verify`, rồi `hasCaptured()` |
| `getValue()` lỗi với nhiều đối số | Dùng `CaptureType.ALL` và có hơn một giá trị | Dùng `getValues()` |
| Captured value là null | SUT thật truyền null, hoặc kịch bản chủ đích vậy | Phân biệt `hasCaptured()` và giá trị null; thêm validation |
| `CaptureType.LAST` chỉ giữ message sau cùng | Mặc định giữ giá trị cuối | Chọn `CaptureType.ALL` nếu cần mọi message |
| Giá trị capture bị thay đổi sau Act | DTO mutable bị sửa sau khi gửi hoặc capture giữ reference | Dùng immutable record/snapshot hoặc kiểm tra thời điểm phù hợp |
| Captured list không đúng thứ tự trên test đa luồng | Thứ tự scheduling không xác định | Chỉ assert tập dữ liệu nếu thứ tự không thuộc hợp đồng |
| Capture lẫn dữ liệu test trước | Tái dùng Capture có state | Tạo instance mới cho mỗi test hoặc `reset()` chủ đích |
| Capture thu cả lời gọi không cần thiết | Matcher/expectation quá rộng | Thu hẹp match, chia expectation theo tình huống |
| Quá nhiều Capture cho DTO nhỏ | Test bị rườm rà, khóa triển khai | Dùng `eq(new Record(...))` khi có equality tốt |

### Capture giữ tham chiếu, không tự tạo bản sao bất biến

Nếu đối số là một object mutable (ví dụ `ArrayList`), Capture giữ **đối tượng đã được truyền**, không bảo đảm một snapshot độc lập tại đúng thời điểm method được gọi. Nếu SUT tiếp tục sửa object, giá trị đọc sau có thể khác trạng thái lúc gửi.

Với test nghiệp vụ, hãy ưu tiên **record hoặc DTO bất biến**. Nếu buộc phải kiểm tra trạng thái ngay thời điểm gọi, dùng một fake/`IAnswer` ghi snapshot có chủ đích thay vì phụ thuộc việc giữ reference.

## 26. Không khóa test vào quá nhiều chi tiết triển khai

Test có thể rất chính xác về **đầu ra và tác dụng phụ quan trọng**, nhưng không nhất thiết phải kiểm tra mọi field không có ý nghĩa.

Ví dụ:

- **Cần kiểm tra:** tenant ID, email đã chuẩn hóa, plan, timestamp do clock đã inject, ID được phát trong event.
- **Không nhất thiết phải kiểm tra:** DTO có được khởi tạo bằng constructor nào, helper nào chạy trước, số lần gọi getter hoặc ID tạm nội bộ không thuộc hợp đồng.

Nếu `RegistrationService` chuyển từ tạo `AccountDraft` bằng `new` sang factory nhưng gửi **cùng dữ liệu theo hợp đồng**, test ở mục 7 vẫn nên xanh.

Ngược lại, nếu service:

- gửi tenant sai,
- làm mất `plan`,
- phát event trước khi có account ID,
- gửi timestamp lấy từ đồng hồ hệ thống thay vì clock đã inject,
- hoặc phát sự kiện thành công khi directory trả ID rỗng,

thì ít nhất một assertion hoặc expectation phải bắt được lỗi tương ứng.

**Chính xác với nghiệp vụ, linh hoạt với triển khai** là nguyên tắc quan trọng hơn việc dùng nhiều matcher hoặc nhiều Capture.

## 27. Bài tập thực hành: kiểm thử cổng tạo đơn hàng

Cho các type Java 17:

```java
record OrderRequest(
        String tenant,
        String sku,
        int quantity) {
}

record CreateOrderCommand(
        String sku,
        int quantity,
        String source) {
}

record OrderCreatedEvent(
        String orderId,
        String sku,
        int quantity) {
}

interface OrderCreationPort {
    String create(String tenant, CreateOrderCommand command);
}

interface OrderEvents {
    void published(OrderCreatedEvent event);
}
```

Hãy tự viết `OrderCreationService` nhận hai port qua constructor:

1. Từ chối tenant/SKU rỗng hoặc số lượng không dương.
2. Tạo `CreateOrderCommand(sku, quantity, "WEB")`.
3. Gọi `OrderCreationPort.create(tenant, command)`.
4. Nếu port trả ID không rỗng, phát `OrderCreatedEvent(orderId, sku, quantity)`.
5. Trả về order ID đã tạo; nếu ID rỗng thì ném exception và không phát sự kiện.

### Yêu cầu bài test

1. **Record–replay–verify:** tạo EasyMock cho hai port; gọi SUT thật.
2. **Matcher:** bảo vệ tenant bằng `eq("tenant-vn")`, đối số command bằng `capture(...)`.
3. **Capture:** assert `CreateOrderCommand` chứa SKU, số lượng và source đúng.
4. **Void expectation:** ghi lời gọi `events.published(eq(expectedEvent))` mà không dùng `expect(...)`.
5. **Input sai:** replay mock khi không có expectation, gọi SUT với quantity 0, assert `IllegalArgumentException` và verify không có lời gọi nào.
6. **ID rỗng:** ghi expectation port trả `""`, **không** ghi expectation phát sự kiện; assert exception.
7. **Primitive:** nếu API đổi thành `create(String tenant, String sku, int quantity)`, dùng `captureInt(...)` để lấy số lượng.
8. **Multiple calls:** mở rộng service xử lý nhiều request trong batch; dùng `CaptureType.ALL` và `expectLastCall().times(n)` để kiểm tra đúng các event.
9. **Matcher logic:** thêm test chấp nhận quantity trong 1–5 bằng `and(geq(1), leq(5))`, đồng thời giải thích vì sao unit test nghiệp vụ vẫn cần assert kết quả cụ thể.
10. **So sánh Mockito:** viết lại một test dùng `ArgumentCaptor<CreateOrderCommand>` và chú thích sự khác nhau giữa `replay/verify` với cách dùng Mockito.

### Câu hỏi tự kiểm tra

- Vì sao `expect(port.create("tenant-vn", capture(c)))` là cách viết sai khi trộn matcher?
- `capture(c)` ghi đối số ở **record** hay ở **replay**?
- Khi nào `same(reference)` có ý nghĩa khác `eq(reference)`?
- `CaptureType.ALL` có tự đặt số lần method phải được gọi không?
- Vì sao `getValue()` có thể lỗi sau nhiều capture trong `ALL`?
- Với method `void`, khi nào dùng `expectLastCall()`?
- Vì sao `Capture` giữ một DTO mutable có thể tạo assertion sai thời điểm?
- Khi nào dùng `IArgumentMatcher` và khi nào Capture rõ ràng hơn?
- `EasyMockExtension` có làm mất nhu cầu gọi `replay(...)`/`verify(...)` không?
- Vì sao không nên dùng `niceMock` để che lời gọi không mong đợi?

## 28. Checklist trước khi bàn giao test dùng EasyMock

1. **SUT có phải object thật**, không phải một mock tự trả kết quả đã lập trình?
2. Mọi dependency ngoài được tạo mock và inject vào SUT rõ ràng?
3. Các expectation được ghi hết **trước `replay(...)`**?
4. Có gọi `verify(...)` sau Act để bắt expectation còn thiếu?
5. Khi một đối số dùng matcher, **cả lời gọi đều dùng matcher**?
6. Matcher cụ thể có bảo vệ tenant/ID/amount/quantity quan trọng?
7. Không dùng `anyString()`/`anyObject()` quá rộng làm che bug?
8. Có dùng `eq` thay vì `same` khi chỉ cần equality?
9. `capture(...)` đã được dùng ở đúng vị trí đối số, và dữ liệu được đọc **sau lời gọi thật**?
10. Nếu nhiều đối số, đã chọn `CaptureType.ALL` và `getValues()` khi cần?
11. `CaptureType.ALL` có được kết hợp với expectation **số lần phù hợp**?
12. DTO mutable có nguy cơ đổi sau capture không?
13. Method `void` có được record trực tiếp, `expectLastCall()` nếu muốn chỉnh call count?
14. Tất cả giá trị quan trọng đều có assertion, không chỉ có `verify(mock)`?
15. Test có tránh khóa thứ tự các lời gọi độc lập không?
16. Đối với framework, các import `org.easymock.*` có bị trộn nhầm với Mockito không?
17. Nếu port có hành vi phức tạp, fake/contract test có phù hợp hơn custom matcher dài không?
18. Nếu code đổi cách dựng DTO nhưng hợp đồng không đổi, test có tiếp tục xanh không?

Một test tốt dùng matcher vừa đủ và capture đúng những dữ liệu có ý nghĩa. **Sự rõ ràng của hợp đồng quan trọng hơn số lượng API mocking đã dùng**.

## 29. Tài liệu tham khảo

- [EasyMock User Guide](https://easymock.org/user-guide): vòng đời record/replay/verify, matcher, việc kết hợp matcher và Capture.
- [EasyMock API — EasyMock](https://easymock.org/api/org.easymock/org/easymock/EasyMock.html): `eq`, `and`, `or`, `not`, `capture`, `captureInt`, `newCapture` và các phương thức khác.
- [EasyMock API — Capture](https://easymock.org/api/org.easymock/org/easymock/Capture.html): `getValue`, `getValues`, `hasCaptured`, `reset` và factory.
- [EasyMock API — CaptureType](https://easymock.org/api/org.easymock/org/easymock/CaptureType.html): `FIRST`, `LAST`, `ALL`, `NONE`.
- [EasyMock API — EasyMockExtension](https://easymock.org/api/org/easymock/EasyMockExtension.html): tích hợp với JUnit Jupiter.

Các ví dụ dùng Java 17, JUnit Jupiter và API EasyMock thông dụng. Trước khi đưa vào dự án thật, hãy đối chiếu phiên bản thư viện đang dùng, dependency build và chữ ký interface thực tế.

## 30. Tổng kết

**Đối sánh và thu thập tham số** là hai mặt bổ sung của kiểm thử tương tác bằng EasyMock: matcher quyết định **lời gọi nào được chấp nhận**, còn `Capture<T>` lưu **giá trị thực tế đã truyền** để test kiểm tra nghiệp vụ. Khi một lời gọi có matcher, mọi đối số khác của cùng lời gọi cũng phải dùng matcher, ví dụ `eq(...)`. Với DTO do SUT tạo, `capture(...)` cùng `getValue()` thường dễ hiểu hơn matcher custom phức tạp.

`CaptureType.LAST` giữ giá trị cuối; `FIRST` giữ giá trị đầu; `ALL` giữ toàn bộ, đọc bằng `getValues()`; `NONE` không giữ giá trị. Những lựa chọn đó **không thay thế** việc mô tả số lần gọi bằng expectation. Với method `void`, record lời gọi trực tiếp và dùng `expectLastCall()` nếu cần điều chỉnh số lần.

Quan trọng nhất, hãy tuân thủ **record → replay → gọi SUT thật → assert → verify**, mock đúng phụ thuộc ngoài, kiểm tra dữ liệu/side effect có ý nghĩa và tránh matcher quá rộng hoặc verification quá chặt. Khi đó bài test phát hiện được lỗi truyền sai tham số mà vẫn ít hỏng khi refactor.
