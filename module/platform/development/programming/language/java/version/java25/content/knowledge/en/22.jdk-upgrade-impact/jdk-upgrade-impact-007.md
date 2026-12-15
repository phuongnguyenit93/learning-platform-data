# Auditing Charset, Locale, Time-Zone, and Environment Data Changes Affecting Testing

> **Chapter:** Upgrade Impact  
> **Scope:** JDK 25 upgrades and cross-checking internationalization data across newer JDKs.  
> **Objective:** Detect changes in default charset, locale data, time zones, and execution environment that can alter test outcomes; establish verification practices and pin inputs so tests are reproducible.

## 1. Why Can a JDK Upgrade Alter Test Outcomes Even When Code Is Unchanged?

A Java application can read the exact same file, format the exact same monetary amount, or convert the exact same instant to local time yet obtain a different result after changing JDKs. The cause may lie in runtime data and defaults:

- Default charset used when reading/writing text.
- Default locale inferred from the operating system or system properties.
- Date, number, currency, and region-name formatting data sourced from CLDR.
- Time-zone rules updated according to the IANA Time Zone Database (TZDB).
- Default time zone and locale in containers/CI differing from developer machines.
- Custom runtimes built with `jlink` missing required locale data modules.

These differences are typically **behavioral changes**: source and binaries still run, yet output, parsing, sort order, or local timestamps change. Passing compilation alone is not enough to confirm compatibility.

This lesson focuses on four data groups directly affecting testing:

1. Charset and converting bytes to text.
2. Locale and CLDR data.
3. Time zone IDs, TZDB rules, and default zone.
4. Environment data across developer machines, CI, containers, and production.

## 2. Change Map Across JDK Releases

When upgrading, record both the **major release** and the **update release**. A JDK 25.0.5 build can contain newer time-zone data than JDK 25 GA; do not infer data versions solely from the major number.

### Locale Data

Oracle JDK uses CLDR as its default locale data source. Recent JDK releases bundle these CLDR versions:

| JDK | CLDR | Key Points |
|---|---:|---|
| Java 25 | 47 | Lesson baseline; CLDR is the default provider |
| Java 26 | 48 | May alter date, number, currency formatting, and locale names |
| Java 27 | 48.2 | Continues updating locale data and certain formatting rules |

CLDR data can change between releases. Oracle notes that applications should not assume locale data remains static; updates can alter formatted output or cause legacy date strings to stop parsing as before.

Since JDK 23, legacy `JRE`/`COMPAT` locale provider data has been removed. In JDK 25, the default provider corresponds to `CLDR`; `HOST` and `SPI` may be used depending on configuration and platform. If a project still configures `java.locale.providers=COMPAT` or `JRE`, audit it and migrate to `CLDR` or an appropriate `SPI` provider.

### Time-Zone Database

TZDB is updated according to local time law changes across countries. Examples of the latest Oracle JDK releases at the time of writing:

| Runtime | Update Release | IANA TZ Data |
|---|---|---|
| JDK 25 | `25.0.5.1`, released 17-11-2026 | `2026e` |
| JDK 27 | `27.0.1.1`, released 17-11-2026 | `2026e` |

These figures describe the cited Oracle JDK builds; other vendors may package different data or follow different release schedules. When investigating incidents, check the release notes of the exact JDK vendor/build.

### Default Charset

Since JDK 18, JEP 400 establishes UTF-8 as the default charset for Java SE APIs on all operating systems. This remains the behavior in JDK 25, 26, and 27. Applications upgrading from JDK 17 or earlier may change behavior when reading/writing files without passing an explicit charset.

## 3. Charset: UTF-8 by Default Since JDK 18

Before JDK 18, the default charset typically depended on the environment. On Windows, for instance, it could be a code page such as Windows-1252 or Windows-31J; on Linux/macOS, it was usually UTF-8 yet still depended on locale and configuration.

Since JDK 18 under JEP 400:

