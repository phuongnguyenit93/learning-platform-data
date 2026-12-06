# Combining Flow Resources with a Shared MessageSource

## 1. The Messaging Problem in Multi-Flow Applications

A Spring Web Flow (SWF) application typically has multiple journeys such as registration, ordering, profile management, and checkout. Each flow has its own wording: headings, instructions, confirmation notices, and business errors. Across the whole application, there is also shared wording like "Save", "Back", "Required field", or "Your session has expired".

If you copy every message into every flow, changing one shared sentence requires editing multiple places. If you put everything into one global bundle, messages meaningful only inside a single flow become hard to organize and prone to key collisions.

Spring Web Flow supports two resource scopes:

- **Flow-specific bundle:** `messages.properties` files placed alongside the flow definition.
- **Shared Spring `MessageSource`:** the `ApplicationContext`'s message source, reused across multiple flows as well as services, controllers, or validators.

This lesson explains how to combine both scopes, access `resourceBundle`, record messages with `MessageContext`, handle locales, and test fallbacks.

## 2. Distinguishing MessageSource, resourceBundle, and MessageContext

| Component | Responsibility | Example |
|---|---|---|
| `MessageSource` | Resolves message codes by locale and arguments | `common.button.save` |
| Flow-specific bundle | Provides codes used only within one flow | `checkout.payment.failed` |
| `resourceBundle` | EL variable accessing the active flow's `MessageSource` | `resourceBundle['checkout.title']` |
| `MessageContext` | Holds messages produced during execution for the view to render | Error `checkout.address.required` |

`MessageSource` is Spring's abstraction. Common implementations include `ResourceBundleMessageSource` and `ReloadableResourceBundleMessageSource`.

`MessageContext` is Spring Web Flow's API for adding, retrieving, and resolving messages during execution. A message can use direct text or be looked up by code in `MessageSource`. The three common severities are `info`, `warning`, and `error`.

`resourceBundle` points to the active flow's message source. In SpEL, `MessageSourcePropertyAccessor` reads messages from this source; with Unified EL, `FlowResourceELResolver` provides the corresponding capability.

## 3. Model for Combining Both Sources

A common layout declares the shared source in the Spring `ApplicationContext` hosting Web Flow, then places a private bundle beside each flow.

```mermaid
flowchart TD
    A["Spring ApplicationContext"] --> B["Shared MessageSource"]
    B --> C["i18n.common / i18n.validation"]
    A --> D["FlowRegistry / FlowExecutor"]
    D --> E["Flow checkout"]
    D --> F["Flow registration"]
    E --> G["checkout/messages*.properties"]
    F --> H["registration/messages*.properties"]
    E --> I["resourceBundle + MessageContext"]
    F --> J["resourceBundle + MessageContext"]
    G --> I
    H --> J
    B --> I
    B --> J
```

In a standard setup, the flow's context can access the parent `ApplicationContext`. Spring's hierarchical resolution lets the local source handle flow-specific codes; codes absent locally can be delegated to the shared `MessageSource` in the parent context.

Two important organizational rules apply:

1. Put flow-specific wording in the flow's bundle.
2. Put shared wording in the application bundle, with clear namespaces such as `common.*`, `validation.*`, or `security.*`.

If the same key appears in both sources, the local source can shadow the shared translation. Avoid duplicate keys unless you intentionally override and have tested across locales.

## 4. Resource Directory Structure

Example application with two flows `checkout` and `registration`:

```text
src/main/resources/
  i18n/
    common.properties
    common_vi.properties
    common_en.properties
    validation.properties
    validation_vi.properties
    validation_en.properties

WEB-INF/flows/
  checkout/
    checkout.xml
    review.jsp
    messages.properties
    messages_vi.properties
    messages_en.properties
  registration/
    registration.xml
    account.jsp
    messages.properties
    messages_vi.properties
    messages_en.properties
```

Files in `i18n/` are declared via the shared `MessageSource`. The `messages*.properties` files placed inside a flow directory belong privately to that flow.

