# Testing UI Accessibility and Localization

In the **MODEL_VIEW_CONTROLLER** module, the View is where users consume information and send interactions to the Controller. An interface can work seamlessly with a mouse in a default language while still creating barriers for keyboard users, screen reader users, people with low vision, or users in another locale. Consequently, UI testing must verify both accessibility and localization, from server-rendered HTML to updated states after each request.

This lesson belongs to the **Testing** chapter. Its focus is building a testing strategy for MVC UIs across two axes: **accessibility** and **localization**. We will cover HTML semantics, keyboard navigation, focus, contrast, live announcements, and assistive-technology compatibility, alongside locales, messages, date/number/currency formatting, plurals, right-to-left (RTL) languages, fallbacks, and user inputs. Examples use Java Spring MVC, `ResourceBundle`, and web testing tools.

## 1. Accessibility and localization in MVC testing

**Accessibility (a11y)** is the degree to which users can perceive, understand, navigate, and interact with an interface in diverse ways—including via keyboard, screen readers, screen magnification, or OS-level accessibility settings.

**Localization (l10n)** adapts an interface and its behavior to a specific language and cultural region. It goes beyond translating copy: it covers formatting dates, numbers, currencies, time zones, name conventions, sort orders, pluralization rules, and text direction.

The two areas overlap closely:

- Screen readers rely on the page language and inline language changes to choose pronunciation.
- Error messages must be localized and bound to the right inputs so users understand how to recover.
- RTL layouts alter visual ordering, icon orientation, and navigation flow.
- Longer translated strings can break layouts, overlap buttons, or truncate labels.
- Misformatted dates and numbers can cause users to enter wrong values or make wrong decisions.

Testing both ensures the UI serves diverse user groups and reduces bugs across markets.

### 1.1. Testing objectives

A solid strategy answers:

1. Can users complete primary tasks using only a keyboard without a mouse?
2. Do screen readers announce accurate names, roles, states, and reading order?
3. Are errors, loading states, and dynamic updates announced appropriately?
4. Do pages preserve contrast, zoom, and reflow without losing functionality?
5. Are all user-facing strings sourced from localized message catalogs?
6. Are dates, numbers, currencies, and times formatted for the right locale and time zone?
7. Do long strings, RTL scripts, and Unicode characters break layout or corrupt data?
8. When a translation is missing, does the app fall back cleanly and surface the gap?

## 2. Using WCAG as a testing baseline

WCAG organizes accessibility requirements under four **POUR** principles:

| Principle | Meaning | Testing examples |
|---|---|---|
| Perceivable | Information must be presented in ways users can perceive | Alt text, captions, contrast, heading structure |
| Operable | UI components and navigation must be usable | Keyboard access, focus, no keyboard traps |
| Understandable | Information and UI operation must be predictable | Clear labels, helpful errors, accurate language tags |
| Robust | Content works across browsers and assistive technologies | Semantic HTML, valid ARIA, exposed names and roles |

WCAG 2.2 is a widely adopted standard baseline, with many products targeting Level AA. Passing automated scans does not mean an entire UI meets WCAG; combine automated checks, manual testing, and assistive-technology verification.

### 2.1. Turning requirements into testable criteria

Avoid vague test cases like "the page must be accessible." Translate them into observable behaviors:

- Every input has a label linked by `for` and `id`, or an equivalent accessible name.
- Opening a dialog moves focus into it; closing returns focus to the trigger element.
- Users can reach and activate every control via keyboard.
- Active focus indicators remain visible and are not obscured by sticky headers.
- Field errors are bound to inputs and announced when appropriate.
- Content reflows cleanly on narrow viewports or under zoom without losing features.
- Pages declare the right primary language and mark passages in other languages.
- Zero untranslated UI strings appear in supported locales.

Each criterion should specify page scope, state, test data, and verification method.

## 3. Testing HTML structure and semantics

Semantic HTML helps browsers and assistive technologies understand page structure. Prefer native HTML elements before adding ARIA.

### 3.1. Headings and landmarks

Check:

