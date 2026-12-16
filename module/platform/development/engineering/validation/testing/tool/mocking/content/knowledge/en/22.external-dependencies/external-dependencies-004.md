# Mocking Email, SMS, and Notification Services

Applications frequently send order confirmation emails, SMS messages with verification codes, payment notifications, or customer care messages. These are **external dependencies**: real delivery can cost money, be slow, face rate limits, require credentials, annoy recipients, and make unit tests depend on the network. Therefore, when testing **the logic for selecting channels, content, and permission to send**, we should not call real email/SMS providers.

Mockito lets you replace communication ports with **test doubles**. The test runs the real service while stubbing gateway responses and verifying necessary calls: sent to the right recipient, over the right channel, with the right business content, and not sent when conditions are unmet. A passing test with a mock **does not prove that an email or SMS was successfully received by the carrier or recipient**; it only proves the behavior of the code under test up to the replaced boundary.

This lesson belongs to the **External Dependencies** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. We will practice Java 17, JUnit 5, Mockito `when/thenReturn`, `thenThrow`, `verify`, argument matchers, and `ArgumentCaptor`; distinguish mocks, stubs, fakes, and spies; and handle email/SMS channels, SMS consent, gateway errors, asynchronous responses, and controlled retries. The focus is on **testing the observable contract without coupling to provider details**.

## 1. Identify the Boundary to Mock

Separate three responsibilities:

1. **Business rules:** which kind of notification is sent, to whom, whether consent is required, email or SMS channel?
2. **Payload creation:** email subject, SMS text, order ID, destination address, and required metadata.
3. **Transport:** calling an SMTP/HTTP API, handling error codes, timeouts, tokens, rate limits, or provider webhooks.

In service unit tests, the first two groups should **run for real**; the third group is usually replaced with a mock. This keeps tests meaningful: if you also mock the service building the notification, you only test stubs declared by the test itself.

```mermaid
flowchart LR
    A["PaidOrderNotifier (real SUT)"] --> B{"Which channel?"}
    B -->|EMAIL| C["EmailGateway (mock)"]
    B -->|SMS + consent| D["SmsGateway (mock)"]
    B -->|Invalid input / no consent| E["Reject, do not call gateway"]
    C -.-> F["Real SMTP / email API: DO NOT run in unit tests"]
    D -.-> G["Real SMS API: DO NOT run in unit tests"]
```

**The isolation boundary** is an application-owned interface, such as `EmailGateway` and `SmsGateway`. The production adapter may invoke an email library, HTTP client, or provider SDK. Unit tests do not need to know endpoint names, SDK structures, or how API keys are stored.

| Test Type | Sends Real Notification? | What It Can Prove |
| --- | --- | --- |
| Unit test with Mockito | No | The service calls the right port with the right data under the right conditions and handles responses/errors |
| Adapter test with HTTP stub or fake server | Does not send to real users | The adapter builds suitable HTTP/SMTP requests per the provider API |
| Contract/integration test with an authorized sandbox | Per sandbox; avoid real accounts if unnecessary | Protocol compatibility, authentication, and response mapping in a test environment |
| End-to-end test against a real receiving system | May produce real side effects | Real-world flow at a controlled level, including queue/provider/webhook/destination |

**Do not use Mockito unit tests as the sole evidence for deliverability, spam filtering, networking, DNS, valid phone numbers, or real receiving systems.**

## 2. Designing SDK-Independent Email and SMS Ports

Suppose the business requirement is to send a **paid order** notification via exactly **one channel**. The input contains channel type, email, phone number, and an SMS opt-in flag. Fields irrelevant to the chosen channel may be `null`.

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

In this model:

- `PaidOrderNotice` is the **business input**, not a provider SDK object.
- `EmailPayload` and `SmsPayload` are DTOs passed out to the ports.
- `ProviderReceipt.accepted()` only says the provider **accepted the request at the API level** according to the adapter's assumption; it does **not** confirm the user received, opened the email, or read the SMS.
- `providerMessageId` may be needed for later status lookup; in unit tests we can stub a deterministic ID.
- `EmailGateway`/`SmsGateway` are **ports**, keeping the application from depending directly on a provider's HTTP/SMTP classes.

This is illustrative; in a real application, you may need finer-grained statuses (accepted, rejected, queued, delivered, failed), template versions, tenant, locale, or correlation IDs. Avoid cramming all metadata into `equals()` and forcing business tests to compare whole objects.

