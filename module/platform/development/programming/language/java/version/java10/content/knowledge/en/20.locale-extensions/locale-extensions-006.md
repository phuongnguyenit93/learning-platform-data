# The `tz` Key of Unicode Locale Extensions for Time Zone Selection in Java 10+

**Topic:** `Locale` Extensions — Java 10 and later.

When a user selects a **preferred time zone** for displaying dates and times, Java supports expressing that choice directly inside a **BCP 47** language tag using the Unicode locale extension key **`tz`**. For example, `en-US-u-tz-uslax` has language–region `en-US` and time-zone preference **`uslax`**, a Unicode CLDR short time-zone ID referring to `America/Los_Angeles`.

**Java 10** added support so relevant date-time formatting APIs understand the `tz` key, especially `java.time.format.DateTimeFormatter.localizedBy(Locale)` and locale-based `java.text.DateFormat` factory methods. This capability originates from **JEP 314 — Additional Unicode Language-Tag Extensions**, and **remains supported in modern Java**. This lesson prioritizes the `java.time` API while introducing `DateFormat` to the extent needed to understand its interaction with JEP 314.

The goal is to know how to **create, read, apply, and test** the `tz` key without confusing CLDR short IDs with IANA `ZoneId` names, without implicitly mutating the JVM-wide time zone, and without overlooking daylight saving time (DST) rules. The five standalone Java programs in this lesson were **compiled with `javac --release 10` and verified on JDK 24**, with exact outputs recorded.

## 1. The `-u-tz-...` Syntax in a `Locale` Tag

A BCP 47 Unicode locale extension starts with `-u-`, followed by **key** and **type** pairs. The `tz` key expresses a time-zone preference:

~~~text
en-US-u-tz-uslax
│  │  │  │  └── uslax: CLDR short time-zone ID, corresponding to Los Angeles
│  │  │  └───── tz: time zone selection key
│  │  └──────── u: Unicode locale extension
│  └─────────── US: Locale region code
└────────────── en: language code
~~~

Parts of the tag do not share the same responsibility:

- `en` determines the language (English) for services needing localization.
- `US` is the region code in `Locale`, which can affect local formatting data.
- `u-tz-uslax` is a **time-zone preference**, not a language name or country code.
- `uslax` is not an IANA `Area/City` ID; it is a **short time-zone ID** in Unicode CLDR, valid inside BCP 47.
- Other keys such as `ca` (calendar), `nu` (numbering system), `cu` (currency), `fw` (first day of week), and `rg` (region override) serve other preferences. This lesson focuses only on `tz`.

Because the `US` region spans **multiple time zones**, a plain `Locale.US` or `en-US` **does not** tell you whether a user is in New York or Los Angeles. Even for a country with a single primary time zone, a region code should not be used as a general substitute for an explicit time-zone selection.

### Creating a `Locale` with a BCP 47 Tag

~~~java
Locale selected = Locale.forLanguageTag("en-US-u-tz-uslax");

System.out.println(selected.toLanguageTag());          // en-US-u-tz-uslax
System.out.println(selected.getUnicodeLocaleType("tz")); // uslax
~~~

This is a **code snippet inside a method**, requiring `import java.util.Locale`. `getUnicodeLocaleType("tz")` retrieves the type value of the `tz` key, returning `null` if the Locale does not declare that key. This call only **reads Locale metadata**; it does not format any date/time or change the system clock.

### Creating with `Locale.Builder`

~~~java
Locale selected = new Locale.Builder()
        .setLanguage("en")
        .setRegion("US")
        .setUnicodeLocaleKeyword("tz", "uslax")
        .build();
~~~

`Locale.Builder` is suitable when constructing the selection from separate components. With untrusted data, Builder checks **BCP 47 syntax**; however, a syntactically valid `tz` type is **not necessarily** a time-zone code recognized by CLDR/JDK. Syntactic validity and **semantic support** are two separate steps.

## 2. What Did Java 10 Extend?

**JEP 314** brought four additional Unicode extension keys into relevant JDK services:

| Key | Meaning | Example Impact |
| --- | --- | --- |
| `cu` | Currency type | `Currency.getInstance(locale)` |
| `fw` | First day of week | `WeekFields.of(locale)` and week data |
| `rg` | Region override | Multiple region-sensitive data services |
| **`tz`** | **Time zone** | **`DateTimeFormatter.localizedBy(locale)`; `DateFormat.get*Instance(..., locale)`** |

`Locale` supported carrying Unicode extensions prior to Java 10, but **having relevant services apply the `tz` key** is a key Java 10 addition. Do not confuse "being able to read the key from `Locale`" with "every API automatically applies the key upon seeing a Locale."

Two different calls:

~~~java
formatter.withLocale(selectedLocale);   // sets the locale on the formatter
formatter.localizedBy(selectedLocale);  // additionally localizes zone/chronology...
~~~

