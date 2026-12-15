# Identifying Behavioral Changes in Locale, Time Zones, and Data Formatting from Release Notes

> **Module:** `JAVA_VERSION_JAVA24` · **Chapter:** Standard Library Additions.
>
> **Objective:** read release notes to detect **behavioral** changes in standard APIs related to `Locale`, `java.time`, `TimeZone`, `DateTimeFormatter`, `NumberFormat`, `Currency`, and numeric formatting; determine the **CLDR** and **IANA tzdb** versions bundled in a specific JDK build; and design upgrade tests from Java 24 to current JDKs without relying on legacy workarounds.

**Conclusions valid as of 2026-11-29:** JDK 24 shipped with **CLDR 46** and **IANA tzdata 2024b**, though patch updates within the JDK 24 line updated time-zone data (**24.0.1: 2025a; 24.0.2: 2025b**). Moving forward, JDK 25 uses **CLDR 47**, JDK 26 uses **CLDR 48**, and JDK 27 uses **CLDR 48.2**; JDK 27 updates already include **tzdata 2026e**. These updates can alter **display strings, first day of week, number parsing, and regional offsets at an instant** without breaking compilation.

**Do not** assume `DateTimeFormatter.ofLocalizedDate(...)`, `NumberFormat.getCurrencyInstance(...)`, or `ZoneId` will always emit the **exact same bytes across every JDK release**. For inter-system data exchange, use explicit machine-readable contracts; for user-facing display, pass the proper locale while accepting and testing valid CLDR updates.

## 1. Why Standard Library Release Notes Matter

A Java upgrade involves at least three dimensions of compatibility:

| Type | Question | Example |
| --- | --- | --- |
| **Source compatibility** | Does Java source still compile? | Still able to call `DateTimeFormatter.ofLocalizedDate` |
| **Binary compatibility** | Do previously built classes still load/link? | Java 24 app still starts on the newer JVM |
| **Behavioral compatibility** | Does the same operation produce equivalent results? | Time-zone names, number grouping separators, date strings, or DST schedules change |

This lesson focuses on **behavioral compatibility**. Frequently updated data (languages, number conventions, currency symbols, DST policies) **is not an immutable part of Java source code**. It is supplied by the JDK/runtime and can change from version to version:

```text
                        Java application
                               │
          ┌────────────────────┼────────────────────┐
          │                    │                    │
     Locale/CLDR          IANA tzdb            JDK implementation
     languages, patterns  region rules         parsing/rounding,
     formats, dates       & DST history        timezone detection
          │                    │                    │
          └────────────────────┼────────────────────┘
                               │
                    Display strings / parse results
                               │
                       Tests + business impact
```

A release note tagged `core-libs/java.util:i18n`, `core-libs/java.time`, or `core-libs/java.text` can affect the **business correctness** of invoices, bookings, deadlines, reports, or API integrations even without adding a single class or method.

## 2. Distinguishing CLDR, tzdb, Unicode, and the Operating System

| Source | What It Defines | Typical Affected APIs |
| --- | --- | --- |
| **Unicode CLDR** (*Common Locale Data Repository*) | Date/time patterns, number separators, weekday/language/region names, currency symbols, time-zone display names, locale week conventions | `Locale`, `NumberFormat`, `DateFormat`, `DateTimeFormatter`, `WeekFields` |
| **IANA Time Zone Database (tzdb)** | Zone IDs/aliases and historical/future UTC offsets, DST transitions, government policy changes | `ZoneId`, `ZoneRules`, `ZonedDateTime`, `TimeZone`, `Calendar` |
| **Unicode Character Database** | Character properties, scripts, normalization… | `Character`, `Normalizer`, `Bidi` |
| **OS / container settings** | Default locale/time zone and system configuration files | `Locale.getDefault()`, `ZoneId.systemDefault()`, `TimeZone.getDefault()` |
| **JDK implementation** | Number-to-string algorithms, parser rules, OS-to-zone-ID mapping | `DecimalFormat`, `NumberFormat`, default time-zone detection |

**Why not conflate CLDR and tzdb?** CLDR can change a zone's **display name** or date pattern even when the offset does not change. Conversely, tzdb can change the **actual offset** of an `Instant` in a region without changing display names. Tests must cover **both**.

**Do not** deduce the tzdb version solely from the Java major version. Within JDK 24 itself, build `24+36` and `24.0.2+12` carry different time-zone data. Vendors may also backport or ship tzdb updates on independent schedules.

## 3. Reading Release Notes Systematically to Avoid Missing Changes

When reviewing Oracle/OpenJDK release notes, follow this order:

1. **Identify the exact runtime:** `java --version`, `java.runtime.version`, vendor, OS, architecture, container base image, and application flags.
2. **Read the GA release notes** for the target version — especially `core-libs/java.time`, `core-libs/java.util:i18n`, and `core-libs/java.text`.
3. **Read consolidated/update release notes**, not just GA: `tzdata` in particular changes frequently in Critical Patch Updates (CPUs) or out-of-band patches.
4. Search keywords: `CLDR`, `tzdata`, `IANA`, `timezone`, `TimeZone`, `locale`, `DateFormat`, `DecimalFormat`, `currency`, `parsing`.
5. Record **JDK bug IDs** and change types: new data, behavioral fixes, algorithm changes, removed compatibility flags, OS auto-detection changes.
6. Select tests impacting your product: **formatting**, **parsing**, **zone offsets**, **DST gaps/overlaps**, **first day of week**, and **default locale/timezone**.
7. Distinguish what runs in your **actual deployed runtime** from expectations at GA release date: a single tzdb update can land in multiple Java releases across patching cycles.

