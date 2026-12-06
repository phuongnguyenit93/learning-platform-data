# Testing Message Codes Instead of Depending on a Single Translation

In the **Messages and Internationalization** chapter, this lesson explains how to test messages in a Spring Web Flow using stable message codes rather than asserting exact translated sentences. With the **SPRING_WEB_FLOW** module, states, events, transitions, and subflows orchestrate multi-step journeys; form binding and validation produce messages attached to data fields or business outcomes. When an application supports multiple languages, displayed wording varies by locale, yet message codes describing error semantics must remain stable so tests are not tightly coupled to a single translation.

A test asserting only the literal string "Invalid postal code" breaks easily when copywriters adjust phrasing, change capitalization, or refine the English translation. What must be verified is that the validator emits the right error code, attaches it to the right field, sets the right severity, and can be resolved in the active locale.

## Message Codes and Translated Text Are Two Different Layers

A message typically has two parts:

- **Message code:** a stable identifier for a meaning, such as `SHIPPING_POSTAL_CODE_INVALID`.
- **Localized message:** text shown to users by language and region, such as the Vietnamese or English version.

The message code is a contract among business logic, validation, resource bundles, and tests. Translated wording is presentation content that can be edited without altering logic.

| Layer | Example | Should it change when editing translations? |
|---|---|---|
| Message code | `SHIPPING_POSTAL_CODE_INVALID` | No |
| Field source | `postalCode` | No, unless the model field intentionally changes |
| Arguments | minimum length, service type name | Only when the argument contract changes |
| Severity | `error`, `warning`, `info` | Only when handling semantics change |
| Vietnamese translation | "Mã bưu chính không hợp lệ" | Yes |
| English translation | "The postal code is invalid" | Yes |

For example, the same `SHIPPING_POSTAL_CODE_INVALID` code can resolve to a Vietnamese or English sentence. If a test asserts a single literal sentence, it tests editorial wording decisions rather than the flow's contract.

~~~mermaid
flowchart TD
    A["User submits form"] --> B["Flow receives event"]
    B --> C["Validator checks data"]
    C --> D["Create message code + source + arguments + severity"]
    D --> E["MessageContext"]
    E --> F["MessageSource and active locale"]
    F --> G["Resolved translated sentence"]
    G --> H["View displays error"]
    I["Unit test"] --> J["Asserts message code and source"]
    K["Integration test"] --> L["Asserts message resolves and renders"]
~~~

Tests should verify the exact layer responsible for each concern. Validators are responsible for picking the error code and target field; `MessageSource` is responsible for resolving the code by locale; views are responsible for rendering the message. Separating these contracts makes failures faster to diagnose.

## Designing Stable Message Codes

A good message code describes business or error meaning, not translated wording or UI layout position. You can follow a hierarchical convention by domain, object, and scenario.

Examples:

| Message code | Meaning |
|---|---|
| `BOOKING_RECIPIENT_REQUIRED` | Missing recipient name |
| `SHIPPING_POSTAL_CODE_INVALID` | Invalid postal code |
| `SHIPPING_ADDRESS_UNSUPPORTED` | Address is outside the service area |
| `PAYMENT_METHOD_EXPIRED` | Payment method has expired |
| `CHECKOUT_ORDER_UNAVAILABLE` | Order is no longer available |

Key principles:

1. Use one code for one stable meaning. If the same error occurs across multiple view-states, reuse that code.
2. Never put translated wording into the code, such as `MESSAGE_MA_BUU_CHINH_KHONG_HOP_LE`.
3. Never tie codes to screen or button names, such as `REVIEW_PAGE_ERROR`.
4. Use separate codes when two situations require different handling, even if their wording happens to look similar.
5. Keep code casing and separator conventions consistent.
6. If you rename a code already used in resource bundles or tests, update all references together as an intentional contract change.

You do not need a separate code for every wording tweak. If two messages carry the same meaning and handling, one code with arguments may suffice. If users need different actions or different severity levels, use distinct codes.

## Setting Messages in Spring Web Flow