## 3. Real Service: Validation and Consent Before the Gateway

We implement `PaidOrderNotifier`. Rules:

1. `orderId` must have a value; `channel` must not be `null`.
2. The EMAIL channel requires a non-blank email address.
3. The SMS channel may only be used when `smsOptIn == true`; the phone number must follow basic E.164 shape.
4. When a rule fails, throw an error **before calling any gateway**.
5. When valid, send only through **the gateway of the chosen channel**; do not automatically resend through the other channel.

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

**Intentional limitation of the example:** checking `matches("\\+[1-9][0-9]{1,14}")` only checks the **basic shape** of an E.164-like string (a `+` sign and digits). It does not verify that the number is real, allocated, SMS-capable, or belongs to the right country. Email here is likewise only checked for non-blankness and **must not be treated as a production email validator**. A real application should place address normalization/validation into an appropriate class or library and test it separately.

The `smsOptIn` flag only illustrates a consent input. In a real system, consent must come from a trusted source of record, with appropriate purpose scope, timestamp, and revocation mechanisms; **do not treat a boolean sent by an untrusted client as sufficient legal proof to send SMS**.

Important for unit tests: `notifyPaid(...)` is the real method of the **SUT**. We mock **the two dependencies**, not this service or its internal validation branch.

## 4. Testing Email Delivery: Stub the Gateway, Capture the Payload

Create two mocks with `MockitoExtension`, invoke the real notifier, and verify the email gateway received the right address and content. SMS must not be called at all.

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

Why is this test valuable?

- `when(...).thenReturn(...)` **stubs the provider response** without sending a real email.
- `verify(emails).send(emailCaptor.capture())` confirms one call and captures the actual payload created by the service.
- Assertions on `to`, `subject`, and `body` verify the business fields that must be correct.
- `verifyNoInteractions(texts)` protects the rule **choosing EMAIL must not call SMS**.
- `accepted == true` comes from the fake response; it does not prove real-world deliverability.

In this test `any(EmailPayload.class)` is used **to stub the input**, while the captor inspects the outgoing data after the SUT runs. Avoid stubbing with `any()` and omitting recipient assertions: if the service sends to the wrong address, an overly weak test would still pass.

### Should You Verify Every Method on the Mock?

No. Interacting with `EmailGateway.send(...)` is the important contract. If the service is refactored to add unrelated internal logging, the test should not fail. `verifyNoMoreInteractions(emails)` is only useful if **no other email interaction** is a business constraint; do not add it by default.

## 5. Testing SMS Delivery: Right Number, Right Content, with Consent

When the channel is SMS and valid consent is present, the service must call `SmsGateway` and must not call `EmailGateway`.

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

**Note:** phone numbers and email addresses in this lesson are example data only; never use real user addresses in unit tests. Especially never send OTPs, payment details, or personal data externally just to "test for real."

On the SMS branch, channel selection does not rely on a provider implementation name or Spring bean name: it relies on `DeliveryChannel.SMS`, a business concept. That keeps the test resilient if the SMS provider changes or the adapter is replaced.

## 6. Invalid Input and Missing Consent: Do Not Call Any Gateway

Rules known from the request must be enforced **before I/O**. This is where `verifyNoInteractions(emails, texts)` fits well.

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

For the **missing SMS consent** condition, a dedicated test expresses the exact domain exception:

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

Do not declare `when(texts.send(...)).thenReturn(...)` in these tests: the service must not call the gateway. Pre-stubbing an unused response can trigger `UnnecessaryStubbingException` under `Strictness.STRICT_STUBS`. Keep setup minimal and **stub only the dependencies actually needed in each scenario**.

### `never()` vs. `verifyNoInteractions(...)`

`verify(texts, never()).send(any(SmsPayload.class))` forbids only `send(...)` calls with matching arguments; another method on `texts` could still be called. `verifyNoInteractions(texts)` forbids **all interactions** with that mock. When the rule is "must not touch the provider," the second form is clearer and avoids `null` matcher traps.

If a service must query a `ConsentPort` to determine SMS permission, that port **is allowed to be called**; when permission is absent, forbid only the sending ports. Do not use `verifyNoInteractions(consent, texts)` for a scenario that must look up consent externally.

## 7. Simulating Gateway Rejection: "Accepted" Is Not "Delivered"

