# Email Templates, Notifications, and Multilingual Data with Java Text Blocks

## 1. When Should You Use Text Blocks?

Since **Java 15**, text blocks (triple double quotes `"""`) have been the standard syntax for creating multi-line `String` values. They fit well when an application needs to preserve the layout of **plain-text emails**, **multi-line notifications**, or **localized text/data samples** directly in Java code. Text blocks make message structure immediately visible when reading code, reducing string concatenation with `+` and repeated `\n` escapes.

Example of a simple email:

```java
String message = """
        Xin chào,

        Lịch hẹn của bạn đã được xác nhận.

        Trân trọng,
        Nhóm hỗ trợ
        """;
```

The `message` value contains the exact displayed lines, including blank lines between paragraphs and **one trailing LF (`\n`)**. The mandatory newline right after the opening `"""` does not create a leading blank line; common source indentation is stripped according to text block rules.

**Important limitation:** a text block is only **`String` declaration syntax**, not a full template engine. It **does not** automatically interpolate variables, translate languages, escape HTML/JSON, format dates/times by country, send emails, or validate data. Those tasks belong to Java logic or specialized libraries.

This lesson focuses on three practical applications: composing emails, generating notifications, and managing multilingual content. The featured capabilities remain supported in current Java releases.

## 2. Email Layout: Newlines, Indentation, and Closing Delimiters

Consider these two templates:

```java
String endsWithLineFeed = """
        Hello,

        Your request is approved.
        """;

String noFinalLineFeed = """
        Hello,

        Your request is approved.""";
```

The first template has a value equivalent to `"Hello,\n\nYour request is approved.\n"`, while the second is equivalent to `"Hello,\n\nYour request is approved."`. The difference is the **final LF character**, because the first closing delimiter is on its own line whereas the second is placed right after the period.

The processing order for text block content is: **normalize line terminators to LF → strip incidental indentation/whitespace → process escapes**. Consequently:

- Physical newlines in source code, even if the file uses CRLF on Windows, are normalized to **LF** in the `String` value.
- Indentation used to align source code does not implicitly appear in the email; if meaningful indentation is desired, design content indentation intentionally or emit explicit spaces.
- Extra trailing spaces on lines are normally stripped. The `\s` escape can preserve spaces when a format truly requires them, though plain-text emails should generally not rely on trailing spaces.
- `println(email)` also appends the platform's line terminator; for exact checks, use `email.endsWith("\n")`, `email.length()`, or render LF as visible symbols.

**Emails have multiple parts:** subject, recipients, sender, content type, and attachments are **separate fields** of a MIME/email message. Text blocks are typically used for the **body**; do not bundle protocol headers and addresses into a single text block and treat it as a sendable email.

## 3. Inserting Dynamic Data into Templates

Java **has no built-in interpolation syntax** such as `\${name}` inside text blocks. To substitute variables into content, you can use `Formatter` placeholders and `String.formatted(...)` (available since Java 15):

```java
String emailTemplate = """
        Xin chào %s,

        Đơn hàng %s của bạn đã được tiếp nhận.
        """;

String email = emailTemplate.formatted("Linh", "DH-42");
```

`email` has the value:

```text
Xin chào Linh,

Đơn hàng DH-42 của bạn đã được tiếp nhận.
```

And it has a **trailing LF**, because the template's closing delimiter is on its own line. `Formatter` rules must be understood accurately:

- `%s` consumes arguments in the order passed; if arguments are missing, Java may throw `MissingFormatArgumentException`.
- `%1$s`, `%2$s` specify explicit argument positions, which is useful when different translations need to **reorder information**.
- `%%` represents a literal percent sign in a **format template**; for instance, `"Giảm 20%%".formatted()` produces `"Giảm 20%"`.
- `formatted` **does not translate content automatically**. It uses `Formatter` rules and the default locale for locale-sensitive conversions; for numbers, currencies, or dates/times, specify an explicit `Locale` and use appropriate formatting APIs.

Positional placeholder example, just an illustrative snippet that can be placed inside a Java method:

```java
String vi = "Đơn %2$s của %1$s đã xác nhận.";
String en = "%1$s: order %2$s confirmed.";
System.out.println(vi.formatted("Linh", "DH-42"));
System.out.println(en.formatted("Linh", "DH-42"));
```

The two lines are `Đơn DH-42 của Linh đã xác nhận.` and `Linh: order DH-42 confirmed.`, respectively. Changing placeholder order does not alter the order of the arguments passed in.