Spring Web Flow provides `MessageContext` so actions and validators can add messages during flow execution. Messages can carry source, severity, code, and arguments. Views can display global messages or messages attached to a specific form field.

Example validator adding an error for the `postalCode` field:

~~~java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;

public class ShippingValidator {

    public void validatePostalCode(
            String postalCode,
            MessageContext messageContext) {

        if (postalCode == null || !postalCode.matches("[0-9]{5,6}")) {
            messageContext.addMessage(
                new MessageBuilder()
                    .error()
                    .source("postalCode")
                    .code("SHIPPING_POSTAL_CODE_INVALID")
                    .defaultText("Invalid postal code")
                    .build()
            );
        }
    }
}
~~~

In this example, `source` is `postalCode` so the view can bind the error to the matching control. `code` is the identifier the resource bundle uses to look up the translation. `defaultText` supplies fallback content if the code is missing from the configured `MessageSource`. Translations should never be used as identifiers in tests.

A flow calls the validator during a transition:

~~~xml
<view-state id="shipping"
            view="checkout/shipping"
            model="checkout">
    <binder>
        <binding property="postalCode" required="true" />
        <binding property="recipient" required="true" />
    </binder>

    <transition on="continue" to="review">
        <evaluate expression="shippingValidator.validatePostalCode(checkout.postalCode, messageContext)" />
    </transition>
</view-state>
~~~

This example illustrates attaching errors to `MessageContext`. In a real flow, the validator must coordinate valid and invalid outcomes so the flow transitions to `review` only when no blocking errors remain. You can use a validator integrated with Spring Binding or inspect `MessageContext` in an action to keep the user on the current `view-state`. Do not assume merely calling a message-adding method automatically blocks every transition; state-transition conditions must be explicitly designed.

## Resource Bundles for Multiple Locales

Message codes resolve through Spring's `MessageSource`. Applications normally maintain a default bundle plus per-locale bundles. Example:

~~~properties
# messages.properties
SHIPPING_POSTAL_CODE_INVALID=The postal code is invalid.
BOOKING_RECIPIENT_REQUIRED=Recipient name is required.
SHIPPING_ADDRESS_UNSUPPORTED=The address is outside the service area.
~~~

~~~properties
# messages_vi.properties
SHIPPING_POSTAL_CODE_INVALID=Mã bưu chính không hợp lệ.
BOOKING_RECIPIENT_REQUIRED=Vui lòng nhập tên người nhận.
SHIPPING_ADDRESS_UNSUPPORTED=Địa chỉ nằm ngoài khu vực phục vụ.
~~~

A `MessageSource` configuration can use `ResourceBundleMessageSource`:

~~~java
import org.springframework.context.MessageSource;
import org.springframework.context.support.ResourceBundleMessageSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MessageConfiguration {

    @Bean
    public MessageSource messageSource() {
        ResourceBundleMessageSource source =
                new ResourceBundleMessageSource();

        source.setBasename("messages");
        source.setDefaultEncoding("UTF-8");
        source.setFallbackToSystemLocale(false);
        return source;
    }
}
~~~

Bundle naming and locale resolution must align with your Spring MVC configuration. Locale can come from session, cookies, request parameters, or another chosen mechanism. What matters is that the locale used to render views and the locale used to resolve messages stay consistent within the same request.

Whenever you add a new message code, update all supported bundles. If a locale lacks a translation yet, the application needs a defined and tested fallback. Never let an unresolved raw code appear verbatim to users unintentionally.

## Testing Validators by Message Code

At the validator layer, asserting error codes and sources ensures logic emits the right kind of message. There is no need to assert that Vietnamese or English wording matches a hardcoded string.

A test-friendly pattern separates business error detection into a small result carrying `code` and `field`. Example:

~~~java
public record ValidationIssue(
        String code,
        String field) {
}
~~~

The validator returns issues so an adapter pushes them into `MessageContext`:

~~~java
import java.util.ArrayList;
import java.util.List;

public class ShippingRules {