Each flow should have a default `messages.properties` and files for supported locales, such as `messages_vi.properties` or `messages_en.properties`. Filenames follow Java resource bundle conventions; `messages_vi_VN.properties` can be used for locale `vi-VN`.

Do not place application-wide copy inside one flow's bundle and expect other flows to automatically find it. Shared codes belong in the `ApplicationContext`'s `MessageSource`.

## 5. Declaring a Shared MessageSource with XML

Spring `ApplicationContext` looks for a bean named `messageSource` to handle message resolution requests. If the current context lacks one, Spring can search in its parent context.

Example using `ResourceBundleMessageSource`:

```xml
<bean id="messageSource"
      class="org.springframework.context.support.ResourceBundleMessageSource">
    <property name="basenames">
        <list>
            <value>i18n.common</value>
            <value>i18n.validation</value>
        </list>
    </property>
    <property name="defaultEncoding" value="UTF-8" />
    <property name="fallbackToSystemLocale" value="false" />
</bean>
```

These basenames correspond to:

```text
src/main/resources/i18n/common.properties
src/main/resources/i18n/common_vi.properties
src/main/resources/i18n/common_en.properties

src/main/resources/i18n/validation.properties
src/main/resources/i18n/validation_vi.properties
src/main/resources/i18n/validation_en.properties
```

Basenames are written like package/resource bundle names, using dots instead of slashes. Place the bean in the root web application context or a parent context accessible to your Web Flow configuration.

If you want to reload `.properties` files at runtime or use resources outside the classpath, you can use `ReloadableResourceBundleMessageSource`:

```xml
<bean id="messageSource"
      class="org.springframework.context.support.ReloadableResourceBundleMessageSource">
    <property name="basenames">
        <list>
            <value>classpath:i18n/common</value>
            <value>classpath:i18n/validation</value>
        </list>
    </property>
    <property name="defaultEncoding" value="UTF-8" />
    <property name="fallbackToSystemLocale" value="false" />
    <property name="cacheSeconds" value="300" />
</bean>
```

`cacheSeconds` controls the caching interval before rechecking resources. Pick a cache policy matching how resources are deployed; there is no need for constant reloading if bundles only change with new releases.

## 6. Declaring a Shared MessageSource with Java

When using Java configuration, the bean still needs the name `messageSource`:

```java
import org.springframework.context.MessageSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.support.ResourceBundleMessageSource;

@Configuration
public class I18nConfig {

    @Bean(name = "messageSource")
    public MessageSource messageSource() {
        ResourceBundleMessageSource source =
                new ResourceBundleMessageSource();

        source.setBasenames(
                "i18n.common",
                "i18n.validation"
        );
        source.setDefaultEncoding("UTF-8");
        source.setFallbackToSystemLocale(false);

        return source;
    }
}
```

Services can inject the shared source to retrieve application-wide codes:

```java
import java.util.Locale;
import org.springframework.context.MessageSource;
import org.springframework.stereotype.Service;

@Service
public class NotificationTextService {

    private final MessageSource messageSource;

    public NotificationTextService(MessageSource messageSource) {
        this.messageSource = messageSource;
    }

    public String savedText(Locale locale) {
        return messageSource.getMessage(
                "common.record.saved",
                null,
                "Changes saved",
                locale
        );
    }
}
```

The `getMessage(code, args, defaultMessage, locale)` overload takes a code, arguments, default sentence, and locale. If the code is absent in both current and parent sources, Spring returns the default sentence. The overload without a default message can throw `NoSuchMessageException`.

The source injected into the service is the application's shared `MessageSource`. When you need messages belonging to the active flow, use `resourceBundle` or `MessageContext` within the flow context.

## 7. Creating a Flow-Specific Bundle

Suppose the checkout flow definition is at:

```text
/WEB-INF/flows/checkout/checkout.xml
```

Place the bundle beside the flow file:

```text
/WEB-INF/flows/checkout/messages.properties
/WEB-INF/flows/checkout/messages_vi.properties
/WEB-INF/flows/checkout/messages_en.properties
```

Example default `messages.properties`:

```properties
checkout.title=Review your order
checkout.address.required=Please enter a delivery address.
checkout.payment.failed=The payment could not be completed.
checkout.confirmation=Your order has been submitted.
```

Example `messages_vi.properties`:

```properties
checkout.title=Kiểm tra đơn hàng
checkout.address.required=Vui lòng nhập địa chỉ giao hàng.
checkout.payment.failed=Không thể hoàn tất thanh toán.
checkout.confirmation=Đơn hàng của bạn đã được gửi.
```

The `checkout.*` keys are meaningful only inside the checkout flow. The registration flow can define `registration.title` or `registration.email.invalid` in its own bundle without bloating the checkout bundle.

When the locale is `vi`, Web Flow can use the Vietnamese file. If a locale has no dedicated file or a key is untranslated, the resource bundle can fall back to `messages.properties`. If the key is absent from the local source, the parent context's `MessageSource` can supply it according to the configured hierarchy.

## 8. Key Conventions to Prevent Accidental Overrides

Organize keys by responsibility:

| Namespace | Where placed | Example |
|---|---|---|
| `common.*` | Shared bundle | `common.button.save` |
| `validation.*` | Shared bundle | `validation.required` |
| `security.*` | Shared bundle | `security.session.expired` |
| `checkout.*` | Checkout bundle | `checkout.address.required` |
| `registration.*` | Registration bundle | `registration.email.invalid` |

Shared bundle example:

```properties
common.button.save=Save
common.button.cancel=Cancel
common.button.back=Back
common.record.saved=Changes saved successfully.
validation.required=Please enter {0}.
security.session.expired=Your session has expired. Please sign in again.
```

And checkout bundle:

```properties
checkout.title=Review your order
checkout.address.required=Please enter a delivery address.
checkout.payment.failed=The payment could not be completed.
```

Do not redefine `common.button.save` in the checkout bundle just because the checkout screen also has a Save button. Keep that key in the shared bundle. Conversely, do not put `checkout.payment.failed` into the shared bundle if the message only has meaning in the checkout flow.

In a standard hierarchical context setup, the flow's local source is searched before the shared source. Therefore, a shared key repeated in a local bundle can shadow the shared translation. Use distinct namespaces and write tests for intentional overrides.

## 9. Accessing resourceBundle in Flow Expressions

Web Flow provides the EL variable `resourceBundle` to access the active flow's `MessageSource`. With SpEL, `MessageSourcePropertyAccessor` supports reading messages via property access or map notation.

Example in a flow:

```xml
<on-start>
    <set name="flowScope.pageTitle"
         value="resourceBundle['checkout.title']" />
</on-start>
```

Or:

```xml
<evaluate expression="resourceBundle['checkout.confirmation']"
          result="requestScope.confirmationText" />
```

Dot notation fits simple keys:

```xml
<evaluate expression="resourceBundle.checkoutTitle"
          result="requestScope.title" />
```

For keys containing dots such as `checkout.title`, bracket notation makes it clear the entire string is one key. With Unified EL, Web Flow provides `FlowResourceELResolver` to resolve messages from the active flow's `MessageSource`.

Inside a subflow, `resourceBundle` points to the active flow's source. Thus, a `payment` bundle can contain keys dedicated to `payment`, while shared keys remain in the application `MessageSource`.

## 10. Using resourceBundle in Views

Web Flow documentation illustrates accessing resources from a view using the `resourceBundle` variable. JSF example:

```xml
<h:outputText value="#{resourceBundle.reservationConfirmation}" />
```

For keys containing dots, you can use map-style key access:

```xml
<h:outputText value="#{resourceBundle['checkout.title']}" />
```

In Spring MVC views, `<spring:message>` typically resolves codes through the Spring web context's `MessageSource`, which suits shared codes. For flow-specific messages, use the `resourceBundle` variable provided by Web Flow in the view context or the message integration mechanism of your view technology.

JSP tag example for shared messages:

```jsp
<spring:message code="common.button.save" />
```

Messages recorded in `MessageContext` should be rendered through your view's message mechanism to preserve severity and field source. Always escape output when rendering; never treat properties values as trusted HTML.