**Do not mix template syntaxes:** `%s` belongs to `Formatter`; `{0}` belongs to `MessageFormat`. You cannot pass a `{0}` template to `formatted` and expect it to be substituted automatically.

## 4. In-App Notifications, Push, and SMS

Text blocks are also useful for multi-line notifications:

```java
String notificationTemplate = """
        Giao dịch %s đã hoàn tất.
        Số tham chiếu: %s
        """;
```

However, not every channel displays newlines the same way. A push notification may be truncated, SMS length limits depend on encoding and carrier segmentation, while an in-app notification can preserve multi-line layout. Therefore, treat **title**, **preview/summary**, and **body** as separate content fields when product requirements differ.

A single-line template for a banner or push notification can simply be a regular string literal:

```java
String shortNotice = "Đơn %s đã được xác nhận.".formatted("DH-42");
```

Choose a text block only when multi-line layout improves readability and maintainability. A text block produces a string value; actually **delivering** it via push, SMS, email, or UI rendering still requires the corresponding API/channel.

For user-supplied input, validate length limits and permitted characters, especially in subjects or single-line fields. Never let uncontrolled CR/LF values break layout or get injected directly into email headers.

## 5. Using `Locale` to Select Translations, Not Auto-Translate

`Locale` describes language/region conventions, such as `Locale.forLanguageTag("vi-VN")` and `Locale.ENGLISH`. A text block **does not automatically know** whether a user prefers Vietnamese or English. The application must choose the corresponding content.

For a small program, you can keep templates keyed by language code in a `Map`:

```java
String vietnamese = """
        Xin chào %s,
        Lịch hẹn %s đã được xác nhận.
        """;

String english = """
        Hello %s,
        Appointment %s is confirmed.
        """;
```

These are two **separate** templates, not automatic translation by Java. When supporting multiple languages, manage translations with versioning, reviewers, message keys, fallback policies, and per-language testing.

Use `locale.getLanguage()` to select `vi` or `en` matching this two-language example. If a product distinguishes regional variants like `pt-BR` and `pt-PT`, you need a selection strategy based on the **full language tag**, rather than language code alone.

**Locale-aware formatting is a separate responsibility:** the same `LocalDate`, `BigDecimal`, or currency amount may require different presentation. Use `DateTimeFormatter`, `NumberFormat`, or locale-aware formatting APIs instead of hardcoding date, number, or currency separators into text blocks. Phrasing in each language also requires translators or a translation management system.

## 6. Complete Example: Vietnamese/English Emails and Notifications

The following program uses **Java 15+** with no external library dependencies. It keeps subject, email body, and notification separate, selects translations by `Locale`, inserts data with `formatted`, and renders newline characters as literal `\\n` for easy comparison. The ISO date value is fixed sample data so stdout remains deterministic across environments.

Save to file **`MessageTemplateDemo.java`** (UTF-8 source):

```java
import java.util.Locale;
import java.util.Map;

public class MessageTemplateDemo {
    static final class Templates {
        final String subject;
        final String email;
        final String notification;

        Templates(String subject, String email, String notification) {
            this.subject = subject;
            this.email = email;
            this.notification = notification;
        }
    }

    private static final Map<String, Templates> CATALOG = Map.of(
        "vi", new Templates(
            "Xác nhận lịch hẹn %s",
            """
                Xin chào %s,

                Lịch hẹn %s đã được xác nhận.
                Ngày: %s

                Trân trọng,
                Nhóm hỗ trợ
                """,
            "Lịch hẹn %s đã được xác nhận."
        ),
        "en", new Templates(
            "Appointment %s confirmed",
            """
                Hello %s,

                Appointment %s is confirmed.
                Date: %s

                Regards,
                Support team
                """,
            "Appointment %s is confirmed."
        )
    );

    private static void render(Locale locale) {
        Templates selected = CATALOG.getOrDefault(
                locale.getLanguage(), CATALOG.get("en"));
        String bookingId = "A42";
        String dateIso = "2026-11-08";
        String subject = selected.subject.formatted(bookingId);
        String body = selected.email.formatted("Linh", bookingId, dateIso);
        String notice = selected.notification.formatted(bookingId);

        System.out.println("language=" + locale.getLanguage());
        System.out.println("subject=" + subject);
        System.out.println("body=" + body.replace("\n", "\\n"));
        System.out.println("notification=" + notice);
    }

    public static void main(String[] args) {
        render(Locale.forLanguageTag("vi-VN"));
        render(Locale.ENGLISH);
    }
}
```

In the directory containing the file:

```bash
javac -encoding UTF-8 MessageTemplateDemo.java
java MessageTemplateDemo
```

**Exact stdout** (each `\\n` in the `body=` line is **two visible characters**, backslash and `n`, produced by `replace` so the actual LFs in the body can be observed):

```text
language=vi
subject=Xác nhận lịch hẹn A42
body=Xin chào Linh,\n\nLịch hẹn A42 đã được xác nhận.\nNgày: 2026-11-08\n\nTrân trọng,\nNhóm hỗ trợ\n
notification=Lịch hẹn A42 đã được xác nhận.
language=en
subject=Appointment A42 confirmed
body=Hello Linh,\n\nAppointment A42 is confirmed.\nDate: 2026-11-08\n\nRegards,\nSupport team\n
notification=Appointment A42 is confirmed.
```

This output is designed to distinguish **actual LFs** inside the email body from the newlines added by `println` at the end of each log line. For a locale not in `CATALOG`, `getOrDefault` selects the English template per the example's fallback policy. That is an **application decision**, not an automatic translation feature of `Locale`.

You can change subject, body, or notification individually or add language codes without modifying the rendering logic. In a real system, replace the sample values with validated data and the user's configured locale.

## 7. When Multilingual Content Grows Beyond the Example

Hardcoded text blocks fit a small, stable set of developer-managed templates. When there are many translated strings or an independent localization workflow, `ResourceBundle` and translation files are Java's standard direction.

Example UTF-8 file layout:

```text
src/main/resources/
  messages.properties
  messages_vi.properties
```

`messages.properties` is the base bundle with default content (here English):

```properties
email.subject=Appointment %s confirmed
notice.confirmed=Appointment %s is confirmed.
```

`messages_vi.properties` contains the translation:

```properties
email.subject=Xác nhận lịch hẹn %s
notice.confirmed=Lịch hẹn %s đã được xác nhận.
```

Java usage snippet (illustrative inside a method, requiring both properties files on the classpath):

```java
Locale locale = Locale.forLanguageTag("vi-VN");
ResourceBundle bundle = ResourceBundle.getBundle("messages", locale);
String subject = bundle.getString("email.subject").formatted("A42");
```

Requires `import java.util.Locale;` and `import java.util.ResourceBundle;`. Since Java 9, `PropertyResourceBundle` reads properties files as UTF-8 by default (with fallback when bytes are not valid UTF-8). Therefore, writing accented Vietnamese directly in UTF-8 works seamlessly in Java 15+.

Key considerations when designing translations:

- Keys like `email.subject` should be stable and shared across languages; missing keys can cause `ResourceBundle` to throw `MissingResourceException`. Establish a release check for keys.
- Define the base bundle `messages.properties` clearly for fallback; bundle selection also follows `ResourceBundle`'s locale/default-locale lookup rules. Do not assume every missing translation automatically falls back to your intended language.
- `.properties` files do not support Java text block syntax. Multi-paragraph/multi-line emails can be stored in separate UTF-8 template files or managed by the project's chosen template engine; do not paste Java `"""` text blocks into properties files expecting Java to compile them.
- When a language requires reordering variables, use `%1$s`, `%2$s` if using `Formatter`; or use `MessageFormat` with its **own syntax** `{0}`, `{1}` and `Locale`. `MessageFormat` has special single-quote handling rules that must be tested against real translations.
- Plurals, grammatical gender, and forms of address cannot be solved merely by adding more text blocks; they require appropriate translations and language-specific rules.

## 8. Multilingual Data in JSON/HTML: Text Blocks Only Hold Text

Text blocks make **static JSON** easy to read, such as a small catalog:

```java
String catalogJson = """
        {
          "vi": {
            "title": "Đã xác nhận",
            "message": "Lịch hẹn đã được ghi nhận."
          },
          "en": {
            "title": "Confirmed",
            "message": "Your appointment has been recorded."
          }
        }
        """;
```

This is a `String` holding static JSON text; Java **does not automatically parse it, validate its schema, or turn it into a Map**. If you need to read JSON, use a JSON library supported by the project. If JSON values are **dynamic**, do not inject user data directly into `"""{"name":"%s"}""".formatted(userInput)` because `"`, backslashes, or control characters in data can break JSON or alter its meaning. Use a **JSON serializer** to produce valid strings with proper JSON escaping.

For HTML emails, a text block is likewise just a `String` containing markup; `formatted` does not escape `<`, `>`, `&`, or `"` in variables. Untrusted content must be **HTML-encoded for the exact context** (text node, attribute, URL, etc.) or rendered via a template library with appropriate escaping. Do not treat switching to a text block as an injection defense.