- Each page has a main heading describing its content, usually `h1`.
- Subsequent headings follow hierarchical structure rather than picking levels for visual font size.
- Navigation regions use `nav` with distinct accessible names when multiple navigation regions exist.
- Main content resides inside `main`.
- Header and footer regions use matching landmarks.
- A skip link lets keyboard users jump past repeated navigation to main content.
- Landmarks are neither mis-nested nor ambiguously named.

Example:

~~~html
<a class="skip-link" href="#main-content">Skip navigation</a>

<header>
  <nav aria-label="Main navigation">
    <!-- Primary links -->
  </nav>
</header>

<main id="main-content">
  <h1>Book List</h1>
  <section aria-labelledby="filter-title">
    <h2 id="filter-title">Filters</h2>
    <!-- Filter form -->
  </section>
</main>
~~~

In tests, check more than tag existence. Confirm landmark names are distinguishable when multiple `nav` or labeled `section` regions exist.

### 3.2. Links and buttons in their proper roles

- Use `a` for navigating to URLs or other resources.
- Use `button` for in-page actions like opening dialogs, submitting forms, or refreshing.
- Links must have descriptive text matching their destination; avoid multiple context-free "View more" links.
- Buttons must expose accessible names and proper disabled states.
- Never turn `div` or `span` into fake buttons without replicating full keyboard, focus, and role semantics.

Example:

~~~html
<a href="/books/42">View details for System Design</a>
<button type="button">Open advanced filters</button>
~~~

Link text can be visually concise while retaining clear context for assistive technology. Never use an icon alone as a button without an accessible name.

### 3.3. Images and non-text content

Check:

- Informative images carry `alt` text describing their purpose or essential content.
- Decorative images use empty `alt=""` so screen readers skip them.
- Charts and diagrams provide equivalent data descriptions.
- CAPTCHAs or multimedia provide accessible alternatives.
- Alt text does not duplicate adjacent captions verbatim when doing so causes redundant speech.

Example:

~~~html
<img src="/images/book-cover.jpg" alt="System Design book cover, blue background" />
<img src="/images/divider.svg" alt="" />
~~~

Avoid stuffing keywords into alt text or describing purely decorative visual details irrelevant to the task.

### 3.4. Data tables

Tables must establish clear header-to-cell relationships:

~~~html
<table>
  <caption>Currently borrowed books</caption>
  <thead>
    <tr>
      <th scope="col">Book Title</th>
      <th scope="col">Borrower</th>
      <th scope="col">Return Date</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">System Design</th>
      <td>Nguyen An</td>
      <td>25/11/2026</td>
    </tr>
  </tbody>
</table>
~~~

Test with a screen reader to confirm users can tell which column and row they are reading. Complex multi-header tables require explicit header associations rather than relying on CSS layout alone.

## 4. Testing accessible forms and error messages

Forms are key interaction points in MVC. Controller binding and validation generate errors; the View must present them so users can identify and fix mistakes.

### 4.1. Labels and instructions

Every input requires a clear label. Placeholders do not replace labels because they vanish on input and often lack sufficient contrast.

~~~html
<label for="email">Email address</label>
<input
  id="email"
  name="email"
  type="email"
  autocomplete="email"
  aria-describedby="email-help"
/>
<p id="email-help">Use an address you can access.</p>
~~~

Check:

- Labels associate with the right inputs.
- Required fields are communicated via text and appropriate attributes.
- Format hints appear before or attached to the field.
- `autocomplete` uses valid tokens where appropriate.
- Radio/checkbox groups use `fieldset` and `legend` when forming a logical group.

### 4.2. Binding errors to the right fields

When the server returns validation errors, the View should:

- Mark invalid fields with `aria-invalid="true"`.
- Link error messages with `aria-describedby`.
- Display text messages rather than relying solely on red borders.
- Provide an error summary at the top of multi-field forms.
- Allow users to jump from the summary to each corresponding field.
- Retain previously entered valid values.

Example:

~~~html
<label for="email">Email address</label>
<input
  id="email"
  name="email"
  type="email"
  aria-invalid="true"
  aria-describedby="email-error"
/>
<p id="email-error" class="field-error">
  Please enter a valid email address.
</p>
~~~

Test multi-error and cross-field error scenarios. Never attach an error message to an unrelated field merely because it is easier in the template.

### 4.3. Focus after invalid submission