- `Charset.defaultCharset()` returns UTF-8 by default.
- Java SE APIs relying on the default charset behave more consistently across operating systems.
- `file.encoding` defaults to UTF-8.
- `native.encoding` describes the encoding inferred from the host environment; it is not meant for applications to override.
- `file.encoding=COMPAT` may still be used for compatibility diagnostics on runtimes that support it, to reproduce pre-JDK 18 charset selection. Do not use it as standard configuration for new applications.

### Upgrade Failure Example

Suppose a legacy CSV file was exported from a Windows system using Windows-1252:

~~~java
String text = Files.readString(Path.of("legacy.csv"));
~~~

On newer JDKs, the API uses UTF-8 by default. If the file is not actually UTF-8, some characters may be replaced by replacement characters or decoded incorrectly. The fix is to identify the file's real encoding and pass the charset explicitly:

~~~java
String text = Files.readString(
        Path.of("legacy.csv"),
        Charset.forName("windows-1252"));
~~~

For UTF-8 files created by modern applications:

~~~java
String text = Files.readString(
        Path.of("orders.csv"),
        StandardCharsets.UTF_8);

Files.writeString(
        Path.of("orders-out.csv"),
        text,
        StandardCharsets.UTF_8);
~~~

**Do not guess charsets from the host machine.** Encoding must be part of the file or data exchange protocol contract.

### Which APIs Need Auditing?

| Usage | Behavior to Check |
|---|---|
| `new String(bytes)` | Uses default charset; may change when upgrading from JDK 17 or earlier |
| `text.getBytes()` | Uses default charset |
| `FileReader(file)` / `FileWriter(file)` | Uses default charset when no charset is passed |
| `Scanner` or `Formatter` without explicit charset | May depend on default charset |
| `Files.readString(path)` / `Files.writeString(path, text)` | UTF-8 by API contract |
| `Files.newBufferedReader(path)` / `newBufferedWriter(path)` without charset | UTF-8 by API contract |
| `InputStreamReader(stream, charset)` | Uses the specified charset; explicit and easy to control |

An easily missed exception: `Properties.load(InputStream)` has its own encoding rule per the properties specification (ISO-8859-1) and does not automatically switch to UTF-8 just because the JVM default charset is UTF-8. If you need to read properties in another charset, use `Properties.load(Reader)` with a `Reader` created using the desired charset.

## 4. Distinguishing `file.encoding`, `native.encoding`, and Standard Stream Encodings

These three groups serve different purposes:

| Property | Meaning | Usage |
|---|---|---|
| `file.encoding` | Default charset for many Java SE APIs | Defaults to UTF-8 on JDK 18+ |
| `native.encoding` | Encoding inferred from the host environment | For environment diagnostics; do not treat as app config |
| `stdin.encoding` | Encoding of `System.in` | May depend on terminal/host |
| `stdout.encoding` | Encoding of `System.out` and console | May differ from `file.encoding` |
| `stderr.encoding` | Encoding of `System.err` | May differ from `file.encoding` |

JEP 400 does not mean every external byte stream is UTF-8. Standard input/output/error encodings are configured based on the OS and environment. If tests inspect console output, logs, or pipes from other processes, verify the encoding of that specific stream.

### Checking on the Execution Host

Linux/macOS:

~~~bash
java -XshowSettings:properties -version 2>&1 \
  | grep -E 'file.encoding|native.encoding|stdin.encoding|stdout.encoding|stderr.encoding|user.language|user.country|user.timezone'
~~~

Windows PowerShell:

~~~powershell
java -XshowSettings:properties -version 2>&1 |
  Select-String 'file.encoding|native.encoding|stdin.encoding|stdout.encoding|stderr.encoding|user.language|user.country|user.timezone'
~~~

You can also print directly from the application:

~~~java
System.out.println("defaultCharset=" + Charset.defaultCharset());
System.out.println("file.encoding=" + System.getProperty("file.encoding"));
System.out.println("native.encoding=" + System.getProperty("native.encoding"));
System.out.println("stdout.encoding=" + System.getProperty("stdout.encoding"));
~~~