**Do not treat release notes as a complete diff of all CLDR changes.** Oracle generally highlights notable items; many more locale deltas reside upstream in Unicode Consortium data. When a product serves multiple markets, test the relevant languages/regions in your own matrix.

## 4. Matrix of Changes Across Java 24–27

| Runtime / Release | Data or Behavior Noted in Release Notes | Observable Impact |
| --- | --- | --- |
| **JDK 24 GA (3/2025)** | **CLDR 46**, **IANA tzdb 2024b** | UAE switches first day of week to Monday; Arabic numbering, date patterns, and time-zone names change; `EST/MST/HST` mapping changes |
| **JDK 24.0.1 (4/2025)** | **IANA tzdb 2025a** | Paraguay moves permanently to UTC−03; Philippines history and aliases updated |
| **JDK 24.0.2 (7/2025)** | **IANA tzdb 2025b** | Adds Aysén region in Chile, affecting DST/offset history |
| **JDK 25 GA (9/2025)** | **CLDR 47** and Debian/Ubuntu default zone detection change | Weekday/day-period/zone names change; prefers `/etc/localtime`, no longer reads `/etc/timezone` |
| **JDK 26 GA (3/2026)** | **CLDR 48**, **IANA 2025b**, `DecimalFormat` update and minus-sign parsing | Iceland week start, Swiss grouping; parses `−` U+2212; some `double` formatting outputs differ |
| **JDK 27 GA (9/2026)** | **CLDR 48.2**, **IANA 2026b**, Windows default zone ID fix | Date names/patterns, Swiss currency; `Asia/Calcutta` may switch to `Asia/Kolkata` |
| **JDK 27.0.1.1 (11/2026)** | **IANA 2026e** per Oracle release notes | 2026 Canadian time-zone policy updates compared to GA |

This table **does not claim every JDK 27 build ships tzdb 2026e**: **27 GA** and **27.0.1.1** carry different data. In operations, verify the **actual runtime**; a `27.0.1` build from another vendor or patch level may differ.

### 4.1. Issues Still Relevant Even Though JDK 24 Is Not a Long-Term Runtime

JDK 24 is a **non-LTS feature release**; use it to understand CLDR/tzdb milestones and establish regression tests. For long-term deployment, choose a maintained JDK/vendor release (e.g., JDK 25 LTS per your support policy) and **focus on behavioral contracts** rather than freezing JDK 24 output as an "immutable standard."

Do not freeze display formatting from an old CLDR version permanently in business specifications. If a string is a **wire protocol**, specify a machine-independent format; if it is **UI**, approve golden snapshot updates in a controlled way after understanding the upstream change.

## 5. JDK 24: What Did CLDR 46 Change?

Oracle documents notable deltas when upgrading from CLDR 45 to **46**:

- The first day of the week in the **UAE** was corrected to **Monday**.
- The default numbering system for **Arabic in non-Arabic-speaking regions** was adjusted.
- Certain date patterns gained a **comma**.
- Certain **time-zone names** changed because CLDR repointed zones to different aliases.

Impacted calls can include:

```java
WeekFields.of(Locale.forLanguageTag("ar-AE")).getFirstDayOfWeek();
DateTimeFormatter.ofLocalizedDate(FormatStyle.FULL)
        .withLocale(Locale.forLanguageTag("en-US"));
NumberFormat.getNumberInstance(Locale.forLanguageTag("ar-GB"));
TimeZone.getTimeZone("Asia/Tokyo").getDisplayName(
        false, TimeZone.LONG, Locale.forLanguageTag("en-US"));
```

This is an **illustrative snippet inside a method** with appropriate imports, not a self-contained file. Choose locale pairs relevant to your product when writing tests: not every CLDR change affects every locale.

### 5.1. Mistake: Snapshot-Testing `FULL` Format as a Machine Standard

If an API uses:

```java
String value = DateTimeFormatter
        .ofLocalizedDate(FormatStyle.FULL)
        .withLocale(Locale.US)
        .format(LocalDate.of(2026, 11, 29));
```

the result is a **human-readable string** driven by CLDR. A new comma, altered weekday name, or different Unicode space can break snapshot tests or custom parsers even though Java is working as designed.

When communicating between services, use:

```java
String wireDate = LocalDate.of(2026, 11, 29).toString();
// ISO-8601 format: 2026-11-29.
```

Send `wireDate` across APIs when the contract is a **calendar date**. When the data is an **absolute point in time**, choose `Instant` in UTC. **Do not** mechanically replace `LocalDate` with `Instant`, as they represent different concepts.

## 6. JDK 24: tzdb 2024b and Short Time-Zone IDs

Oracle notes that mappings in **`ZoneId.SHORT_IDS`** for `EST`, `MST`, and `HST` changed from **fixed UTC offsets** to regional IDs:

| Short ID | `ZoneId.SHORT_IDS` Mapping from JDK 24 (tzdb 2024b) | Risk |
| --- | --- | --- |
| `EST` | `America/Panama` | Differs from a **fixed offset** and carries regional historical rules |
| `MST` | `America/Phoenix` | Easily confused with `America/Denver`, which observes DST across many periods |
| `HST` | `Pacific/Honolulu` | Abbreviations are no substitute for standard regional zone IDs |

