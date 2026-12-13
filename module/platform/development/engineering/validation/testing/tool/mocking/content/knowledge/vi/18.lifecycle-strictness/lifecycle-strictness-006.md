# lenient ở phạm vi nhỏ và lý do cần ghi rõ

> **Chương:** Vòng đời và độ nghiêm ngặt. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài học tập trung vào cách dùng `Mockito.lenient()` **trên một stubbing cụ thể**, biết khi nào ngoại lệ này có lý do, khi nào nó chỉ đang che sai sót của test, và cách ghi rõ quyết định để người bảo trì không hiểu nhầm. Bối cảnh là unit test Java dùng JUnit Jupiter/Mockito để cô lập dependency, kết hợp test double, stubbing, argument matcher và interaction verification vừa đủ, tránh test dễ vỡ khi refactor.

## 1. Lenient là gì và tại sao không nên bật mặc định?

Trong Mockito, **strict stubbing** giúp phát hiện những khai báo stubbing thiếu nhất quán. Chẳng hạn:

- Test khai báo `when(mock.method(...)).thenReturn(...)` nhưng **không hề sử dụng stub** trong kịch bản đang chạy.
- Lời gọi thực tế đến mock **khác đối số** so với stubbing mà test dự định áp dụng, trong những tình huống Mockito phát hiện được mismatch.

Khi dùng `MockitoExtension` với JUnit Jupiter ở cấu hình `Strictness.STRICT_STUBS`, lỗi được phát hiện có thể là `UnnecessaryStubbingException` hoặc `PotentialStubbingProblem`. Đây thường là **tín hiệu có ích**, vì stub thừa có thể che một nhánh test không còn được chạy, còn stub sai đối số có thể cho thấy SUT gọi dependency sai.

`lenient()` cho phép đánh dấu **một stubbing** là được nới lỏng các kiểm tra strictness liên quan tới stubbing đó.

```java
import static org.mockito.Mockito.lenient;

lenient().when(settings.endpointFor("EMAIL"))
         .thenReturn("https://example.test/messages");
```

Cách đọc: *Chỉ riêng stub `endpointFor("EMAIL")` này được phép không được sử dụng trong một số nhánh kiểm thử; nếu Mockito so khớp strictness với nó, cơ chế kiểm tra nghiêm ngặt dành cho stub này sẽ được nới lỏng.*

**Lenient không có nghĩa là “mock ít nghiêm khắc hơn về hành vi nghiệp vụ”**: nó không tự sinh dữ liệu hợp lệ, không cho gọi phương thức bất kỳ mà vẫn ra đáp án đúng, không bỏ qua assertion JUnit, không tự thay đổi điều kiện `verify` và không biến mock thành spy.

> Nguyên tắc chính: **Giữ strictness ở mức nghiêm ngặt theo mặc định; chỉ nới lỏng ở stub nhỏ nhất mà bạn có thể giải thích được.**

## 2. Khi nào strict stubbing phát hiện một vấn đề thật?

Xem một test giả định:

```java
when(settings.endpointFor("EMAIL"))
        .thenReturn("https://example.test/messages");

// SUT lại gọi settings.endpointFor("SMS").
sut.dispatch("SMS", "Hello", false);
```

Đầu vào `"SMS"` **không khớp** stub dành cho `"EMAIL"`. Trong chế độ `STRICT_STUBS`, một số tình huống mismatch sẽ bị Mockito phát hiện bằng `PotentialStubbingProblem`. Nếu lời gọi không khớp mà Mockito vẫn tiếp tục với default answer, method trả `String` của mock có thể trả `null` và làm SUT thất bại ở nơi khác.

Cách xử lý tốt là kiểm tra **contract**:

1. Test thật sự muốn kiểm tra kênh `EMAIL` hay `SMS`?
2. `SUT` có truyền sai đối số hay test đã cấu hình sai stub?
3. Có một stub khác đúng dữ liệu hơn không?
4. Nếu cần hỗ trợ hai kênh, có nên viết hai test với các stub rõ ràng?

Thêm `lenient()` vào stub sai đối số chỉ vì lỗi biến mất có thể khiến test bỏ qua chính bug mà strictness đang báo. Leniency không làm stubbing `EMAIL` khớp với `SMS`; nó chỉ thay đổi một số kiểm tra cảnh báo về stub.

### Các mức độ nghiêm ngặt thường gặp

| Cơ chế | Mục tiêu | Có nên dùng làm mặc định? |
| --- | --- | --- |
| `Strictness.STRICT_STUBS` | Phát hiện stubbing thừa và một số trường hợp mismatch; hỗ trợ cách xác minh tương tác theo strict stubs | **Có**, khi phù hợp với dự án và bộ test. |
| `Strictness.WARN` | Cảnh báo một số vấn đề stubbing thay vì fail test; cách thông báo phụ thuộc runner/cấu hình | Chỉ nếu dự án có lý do và thực sự đọc, xử lý cảnh báo. |
| `Strictness.LENIENT` | Nới lỏng các kiểm tra strict stubbing trên phạm vi áp dụng | Không nên bật đại trà để bỏ qua lỗi. |
| `lenient().when(...).thenReturn(...)` | Nới lỏng **một stub cụ thể** | Phương án nhỏ nhất khi thật sự cần ngoại lệ. |

