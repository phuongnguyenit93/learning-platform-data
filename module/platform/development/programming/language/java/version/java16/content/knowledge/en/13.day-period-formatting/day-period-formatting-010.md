# Multi-locale testing and CLDR data changes across JDKs

> **Chapter:** Day period formatting  
> **Scope:** Building a testing strategy for locale-dependent formatters—especially the day-period pattern `B`—when applications run across multiple locales and JDK versions. The content focuses on behavioral testing, detecting CLDR data changes, current locale provider configuration, and handling differences before release.

## Learning objectives

After this lesson, you can:

1. Explain why the same formatter can produce different text across locales or JDKs.
2. Design a locale and JDK test matrix for date-time features.
3. Distinguish format contract testing from translation snapshot testing.
4. Detect CLDR data changes when upgrading the JDK.
5. Record runtime and locale provider configurations to reproduce issues.
6. Eliminate dependencies on legacy locale data removed from modern JDKs.

## 1. Why test across multiple locales and JDKs?

`DateTimeFormatter` does not embed all translations and display rules itself. For localized formatters or text-bearing patterns such as `a`, `B`, month names, weekday names, and time-zone names, Java looks up the runtime's locale data.

Results can differ because:

- Two locales use different 12-hour and 24-hour clock conventions.
- Day-period names and interval boundaries differ by locale.
- CLDR data is updated across JDK versions.
- Locale providers or runtime configurations differ.
- A newer JDK's parser may accept or reject text differently than before.

A locale data change can alter displayed strings without any source code change. For parsing, differences can even cause previously accepted inputs to no longer be accepted.

Therefore, testing only on a developer machine or with a single locale is insufficient to evaluate a multilingual application.

## 2. CLDR and locale data in the JDK

CLDR (Common Locale Data Repository) is a locale data repository maintained by the Unicode Consortium. This data includes conventions for formatting dates, times, numbers, currencies, language names, regions, time zones, and related text.

The JDK integrated CLDR earlier, and CLDR became the default locale data source starting in JDK 9 under JEP 252. APIs such as `DateTimeFormatter`, `NumberFormat`, and many APIs in `java.text`/`java.util` use the runtime's locale data.

### CLDR changes across JDK versions

Oracle JDK publishes the CLDR version bundled with each JDK release line. The table below illustrates useful milestones when analyzing changes:

| JDK release | CLDR version |
| --- | --- |
| JDK 16 | CLDR 38 |
| JDK 17 | CLDR 39 |
| JDK 21 | CLDR 43 |
| JDK 23 | CLDR 45 |
| JDK 25 | CLDR 47 |
| JDK 26 | CLDR 48 |
| JDK 27 | CLDR 48.2 |

Updates within the same JDK release line typically use the same CLDR version unless vendor release notes state otherwise. Other JDK vendors may package or update data differently; verify the actual distribution rather than inferring solely from the Java version number.

Java 16 is the milestone that introduced the day-period pattern `B`, but end-of-life JDK 16 should not be used as a modern production runtime. When testing upgrades, run on JDKs still supported by your organization or vendor.

### What can change?

For `DateTimeFormatter`, for example:

- Text for `B` or `BBBB` may be updated.
- Boundaries between day periods may shift according to CLDR.
- Month names, weekday names, time zones, and number spellings may change.
- Localized `FormatStyle` patterns may change separators or component order.
- A string that previously parsed may no longer match updated locale data.

Do not treat a locale text change as a JDK bug by default. First determine whether the product commits to an exact string or only to meaning and usability.

## 3. Current locale providers

The JDK uses locale providers to obtain data for formatting services and names. The providers documented by modern Oracle JDK include:

| Provider | Role |
| --- | --- |
| `CLDR` | Data from the Unicode Common Locale Data Repository |
| `SPI` | Locale services installed by an application or library via the Service Provider Interface |
| `HOST` | Certain OS locale customizations; support level depends on the JDK and platform |

When `java.locale.providers` is not configured, current default behavior is equivalent to `CLDR`. When configured, the provider list is consulted in the declared order.

Example inspecting runtime configuration:

```java
import java.util.Locale;

System.out.println("Java version: " + Runtime.version());
System.out.println("Vendor: " + System.getProperty("java.vendor"));
System.out.println("Locale providers: "
        + System.getProperty("java.locale.providers", "<default>"));
System.out.println("Default FORMAT locale: "
        + Locale.getDefault(Locale.Category.FORMAT));
```