Do not mutate these system properties after the JVM has started and expect all APIs to dynamically change behavior. Set needed properties on the command line at process launch, or pass explicit charsets to read/write APIs.

## 5. Where Does the Default Locale Come From?

The default locale is initialized at JVM startup based on the host environment and system properties such as:

- `user.language` — language code, e.g., `vi` or `en`.
- `user.script` — script subtag, e.g., `Latn`.
- `user.country` — region/country code, e.g., `VN` or `US`.
- `user.variant` and `user.extensions` — supplementary tags.

`Locale` has two important categories:

| Category | Purpose | Query API |
|---|---|---|
| `Locale.Category.FORMAT` | Formatting dates, times, numbers, and currency | `Locale.getDefault(Locale.Category.FORMAT)` |
| `Locale.Category.DISPLAY` | Language names, country names, and UI text | `Locale.getDefault(Locale.Category.DISPLAY)` |

Factories that do not accept an explicit `Locale` typically use the matching default locale. For example, `NumberFormat.getCurrencyInstance()` uses the default `FORMAT` locale; APIs retrieving display names typically use the `DISPLAY` locale.

You can set the default locale for a test process:

~~~bash
java \
  -Duser.language=vi \
  -Duser.country=VN \
  -Duser.timezone=Asia/Ho_Chi_Minh \
  -jar app.jar
~~~

This is a JVM process setting. Changing `System.setProperty("user.language", ...)` after the locale has been initialized does not automatically update the default `Locale`. `Locale.setDefault(...)` mutates the default locale for the entire JVM, so avoid using it as per-test setup when tests run in parallel.

### `HOST` Provider and `CLDR` Provider

Oracle JDK 25 supports these locale data providers:

- `CLDR`: data from the Unicode Common Locale Data Repository; this is the default.
- `HOST`: reflects custom OS locale settings; in Oracle JDK 25 this provider is available on Windows and macOS.
- `SPI`: providers implemented by applications or libraries via locale-sensitive SPIs.

If configuring `java.locale.providers`, provider order is read and cached when locale services initialize; set the property at JVM launch, not mid-way through a running test suite.

Do not continue using `JRE`/`COMPAT` hoping to retrieve old locale data on JDK 25. The legacy locale provider has been removed; test against and accept current `CLDR` data or implement an `SPI` provider as required.

## 6. CLDR Changes Can Alter Locale-Sensitive Output

CLDR holds data for date, number, and currency formatting, month/day names, country names, and many locale rules. When the JDK updates CLDR, the same API with the same `Locale` can return a different string.

Example:

~~~java
Locale locale = Locale.forLanguageTag("vi-VN");

NumberFormat currency =
        NumberFormat.getCurrencyInstance(locale);

DateTimeFormatter dateFormatter =
        DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG)
                .withLocale(locale);

System.out.println(currency.format(1250000));
System.out.println(dateFormatter.format(LocalDate.of(2026, 11, 27)));
~~~

Do not hard-copy one specific output string and assert it will stay identical across every JDK update. Currency symbols, whitespace, grouping separators, month spelling, or region names can change across CLDR releases.

### Tests Most Easily Affected

| Test | Potential Differences |
|---|---|
| Date string snapshots | Month names, day/month order, punctuation, or script |
| Currency formatting | Symbol, symbol placement, whitespace, decimal digits |
| Number formatting | Decimal separator, grouping separator, digits |
| Date parsing | Old strings may fail to match parsers after locale data updates |
| Collation/sorting | String comparison order may change |
| Country/language names | Translations or display text may change |

### Writing Resilient Tests

- Pass an explicit `Locale` rather than relying on the default.
- For machine-readable formats, use standard formats such as ISO-8601 rather than localized display strings.
- For tests checking calculations, parse into numeric/date values and compare values instead of comparing only formatted display strings.
- If output is a product contract or snapshot, pin the JDK build and update expected outputs under controlled review after inspecting CLDR changes.
- If locale output must remain invariant over long spans across multiple JDKs, consider bundling/versioning custom format data rather than relying on default JDK locale data.