Đừng nhầm hai phạm vi: **đánh dấu một stubbing lenient** không đồng nghĩa chuyển cả test class hay mọi mock sang `LENIENT`.

## 3. Vì sao vòng đời JUnit tạo ra stub thừa?

Trong JUnit Jupiter, `@BeforeEach` chạy **trước mỗi test**. Khi dùng `MockitoExtension`, các `@Mock` được chuẩn bị theo vòng đời test và strict stubbing được kiểm tra khi lượt test kết thúc.

Một mẫu code legacy thường có:

```java
@BeforeEach
void setUp() {
    when(settings.endpointFor("EMAIL"))
            .thenReturn("https://example.test/messages");
    sut = new MessageDispatcher(settings, client);
}
```

Không phải test nào cũng cần đọc endpoint. Nếu có test chỉ kiểm tra đường **dry run**, dữ liệu đầu vào sai hoặc một nhánh trả sớm, stubbing trong `@BeforeEach` có thể không được sử dụng. Khi strict stubs kiểm tra cuối lượt, test đó có thể nhận `UnnecessaryStubbingException`.

Điều này không có nghĩa MockitoExtension hoặc `@BeforeEach` bị lỗi. Tín hiệu cho thấy **fixture đang cấu hình nhiều hành vi hơn kịch bản cần**.

**Cách sửa nên thử đầu tiên:** tạo SUT trong `@BeforeEach` nhưng chuyển stub đến test thực sự dùng nó. Chỉ khi có một lý do đáng kể khiến fixture phải chia sẻ stub mới cân nhắc lenient ở đúng dòng đó.

## 4. Ví dụ production Java 17: có nhánh dùng và không dùng dependency

Ta xây dựng một service gửi thông điệp:

- Nếu `dryRun == true`, trả `SKIPPED` và **không** đọc endpoint, không gửi thông điệp.
- Nếu gửi thật, đọc endpoint tương ứng kênh từ `DeliverySettings`, rồi gọi `DeliveryClient.send(...)`.
- Đầu vào rỗng hoặc endpoint thiếu phải được xử lý rõ ràng.

Đặt tệp `src/main/java/training/mocklenient/MessageDispatcher.java`. Các kiểu phụ trợ package-private ở cùng file để thuận tiện học tập.

```java
package training.mocklenient;

import java.util.Objects;

interface DeliverySettings {
    String endpointFor(String channel);
}

interface DeliveryClient {
    void send(String endpoint, String payload);
}

enum DispatchResult {
    SENT,
    SKIPPED
}

public final class MessageDispatcher {
    private final DeliverySettings settings;
    private final DeliveryClient client;

    public MessageDispatcher(DeliverySettings settings, DeliveryClient client) {
        this.settings = Objects.requireNonNull(settings, "settings");
        this.client = Objects.requireNonNull(client, "client");
    }

    public DispatchResult dispatch(
            String channel,
            String payload,
            boolean dryRun
    ) {
        if (channel == null || channel.isBlank()
                || payload == null || payload.isBlank()) {
            throw new IllegalArgumentException("Invalid message");
        }

        // Dry run phải kết thúc trước khi truy cập dependency.
        if (dryRun) {
            return DispatchResult.SKIPPED;
        }

        String endpoint = settings.endpointFor(channel);
        if (endpoint == null || endpoint.isBlank()) {
            throw new IllegalStateException("Endpoint is not configured");
        }

        client.send(endpoint, payload);
        return DispatchResult.SENT;
    }
}
```

**Đối tượng cần kiểm thử (SUT)** là `MessageDispatcher` thật. Hai interface đại diện cho collaborator có khả năng truy cập cấu hình và gửi yêu cầu ra ngoài, nên được thay bằng mock. Test không gọi mạng thật.

Ở đây, điều kiện nhánh dry run thuộc **hợp đồng quan sát được**: phải trả `SKIPPED` và không gọi client. Do đó một test dry run **không cần** stub `DeliverySettings.endpointFor(...)`.

## 5. Cách tốt nhất: không stub ở nơi không cần

Đặt `src/test/java/training/mocklenient/MessageDispatcherTest.java`:

```java
package training.mocklenient;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class MessageDispatcherTest {
    @Mock
    DeliverySettings settings;

    @Mock
    DeliveryClient client;

    private MessageDispatcher sut;

    @BeforeEach
    void setUp() {
        // Chỉ dựng SUT. Không đặt stubbing chung không cần thiết.
        sut = new MessageDispatcher(settings, client);
    }

    @Test
    void dryRunKhongCanDocEndpointHayGuiYeuCau() {
        DispatchResult actual =
                sut.dispatch("EMAIL", "Xin chao", true);

        assertEquals(DispatchResult.SKIPPED, actual);
        verifyNoInteractions(settings, client);
    }

    @Test
    void guiThatChiStubEndpointTrongTestNay() {
        when(settings.endpointFor("EMAIL"))
                .thenReturn("https://example.test/messages");

        DispatchResult actual =
                sut.dispatch("EMAIL", "Xin chao", false);

        assertEquals(DispatchResult.SENT, actual);
        verify(client).send(
                "https://example.test/messages",
                "Xin chao"
        );
    }

    @Test
    void endpointThieuThiKhongGuiYeuCau() {
        // Không stub: String mặc định của mock là null.
        assertThrows(IllegalStateException.class, () ->
                sut.dispatch("EMAIL", "Xin chao", false)
        );

        verifyNoInteractions(client);
    }

    @Test
    void payloadRongBiChanTruocKhiGoiDependency() {
        assertThrows(IllegalArgumentException.class, () ->
                sut.dispatch("EMAIL", " ", false)
        );

        verifyNoInteractions(settings, client);
    }
}
```

