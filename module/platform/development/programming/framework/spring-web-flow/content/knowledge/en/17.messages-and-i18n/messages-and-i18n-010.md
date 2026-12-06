# Locale and Translations for Multi-Step Journeys

## Context and Objectives

This lesson belongs to the **Messages and Internationalization** chapter of the `SPRING_WEB_FLOW` module. Spring Web Flow models multi-step web journeys with states, events, transitions, and subflows. Across a journey such as registration, ordering, or account opening, users move through multiple screens, receive validation messages at multiple steps, and navigate back to an earlier screen. Interfaces, labels, error messages, and date/time formatting must remain consistent with the user's chosen language throughout the journey.

Locale represents the language and regional conventions currently used to present content. Translations are the text corresponding to that locale. These two are linked yet distinct: choosing a locale selects which message set and formatting rules apply; message bundles supply the translated text for message codes.

After this lesson, you will be able to:

- Distinguish locale, language, and translation.
- Configure Spring MVC to resolve and preserve locale across multiple requests.
- Organize message bundles for supported languages.
- Display labels, notices, and validation errors by locale in Spring Web Flow.
- Keep locale consistent across parent flows, subflows, and form submissions.
- Test language switching, fallbacks, date/number formatting, and error messages across a multi-step journey.

## 1. What Role Does Locale Play in a Flow?

A locale is typically represented by a language code and optionally a region. For example:

- `vi`: Vietnamese.
- `en`: English.
- `en-US`: English using United States conventions.
- `en-GB`: English using United Kingdom conventions.
- `fr-FR`: French using France conventions.

Locale can influence:

- The language of headings, labels, instructions, and buttons.
- The wording of success notices, warnings, and validation errors.
- How dates, decimal points, thousands separators, and currencies are written.
- Regional sorting or data presentation conventions.
- Pluralization and parameterized messages.

Locale does not govern permissions, identity, or which language a user is forced to use. It is a presentation choice. A user might pick a Vietnamese UI while still entering an address in another country or operating in another time zone.

In Spring Web Flow, a flow execution can span many HTTP requests. If the first request uses Vietnamese while the next request runs under a default English locale, the same journey could show Vietnamese labels on step one and English error messages on step two. Therefore, the application must determine locale consistently on every request and persist the user's selection across steps.

## 2. Distinguishing LocaleResolver and MessageSource

Two components are commonly configured together:

| Component | Responsibility | Example |
| --- | --- | --- |
| **`LocaleResolver`** | Determines the active locale for the current request and, depending on resolver type, persists selection across requests | Picks `vi` from session or reads locale from a cookie |
| **`MessageSource`** | Looks up message content by message code and locale | Code `booking.confirm.title` translates to a Vietnamese or English heading |
| **`Formatter` / `ConversionService`** | Converts and formats typed values according to locale | Displays currency amounts, dates, or decimals per regional convention |
| **View technology** | Renders labels, messages, and data onto the page | JSP, Thymeleaf, or another template engine |

`LocaleResolver` does not translate strings itself. `MessageSource` does not decide which locale a user is using either; it accepts the locale supplied by the current context. Formatters can use locale to format values, yet they do not replace message bundles.

A simple mental model:

1. A request arrives at the application.
2. Spring MVC determines the locale for the request.
3. Views and message-handling components use that locale to look up messages.
4. Formatters use that locale to render dates, numbers, and currencies.
5. If the user switches language, the next request processes under the new locale and content re-renders.

## 3. Resolving and Maintaining Locale in Spring MVC

Spring MVC can determine locale in several ways. The choice depends on whether the app follows browser defaults automatically or lets users switch languages actively.

| Resolution method | How it works | When appropriate |
| --- | --- | --- |
| `Accept-Language` | Reads the language header sent by the browser | Picking initial language from browser settings |
| `SessionLocaleResolver` | Stores locale in `HttpSession` | Users select a language and keep it across multiple requests |
| `CookieLocaleResolver` | Stores locale in a cookie | Persisting language choice without server-side session state |
| `FixedLocaleResolver` | Uses one fixed locale | Single-locale applications or fixed-environment setups |

For a multi-step wizard, a common approach uses the header locale on initial visit, then lets users choose a language and saves it via session or cookie. Never assume every `LocaleResolver` supports changing locale the same way. For example, a header-only resolver normally does not allow overriding locale via `setLocale`.

### Example Using SessionLocaleResolver

In Java-based Spring MVC configuration, you can declare:

```java
@Configuration
@EnableWebMvc
public class WebMvcConfig implements WebMvcConfigurer {

    @Bean
    public LocaleResolver localeResolver() {
        SessionLocaleResolver resolver = new SessionLocaleResolver();
        resolver.setDefaultLocale(Locale.forLanguageTag("vi"));
        return resolver;
    }

    @Bean
    public LocaleChangeInterceptor localeChangeInterceptor() {
        LocaleChangeInterceptor interceptor =
                new LocaleChangeInterceptor();
        interceptor.setParamName("lang");
        return interceptor;
    }

    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(localeChangeInterceptor());
    }
}
```

This example sets Vietnamese as the default locale and allows requests with parameter `lang` to switch locales, such as `?lang=en`. `SessionLocaleResolver` keeps that selection across subsequent requests in the same `HttpSession`.

Real configurations need imports and related application beans. Check the API and interceptor ordering for your Spring MVC version. Only accept locales supported by the application; never take an arbitrary value from a query string to load uncontrolled resources.

If the application prefers not storing choices in session, consider `CookieLocaleResolver`. If prioritizing browser language, use `AcceptHeaderLocaleResolver` and provide a switching mechanism compatible with that resolver's capabilities.

### Switching Locale Mid-Journey

Suppose a user starts a registration flow in Vietnamese, then switches to English on the confirmation screen. The locale-change request must pass through Spring MVC configuration carrying `LocaleChangeInterceptor` or an equivalent mechanism. Subsequent requests in that same journey must receive the new locale.

Check these points:

- Is the locale-change parameter processed by the interceptor on flow URLs?
- Does the locale stored in session/cookie survive state transitions and subflow calls?
- Does the next request truly use the new locale instead of only switching labels on one view?
- Do messages created before the locale switch need to be regenerated to display in the new language?
- Is the locale getting overwritten by browser headers or another resolver?

Do not cache a stale copy of the old locale in `flowScope` and use it indefinitely for message lookups. Locale is request context; when a user switches languages, the flow should use the new locale on the next request. Only store a separate choice in the flow when business rules explicitly require locking a journey's language from the start, and explain that behavior clearly to users.

## 4. Organizing Message Bundles

Message bundles hold message codes and text for each locale. Organizing by stable codes lets views, validators, and actions share copy while avoiding hardcoding wording in flow definitions or Java code.

Example resource layout:

```text
src/main/resources/
  messages.properties
  messages_vi.properties
  messages_en.properties
```

You can configure `MessageSource` as follows:

```java
@Bean
public MessageSource messageSource() {
    ReloadableResourceBundleMessageSource source =
            new ReloadableResourceBundleMessageSource();

    source.setBasename("classpath:messages");
    source.setDefaultEncoding("UTF-8");
    source.setFallbackToSystemLocale(false);

    return source;
}
```

The basename must match the actual resource path. With `classpath:messages`, Spring searches the base bundle and matching locale variants such as `messages_vi.properties` or `messages_en.properties`. Verify this configuration against your project's packaging layout and Spring version.

Example `messages_vi.properties`:

```properties
booking.title=Thông tin đặt chỗ
booking.step.details=Bước 1: Thông tin
booking.step.confirm=Bước 2: Xác nhận
booking.button.next=Tiếp tục
booking.button.back=Quay lại
booking.button.cancel=Hủy
booking.confirm.title=Xác nhận đặt chỗ
booking.confirm.success=Đặt chỗ đã được ghi nhận.
booking.guests.minimum=Số khách phải lớn hơn hoặc bằng {0}.
booking.dateOrder=Ngày trả phòng phải sau ngày nhận phòng.
booking.email.invalid=Vui lòng nhập địa chỉ email hợp lệ.
```

Example `messages_en.properties`:

```properties
booking.title=Booking details
booking.step.details=Step 1: Details
booking.step.confirm=Step 2: Confirmation
booking.button.next=Continue
booking.button.back=Back
booking.button.cancel=Cancel
booking.confirm.title=Confirm booking
booking.confirm.success=Your booking has been saved.
booking.guests.minimum=The number of guests must be at least {0}.
booking.dateOrder=The check-out date must be after the check-in date.
booking.email.invalid=Enter a valid email address.
```

If a base `messages.properties` bundle exists, treat it as an intentional fallback message set. A key missing from the Vietnamese or English bundle can be looked up in the default bundle depending on `MessageSource` configuration. Without fallback text, the app might show raw message codes or defaults depending on how it is called. Never rely on accidental server or OS locale fallbacks.