The documentation specifically notes: **parsing of the short names "EST", "MST", "HST" is unaffected by this change**. Do not infer from the `SHORT_IDS` map update that every `DateTimeFormatter` parsing those strings changes behavior.

Snippet to inspect mapping values on a specific JDK:

```java
System.out.println(ZoneId.SHORT_IDS.get("EST"));
System.out.println(ZoneId.of("EST", ZoneId.SHORT_IDS));
```

**Do not use short zone IDs in new storage schemas.** For schedules tied to a geographic region, use an **IANA region ID** like `America/Phoenix` or `Asia/Ho_Chi_Minh`. For a fixed offset, use `ZoneOffset.of("-05:00")` if business genuinely requires a fixed offset, rather than using `EST` as an alias.

### 6.1. Obsolete Time-Zone Compatibility Flag

JDK 24 removes the **JDK 1.1** compatibility mapping mechanism for `EST/MST/HST`. The system property **`sun.timezone.ids.oldmapping`** no longer has any effect. Do not instruct learners to enable it:

```bash
# OBSOLETE: do not rely on this flag on JDK 24+.
java -Dsun.timezone.ids.oldmapping=true -jar app.jar
```

Replace with **region IDs** and test specific conversions. Relying on a removed compatibility switch will not fix schedules stored by legacy systems.

## 7. Tzdb Can Change Within the Same JDK Feature Release Line

Published release details:

- **JDK 24 GA:** 2024b.
- **JDK 24.0.1:** 2025a, including Paraguay updates.
- **JDK 24.0.2:** 2025b, adding the **Aysén (Chile)** region.
- **JDK 27 GA:** 2026b.
- **JDK 27.0.1.1:** 2026e per Oracle's patch on 2026-11-17.

Thus, two microservices both reporting `"java.version": "24"` **are not guaranteed to apply the same calendar/time-zone rules**. Record **build/update/vendor**, especially when billing hours, contracts, flight schedules, or shipping timelines.

### 7.1. Checking the Actual Loaded tzdb Version

```java
import java.time.zone.ZoneRulesProvider;

String version = ZoneRulesProvider
        .getVersions("Europe/Paris")
        .lastKey();
System.out.println("TZDB version: " + version);
```

`ZoneRulesProvider.getVersions(zoneId)` is a standard API; with OpenJDK's default **TZDB** provider, keys like **2024b**, **2025b**, **2026e**, etc. reflect the bundled data. **Do not treat printing the version as sufficient to verify all zone IDs** if a custom provider is configured.

An important note: a runtime may have been patched separately with a vendor tzdata tool, causing the actual version to differ from GA release notes. In production, inspect the **image/container/JVM actually running the process**, not just the JDK on the build machine.

### 7.2. Current Offset and History Are Not the Same Concept

```java
ZoneId zone = ZoneId.of("America/Santiago");
Instant moment = Instant.parse("2026-04-05T04:00:00Z");
System.out.println(zone.getRules().getOffset(moment));
```

`ZoneId` represents the **region identity**; `ZoneRules` returns an offset depending on **the instant and the tzdb version**. Never assign an offset like `-04:00` to every timestamp in Santiago simply because that was the offset when the code was written.

## 8. Default Time Zone Depends on More Than Just IANA tzdb

### 8.1. JDK 25: Debian/Ubuntu Uses `/etc/localtime`

JDK 25 release notes (JDK-8345213) describe a change on Debian-based Linux distributions:

- Previously, the JDK's default time-zone lookup could rely on **`/etc/timezone`**.
- Starting in JDK 25, the JDK relies on **`/etc/localtime`**, aligning with modern Debian time-zone management.
- When the two files **disagree**, `TimeZone.getDefault()` may return a different zone after upgrading the JDK.

For example, a Docker image has `/etc/timezone` containing `Asia/Ho_Chi_Minh` while `/etc/localtime` is symlinked to `Etc/UTC`. An app calling `ZonedDateTime.now()` without an explicit zone can get a different result under the **exact same JVM startup flags**.

**Durable approach:** pass an explicit `ZoneId` when business logic requires it:

```java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
ZonedDateTime now = ZonedDateTime.now(businessZone);
```

In tests, use **`Clock.fixed(...)`** so results do not depend on wall-clock time, rather than waiting for special moments on a live clock.

### 8.2. JDK 27: Windows May Change Default Zone ID

JDK 27 fixes JDK-8377013: `TimeZone.getDefault().getID()` on Windows in certain regions may return **the modern IANA name** instead of an outdated alias. The release notes give this example:

```text
Before: Asia/Calcutta
After:  Asia/Kolkata
```

Both IDs may refer to the same calendar/offset rules, yet **string comparisons** or storing the ID as a business key can break. Distinguish:

- **Zone identity/canonical display**: the ID string can change across mapping updates.
- **Offset at an `Instant`**: may remain identical.
- **Instant**: an absolute point in time never shifts merely because a zone alias changed.

Never use `TimeZone.getDefault().getID()` as a country ID, tenant ID, or part of a business key. If you must persist IANA IDs, canonicalize them under a consistent policy and keep ingestion history during migrations.

## 9. JDK 25–27: CLDR Continues Updating Display Formats

### 9.1. JDK 25: CLDR 47

Oracle notes updates involving:

- Australian time-zone names.
- English day-period names.
- Several **European English** variants.
- Time formatting data in certain regions.

