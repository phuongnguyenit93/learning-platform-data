# Mock email, SMS và dịch vụ thông báo

Ứng dụng thường gửi email xác nhận đơn hàng, SMS chứa mã xác thực, thông báo thanh toán hoặc thông điệp chăm sóc khách hàng. Đây là các **phụ thuộc bên ngoài**: gửi thật có thể tốn tiền, chậm, bị giới hạn tần suất, cần thông tin xác thực, làm phiền người nhận và khiến unit test phụ thuộc mạng. Vì vậy, khi kiểm thử **logic lựa chọn kênh, nội dung và điều kiện được phép gửi**, ta không nên gọi nhà cung cấp email/SMS thực tế.

Mockito cho phép thay cổng giao tiếp bằng **test double**. Test chạy service thật, nhưng stub phản hồi của gateway và verify những lời gọi cần thiết: gửi đến đúng người, qua đúng kênh, nội dung đúng nghiệp vụ, không gửi khi không đủ điều kiện. Một test đạt với mock **không chứng minh email/SMS đã được nhà mạng hoặc người nhận nhận thành công**; nó chỉ chứng minh hành vi của phần mã đang kiểm thử tại ranh giới đã được thay thế.

Bài học thuộc chương **Phụ thuộc bên ngoài** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Ta sẽ thực hành Java 17, JUnit 5, Mockito `when/thenReturn`, `thenThrow`, `verify`, argument matcher và `ArgumentCaptor`; phân biệt mock, stub, fake, spy; xử lý kênh email/SMS, quyền đồng ý nhận SMS, lỗi gateway, phản hồi bất đồng bộ và retry có kiểm soát. Trọng tâm là **kiểm thử đúng hợp đồng quan sát được, không ràng buộc vào chi tiết nhà cung cấp**.

## 1. Xác định ranh giới cần mock

Hãy tách ba trách nhiệm:

1. **Quy tắc nghiệp vụ:** loại thông báo nào được gửi, cho ai, có cần consent, kênh email hay SMS?
2. **Tạo payload:** tiêu đề email, nội dung SMS, mã đơn hàng, địa chỉ nhận và metadata cần thiết.
3. **Vận chuyển:** gọi SMTP/HTTP API, xử lý mã lỗi, timeout, token, rate limit hoặc webhook từ nhà cung cấp.

Trong unit test của service, hai nhóm đầu cần **chạy thật**; nhóm thứ ba thường được thay bằng mock. Cách làm này giúp test có ích: nếu mock luôn cả service đang tạo thông báo, ta chỉ kiểm tra stub do chính test khai báo.

```mermaid
flowchart LR
    A["PaidOrderNotifier (SUT thật)"] --> B{"Kênh nào?"}
    B -->|EMAIL| C["EmailGateway (mock)"]
    B -->|SMS + đồng ý| D["SmsGateway (mock)"]
    B -->|Sai input / chưa đồng ý| E["Từ chối, không gọi gateway"]
    C -.-> F["SMTP / email API thật: KHÔNG chạy trong unit test"]
    D -.-> G["SMS API thật: KHÔNG chạy trong unit test"]
```

**Ranh giới cô lập** là interface do ứng dụng sở hữu, ví dụ `EmailGateway` và `SmsGateway`. Adapter phía production có thể gọi thư viện gửi email, HTTP client hoặc SDK của nhà cung cấp. Unit test không cần biết tên endpoint, cấu trúc SDK hoặc cách lưu API key.

| Loại kiểm thử | Có gửi thông báo thật? | Điều có thể chứng minh |
| --- | --- | --- |
| Unit test với Mockito | Không | Service gọi đúng cổng, đúng dữ liệu, đúng điều kiện và xử lý phản hồi/lỗi |
| Test adapter với HTTP stub hoặc fake server | Không gửi đến người dùng thật | Adapter tạo request HTTP/SMTP thích hợp theo API nhà cung cấp |
| Contract/integration test với sandbox được cho phép | Theo sandbox; không dùng tài khoản thật nếu không cần | Tương thích giao thức, authentication, mapping response trong môi trường kiểm thử |
| End-to-end test với hệ thống nhận thực | Có thể có tác dụng phụ thực | Luồng ngoài đời ở mức được kiểm soát, gồm queue/provider/webhook/điểm nhận |

**Không dùng unit test Mockito làm bằng chứng duy nhất về deliverability, spam filtering, mạng, DNS, số điện thoại hợp lệ hoặc hệ thống nhận thực.**

## 2. Thiết kế cổng email và SMS độc lập với SDK

Giả sử yêu cầu nghiệp vụ là gửi thông báo **đơn hàng đã thanh toán** qua đúng **một kênh**. Dữ liệu đầu vào có loại kênh, email, số điện thoại và cờ đồng ý nhận SMS. Những trường không thuộc kênh được chọn có thể để `null`.

```java
enum DeliveryChannel {
    EMAIL, SMS
}

record PaidOrderNotice(
    String orderId,
    DeliveryChannel channel,
    String email,
    String phoneE164,
    boolean smsOptIn
) {}

record EmailPayload(
    String to,
    String subject,
    String body
) {}

record SmsPayload(
    String toE164,
    String text
) {}

record ProviderReceipt(
    boolean accepted,
    String providerMessageId
) {}

interface EmailGateway {
    ProviderReceipt send(EmailPayload email);
}

interface SmsGateway {
    ProviderReceipt send(SmsPayload sms);
}
```

Trong mô hình này:

- `PaidOrderNotice` là **đầu vào nghiệp vụ**, không phải object của SDK nhà cung cấp.
- `EmailPayload` và `SmsPayload` là DTO truyền ra cổng.
- `ProviderReceipt.accepted()` chỉ nói nhà cung cấp **đã chấp nhận yêu cầu ở mức API** theo giả định của adapter; nó **không** khẳng định người dùng đã nhận, mở email hoặc đọc SMS.
- `providerMessageId` có thể cần để tra cứu trạng thái sau này; trong unit test ta có thể stub một ID xác định.
- `EmailGateway`/`SmsGateway` là các **port**, giúp ứng dụng không phụ thuộc trực tiếp vào lớp HTTP/SMTP của một nhà cung cấp.