Do not use `Locale.ROOT` as a substitute for every locale. `ROOT` is useful for language-neutral rules or machine-oriented formatting; user interfaces require specific `Locale` values.

## 7. Custom Runtimes and the `jdk.localedata` Module

In Oracle JDK 25, US English and parent locale data reside in `java.base`. Most other locale data resides in the `jdk.localedata` module.

A custom runtime created with `jlink` can omit this module unless explicitly added. In that case, the application can still run while lacking data for locales needed by tests or production.

Example creating a runtime image with locale data:

~~~bash
jlink \
  --add-modules java.base,jdk.localedata,java.logging \
  --include-locales en,vi,ja \
  --output runtime-image
~~~

The actual module list must include every module required by the application. This example only illustrates keeping locale data; check which locale tags your JDK/vendor supports and test the runtime image after creation.

### Verifying the Runtime Image

- Run the same locale test suite on both the full JDK and the `jlink` image.
- Invoke date/number/currency formatting APIs for every required locale.
- Verify required locales appear in `Locale.getAvailableLocales()`.
- Check logs and exceptions for missing locale data.
- Do not assume a minimal runtime image is equivalent to a full JDK for locale data.

## 8. Default Time Zone and How the JVM Determines It

The JVM's default time zone is typically obtained from the host environment. `TimeZone.getDefault()` uses `user.timezone` if that property is set; otherwise, the JVM detects the platform time-zone ID; if it cannot be determined, `GMT` is the fallback.

`ZoneId.systemDefault()` queries the default `TimeZone` and converts it into a `ZoneId`. Therefore, two environments running the same JAR can have different default zones.

Sources to check:

- Linux: `TZ`, OS locale/time-zone configuration, and `/etc/localtime`.
- Containers: environment variables in the image/deployment, mounted zoneinfo data, and container host settings.
- Windows: OS time-zone setting and how the JDK maps the ID.
- Java process: `-Duser.timezone` or `user.timezone` property if set.

### Checking at Runtime

~~~java
System.out.println("zoneId=" + ZoneId.systemDefault());
System.out.println("timeZoneId=" + TimeZone.getDefault().getID());
System.out.println("user.timezone=" + System.getProperty("user.timezone"));
System.out.println("now=" + ZonedDateTime.now());
~~~

Linux commands:

~~~bash
date
date +%Z
date +%z
printenv TZ
readlink -f /etc/localtime
~~~

Not every environment has `timedatectl` or `readlink`. In minimal containers, check environment variables and existing zone files instead of assuming OS utilities are installed.

## 9. Region-Based `ZoneId` Differs from Fixed Offset

These two forms are not equivalent:

~~~java
ZoneId region = ZoneId.of("America/New_York");
ZoneOffset fixed = ZoneOffset.ofHours(-5);
~~~

- Region IDs like `America/New_York` represent rules for a geographical region. Offsets can vary seasonally or due to government legislation.
- Fixed offsets like `-05:00` keep the same offset permanently and carry no DST rules.

Do not store future appointments using a fixed offset if the business rule is tied to local wall-clock time in a region. For example, a recurring meeting at 09:00 in New York should store the local date/time plus the region ID; when DST laws change, the runtime uses the updated TZDB to compute the right offset.

For events that already happened, storing an `Instant` represents the exact point in time. You can also store the originating `ZoneId` to re-render in business context.

### Avoid Time-Zone Abbreviations

Three-letter IDs such as `PST`, `CST`, `IST`, or `VST` can be ambiguous. Java still supports some abbreviations for historical compatibility, yet documentation advises against using them in new systems.

Use unambiguous region IDs, such as:

- `Asia/Ho_Chi_Minh`
- `Asia/Tokyo`
- `Europe/Paris`
- `America/New_York`

Do not assume a historical alias will always be returned as the default ID. JDK 27 fixed one case on Windows: `TimeZone.getDefault()` previously could return the old ID `Asia/Calcutta`, and now returns the current ID `Asia/Kolkata`. Tests performing exact string equality on the ID may need updating if they relied on the old alias.