These can affect `DateTimeFormatter.ofLocalizedTime(FormatStyle.SHORT)`, `ofLocalizedDateTime`, `DateFormat`, or time-zone names in UIs. To test, compare strings at a **fixed instant** and **fixed `Locale`**, never comparing `now()`.

### 9.2. JDK 26: CLDR 48

Release notes highlight changes:

- First day of the week in **Iceland** corrected to **Sunday**.
- Digit grouping/symbols in **Swiss locales** updated.
- Metazone names for **Turkey/Russia**.
- Formats related to the **Islamic calendar** and several new regions.
- Hour patterns without minutes/seconds may include appropriate literals.

Try:

```java
System.out.println(WeekFields.of(
        Locale.forLanguageTag("is-IS")).getFirstDayOfWeek());
System.out.println(NumberFormat.getNumberInstance(
        Locale.forLanguageTag("fr-CH")).format(1234567.89));
```

**Do not hardcode space characters in snapshots** without checking code points: digit grouping may use a regular space, no-break space, narrow no-break space, or another separator. Differing by a single Unicode code point still breaks string equality and can cause parsing to fail.

### 9.3. JDK 27: CLDR 48.2

Release notes record adjustments to date/time display in `zh_Hant` and `yue`, `fr_CH` grouping for CHF, and names/formats related to **British Columbia** following DST policy changes. **Do not** infer that "all date formats for all languages" changed.

**Important:** `CLDR` can update display region names while **tzdb** updates offsets; watch for both when testing scheduling or invoicing systems.

## 10. JDK 26: Changes to Minus-Sign Parsing and `double` Formatting

### 10.1. Lenient Parsing of `U+2212`

JDK 26 introduces more flexible recognition of the **minus sign `U+2212` (MINUS SIGN)** when parsing numbers with `DecimalFormat`/`CompactNumberFormat`. For a `NumberFormat` supporting `setStrict`, **lenient** mode allows additional symbols per CLDR `parseLenient` data; **strict** mode constrains input further.

```java
import java.text.NumberFormat;
import java.util.Locale;

// Inside a method, on JDK 26+:
NumberFormat nf = NumberFormat.getNumberInstance(Locale.US);
System.out.println(nf.parse("\u22123")); // Under lenient CLDR: -3.
nf.setStrict(true);
```

`NumberFormat.setStrict` entered the API in **JDK 23**, though the specific implementation/provider must support it (the base implementation may throw `UnsupportedOperationException`). **The change emphasized in the JDK 26 release notes is how parsers handle the alternate minus sign**, not the initial introduction of `setStrict`.

**Warning:** even `NumberFormat.parse(String)` can parse a **prefix** of a string without requiring full input consumption. For monetary data or APIs:

```java
import java.text.NumberFormat;
import java.text.ParsePosition;
import java.util.Locale;

String input = "1234.50BAD";
NumberFormat parser = NumberFormat.getNumberInstance(Locale.US);
ParsePosition pos = new ParsePosition(0);
Number value = parser.parse(input, pos);

if (value == null || pos.getIndex() != input.length()) {
    throw new IllegalArgumentException("Invalid number");
}
```

This is a method snippet, not a standalone Java file. For money, choose `BigDecimal` and a dedicated format schema; do not rely on a lenient parser for arbitrary input validation.

### 10.2. `DecimalFormat` Changes How `double` Converts to a String

Starting in **JDK 26**, `DecimalFormat` uses the algorithm used by `Double.toString(double)` and `Formatter`. In rare cases, output can **differ by a few digits** from the previous algorithm.

Oracle cites the example of `double` **`7.3879E20`**, which can format as `738790000000000000000` instead of `738790000000000100000` **under suitable formatting configuration**. Do not claim every `NumberFormat` or every locale prints one of those strings by default.

To assist migration, JDK 26 provides a **temporary compatibility option**:

```bash
# Only use to isolate root causes in tests, NOT as a long-term solution.
java -Djdk.compat.DecimalFormat=true FloatingFormatAudit
```

**Fix formatting contracts** and tests rather than pinning applications permanently to the old algorithm: Oracle explicitly states the compatibility option will only remain for **a few releases**.

When representing exact decimal numbers for currency, **do not pass through `double`**:

```java
import java.math.BigDecimal;

BigDecimal amount = new BigDecimal("1234567.89");
String machineValue = amount.toPlainString(); // 1234567.89
```

`BigDecimal` by itself does not determine currency symbols, decimal scale, or rounding policy. Those rules must belong to the business contract rather than being inferred from CLDR.

## 11. Java 24 Example: Runtime Audit Tool for Locale and tzdb Outputs

The program below **compiles with JDK 24**, uses no preview features, and relies solely on standard APIs. It intentionally prints **actual runtime outputs** rather than asserting fixed values across all JDKs/vendors.

**File:** `LocaleTimezoneAudit.java`