On long forms, when submission fails, keyboard and screen reader users must know errors occurred. Options include:

- Moving focus to the error summary heading.
- Providing anchor links from the summary to each invalid field.
- Moving focus directly to the first invalid field if that is the designed UX.
- Never auto-cycling focus through multiple errors sequentially.

Tests should confirm focus is neither dropped to the top of the document nor stranded on a removed element after server re-rendering.

### 4.4. Testing locale-aware validation

Error messages must match the active language and format. For instance, a date field may follow day/month/year in one locale and month/day/year in another. Do not alter display alone; the server must parse per the defined contract and return consistent errors.

Never branch logic on translated display strings. Use stable error codes such as `EMAIL_INVALID`, then map them to localized messages.

## 5. Testing keyboard navigation and focus management

All critical functionality must be operable by keyboard. A baseline test pass:

1. Reload the page and put the mouse aside.
2. Press Tab to step forward through interactive elements.
3. Press Shift+Tab to step backward.
4. Use Enter to activate links and buttons per their roles.
5. Use Space for buttons and checkboxes per standard behavior.
6. Use arrow keys inside composite widgets such as radio groups or standard menus.
7. Open and close dialogs, menus, and popovers.
8. Verify focus after form submission, navigation, and dynamic updates.
9. Confirm zero keyboard traps exist.

### 5.1. Visible focus indicators

Focus indicators must stand out against every background. Never strip default outlines without providing a clear replacement. Check:

- Focus is never hidden behind sticky headers or footers.
- Focus rings are not clipped by `overflow: hidden` containers.
- Tab order matches logical reading and task flow.
- Disabled controls do not receive focus per design.
- Hidden content is excluded from the focus order.
- Focus never jumps unexpectedly when content updates.

### 5.2. Dialogs and modals

A dialog must:

- Have an accessible name, typically via `aria-labelledby`.
- Include supplementary descriptions when needed.
- Move focus inside the dialog upon opening.
- Contain focus inside the dialog if modal interaction locks the background.
- Support closing via Escape where appropriate.
- Restore focus to the trigger control upon closing.
- Prevent background content from receiving interaction while a modal is active.

Example:

~~~html
<section
  role="dialog"
  aria-modal="true"
  aria-labelledby="confirm-title"
>
  <h2 id="confirm-title">Confirm book deletion</h2>
  <p>This action cannot be undone.</p>
  <button type="button">Cancel</button>
  <button type="button">Delete book</button>
</section>
~~~

The HTML above illustrates role and naming only. A complete modal requires focus management, an inert background, Escape handling, and focus restoration via appropriate UI scripting.

### 5.3. Focus order and reading order

Tab order must follow the task flow. Avoid positive `tabindex` values, which create unpredictable navigation sequences. Generally use only `tabindex="0"` to make a custom control focusable in Tab order and `tabindex="-1"` for programmatic focus without adding to Tab order.

Verify reading order with a screen reader because DOM order and CSS visual order can diverge. Never use CSS `order` to create a visual sequence that contradicts underlying content flow in a way that confuses assistive technology users.

## 6. Contrast, zoom, and reflow

### 6.1. Color contrast

Common WCAG AA contrast thresholds:

| Element | Typical minimum contrast ratio |
|---|---:|
| Normal text | 4.5:1 |
| Large text | 3:1 |
| UI components and meaningful graphics | 3:1 against adjacent colors |

Large text under WCAG generally means at least 18 pt regular or 14 pt bold. Measure actual rendered colors after CSS, opacity, and hover/focus states are applied.

Do not test only default body text on default backgrounds. Check placeholders, disabled states, error states, links, meaningful icons, focus rings, and dark-mode palettes.

### 6.2. Never rely on color alone

An invalid field should not rely solely on a red border; pair it with error text or labeled icons. Charts should not distinguish series by color alone; add labels, line styles, or patterns.

Testing in grayscale or high-contrast mode helps spot color-only signals.

### 6.3. Zoom and reflow

Check:

- Zooming the browser to 200% loses neither content nor functionality.
- Standard content reflows at a 320 CSS px viewport width without forcing two-dimensional scrolling, except where two-dimensional layout is essential (such as data tables or maps).
- Text is not clipped by fixed-height containers.
- Buttons, dialogs, and menus remain usable at enlarged font sizes.
- Content does not overlap when user font sizes increase.
- Zooming is never blocked via viewport meta tags.