### Message Key Naming Rules

Name keys by feature and context, for example:

- `booking.title`
- `booking.step.address`
- `booking.validation.postalCode.invalid`
- `account.password.required`
- `flow.error.expired`

Keys should remain stable even when wording changes. Avoid using full UI sentences as keys, since translating into other languages makes maintenance and usage tracking difficult.

Parameterized messages should use placeholders such as `{0}`, `{1}` instead of string concatenation. For example, `booking.guests.minimum=At least {0} guests are required.` lets code pass the minimum count without creating separate sentences. Check placeholder order in every language because sentence structure can differ.

## 5. Using Messages in Views and Spring Web Flow

View technologies have their own syntax for looking up messages. JSP can use Spring's message tag; Thymeleaf can use message expressions. JSP example:

```jsp
<%@ taglib prefix="spring" uri="http://www.springframework.org/tags" %>

<h1><spring:message code="booking.title"/></h1>
<button type="submit">
    <spring:message code="booking.button.next"/>
</button>
```

Thymeleaf example:

```html
<h1 th:text="#{booking.title}">Booking details</h1>
<button type="submit" th:text="#{booking.button.next}">
    Continue
</button>
```

The syntax above depends on the installed view technology and tag library. What matters is that views look up messages by key, so the same template renders different text according to the active locale.

Spring Web Flow provides `MessageContext` to manage flow messages, including validation errors. An action or validator can add a message with code, source, and fallback text:

```java
MessageContext messages = context.getMessageContext();

messages.addMessage(
    new MessageBuilder()
        .error()
        .source("email")
        .code("booking.email.invalid")
        .defaultText("Please enter a valid email address.")
        .build()
);
```

Here `context` is the `RequestContext` supplied to flow logic. `source("email")` links the error to the email field so the view can render it beside the input. `code("booking.email.invalid")` lets the message resolver look up localized content; `defaultText` serves as fallback if no translation is found.

Ensure the flow's message resolution mechanism uses the right `MessageSource` and request locale. Detailed configuration varies by Spring Web Flow version and how your flow builder is assembled; check your version's docs before configuring. Do not assume simply creating properties files automatically translates every flow message if the message resolver is not wired properly.

### Messages and Validation Errors Across Multiple Steps

An ordering flow can produce messages across several states:

| Step | Example message key | Purpose |
| --- | --- | --- |
| Enter info | `booking.email.invalid` | Guide user to fix email |
| Choose address | `booking.postalCode.invalid` | Report invalid postal code |
| Confirm | `booking.confirm.title` | Display confirmation heading |
| Complete | `booking.confirm.success` | Confirm successful save |
| Execution expired | `flow.error.expired` | Guide user to restart the journey |

When the user moves from the input state to the confirmation state, keys stay identical while resolved wording follows the active locale. Subflows must also share the same message source and locale context to prevent a parent flow from showing Vietnamese while an address subflow renders English.

## 6. Locale in Form Binding, Validation, and Data Formatting

Locale affects more than just prose. It can also govern how users enter and read dates, numbers, and currencies.

For instance, decimals use a comma in one locale and a dot in another. Dates appear as day-month-year or month-day-year. If the app accepts locally formatted date strings, `ConversionService`/`Formatter` needs the locale to parse them accurately.

Distinguish three concepts:

- **Display formatting:** how an already-typed value is rendered, such as amounts or dates on the confirmation page.
- **Input parsing:** how strings submitted by users are parsed into model fields.
- **Business rules:** whether a value is acceptable, such as check-out date being after check-in date.

A date that parses cleanly under a locale can still violate business rules. Conversely, an unparseable date string is a conversion/binding error, not a date-rule error.

With HTML `input type="date"`, browsers normally submit standardized values like `yyyy-MM-dd`, even though visual presentation depends on browser and OS settings. If you use text inputs with localized date formats, configure corresponding formatters and format-hint messages. Never silently change input formats just because the UI language switched.

### Locale-Aware Formatting Example

```java
NumberFormat vietnameseNumber =
        NumberFormat.getNumberInstance(Locale.forLanguageTag("vi-VN"));

NumberFormat usNumber =
        NumberFormat.getNumberInstance(Locale.forLanguageTag("en-US"));

String vi = vietnameseNumber.format(1234567.89);
String en = usNumber.format(1234567.89);
```

Exact formatted output depends on the active JDK and locale data. In Spring applications, prefer configuring formatters/conversion services using the request's locale rather than instantiating `NumberFormat` across individual actions.