Not every gateway call is accepted. A provider can return a rejection right at the API level. In the illustrative contract, the service **forwards the receipt** to the caller; it does not automatically switch to another channel.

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

In this test, `accepted=false` is the status **returned by the adapter**. Depending on the product contract, the service may need to turn it into a business error, persist the result for follow-up, or request human review. Do not assume that provider rejection means the recipient address does not exist.

Even `accepted=true` may only mean **queued/accepted by API**. Successful delivery over email/SMS can depend on workers, external infrastructure, device reachability, or later webhooks. Unit tests cannot verify what they intentionally mocked away.

**Do not automatically fall back EMAIL → SMS when email fails** if the user has not opted into SMS or the scenario forbids contacting via a second channel. Any fallback policy must be an explicit business requirement with corresponding consent tests.

## 8. Simulating Provider Timeouts and Exceptions

To test the failure branch, `thenThrow(...)` is used for a mock method that returns a value:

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

The test protects the current policy: **when the email gateway throws an error, the service must not arbitrarily send an SMS**. If the product specifies retries or writing to an outbox, extend the implementation and add dedicated tests for that behavior. Do not use `lenient()` or an "always succeeds" stub to hide important failure branches.

### Do Not Lump All Provider Errors into One Category

| Provider Condition | Example | Response to Decide per Contract |
| --- | --- | --- |
| Explicit rejection | Invalid address, missing send permission | Usually do not retry verbatim indefinitely |
| Auth/config error | Invalid API key, unverified sender | Report configuration error; do not retry blindly |
| Rate limit | Exceeded short-term quota | Can back off and respect provider hints |
| Transient failure | HTTP 503 or service unavailable | Can do bounded retries if the system prevents duplicates |
| Timeout with unknown outcome | Request may have been received, but response was lost | **Do not** assume the provider did not send; need idempotency/state |
| API accepted, delivery later fails | Webhook reports bounced/undelivered | Handle post-acceptance lifecycle; do not treat as a synchronous send failure |

Terms like HTTP 429/503 are protocol examples; specific retry policies depend on the provider's API, idempotency mechanisms, and business requirements.

## 9. `void` Methods: Default Mocks Perform No Side Effects

Some messaging SDKs have `void send(...)` methods returning no receipt. On a **regular mock**, an unstubbed `void` method does nothing by default while Mockito still records the call.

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

`eq(...)` is used because `body.capture()` is a matcher; if one parameter of an invocation uses a matcher, **all other parameters must also use matchers**. Writing `verify(client).sendText("+84901234567", body.capture())` can raise `InvalidUseOfMatchersException`.

### Throwing Errors from `void` Methods with `doThrow`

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

You cannot use `when(client.sendText(...))` with a `void` method because Java has no return expression to pass to `when`. On a normal mock, `doNothing()` is usually unnecessary; on a **spy of a real client**, `doNothing().when(spy).sendText(...)` can block the real call, but it is easy to miss another method that accesses the network. Safer practice is to mock the external port rather than spying on a real transport.

## 10. Choosing `eq`, `argThat`, or `ArgumentCaptor` for Payloads

Each approach below has its place:

| Goal | Expression | Trade-off |
| --- | --- | --- |
| Need exact match on the entire immutable DTO | `verify(emails).send(eq(expected))` | Concise, though `equals()` checks every field of the record |
| Need only a short condition | `verify(emails).send(argThat(p -> ...))` | Compact predicate; failures can make it harder to see which field differed |
| Want to inspect multiple fields individually | `ArgumentCaptor<EmailPayload>` + JUnit assertions | More lines, but failures clearly pinpoint the field |
| Do not care about payload during stubbing | `when(emails.send(any(EmailPayload.class)))` | Avoids overly tight stubbing; assert the payload in a separate step |
| Only need zero side effects | `verifyNoInteractions(emails, texts)` | No captor or matcher needed |

Example using `argThat` for two important fields:

```java
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.Mockito.verify;

verify(emails).send(argThat((EmailPayload payload) ->
    payload != null
        && "buyer@example.test".equals(payload.to())
        && payload.body().contains("O-42")
));
```

This is an **alternative** to verification via captor in the same scenario where the SUT ran, not a step that must run alongside it. If the test needs to prove the email **contains the full, exact** confirmation message, merely calling `contains("O-42")` can be too weak; assert the exact content or use a separately tested formatter.