WCAG defines distinct criteria for reflow and text resizing; apply them according to content type rather than mechanically to every table or diagram.

### 6.4. Motion and animation

Respect `prefers-reduced-motion` for non-essential animations. Avoid flashing animations that can cause discomfort or trigger seizures. Test with reduced motion both enabled and disabled.

## 7. Testing with screen readers and assistive technology

Automated scans cannot replace real screen reader testing. Choose browser and assistive-technology combinations matching your target audience.

Example test matrix:

| Platform | Suggested assistive technology |
|---|---|
| Windows | NVDA with Firefox or Chrome |
| Windows | JAWS with organization-supported browser |
| macOS/iOS | VoiceOver with Safari |
| Android | TalkBack with Chrome |
| Windows/macOS | Screen magnifier and browser zoom |

You do not need to run every combination on every release. Define representative pairings, test critical flows thoroughly, and expand coverage according to risk.

### 7.1. What to listen for and verify

- Name, role, and state of buttons, links, checkboxes, tabs, and dialogs.
- Heading and landmark navigation.
- Form labels and descriptions announced alongside inputs.
- Errors announced after form submission.
- Loading states and async results announced.
- Hidden content is not read aloud as visible content.
- Icon-only controls expose accessible names.
- Language pronunciation switches accurately when locale changes.

### 7.2. Dynamically updated content

When lists update via AJAX/fetch, screen reader users need timely feedback. Use `role="status"` or `aria-live="polite"` for non-urgent updates, and `role="alert"` for urgent errors needing immediate announcement.

~~~html
<p id="search-status" role="status" aria-live="polite">
  Searching...
</p>
~~~

Once the request completes, update the live region with text such as "Found 12 results." Avoid spamming live regions with rapid updates that flood speech output. Keep the live region container present in the DOM before injecting updated text so assistive technologies detect changes reliably.

## 8. Automated accessibility testing

Useful tools include:

- **axe-core:** catches many issues with accessible names, ARIA, labels, contrast, and structure.
- **Lighthouse:** surfaces select accessibility audits inside browser reports.
- **Pa11y:** runs automated scans against configured URLs or flows.
- **Playwright/Cypress:** drives real browsers, inspects DOM/keyboard behavior, and integrates axe.
- **HTML validator:** catches invalid markup that can break semantics.

Playwright combined with axe-core example:

~~~typescript
import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("book list page has no detected accessibility violations", async ({ page }) => {
  await page.goto("/books");

  const results = await new AxeBuilder({ page }).analyze();

  expect(results.violations).toEqual([]);
});
~~~

This is a starting point. In real applications, configure authenticated contexts, test fixtures, and documented exclusions if false positives arise. Never add exclusions simply to turn the pipeline green.

### 8.1. Limits of automated tests

Automated tools cannot fully evaluate:

- Whether `alt` text is genuinely helpful.
- Whether keyboard flow makes sense for the task.
- Whether screen reader announcements are clear.
- Whether focus jumps feel disorienting.
- Whether translated copy is natural and accurate.
- Whether a dialog is genuinely usable with assistive technologies.

Therefore, scan passes are not accessibility certification. Combine manual testing and real user feedback when products carry high accessibility requirements.

## 9. Localization: locale, language, and region

**Language** identifies the written language; **region** specifies regional variations; **locale** combines language and regional rules for formatting and resource selection.

Examples of BCP 47 locale tags:

- `vi-VN`: Vietnamese in Vietnam.
- `en-US`: English in the United States.
- `en-GB`: English in the United Kingdom.
- `fr-FR`: French in France.
- `ar-EG`: Arabic in Egypt.

Never infer locale solely from IP address—IPs may reflect VPNs, corporate networks, or travel rather than the user's preferred language. Provide an explicit language selector and persist preferences per product policy.

### 9.1. Resolving locale in deliberate priority order

An application might apply this precedence:

1. User-selected locale saved in their profile.
2. Explicit locale stored in a cookie or session.
3. Browser `Accept-Language` header on initial visit.
4. Product default locale.