## 10. TZDB Updates Can Change Date/Time Results

Time-zone rules are decided by governments and can change after an application has shipped. The JDK bundles TZDB data; JDK updates can update that dataset.

For example, in Oracle's JDK `25.0.5.1` and JDK `27.0.1.1`, IANA data was updated to `2026e`. That update includes changes for certain regions in Canada, yet TZDB impact is not limited to those regions: any application using updated zone rules must be re-tested across relevant transition dates.

### Inspecting Zone Rules Version

You can query the version supplied by the provider:

~~~java
NavigableMap<String, ZoneRules> versions =
        ZoneRulesProvider.getVersions("Asia/Ho_Chi_Minh");

System.out.println("tzdbVersion=" + versions.lastKey());
~~~

The returned version depends on the running provider/JDK. Record it in test reports to compare across builds. With custom `ZoneRulesProvider`s, the version string follows that provider's convention.

### Identifying Sensitive Regions and Dates

- DST regions: test spring-forward and fall-back transition dates.
- Regions with recent law changes: test effective dates and schedules past those dates.
- Regions with historical offset changes: check historical report data if the application recomputes local times.
- Future schedules: confirm business policy when local rules change.

When constructing a local date-time inside a DST gap or overlap, determine whether business logic should adjust automatically, choose the earlier/later offset, or reject the input. Do not assume every `LocalDateTime` maps uniquely to a single `Instant`.

## 11. Making Time-Based Tests Reproducible with `Clock`

Do not call `LocalDate.now()` or `ZonedDateTime.now()` directly inside testable business logic if outcomes depend on the current time. Those calls read the system clock and typically use the system default zone.

Inject `Clock` to control instant and time zone:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

final class BillingPeriod {
    static LocalDate businessDate(Clock clock) {
        return LocalDate.now(clock);
    }

    public static void main(String[] args) {
        Clock fixed = Clock.fixed(
                Instant.parse("2026-11-27T02:00:00Z"),
                ZoneId.of("Asia/Ho_Chi_Minh"));

        System.out.println(businessDate(fixed));
    }
}
~~~

The output does not depend on the date tests run or the CI server's time zone.

In tests:

- Use `Clock.fixed` for a pinned instant.
- Use `Clock.offset` to test intervals before/after a reference point.
- Pass explicit `ZoneId` for region-dependent logic.
- Test day boundaries, midnight, month/year rollovers, and DST gaps/overlaps.
- Never mutate the JVM's system default time zone in parallel tests.

### Time Storage Model

| Business Need | Data Type to Consider |
|---|---|
| Instant of a past event | `Instant` |
| Calendar date without time | `LocalDate` |
| Local time without date | `LocalTime` |
| Local date/time tied to a region | `LocalDateTime` + `ZoneId` |
| Instant resolved to a zone | `ZonedDateTime` |
| Fixed offset in a protocol | `OffsetDateTime` or `ZoneOffset` per contract |

Do not use a bare `LocalDateTime` as a global timestamp. It carries no offset or zone and therefore cannot uniquely identify an `Instant`.

## 12. Testing Locale and Charset Without Depending on the Host

A good test pins its inputs rather than assuming the runner shares the developer's locale or encoding.

### Charset Test

~~~java
@Test
void utf8FileRoundTrip() throws Exception {
    Path file = tempDir.resolve("vietnamese.txt");
    String expected = "Tiếng Việt: dấu và ký tự Unicode";

    Files.writeString(file, expected, StandardCharsets.UTF_8);

    String actual = Files.readString(file, StandardCharsets.UTF_8);

    assertEquals(expected, actual);
}
~~~

This test verifies the application's UTF-8 contract. If compatibility with legacy files is needed, create byte fixtures in the exact legacy encoding and read them using the explicitly declared charset.

### Locale Test

~~~java
@Test
void currencyUsesExplicitLocale() {
    Locale locale = Locale.forLanguageTag("vi-VN");
    NumberFormat format = NumberFormat.getCurrencyInstance(locale);

    String result = format.format(1250000);

    assertNotNull(result);
    assertFalse(result.isBlank());
}
~~~