Locale and time zone are also distinct concepts. Locale governs language and formatting conventions; time zone governs converting an instant into local wall-clock time. A user selecting Vietnamese is not necessarily located in Vietnam's time zone. For booking schedules, store timestamps under clear business rules and format them in the chosen or venue-specific time zone.

## 7. Maintaining Locale Across Parent Flows, Subflows, and Requests

A single flow execution can span multiple flow sessions and HTTP requests. Determine locale at the web layer per request; when using `SessionLocaleResolver` or `CookieLocaleResolver`, the choice persists across the whole journey.

For example, the `checkout` flow invokes the `address` subflow:

1. The first request arrives with locale `vi`.
2. The `checkout` flow displays Vietnamese labels and guidance.
3. `checkout` invokes the `address` subflow; subsequent requests still resolve locale `vi` via the resolver.
4. The subflow displays forms and validation messages in Vietnamese.
5. The user switches locale to `en`; the resolver saves the new selection.
6. Subsequent requests—both continuing the subflow and returning to `checkout`—process under locale `en`.

You do not need to duplicate entire message bundles into every flow. Both parent flows and subflows can share a `MessageSource` when the application and flow builder are wired properly. If a subflow uses its own message source, ensure shared keys have compatible translations.

Do not pass locale as a business field in subflow input/output mappings if it is purely request presentation context. Passing locale as input makes sense only when the subflow has an explicit business requirement, such as generating a document in a user-confirmed language. Even then, distinguish the generated document's language from the current UI locale.

## 8. Fallbacks and Handling Missing Translations

A real-world application may not have every key translated in every language yet. Define a fallback policy so users never see raw technical keys or blank text.

A common strategy:

1. Look up the key in the exact locale bundle, such as `messages_vi.properties`.
2. If missing, check the base bundle `messages.properties` or configured default locale.
3. If still missing, use the `defaultText` supplied where the message was created or a suitable fallback notice.
4. Log missing keys in dev/QA observability so the team can add translations.

Never let the server's OS locale act as an accidental fallback. Results would differ across developer laptops, staging, and production. Explicit fallback configuration ensures consistent translation behavior.

When adding a new locale, check not only headings and buttons, but also validation errors, business errors, session-expired notices, and emails or documents generated from the flow if in scope.

### Translation Conventions

- Keep terminology consistent across steps of the same journey.
- Preserve placeholders and argument order per each message key's contract.
- Never assemble sentences from fragments when target-language grammar might reorder clauses.
- Never embed arbitrary HTML in messages unless views sanitize or render it safely.
- Check translation lengths so labels and buttons do not clip.
- Avoid putting personal data or user-entered text into message keys.
- Separate internal technical error messages from friendly user-facing notices.

## 9. Switching Locale Safely Mid-Journey

If the application permits switching languages mid-flow, provide an explicit list of supported locales such as `vi` and `en`. Never allow requests to pick arbitrary locale codes to load unvetted resources outside the defined list.

A locale switch should:

- Accept only locales on an allowlist.
- Persist the selection using a resolver that supports changing locale.
- Preserve the active flow execution and current state when designed to switch language in place.
- Re-render the view in the new locale.
- Preserve form inputs and business results in flow scope.
- Never alter user permissions, identity, or authentication state.

Switching locales must not discard in-progress form data. If the switch mechanism triggers a new request or redirect, verify that the flow execution key and view/flow state restore properly. If an old message was already resolved into text before the locale switch, consider regenerating messages on the new request instead of assuming existing messages automatically re-translate.

## 10. Testing Locales and Messages in Flows

Tests must cover locale selection, translated copy, fallbacks, and flow progression.

| Test case | How to execute | What to verify |
| --- | --- | --- |
| Default locale | Open flow without sending a language preference | Resolver returns configured default locale |
| Browser locale | Send `Accept-Language` with a supported language | Resolver selects that locale if configured for headers |
| User switches locale | Send locale parameter like `lang=en` | Session/cookie saves selection per resolver |
| Continue flow | Switch locale, then submit next step | Next view uses new locale and execution continues |
| Subflow | Call subflow after switching locale | Subflow labels and validation messages match locale |
| Binding error | Submit malformed date | Conversion error displays in current language |
| Validation error | Submit parseable input violating a rule | Validation message shows proper translation |
| Missing message | Intentionally omit a key in locale bundle | Fallback obeys policy without exposing raw keys |
| Placeholders | Trigger parameterized message | Values substitute accurately and sentence reads naturally |
| Number/date formatting | Render same data under two locales | Format matches each locale |
| Two flows in one session | Open two wizards and switch locale in one tab | Confirm shared session-resolver behavior matches product design |
| Session expiration | Resume flow after session resolver data is lost | App falls back to default locale or clear recovery guidance |