Exact precedence depends on the product contract. When a user explicitly chooses Vietnamese, do not let the browser header override it back to English on subsequent requests.

### 9.2. Setting document and passage languages

HTML must declare its primary language:

~~~html
<html lang="vi-VN">
~~~

When a passage uses a different language, mark it explicitly:

~~~html
<p lang="en">Please sign in to continue.</p>
~~~

`lang` tells screen readers which pronunciation rules to apply. When locale changes, the View must update the `lang` attribute as well, not merely swap text strings.

## 10. Externalizing messages and avoiding string concatenation

Never hardcode user-facing copy inside Controllers or templates. Place messages in resource bundles under meaningful keys.

Example:

~~~properties
# messages_vi.properties
book.list.title=Danh sách sách
book.empty=Chưa có sách phù hợp.
validation.email.invalid=Vui lòng nhập địa chỉ email hợp lệ.
search.result.count=Tìm thấy {0} kết quả.
~~~

~~~properties
# messages_en.properties
book.list.title=Book list
book.empty=No matching books found.
validation.email.invalid=Enter a valid email address.
search.result.count=Found {0} results.
~~~

Avoid concatenating sentence fragments:

~~~java
String message = "Found " + count + " results";
~~~

Word order and grammar differ across languages. Use message formatting so translations control placeholder placement.

### 10.1. Keep keys stable and contextual

Keys like `book.list.title` or `validation.email.invalid` are easy to search and reuse. Avoid using full Vietnamese or English sentences as keys, since copy edits break references and translation tracking.

Do not reuse one key for words that look identical in one language but carry different meanings in context—for instance, "Open" as a verb (open a document) versus an adjective (status is open) translates differently across languages.

### 10.2. Fallbacks for missing translations

Define locale fallback explicitly—for example, `vi-VN` falls back to `vi`, then to the product default locale. Missing keys in primary locales must be caught in CI or resource completeness tests.

Never let technical keys like `book.list.title` surface in production UIs. Fallbacks keep pages readable, yet must never hide missing translations during development.

## 11. Formatting numbers, dates, times, and currencies

Formatting must reflect both locale and data type. Never manually assemble periods, commas, or currency symbols.

### 11.1. Numbers and percentages

The same numeric value renders differently across locales:

| Locale | Example number |
|---|---|
| `vi-VN` | 1.234.567,89 |
| `en-US` | 1,234,567.89 |
| `de-DE` | 1.234.567,89 |
| `fr-FR` | 1 234 567,89 |

Output can vary with rounding rules and ICU data. Tests must assert formatting under an explicit locale rather than assuming uniform separators.

### 11.2. Dates and times

One instant renders differently across date formats and time zones:

- Store absolute timestamps as `Instant` when representing points on a timeline.
- Use `LocalDate` for time-zone-free calendar dates such as birthdays or scheduled dates.
- Convert timestamps to the user's time zone for display.
- Never parse user-entered dates using the server's default format.
- Test date boundaries across time zones and daylight saving time (DST) transitions.

### 11.3. Currencies

Monetary amounts require both a numeric value and a currency code. Never assume every currency uses two decimal places—currencies vary in minor unit precision.

Use `BigDecimal` or a currency-aware `Money` type; format with `NumberFormat`/`Currency` or equivalent APIs. Never use `double` for money because binary floating-point rounding introduces errors.

### 11.4. Java example with NumberFormat

~~~java
NumberFormat numberFormat =
    NumberFormat.getNumberInstance(Locale.forLanguageTag("vi-VN"));

NumberFormat currencyFormat =
    NumberFormat.getCurrencyInstance(Locale.forLanguageTag("vi-VN"));

String number = numberFormat.format(1234567.89);
String amount = currencyFormat.format(new BigDecimal("1250000"));
~~~

In production code, pass `Locale` from the request context or user preferences instead of hardcoding. When formatting money, set the currency explicitly if the locale alone does not determine the business currency.

## 12. Plurals, choices, and parameterized messages

Not every language follows English pluralization rules. Phrases like `"1 books"` or `"2 book"` indicate naive string assembly.

Use ICU `MessageFormat` or a message formatter supporting `plural`/`select`:

~~~text
{count, plural,
  =0 {No results yet}
  one {# result found}
  other {# results found}
}
~~~

Plural categories depend on language rules; never hardcode `count == 1` logic across locales. Some languages define more plural forms than just singular and plural.

Messages may also vary by grammatical gender or selection context. Use `select` or structured message catalogs instead of concatenating phrases in Controllers.

## 13. RTL, Unicode, and language-aware layouts

Right-to-left (RTL) languages such as Arabic and Hebrew require layouts that adapt reading direction, icon orientation, and mixed RTL/LTR bidirectional text.

### 13.1. Text direction and CSS logical properties

Set `dir="rtl"` on the document or container when required by the locale. Prefer CSS logical properties:

~~~css
.card {
  padding-inline-start: 1rem;
  margin-inline-end: 0.5rem;
  border-inline-start: 2px solid currentColor;
}
~~~

Logical properties adapt cleanly across text directions compared to `padding-left`/`padding-right`. Never mirror every icon blindly; directional navigation arrows may flip, whereas logos or physical-object icons usually stay unflipped.

### 13.2. Mixed strings and bidi isolation

RTL text often embeds LTR order codes, URLs, or phone numbers. Use `<bdi>` or `dir="auto"` to isolate embedded spans:

~~~html
<p>
  Order code:
  <bdi>ORD-2026-00125</bdi>
</p>
~~~

Test strings mixing Arabic, Latin characters, punctuation, and digits to catch misplaced or reversed punctuation.

### 13.3. Unicode and string length

One visible character may span multiple Unicode code points. Never assume `String.length()` matches perceived user characters. When enforcing length limits on names or text, specify whether limits count code points, grapheme clusters, or bytes.

Test with:

- Vietnamese diacritics in both decomposed and precomposed Unicode forms.
- Emojis or characters outside the Basic Multilingual Plane.
- CJK characters.
- Combining accent marks.
- Very long names or strings without spaces.
- RTL text mixed with digits and identifiers.

Never truncate strings by UTF-16 code unit count if splitting a surrogate pair or combining sequence is possible.

## 14. Configuring localization in Spring MVC

Spring MVC resolves localized messages through `MessageSource`. Example setup with `ResourceBundle`:

~~~java
@Configuration
public class I18nConfig {
    @Bean
    public MessageSource messageSource() {
        var source = new ReloadableResourceBundleMessageSource();
        source.setBasename("classpath:messages");
        source.setDefaultEncoding("UTF-8");
        source.setFallbackToSystemLocale(false);
        return source;
    }
}
~~~

Resource files reside on the classpath:

~~~text
src/main/resources/
  messages.properties
  messages_vi.properties
  messages_en.properties
  messages_fr.properties
~~~

`messages.properties` acts as the default bundle. If custom fallback rules are required, configure them explicitly and write tests. Never rely on the server machine's OS locale, as production environments can differ from developer machines.

### 14.1. Resolving locale from requests

For applications relying on `Accept-Language`, `AcceptHeaderLocaleResolver` fits when the client drives locale per request; it does not persist long-term user language switcher choices.

When users can choose and save a locale, use cookie/session or user profile storage per policy. Example using a cookie:

~~~java
@Bean
public LocaleResolver localeResolver() {
    var resolver = new CookieLocaleResolver();
    resolver.setDefaultLocale(Locale.forLanguageTag("vi-VN"));
    resolver.setCookieName("APP_LOCALE");
    resolver.setCookieMaxAge(Duration.ofDays(365));
    resolver.setCookieHttpOnly(true);
    resolver.setCookieSecure(true);
    resolver.setCookieSameSite("Lax");
    return resolver;
}
~~~

Exact builder or setter properties vary across Spring Framework versions—verify your project's API. A locale cookie represents preference only; never use it for authentication or authorization.

### 14.2. Using MessageSource in Controllers

~~~java
@Controller
@RequestMapping("/books")
public class BookController {
    private final MessageSource messages;

    public BookController(MessageSource messages) {
        this.messages = messages;
    }

    @GetMapping
    public String list(
        Locale locale,
        Model model
    ) {
        String title = messages.getMessage(
            "book.list.title",
            null,
            locale
        );

        model.addAttribute("pageTitle", title);
        return "books/list";
    }
}
~~~

In many template engines, messages can be resolved directly in the View. Either way, keep business logic in services and use message resolution strictly for presentation.

### 14.3. Testing locales in Spring MVC

You can test Controllers using MockMvc with an explicit locale:

~~~java
@Test
void rendersVietnameseTitle() throws Exception {
    mockMvc.perform(get("/books").locale(Locale.forLanguageTag("vi-VN")))
        .andExpect(status().isOk())
        .andExpect(model().attribute("pageTitle", "Danh sách sách"));
}
~~~

This test assumes the bundle contains `book.list.title` with the Vietnamese value. Add tests for other locales, fallbacks, missing keys, and cookie/session-selected locales if supported.

## 15. Testing locales and translations across layers

Localization touches multiple MVC layers:

| Layer | What to test |
|---|---|
| View | Translated strings, `lang`/`dir` attributes, formatting, and layout |
| Controller | Locale resolved accurately and passed to View/response |
| Application Service | No concatenated display prose or locale coupling unless domain-required |
| `MessageSource` | Keys complete across supported locales and fallbacks work |
| API | Locale contract, message codes, and `Content-Language` where used |
| Persistence | Stores locale-neutral data; never persists formatted display strings instead of canonical values |

### 15.1. Testing resource bundle completeness

Write tests or CI checks confirming:

- Every key in the default bundle exists in required target locales.
- No referenced keys are missing.
- No placeholders are missing or misnamed.
- Message formats parse cleanly.
- Default values never expose internal key identifiers.
- Critical messages have non-empty translations.

Intentional locale fallbacks may be allowed, provided the fallback list is explicit. Never let missing translations surface first when users see raw keys in production.

### 15.2. Pseudo-localization

Pseudo-localization replaces strings with simulated variants carrying accented characters, brackets, and expanded length. Example:

~~~text
Book list
→ [!! Ɓööķ ļîšţ ——— !!]
~~~

This helps catch:

- Truncated text.
- Undersized buttons.
- Layouts breaking on longer translations.
- Hardcoded strings not externalized.
- Unicode rendering bugs.
- Unhandled RTL layouts.

Pseudo-localization works well in CI or QA environments, though it never replaces linguistic review by translators.

### 15.3. Testing locale-sensitive formatting

Use a representative test dataset:

- Integers, decimals, negative numbers, and large numbers.
- Percentages and currencies with varying decimal places.
- Month boundaries and leap years.
- Timestamps near midnight across time zones.
- DST transitions in applicable regions.
- Invalid dates and inputs violating locale format.
- Plural counts: `0`, `1`, `2`, and locale-specific edge counts.

Do not rely solely on screenshots. Assert formatted values, time zones, locales, and intentional parsing rules.

## 16. Recommended test matrix

Not every page requires every combination of locale, browser, and assistive technology. Prioritize with a risk-based matrix.

| Area | Baseline checks | Deep checks |
|---|---|---|
| All pages | Headings, landmarks, title, `lang`, keyboard | Screen reader and focus order |
| Critical forms | Labels, required flags, errors, input retention | Keyboard-only, screen reader, locale validation |
| Dashboards | Contrast, chart text alternatives, empty/error states | Zoom, high contrast, live updates |
| Content-heavy pages | Reflow, heading hierarchy, link names | 200–400% zoom, long translated strings |
| Default locale | Message bundles, date/number formats | Pseudo-localization and screenshots |
| RTL locales | `dir`, logical CSS, text direction | Mixed bidi text, focus and icon direction |
| Auth flows | Labels, errors, timeout messages | Screen reader, keyboard, localization |
| Checkout/payment flows | Currencies, confirmations, errors | End-to-end locale/currency/timezone and accessibility |

### 16.1. Layering the tests

- **Unit tests:** message formatting, date/number formatters, locale selection policies, validators.
- **Controller tests:** request locale handling, model attributes, error messages, response headers.
- **Template/integration tests:** `lang`/`dir`, label bindings, error summaries, rendered messages.
- **Automated browser tests:** axe scans, keyboard sequences, responsive reflow, locale switching.
- **Manual accessibility tests:** screen readers, keyboard-only navigation, zoom, high contrast.
- **Localization review:** fluent reviewers checking semantics, tone, and terminology.
- **Visual regression:** comparing layouts with long strings and RTL scripts, reviewing diffs in context.

### 16.2. Selecting critical end-to-end journeys

Example user registration journey:

1. Open the form in the Vietnamese locale.
2. Step through all fields via keyboard.
3. Submit with an invalid email to verify errors and focus management.
4. Switch to English and verify labels and errors update.
5. Enter a date in the documented format.
6. Submit successfully and verify confirmation messaging.
7. Verify headings, labels, states, and announcements with a screen reader.
8. Reload and confirm locale preference persists per design.

This single flow exercises View, Controller binding, validation, message resolution, and post-submission state together.

## 17. Common mistakes when testing accessibility and localization

| Symptom | Consequence | Improvement |
|---|---|---|
| Running only Lighthouse and declaring full accessibility | Misses keyboard, content, and screen reader issues | Combine automated scans with manual testing |
| Using placeholders instead of labels | Users lose context while typing | Associate explicit labels with inputs |
| Removing focus outlines | Keyboard users lose track of current position | Design clear focus indicators |
| Using `div` as a button | Missing keyboard support and semantics | Use native `button`/`a` roles |
| Showing errors solely with red borders | Insufficient for many users | Add text messages and error bindings |
| Skipping focus management in modals | Users get lost behind or outside the dialog | Trap focus properly and restore on close |
| Concatenating sentence fragments | Broken grammar across locales | Use parameterized full-sentence message formats |
| Hardcoding date and currency formats | Wrong regional display | Use locale-aware formatters |
| Testing only one language | Misses long-string overflow or RTL bugs | Test multiple locales and pseudo-localization |
| Using server OS locale as user locale | Different environments produce different output | Pass locale explicitly from request/user context |
| Missing fallbacks or translation keys | Raw technical keys exposed in UI | Check resource completeness in CI |
| Omitting `lang` declarations | Screen readers mispronounce content | Set `lang` on `html` and foreign-language spans |
| Hardcoding `left`/`right` CSS in RTL layouts | Layouts mirror incorrectly | Use CSS logical properties |
| Truncating strings by UTF-16 length | Corrupts emojis and combining marks | Enforce limits by grapheme cluster or code point |
| Checking screenshots only | Fails to verify semantics and interaction | Add DOM, keyboard, and screen reader tests |

## 18. Pre-release testing checklist

### Accessibility

- [ ] Headings, landmarks, labels, and table headers are semantic.
- [ ] Links and buttons use proper roles and expose accessible names.
- [ ] Informative images have appropriate `alt` text; decorative images are skipped.
- [ ] All critical tasks can be completed via keyboard.
- [ ] Focus is visible, follows logical order, and is never obscured.
- [ ] Dialogs manage and restore focus properly.
- [ ] Form errors link to fields and include summaries where needed.
- [ ] Loading states, results, and dynamic errors are announced appropriately.
- [ ] Contrast, zoom, reflow, and reduced motion are verified.
- [ ] Manual screen reader checks are run on representative assistive setups.

### Localization

- [ ] UI strings are externalized into resource bundles.
- [ ] All supported locales contain complete keys and placeholders.
- [ ] Locale selection follows a clear policy and persists where designed.
- [ ] HTML declares accurate `lang` and `dir` attributes.
- [ ] Dates, times, numbers, percentages, and currencies use locale-aware formatters.
- [ ] Time zones and DST transitions are handled properly for timestamps.
- [ ] Plurals and selections follow language rules.
- [ ] RTL layouts and mixed bidi strings render properly.
- [ ] Long strings, Unicode, emojis, and combining characters are tested.
- [ ] Locale fallbacks work and missing keys fail CI checks.
- [ ] Pseudo-localization and linguistic reviews are completed.

Testing accessibility and localization is not a cosmetic polish step after the UI is finished. These checks verify that Views can genuinely be perceived, navigated, and understood under diverse real-world conditions; that Controllers and application services pass accurate locales, errors, and data; and that displayed content fits each user's language and region. Integrating them into acceptance criteria and test pipelines early catches semantic, focus, translation, formatting, and layout bugs before they reach users.