These are **two illustrative calls** on an existing `DateTimeFormatter`. `withLocale` does not automatically establish an override zone from `tz` in Java 10+ examples, whereas `localizedBy` is designed to apply appropriate Unicode extensions, including **`tz`**. The practical section below tests this using `getZone()` and a fixed `Instant`.

### Use the `java.time` Library in New Code

`java.time.ZoneId`, `Instant`, `ZonedDateTime`, and `DateTimeFormatter` are the current APIs for time calculation and formatting. `java.text.DateFormat` still works and can pick up `tz` when creating locale-based instances, but new designs should prefer `java.time` for clearer data types and immutable APIs.

**Do not call `Locale.setDefault(...)` or `TimeZone.setDefault(...)` just to format time for a single user.** In a multi-user application, process-wide defaults are shared state and are not the place to store "User A's time zone."

## 3. Short `tz` Time-Zone Codes Differ from IANA `ZoneId` Names

Unicode CLDR defines **short time-zone IDs** for use in Unicode locale extensions. For example:

| `tz` Code in Locale | Corresponding Time Zone Semantically | Example Tag |
| --- | --- | --- |
| `uslax` | Los Angeles, USA (`America/Los_Angeles`) | `en-US-u-tz-uslax` |
| `usnyc` | New York, USA (`America/New_York`) | `en-US-u-tz-usnyc` |
| `jptyo` | Tokyo, Japan (`Asia/Tokyo`) | `ja-JP-u-tz-jptyo` |
| `gblon` | London, United Kingdom (`Europe/London`) | `en-GB-u-tz-gblon` |
| `vnsgn` | Ho Chi Minh City, Vietnam (IANA `Asia/Ho_Chi_Minh`; has alias `Asia/Saigon`) | `vi-VN-u-tz-vnsgn` |

**Note for Vietnam:** JDK 24 in the test environment can resolve `vnsgn` to the ID `Asia/Saigon`, a time-zone alias with the same meaning as `Asia/Ho_Chi_Minh`. The exact ID string returned by classes can be affected by CLDR/TZDB versions and aliases. When storing an explicit IANA selection in business data, use `ZoneId.of("Asia/Ho_Chi_Minh")` rather than asserting that `getZone().getId()` from a locale must always be a particular alias string.

### Do Not Put Full IANA Names Directly into `tz`

`America/Los_Angeles` is **not** a valid Unicode locale type to pass directly to `setUnicodeLocaleKeyword("tz", ...)`: `/` and `_` do not belong to BCP 47 type syntax. The proper forms are:

~~~java
Locale locale = Locale.forLanguageTag("en-US-u-tz-uslax");
ZoneId zone = ZoneId.of("America/Los_Angeles");
~~~

The two objects serve two distinct roles:

- **Locale + `tz`:** expresses localization preferences and time-zone preference using a CLDR short ID.
- **IANA `ZoneId`:** identifies the time zone used to compute offsets and DST per time-zone rules, tied to events, appointments, and instant conversions.

Do not call `ZoneId.of("uslax")`: `uslax` is not an IANA ZoneId that `ZoneId.of` is required to recognize. If you need to convert between CLDR codes and IANA IDs, use proper standard mapping data or a controlled application mapping table; the JDK does not guarantee a general helper turning arbitrary `tz` codes into IANA names simply via `ZoneId.of(type)`.

## 4. Complete Program 1 — Creating and Reading the `tz` Key

Save the file **`LocaleTzKeyDemo.java`**:

~~~java
import java.util.Locale;

public class LocaleTzKeyDemo {
    public static void main(String[] args) {
        Locale fromTag = Locale.forLanguageTag("en-US-u-tz-uslax");
        Locale fromBuilder = new Locale.Builder()
                .setLanguage("en")
                .setRegion("US")
                .setUnicodeLocaleKeyword("tz", "uslax")
                .build();

        System.out.println("tag=" + fromTag.toLanguageTag());
        System.out.println("tz-type=" + fromTag.getUnicodeLocaleType("tz"));
        System.out.println("builder-same=" + fromTag.equals(fromBuilder));
        System.out.println("language=" + fromTag.getLanguage());
        System.out.println("region=" + fromTag.getCountry());
        System.out.println("base-tz=" + Locale.US.getUnicodeLocaleType("tz"));
    }
}
~~~

Run command on a JDK supporting `--release 10`:

~~~bash
javac --release 10 LocaleTzKeyDemo.java
java LocaleTzKeyDemo
~~~

**Exact stdout:**

~~~text
tag=en-US-u-tz-uslax
tz-type=uslax
builder-same=true
language=en
region=US
base-tz=null
~~~

Explanation:

1. `Locale.forLanguageTag` and `Locale.Builder` produce equal Locales when components match.
2. `toLanguageTag` includes the `tz` key, preserving the time-zone choice inside the tag.
3. `getUnicodeLocaleType("tz")` returns `"uslax"`; the API does not automatically convert it to the IANA string `"America/Los_Angeles"`.
4. `Locale.US` has no `tz` key, so the method returns `null`. This **does not** mean the system has no time zone; it only means this Locale **has not declared a time-zone preference via extension**.
5. Language `en` and region `US` remain intact when the `tz` key is added.