    public List<ValidationIssue> validate(String postalCode) {
        List<ValidationIssue> issues = new ArrayList<>();

        if (postalCode == null || !postalCode.matches("[0-9]{5,6}")) {
            issues.add(new ValidationIssue(
                    "SHIPPING_POSTAL_CODE_INVALID",
                    "postalCode"));
        }

        return issues;
    }
}
~~~

The unit test checks only the validator's contract:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ShippingRulesTest {

    private final ShippingRules rules = new ShippingRules();

    @Test
    void invalidPostalCodeProducesStableIssueCode() {
        var issues = rules.validate("12A");

        assertEquals(1, issues.size());
        assertEquals(
                "SHIPPING_POSTAL_CODE_INVALID",
                issues.get(0).code());
        assertEquals("postalCode", issues.get(0).field());
    }
}
~~~

If your team prefers not creating a separate `ValidationIssue` type, you can use a test double or mock `MessageContext` to capture added `MessageResolver` instances. The exact technique depends on your Spring Binding version and project test APIs. Either way, the goal is confirming the validator selects the right code, source, and arguments without coupling to final wording.

## Testing MessageSource Without Locking onto Literal Wording

A resource bundle test can verify that codes exist across supported locales and resolve to displayable content. The test does not need to hardcode exact translated sentences.

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;

import java.util.List;
import java.util.Locale;

import org.junit.jupiter.api.Test;
import org.springframework.context.MessageSource;
import org.springframework.context.support.ResourceBundleMessageSource;

class MessageBundleTest {

    private MessageSource messageSource() {
        ResourceBundleMessageSource source =
                new ResourceBundleMessageSource();
        source.setBasename("messages");
        source.setDefaultEncoding("UTF-8");
        source.setFallbackToSystemLocale(false);
        return source;
    }

    @Test
    void postalCodeMessageExistsForSupportedLocales() {
        MessageSource source = messageSource();
        String code = "SHIPPING_POSTAL_CODE_INVALID";

        List<Locale> locales = List.of(
                Locale.ENGLISH,
                Locale.forLanguageTag("vi"));

        for (Locale locale : locales) {
            String text = source.getMessage(code, null, locale);

            assertFalse(text.isBlank());
            assertNotEquals(code, text);
        }
    }
}
~~~

This test confirms every locale resolves the code to non-blank text and does not echo back the raw code itself. When an editor updates "Invalid postal code" to "Please verify your postal code", the test continues passing because the message code contract did not change.

For parameterized messages, tests should confirm the code resolves and placeholders were replaced with arguments. For instance, bundles might contain:

~~~properties
SHIPPING_MINIMUM_DAYS=Delivery takes at least {0} business days.
~~~

~~~properties
# messages_vi.properties
SHIPPING_MINIMUM_DAYS=Thời gian giao hàng tối thiểu là {0} ngày làm việc.
~~~

Tests can pass a day count and assert no unresolved placeholder remains. If number or date formatting varies by locale, assert formatting rules rather than comparing entire literal sentences.

## Testing Views and Flows at the Integration Level

Validator unit tests alone cannot prove messages reach the right view. An integration test should walk the real path:

1. Start the flow and open the `view-state` containing the form.
2. Submit invalid data with the continue event.
3. Assert the flow remains on the `view-state` requiring correction.
4. Assert the message is attached to the corresponding field source.
5. Assert the view renders an error element for that field.
6. Re-run the same scenario under another locale.
7. Assert error code, source, and flow behavior remain identical across locales.

In UI tests, assert that the error element exists, has non-empty content, and is associated with the right field. Avoid asserting full literal copy when the test's goal is flow behavior. Editorial copy tests can still exist separately, managed as locale-specific content checks rather than mixed into every business test.

Example test matrix:

| Scenario | Locale | What to verify |
|---|---|---|
| Malformed postal code | `vi` | Flow stays on `shipping`; error attached to `postalCode` |
| Malformed postal code | `en` | Same code and source; flow stays on `shipping` |
| Missing recipient name | `vi` | Code `BOOKING_RECIPIENT_REQUIRED` emitted |
| Address outside service area | `en` | Code `SHIPPING_ADDRESS_UNSUPPORTED` emitted and transition does not advance |
| Code without dedicated translation | fallback locale | Falls back per configuration; no unexpected raw code exposed |