The value `<default>` here means the application did not set the property; it does not mean no provider exists. On modern JDKs, the default is CLDR.

### Provider configuration must be set at startup

`java.locale.providers` is read and cached when the `LocaleServiceProvider` class is initialized. If an application needs a custom provider order, configure it on the JVM launch command:

```bash
java -Djava.locale.providers=CLDR -jar application.jar
```

`CLDR` is the default, so the example above only illustrates passing the configuration explicitly. Do not call `System.setProperty()` after the application has already initialized locale services expecting to change the provider order; that is not guaranteed to take effect.

In multi-locale testing, prefer passing `Locale` explicitly to formatters. Only configure a custom provider when it is genuinely part of the product environment under test.

### Do not rely on legacy providers

JDK 23 removed the legacy `JRE` locale data (also known by the name `COMPAT`). If an application still includes `JRE` or `COMPAT` in `java.locale.providers`, that configuration no longer provides old compatibility data on JDK 23 and later.

Do not add `JRE`/`COMPAT` as a workaround for new tests or production. If the product must preserve a specific display string, define the pattern and content as part of the product contract, or manage custom data via the supported SPI mechanism after evaluating deployment scope.

## 4. Building the locale matrix to test

You do not need to run every locale known to the JDK. Select a set of locales based on product commitments and risk-prone behavior groups.

Example for a supported product:

| Locale | Testing goal |
| --- | --- |
| `vi-VN` | Vietnamese text and locale time conventions |
| `en-US` | Common 12-hour clock conventions |
| `en-GB` | Comparing the same language across a different region |
| `fr-FR` | Another language with distinct text rules |
| `ar-EG` | Locale that may have a different script and numbering rules |

This list is only an example. Choose locales based on real users, markets, product content, and support requirements.

### Checking locales supported by the runtime

You can inspect locales published by the runtime:

```java
import java.util.Arrays;
import java.util.Locale;

Locale requested = Locale.forLanguageTag("vi-VN");
boolean listed = Arrays.asList(Locale.getAvailableLocales())
        .contains(requested);

System.out.println("Locale listed: " + listed);
```

A locale appearing in this list does not guarantee that every service has complete names or text patterns for it. Locale services can fall back along candidate locales. Therefore, directly test the features your application uses.

### Data groups to cover

- Primary and secondary product locales.
- Locales using 12-hour and 24-hour clocks.
- Locales with flexible day periods.
- Locales that may fall back to AM/PM display.
- Locales with different scripts or writing systems if supported by the product.
- Locales with numbering system or calendar extensions if the application uses them.

## 5. Building the JDK matrix to test

Select JDKs based on the application's support matrix and upgrade roadmap. One example for a project migrating from an older runtime to newer LTS lines:

| Environment | Role |
| --- | --- |
| Current production JDK | Baseline for comparing behavior |
| Next approved LTS JDK | Verify compatibility before upgrading |
| Latest LTS JDK supported by the organization | Check locale and new runtime changes |
| Newer JDK under evaluation | Detect changes early before moving to production |

If historical analysis is needed, you can retain JDK 16 results to understand changes since `B` was introduced. Do not continue maintaining JDK 16 as a deployment target if it is no longer within support policy.

### Locale × JDK matrix

Example:

| JDK / Locale | `vi-VN` | `en-US` | `en-GB` | `fr-FR` |
| --- | --- | --- | --- | --- |
| Production JDK | PASS/Review | PASS/Review | PASS/Review | PASS/Review |
| Next LTS JDK | PASS/Review | PASS/Review | PASS/Review | PASS/Review |
| Latest LTS JDK | PASS/Review | PASS/Review | PASS/Review | PASS/Review |

Each cell should store the test result and actual environment. Mark `Review` when a string differs from the baseline but it is not yet determined whether it is an acceptable update or a product defect.

## 6. Choosing representative times for day periods

To test `B`, do not use only a single mid-afternoon hour. Pick times spread across the day and around boundaries relevant to the product.

Sample dataset example:

```java
import java.time.LocalTime;
import java.util.List;

List<LocalTime> samples = List.of(
        LocalTime.MIDNIGHT,
        LocalTime.of(5, 59),
        LocalTime.of(6, 0),
        LocalTime.of(11, 59),
        LocalTime.NOON,
        LocalTime.of(15, 30),
        LocalTime.of(17, 59),
        LocalTime.of(18, 0),
        LocalTime.of(21, 0),
        LocalTime.of(23, 59)
);
```