If a test must verify an exact display string, pin the JDK build and CLDR data version in the test environment; update expected strings under review when JDK/CLDR changes. If the goal is business logic, verify parsed numeric values rather than hard-coding grouping separators or currency symbols.

### Testing Default Locales in Separate Processes

To verify the application does not accidentally depend on host settings, launch separate test JVMs with differing values:

~~~bash
java -Duser.language=en -Duser.country=US -Duser.timezone=UTC -cp test-classes TestDefaults
java -Duser.language=vi -Duser.country=VN -Duser.timezone=Asia/Ho_Chi_Minh -cp test-classes TestDefaults
~~~

Two processes catch code implicitly relying on default locale/zone. Do not alter global defaults across parallel test methods.

## 13. Auditing Environment Data in CI and Containers

Developer machines, CI runners, and production containers can differ in:

| Data | What to Record | Risk |
|---|---|---|
| JDK | Vendor, full version, build | Different locale/TZDB data and behavior |
| OS/architecture | Linux distro, Windows/macOS, CPU arch | Different default locale/timezone and native encoding |
| Charset | `file.encoding`, `native.encoding`, stream encodings | File reading or console assertions differ |
| Locale | `LANG`, `LC_ALL`, `user.language`, `user.country` | Formatting/parsing differs |
| Time zone | `TZ`, `user.timezone`, `ZoneId.systemDefault()` | Local date/time differs |
| Locale data | CLDR version, `java.locale.providers` | Currency/date/sort output differs |
| TZDB | Version from `ZoneRulesProvider` | DST and historical/future offsets differ |
| Runtime image | Presence of `jdk.localedata` | Missing locale data in custom images |

### Intentional Docker Environment Example

~~~dockerfile
ENV LANG=C.UTF-8
ENV LC_ALL=C.UTF-8
ENV TZ=UTC

ENTRYPOINT ["java",
  "-Duser.language=en",
  "-Duser.country=US",
  "-Duser.timezone=UTC",
  "-jar",
  "/app/app.jar"]
~~~

This is an example of a neutral test environment configuration. If the application needs to display output for Vietnamese users, pass `vi-VN` `Locale` in the business/UI formatting layer rather than relying on the container's default locale.

Not every image ships full zone data or OS utilities. Verify the image contains required time-zone data and uses the base image's proper paths/configuration.

### Logging an Environment Fingerprint in Tests

A test setup step can print:

- `Runtime.version()` and `java.vendor`.
- `Charset.defaultCharset()`, `file.encoding`, and `native.encoding`.
- `Locale.getDefault(FORMAT)` and `Locale.getDefault(DISPLAY)`.
- `ZoneId.systemDefault()` and TZDB version.
- `java.locale.providers` if set.

When a snapshot changes, the fingerprint reveals whether the shift came from the JDK, locale data, time-zone data, or environment.

## 14. Review Workflow When Upgrading from JDK 25 to Newer JDKs

### Step 1 — Establish Baseline

Record full JDK build, vendor, OS, charset properties, default locales, default zone, CLDR version, and TZDB version of the current environment.

### Step 2 — Find Default-Dependent APIs

Audit code and tests using:

- `Charset.defaultCharset()` or read/write APIs without charset arguments.
- `new String(bytes)`, `getBytes()`.
- `NumberFormat`, `DateFormat`, `Collator` without passing `Locale`.
- `LocalDate.now()`, `ZonedDateTime.now()`, or `ZoneId.systemDefault()`.
- `TimeZone.getDefault()`, `Locale.getDefault()`.
- `java.locale.providers`, `file.encoding`, `user.timezone`.

### Step 3 — Run the Test Matrix

Run the same test suite on current JDK 25 and the target JDK. Keep application artifacts, datasets, OS images, locales, time zones, and load configurations constant; then run an extra pass deliberately varying locale/timezone to expose hidden assumptions.

### Step 4 — Review Snapshots and Data

Classify changes into:

- Legitimate changes due to CLDR/TZDB updates.
- Bugs caused by code depending on default charset/locale/timezone.
- Missing locale data in `jlink` images.
- Environment differences between CI and production.
- Unintended regressions requiring a bug report or rollback.

### Step 5 — Update Tests and Contracts

Use explicit charset/locale/zone/clock wherever contracts are defined. Update snapshots only after verifying the new output matches business requirements. Do not blindly accept all changed golden files.

### Step 6 — Record Fingerprints in CI

Store JDK build, CLDR/TZDB versions, and default properties in test report artifacts. When a test fails after a JDK update, the team can reproduce the exact environment.

~~~mermaid
flowchart TD
    A["Lock JDK 25 baseline"] --> B["Capture charset / locale / zone / data versions"]
    B --> C["Audit default-dependent APIs"]
    C --> D["Run tests on target JDK"]
    D --> E["Compare output and environment fingerprint"]
    E --> F{"Difference matches business rules?"}
    F -->|Yes| G["Update expected data under review"]
    F -->|No| H["Fix code or environment"]
    G --> I["Re-run regression and container tests"]
    H --> I
    I --> J["Save new baseline"]
~~~

## 15. Common Upgrade Issues

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Garbled CSV accents after JDK upgrade | Legacy file is not UTF-8 while code uses default charset | Identify actual encoding and pass charset explicitly |
| Console renders wrong even with valid UTF-8 files | `stdout`/`stderr` encoding differs from `file.encoding` | Inspect `stdout.encoding`/`stderr.encoding` and terminal |
| Currency snapshot changes | CLDR version or default `Locale` changed | Pass explicit `Locale`; review expected output |
| Parsing legacy dates fails | CLDR date pattern/text changed or parser relies on locale | Use fixed protocol format or explicitly specified locale parser |
| Name sorting changes order | Collation data/provider changed | Define business sort rules; pin provider/data if required |
| Business date off by one day | CI/container default time zone differs | Inject `ZoneId`/`Clock`; pin `user.timezone` in tests |
| Future appointments shift time | TZDB updated regional rules | Inspect region ID and new rules; confirm scheduling policy |
| Zone ID renamed on Windows | JDK updated platform ID mapping | Compare `ZoneId`/`ZoneRules` semantically; do not hard-code old aliases |
| Locale works on full JDK yet fails in image | `jlink` omitted `jdk.localedata` | Add module and include required locales |
| `COMPAT` setting has no effect | Legacy `JRE`/`COMPAT` locale provider removed | Migrate to `CLDR` or an appropriate `SPI` |
| Tests pass locally yet fail in CI | `LANG`, `LC_ALL`, `TZ`, or system properties differ | Log fingerprint and pin test environment |
| Tests depending on current date flake | Direct `now()` calls | Inject `Clock.fixed` or `Clock` with explicit zone |

## 16. Acceptance Checklists and Practical Exercise

### Charset Checklist

- [ ] Confirmed JDK 18+ uses UTF-8 as the default charset.
- [ ] Audited read/write APIs omitting explicit charsets.
- [ ] Legacy files have encodings documented by contract or metadata.
- [ ] Avoided using `native.encoding` as a default file charset.
- [ ] Checked standard input/output/error stream encodings separately.
- [ ] Verified properties reading follows `Properties` encoding rules.

### Locale Checklist

- [ ] Recorded CLDR versions of current and target JDKs.
- [ ] Checked `Locale.Category.FORMAT` and `DISPLAY`.
- [ ] Key format/parse APIs receive an explicit `Locale`.
- [ ] Removed obsolete `JRE`/`COMPAT` configurations.
- [ ] Checked `jdk.localedata` when using custom runtimes.
- [ ] Reviewed and approved any updated locale snapshots.

### Time Zone Checklist

- [ ] Recorded `ZoneId.systemDefault()` and `user.timezone`.
- [ ] Business schedules use region IDs instead of ambiguous abbreviations.
- [ ] Distinguished `Instant`, `LocalDateTime`, `ZoneId`, and fixed offsets.
- [ ] Recorded the runtime TZDB version.
- [ ] Tested DST gaps/overlaps and rule transition dates.
- [ ] Time-sensitive tests use fixed or injected `Clock`.