**Takeaway:** `tz` is an **additional** preference on a Locale. You must pass that Locale to a service that supports `tz` so formatting uses the desired time zone.

## 5. How Does `DateTimeFormatter.localizedBy` Apply `tz`?

Since Java 10, `DateTimeFormatter.localizedBy(Locale)` returns a new formatter localized using relevant information in the Locale: calendar, numbering, region, and **time zone**. If the Locale has a supported `tz` code, the formatter receives an appropriate **override zone**.

~~~java
Locale laLocale = Locale.forLanguageTag("en-US-u-tz-uslax");

DateTimeFormatter formatter = DateTimeFormatter
        .ofPattern("uuuu-MM-dd HH:mm XXX", Locale.US)
        .localizedBy(laLocale);
~~~

This is a **code snippet inside a method**. `formatter.getZone()` on the tested JDK is `America/Los_Angeles`. Calling `formatter.format(Instant.parse("2024-01-15T12:00:00Z"))` formats the given UTC instant using Los Angeles time.

### Comparing `withLocale` and `localizedBy`

| Call | Essential Effect on `tz` | `getZone()` Result in Example |
| --- | --- | --- |
| `base.withLocale(laLocale)` | Sets Locale on the formatter; **does not apply an override time zone from `tz`** | `null` |
| `base.localizedBy(laLocale)` | Reads appropriate Unicode extensions and applies the time-zone preference | `America/Los_Angeles` |
| `base.withZone(ZoneId.of("UTC")).localizedBy(laLocale)` | Applies locale **after**, so the `tz` choice can replace the prior override zone | `America/Los_Angeles` |
| `base.localizedBy(laLocale).withZone(ZoneId.of("UTC"))` | Specifies `withZone(UTC)` **after**, so UTC wins | `UTC` |

**Call order matters.** If a formatter configuration involves both `tz` in a locale and an explicit `withZone(...)`, you must know which step is applied last. This is one reason to standardize **a single source of truth for time zone** per screen or API contract.

### Why Use a Fixed `Instant` When Testing?

`Instant` represents a point on the UTC timeline. Formatting an `Instant` into the Los Angeles time zone applies the zone rules valid for each date, so the offset can change due to DST:

- `2024-01-15T12:00:00Z` → `2024-01-15 04:00 -08:00`.
- `2024-07-15T12:00:00Z` → `2024-07-15 05:00 -07:00`.

**Do not use `OffsetDateTime.now()` or `LocalDateTime.now()` as expected data in deterministic unit tests**: results vary by execution time, system time zone, and DST dates. Using explicitly chosen timestamps makes tests repeatable.

## 6. Complete Program 2 — `withLocale`, `localizedBy`, and DST

Save **`LocalizedByTzDemo.java`**:

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class LocalizedByTzDemo {
    public static void main(String[] args) {
        Locale selected = Locale.forLanguageTag("en-US-u-tz-uslax");
        DateTimeFormatter base = DateTimeFormatter.ofPattern(
                "uuuu-MM-dd HH:mm XXX", Locale.US);
        DateTimeFormatter justLocale = base.withLocale(selected);
        DateTimeFormatter selectedZone = base.localizedBy(selected);

        System.out.println("base-zone=" + base.getZone());
        System.out.println("withLocale-zone=" + justLocale.getZone());
        System.out.println("localizedBy-zone=" + selectedZone.getZone());

        Instant winter = Instant.parse("2024-01-15T12:00:00Z");
        Instant summer = Instant.parse("2024-07-15T12:00:00Z");
        System.out.println("winter=" + selectedZone.format(winter));
        System.out.println("summer=" + selectedZone.format(summer));

        System.out.println("zone-then-localize=" +
                base.withZone(ZoneId.of("UTC"))
                        .localizedBy(selected).getZone());
        System.out.println("localize-then-zone=" +
                selectedZone.withZone(ZoneId.of("UTC")).getZone());
    }
}
~~~

Compile and run:

~~~bash
javac --release 10 LocalizedByTzDemo.java
java LocalizedByTzDemo
~~~

**Exact stdout in the tested JDK environment:**

~~~text
base-zone=null
withLocale-zone=null
localizedBy-zone=America/Los_Angeles
winter=2024-01-15 04:00 -08:00
summer=2024-07-15 05:00 -07:00
zone-then-localize=America/Los_Angeles
localize-then-zone=UTC
~~~

Meaning:

1. The original formatter has no override zone, so `getZone()` returns `null`.
2. `withLocale` **does not turn `tz-uslax` into an override zone**. For language-level localization needs, `withLocale` still has its own role, but it does not replace `localizedBy` in this example.
3. `localizedBy` recognizes `tz-uslax` and sets the Los Angeles time zone.
4. Winter and summer offsets differ because `tz` selects a **time-zone region with DST rules**, not a fixed offset like `-08:00`.
5. `withZone(UTC)` and `localizedBy(locale)` can overwrite each other depending on call order. This must be accounted for when configuring formatters across service layers.