Đây là minh họa; trong ứng dụng thật, có thể cần nhiều trạng thái chi tiết hơn (accepted, rejected, queued, delivered, failed), template version, tenant, locale hoặc correlation ID. Không nên nhồi mọi metadata vào `equals()` rồi buộc các test nghiệp vụ so sánh toàn bộ đối tượng.

## 3. Service thật: validation và consent trước gateway

Ta triển khai `PaidOrderNotifier`. Các quy tắc:

1. `orderId` bắt buộc có giá trị; `channel` không được `null`.
2. Kênh EMAIL bắt buộc có địa chỉ email không rỗng.
3. Kênh SMS chỉ được dùng khi `smsOptIn == true`; số điện thoại phải có định dạng E.164 cơ bản.
4. Khi không đạt quy tắc, ném lỗi **trước khi gọi bất kỳ gateway nào**.
5. Khi hợp lệ, chỉ gửi qua **gateway của kênh được chọn**; không tự động gửi lại qua kênh khác.

```java
import java.util.Objects;

final class NotificationNotAllowedException extends RuntimeException {
    NotificationNotAllowedException(String message) {
        super(message);
    }
}

final class PaidOrderNotifier {
    private final EmailGateway emails;
    private final SmsGateway texts;

    PaidOrderNotifier(EmailGateway emails, SmsGateway texts) {
        this.emails = Objects.requireNonNull(emails);
        this.texts = Objects.requireNonNull(texts);
    }

    ProviderReceipt notifyPaid(PaidOrderNotice notice) {
        if (notice == null) {
            throw new IllegalArgumentException("notice is required");
        }
        if (notice.orderId() == null || notice.orderId().isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (notice.channel() == null) {
            throw new IllegalArgumentException("channel is required");
        }

        String paidText = "Đơn " + notice.orderId() + " đã thanh toán";

        return switch (notice.channel()) {
            case EMAIL -> {
                if (notice.email() == null || notice.email().isBlank()) {
                    throw new IllegalArgumentException("email is required");
                }
                EmailPayload payload = new EmailPayload(
                    notice.email(),
                    "Xác nhận thanh toán",
                    paidText
                );
                yield emails.send(payload);
            }
            case SMS -> {
                if (!notice.smsOptIn()) {
                    throw new NotificationNotAllowedException(
                        "SMS consent is required"
                    );
                }
                if (notice.phoneE164() == null
                        || !notice.phoneE164()
                            .matches("\\+[1-9][0-9]{1,14}")) {
                    throw new IllegalArgumentException(
                        "phone must be in E.164 shape"
                    );
                }
                yield texts.send(new SmsPayload(
                    notice.phoneE164(), paidText
                ));
            }
        };
    }
}
```

**Giới hạn cố ý của ví dụ:** phép kiểm tra `matches("\\+[1-9][0-9]{1,14}")` chỉ kiểm tra **hình dạng cơ bản** của chuỗi kiểu E.164 (có dấu `+` và phần số). Nó không xác minh số có thực, được cấp phát, có nhận SMS được hay thuộc đúng quốc gia. Email ở đây cũng chỉ được kiểm tra không rỗng, **không được coi là bộ xác thực email production**. Ứng dụng thật nên đưa việc chuẩn hóa/xác thực địa chỉ vào lớp hoặc thư viện phù hợp và kiểm thử riêng.

Cờ `smsOptIn` chỉ minh họa một đầu vào quyền đồng ý. Trong hệ thống thật, sự đồng ý phải có nguồn dữ liệu đáng tin, phạm vi mục đích phù hợp, thời điểm và cơ chế thu hồi; **không coi một boolean do client không tin cậy gửi lên là bằng chứng pháp lý đủ để gửi SMS**.

Quan trọng với unit test: `notifyPaid(...)` là method thật của **SUT**. Chúng ta mock **hai dependency**, không mock service này hay stub nhánh validation nội bộ.

## 4. Test gửi email: stub gateway, capture payload