Multilingual data should flow through layers with clear responsibilities:

1. **Select language:** user/request language and fallback policy.
2. **Select template:** channel-appropriate message key (email subject, email body, push title/body, SMS).
3. **Format values:** dates, times, numbers, units, and currencies according to locale and domain rules.
4. **Escape for target:** plain text, HTML, JSON, and email headers each have distinct rules.
5. **Send/display:** the application or delivery provider handles MIME, charset, transport, and channel limits.

## 9. UTF-8, Email, and Newline Characters

Java source files can contain Vietnamese characters inside text blocks; use `javac -encoding UTF-8` to ensure consistent file decoding, especially across heterogeneous build environments. When converting a `String` to bytes for writing files or sending payloads, specify the charset explicitly:

```java
byte[] utf8 = email.getBytes(java.nio.charset.StandardCharsets.UTF_8);
```

This only **encodes data into bytes**; it does not build a MIME message or send an email. When actually sending emails, use a supported email library in the project, set the appropriate content type and charset such as `text/plain; charset=UTF-8` for plain-text bodies, and let the library manage MIME/header structure.

Text blocks normalize **physical newlines** to LF. Line endings required by a specific delivery protocol are the responsibility of the protocol/serializer layer; do not arbitrarily replace every `\n` with `\r\n` in templates without knowing the receiving layer's requirements.

If payloads are written to files for other systems to consume, verify both **charset** and **line endings**. Corrupted Vietnamese diacritics usually indicate the wrong encoding; differences between `LF` and `CRLF` are a separate issue, not a Unicode error.

## 10. Common Mistakes and How to Verify

| Symptom | Cause | Resolution |
|---|---|---|
| Email has extra blank lines | Explicit `\n` added alongside physical newlines; or closing delimiter on its own line | Compare value against expected string; check `endsWith("\n")` and inspect control characters |
| Email lines have unexpected indentation | Content indentation exceeds common margin, or tabs and spaces are mixed | Align content and closing delimiter; inspect runtime value |
| `%s` placeholder is not replaced | Forgot to call `formatted`/`String.format` | Invoke formatting with all arguments; test placeholder order |
| `MissingFormatArgumentException` error | Number of placeholders and arguments do not match | Audit `%s`, positional arguments, and `%%` in every translation |
| Output contains literal `\${name}` | Java text blocks do not interpolate variables | Explicitly use `Formatter`, `MessageFormat`, or a template engine |
| Wrong language displayed | Incorrect `Locale` to translation/fallback mapping | Check requested language, keys, and fallback policy |
| Dates and currencies have the same format in every language | Translated text only, forgot locale-aware data formatting | Use `DateTimeFormatter` and `NumberFormat` with the appropriate `Locale` |
| Garbled Vietnamese characters | Mismatch across source, output file, and encoder encodings | Verify UTF-8 across source code, bundles, output, and HTTP/MIME |
| Broken JSON or HTML when inserting values | `formatted` does not escape for the target syntax | Use a JSON serializer / context-aware HTML encoder |
| Email subject or preview has unexpected line breaks | Input data contains control characters | Validate single-line fields before sending/displaying |
| Test inspects only `println` and assumes an extra LF exists | `println` appends a newline itself | Verify `String` via assertions, `length()`, and `endsWith` |

**Testing tip:** for each locale and channel, verify translation existence, placeholder counts, special characters in names/business data, exact trailing LF, length limits, and target-format encoding. Use `String.equals` for fixed templates; for HTML/JSON, verify with the corresponding parser/serializer.

## 11. Guidelines for Application

Text blocks shine when **multi-line layout is part of the content**. `String.formatted` is a concise way to substitute parameters in Java 15+, but it does not replace an i18n framework or escaping. For a small set of stable messages, `Map<language, template>` may suffice; as translations grow, move to `ResourceBundle` or a translation management system and separate content from Java code. Sending emails, push notifications, SMS, or producing JSON/HTML still relies on channel-appropriate APIs and charsets.

**Current official documentation:** [Oracle Java SE 26 — Text Blocks](https://docs.oracle.com/en/java/javase/26/language/text-blocks.html), [Java SE 26 `String.formatted`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html), [Java SE 26 `ResourceBundle`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.html), and [Oracle — UTF-8 properties files since Java 9](https://docs.oracle.com/javase/9/intl/internationalization-enhancements-jdk-9.htm).