**Portability note:** alias/zone ID names or localized data details can be affected by JDK and CLDR/TZDB versions. Business tests should verify the offset at fixed instants and the selected zone rather than locking onto translated display names or zone abbreviations that may change across locale datasets.

## 7. Selecting Time Zones Across Different Languages and Regions

The `tz` key is not restricted by the language in the Locale. `vi-VN-u-tz-uslax` still has Vietnamese language, while the **preferred time zone** is Los Angeles. This matters in international applications: a Vietnamese-speaking user does not necessarily want every appointment shown in Vietnam time.

Three typical examples:

~~~text
vi-VN-u-tz-vnsgn  -> Ho Chi Minh City time preference
ja-JP-u-tz-jptyo  -> Tokyo time preference
en-US-u-tz-usnyc  -> New York time preference
~~~

These tags can be used on a clock/notification screen for the same `Instant`. **The same Instant** is expressed in **different local times**; the instant itself does not change.

### `DateFormat` Also Reads `tz` via Locale Factories

JEP 314 also describes `java.text.DateFormat.get*Instance(..., locale)` creating formatters informed by `tz`. This API **remains in Java** and is useful when interoperating with existing systems. Nevertheless, new code should prefer `java.time.DateTimeFormatter` due to clearer data types and time configuration.

Do not try multiple `Locale` values and guess from display names like `PST`, `PDT`, or translated strings: those names depend on locale data, season, and provider. Use `ZoneId` and fixed test timestamps to verify.

## 8. Complete Program 3 — Vietnam, Tokyo, New York, and `DateFormat`

Save **`LocaleTzChoicesDemo.java`**:

~~~java
import java.text.DateFormat;
import java.time.Instant;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class LocaleTzChoicesDemo {
    static String display(Instant instant, Locale locale) {
        return DateTimeFormatter
                .ofPattern("uuuu-MM-dd HH:mm XXX", Locale.US)
                .localizedBy(locale)
                .format(instant);
    }

    public static void main(String[] args) {
        Instant fixed = Instant.parse("2024-01-15T12:00:00Z");

        Locale vietnam = Locale.forLanguageTag("vi-VN-u-tz-vnsgn");
        Locale tokyo = Locale.forLanguageTag("ja-JP-u-tz-jptyo");
        Locale newYork = Locale.forLanguageTag("en-US-u-tz-usnyc");

        System.out.println("vn-tz=" + vietnam.getUnicodeLocaleType("tz"));
        System.out.println("vn-time=" + display(fixed, vietnam));
        System.out.println("tokyo-time=" + display(fixed, tokyo));
        System.out.println("new-york-time=" + display(fixed, newYork));

        DateFormat oldApi = DateFormat.getDateTimeInstance(
                DateFormat.SHORT, DateFormat.SHORT, newYork);
        System.out.println("dateformat-zone=" +
                oldApi.getTimeZone().getID());
    }
}
~~~

Command:

~~~bash
javac --release 10 LocaleTzChoicesDemo.java
java LocaleTzChoicesDemo
~~~

**Exact stdout on the tested JDK:**

~~~text
vn-tz=vnsgn
vn-time=2024-01-15 19:00 +07:00
tokyo-time=2024-01-15 21:00 +09:00
new-york-time=2024-01-15 07:00 -05:00
dateformat-zone=America/New_York
~~~

`2024-01-15T12:00:00Z` corresponds to 19:00 in Ho Chi Minh City (+07:00), 21:00 in Tokyo (+09:00), and 7:00 AM in New York (-05:00 at that point in time). The same event is displayed in the time zone **requested by each Locale**.

The `dateformat-zone` line demonstrates that Java 10+ lets Locale-factory `DateFormat` instances understand `tz`. The program prints only the time-zone ID from `DateFormat`, not the full localized date sentence, to avoid over-claiming about text formatting that may differ across CLDR versions.

**Note on `vnsgn`:** the time displayed in the example does not depend on whether the provider returns the ID `Asia/Saigon` or its alias `Asia/Ho_Chi_Minh`; checking the hour/offset directly at a fixed instant is more resilient.

## 9. A `Locale` with `tz` Does Not Change the JVM Default Time Zone

A common false inference:

> “After creating `Locale.forLanguageTag("en-US-u-tz-uslax")`, the whole program switches to Los Angeles time.”

**False.** `Locale` holds metadata, and `DateTimeFormatter.localizedBy(locale)` applies that metadata to **the new formatter**. Creating a Locale or a formatter **does not call `TimeZone.setDefault(...)`**, **does not call `System.setProperty("user.timezone", ...)`**, and **does not modify `ZoneId.systemDefault()`**.

Distinguish clearly:

- `Locale.getDefault()`: the JVM's default locale choice for localization services.
- `TimeZone.getDefault()` and `ZoneId.systemDefault()`: the JVM's default time zone, derived from environment configuration and mutable via system APIs.
- `Locale.forLanguageTag("...-u-tz-...")`: a **specific** Locale carrying a `tz` preference.
- `formatter.localizedBy(locale)`: applies the preference to **that formatter instance**.
- `Instant`: an absolute point in time, not inherently bound to any local time zone.
- `ZoneId`: the IANA time zone needed to determine offset/DST rules for an instant or appointment.