With `SessionLocaleResolver`, locale is typically shared at the `HttpSession` level. Consequently, switching locale in one tab affects other tabs in the same session. If the product needs per-execution or per-tab independent locales, design explicit per-execution or URL-based locale selection; you cannot expect a session resolver to isolate tabs automatically.

Add integration tests through Spring MVC to confirm interceptors, resolvers, `MessageSource`, and flow execution collaborate properly. Testing `MessageSource` directly proves bundles look up keys; it does not prove flow requests receive the right locale.

## 11. Troubleshooting When One Step Shows the Wrong Language

When one state displays English while other steps appear in Vietnamese, inspect in order:

1. Record the request URL, `Accept-Language` header, and locale-switch parameter.
2. Identify which `LocaleResolver` is actually active on the request.
3. Check the locale saved in session/cookie and what the resolver returns on the follow-up request.
4. Check `MessageSource` basenames and locale-specific bundles.
5. Verify the message key exists in the expected bundle without typos.
6. Check whether the flow's message resolver uses the same `MessageSource` and locale as Spring MVC.
7. If only a subflow shows the wrong language, inspect the subflow's view configuration, message source, and request mapping.
8. If only validation errors show the wrong language, inspect message codes, default text, and when the messages were created.
9. Check whether fallback is unexpectedly picking the base bundle or default locale.

Do not start by renaming all message keys. The root cause may lie in `LocaleResolver`, requests bypassing the interceptor, unpackaged bundles, or the flow builder using a separate message source.

## 12. Implementation Checklist

- [ ] Default locale and supported locale list are clearly defined.
- [ ] `LocaleResolver` fits how users pick and retain language preferences.
- [ ] If using `SessionLocaleResolver` or `CookieLocaleResolver`, multi-request behavior is tested.
- [ ] `LocaleChangeInterceptor` or locale-switch handler accepts only allowlisted values.
- [ ] `MessageSource` has accurate basenames, UTF-8 encoding, and an explicit fallback policy.
- [ ] Message bundles have consistent keys for labels, buttons, validation, and flow errors.
- [ ] Views look up copy by key instead of hardcoding prose.
- [ ] Spring Web Flow's `MessageContext` is wired to the right message resolver.
- [ ] Parent flows and subflows display the same locale by design.
- [ ] Formatters/conversion services handle dates and numbers according to the resolved locale.
- [ ] Locale is kept distinct from time zones and business rules.
- [ ] Tests cover locale switching, subflows, validation, fallbacks, and multiple flows in one session.

## 13. Practice Exercise

Build a three-step account registration flow: enter details, confirm, and complete. The flow calls an `address` subflow to collect address details.

1. Create `messages_vi.properties` and `messages_en.properties` with keys for headings, labels, buttons, validation, and completion notices.
2. Configure `MessageSource` with UTF-8 and an appropriate basename.
3. Configure `SessionLocaleResolver` defaulting to `vi` and a locale-switching mechanism using the `lang` parameter.
4. Render labels via message keys in both the registration flow views and the address subflow.
5. Create validation errors for email and postal code via `MessageContext`, using message codes rather than fixed strings alone.
6. Start the flow in Vietnamese, switch to English on the confirmation step, and finish; confirm both subflow and parent flow use the selected locale.
7. Intentionally remove one message key from the English bundle to verify fallback behavior.
8. Render the same monetary amount and date in `vi-VN` and `en-US`, and explain why time zones require separate handling.

**Completion criteria:** learners can distinguish `LocaleResolver` from `MessageSource`; preserve locale across a flow's requests; localize labels and validation messages across both parent flow and subflow; explain fallbacks and locale effects on formatting; and test mid-journey language switching.

## Conclusion

A Spring Web Flow journey must keep language consistent across multiple states, requests, and subflows. `LocaleResolver` identifies the request's locale; `MessageSource` supplies translations by key; `MessageContext` lets the flow emit localizable feedback; formatters handle data presentation. With clear defaults, persistence of user selection, organized message bundles, explicit fallbacks, and integration tests, users can switch languages mid-journey while keeping all progress and entered data intact.