When a DTO gains dynamically generated timestamps, correlation IDs, or template metadata, avoid comparing the whole DTO if those fields **are not part of the test's contract**. However, if a correlation ID must be present for tracing or template version has business impact, assert the corresponding condition intentionally.

## 11. Do Not Confuse "Gateway Was Called" with "Notification Completed"

Many notification services do not deliver synchronously. An API may write to a queue or return a `CompletionStage`, while delivery to the user completes later.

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

JUnit test controlling completion **without sleep**:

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

`verify(gateway).submit(payload)` proves the **invocation** happened; `assertFalse(...isDone())` proves the task was **not yet complete** at that moment; `pending.complete(...)` lets the test complete the task deterministically. `accepted=true` still reflects only the mock's receipt, not that the message landed in an inbox.

To simulate an asynchronous failure, use `pending.completeExceptionally(...)` then `assertThrows(CompletionException.class, () -> stage.toCompletableFuture().join())` and inspect the cause. Avoid `Thread.sleep(...)` to wait on workers with nondeterministic schedules.

**Note:** Some implementations may wrap or transform futures; inspect state through the returned `CompletionStage` rather than assuming it is always the exact same instance provided by the gateway.

## 12. Retries and Idempotency: Do Not Create Duplicate Messages When a Response Is Lost

A notification gateway can time out **after already receiving the request**. If the service resends immediately without idempotency, the recipient may get two SMS or two emails. Therefore, retry tests must express both the **attempt count** and a **stable idempotency key**—not just "the second attempt returns success."