Tạo hai mock bằng `MockitoExtension`, gọi notifier thật, rồi kiểm tra gateway email nhận đúng địa chỉ và nội dung. SMS hoàn toàn không bị gọi.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class PaidOrderNotifierEmailTest {
    @Mock
    EmailGateway emails;

    @Mock
    SmsGateway texts;

    @Captor
    ArgumentCaptor<EmailPayload> emailCaptor;

    PaidOrderNotifier notifier;

    @BeforeEach
    void setUp() {
        notifier = new PaidOrderNotifier(emails, texts);
    }

    @Test
    void sendsCorrectEmailAndNeverTouchesSmsGateway() {
        ProviderReceipt accepted = new ProviderReceipt(true, "MAIL-42");
        when(emails.send(any(EmailPayload.class)))
            .thenReturn(accepted);

        PaidOrderNotice notice = new PaidOrderNotice(
            "O-42",
            DeliveryChannel.EMAIL,
            "buyer@example.test",
            null,
            false
        );

        ProviderReceipt actual = notifier.notifyPaid(notice);

        assertEquals(accepted, actual);
        assertTrue(actual.accepted());

        verify(emails).send(emailCaptor.capture());
        EmailPayload sent = emailCaptor.getValue();
        assertEquals("buyer@example.test", sent.to());
        assertEquals("Xác nhận thanh toán", sent.subject());
        assertEquals("Đơn O-42 đã thanh toán", sent.body());

        verifyNoInteractions(texts);
    }
}
```

Vì sao test có giá trị?

- `when(...).thenReturn(...)` **stub phản hồi** của provider nhưng không gửi email thật.
- `verify(emails).send(emailCaptor.capture())` xác nhận một lời gọi và thu nội dung thực tế do service tạo.
- Các assertion trên `to`, `subject`, `body` kiểm tra những trường nghiệp vụ cần đúng.
- `verifyNoInteractions(texts)` bảo vệ quy tắc **chọn EMAIL thì không gọi SMS**.
- `accepted == true` được lấy từ fake response; điều đó không chứng minh deliverability thực tế.

Trong test này `any(EmailPayload.class)` được dùng **để stub đầu vào**, còn captor kiểm tra dữ liệu gửi ra sau khi SUT chạy. Không nên chỉ stub bằng `any()` rồi bỏ assertion về recipient: nếu service gửi sai địa chỉ, test quá yếu có thể vẫn đạt.

### Có cần verify mọi method của mock không?

Không. Tương tác với `EmailGateway.send(...)` là hợp đồng quan trọng. Nếu service được refactor để thêm logging nội bộ không liên quan, test không nên thất bại. `verifyNoMoreInteractions(emails)` chỉ hữu ích nếu **không một tương tác email nào khác** là ràng buộc nghiệp vụ; không thêm mặc định.

## 5. Test gửi SMS: đúng số, đúng nội dung, có consent

Khi kênh là SMS và đã có quyền đồng ý hợp lệ, service phải gọi `SmsGateway`, không gọi `EmailGateway`.

```java
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class PaidOrderNotifierSmsTest {
    @Test
    void sendsSmsOnlyWhenOptedIn() {
        EmailGateway emails = mock(EmailGateway.class);
        SmsGateway texts = mock(SmsGateway.class);
        PaidOrderNotifier notifier = new PaidOrderNotifier(emails, texts);

        when(texts.send(any(SmsPayload.class)))
            .thenReturn(new ProviderReceipt(true, "SMS-99"));

        ProviderReceipt receipt = notifier.notifyPaid(
            new PaidOrderNotice(
                "O-99",
                DeliveryChannel.SMS,
                null,
                "+84901234567",
                true
            )
        );

        assertEquals("SMS-99", receipt.providerMessageId());

        ArgumentCaptor<SmsPayload> captured =
            ArgumentCaptor.forClass(SmsPayload.class);
        verify(texts).send(captured.capture());

        assertEquals("+84901234567", captured.getValue().toE164());
        assertEquals("Đơn O-99 đã thanh toán",
                     captured.getValue().text());
        verifyNoInteractions(emails);
    }
}
```

**Lưu ý:** các số điện thoại và email trong bài chỉ là dữ liệu ví dụ; không dùng địa chỉ người dùng thực trong unit test. Đặc biệt không gửi OTP, nội dung thanh toán hoặc thông tin cá nhân ra ngoài chỉ để “kiểm tra cho thật”.

Ở nhánh SMS, việc lựa chọn kênh không dựa trên tên implementation của provider hay Spring bean name: nó dựa vào `DeliveryChannel.SMS`, một khái niệm nghiệp vụ. Nhờ thế test vẫn bền vững nếu đổi nhà cung cấp SMS hoặc thay adapter.

## 6. Input sai và chưa đồng ý: không gọi bất kỳ gateway nào

Các quy tắc biết được từ request phải được áp dụng **trước I/O**. Đây là nơi `verifyNoInteractions(emails, texts)` rất phù hợp.

```java
import java.util.stream.Stream;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

@ExtendWith(MockitoExtension.class)
class PaidOrderNotifierInvalidInputTest {
    @Mock EmailGateway emails;
    @Mock SmsGateway texts;

    PaidOrderNotifier notifier;

    @BeforeEach
    void setUp() {
        notifier = new PaidOrderNotifier(emails, texts);
    }