```java
import java.time.*;
import java.time.format.*;
import java.time.temporal.WeekFields;
import java.time.zone.ZoneRulesProvider;
import java.text.NumberFormat;
import java.util.Locale;
import java.util.TimeZone;

public class LocaleTimezoneAudit {
    public static void main(String[] args) {
        System.out.println("java.runtime.version="
                + System.getProperty("java.runtime.version"));
        System.out.println("java.vendor="
                + System.getProperty("java.vendor"));
        System.out.println("locale.providers="
                + System.getProperty("java.locale.providers", "<default>"));
        System.out.println("default.format.locale="
                + Locale.getDefault(Locale.Category.FORMAT));
        System.out.println("default.timezone="
                + TimeZone.getDefault().getID());
        System.out.println("tzdb.Europe/Paris="
                + ZoneRulesProvider.getVersions("Europe/Paris").lastKey());

        System.out.println("shortEST="
                + ZoneId.SHORT_IDS.get("EST"));
        System.out.println("shortMST="
                + ZoneId.SHORT_IDS.get("MST"));
        System.out.println("shortHST="
                + ZoneId.SHORT_IDS.get("HST"));

        LocalDate date = LocalDate.of(2026, 11, 29);
        Instant instant = Instant.parse("2026-11-29T01:00:00Z");
        ZoneId viewZone = ZoneId.of("Europe/Paris");

        String[] tags = {
                "vi-VN", "en-US", "ar-AE",
                "fr-CH", "is-IS", "zh-Hant-TW"
        };

        for (String tag : tags) {
            Locale locale = Locale.forLanguageTag(tag);
            DateTimeFormatter localizedDate =
                    DateTimeFormatter.ofLocalizedDate(FormatStyle.FULL)
                            .withLocale(locale);
            DateTimeFormatter localizedDateTime =
                    DateTimeFormatter.ofLocalizedDateTime(FormatStyle.FULL)
                            .withLocale(locale)
                            .withZone(viewZone);

            NumberFormat number = NumberFormat.getNumberInstance(locale);
            NumberFormat currency = NumberFormat.getCurrencyInstance(locale);

            System.out.println("--- " + tag + " ---");
            System.out.println("firstDay="
                    + WeekFields.of(locale).getFirstDayOfWeek());
            System.out.println("date=" + localizedDate.format(date));
            System.out.println("datetime="
                    + localizedDateTime.format(instant));
            System.out.println("number="
                    + number.format(1234567.89));
            System.out.println("currency="
                    + currency.format(1234567.89));
        }

        System.out.println("machineInstant="
                + DateTimeFormatter.ISO_INSTANT.format(instant));
        System.out.println("machineLocalDate=" + date);
    }
}
```

Run:

```bash
javac --release 24 LocaleTimezoneAudit.java

# Run directly with current runtime settings:
java LocaleTimezoneAudit

# Run with fixed locale/zone for comparison:
java -Duser.language=vi -Duser.country=VN \
     -Duser.timezone=Asia/Ho_Chi_Minh \
     -Djava.locale.providers=CLDR \
     LocaleTimezoneAudit
```

When switching `JAVA_HOME`/PATH, verify **`java --version` of the JVM actually invoked**, not just `javac --version`. You can run the exact same Java 24 bytecode on JDK 25/26/27 when APIs are supported, making it easy to compare **behavioral differences** rather than source differences.

### 11.1. Outputs to Watch

| Line | Category of Change to Look For |
| --- | --- |
| `java.runtime.version`, `java.vendor` | Differs by JDK/update/vendor |
| `default.format.locale` | Differs by OS env, `user.language/country`, container |
| `default.timezone` | Differs by OS detection and `user.timezone` |
| `tzdb.Europe/Paris` | Differs by tzdb update or custom provider |
| `shortEST`, `shortMST`, `shortHST` | Mapping change starting in JDK 24 |
| `firstDay` | CLDR 46 UAE, CLDR 48 Iceland |
| `date`, `datetime` | CLDR templates, punctuation, zone names, day periods |
| `number`, `currency` | Numeral systems, grouping, currency symbols |
| `machineInstant`, `machineLocalDate` | ISO data representation independent of display locale |

**Do not conclude solely from `System.getProperty("java.locale.providers", "<default>")` that CLDR is disabled.** Absence of the property means **the JDK uses its default**, which is `CLDR` on the releases discussed here.

### 11.2. Inspecting Unicode Differences When Strings Look Identical

Two strings can look alike yet differ by a Unicode space or minus character. Print code points to investigate:

```java
static String codePoints(String s) {
    StringBuilder result = new StringBuilder();
    s.codePoints().forEach(cp ->
            result.append(String.format("U+%04X ", cp)));
    return result.toString().trim();
}
```

This helper method can be added to the audit class and is handy when a currency/grouping snapshot fails despite looking "identical" to the eye. Never blindly replace every no-break space with a regular space if your product requires proper international typography.

## 12. Testing DST Gaps and Overlaps Instead of Formatting Only Today's Date

Distinguish:

- **`Instant`**: a point on the UTC timeline, free of DST ambiguity.
- **`LocalDateTime`**: calendar date and wall time, **without time zone or offset**.
- **`ZonedDateTime`**: date/time paired with an **IANA `ZoneId`** and an offset resolved via `ZoneRules`.
- **`OffsetDateTime`**: date/time with an explicit offset, without retaining full regional rules for the future.

Example with `Europe/Paris` (under rules present in JDK 24–27):

```java
import java.time.*;
import java.time.zone.ZoneRules;
import java.util.List;

ZoneId paris = ZoneId.of("Europe/Paris");
ZoneRules rules = paris.getRules();

// Spring-forward: 02:30 normally does not exist.
LocalDateTime gap = LocalDateTime.of(2026, 3, 29, 2, 30);

// Fall-back: 02:30 can correspond to two UTC offsets.
LocalDateTime overlap = LocalDateTime.of(2026, 10, 25, 2, 30);

List<ZoneOffset> gapOffsets = rules.getValidOffsets(gap);
List<ZoneOffset> overlapOffsets = rules.getValidOffsets(overlap);

System.out.println("gap valid offsets=" + gapOffsets);
System.out.println("overlap valid offsets=" + overlapOffsets);
```