**Avoid mutating process-wide defaults**, especially in web/multi-tenant applications. A user in New York and a user in Tokyo must have independent configurations rather than racing on `TimeZone.setDefault`.

### Do Not Pass a `tz` Code Directly to `ZoneId.of`

~~~java
Locale selected = Locale.forLanguageTag("en-US-u-tz-uslax");

// WRONG: uslax is a CLDR short ID, not an IANA ZoneId
// ZoneId.of("uslax");

// RIGHT: use the IANA ID when business logic needs an explicit ZoneId
ZoneId zone = ZoneId.of("America/Los_Angeles");
~~~

This snippet goes inside a method; the lines marked "WRONG" are **commented out** so the code remains runnable. On the tested JDK, `ZoneId.of("uslax")` throws `ZoneRulesException`. Other APIs such as `TimeZone.getTimeZone("uslax")` can **silently return `GMT` if the ID is unrecognized**; do not use that to "validate" a CLDR code.

## 10. Complete Program 4 — Invalid Code Errors and JVM Defaults

Save **`LocaleTzSafetyDemo.java`**:

~~~java
import java.time.ZoneId;
import java.time.DateTimeException;
import java.time.format.DateTimeFormatter;
import java.util.IllformedLocaleException;
import java.util.Locale;
import java.util.TimeZone;

public class LocaleTzSafetyDemo {
    public static void main(String[] args) {
        Locale selected = Locale.forLanguageTag("en-US-u-tz-uslax");
        ZoneId globalBefore = ZoneId.systemDefault();

        DateTimeFormatter fmt = DateTimeFormatter
                .ofPattern("uuuu-MM-dd HH:mm XXX")
                .localizedBy(selected);

        System.out.println("locale-chosen-zone=" + fmt.getZone());
        System.out.println("global-unchanged=" +
                globalBefore.equals(ZoneId.systemDefault()));

        try {
            ZoneId.of("uslax");
        } catch (DateTimeException expected) {
            System.out.println("ZoneId-short-key=" +
                    expected.getClass().getSimpleName());
        }

        System.out.println("TimeZone-short-key=" +
                TimeZone.getTimeZone("uslax").getID());

        try {
            new Locale.Builder().setLanguage("en")
                    .setUnicodeLocaleKeyword(
                            "tz", "America/Los_Angeles");
        } catch (IllformedLocaleException expected) {
            System.out.println("invalid-locale-type=" +
                    expected.getClass().getSimpleName());
        }

        Locale unknown = Locale.forLanguageTag("en-US-u-tz-zzzzz");
        System.out.println("unknown-type=" +
                unknown.getUnicodeLocaleType("tz"));
        System.out.println("unknown-resolved=" +
                DateTimeFormatter
                        .ofPattern("uuuu-MM-dd HH:mm XXX")
                        .localizedBy(unknown).getZone());
    }
}
~~~

Compile/run:

~~~bash
javac --release 10 LocaleTzSafetyDemo.java
java LocaleTzSafetyDemo
~~~

**Stdout verified on JDK 24:**

~~~text
locale-chosen-zone=America/Los_Angeles
global-unchanged=true
ZoneId-short-key=ZoneRulesException
TimeZone-short-key=GMT
invalid-locale-type=IllformedLocaleException
unknown-type=zzzzz
unknown-resolved=null
~~~

Careful explanation:

1. The `uslax` choice is applied to `fmt`; the JVM's default time zone is not changed in this example.
2. `ZoneId.of("uslax")` does not recognize CLDR short IDs. `TimeZone.getTimeZone("uslax")` on the tested JDK returns `GMT`—which can cause **silent time errors** if treated as a valid conversion.
3. `Locale.Builder` validates **syntax**: passing `America/Los_Angeles` as a Unicode locale type raises `IllformedLocaleException`.
4. `zzzzz` is a value that can be stored as a syntactically valid locale type, yet has no time-zone meaning recognized by the tested JDK; `localizedBy` does not set an override zone and returns `null`. Never treat every 3–8 character string as a valid time zone.
5. For user-supplied codes, verify **whether CLDR/JDK supports them** before using; do not rely solely on `getUnicodeLocaleType("tz") != null`. CLDR mappings can change/expand across data releases, so maintain an update strategy and clear error reporting.

**For cross-version tests:** fallback results or alias names from unsupported IDs may depend on implementation/data providers. The lines with `zzzzz` and `TimeZone.getTimeZone("uslax")` here illustrate observed behavior on JDK 24, **not a recommendation to rely on that fallback in business logic**.

## 11. Storing Instants vs. Time-Zone Preferences: Do Not Conflate Them

For appointments, transactions, or recurring jobs, you normally need to separate:

1. **Instant that occurred:** `Instant`, such as `2024-07-15T12:00:00Z`.
2. **Time zone for display:** an IANA `ZoneId` or a validated `tz` preference.
3. **Language and regional format:** `Locale`, e.g., `vi-VN` or `en-US`.
4. **Local time for a future appointment:** `LocalDateTime` **together with `ZoneId` and a DST handling policy**; do not store only a bare local time.

A single `Locale` string is not always sufficient for every purpose. Use `tz` to express a localization preference in BCP 47 when needed, but for time-related business data store an **IANA `ZoneId`** (such as `America/Los_Angeles` or `Asia/Ho_Chi_Minh`) when computing local times under real-world rules.

### Fixed Offsets Do Not Replace a Time Zone with DST

- `ZoneOffset.of("-08:00")` is a **fixed offset**, not changing across seasons.
- `ZoneId.of("America/Los_Angeles")` describes a **time-zone region** with date-based/historical offset rules; in 2024, winter is `-08:00` and summer is `-07:00`.
- `Locale.forLanguageTag("en-US-u-tz-uslax")` expresses a **preference for the Los Angeles zone via CLDR** when used with supporting services.

Using a fixed offset to schedule recurring meetings across months can produce the wrong hour when DST starts or ends. Use the chosen region's `ZoneId` along with policies for skipped or overlapping local times during DST transitions.

## 12. Complete Program 5 — One `Instant`, Multiple Display Time Zones

Save **`ExplicitZoneStorageDemo.java`**:

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class ExplicitZoneStorageDemo {
    public static void main(String[] args) {
        Instant timestamp = Instant.parse("2024-07-15T12:00:00Z");

        ZonedDateTime losAngeles = timestamp.atZone(
                ZoneId.of("America/Los_Angeles"));
        ZonedDateTime vietnam = timestamp.atZone(
                ZoneId.of("Asia/Ho_Chi_Minh"));

        DateTimeFormatter display = DateTimeFormatter.ofPattern(
                "uuuu-MM-dd HH:mm XXX", Locale.US);

        System.out.println("los-angeles=" +
                display.format(losAngeles));
        System.out.println("vietnam=" +
                display.format(vietnam));
        System.out.println("same-instant=" +
                losAngeles.toInstant().equals(vietnam.toInstant()));

        Locale vietnamLanguageLaZone =
                Locale.forLanguageTag("vi-VN-u-tz-uslax");
        DateTimeFormatter fromLocale =
                display.localizedBy(vietnamLanguageLaZone);

        System.out.println("language=" +
                vietnamLanguageLaZone.getLanguage());
        System.out.println("locale-zone=" + fromLocale.getZone());
        System.out.println("locale-display=" +
                fromLocale.format(timestamp));
    }
}
~~~

Run:

~~~bash
javac --release 10 ExplicitZoneStorageDemo.java
java ExplicitZoneStorageDemo
~~~

**Stdout in the test environment:**

~~~text
los-angeles=2024-07-15 05:00 -07:00
vietnam=2024-07-15 19:00 +07:00
same-instant=true
language=vi
locale-zone=America/Los_Angeles
locale-display=2024-07-15 05:00 -07:00
~~~

What the program demonstrates:

- One `Instant` can be viewed across multiple time zones without becoming a different instant.
- `ZonedDateTime` carries explicit zone information; `DateTimeFormatter` uses that zone when formatting.
- A Locale with language `vi` carrying `tz-uslax` still selects Los Angeles time via `localizedBy`. **Language does not determine time zone**.
- For Locale-based display APIs, `tz` can be used; for business logic needing instants, appointments, and time-rule updates, continue using `Instant`/`ZoneId`.
- `same-instant=true` confirms that changing the viewing zone is different from shifting the instant on the timeline.

## 13. Designing a Real-World "Choose Time Zone" Feature

A system with a user profile screen should follow clear steps:

1. **Choose the identifier source:** store an IANA `ZoneId` for appointments/business data, or store a CLDR `tz` code if a specific BCP 47 protocol requires it. If both are needed, store a controlled mapping.
2. **Display user labels:** the `Locale` language and localized time-zone labels are only for UI; never use display name strings as technical IDs.
3. **Validate selections:** accept only IDs or `tz` codes supported by the runtime and mapping data. **Do not assume every syntactically valid BCP 47 type is a valid zone.**
4. **Apply to formatting:** when given a BCP 47 Locale with a valid `tz`, use `DateTimeFormatter.localizedBy(locale)`; when you already have a validated IANA `ZoneId`, use `DateTimeFormatter.withZone(zone)` so the source of truth is explicit.
5. **Do not mutate JVM defaults:** never call `TimeZone.setDefault` per request or per user. `java.time` formatters are immutable and easily reusable when state is not unintentionally mutated.
6. **Store and transmit events:** use `Instant` to represent a point in time; use `ZoneId` when preserving regional preferences or computing schedules.
7. **Handle DST:** if a user selects Los Angeles, test both `-08:00` and `-07:00` dates as well as seasonal transition times if scheduling.
8. **Update time-zone data:** CLDR/TZDB update when laws and aliases change; do not hardcode fixed offsets or translated zone names.
9. **Test UI output:** supply the same `Instant`, set different `Locale` or `ZoneId` values, and assert expected hours/offsets.
10. **Notify on invalid codes:** unsupported selections must be rejected or fall back transparently per product policy. Do not silently fall back to GMT without the user knowing.