Ở test `guiThatChiStubEndpointTrongTestNay`, mỗi stub đều được sử dụng để phục vụ một hành vi đang kiểm tra. Những test khác không phải mang theo stubbing thừa. **Không cần lenient** vì fixture đã được tổ chức theo nhu cầu từng kịch bản.

Phân biệt ba loại kiểm tra:

- `assertEquals` và `assertThrows` kiểm tra **hành vi SUT**.
- `when(settings.endpointFor(...)).thenReturn(...)` chỉ cấu hình **phản hồi dependency**.
- `verify(client).send(...)` và `verifyNoInteractions(...)` bảo vệ **side effect có ý nghĩa**.

Chú ý test `endpointThieuThiKhongGuiYeuCau` đang dựa vào default answer `null` của mock để mô phỏng thiếu cấu hình. Điều đó hợp lý nếu ý định được ghi rõ như comment. Trong test cần thông báo chính xác một kênh chưa cấu hình, có thể stub `thenReturn(null)` tường minh để dễ hiểu hơn; nếu đã stub tường minh, hãy chắc chắn nhánh test thực sự gọi nó.

## 6. Khi nào lenient ở một dòng có thể hợp lý?

Có những bộ test legacy mà nhiều trường hợp dùng chung một fixture hoặc một `@BeforeEach` rất khó tách ngay. Ví dụ:

- Fixture tích hợp nhiều lớp đã có trước đó, và việc chia sẻ một cấu hình chuẩn là lựa chọn chuyển tiếp có chủ đích.
- Một nhánh kiểm thử dùng giá trị stub đó, trong khi nhánh khác chủ ý trả về **trước khi** chạm vào dependency.
- Cấu trúc helper đang được tái tổ chức dần; nhóm cần giữ strict stubbing cho những stub khác trong thời gian chuyển đổi.

Trong tình huống này, **đánh dấu đúng một stub lenient và ghi rõ lý do** tốt hơn là hạ strictness của cả test class.

Đặt test minh họa vào `src/test/java/training/mocklenient/MessageDispatcherSharedFixtureTest.java`:

```java
package training.mocklenient;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.lenient;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class MessageDispatcherSharedFixtureTest {
    @Mock
    DeliverySettings settings;

    @Mock
    DeliveryClient client;

    private MessageDispatcher sut;

    @BeforeEach
    void setUp() {
        // LENIENT JUSTIFICATION:
        // Fixture legacy được dùng cho cả dry-run (không đọc endpoint)
        // và gửi thật (có đọc endpoint). Chỉ stub này là tùy chọn;
        // các stub khác giữ STRICT_STUBS. Ưu tiên chuyển vào test
        // gửi thật khi refactor fixture hoàn tất.
        lenient().when(settings.endpointFor("EMAIL"))
                 .thenReturn("https://example.test/messages");

        sut = new MessageDispatcher(settings, client);
    }

    @Test
    void dryRunKhongDungStubChungNhungVanDungContract() {
        assertEquals(
                DispatchResult.SKIPPED,
                sut.dispatch("EMAIL", "Xin chao", true)
        );
        verifyNoInteractions(client);
    }

    @Test
    void guiThatDungStubChung() {
        assertEquals(
                DispatchResult.SENT,
                sut.dispatch("EMAIL", "Xin chao", false)
        );
        verify(client).send(
                "https://example.test/messages",
                "Xin chao"
        );
    }

    @Test
    void inputSaiDungTruocGoiDependency() {
        assertThrows(IllegalArgumentException.class, () ->
                sut.dispatch("EMAIL", "", false)
        );
        verifyNoInteractions(client);
    }
}
```

**Vì sao ví dụ này được chấp nhận, dù không phải thiết kế ưu tiên?**

1. Chỉ `settings.endpointFor("EMAIL")` được đánh dấu lenient. Test vẫn giữ `Strictness.STRICT_STUBS` ở cấp lớp.
2. Comment chỉ rõ **nhánh nào không dùng stub**, **tại sao fixture đang chia sẻ stub**, và **khi nào có thể bỏ ngoại lệ**.
3. Các assertion vẫn kiểm tra output và tương tác thật của SUT; lenient không làm những kiểm tra này mất hiệu lực.
4. Nếu thêm một stub khác trong `@BeforeEach` mà không dùng, strict stubbing vẫn có thể báo lỗi; lenient của dòng này không “tha” tất cả.

**Đây là ngoại lệ có ý thức, không phải công thức chuẩn**. Với ví dụ nhỏ như `MessageDispatcher`, phiên bản mục 5 thường tốt hơn vì không cần lenient.