## 11. Recording Internationalized Messages with MessageContext

`MessageContext` collects messages emitted during a flow execution. A message can carry:

- `severity`: `info`, `warning`, or `error`.
- `source`: related field or UI element, such as `email` or `checkinDate`.
- `code`: key resolved via `MessageSource`.
- `args`: arguments interpolated into the message.

Java `Action` example handling a booking error:

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.stereotype.Component;
import org.springframework.webflow.execution.Action;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;
import com.example.checkout.domain.Booking;
import com.example.checkout.service.BookingService;
import com.example.checkout.service.RoomUnavailableException;

@Component("reservationAction")
public class ReservationAction implements Action {

    private final BookingService bookingService;

    public ReservationAction(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    @Override
    public Event execute(RequestContext context) {
        Booking booking = (Booking) context.getFlowScope().get("booking");
        try {
            bookingService.reserve(booking);
            return new Event(this, "success");
        } catch (RoomUnavailableException ex) {
            context.getMessageContext().addMessage(
                new MessageBuilder()
                    .error()
                    .source("room")
                    .code("checkout.room.unavailable")
                    .arg(booking.getRoomName())
                    .build()
            );
            return new Event(this, "invalid");
        }
    }
}
```

In the checkout bundle:

```properties
checkout.room.unavailable=Room {0} is currently unavailable.
```

The action adds a message with severity `error`, associates the error with the `room` field, and passes the room name as argument `{0}` via `arg(...)`. Use `arg` for regular values; `resolvableArg` is for arguments that are themselves `MessageSourceResolvable` keys requiring further resolution. The action returns Event `invalid` so the flow picks the right branch.

Flow XML invoking the action:

Assuming component scan registered the `reservationAction` bean in the Spring context:

```xml
<view-state id="review" model="booking">
    <transition on="confirm" to="reserveRoom" />
</view-state>

<action-state id="reserveRoom">
    <evaluate expression="reservationAction" />
    <transition on="success" to="completed" />
    <transition on="invalid" to="review" />
</action-state>

<end-state id="completed" />
```

The code `checkout.room.unavailable` is resolved for the current locale using the flow's message source. If the code is missing from the local bundle but present in the shared source, the shared source can supply it via the configured hierarchy.

Messages in `MessageContext` are preserved by Web Flow across flow execution redirects. That prevents the POST/REDIRECT/GET pattern from losing newly recorded messages.

## 12. Auto-Generated Messages from Binding and Validation

Web Flow also creates messages when binding from view to model fails, such as entering letters into a date field. Messages are looked up by error code and property name.

Suppose the flow binds into a `Booking` model and the `checkinDate` field hits a type conversion error. Web Flow tries the specific code:

```text
booking.checkinDate.typeMismatch
```

Bundle example:

```properties
booking.checkinDate.typeMismatch=Check-in date must follow the yyyy-MM-dd format.
```

If the specific code is not found, Web Flow tries the generic code:

```properties
typeMismatch=Field {0} has an invalid value type.
```

The field name is passed as a message argument. This lets an application declare one generic sentence for many conversion failures while overriding it with a tailored message for a specific model property when needed.

Generated codes also depend on `MessageCodesResolver` and binding/validation configuration. If your application customizes the resolver, inspect the actual code list rather than assuming the same sequence always applies.

With Bean Validation, constraint messages can come from the bundle used by the validator. If you configure `LocalValidatorFactoryBean` with the shared `MessageSource`, ensure the message interpolator and `ValidationMessages.properties`/Spring `MessageSource` are wired as intended. Do not assume a flow bundle and Bean Validation's bundle share the same source without configuring and testing it.

## 13. How Is the Locale Selected?

`MessageSource` requires a `Locale` to pick the right bundle. In a Spring MVC application, the locale is typically resolved via mechanisms such as `AcceptHeaderLocaleResolver`, `SessionLocaleResolver`, or `CookieLocaleResolver`, depending on configuration.

Example when the user selects Vietnamese:

```text
Locale: vi_VN

Flow bundle:
  messages_vi.properties

Shared bundles:
  common_vi.properties
  validation_vi.properties
```

For locale `vi-VN`, Java resource bundles can inspect the specific file `messages_vi_VN.properties`, then `messages_vi.properties`, and finally the default bundle `messages.properties`. The same mechanism applies to shared basenames.

Keep locale selection unified across MVC and Web Flow. If the UI switches to Vietnamese while `MessageContext` still uses an English locale, validation messages will mismatch the view.

Key notes:

- Do not rely on the server's default OS locale to choose user language.
- To avoid falling back to the system locale, set `fallbackToSystemLocale=false` on the shared `MessageSource`.
- Always provide a default `messages.properties` bundle.
- For properties files containing Vietnamese text, align encoding across build, runtime, and loader. Older Java runtimes or legacy loaders reading ISO-8859-1 may require Unicode escapes; verify with tests reading actual Vietnamese strings.

## 14. When to Inject MessageSource vs. Use resourceBundle

| Need | Appropriate approach |
|---|---|
| Service or controller needs shared wording | Inject the `MessageSource` bean |
| Flow needs to read its own messages in EL | Use `resourceBundle` |
| Java Action wants to add feedback for the view | Use `MessageContext` and `MessageBuilder` |
| Validator needs to add a field-attached error | Use `MessageContext` in `ValidationContext` or the corresponding `Errors` API |
| View needs to display shared messages | Use the view technology's message tag mechanism |
| View needs to display messages from the active flow | Use `resourceBundle` or Web Flow's integrated message mechanism |

Example reading a shared key in a service:

```java
String commonText = messageSource.getMessage(
        "common.button.save",
        null,
        locale
);
```

This snippet reads the injected shared source. It does not mean it reads a flow's private bundle. If code needs flow-specific messages, let resolution occur within the flow context or use the execution's `resourceBundle`/`MessageContext`.

## 15. Common Errors and Fixes

| Symptom | Common cause | Fix |
|---|---|---|
| Flow cannot find shared code | Bean is not named `messageSource` or sits in a context that is not a parent/ancestor of the flow | Place the bean in the context hosting Web Flow or an accessible parent context |
| `resourceBundle` lacks key | Key typo, wrong locale, or bundle not beside flow definition | Inspect the flow directory and locale files |
| View shows raw code instead of text | Message code not found or `useCodeAsDefaultMessage` enabled | Check key, basename, and locale |
| One flow shows another flow's wording | Colliding keys or bundle placed in wrong directory | Namespace keys per flow and check file paths |
| Vietnamese translation does not appear | Wrong locale filename, encoding, or active locale is still English | Check `LocaleResolver`, `messages_vi.properties`, and encoding |
| Shared message shadowed by flow-local bundle | Flow bundle redefines a shared key | Remove the duplicate key or explicitly test the override |
| Binding errors show only generic text | Missing specific `model.property.errorCode` key | Add the specific key or accept the generic fallback |
| Validation messages use a different language than the view | Validator uses a different locale/`MessageSource` | Align locale and validator configuration |
| Messages lost after redirect | Messages stored outside `MessageContext` or custom redirect mishandled | Record via `MessageContext` and verify PRG flow |
| Message contains unsafe HTML | Message content or arguments injected raw into markup | Escape output; never treat properties as trusted HTML |

Never use message codes as business control data. Messages are strictly display copy; flow logic should rely on explicit events, validation results, or typed outcomes.

## 16. Testing Combined Local Bundles and Shared MessageSource

Create a `checkout` flow with a local bundle and a shared `MessageSource` configuration. Your test suite should cover these cases:

| Test case | Input | Expected outcome |
|---|---|---|
| Flow-specific code | `checkout.title` | Resolved from `checkout/messages*.properties` |
| Shared code | `common.button.save` | Resolved from the application `MessageSource` |
| Vietnamese locale | `vi_VN` | Picks Vietnamese translation when present |
| Locale without dedicated file | Unprovided locale | Falls back to default resource bundle |
| Key absent from flow | Code present only in shared source | Shared source answers if in parent hierarchy |
| Duplicate key in flow and common | Same code in both sources | Verify actual precedence; avoid duplicates unless intentional |
| Parameterized `MessageContext` | `checkout.room.unavailable` + room name | `{0}` substituted properly |
| Binding error | `booking.checkinDate.typeMismatch` | Prefers specific code, falls back to `typeMismatch` |
| Subflow | Payment's private bundle | When payment is active, reads messages from active flow |
| Encoding | Vietnamese accented sentence | No corrupted diacritics or replacement characters |

Minimal test for the shared source:

```java
import static org.junit.Assert.assertEquals;

import java.util.Locale;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.MessageSource;
import org.springframework.test.context.ContextConfiguration;
import org.springframework.test.context.junit4.SpringJUnit4ClassRunner;

@RunWith(SpringJUnit4ClassRunner.class)
@ContextConfiguration(classes = I18nConfig.class)
public class SharedMessagesTest {