Hands-on observation: under the current tzdb, a **gap** can have **0 offsets** and an **overlap** can have **2 offsets**. These counts **are not invariants across all countries or future years**: governments can alter DST policies, and newer tzdb releases will reflect them.

**Do not call `LocalDateTime.atZone(zone)` unconsciously for sensitive appointments:** the API applies built-in rules to resolve gaps/overlaps; business rules may require prompting the user to pick an offset or rejecting invalid local times. Store the IANA `ZoneId`, local time, chosen offset (when appropriate), and/or an `Instant` once the appointment is confirmed.

## 13. Locale Defaults, System Properties, and SPI

JDK 24 and newer use CLDR as the **default locale data provider**. Supported providers include:

- **`CLDR`**: locale data bundled in the JDK.
- **`HOST`**: can read the user's OS settings; depends on OS/JDK.
- **`SPI`**: locale service implementations supplied by applications/modules.

Can be configured **at startup**:

```bash
# Default / explicit CLDR:
java -Djava.locale.providers=CLDR -jar app.jar

# Prefer SPI first when controlled custom formatting is needed:
java -Djava.locale.providers=SPI,CLDR -jar app.jar
```

The `java.locale.providers` property is cached when Java initializes locale service providers. **Do not** expect `System.setProperty("java.locale.providers", "...")` at runtime to change the overall provider order.

**In particular, do not use legacy workarounds:** the **`COMPAT`** provider (formerly aliased `JRE`) was removed from the JDK in **JDK 23**. Setting `java.locale.providers=COMPAT,CLDR` cannot restore JDK 8 numbers/patterns on Java 24–27. Migrate to CLDR, explicit patterns, or a properly managed custom `LocaleServiceProvider`.

### 13.1. Format Locale and Display Locale Can Differ

```java
Locale display = Locale.getDefault(Locale.Category.DISPLAY);
Locale format  = Locale.getDefault(Locale.Category.FORMAT);
```

- `DISPLAY` is used for UI labels showing country/language names.
- `FORMAT` is used for formatting dates, times, and numbers.

An OS user may choose different values for these two categories. `Locale.getDefault()` is insufficient context for multi-tenant applications. When rendering invoices, emails, or tenant-specific APIs, **pass the recipient's explicit `Locale`** to the formatter.

### 13.2. Specifying `Locale` Does Not Choose `ZoneId`

```java
Locale locale = Locale.forLanguageTag("vi-VN");
ZoneId zone = ZoneId.of("America/Vancouver");

String human = DateTimeFormatter.ofLocalizedDateTime(FormatStyle.LONG)
        .withLocale(locale)
        .withZone(zone)
        .format(Instant.parse("2026-11-29T01:00:00Z"));
```

This is completely valid: displaying **Vancouver local time in Vietnamese**. Locale governs phrasing/formatting conventions; zone governs local time/offset. **Do not** assume `vi-VN` implies `Asia/Ho_Chi_Minh`.

## 14. Storage and Interchange: Machine Formats Must Be Independent of CLDR

### 14.1. Storing an Absolute Timestamp

```java
Instant eventAt = Instant.parse("2026-11-29T01:00:00Z");
String wire = eventAt.toString(); // ISO-8601 UTC.
```

Use standard representations (ISO-8601 UTC, or epoch millis per contract) for events, logs, distributed tracing, or data compared across regions.

### 14.2. Storing a Recurring Local-Time Schedule

A meeting "every Monday at 09:00 in Paris" must not be modeled naively as `09:00+01:00` forever; Paris observes DST.

```text
local time: 09:00
zoneId:    Europe/Paris
recurrence: weekly Monday
policy:    rule for handling gap/overlap
```

Compute the `Instant` for each occurrence using **zone rules** at scheduling time. When tzdb changes due to legislation, decide whether to **recompute future occurrences**. That is a business policy decision, not merely a formatter option.

### 14.3. Storing Decimal Monetary Values

```java
BigDecimal paymentAmount = new BigDecimal("1234567.89");
String stored = paymentAmount.toPlainString();
```

Format for locale at the system edge, such as with `NumberFormat.getCurrencyInstance(locale)`. Never store CLDR-localized strings containing grouping separators, currency symbols, or localized month names in a database as canonical numeric/wire values.

**Note:** `BigDecimal` still requires specifications for currency code, scale, rounding mode, and taxes. Calling `toPlainString()` alone is not a complete financial transaction contract.

## 15. When Packaging a Runtime with `jlink`, Locale Data Is Also a Dependency

When creating a minimal runtime image, beyond selecting modules from the dependency graph, check whether localization data must be retained.

```bash
# Educational example on a full JDK, creating an image with locale data:
jlink \
  --add-modules java.base,jdk.localedata \
  --include-locales=vi,en,fr,ar,is,zh \
  --output image-locales
```

Depending on the version/toolchain, `jlink` may require module-path configuration and the `jdk.localedata` module must be available. **`--include-locales` alone cannot synthesize locale data from a module that is not included.**

An application that works on a full JDK yet fails to produce currency names or localized date patterns in a custom runtime **is not necessarily hitting a CLDR change** — the locale module may have been stripped from the image. Always test the exact **`image-locales/bin/java`** on the target.