## 7. Ghi lý do thế nào để tránh nợ kỹ thuật vô hình?

Một dòng trần trụi:

```java
lenient().when(settings.endpointFor("EMAIL")).thenReturn(TEST_URL);
```

có thể khiến đồng đội tự hỏi: đây là một quyết định có chủ đích, hay ai đó chỉ muốn test xanh sau khi gặp `UnnecessaryStubbingException`?

Hãy ghi **ba thông tin ngắn** trong comment cạnh stub:

1. **Đối tượng/kịch bản:** stub được chia sẻ ở đâu, có những nhánh nào?
2. **Lý do nới lỏng:** nhánh nào chủ động không gọi mock và vì sao điều đó là hành vi đúng?
3. **Điều kiện gỡ bỏ:** khi nào có thể chuyển stub về riêng từng test hoặc bỏ fixture chung?

Ví dụ:

```java
// LENIENT JUSTIFICATION:
// Bộ test parameterized gồm nhánh SEND và DRY_RUN.
// DRY_RUN cố ý không đọc endpoint, nên stub chung không được dùng.
// TODO: chuyển stub vào các case SEND khi fixture được tách.
lenient().when(settings.endpointFor("EMAIL"))
         .thenReturn("https://example.test/messages");
```

Comment này khác với `// Fix strict stubbing error`, vì nó giải thích **hành vi được phép** chứ không chỉ nhắc đến lỗi kỹ thuật.

Không nhất thiết luôn ghi một đoạn dài. Với một dự án có quy ước rõ, một câu ngắn đủ:

```java
// Dry-run cố ý bỏ qua settings; stub fixture này chỉ dùng ở nhánh gửi thật.
lenient().when(settings.endpointFor("EMAIL")).thenReturn(URL);
```

Những hằng `TEST_URL` hoặc `URL` trong hai snippet trên được hiểu là giá trị `String` đã khai báo trong test; chúng là ví dụ về cách đặt comment, không phải file Java đầy đủ. Với một test thông thường, dùng literal rõ nghĩa hoặc khai báo hằng ở cùng lớp.

**Không nên viết:** “Lenient vì Mockito bị lỗi.” Lý do tốt phải dựa trên **contract và vòng đời fixture**, không dựa trên việc framework từ chối stub thừa.

## 8. Lenient nới lỏng điều gì — và không nới lỏng điều gì?

Một trong những hiểu lầm nguy hiểm nhất là coi `lenient()` như nút “tắt mọi kiểm tra”.

| Tình huống | Lenient tại một stubbing có tác động gì? | Điều test vẫn phải làm |
| --- | --- | --- |
| Stub được khai báo nhưng không dùng | Tránh kiểm tra unused stubbing cho **chính stub lenient** | Xác nhận việc không dùng là chủ đích; cân nhắc xóa stub. |
| Lời gọi thực tế khác đối số stub | Nới lỏng cơ chế phát hiện argument mismatch liên quan tới stub lenient | Kiểm tra dữ liệu và contract; mismatch có thể là bug. |
| `assertEquals(expected, actual)` sai | **Không** làm assertion pass | Sửa SUT, dữ liệu test hoặc kỳ vọng đúng. |
| `verify(client).send(...)` không khớp | **Không** cho verify qua | Bảo vệ đúng side effect bắt buộc. |
| `verifyNoInteractions(client)` phát hiện lời gọi | **Không** xóa tương tác thật | Quyết định lời gọi có vi phạm contract không. |
| Lỗi Java như `NullPointerException` trong SUT | **Không** tự bắt/sửa exception | Điều tra dữ liệu/logic và default answer của mock. |
| Matcher dùng sai, ví dụ trộn literal và `anyString()` | **Không** hợp thức hóa matcher sai | Tuân thủ quy tắc matcher của Mockito. |
| Thao tác thật của spy tạo side effect khi stubbing | **Không** tự ngăn method thật chạy | Dùng do-style stubbing hoặc thay spy bằng mock thích hợp. |

Câu **“lenient không có tác dụng với verify”** cần được hiểu đúng: các lệnh `verify(...)`/`verifyNoInteractions(...)` vẫn kiểm tra lời gọi thực tế như bình thường. `Lenient` chủ yếu ảnh hưởng **kiểm tra nghiêm ngặt của stubbing**, không cấp quyền miễn trừ với hành vi sai.

### 8.1. Không hiểu nhầm lenient với matcher rộng

Hai câu lệnh làm những việc khác nhau:

```java
// Stub với đối số chính xác nhưng được nới lỏng kiểm tra strictness.
lenient().when(settings.endpointFor("EMAIL")).thenReturn(URL);

// Stub khớp mọi String khác null ở vị trí kênh.
when(settings.endpointFor(anyString())).thenReturn(URL);
```

`lenient()` **không làm stub `"EMAIL"` tự khớp `"SMS"`**. Trong khi đó, `anyString()` **thay đổi điều kiện match**, có thể che bug gửi nhầm kênh. Chọn matcher theo hợp đồng nghiệp vụ, không dùng matcher quá rộng thay cho việc sửa stubbing.