    @Autowired
    private MessageSource messageSource;

    @Test
    public void resolvesVietnameseCommonMessage() {
        String text = messageSource.getMessage(
                "common.button.save",
                null,
                Locale.forLanguageTag("vi-VN")
        );

        assertEquals("Lưu", text);
    }
}
```

In real tests, inject the bean from the test `ApplicationContext` instead of constructing an isolated source manually. For private bundles, execute the flow via Web Flow test support or a `FlowExecutor` test configuration to verify `resourceBundle` inside the flow's context. Testing the shared `ResourceBundleMessageSource` alone does not prove the flow builder picked up bundles placed alongside flow definitions.

## 17. Implementation Checklist

- [ ] Shared bean is registered under the exact name `messageSource`.
- [ ] Bean resides in an `ApplicationContext` accessible to flows.
- [ ] Shared basenames are organized by namespace.
- [ ] Every flow has a default `messages.properties` and files for supported locales.
- [ ] Flow bundles contain only flow-specific keys.
- [ ] Shared keys are not repeated in local bundles unless intentionally overriding.
- [ ] Message codes used in `MessageContext` have translations for required locales.
- [ ] `resourceBundle` is tested in both root flows and subflows.
- [ ] Both specific and generic binding error codes are declared.
- [ ] `LocaleResolver`, encoding, and locale fallbacks are configured consistently.
- [ ] Views escape message content during rendering.
- [ ] Tests cover local keys, shared keys, fallbacks, and duplicate-key precedence.

## 18. Takeaways

Spring Web Flow supports per-flow bundles by placing `messages.properties` and locale files next to flow definitions. The `resourceBundle` variable accesses the active flow's `MessageSource`. Spring's `ApplicationContext` supplies a shared `MessageSource` via a bean named `messageSource`, allowing services, controllers, validators, and flows to reuse application-wide messages.

`MessageContext` connects both parts to execution: actions or validators record messages with code, severity, source, and arguments; views render locale-resolved text. Keep clear namespaces for shared vs. flow messages, verify hierarchy behavior when keys overlap, and test locales and fallbacks in real executions.

### References

- [Spring Web Flow 2.5.1 — Working with messages](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/views.html) — `MessageContext`, `MessageBuilder`, flow-specific bundles, `resourceBundle`, and messages produced by data binding.
- [Spring Web Flow 2.5.1 — FlowResourceELResolver API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/expression/el/FlowResourceELResolver.html) — EL resolver reading the active flow's `MessageSource`.
- [Spring Web Flow 2.5.1 — MessageSourcePropertyAccessor API](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/expression/spel/MessageSourcePropertyAccessor.html) — accessing the message source via SpEL and the `resourceBundle` variable.
- [Spring Web Flow 2.5.1 — DefaultMessageContext API](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/binding/message/DefaultMessageContext.html) — adding and resolving messages via `MessageSource`.
- [Spring Framework — Additional Capabilities of the ApplicationContext](https://docs.spring.io/spring/reference/core/beans/context-introduction.html) — `messageSource` bean convention, resource bundles, and `MessageSource` hierarchy.