For time and time zones, `java.time` and tzdb live in a different part of the runtime; do not treat `jdk.localedata` as a switch that freezes tzdb or permits arbitrary edits to zone rules.

## 16. CI Regression: Matrix Must Test Locale × Zone × Build

A testing strategy:

```text
             Same source + stable test data
                           │
             Select JDK version/vendor/update
                           │
                Run LocaleTimezoneAudit
                           │
        ┌──────────────────┼────────────────────┐
        │                  │                    │
    locale tests       timezone tests      formatting tests
        │                  │                    │
  ar-AE/is-IS         tzdb version       numbers/currency
  vi-VN/fr-CH         region offsets     lenient/strict parse
  zh-Hant-TW          DST gaps/overlap   human vs machine
        │                  │                    │
        └──────────────────┼────────────────────┘
                           │
              Diff + classify changes
                           │
         ├─ Valid upstream CLDR → approve UI snapshot
         ├─ tzdb legislation → update business rules/tests
         ├─ JDK implementation → update test/format contract
         └─ bug or OS/vendor diff → report owner + reproduce
```

### 16.1. Describe Test Cases by Meaning, Not Only Old Output

| Test | Invariant to Preserve | What Can Legitimately Change |
| --- | --- | --- |
| `DateTimeFormatter.ISO_INSTANT` | Round-trips the same `Instant` | Independent of month names or day periods |
| ISO `LocalDate` | Same calendar date in `yyyy-MM-dd` schema | Independent of UI locale |
| `WeekFields.of(ar-AE)` | Matches active CLDR data | First day of week if CLDR corrects it |
| `ZoneRules.getOffset(instant)` | Matches runtime's tzdb version | Offset when governments change policy |
| `TimeZone.getDefault().getID()` | Matches OS/JDK configuration | Alias vs. canonical zone ID |
| Localized currency | Valid numeric value and currency symbol for locale | Spacing, punctuation, CHF grouping, symbol variant |
| Strict number parser | Rejects malformed input outside contract | Additional accepted symbols in lenient parser |
| `DecimalFormat` with `double` | Follows target JDK's documented algorithm | Certain trailing digits in JDK 26+ |
| App with `jlink` | Required locale modules present | Missing formats if image was packaged incorrectly |

If a test **must** compare exact bytes, clarify whether it is a **machine protocol** or a **UI snapshot**. Machine protocols must choose CLDR-independent formats; UI snapshots may require approving updates from a newer CLDR release.

### 16.2. Environment Metadata to Capture When CI Detects a Diff

Record:

- `java --version`, `java.vendor`, `java.runtime.version`, OS/architecture.
- `Locale.getDefault(Locale.Category.FORMAT)` and `DISPLAY`.
- `TimeZone.getDefault().getID()`, `user.timezone`, and `java.locale.providers`.
- `ZoneRulesProvider.getVersions(zone).lastKey()` for key regions.
- Whether a custom runtime image, `jdk.localedata`, `--include-locales`, or SPI/HOST providers are active.
- Fixed inputs: `Instant`, `LocalDate`, `BigDecimal`, `Locale`, `ZoneId`.
- Related release notes/JDK bug IDs and confirmed CLDR/tzdb versions.

**Do not dump entire environment variables or sensitive production payloads** solely to debug locale/tzdb behavior. The relevant configuration properties above are sufficient to reproduce issues with synthetic test data.

## 17. Common Diagnostic Issues

| Symptom | Possible Cause | Investigation Step |
| --- | --- | --- |
| Date/currency strings changed after JDK upgrade | CLDR upgrade or default locale changed | Compare with identical locale and input; review CLDR release notes |
| A currency test fails over a single space | Unicode spacing/grouping changed | Print code points and inspect locale pattern |
| Scheduled appointment is off by 1 hour in a region | tzdb/DST law update or hardcoded fixed offset | Check zone ID, `getValidOffsets`, tzdb version |
| Same JDK 24 major version computes different offsets | 24 GA and 24.0.2 bundle different tzdb versions | Check `java.runtime.version` and `getVersions()` |
| `TimeZone.getDefault()` changes on JDK 25 Debian | Reads `/etc/localtime` instead of `/etc/timezone` | Inspect both OS files and use an explicit zone |
| Windows switches `Asia/Calcutta` to `Asia/Kolkata` | JDK 27 default time-zone mapping | Avoid comparing raw IDs as business identities |
| `EST` no longer behaves like historical fixed `-05:00` | `ZoneId.SHORT_IDS` mapping changed | Use explicit region ID or `ZoneOffset` |
| `NumberFormat.parse("−3")` behaves differently | JDK 26 lenient minus-sign update | Check `isStrict()`, provider, and input code point |
| Some `double` formats differ by a few digits | New JDK 26 `DecimalFormat` algorithm | Compare exact input, rounding spec; avoid `double` for money |
| Setting `java.locale.providers=COMPAT` fails to restore JDK 8 output | Legacy provider removed in JDK 23 | Switch to CLDR, explicit patterns, or custom SPI |
| Container lacks locale names | `jlink` omitted `jdk.localedata`/locales | Inspect runtime image and module list |
| Parser using `parse` accepts trailing garbage | Lenient / prefix parsing | Combine `ParsePosition` with full-string consumption check |

## 18. Applied Exercises