    static Stream<Arguments> invalidNotices() {
        return Stream.of(
            Arguments.of("null notice", (PaidOrderNotice) null),
            Arguments.of("blank order",
                new PaidOrderNotice(" ", DeliveryChannel.EMAIL,
                    "buyer@example.test", null, false)),
            Arguments.of("missing channel",
                new PaidOrderNotice("O-1", null,
                    "buyer@example.test", null, false)),
            Arguments.of("missing email",
                new PaidOrderNotice("O-1", DeliveryChannel.EMAIL,
                    "", null, false)),
            Arguments.of("missing sms phone",
                new PaidOrderNotice("O-1", DeliveryChannel.SMS,
                    null, null, true)),
            Arguments.of("bad sms phone format",
                new PaidOrderNotice("O-1", DeliveryChannel.SMS,
                    null, "0901234567", true))
        );
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("invalidNotices")
    void invalidInputNeverTouchesProvider(
        String scenario, PaidOrderNotice notice
    ) {
        assertThrows(IllegalArgumentException.class,
            () -> notifier.notifyPaid(notice));
        verifyNoInteractions(emails, texts);
    }
}
```

Với điều kiện **chưa đồng ý nhận SMS**, test riêng sẽ diễn đạt chính xác exception domain:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

class SmsConsentTest {
    @Test
    void neverSendsSmsWithoutOptIn() {
        EmailGateway emails = mock(EmailGateway.class);
        SmsGateway texts = mock(SmsGateway.class);
        PaidOrderNotifier notifier = new PaidOrderNotifier(emails, texts);

        PaidOrderNotice notice = new PaidOrderNotice(
            "O-42", DeliveryChannel.SMS, null, "+84901234567", false
        );

        assertThrows(NotificationNotAllowedException.class,
            () -> notifier.notifyPaid(notice));
        verifyNoInteractions(emails, texts);
    }
}
```

Không cần khai báo `when(texts.send(...)).thenReturn(...)` trong các test này: service không được gọi gateway. Việc stub sẵn một phản hồi rồi không sử dụng có thể dẫn đến `UnnecessaryStubbingException` khi dùng `Strictness.STRICT_STUBS`. Hãy giữ setup tối thiểu, **chỉ stub những dependency thực sự cần trong mỗi kịch bản**.

### `never()` khác `verifyNoInteractions(...)`

`verify(texts, never()).send(any(SmsPayload.class))` chỉ cấm lời gọi `send(...)` với đối số khớp; một method khác trên `texts` vẫn có thể được gọi. `verifyNoInteractions(texts)` cấm **mọi tương tác** với mock đó. Khi yêu cầu là “chưa được phép chạm tới provider”, dạng thứ hai rõ ràng và tránh bẫy matcher `null`.

Nếu một service cần hỏi cổng `ConsentPort` để xác định quyền nhận SMS, cổng đó **được phép bị gọi**; khi không có quyền, chỉ cấm các cổng gửi thật. Đừng dùng `verifyNoInteractions(consent, texts)` cho một kịch bản vốn bắt buộc phải tra consent từ bên ngoài.

## 7. Mô phỏng gateway từ chối: “accepted” khác “delivered”

Không phải lời gọi gateway nào cũng được chấp nhận. Nhà cung cấp có thể trả response từ chối ngay ở mức API. Trong contract minh họa, service **chuyển tiếp receipt** cho caller; nó không tự động chuyển sang kênh khác.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class EmailProviderRejectedTest {
    @Test
    void returnsProviderRejectionWithoutSwitchingToSms() {
        EmailGateway emails = mock(EmailGateway.class);
        SmsGateway texts = mock(SmsGateway.class);
        PaidOrderNotifier notifier = new PaidOrderNotifier(emails, texts);

        when(emails.send(any(EmailPayload.class)))
            .thenReturn(new ProviderReceipt(false, null));

        ProviderReceipt receipt = notifier.notifyPaid(
            new PaidOrderNotice(
                "O-42", DeliveryChannel.EMAIL,
                "buyer@example.test", null, false
            )
        );

        assertFalse(receipt.accepted());
        assertEquals(null, receipt.providerMessageId());
        verifyNoInteractions(texts);
    }
}
```

Ở test này, `accepted=false` là trạng thái **adapter trả về**. Tùy hợp đồng sản phẩm, service có thể cần biến nó thành lỗi nghiệp vụ, lưu kết quả để xử lý sau, hoặc yêu cầu con người kiểm tra. Không tự suy rằng provider từ chối nghĩa là số người nhận không tồn tại.

Ngay cả `accepted=true` cũng có thể mới là **queued/accepted by API**. Việc gửi thành công qua email/SMS có thể phụ thuộc worker, hạ tầng bên ngoài, khả năng nhận của thiết bị hoặc webhook về sau. Unit test không thể xác minh điều mà nó đã cố ý mock đi.

**Không tự động fallback EMAIL → SMS khi email lỗi** nếu người dùng chưa đồng ý SMS hoặc kịch bản không cho phép liên hệ qua kênh thứ hai. Chính sách fallback cần là một yêu cầu nghiệp vụ riêng và phải có test consent tương ứng.

## 8. Mô phỏng timeout và exception của nhà cung cấp

Để kiểm thử nhánh lỗi, `thenThrow(...)` cho một mock method trả giá trị:

```java
final class ProviderUnavailableException extends RuntimeException {
    ProviderUnavailableException(String message) {
        super(message);
    }
}
```

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class EmailProviderFailureTest {
    @Test
    void propagatesGatewayFailureAndDoesNotSendSms() {
        EmailGateway emails = mock(EmailGateway.class);
        SmsGateway texts = mock(SmsGateway.class);
        PaidOrderNotifier notifier = new PaidOrderNotifier(emails, texts);

        when(emails.send(any(EmailPayload.class)))
            .thenThrow(new ProviderUnavailableException(
                "Provider timed out"
            ));

        assertThrows(ProviderUnavailableException.class,
            () -> notifier.notifyPaid(
                new PaidOrderNotice(
                    "O-42", DeliveryChannel.EMAIL,
                    "buyer@example.test", null, false
                )
            ));

        verifyNoInteractions(texts);
    }
}
```

Test bảo vệ chính sách hiện tại: **khi email gateway ném lỗi, service không được tự ý gửi SMS**. Nếu sản phẩm quy định retry hoặc lưu vào outbox, cần mở rộng implementation và thêm test riêng cho hành vi đó. Không nên dùng `lenient()` hoặc một stub “luôn thành công” để che mất nhánh lỗi quan trọng.

### Không gộp mọi lỗi provider thành một loại

| Tình trạng provider | Ví dụ | Cách phản ứng cần quyết định theo hợp đồng |
| --- | --- | --- |
| Từ chối xác định | Địa chỉ không hợp lệ, thiếu quyền gửi | Thường không retry y nguyên vô hạn |
| Lỗi xác thực/cấu hình | API key sai, sender chưa xác minh | Báo lỗi cấu hình, không lặp tự động tùy tiện |
| Rate limit | Quá giới hạn trong thời gian ngắn | Có thể backoff, tôn trọng chỉ dẫn provider |
| Lỗi tạm thời | HTTP 503 hoặc service unavailable | Có thể retry giới hạn nếu hệ thống bảo đảm không tạo trùng |
| Timeout không rõ kết quả | Request có thể đã được nhận nhưng response bị mất | **Không** suy rằng provider chưa gửi; cần idempotency/trạng thái |
| API chấp nhận, delivery sau đó thất bại | Webhook báo bounced/undelivered | Xử lý lifecycle sau chấp nhận, không quy thành lỗi gửi đồng bộ |

Những thuật ngữ như HTTP 429/503 chỉ là ví dụ giao thức; chính sách retry cụ thể phụ thuộc API nhà cung cấp, cơ chế idempotency và yêu cầu nghiệp vụ.

## 9. Phương thức `void`: mock mặc định không thực hiện tác dụng phụ

Một số SDK gửi tin kiểu `void send(...)`, không trả receipt. Với **mock thường**, phương thức `void` chưa stub mặc định không làm gì nhưng Mockito vẫn ghi nhận lời gọi.

```java
interface LegacySmsClient {
    void sendText(String phoneE164, String body);
}

final class LegacySmsUseCase {
    private final LegacySmsClient client;

    LegacySmsUseCase(LegacySmsClient client) {
        this.client = client;
    }

    void sendOrderPaid(String phoneE164, String orderId) {
        if (phoneE164 == null || phoneE164.isBlank()) {
            throw new IllegalArgumentException("phone is required");
        }
        client.sendText(phoneE164, "Đơn " + orderId + " đã thanh toán");
    }
}
```

```java
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class LegacySmsUseCaseTest {
    @Test
    void capturesTextWithoutCallingAnyRealSmsProvider() {
        LegacySmsClient client = mock(LegacySmsClient.class);
        LegacySmsUseCase service = new LegacySmsUseCase(client);

        service.sendOrderPaid("+84901234567", "O-99");

        ArgumentCaptor<String> body =
            ArgumentCaptor.forClass(String.class);
        verify(client).sendText(eq("+84901234567"), body.capture());
        assertEquals("Đơn O-99 đã thanh toán", body.getValue());
    }
}
```

`eq(...)` được dùng vì `body.capture()` là matcher; nếu một tham số của invocation đã dùng matcher, **tất cả tham số khác cũng cần matcher**. Viết `verify(client).sendText("+84901234567", body.capture())` có thể gây `InvalidUseOfMatchersException`.

### Ném lỗi cho method `void` bằng `doThrow`

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;

class LegacySmsFailureTest {
    @Test
    void reportsFailureFromVoidClient() {
        LegacySmsClient client = mock(LegacySmsClient.class);
        LegacySmsUseCase service = new LegacySmsUseCase(client);

        doThrow(new ProviderUnavailableException("SMS unavailable"))
            .when(client)
            .sendText("+84901234567", "Đơn O-99 đã thanh toán");

        assertThrows(ProviderUnavailableException.class,
            () -> service.sendOrderPaid("+84901234567", "O-99"));
    }
}
```

Không dùng `when(client.sendText(...))` với method `void` vì Java không có biểu thức trả giá trị để truyền cho `when`. Với mock bình thường, `doNothing()` thường không cần thiết; với **spy của client thật**, `doNothing().when(spy).sendText(...)` có thể ngăn lời gọi thật, nhưng dễ bỏ sót một method khác đang truy cập mạng. Thực hành an toàn hơn là mock port ngoài, không spy transport thật.

## 10. Chọn `eq`, `argThat` hay `ArgumentCaptor` cho payload

Các cách dưới đây đều có chỗ dùng:

| Mục tiêu | Cách diễn đạt | Đánh đổi |
| --- | --- | --- |
| Cần đúng toàn bộ DTO bất biến | `verify(emails).send(eq(expected))` | Ngắn, nhưng `equals()` kiểm tra mọi trường của record |
| Chỉ cần một điều kiện ngắn | `verify(emails).send(argThat(p -> ...))` | Predicate gọn; lỗi có thể khó biết sai trường nào |
| Muốn kiểm tra nhiều trường riêng | `ArgumentCaptor<EmailPayload>` + JUnit assertions | Nhiều dòng hơn nhưng lỗi dễ xác định |
| Không quan tâm nội dung ở bước stubbing | `when(emails.send(any(EmailPayload.class)))` | Tránh cấu hình quá chặt; cần assert payload ở bước khác |
| Chỉ cần không có tác dụng phụ | `verifyNoInteractions(emails, texts)` | Không cần captor hoặc matcher |

Ví dụ dùng `argThat` cho hai trường quan trọng:

```java
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.Mockito.verify;

verify(emails).send(argThat((EmailPayload payload) ->
    payload != null
        && "buyer@example.test".equals(payload.to())
        && payload.body().contains("O-42")
));
```

Đây là **lựa chọn thay thế** cho verification bằng captor trong cùng kịch bản đã chạy SUT, không phải một bước phải chạy song song. Nếu test cần chứng minh email **chứa đầy đủ và đúng** thông điệp xác nhận, chỉ dùng `contains("O-42")` có thể quá yếu; nên assert nội dung cụ thể hoặc dùng một formatter được kiểm thử riêng.

Khi DTO thêm timestamp, correlation ID hoặc thông tin template được tạo động, tránh so sánh toàn bộ DTO nếu những trường ấy **không thuộc hợp đồng của test**. Tuy nhiên, nếu correlation ID bắt buộc phải hiện diện cho tracing hoặc template version có ảnh hưởng nghiệp vụ, hãy kiểm tra điều kiện tương ứng một cách có chủ đích.

## 11. Không nhầm “gateway đã được gọi” với “thông báo đã hoàn tất”

Nhiều notification service không gửi đồng bộ. API có thể ghi vào queue hoặc trả `CompletionStage`, trong khi việc giao đến người dùng hoàn thành sau đó.

```java
import java.util.concurrent.CompletionStage;

interface AsyncEmailGateway {
    CompletionStage<ProviderReceipt> submit(EmailPayload payload);
}

final class AsyncEmailNotifier {
    private final AsyncEmailGateway gateway;