These marks are sample inputs for observation, not universal day-period boundaries across all locales. If the product needs to verify specific boundaries, define expectations per supported locale and the corresponding CLDR documentation.

For each time, you should check:

- Formatting with `h:mm B`.
- Formatting with `h:mm BBBB` if the UI uses the full form.
- Formatting with `h:mm a` to compare with AM/PM when needed.
- Parsing back the string generated by the formatter itself.
- Checking display across other locales committed by the product.

Do not infer that a locale must return morning at 06:00 or afternoon at 12:00. Boundaries are locale data.

## 7. Testing contracts instead of hard-coding every string

Before writing assertions, classify what the product actually commits to:

| Contract type | Example | How to test |
| --- | --- | --- |
| Behavior | Formatter does not error and produces text | Assert non-blank |
| Round-trip | String generated by formatter parses back to the same time | Format then parse with the same formatter |
| Locale | Request uses the selected locale | Pass locale explicitly, verify input locale |
| Exact display | Specific phrasing must appear per design | Snapshots/expected text managed per environment |
| Business logic | Shift starts at 06:00 | Test separate domain rule, do not derive from `B` |

For day-period formatters, general functional tests should prioritize:

- Non-empty output.
- The same formatter and locale can parse back the formatted data.
- Important hour/minute fields are preserved.
- Product-supported locales do not throw unexpected exceptions.

Do not assert that:

- Every locale must have distinct morning, afternoon, evening, and night labels.
- `B` output must equal a fixed English or Vietnamese phrase.
- `BBBB` is always longer than `B`.
- Every JDK must produce byte-for-byte identical strings.

### JUnit example: round-trip by locale

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import org.junit.jupiter.api.Test;

class DayPeriodLocaleTest {
    @Test
    void formatsAndParsesForEachSupportedLocale() {
        Locale[] locales = {
                Locale.US,
                Locale.UK,
                Locale.forLanguageTag("vi-VN"),
                Locale.forLanguageTag("fr-FR")
        };
        LocalTime original = LocalTime.of(15, 30);

        for (Locale locale : locales) {
            DateTimeFormatter formatter =
                    DateTimeFormatter.ofPattern("h:mm B", locale);

            String text = formatter.format(original);
            LocalTime parsed = LocalTime.parse(text, formatter);

            assertFalse(text.isBlank(), locale.toLanguageTag());
            assertEquals(original, parsed, locale.toLanguageTag());
        }
    }
}
```

This test verifies the format/parse contract for sample locales on the running JDK. In CI, run the same test across each target JDK to detect runtime differences.

### Testing multiple times

Expand tests with a list of representative hours, including midnight, early morning, noon, afternoon, and evening. Use the same input list across all JDKs for reproducible behavioral comparison.

If the application accepts user-entered strings, add tests for:

- Valid strings produced by the current formatter.
- Wrong-locale strings.
- Conflicting hour and day period.
- Legacy strings stored from earlier application versions, if the system ever stored localized text.

Do not turn localized strings into a new storage format. If such historical data exists, establish a clear migration plan.

## 8. When are output snapshots needed?

Snapshots are useful when display content is part of a product contract, for example:

- Strings on invoices or downloadable user documents.
- Notifications with legal requirements or approved wording.
- UI designs requiring exact punctuation, spacing, or component order.
- Systems needing to detect translation changes before release.

Snapshots should not be used to treat every locale difference as an automatic failure. A changed string may be a valid CLDR update.

### Snapshot review process

1. Generate snapshots per locale and baseline JDK.
2. Store metadata alongside the snapshot: vendor, runtime version, locale, provider order, and pattern.
3. When upgrading the JDK, generate new snapshots under the same input conditions.
4. Diff content changes and classify each change.
5. Confirm with product/localization teams if changes affect user experience.
6. Update snapshots only after differences are approved.

Example review table:

| Locale | Baseline | New JDK | Conclusion |
| --- | --- | --- | --- |
| `en-US` | `3:30 PM` | `3:30 PM` | Unchanged |
| `en-US` with `B` | Baseline string | New string | Review day-period content |
| `vi-VN` | Baseline string | New string | Review translation and context |

Values in the table only illustrate how to organize reviews; they are not guaranteed JDK outputs.

### Do not auto-update snapshots when tests fail

Do not use an “accept all changes” mode immediately after a JDK upgrade. First examine whether changes affect:

- Linguistic meaning.
- Ability to parse legacy data.
- UI width and line wrapping.
- API contracts or file formats.
- Content already saved or shared by users.

If the difference is purely a display translation update suited to the new locale data, update snapshots after review. If the change breaks a product contract, handle it in a custom formatting layer or adjust product data.

## 9. Recording environment info to reproduce failures

When a test fails, log at minimum the following details:

- `Runtime.version()`.
- `java.vendor`.
- `java.vm.name`.
- `java.locale.providers` if set.
- `Locale.getDefault(Locale.Category.FORMAT)`.
- Actual input locale of the formatter.
- Pattern or `FormatStyle` used.
- `ZoneId` if formatting a zoned instant.
- Input time value and output text.

Diagnostic helper example:

```java
import java.time.ZoneId;
import java.util.Locale;