Illustrating an idempotency-aware port:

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
            // Retry only error types defined by policy as retryable.
            return gateway.send(payload, idempotencyKey);
        }
    }
}
```

Testing the attempts and the shared key:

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

This example only illustrates a policy of **retrying once with the same idempotency key**. It **does not guarantee** that the provider implements "send multiple requests yet create only one notification." That must be backed by the gateway's real idempotency contract or deduplication in your own system. Not all SMS providers offer the same semantics.

In practice, you also need to control:

- Retry only transient failures allowed by policy; never retry permanent failures or missing consent.
- Cap attempt counts, apply backoff, and avoid tight retry loops that overload the provider.
- Ensure keys are stable **across attempts of the same notification** without accidentally reusing a key across two different notifications.
- Track uncertain state on timeouts; consider outbox, queues, reconciliation, or webhooks when high reliability is required.
- Do not use `verify(times(2))` in every test: verify attempt counts only when the **retry policy** itself is the contract for that scenario.

## 13. Fallback Between Email and SMS Needs Its Own Rule

Having both `EmailGateway` and `SmsGateway` **does not mean** an email failure should automatically send an SMS. In messaging systems, switching channels can change cost, permitted content, consent rules, and user experience.

Suppose the product policy is:

- Choose EMAIL → call only email; errors are reported for the application to handle later.
- Choose SMS → call only SMS if consent is present.
- **No automatic fallback** inside `PaidOrderNotifier`.

The tests in Sections 4, 5, 7, and 8 verify this exact policy using `verifyNoInteractions` on the other gateway.

If the product later introduces an approved fallback, separate out the policy:

1. Define which failures trigger fallback.
2. Determine whether the target channel is permitted to contact the user.
3. Determine whether the initial send may have succeeded with a lost response.
4. Define when creating a second notification is valid, and how to prevent duplicates.
5. Write dedicated tests: permitted fallback, missing consent, uncertain error, and fallback also failing.

Do not loosen matchers to `any()` or add `verify(sms)` into an email test just to fit a new implementation; update the **business contract** first, then update the tests.

## 14. When to Mock, Stub, Fake, or Spy?

| Test Double | Role in Notifications | Appropriate When |
| --- | --- | --- |
| **Mock** `EmailGateway` | Records `send(...)`, allows verifying or capturing payloads | Service unit tests need certainty about proper sending/not sending |
| **Stub** email/SMS responses | `thenReturn(ProviderReceipt)`, `thenThrow(...)` | Want to control accepted/rejected/failure branches |
| **Fake** in-memory outbox | Stores notifications in a fake list with defined behavior | Multi-step workflows needing to observe queue/outbox state |
| **Spy** on a pure formatter | Runs real logic and overrides one method intentionally | Rarely needed; avoid spying on a client holding network connections |
| **Dummy** | Parameter passed only to satisfy a signature and never used | No need to build a complex mock |

Example of a simple fake for a message outbox:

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

This fake has simple real state and logic. It can be helpful when testing a workflow that records multiple notifications and you want to inspect the aggregated output. However, `InMemoryOutbox` **is not an accurate simulation** of production outbox transactions, retries, locks, concurrency, or delivery. If real infrastructure behavior is needed, add dedicated integration tests.

### Do Not Spy on a Real Mail/SMS SDK

`spy(realSmtpClient)` or `spy(realSmsClient)` can easily cause side effects: any unstubbed method might connect to the network or send a message. `doReturn(...).when(spy)` avoids running the **stubbed method** during setup, but **does not block other real methods**. For external ports, a pure Mockito mock or a dedicated fake HTTP server is usually safer.

## 15. Testing Adapters at the Appropriate Layer

Ports keep service unit tests independent of SDKs, yet the production adapter still needs tests for translating DTOs into provider calls. Example structure:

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

Adapter unit test:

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

This test proves **mapping inside the adapter**, not networking. A next step can use a fake HTTP server or sandbox to verify serialization, headers, and auth without sending real messages. Do not call production providers in daily test runs, and never commit real tokens or passwords into fixtures.

**Do not repeat all service tests at the adapter layer:** service tests protect business routing and payloads; adapter tests protect SDK mapping and response/error handling. Splitting responsibilities this way lets you swap providers while changing few business tests.

## 16. Test Matrix for Email and SMS Notifications

| Scenario | Stub Needed | Result to Assert | Important Interaction |
| --- | --- | --- | --- |
| Valid EMAIL | Email returns accepted | Receipt and email fields | Email called once, SMS not called |
| Valid SMS, opted in | SMS returns accepted | Receipt, phone number, and SMS text | SMS called, email not called |
| `null` request | None | `IllegalArgumentException` | Neither called |
| Blank `orderId` | None | `IllegalArgumentException` | Neither called |
| Missing channel | None | `IllegalArgumentException` | Neither called |
| Email missing address | None | `IllegalArgumentException` | Neither called |
| SMS missing consent | None | `NotificationNotAllowedException` | Neither called |
| SMS invalid basic format | None | `IllegalArgumentException` | Neither called |
| Provider rejects | Gateway returns `accepted=false` | Rejection response per contract | No unauthorized fallback |
| Gateway exception/timeout | `thenThrow` | Appropriate exception or error state | Do not send via the other channel without authorization |
| API returns pending future | Stub incomplete future | Invocation happened, completion has not | Consider complete only after signal |
| Transient retry with key | Stub throw then return | Success after allowed attempt | Attempt count and same key |
| Adapter maps payload | Stub provider client | ID/receipt mapped properly | Provider client receives exact parameters |

You do not necessarily need a separate test method for every row if multiple cases fit cleanly in a `@ParameterizedTest` while staying readable. Still, **every important rule needs evidence**: assertions on the return value or exception, plus verification when proving side effects **did or did not occur**.

## 17. Common Mistakes That Make Tests Wrong or Brittle

| Mistake | Consequence | Appropriate Practice |
| --- | --- | --- |
| Mocking `PaidOrderNotifier` itself and writing `when(notifier.notifyPaid(...))` | Only tests the stub; channel selection logic never runs | Create real SUT, mock Email/SMS ports |
| Putting real endpoints/API keys in tests | Risk of unintended real messages, leaked credentials | Use mocks, sandbox, or a fake server |
| Stubbing all gateways in `@BeforeEach` | Unused stubs; `STRICT_STUBS` reports unnecessary stubbing | Stub inside the exact test that calls it |
| `verify(email).send(any())` without checking recipient | Could send to wrong person while test passes | Captor or `argThat` on important fields |
| Comparing full DTO containing random trace/timestamps | Tests break over metadata outside the contract | Assert only the necessary business fields |
| Having EMAIL branch also call SMS "just to be safe" | Duplicate messages, consent/channel violation | `verifyNoInteractions(texts)` unless valid fallback exists |
| Only `assertThrows` on invalid input | Service might have sent before throwing | Add `verifyNoInteractions` on external ports |
| Treating `accepted=true` as delivered | Claims beyond what provider returned | Distinguish accepted, queued, delivered, failed |
| Immediately retrying timeout with a new ID | Risk of duplicate delivery | Stable key + idempotency/dedup support |
| `verifyNoMoreInteractions` in every test | Locks down internal details unnecessarily | Verify only the contract; limit over-verification |
| Spying on a real HTTP/SMTP client | Unstubbed methods can hit the network | Mock the port or use a fake transport |
| Using `Thread.sleep` to wait for async delivery | Slow and flaky tests | Control `CompletableFuture`/callbacks directly |
| Asserting verbatim `toString()` of payload/SDK | Depends on debug formatting | Assert fields or contracted formats |
| Treating the example E.164 regex as real number validation | Misses nonexistent or unallocated numbers | Validate/normalize at the proper layer and test integration |

## 18. Practical Checklist

1. **Identify the SUT clearly:** the service decides **whether to send**, **which channel**, and **what content**; do not mock that service itself.
2. **Place ports at external boundaries:** `EmailGateway`, `SmsGateway`, or `NotificationPort`; inject via constructor for testability.
3. **Enforce consent and validation:** invalid or unauthorized input must be rejected **before the gateway**.
4. **Minimal stubbing:** stub only the chosen gateway and response branch under test; avoid redundant shared setup.
5. **Assert business outcomes:** receipt, error, or returned state, not just verifying a call.
6. **Capture messages when needed:** recipient, subject, body, channel, order ID; avoid locking unrelated varying metadata.
7. **Scope negative verification properly:** `verifyNoInteractions(otherGateway)` when all interactions are forbidden, or `never().method(...)` if only one operation is forbidden.
8. **Do not assume delivery:** accepted/queued are different states from delivered/read.
9. **Handle errors and retries by policy:** timeouts can have unknown outcomes; idempotency must rest on provider/system contracts.
10. **Keep async scope controlled:** use futures/callbacks, do not rely on `sleep`.
11. **Do not send real data from unit tests:** use fake addresses, never expose tokens, never call real SDKs via spies.
12. **Layer your tests:** service unit tests, adapter unit/contract tests, and separate integration/sandbox tests when needed.
13. **Avoid over-verification:** verify sufficient observable behavior without enforcing every helper, order, or call count outside the contract.

## 19. Self-Check Questions

**Question 1.** When testing that a service sends an order confirmation email with the right content, should you mock `PaidOrderNotifier` or `EmailGateway`?

**Answer:** Mock `EmailGateway` and instantiate the real `PaidOrderNotifier`. That way the test exercises the service's payload-building and channel-selection logic.

**Question 2.** On the SMS branch without consent, should you stub `texts.send(...)` to return success?

**Answer:** No. The gateway must **not be called**. Assert `NotificationNotAllowedException` and `verifyNoInteractions(emails, texts)`.

**Question 3.** Why is `verify(emails).send(any())` usually insufficient?

**Answer:** It proves an email call happened, but fails to catch wrong recipient addresses or content. Use a captor or matcher on business fields.

**Question 4.** Does `ProviderReceipt(true, "MAIL-42")` prove the email appeared in the inbox?

**Answer:** No. It only represents a response accepted by the adapter/provider in the illustrative contract; delivery, bounces, and receipt status need other verification mechanisms.

**Question 5.** Why does a timeout not mean "the provider definitely did not send"?

**Answer:** The request may have been processed while the response was lost. Retrying without idempotency/dedup can produce duplicate notifications.

**Question 6.** For `void sendText(...)`, why use `doThrow` instead of `when(...).thenThrow(...)`?

**Answer:** `void` has no return value to pass to `when`. `doThrow(...).when(mock).sendText(...)` simulates the error appropriately.

**Question 7.** Does `verify(gateway).submit(payload)` on an asynchronous port prove delivery completed?

**Answer:** No. It only confirms invocation; you must observe completion on the future/callback and may need external provider status to know real delivery.

**Question 8.** When switching SMS providers, must all unit tests of `PaidOrderNotifier` be rewritten?

**Answer:** They should not need to be. If the `SmsGateway` port and business contract remain intact, service unit tests keep using the old mock; only the adapter and contract tests for the new provider need updating.

**Remember:** Mock email/SMS **at the external dependency boundary**, never the business logic under test. Stub responses and errors to control scenarios, use `ArgumentCaptor`/`argThat` to inspect outgoing data, and use `verifyNoInteractions` to prove nothing is sent when input or consent is invalid. Distinguish **invocation**, **provider acceptance**, and **successful delivery**; place retry/idempotency inside an explicit policy. This testing approach catches critical business bugs without hitting a real network and without making tests brittle under refactoring.