    AsyncEmailNotifier(AsyncEmailGateway gateway) {
        this.gateway = gateway;
    }

    CompletionStage<ProviderReceipt> send(EmailPayload payload) {
        return gateway.submit(payload);
    }
}
```

JUnit test điều khiển completion **không dùng sleep**:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class AsyncEmailNotifierTest {
    @Test
    void invocationCanHappenBeforeCompletion() {
        AsyncEmailGateway gateway = mock(AsyncEmailGateway.class);
        AsyncEmailNotifier notifier = new AsyncEmailNotifier(gateway);
        EmailPayload payload = new EmailPayload(
            "buyer@example.test", "Paid", "Đơn O-42 đã thanh toán"
        );

        CompletableFuture<ProviderReceipt> pending =
            new CompletableFuture<>();
        when(gateway.submit(payload)).thenReturn(pending);

        CompletionStage<ProviderReceipt> stage = notifier.send(payload);
        verify(gateway).submit(payload);
        assertFalse(stage.toCompletableFuture().isDone());

        ProviderReceipt accepted =
            new ProviderReceipt(true, "MAIL-ASYNC-1");
        pending.complete(accepted);

        assertEquals(accepted,
                     stage.toCompletableFuture().join());
    }
}
```

`verify(gateway).submit(payload)` chứng minh **invocation** xảy ra; `assertFalse(...isDone())` chứng minh tác vụ **chưa hoàn thành** tại thời điểm đó; `pending.complete(...)` cho phép test hoàn tất tác vụ một cách xác định. `accepted=true` vẫn chỉ phản ánh receipt của mock, không chứng minh thư đã vào inbox.

Nếu mô phỏng lỗi bất đồng bộ, dùng `pending.completeExceptionally(...)` rồi `assertThrows(CompletionException.class, () -> stage.toCompletableFuture().join())` và kiểm tra nguyên nhân. Tránh `Thread.sleep(...)` để đợi các worker có lịch chạy không xác định.

**Lưu ý:** Một số implementation có thể chuyển tiếp hoặc biến đổi future; nên kiểm tra trạng thái qua `CompletionStage` trả về thay vì giả định nó luôn là cùng instance mà gateway cấp.

## 12. Retry và idempotency: đừng tạo tin nhắn trùng khi mất phản hồi

Notification gateway có thể timeout **sau khi đã nhận yêu cầu**. Nếu service gửi lại ngay mà không có idempotency, người nhận có thể nhận hai SMS hoặc hai email. Vì vậy, test retry cần diễn đạt cả **số lần thử** và **khóa idempotency ổn định** — không chỉ “lần hai trả thành công”.

Minh họa một cổng hỗ trợ idempotency:

```java
interface IdempotentSmsGateway {
    ProviderReceipt send(SmsPayload payload, String idempotencyKey);
}

final class TransientNotificationException extends RuntimeException {
    TransientNotificationException(String message) {
        super(message);
    }
}

final class RetryOnceSmsService {
    private final IdempotentSmsGateway gateway;

    RetryOnceSmsService(IdempotentSmsGateway gateway) {
        this.gateway = gateway;
    }

    ProviderReceipt send(SmsPayload payload, String idempotencyKey) {
        try {
            return gateway.send(payload, idempotencyKey);
        } catch (TransientNotificationException temporary) {
            // Chỉ retry loại lỗi đã được chính sách xác định là có thể thử lại.
            return gateway.send(payload, idempotencyKey);
        }
    }
}
```

Test các lần gọi và cùng một key:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class RetryOnceSmsServiceTest {
    @Test
    void retriesTransientFailureWithSameIdempotencyKey() {
        IdempotentSmsGateway gateway = mock(IdempotentSmsGateway.class);
        RetryOnceSmsService service = new RetryOnceSmsService(gateway);
        SmsPayload payload =
            new SmsPayload("+84901234567", "Đơn O-42 đã thanh toán");

        when(gateway.send(payload, "NOTICE-O-42-SMS"))
            .thenThrow(new TransientNotificationException("Retryable"))
            .thenReturn(new ProviderReceipt(true, "SMS-RECOVERED"));

        ProviderReceipt receipt =
            service.send(payload, "NOTICE-O-42-SMS");

        assertEquals("SMS-RECOVERED", receipt.providerMessageId());
        verify(gateway, times(2))
            .send(payload, "NOTICE-O-42-SMS");
    }
}
```

Ví dụ này chỉ minh họa chính sách **thử lại đúng một lần với cùng idempotency key**. Nó **không tự bảo đảm** nhà cung cấp thực hiện “gửi nhiều request nhưng chỉ tạo một thông báo”. Điều đó phải được hỗ trợ bằng contract idempotency thực sự của gateway hoặc cơ chế deduplication ở hệ thống của bạn. Không phải mọi nhà cung cấp SMS đều cung cấp cùng semantics.

Trong thực tế, còn cần kiểm soát:

- Chỉ retry lỗi tạm thời được chính sách cho phép; không retry lỗi permanent hoặc thiếu consent.
- Giới hạn số lần, backoff và tránh retry liên tục làm quá tải provider.
- Bảo đảm key ổn định **giữa các attempt của cùng một notification** nhưng không vô tình dùng chung cho hai thông báo khác nhau.
- Theo dõi trạng thái uncertain khi timeout; cân nhắc outbox, hàng đợi, reconciliation hoặc webhook nếu yêu cầu đáng tin cậy cao.
- Không dùng `verify(times(2))` trong mọi test: chỉ kiểm tra số lần thử khi **retry policy** chính là hợp đồng của kịch bản đó.

## 13. Fallback giữa email và SMS cần một quy tắc riêng

Việc có cả `EmailGateway` và `SmsGateway` **không có nghĩa** khi email thất bại phải tự động gửi SMS. Trong các hệ thống liên lạc, thay đổi kênh có thể thay đổi phí, nội dung được phép gửi, quy định consent và trải nghiệm người dùng.

Giả sử chính sách sản phẩm là:

- Chọn EMAIL → chỉ gọi email; lỗi được báo để ứng dụng quyết định sau.
- Chọn SMS → chỉ gọi SMS nếu có sự đồng ý.
- **Không có fallback tự động** trong `PaidOrderNotifier`.

Các test ở mục 4, 5, 7 và 8 đã kiểm tra đúng chính sách này bằng `verifyNoInteractions` trên gateway còn lại.

Nếu sau này sản phẩm có fallback được phê duyệt, hãy tách chính sách:

1. Xác định lỗi nào kích hoạt fallback.
2. Xác định kênh đích có được phép liên lạc với người dùng không.
3. Xác định việc gửi lần đầu đã có thể thành công nhưng response bị mất hay chưa.
4. Xác định khi nào tạo thông báo thứ hai là hợp lệ, và cách chống gửi trùng.
5. Tạo các test riêng: fallback được phép, chưa có consent, lỗi uncertain, fallback cũng thất bại.

Không thay đổi matcher thành `any()` hoặc thêm `verify(sms)` trong test email chỉ để phù hợp một implementation mới; hãy viết lại **hợp đồng nghiệp vụ** trước rồi mới thay đổi test.

## 14. Khi nào mock, stub, fake hoặc spy?

| Test double | Vai trò trong thông báo | Phù hợp khi |
| --- | --- | --- |
| **Mock** `EmailGateway` | Ghi nhận `send(...)`, có thể verify hoặc capture payload | Unit test service cần chắc chắn gửi đúng/cấm gửi |
| **Stub** phản hồi email/SMS | `thenReturn(ProviderReceipt)`, `thenThrow(...)` | Muốn kiểm soát nhánh accepted/rejected/failure |
| **Fake** in-memory outbox | Lưu thông báo trong một danh sách giả có hành vi nhất định | Workflow nhiều bước cần quan sát trạng thái queue/outbox |
| **Spy** trên một formatter thuần túy | Chạy logic thật và thay một method có chủ đích | Hiếm khi cần; tránh spy client đang có network connection |
| **Dummy** | Tham số chỉ để đáp ứng chữ ký nhưng không được sử dụng | Không cần tạo mock phức tạp |

Ví dụ một fake đơn giản cho message outbox:

```java
import java.util.ArrayList;
import java.util.List;

interface OutboxPort {
    void append(EmailPayload payload);
}

final class InMemoryOutbox implements OutboxPort {
    private final List<EmailPayload> entries = new ArrayList<>();