static void logLocaleEnvironment(Locale requestedLocale, ZoneId zone) {
    System.out.println("Runtime: " + Runtime.version());
    System.out.println("Vendor: " + System.getProperty("java.vendor"));
    System.out.println("VM: " + System.getProperty("java.vm.name"));
    System.out.println("Provider order: "
            + System.getProperty("java.locale.providers", "<default>"));
    System.out.println("Default FORMAT locale: "
            + Locale.getDefault(Locale.Category.FORMAT));
    System.out.println("Requested locale: " + requestedLocale.toLanguageTag());
    System.out.println("Zone: " + zone);
}
```

There is no public, stable system property across all vendors that returns the exact CLDR version in use. For Oracle JDK, you can cross-reference the JDK release line with the CLDR version table in the `LocaleServiceProvider` documentation. For other vendors, consult vendor release notes.

Do not rely on reflection into internal classes such as `sun.util.locale.provider.*` to read the CLDR version. That is an internal implementation detail, not a stable public API.

## 10. Checking locale provider configuration

In CI and production, verify that the application does not accidentally depend on a custom provider setting on a developer's machine.

### Current default

On modern Oracle JDKs, the default provider is CLDR. If `java.locale.providers` is unset, you can log `<default>` and check against the runtime documentation.

If the application actively sets a provider order:

```bash
java -Djava.locale.providers=CLDR -jar application.jar
```

Set the property on the command line or in the container/service JVM configuration. The property is read and cached when locale services initialize; do not change it after the application starts.

### When using a custom SPI provider

Only use `SPI` when the product genuinely owns a custom locale service provider. In that case, test:

- Provider is packaged and discovered properly on the classpath/module path.
- Order `SPI,CLDR` matches intent.
- Provider returns consistent data for the locales it claims to support.
- Fallback behavior to CLDR is tested.
- Each provider release has its own tests and release process.

For typical applications, prefer default CLDR and pass locales explicitly. Do not add a custom provider just to preserve an old snapshot without evaluating maintenance costs.

## 11. Testing JDK upgrades in CI

A pipeline can run the same locale test suite across multiple JDKs:

```mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Build single artifact"]
    B --> C["Select supported JDK matrix"]
    C --> D["Run locale tests on each JDK"]
    D --> E["Save runtime metadata and snapshots"]
    E --> F{"Behavioral tests pass?"}
    F -->|No| G["Block pipeline and analyze failure"]
    F -->|Yes| H["Compare snapshots with baseline"]
    H --> I{"Any text differences?"}
    I -->|No| J["Locale testing passed"]
    I -->|Yes| K["Review differences by locale"]
    K --> L{"Differences acceptable?"}
    L -->|No| M["Adjust product or formatter"]
    L -->|Yes| N["Update snapshots under control"]
    N --> J