Nếu dùng `anyString()` trong snippet, cần static import `org.mockito.ArgumentMatchers.anyString`. Đừng dùng matcher như dữ liệu đầu vào gửi trực tiếp cho SUT.

## 9. Vì sao nới lỏng ở mức class hoặc mock dễ nguy hiểm hơn?

Mockito hỗ trợ cấu hình strictness ở nhiều mức tùy API và phiên bản: theo session/test, theo mock, hoặc theo từng stubbing. Với JUnit Jupiter, có thể dùng `@MockitoSettings` để xác định strictness của test class.

Ví dụ **không được khuyến nghị như cách sửa lỗi mặc định**:

```java
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@MockitoSettings(strictness = Strictness.LENIENT)
class BroadlyLenientTest {
    // Tất cả stubbing trong phạm vi test dùng strictness nới lỏng.
}
```

Đoạn trên minh họa cấu hình, không phải file test đầy đủ (nếu dùng MockitoExtension cần `@ExtendWith(MockitoExtension.class)` phù hợp). Trong một test class lớn, cách làm này có thể khiến rất nhiều stub thừa hoặc mismatch không còn được báo ở thời điểm hữu ích.

So sánh các lựa chọn:

| Phạm vi | Ví dụ | Bán kính ảnh hưởng | Đánh giá |
| --- | --- | --- | --- |
| **Một stub** | `lenient().when(mock.call("A")).thenReturn(v)` | Chỉ stubbing được đánh dấu | Ưu tiên **nếu thật sự cần**. |
| **Một mock** | Cấu hình mock lenient theo `MockSettings`/`@Mock` nếu phiên bản hỗ trợ | Có thể ảnh hưởng nhiều stubbing trên cùng mock | Chỉ cân nhắc khi lý do áp dụng cho cả mock. |
| **Một test/test class** | `@MockitoSettings(strictness = Strictness.LENIENT)` | Nhiều stub, có thể cả test class | Dễ che lỗi, tránh nếu chỉ có một stub đặc biệt. |
| **Cấu hình toàn suite** | Chỉnh strictness diện rộng ở runner/session | Rất nhiều test | Chỉ khi có quyết định kỹ thuật chung và kế hoạch kiểm soát chất lượng. |

Đừng xem việc “ít cảnh báo hơn” là “test chất lượng hơn”. Đặc biệt với mock có nhiều stubbing, strictness là hệ thống phản hồi hỗ trợ test giữ đúng hành vi.

### 9.1. Lựa chọn hợp lý hơn: cô lập fixture thành test helper

Nếu cùng một setup được dùng ở nhiều test nhưng chỉ một số cần stub, có thể tạo một helper **được gọi theo nhu cầu**:

```java
private void stubEmailEndpoint() {
    when(settings.endpointFor("EMAIL"))
            .thenReturn("https://example.test/messages");
}

@Test
void guiEmail() {
    stubEmailEndpoint();       // Chỉ test này cần.
    // ... gọi SUT và assert ...
}
```

Cách này giữ stubbing strict mà vẫn tránh lặp literal. Nhưng tránh xây một “helper tạo tất cả stub” mới dưới tên khác: nếu helper vẫn tạo nhiều stub không dùng thì vấn đề ban đầu chưa được giải quyết.

## 10. Lenient và những bẫy dễ bị hiểu nhầm trong Mockito

### 10.1. UnnecessaryStubbingException không phải lúc nào cũng cần lenient

Khi thấy lỗi này, trước tiên hãy xem dòng stubbing nào không được gọi:

- Test đã thay đổi nhánh điều kiện và không cần dữ liệu đó nữa?
- SUT đang dùng một mock instance khác do injection sai?
- Test mong chờ dependency được gọi nhưng thực tế trả sớm vì lỗi validation?
- Trong `@BeforeEach` có một stub chung mà test này không sử dụng?
- Test chạy cả hai nhánh trong một lượt, nhưng một nhánh không còn cần cấu hình chung?

Nếu không cần stub, **xóa nó**. Nếu mong SUT gọi dependency, cần kiểm tra SUT hoặc dữ liệu đầu vào. Chỉ khi stub không dùng là **một tình huống hợp lệ, có chủ đích** mới xét lenient.

### 10.2. PotentialStubbingProblem nên được điều tra trước khi nới lỏng

Một số trường hợp Mockito STRICT_STUBS phát hiện được lời gọi cùng phương thức nhưng khác đối số đã stub:

```java
when(settings.endpointFor("EMAIL")).thenReturn(URL);
// Code thật lại gọi settings.endpointFor("SMS").
```

Sửa bằng cách xác định test muốn kênh nào, stub đúng dữ liệu và xác minh output. Nếu hai lời gọi khác đối số đều là hành vi đúng, có thể dùng nhiều stub thích hợp hoặc `doReturn(...).when(mock).method(...)` khi tránh vấn đề đánh giá lời gọi trong stubbing nhiều lần. Không dùng `lenient()` để làm mờ một sai khác không hiểu rõ.

Một dấu hiệu quan trọng: lenient có thể khiến mismatch **không bị báo sớm**, nhưng lời gọi sai vẫn không khớp stub; mock có thể trả default answer. Nếu test thiếu assertion mạnh, bug có thể lọt qua.