    @Override
    public void append(EmailPayload payload) {
        entries.add(payload);
    }

    List<EmailPayload> entries() {
        return List.copyOf(entries);
    }
}
```

Fake này có trạng thái và logic thật đơn giản. Nó có thể hữu ích khi test một workflow ghi nhiều thông báo cần xem nội dung tổng hợp. Tuy nhiên, `InMemoryOutbox` **không phải mô phỏng chính xác** transaction, retry, lock, concurrency hoặc delivery của outbox production. Nếu cần hành vi hạ tầng thật, hãy có integration test riêng.

### Không spy SDK gửi thư thật

`spy(realSmtpClient)` hoặc `spy(realSmsClient)` rất dễ gây tác dụng phụ: một method chưa stub có thể kết nối mạng hoặc gửi tin. `doReturn(...).when(spy)` tránh chạy **method được stub** trong lúc setup, nhưng **không chặn mọi method thật khác**. Với cổng ngoài, một Mockito mock thuần hoặc HTTP fake server chuyên dụng thường an toàn hơn.

## 15. Kiểm thử adapter ở tầng phù hợp

Port giúp unit test service không phụ thuộc SDK, nhưng adapter sản xuất vẫn cần kiểm tra việc dịch DTO thành lời gọi provider. Ví dụ cấu trúc:

```java
interface ProviderEmailClient {
    String submit(String recipient, String subject, String body);
}

final class ProviderEmailAdapter implements EmailGateway {
    private final ProviderEmailClient client;