### Pattern When the Application Already Has a `ZoneId`

~~~java
static String renderTimestamp(Instant when, String ianaZone) {
    ZoneId zone = ZoneId.of(ianaZone);
    DateTimeFormatter fmt = DateTimeFormatter.ofPattern(
            "uuuu-MM-dd HH:mm XXX", Locale.US).withZone(zone);
    return fmt.format(when);
}
~~~

This is an **illustrative method**, requiring `Instant`, `ZoneId`, `DateTimeFormatter`, and `Locale`. `ZoneId.of` takes an IANA ID like `America/Los_Angeles`; it does not accept `uslax` merely because that string is valid in BCP 47 `tz`.

### Pattern When the Input Is a `Locale` with `tz`

~~~java
static String renderWithLocale(Instant when, Locale selected) {
    DateTimeFormatter fmt = DateTimeFormatter
            .ofPattern("uuuu-MM-dd HH:mm XXX")
            .localizedBy(selected);

    if (fmt.getZone() == null) {
        throw new IllegalArgumentException(
                "Locale does not specify a supported time zone");
    }
    return fmt.format(when);
}
~~~

This is an **illustrative method**. It only accepts a Locale when localization yields an override zone. In real applications, explicitly define the supported whitelist/CLDR source for choices, because a Locale being syntactically valid for `tz` does not guarantee a valid time zone.

Do not hardcode non-localized error messages in production i18n logic if the project requires messages in the user's language; the message above simply illustrates throwing an error when mapping fails.

## 14. Common Misconceptions

| Misconception | Why Is It Wrong? | Right Approach |
| --- | --- | --- |
| `en-US` suffices to infer Los Angeles | The US has multiple time zones | Select `tz-uslax` or an explicit `ZoneId` |
| `tz` can hold `America/Los_Angeles` | That is not a syntactically valid BCP 47 type | Use `uslax` in Locale, IANA ID in `ZoneId` |
| `ZoneId.of("uslax")` returns Los Angeles | `uslax` is a CLDR short ID, not an IANA ID | Use mapped/validated IDs |
| Calling `withLocale` always applies `tz` | `withLocale` does not set an override zone here | Use `localizedBy` to apply Unicode extensions |
| Creating a Locale with `tz` changes JVM-wide time | Locale only carries data; it does not mutate defaults | Use formatters configured per request |
| `tz-uslax` means a fixed `-08:00` offset | LA has seasonal DST | Use a zone with `ZoneRules` and `Instant` |
| Every syntactically valid `tz` type is recognized | BCP 47 syntax differs from CLDR semantic validity | Validate against supported mapping data |
| Using `TimeZone.getTimeZone("uslax")` to convert codes | The API may return GMT on unrecognized input | Use standard mapping and validation |
| Using display name `"PST"` as a stable ID | Display names/abbreviations are ambiguous and mutable | Store IANA `ZoneId` or validated CLDR short ID |
| Passing `Instant` to a formatter with no zone | Local time fields cannot be inferred from a bare Instant | Attach a zone via `localizedBy` or `withZone` |
| Calling `Locale.setDefault` per user | Mutates process-wide state, causing request races | Pass explicit Locale/zone per formatting call |
| Hardcoding `Asia/Saigon` vs `Asia/Ho_Chi_Minh` across all JDKs | Aliases/IDs can be handled differently across providers | Check `ZoneRules`, offset, and chosen IANA ID |
| Treating `java.text.DateFormat` as best for all new code | `java.time` provides a clearer Instant/ZoneId/formatter model | Prefer `java.time`; integrate `DateFormat` only when warranted |
| Testing with `now()` and asserting a fixed hour | Current time and default time zone change | Use `Instant.parse` with fixed timestamps |

## 15. Testing Checklist for Code Using the `tz` Key

Test at least the following cases:

1. **Valid syntax:** `Locale.forLanguageTag("en-US-u-tz-uslax")` retains the tag and `getUnicodeLocaleType("tz")` returns `uslax`.
2. **Builder creation:** equals the Locale built from BCP 47 when language, region, and type match.
3. **Absent `tz`:** `Locale.US.getUnicodeLocaleType("tz") == null`; the application must have a clear fallback policy.
4. **Present `tz` with unsupported type:** test a syntactically valid but unregistered code; do not treat it as valid by default.
5. **API distinction:** `withLocale` does not set a zone from `tz` in the tested scenario, while `localizedBy` applies the zone.
6. **Winter and summer instants:** for Los Angeles, `2024-01-15T12:00:00Z` and `2024-07-15T12:00:00Z` produce different offsets.
7. **Language independent of time zone:** `vi-VN-u-tz-uslax` must use Vietnamese (via Locale) and Los Angeles time (via `tz`); do not force Vietnam time from the language tag.
8. **JVM defaults untouched:** creating per-user formatters must not alter `ZoneId.systemDefault()`.
9. **IANA vs. CLDR strings:** `ZoneId.of("America/Los_Angeles")` is valid, whereas `ZoneId.of("uslax")` is not a code-conversion API.
10. **Override order:** `localizedBy` followed by `withZone` can yield a different zone than `withZone` followed by `localizedBy`.
11. **Data providers:** do not assert translated time-zone names, alias names, or locale-data order unless they are part of the application contract.
12. **Future appointments:** a zone with DST must apply the zone rules at the appointment date, not the current date's offset for all dates.