## What Not to Assert Using Translated Strings

Assertions like this make tests brittle:

~~~java
assertEquals(
    "Invalid postal code",
    response.getContentAsString());
~~~

That assertion can fail whenever the team tweaks punctuation, tone, or translation phrasing. It can also fail when HTML wrapper tags change around the message even though behavior is untouched.

Instead, assert that:

- The validator emits the right message code.
- The message is attached to the right source or field.
- Severity matches the error.
- Arguments are passed accurately and resolved.
- The flow stays in the expected state after validation fails.
- `MessageSource` resolves the code across supported locales.
- The view contains the expected error region with non-empty text.
- Fallbacks for locales missing translations behave as configured.

If product requirements mandate an exact legal or brand phrase, place that assertion in a dedicated content suite for that specific locale. That way, copy editors know they are editing controlled copy while flow tests stay focused on business behavior.

## Managing Message Code Changes

Message codes are part of the system contract. Changing a code can affect validators, bundles, views, operational docs, and tests. When a code must change:

1. Find every emission site and every translation definition across the project.
2. Decide whether this is a pure rename or a change in error semantics.
3. If renaming while keeping the same meaning, update bundles and tests in the same change.
4. If backward compatibility with old snapshots or clients is needed, keep an alias during a transition window.
5. Remove the old code once you confirm zero remaining usages.
6. Run tests across all supported locales.

Never reuse an old code for a new meaning. A test checking only the code would still pass even though the message now means something else if the team changes copy without changing the code. Therefore, codes must retain stable semantics and code names should be checked during code review.

## Troubleshooting Message Failures

| Symptom | Possible cause | How to check |
|---|---|---|
| View displays raw code instead of translation | Key missing in bundle or wrong basename | Check bundle name, key, and locale |
| Vietnamese text renders corrupted characters | Wrong resource bundle encoding | Check UTF-8 and `MessageSource` encoding settings |
| One locale shows message while another does not | Locale bundle lacks key or fallback misconfigured | Diff key lists across bundles |
| Message appears on the wrong field | `source` in `MessageBuilder` mismatches field | Check `source` and binding path |
| Tests break after editing copy | Business tests assert literal message strings | Switch assertions to codes, sources, and behavior |
| Flow still advances despite errors | Transition condition ignores validation results | Check transition-blocking behavior on error severity |
| Argument displays as literal placeholder | Argument count or order mismatches pattern | Check code, arguments, and `MessageFormat` |

When debugging, trace the path from validator to `MessageContext`, `MessageSource`, active locale, and finally the view. If the code is right but wording is wrong, the bug lies in bundles or locale setup. If the code is wrong, the bug lies in validation logic or the adapter pushing errors into `MessageContext`. If the view renders nothing, inspect `source` and form binding.

## Developer Checklist

Before finalizing a multi-language flow, review:

- [ ] Every business error has a stable, clearly meaningful message code.
- [ ] Codes contain no translated prose, screen names, or layout details.
- [ ] Validators attach the right `source`, `severity`, and `arguments`.
- [ ] Supported bundles contain matching keys.
- [ ] `MessageSource` uses the right basename and encoding.
- [ ] Message-resolution locale matches the view-rendering locale.
- [ ] Unit tests assert codes and sources without coupling to literal translations.
- [ ] Bundle tests verify keys resolve across all supported locales.
- [ ] Integration tests confirm the flow stays in the right state and views show field errors properly.
- [ ] Fallbacks and missing-key cases have defined behavior.
- [ ] Code changes update validators, bundles, and tests together.

## Takeaways

- Message codes are stable identifiers; translated sentences are presentation copy that varies by locale.
- Test validators by code, source, severity, and arguments so tests stay independent of copy edits.
- Use `MessageSource` tests to verify all supported locales can resolve message codes.
- Integration tests must confirm the flow holds the expected state and views attach errors to the right fields.
- Assert exact literal wording only in dedicated content suites when the product strictly requires verbatim text.