### 10.3. lenient không làm phương thức void hay spy hoạt động khác

Với method `void`, không thể viết `when(mock.voidMethod()).thenReturn(...)` vì biểu thức `void` không có giá trị. Khi cần stub ngoại lệ hoặc no-op, dùng nhóm `doThrow(...)`/`doNothing(...)` theo API Mockito.

Nếu đối tượng là spy và method thật có side effect, `lenient().when(spy.realMethod())` vẫn có nguy cơ **gọi method thật ngay ở bước stubbing**. Leniency liên quan strictness, không liên quan việc Java phải đánh giá biểu thức. Khi thật sự cần stub spy, cân nhắc dạng do-style tương ứng:

```java
// Dành cho tình huống có chủ đích dùng spy:
// doReturn(value).when(spy).method(args);
// Nếu còn cần lenient cho riêng stub này, dùng:
// lenient().doReturn(value).when(spy).method(args);
```

Không dùng spy/partial mocking chỉ để vượt qua một cấu trúc khó test; thường nên refactor để đưa dependency bên ngoài qua constructor.

### 10.4. Lenient không thay thế việc quản lý vòng đời test

Nếu bạn giữ mock dùng chung xuyên qua nhiều test, một test có thể để lại invocation/stubbing ảnh hưởng test khác. Lenient **không dọn lịch sử mock và không reset state**. Với MockitoExtension, nên để mock được quản lý theo từng test; tránh static mutable mocks và các fixture chia sẻ trạng thái nếu không thực sự cần.

`reset(mock)` hoặc `clearInvocations(mock)` không phải cách chữa mặc định cho một fixture nhiều stub. Đặc biệt, `reset` xóa cả stubbing; `clearInvocations` chỉ xóa lịch sử invocation. Thường dễ bảo trì hơn khi tạo mock mới theo từng test và stub gần kịch bản.

## 11. Chọn đúng lớp bảo vệ: output, verify hay strictness?

Strictness và assertion/verification có vai trò khác nhau:

| Cơ chế | Câu hỏi được trả lời | Không thay thế được |
| --- | --- | --- |
| **Stubbing** `when(...).thenReturn(...)` | Dependency sẽ trả gì khi SUT gọi đúng đối số? | Assertion về output của SUT. |
| **Strictness** `STRICT_STUBS` | Có stubbing thừa hoặc một số mismatch đáng ngờ không? | Test hành vi nghiệp vụ đầy đủ. |
| **Leniency** trên một stub | Cho phép stub này được dùng tùy nhánh mà không bị strictness phàn nàn | Giải thích cho việc setup quá nhiều stub. |
| **JUnit assertion** | Kết quả, ngoại lệ, trạng thái có đúng hợp đồng không? | Xác nhận side effect chỉ xảy ra ở collaborator nếu không thể quan sát qua output. |
| **Mockito `verify`** | Một lời gọi/tương tác quan trọng đã diễn ra theo yêu cầu không? | Mọi logic nội bộ của SUT. |
| **`ArgumentCaptor`** | Đối số mà SUT truyền cho collaborator chứa dữ liệu gì? | Mọi khẳng định mà giá trị trả về đã phản ánh rõ. |

Ví dụ trong `MessageDispatcherTest`, khi gửi thật phải có `DispatchResult.SENT` và client nhận đúng endpoint/payload. Việc stub endpoint là **tiền đề**, không chứng minh SUT làm đúng. Ngược lại, `verify(client).send(...)` là hợp lý vì gửi thông điệp là một side effect quan trọng.

Đừng thêm `verifyNoMoreInteractions(settings, client)` chỉ để thể hiện sự nghiêm ngặt. Điều đó kiểm tra từng chi tiết tương tác chưa được verify, có thể làm test gãy nếu SUT có một lời gọi hợp lệ bổ sung. Hãy giữ sự nghiêm ngặt ở **đúng hợp đồng**.

### Khi dùng ArgumentCaptor

Với một collaborator nhận một request phức tạp, `ArgumentCaptor` hữu ích khi muốn assert một vài field do SUT tạo:

```java
// Ví dụ API độc lập, giả định các kiểu đã được định nghĩa:
ArgumentCaptor<DeliveryRequest> captor =
        ArgumentCaptor.forClass(DeliveryRequest.class);

verify(client).send(captor.capture());
assertEquals("EMAIL", captor.getValue().channel());
```

Đây là ví dụ minh họa **khác interface `DeliveryClient` của mục 4**: giả định trong dự án có một phiên bản client với `send(DeliveryRequest)` và kiểu `DeliveryRequest` tương ứng. Nếu dùng interface hai tham số `send(String, String)` của bài, `verify(client).send(expectedEndpoint, expectedPayload)` đã đủ; không cần captor.

Leniency không ảnh hưởng cách captor lấy dữ liệu từ invocation thật. Không cần dùng captor chỉ để xác nhận mock trả đúng giá trị đã stub.

## 12. Một quy trình chẩn đoán trước khi chọn lenient

Khi gặp lỗi strict stubbing, áp dụng lần lượt:

1. **Đọc lỗi chính xác.** `UnnecessaryStubbingException`, `PotentialStubbingProblem`, `WantedButNotInvoked` và `InvalidUseOfMatchersException` là những tình huống khác nhau.
2. **Tìm dòng stub được báo.** Nó nằm trong test, `@BeforeEach`, helper hay fixture chung?
3. **Xem SUT có chạy nhánh dự kiến không.** Test có truyền đúng dữ liệu? Có nhánh trả sớm?
4. **Xác nhận mock instance.** SUT đã nhận đúng mock được stub chưa, hay đang tự tạo dependency khác?
5. **Ưu tiên sửa thiết kế test:** bỏ stub không cần, chuyển stub vào test dùng nó, sửa đối số hoặc tách các kịch bản.
6. **Chỉ nếu cần ngoại lệ:** đánh dấu một stub `lenient()` và ghi một lý do dựa trên contract/vòng đời fixture.
7. **Giữ assertion mạnh:** output, exception và side effect có ý nghĩa vẫn phải được kiểm tra.
8. **Ghi kế hoạch bỏ lenient:** khi fixture được tách, xóa leniency và kiểm tra lại strictness.

Có thể mô tả thành một sơ đồ:

```text
Mockito báo strict stubbing
        |
        v
Stub có thật sự cần cho test này?
        |
   +----+----+
   |         |
 Không      Có
   |         |
 Xóa stub   Lời gọi SUT khớp đối số?
             |
         +---+---+
         |       |
        Không     Có
         |       |
  Sửa data/logic  Có dùng stub ở nhánh hiện tại?
                     |
                  +--+--+
                  |     |
                 Có    Không
                  |     |
             Giữ strict  Stub dùng chung có chủ đích?
                              |
                          +---+---+
                          |       |
                         Không     Có
                          |       |
                      Bỏ stub   Thử tách fixture;
                                nếu chưa khả thi:
                                lenient một stub
                                + ghi rõ lý do
```

Điểm quan trọng không phải “tránh mọi lỗi strictness”, mà là **phân biệt tín hiệu lỗi thật với ngoại lệ cấu hình đã được hiểu rõ**.

## 13. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách tốt hơn |
| --- | --- | --- |
| Gắn `lenient()` lên mọi stub trong `@BeforeEach` | Mất tín hiệu stub thừa/sai đối số ở nhiều nơi | Chỉ stub trong test cần; nếu không thể, chọn đúng một stub lenient. |
| Đổi toàn bộ class sang `Strictness.LENIENT` vì một test fail | Những test khác cũng mất kiểm tra strictness hữu ích | Điều tra test fail; nới lỏng nhỏ nhất có thể. |
| Dùng `anyString()` thay cho `eq("EMAIL")` chỉ để “match được” | Có thể che lỗi SUT gửi nhầm kênh | Stub/verify đúng đối số nghiệp vụ. |
| Gắn lenient vào stub không được dùng vì SUT dùng nhầm instance | Che lỗi wiring/dependency injection | Sửa constructor injection hoặc mock instance. |
| Xóa `assertEquals` sau khi strictness pass | Strictness chỉ kiểm tra kỹ thuật stubbing, không xác nhận business output | Giữ assertion trên kết quả thật của SUT. |
| Xem `verify` thất bại là lỗi strictness | `verify` kiểm tra tương tác, lenient không sửa contract | Kiểm tra lời gọi thực tế và kỳ vọng đúng. |
| Dùng `lenient().when(spy.method())` để né side effect | Method thật vẫn có thể chạy ngay khi setup | Dùng do-style hoặc mock collaborator. |
| Dùng một mock tĩnh chung cho nhiều test | Lịch sử stubbing/invocation có thể rò rỉ giữa test | Dùng vòng đời MockitoExtension và test độc lập. |
| Không ghi lý do ngoại lệ lenient | Người bảo trì không biết đó là chủ đích hay workaround | Comment ngắn chỉ ra nhánh, nguyên nhân, điều kiện gỡ bỏ. |
| Giữ lenient vĩnh viễn sau khi fixture đã tách | Nợ kỹ thuật, giảm khả năng phát hiện sai sót trong tương lai | Xóa lenient khi không còn stub chung cần thiết. |

### Lenient không phải một cấp độ “dễ test hơn”

Một test mạnh là test phát hiện sai khác nghiệp vụ. Mockito giúp kiểm soát collaborator và quan sát side effect, còn strict stubbing giúp phát hiện một số sai lệch trong chính cấu hình test. Nếu nới lỏng quá rộng, bạn có thể có **test xanh nhưng không còn bảo vệ đủ hành vi**.

Vì vậy, quyết định dùng lenient cần được đánh giá giống mọi ngoại lệ kỹ thuật khác: phạm vi hẹp, lý do có thể kiểm chứng, và khả năng gỡ bỏ.

## 14. Bài thực hành

### Bài A — Nhận diện stub thừa

Một test class có:

```java
@BeforeEach
void setUp() {
    when(settings.endpointFor("EMAIL")).thenReturn("https://example.test");
    sut = new MessageDispatcher(settings, client);
}

@Test
void dryRun() {
    assertEquals(
            DispatchResult.SKIPPED,
            sut.dispatch("EMAIL", "Hello", true)
    );
}
```