    ProviderEmailAdapter(ProviderEmailClient client) {
        this.client = client;
    }

    @Override
    public ProviderReceipt send(EmailPayload payload) {
        String providerId = client.submit(
            payload.to(), payload.subject(), payload.body()
        );
        return new ProviderReceipt(true, providerId);
    }
}
```

Unit test adapter:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class ProviderEmailAdapterTest {
    @Test
    void mapsBusinessPayloadToProviderClient() {
        ProviderEmailClient client = mock(ProviderEmailClient.class);
        ProviderEmailAdapter adapter = new ProviderEmailAdapter(client);
        EmailPayload email = new EmailPayload(
            "buyer@example.test", "Paid", "Đơn O-42 đã thanh toán"
        );

        when(client.submit(
            "buyer@example.test", "Paid", "Đơn O-42 đã thanh toán"
        )).thenReturn("PROVIDER-42");

        ProviderReceipt receipt = adapter.send(email);

        assertEquals(new ProviderReceipt(true, "PROVIDER-42"),
                     receipt);
        verify(client).submit(
            "buyer@example.test", "Paid", "Đơn O-42 đã thanh toán"
        );
    }
}
```

Test này chứng minh **mapping trong adapter**, không chứng minh network. Một bước tiếp theo có thể dùng fake HTTP server hoặc sandbox để kiểm tra serialization, header và auth mà không gửi tin thật. Không nên gọi provider production trong test chạy hàng ngày, cũng không ghi token hoặc mật khẩu thực vào fixture.

**Đừng lặp toàn bộ test service ở tầng adapter:** test service bảo vệ business routing và payload; test adapter bảo vệ mapping và xử lý response/error của SDK. Chia trách nhiệm như vậy giúp thay provider mà ít phải sửa test nghiệp vụ.

## 16. Test matrix cho thông báo email và SMS

| Kịch bản | Stub cần có | Kết quả cần assert | Tương tác quan trọng |
| --- | --- | --- | --- |
| EMAIL hợp lệ | Email trả accepted | Receipt và các field email | Email gọi một lần, SMS không gọi |
| SMS hợp lệ, đã opt-in | SMS trả accepted | Receipt, số và nội dung SMS | SMS gọi, email không gọi |
| Request `null` | Không | `IllegalArgumentException` | Không gọi cả hai |
| `orderId` trống | Không | `IllegalArgumentException` | Không gọi cả hai |
| Kênh thiếu | Không | `IllegalArgumentException` | Không gọi cả hai |
| Email thiếu địa chỉ | Không | `IllegalArgumentException` | Không gọi cả hai |
| SMS thiếu consent | Không | `NotificationNotAllowedException` | Không gọi cả hai |
| SMS sai định dạng cơ bản | Không | `IllegalArgumentException` | Không gọi cả hai |
| Provider từ chối | Gateway trả `accepted=false` | Phản hồi từ chối theo hợp đồng | Không fallback trái phép |
| Gateway exception/timeout | `thenThrow` | Exception hoặc trạng thái lỗi phù hợp | Không gửi sang kênh khác trái phép |
| API trả future đang pending | Stub future chưa hoàn thành | Invocation đã xảy ra, completion chưa | Chỉ coi hoàn thành sau signal |
| Retry transient có key | Stub throw rồi return | Thành công sau lần thử được phép | Số attempt và cùng key |
| Adapter map payload | Stub provider client | ID/receipt được map đúng | Provider client nhận đúng tham số |

Không nhất thiết viết mỗi ô thành một test nếu nhiều kịch bản có thể dùng `@ParameterizedTest` mà vẫn dễ đọc. Nhưng **mỗi quy tắc quan trọng cần có bằng chứng**: assertion trên kết quả hoặc exception, cộng verification khi cần chứng minh tác dụng phụ **có hoặc không xảy ra**.

## 17. Lỗi phổ biến khiến test sai hoặc dễ vỡ

| Lỗi | Hậu quả | Cách làm phù hợp |
| --- | --- | --- |
| Mock chính `PaidOrderNotifier` rồi `when(notifier.notifyPaid(...))` | Chỉ kiểm tra stub, không chạy logic chọn kênh | Tạo SUT thật, mock Email/SMS port |
| Đặt endpoint/API key thật trong test | Dễ gửi tin ngoài ý muốn, lộ thông tin | Dùng mock, sandbox hoặc fake server |
| Stub tất cả gateway trong `@BeforeEach` | Stub thừa, `STRICT_STUBS` báo unused | Stub trong đúng test cần gọi |
| `verify(email).send(any())` mà không xem recipient | Có thể gửi sai người nhưng test vẫn đạt | Captor hoặc `argThat` cho trường quan trọng |
| So sánh toàn bộ DTO có trace/timestamp ngẫu nhiên | Test hỏng vì metadata ngoài hợp đồng | Assert đúng trường nghiệp vụ cần thiết |
| Nhánh EMAIL cũng phải gọi SMS “để chắc ăn” | Gửi trùng, sai consent/kênh | `verifyNoInteractions(texts)` trừ khi có fallback hợp lệ |
| Chỉ `assertThrows` trên input sai | Service có thể đã gửi rồi mới ném lỗi | Thêm `verifyNoInteractions` ở cổng ngoài |
| Xem `accepted=true` là đã giao thành công | Khẳng định vượt quá dữ liệu provider trả | Phân biệt accepted, queued, delivered, failed |
| Retry timeout ngay bằng ID mới | Có nguy cơ gửi trùng | Key ổn định + hỗ trợ idempotency/dedup |
| `verifyNoMoreInteractions` ở mọi test | Khóa chi tiết triển khai không cần thiết | Chỉ verify hợp đồng, hạn chế over-verification |
| Spy client HTTP/SMTP thật | Method chưa stub có thể chạy network | Mock port hoặc fake transport |
| Dùng `Thread.sleep` để chờ async delivery | Test chậm và không ổn định | Điều khiển `CompletableFuture`/callback trực tiếp |
| Assert nguyên văn `toString()` của payload/SDK | Phụ thuộc format debug | Assert trường hoặc định dạng có hợp đồng |
| Coi regex E.164 ví dụ là kiểm tra số thật | Bỏ sót dữ liệu không tồn tại, số chưa cấp phát | Xác thực/chuẩn hóa tại lớp phù hợp và kiểm tra tích hợp |

## 18. Checklist thực hành

1. **Chỉ rõ SUT:** service quyết định **có gửi**, **gửi kênh nào** và **nội dung gì**; không mock chính service đó.
2. **Đặt port ở ranh giới ngoài:** `EmailGateway`, `SmsGateway` hoặc `NotificationPort`; tiêm qua constructor để dễ kiểm thử.
3. **Xác định consent và validation:** input sai hoặc chưa được phép thì từ chối **trước gateway**.
4. **Stub tối thiểu:** chỉ stub gateway được chọn và nhánh response đang test; tránh setup chung thừa.
5. **Assert kết quả nghiệp vụ:** receipt, lỗi hoặc trạng thái trả về, không chỉ verify một lời gọi.
6. **Capture thông điệp khi cần:** địa chỉ nhận, subject, body, kênh, mã đơn; tránh khóa metadata biến thiên không liên quan.
7. **Verify phủ định đúng phạm vi:** `verifyNoInteractions(otherGateway)` khi cấm mọi tương tác, hoặc `never().method(...)` nếu chỉ cấm một thao tác.
8. **Không suy đoán delivery:** accepted/queued là trạng thái khác với delivered/read.
9. **Xử lý lỗi và retry có chính sách:** timeout có thể không rõ kết quả; idempotency phải dựa trên hợp đồng provider/hệ thống.
10. **Giữ scope async có kiểm soát:** dùng future/callback, không phụ thuộc `sleep`.
11. **Không gửi dữ liệu thật từ unit test:** dùng địa chỉ giả, không tiết lộ token, không gọi SDK thật qua spy.
12. **Phân tầng kiểm thử:** unit test service, unit/contract test adapter, integration/sandbox riêng nếu cần.
13. **Tránh verify quá mức:** kiểm tra đủ hành vi quan sát được, không áp đặt mọi helper, thứ tự hoặc số lần gọi ngoài hợp đồng.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Khi muốn kiểm tra service gửi email xác nhận đơn đúng nội dung, nên mock `PaidOrderNotifier` hay `EmailGateway`?

**Trả lời:** Mock `EmailGateway` và tạo `PaidOrderNotifier` thật. Nhờ đó test kiểm tra logic tạo payload và chọn kênh của service.

**Câu 2.** Nhánh SMS chưa có consent nên viết stub `texts.send(...)` trả thành công không?

**Trả lời:** Không. Gateway phải **không được gọi**. Hãy assert `NotificationNotAllowedException` và `verifyNoInteractions(emails, texts)`.

**Câu 3.** Tại sao `verify(emails).send(any())` thường chưa đủ?

**Trả lời:** Nó chứng minh có lời gọi email nhưng không bắt được sai địa chỉ nhận hoặc nội dung. Dùng captor hoặc matcher theo trường nghiệp vụ.

**Câu 4.** `ProviderReceipt(true, "MAIL-42")` có chứng minh email đã xuất hiện trong inbox không?

**Trả lời:** Không. Nó chỉ đại diện phản hồi được adapter/provider chấp nhận theo hợp đồng minh họa; delivery, bounce và trạng thái nhận cần cơ chế kiểm tra khác.

**Câu 5.** Tại sao timeout không đồng nghĩa với “provider chắc chắn chưa gửi”?

**Trả lời:** Request có thể đã được xử lý nhưng response bị mất. Retry không có idempotency/dedup có thể tạo thông báo trùng.

**Câu 6.** Với method `void sendText(...)`, vì sao dùng `doThrow` thay cho `when(...).thenThrow(...)`?

**Trả lời:** `void` không có giá trị trả về để truyền vào `when`. `doThrow(...).when(mock).sendText(...)` mô phỏng lỗi phù hợp.

**Câu 7.** `verify(gateway).submit(payload)` trên cổng bất đồng bộ có chứng minh đã hoàn thành delivery không?

**Trả lời:** Không. Nó chỉ xác nhận invocation; cần quan sát completion từ future/callback và có thể cần trạng thái ngoài provider để biết delivery thật.

**Câu 8.** Khi thay nhà cung cấp SMS, những unit test của `PaidOrderNotifier` có bắt buộc sửa toàn bộ không?

**Trả lời:** Không nên. Nếu port `SmsGateway` và hợp đồng nghiệp vụ giữ nguyên, unit test service vẫn dùng mock cũ; chỉ adapter và contract test tương ứng với provider mới cần thay.

**Ghi nhớ:** Mock email/SMS **ở ranh giới phụ thuộc ngoài**, không mock logic nghiệp vụ đang kiểm thử. Stub phản hồi và lỗi để kiểm soát kịch bản, dùng `ArgumentCaptor`/`argThat` kiểm tra dữ liệu gửi đi, dùng `verifyNoInteractions` để chứng minh không gửi khi input hoặc consent không hợp lệ. Phân biệt **lời gọi**, **provider chấp nhận** và **thông báo được giao thành công**; đặt retry/idempotency trong một chính sách riêng. Cách kiểm thử này giúp phát hiện lỗi nghiệp vụ quan trọng mà không gọi mạng thật và không khiến test dễ vỡ khi refactor.