```

### Principles for running the matrix

- Use the same artifact and the same input data across JDKs if the goal is runtime comparison.
- If building separately per JDK, record build tool and dependency differences.
- Pass locales explicitly in tests.
- Do not let `HOST` or the CI agent's default locale alter outputs unintentionally.
- Save separate reports for each JDK/vendor.
- Run tests on the actual runtime that production will use, not just the compiler JDK.

Example Maven/Surefire configuration that can run in separate JDK jobs:

```bash
mvn -B clean verify
```

This command needs to run once per job with `JAVA_HOME`/toolchain pointing to the respective JDK. Specific matrix configuration depends on the project's CI system.

## 12. Handling changes during JDK upgrades

When locale tests change after an upgrade, proceed in order:

1. Confirm vendor, runtime version, and provider order of both environments.
2. Confirm identical locale, pattern, `ZoneId`, and input data.
3. Determine whether the difference comes from CLDR, provider, default locale, or application code changes.
4. Check whether the change affects formatting, parsing, or both.
5. Check whether stored data contains localized strings or only canonical temporal types.
6. Classify the difference as a valid update, regression, or contract change.
7. Update tests/snapshots or fix the product according to the reviewed conclusion.

### If legacy localized strings fail to parse

Do not assume a display string from an older JDK will parse reliably on a newer JDK. Locale data can change names, separators, and rules.

Resilient design:

- Store `Instant`, `LocalDate`, `LocalTime`, `LocalDateTime`, or `ZonedDateTime` depending on data semantics.
- If you need to preserve the language used when generating text, store the locale tag as separate metadata.
- Use well-defined patterns/formats when exchanging between systems.
- Parse localized strings only at the UI boundary, where the input locale is known.

If a legacy system has stored localized strings, build a migration with sample data and explicit rules. Do not switch JVM-wide locale providers to dodge parse errors.

## 13. Pre-release checklist

| Item | Question to confirm |
| --- | --- |
| JDK | Tested on all supported production JDKs? |
| Vendor | Runtime vendor and version recorded? |
| CLDR | Locale data differences evaluated between baseline and new JDK? |
| Locale | All product-committed locales covered? |
| Provider | No dependency on unsupported provider configurations? |
| Legacy | `JRE`/`COMPAT` removed from modern configurations? |
| Day period | Representative times and relevant boundaries tested? |
| Parse | Tests for valid strings, wrong locale, and conflicts included? |
| Snapshot | Every text difference reviewed before updating? |
| Metadata | Logs include runtime, locale, provider, pattern, and zone? |
| Storage | Database/API stores canonical temporal types instead of localized text? |
| CI | JDK × locale matrix runs automatically and saves reports? |

## 14. Hands-on exercises

### Exercise 1 — Create a locale matrix

Select four locales your application needs to support. Format the same `LocalTime` with `h:mm a`, `h:mm B`, and `h:mm BBBB`. Record differences on the current JDK.

### Exercise 2 — Compare JDKs

Run the same test suite on two JDK lines supported by your organization. Save vendor, runtime version, provider order, and output for each locale. Classify differences.

### Exercise 3 — Round-trip testing

Write JUnit format/parse tests for multiple locales and multiple times. Verify time data is preserved without requiring identical translated strings across JDKs.

### Exercise 4 — Snapshot review

Create a snapshot for one locale. Switch JDKs, create a new snapshot, and identify which changes are locale data updates and which are product bugs.

### Exercise 5 — Provider check

Run the application with the default provider configuration. Inspect runtime logs and `java.locale.providers`; confirm tests do not rely on the legacy `JRE`/`COMPAT` provider.

### Exercise 6 — Storage design

A system stores the string `3:30 in the afternoon` in a database and parses it back after a JDK upgrade. Propose a storage and migration design to avoid depending on locale data.

## Official documentation

- [Java SE 27 — `LocaleServiceProvider`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/spi/LocaleServiceProvider.html) — current providers, `java.locale.providers` configuration, when the property is read, and CLDR table by JDK.
- [Java SE 25 — Internationalization Overview](https://docs.oracle.com/en/java/javase/25/intl/internationalization-overview.html) — CLDR as default locale data and the `CLDR`, `HOST`, `SPI` providers.
- [JEP 252 — Use CLDR Locale Data by Default](https://openjdk.org/jeps/252) — CLDR became default locale data in JDK 9.
- [Oracle JDK Migration Guide — Migrate Away From the COMPAT Locale Data Provider](https://docs.oracle.com/en/java/javase/23/migrate/preparing-migration.html) — legacy `JRE`/`COMPAT` provider removed in JDK 23.
- [Oracle JDK Migration Guide — Be Aware of Changes to Locale Data](https://docs.oracle.com/en/java/javase/25/migrate/migrating-jdk-8-later-jdk-releases.html) — locale data differences and impact on formatting/parsing.
- [Unicode CLDR — Releases](https://cldr.unicode.org/index/downloads) — CLDR release info and data changes.

**Guiding principle:** Test across a JDK and locale matrix, pass locales explicitly, record runtime/provider details, review snapshots when CLDR data changes, and store times using standard temporal types. Use current CLDR; do not rely on removed legacy providers.