### Practical Exercise

A reporting service runs on JDK 17 on Windows and is preparing to upgrade to JDK 25 inside a Linux container.

1. Identify the default charset of the old and new JDKs; inspect the actual encoding of CSV files.
2. Replace file I/O APIs relying on the default charset with explicit charset APIs.
3. Record default `FORMAT`/`DISPLAY` locales and the CLDR version.
4. Format currency with `Locale` `vi-VN` and `en-US`; decide which snapshots are product contracts and which are display-only.
5. Record default time zone and TZDB version in Windows, the container, and JDK 25.
6. Replace `now()` calls with injected `Clock`.
7. Run regressions on JDK `25.0.5.1` and JDK `27.0.1.1` and compare environment fingerprints.
8. Report each difference, explain its data source, and propose a fix.

**Self-assessment questions:**

1. From which JDK did JEP 400 change the default charset?
2. Why does `native.encoding` not replace `file.encoding`?
3. Why can `System.out` have a different encoding than the default charset?
4. Which types of output can CLDR data alter?
5. Why is `java.locale.providers=COMPAT` no longer an upgrade solution?
6. What is the difference between `ZoneId.of("Asia/Ho_Chi_Minh")` and `ZoneOffset.ofHours(7)`?
7. Why can the exact same JAR produce different local dates in two containers?
8. When should `Clock.fixed()` be used instead of `LocalDate.now()`?
9. Why must JDK update releases be checked alongside major versions?
10. Which module does a custom runtime need to supply locale data beyond US English?

## 17. Official Documentation

- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change since JDK 18.
- [Oracle JDK 25 — Migration Guide](https://docs.oracle.com/en/java/javase/25/migrate/migrating-jdk-8-later-jdk-releases.html): reviewing impact when upgrading from older JDKs, including default charset.
- [Oracle JDK 25 — Supported Locales](https://www.oracle.com/java/technologies/javase/jdk25-supported-locales.html): CLDR 47, `CLDR`/`HOST`/`SPI` providers, and locale data module.
- [Oracle JDK 26 — Supported Locales](https://www.oracle.com/java/technologies/javase/jdk26-supported-locales.html): CLDR 48.
- [Oracle JDK 27 — Supported Locales](https://www.oracle.com/java/technologies/javase/jdk27-suported-locales.html): CLDR 48.2 and current providers.
- [JEP 252 — Use CLDR Locale Data by Default](https://openjdk.org/jeps/252): history and rationale for CLDR.
- [Oracle JDK 25 — Charset API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/Charset.html): default charset and `Charset` behavior.
- [Oracle JDK 25 — Locale API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html): default locale, `FORMAT`/`DISPLAY` categories, and locale construction.
- [Oracle JDK 25 — ZoneId API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZoneId.html): region IDs, fixed offsets, and zone rules.
- [Oracle JDK 25 — ZoneRulesProvider API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/zone/ZoneRulesProvider.html): querying zone rules versions.
- [Oracle JDK 25 — Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html): JDK update versions and IANA TZ data.
- [Oracle JDK 27 — Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): locale/timezone changes and Windows ID mapping.
- [Oracle JDK 25 — Internationalization Guide](https://docs.oracle.com/en/java/javase/25/intl/internationalization-guide.pdf): internationalization guide, locale providers, and date/time.
- [Oracle JDK 25 — Supported Encodings](https://docs.oracle.com/en/java/javase/25/intl/supported-encodings.html): default charset and standard stream encodings.

> **Remember:** When upgrading JDKs, compare charset, CLDR, TZDB, and the environment fingerprint together. Since JDK 18, the default charset is UTF-8; JDK 25 uses CLDR 47; the latest Oracle JDK 25/27 builds at the time of writing use TZDB `2026e`. In tests, pass explicit charset, `Locale`, `ZoneId`, and `Clock` so results are reproducible.