**Exercise 1 — reading release notes at exact milestones.** Using Oracle JDK 24 GA and 24.0.2 consolidated notes, record the tzdb versions and explain why you cannot assume "all Java 24 builds share the same time-zone rules."

**Exercise 2 — CLDR 46.** Write a test for `WeekFields.of(Locale.forLanguageTag("ar-AE"))`; compare JDK 23 and a suitable JDK 24+ build, explaining why the changed first day of week is a **behavioral change** rather than a new API.

**Exercise 3 — short IDs.** Print `ZoneId.SHORT_IDS.get("EST")` and test `ZoneId.of("EST", ZoneId.SHORT_IDS)`. Compare with `ZoneOffset.of("-05:00")`. Why do historical differences still matter even when the current offset matches?

**Exercise 4 — Linux default time zone.** In a Debian/Ubuntu container (only in an authorized practice environment), mismatch `/etc/localtime` and `/etc/timezone` and observe the difference between JDK 24 and 25. Propose using an explicit `ZoneId` to avoid OS dependence.

**Exercise 5 — Windows default zone.** Explain why a region in India can return `Asia/Kolkata` instead of `Asia/Calcutta` on JDK 27, and why a migration script must not alter `Instant` values when canonicalizing alias names.

**Exercise 6 — number and currency formatting.** Run `LocaleTimezoneAudit` on JDK 24/25/26/27 comparing `fr-CH`, `vi-VN`, and `ar-AE`. Use a code-point dump to spot differences in decimal/grouping/currency symbols.

**Exercise 7 — strict parser.** On JDK 26, test parsing `U+2212` instead of `-` and enable `setStrict(true)`. Inspect `ParsePosition` when input contains `1234garbage` and design API validation.

**Exercise 8 — data formats.** An API transmits monetary values as `1.234,56 €` and timestamps as `29 tháng 11 năm 2026` on the wire. Redesign the schema using ISO-8601 and decimal strings with explicit scale/currency codes, restricting localized formatting to the UI.

**Exercise 9 — DST gap/overlap.** For `Europe/Paris`, analyze local times `2026-03-29T02:30` and `2026-10-25T02:30` using `getValidOffsets`; design a policy for bookings falling into nonexistent or ambiguous local times.

**Exercise 10 — CI reproducibility.** Design a test matrix covering JDK 25 LTS and a JDK 27 patch release, recording tzdb/CLDR, locale/zone, provider, and how a patch update can change behavior without changing the major version.

## 19. Official Sources and Reference Materials

1. [Oracle — JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): **CLDR 46, tzdb 2024b**, `EST/MST/HST` updates, JDK-8333582, JDK-8340138, JDK-8340477.
2. [Oracle — Consolidated JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html): **24.0.1 tzdb 2025a**, **24.0.2 tzdb 2025b**.
3. [Oracle — JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html): **CLDR 47** and JDK-8345213 regarding **`/etc/localtime`**.
4. [Oracle — JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): **CLDR 48**, JDK-8363972 lenient minus parser, JDK-8362448 `DecimalFormat` algorithm.
5. [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): **CLDR 48.2**, IANA 2026b in GA, Windows default time-zone mapping JDK-8377013.
6. [Oracle — JDK 27.0.1.1 Release Notes](https://www.oracle.com/java/technologies/javase/27-0-1-1-relnotes.html): IANA **2026e** in the update released on 2026-11-17.
7. [Oracle — Internationalization Overview JDK 24](https://docs.oracle.com/en/java/javase/24/intl/internationalization-overview.html): CLDR, SPI, HOST, `java.locale.providers`, and locale data selection.
8. [Oracle — `LocaleServiceProvider` JDK 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/spi/LocaleServiceProvider.html): provider order caching, CLDR version, and service-provider policy.
9. [Oracle — Migrating from JDK 8 to Later JDK Releases](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html): **legacy COMPAT/JRE removed since JDK 23**, locale data migration.
10. [Oracle — `ZoneRulesProvider` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/time/zone/ZoneRulesProvider.html) and [`ZoneId` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/time/ZoneId.html): `getVersions()`, `SHORT_IDS`.
11. [Oracle — `DateTimeFormatter` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/time/format/DateTimeFormatter.html) and [`NumberFormat` API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/NumberFormat.html): localized patterns, strict/lenient parsing, locale vs. zone.
12. [Oracle — Time Zone Settings in the JRE](https://docs.oracle.com/en/java/javase/24/troubleshoot/time-zone-settings-jre.html) and [Timezone Updater Tool](https://www.oracle.com/java/technologies/javase/tzupdater-readme.html): verifying actual tzdb differs from GA notes when the JDK has been patched.
13. [Unicode Consortium — CLDR Releases](https://cldr.unicode.org/index/downloads) and [IANA — Time Zone Database](https://www.iana.org/time-zones): upstream sources for locale and zone rules.

**Remember:** to detect changes when upgrading from **JDK 24** to newer JDKs, categorize **CLDR (display data)**, **tzdb (offsets/DST)**, **OS time-zone detection**, and **JDK parsing/formatting algorithms**. **Read both GA and update release notes**, cross-checking the JDK vendor/build and loaded data. Use **`Locale`, `ZoneId`, `Instant`, and `BigDecimal` deliberately**; never treat localized display strings as machine contracts, and never rely on short zone IDs or legacy `COMPAT`. Regression tests must distinguish whether a difference is **valid upstream data, a policy change, image/OS configuration, or an application bug** before deciding whether to fix code or update snapshots.