A good test compares fixed timestamps, `formatter.getZone()` where meaningful, and the offset at a specific `Instant`. Testing any obscure or provider-absent locale also requires knowing the runtime's installed dataset scope.

## 16. Self-Check Questions

1. In `en-US-u-tz-uslax`, what are the language, region, Unicode extension key, and type?
2. What string does `getUnicodeLocaleType("tz")` return for that tag? Does it directly return `America/Los_Angeles`?
3. From which Java version and JEP did Java add support for applying the `tz` key in relevant services?
4. Do `DateTimeFormatter.withLocale(locale)` and `localizedBy(locale)` behave the same regarding setting an override zone from `tz`?
5. Why is the short code `uslax` needed instead of writing `America/Los_Angeles` right after `u-tz-`?
6. Why does the same `2024-01-15T12:00:00Z` display as 04:00 in Los Angeles and 21:00 in Tokyo?
7. Does choosing `vi-VN-u-tz-uslax` force displaying Vietnam time just because the language is `vi`?
8. Does creating a Locale with `tz` automatically call `TimeZone.setDefault` or alter `ZoneId.systemDefault`?
9. If a user selects Los Angeles, should `-08:00` be stored as a permanent offset?
10. Why is `ZoneId.of("uslax")` not how you apply the `tz` key?
11. If a tag has syntactically valid `tz-zzzzz`, is the runtime guaranteed to recognize it as a valid time zone?
12. When an application must schedule appointments and store timestamps, should it store `Instant`/`ZoneId` or only a translated region name string?

**Answers:**

1. `en` = language, `US` = region, `u` = Unicode extension, `tz` = key, `uslax` = type.
2. Returns `uslax`; does not automatically convert to an IANA ID.
3. Java 10, per **JEP 314**.
4. No; `localizedBy` applies the zone choice from the extension when supported, whereas `withLocale` does not turn `tz` into an override zone.
5. Unicode BCP 47 uses short type codes per CLDR; IANA names contain `/` and `_`, which do not conform to that type syntax.
6. One Instant is interpreted under different time-zone rules and offsets.
7. No. `tz-uslax` selects Los Angeles even when the language is Vietnamese.
8. No.
9. No; the Los Angeles zone has DST rules and its offset changes by date.
10. `uslax` is a CLDR short ID, not an IANA `ZoneId` guaranteed to be accepted by `ZoneId.of`.
11. No; valid syntax does not guarantee the type is registered or has a supported mapping.
12. Use `Instant` to store the point in time and `ZoneId` for the zone/appointment; Locale/`tz` can be stored separately as a localization preference.

## 17. Still-Applicable Official Documentation

- **OpenJDK — JEP 314, Additional Unicode Language-Tag Extensions (Java 10):** https://openjdk.org/jeps/314
- **Oracle — Internationalization Enhancements in JDK 10:** https://docs.oracle.com/javase/10/intl/internationalization-enhancements-jdk-10.htm
- **Oracle Javadoc — `Locale` and Unicode Locale Extension, Java SE 26:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html
- **Oracle Javadoc — `Locale.Builder`, `setUnicodeLocaleKeyword`:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.Builder.html
- **Oracle Javadoc — `DateTimeFormatter.localizedBy` and `withLocale`:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html
- **Oracle Javadoc — `ZoneId` and timezone rules:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneId.html
- **Oracle Javadoc — `TimeZone`, note on fallback for invalid IDs:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/TimeZone.html
- **Unicode CLDR — Unicode Timezone Identifier and short IDs:** https://www.unicode.org/reports/tr35/
- **Unicode CLDR — Time Zone Identifiers and relating short IDs to TZDB/IANA:** https://unicode.org/reports/tr35/tr35.html

**Key takeaway:** `tz` is **the time-zone preference key in the Unicode locale extension**, e.g., `en-US-u-tz-uslax`. Java 10+ provides `DateTimeFormatter.localizedBy(locale)` to apply this preference to date-time formatting; plain `withLocale` does not replace it. **Do not confuse short `tz` codes with IANA `ZoneId`, do not use fixed offsets instead of DST-aware zones, and do not mutate the JVM-wide default time zone per user.** Use `Instant` and `ZoneId` when storing/computing time, and use a validated `Locale` with `tz` when representing a localization preference.