Với `STRICT_STUBS`, hãy dự đoán dấu hiệu khi kết thúc test. Viết lại fixture sao cho không cần lenient. Giải thích tại sao **bỏ stubbing chung** là giải pháp tốt hơn trong kịch bản nhỏ này.

### Bài B — Một lenient có lý do

Giả sử fixture của bài A là mã legacy đang được dùng ở nhiều test và chưa thể tách ngay. Hãy viết lại **chỉ dòng stubbing** bằng `lenient().when(...).thenReturn(...)`. Thêm comment nêu: nhánh `DRY_RUN` chủ động không đọc endpoint, stub dùng cho nhánh gửi thật, và sẽ chuyển vào test cần khi refactor.

### Bài C — Phân biệt mismatch với unused stub

Test stub `settings.endpointFor("EMAIL")` nhưng gọi `sut.dispatch("SMS", "Hello", false)`. Đây là tình huống gì, và vì sao đặt lenient không làm `"EMAIL"` khớp `"SMS"`? Hãy sửa theo đúng yêu cầu: nếu muốn kiểm tra `SMS`, stub `SMS`; nếu muốn kiểm tra `EMAIL`, đổi đầu vào.

### Bài D — Chọn mức strictness

Có 15 test, trong đó chỉ một shared stub có thể không được dùng ở nhánh hợp lệ. So sánh ba phương án:

1. `@MockitoSettings(strictness = Strictness.LENIENT)` trên cả class.
2. `lenient().when(...)` tại một stub.
3. Chuyển stub vào đúng những test cần.

**Đáp án định hướng:** (3) thường là lựa chọn sạch nhất; (2) là ngoại lệ chuyển tiếp nhỏ; (1) nới lỏng quá rộng nếu chỉ một stub đặc biệt.

### Bài E — Giữ verify độc lập với lenient

Trong nhánh dry run, nếu SUT bị sửa nhầm và gọi `client.send(...)`, test với `lenient()` có tự phát hiện không? Hãy viết assertion và `verifyNoInteractions(client)` để chứng minh lỗi side effect vẫn bị bắt.

### Bài F — Spy và do-style

Có spy mà method thật có thể ném `IllegalStateException` ngay khi gọi. Giải thích vì sao `lenient().when(spy.load("A")).thenReturn("OK")` không ngăn method thật chạy lúc stubbing. Tìm cú pháp do-style tránh method thật và nêu rằng chỉ thêm lenient nếu còn có một **lý do strictness độc lập**.

### Bài G — Đọc một test dài và giảm nợ kỹ thuật

Tìm (trong một bài tập giả định) 10 stub đặt ở `@BeforeEach`, nhưng 7 test chỉ dùng 2 stub. Đề xuất cách tách setup, đặt tên helper theo nhu cầu và duy trì `STRICT_STUBS`. Chỉ để lại stubbing lenient nào thực sự chưa thể tách, kèm lý do.

## 15. Checklist trước khi đánh dấu một stub lenient

- [ ] Tôi đã đọc đúng loại lỗi Mockito và xác định nơi khai báo stubbing.
- [ ] Tôi biết stub này không được sử dụng **một cách có chủ đích** trong kịch bản nào.
- [ ] Tôi đã thử bỏ stub hoặc chuyển nó vào test thật sự cần.
- [ ] Tôi đã kiểm tra không có lỗi wiring/mock instance hoặc sai đối số.
- [ ] Tôi giữ `STRICT_STUBS` cho các test/stub khác thay vì nới lỏng toàn class.
- [ ] Tôi chỉ dùng `lenient()` trên **một stubbing cần ngoại lệ**, không phải hàng loạt stub.
- [ ] Tôi ghi comment ngắn **kịch bản – lý do – điều kiện gỡ bỏ** ngay cạnh dòng lenient.
- [ ] Tôi không nhầm lenient với matcher rộng, default answer, spy hoặc hành vi của SUT.
- [ ] Tôi vẫn kiểm tra kết quả nghiệp vụ bằng assertion và interaction verification vừa đủ.
- [ ] Tôi không dùng lenient để dập `WantedButNotInvoked`, assertion failure hoặc matcher sai.
- [ ] Tôi không giữ shared mutable mock xuyên nhiều test chỉ vì đã bật lenient.
- [ ] Khi fixture được đơn giản hóa, tôi sẽ xóa leniency và giữ strict stubbing.

**Kết luận:** `Mockito.lenient()` là một **ngoại lệ có phạm vi nhỏ đối với các kiểm tra strict stubbing**, không phải cách sửa chung cho mọi test thất bại. Khi một fixture thực sự chia sẻ stub dùng tùy nhánh, đánh dấu **chỉ stub đó** là lenient và **ghi rõ nhánh nào không dùng, lý do hợp lệ, kế hoạch gỡ bỏ**. Trong phần lớn trường hợp, tách stubbing về đúng test cần nó vẫn là thiết kế tốt hơn. Giữ strictness cho phần còn lại và giữ assertion/verification theo contract sẽ giúp unit test Java rõ ý, phát hiện sai hành vi và bền sau refactor.

