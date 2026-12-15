# Chronology and ISO, Japanese, Hijrah, Minguo, and Thai Calendars in Java

## 1. Objectives and Big Picture

A point on the timeline does not necessarily have only one way of writing **year–month–day**. The Gregorian/ISO date `2024-01-01` can be represented in the Japanese era calendar, the Republic of China (Minguo) calendar, the Thai Buddhist calendar, or the Islamic Hijrah calendar. All of them can denote the **exact same physical date**, yet the **year, era, month, and day** fields can carry different values and meanings.

Since Java 8, the `java.time.chrono` package provides APIs for working with multiple **calendar systems**:

- `IsoChronology` — the ISO-8601 calendar, the foundation of `LocalDate`, `LocalDateTime`, and `ZonedDateTime`.
- `JapaneseChronology` — the Japanese imperial era calendar, with years counted within eras.
- `HijrahChronology` — the lunar Hijrah calendar; the JDK default is the Umm al-Qura variant.
- `MinguoChronology` — the Minguo calendar, where ROC year 1 corresponds to ISO year 1912.
- `ThaiBuddhistChronology` — the Thai Buddhist calendar, where current years relate via `ISO year + 543`.

This lesson will help you:

1. Understand `Chronology`, `ChronoLocalDate`, `Era`, and `EPOCH_DAY`.
2. Use each calendar within its supported scope; convert the **same date** between ISO, Japanese, Hijrah, Minguo, and Thai.
3. Distinguish **proleptic year**, **year-of-era**, and era start dates.
4. Determine when dates in two calendars represent the same day, and why `equals` differs from `isEqual`.
5. Look up calendars by ID or BCP 47 locale extension, and use chronology-aware formatters when needed.
6. Understand how Hijrah lunar months differ from ISO months and how data has **variants, versions, and bounds**.
7. Perform date arithmetic and combine times/time zones with the right chronology.
8. Design data models: prefer **ISO dates for storage and exchange**; use local calendars primarily for display or explicit domain logic.
9. Write **runnable Java 17+ examples** with verified outputs, without relying on legacy APIs.

**Most important rule from the Oracle docs:** most application systems should use the ISO classes in `java.time` for storage and communication across databases, networks, and services; use `java.time.chrono` only when a non-ISO calendar is genuinely required. Separating the *physical date* from *calendar notation* reduces bugs and prevents misapplying lunar, era, or policy-driven rules.

## 2. API Components and Relationships

| Component | Purpose | Example |
| --- | --- | --- |
| `Chronology` | Contract defining the rules of a calendar system | `JapaneseChronology.INSTANCE` |
| `ChronoLocalDate` | Date without time/zone in a chronology | `JapaneseDate`, `HijrahDate`, `LocalDate` |
| `ChronoLocalDateTime` | Local date and time in a chronology | `japanese.atTime(LocalTime.NOON)` |
| `ChronoZonedDateTime` | Date-time in a chronology attached to a zone | `chronoDateTime.atZone(ZoneId.of("Asia/Tokyo"))` |
| `Era` | Major division of a calendar timeline | `JapaneseEra.REIWA` |
| `ChronoPeriod` | Amount of years/months/days within a chronology | `MinguoChronology.INSTANCE.period(1, 0, 0)` |
| `ChronoField.EPOCH_DAY` | Day count from ISO epoch, independent of calendar notation | `2024-01-01` has epoch day `19723` |
| `Chronology.date(TemporalAccessor)` | Construct a date in the target calendar from sufficient temporal data | `JapaneseChronology.INSTANCE.date(isoDate)` |
| `LocalDate.from(TemporalAccessor)` | Obtain the ISO representation of the same date | `LocalDate.from(japaneseDate)` |

Most classes above are **immutable and thread-safe**; `plus`, `minus`, and `with` return new values. `Chronology` and other calendar dates do not mean the UTC clock has changed: a calendar system only determines how **days are partitioned, numbered, and named**.

**Do not use legacy `Calendar`/`Date`** as the primary mechanism for handling non-ISO calendars in new code. `java.time` and `java.time.chrono` are the current APIs, providing explicit conversions and immutability.

## 3. `EPOCH_DAY`: The Key Reference for the Same Day

Every standard `ChronoLocalDate` can convert to an **epoch day**: the number of days since `1970-01-01` in ISO. Two representations in different calendars refer to the same day if and only if their `toEpochDay()` values match, independent of year/era naming.

For instance, `LocalDate.of(2024, 1, 1).toEpochDay()` is **19723**. Converting `LocalDate` across chronologies keeps the epoch day **unchanged**; only the calendar label differs.

Save as `ChronologyOverviewDemo.java`:

```java
import java.time.LocalDate;
import java.time.chrono.ChronoLocalDate;
import java.time.chrono.Chronology;
import java.time.chrono.HijrahChronology;
import java.time.chrono.IsoChronology;
import java.time.chrono.JapaneseChronology;
import java.time.chrono.MinguoChronology;
import java.time.chrono.ThaiBuddhistChronology;
import java.util.List;

public class ChronologyOverviewDemo {
    public static void main(String[] args) {
        LocalDate iso = LocalDate.of(2024, 1, 1);
        List<Chronology> calendars = List.of(
                IsoChronology.INSTANCE,
                JapaneseChronology.INSTANCE,
                HijrahChronology.INSTANCE,
                MinguoChronology.INSTANCE,
                ThaiBuddhistChronology.INSTANCE);

        for (Chronology chronology : calendars) {
            ChronoLocalDate date = chronology.date(iso);
            boolean sameEpochDay =
                    date.toEpochDay() == iso.toEpochDay();
            boolean roundTrip =
                    LocalDate.from(date).equals(iso);
            System.out.println(chronology.getId() +
                    " | epochDaySame=" + sameEpochDay +
                    " | roundTrip=" + roundTrip);
        }
    }
}
```

Run:

```bash
javac ChronologyOverviewDemo.java
java ChronologyOverviewDemo
```

Stdout:

```text
ISO | epochDaySame=true | roundTrip=true
Japanese | epochDaySame=true | roundTrip=true
Hijrah-umalqura | epochDaySame=true | roundTrip=true
Minguo | epochDaySame=true | roundTrip=true
ThaiBuddhist | epochDaySame=true | roundTrip=true
```

**Why not print the raw Hijrah date in this example's stdout?** Supported Hijrah variants rely on JDK calendar data that may receive updates across distributions or versions. Verifying **equal epoch day and round-trip** is more resilient than pinning specific lunar date strings in a test intended to run across environments.

**Range note:** Not every chronology supports every representable `LocalDate`; for example, the JDK's Japanese calendar has historical bounds, and Hijrah has data for a bounded range of years. Attempting to convert a date outside supported bounds can throw `DateTimeException`. The example `2024-01-01` lies within the common range of all listed calendars, which does not imply every year in `LocalDate` is convertible.

## 4. `IsoChronology`: Stable Foundation for Application Data

`IsoChronology.INSTANCE` represents the ISO-8601 calendar based on the mathematically extended (proleptic) Gregorian calendar. It is the default calendar of common classes:

- `LocalDate`, `LocalTime`, `LocalDateTime`.
- `OffsetDateTime`, `ZonedDateTime` when representing ISO date-times.
- `Instant` is a point on the timeline and carries no local chronology.
- `DateTimeFormatter.ISO_LOCAL_DATE` and ISO formatters per contract.

For most applications, store **date-only** values as `LocalDate`, store **absolute points in time** as `Instant`, and format into a chronology/locale at the UI layer when required.

`LocalDate` implements `ChronoLocalDate`, so it can participate in chronology-generic APIs. However, you **should not** design every domain method around `ChronoLocalDate` if the system uses only ISO: generic code can obscure calendar assumptions and cause unexpected month/year arithmetic or parsing behavior.

Save `IsoAndEpochDemo.java`:

```java
import java.time.LocalDate;
import java.time.chrono.Chronology;
import java.time.chrono.IsoChronology;
import java.time.temporal.ChronoField;

public class IsoAndEpochDemo {
    public static void main(String[] args) {
        LocalDate iso = LocalDate.of(2024, 1, 1);

        System.out.println("chronology = " +
                Chronology.from(iso).getId());
        System.out.println("instance = " +
                (Chronology.from(iso) == IsoChronology.INSTANCE));
        System.out.println("epochDay = " + iso.toEpochDay());
        System.out.println("epochField = " +
                iso.getLong(ChronoField.EPOCH_DAY));
        System.out.println("roundTrip = " +
                LocalDate.ofEpochDay(iso.toEpochDay()));
    }
}
```

```bash
javac IsoAndEpochDemo.java
java IsoAndEpochDemo
```

```text
chronology = ISO
instance = true
epochDay = 19723
epochField = 19723
roundTrip = 2024-01-01
```

**`EPOCH_DAY` is measured in days**, not epoch milliseconds or seconds. Do not turn it into an `Instant` by assuming a day is always 24 local hours and arbitrarily multiplying by 86,400: local days in zones with offset transitions can differ from 24 elapsed hours. If a timestamp is needed, add a time of day and appropriate zone/offset per business rules.

## 5. Japanese Calendar: `JapaneseChronology` and `JapaneseEra`

`JapaneseChronology` is used for the Japanese imperial era calendar. Month/day structure and leap-year rules match ISO, while **era names and year-of-era numbers** change when a new era begins.

Historical examples:

- `2019-04-30` (ISO) belongs to **Heisei 31**.
- `2019-05-01` (ISO) belongs to **Reiwa 1**.
- `2024-01-01` (ISO) belongs to **Reiwa 6**.

Unlike continuously numbered calendars, Japanese `YEAR_OF_ERA` **resets when entering a new era**. Meanwhile, `ChronoField.YEAR` (proleptic year) in Japan aligns with the ISO year in the Java API.

For 2019, **never** use `yearOfEra=1` alone without `era` to identify a date: Heisei 1 and Reiwa 1 are not the same period. Constructing dates via `JapaneseDate.of(era,yearOfEra,month,day)` must be **valid within that specific era**; `2019-04-30` does not belong to Reiwa.

Save `JapaneseEraBoundaryDemo.java`:

```java
import java.time.DateTimeException;
import java.time.LocalDate;
import java.time.chrono.JapaneseDate;
import java.time.chrono.JapaneseEra;
import java.time.temporal.ChronoField;

public class JapaneseEraBoundaryDemo {
    private static void show(LocalDate iso) {
        JapaneseDate japanese = JapaneseDate.from(iso);
        System.out.println(iso + " -> era=" +
                japanese.getEra() + ", yearOfEra=" +
                japanese.get(ChronoField.YEAR_OF_ERA) +
                ", isoYear=" +
                japanese.get(ChronoField.YEAR));
    }

    public static void main(String[] args) {
        show(LocalDate.of(2019, 4, 30));
        show(LocalDate.of(2019, 5, 1));
        show(LocalDate.of(2024, 1, 1));

        JapaneseDate valid = JapaneseDate.of(
                JapaneseEra.REIWA, 1, 5, 1);
        System.out.println("valid = " +
                LocalDate.from(valid));

        try {
            JapaneseDate.of(JapaneseEra.REIWA, 1, 4, 30);
            System.out.println("unexpected");
        } catch (DateTimeException ex) {
            System.out.println("invalid era date rejected");
        }
    }
}
```

```bash
javac JapaneseEraBoundaryDemo.java
java JapaneseEraBoundaryDemo
```

```text
2019-04-30 -> era=Heisei, yearOfEra=31, isoYear=2019
2019-05-01 -> era=Reiwa, yearOfEra=1, isoYear=2019
2024-01-01 -> era=Reiwa, yearOfEra=6, isoYear=2024
valid = 2019-05-01
invalid era date rejected
```

**Historical limit:** Java supports the Japanese calendar from the Gregorian portion corresponding to **Meiji 6, 1873-01-01** onward; earlier dates are outside `JapaneseChronology`'s supported range. Never assume every ISO date from antiquity can be converted to a `JapaneseDate`. The era list can also be updated when Japan proclaims a new era; avoid hardcoding "the latest era is always Reiwa" in long-lived applications.

### 5.1. Era and Proleptic Year Are Not the Same Field

`japanese.get(ChronoField.YEAR_OF_ERA)` returns the year within the era; `japanese.get(ChronoField.YEAR)` returns the chronology's proleptic year (which matches the ISO year in the JDK's Japanese calendar). `getEra()` returns `JapaneseEra`. To uniquely identify a Japanese calendar date, you need **era + yearOfEra + month + day**, or `EPOCH_DAY`/ISO date if the goal is storing an exact physical date.

Even in Japanese dates, `2024-02-29` is still an ISO leap day because this calendar uses the same month/day structure as ISO. Never copy this assumption to Hijrah, where month/year length rules are completely different.

## 6. Republic of China Calendar: `MinguoChronology`

The Minguo calendar is used in Taiwan contexts. Relationships defined in the JDK:

- `1912-01-01` ISO = **Minguo ROC 1-01-01**.
- `2024-01-01` ISO = **Minguo ROC 113-01-01**.
- For the current era, Minguo proleptic year equals **ISO year − 1911**.
- Months, days, and leap years follow the ISO calendar.

This system has eras `MinguoEra.ROC` and `MinguoEra.BEFORE_ROC`. When moving prior to 1912, do not display a negative number as "ROC negative year"; follow proleptic year/era rules and the chronology's formatting conventions.

Save `MinguoCalendarDemo.java`:

```java
import java.time.LocalDate;
import java.time.chrono.MinguoChronology;
import java.time.chrono.MinguoDate;
import java.time.chrono.MinguoEra;
import java.time.temporal.ChronoField;

public class MinguoCalendarDemo {
    public static void main(String[] args) {
        MinguoDate first = MinguoDate.of(1, 1, 1);
        MinguoDate year113 = MinguoDate.of(113, 1, 1);

        System.out.println("ROC1ISO = " +
                LocalDate.from(first));
        System.out.println("ROC113ISO = " +
                LocalDate.from(year113));
        System.out.println("era = " +
                year113.getEra());
        System.out.println("yearOfEra = " +
                year113.get(ChronoField.YEAR_OF_ERA));
        System.out.println("yearField = " +
                year113.get(ChronoField.YEAR));
        System.out.println("eraMatch = " +
                (year113.getEra() == MinguoEra.ROC));
        System.out.println("leap113 = " +
                MinguoChronology.INSTANCE.isLeapYear(113));
    }
}
```

```bash
javac MinguoCalendarDemo.java
java MinguoCalendarDemo
```

```text
ROC1ISO = 1912-01-01
ROC113ISO = 2024-01-01
era = ROC
yearOfEra = 113
yearField = 113
eraMatch = true
leap113 = true
```

`MinguoChronology` is **ISO-based** in month/day/leap-year structure, yet "year 113" is not "ISO year 113". In public APIs, never let clients guess the chronology from the magnitude of the year; data contracts must specify calendar and era explicitly or exchange ISO dates.

## 7. Thai Buddhist Calendar: `ThaiBuddhistChronology`

`ThaiBuddhistChronology` represents the Thai Buddhist calendar. In Java's chronology:

- Thai Buddhist proleptic year equals **ISO year + 543**.
- Months and days match ISO.
- Leap-year rules match ISO.
- For the current era, `ThaiBuddhistEra.BE` represents the Buddhist Era; the preceding era is `BEFORE_BE`.

Examples:

- `2024-01-01` ISO = **Thai Buddhist BE 2567-01-01**.
- `1941-01-01` ISO = **Thai Buddhist BE 2484-01-01**.

**Do not apply the +543 formula to other calendars** (especially Hijrah), and do not use this arithmetic to infer cultural/historical policies beyond Java's API contract. Consistent conversion within the JDK is what matters.

Save `ThaiBuddhistCalendarDemo.java`:

```java
import java.time.LocalDate;
import java.time.chrono.ThaiBuddhistChronology;
import java.time.chrono.ThaiBuddhistDate;
import java.time.chrono.ThaiBuddhistEra;
import java.time.temporal.ChronoField;

public class ThaiBuddhistCalendarDemo {
    public static void main(String[] args) {
        ThaiBuddhistDate thai =
                ThaiBuddhistDate.from(LocalDate.of(2024, 1, 1));

        System.out.println("ISO = " + LocalDate.from(thai));
        System.out.println("year = " +
                thai.get(ChronoField.YEAR));
        System.out.println("yearOfEra = " +
                thai.get(ChronoField.YEAR_OF_ERA));
        System.out.println("era = " + thai.getEra());
        System.out.println("eraMatch = " +
                (thai.getEra() == ThaiBuddhistEra.BE));
        System.out.println("leap2567 = " +
                ThaiBuddhistChronology.INSTANCE.isLeapYear(2567));
        System.out.println("builtSame = " +
                ThaiBuddhistDate.of(2567, 1, 1)
                        .isEqual(thai));
    }
}
```

```bash
javac ThaiBuddhistCalendarDemo.java
java ThaiBuddhistCalendarDemo
```

```text
ISO = 2024-01-01
year = 2567
yearOfEra = 2567
era = BE
eraMatch = true
leap2567 = true
builtSame = true
```

**Important formatting point:** To print a date in the Thai Buddhist calendar, configure the formatter with Thai chronology and an appropriate locale; when storing in the database as an ISO calendar date, use `LocalDate.from(thaiDate)`. The UI can display year 2567 while querying accurately by ISO date 2024.

## 8. Hijrah Calendar: Lunar, Multiple Variants, and Data Bounds

`HijrahChronology` is the Islamic calendar system based on lunar months. The built-in default variant on the JDK is **`HijrahChronology.INSTANCE`**, with chronology ID `Hijrah-umalqura` and calendar type `islamic-umalqura`.

**Core differences from ISO/Japanese/Minguo/ThaiBuddhist:**

- Hijrah months normally have **29 or 30 days**.
- Hijrah years have **354 or 355 days**.
- Month start dates can vary by **calendar variant** (astronomical calculation vs. sighting) and published data.
- Hijrah year/month/day **cannot** be computed by adding a constant offset to ISO years.
- The year range supported by the JDK for each variant is finite and driven by configuration data, so not every `LocalDate` can be converted.

`HijrahChronology.INSTANCE` **does not represent every Islamic calendar in every country or locality**. `HijrahDate` is built from the selected variant; to match a calendar recognized by a specific authority, verify the variant and data source being used.

This is a frequent source of business errors in religious calendars, holidays, Hijrah-dated records, and regional regulations. When two systems display different Hijrah dates for the same ISO date, do not assume one is "broken" without checking the variant and calendar data.

Save `HijrahCalendarDemo.java`:

```java
import java.time.LocalDate;
import java.time.chrono.HijrahChronology;
import java.time.chrono.HijrahDate;
import java.time.chrono.Chronology;
import java.time.temporal.ChronoField;

public class HijrahCalendarDemo {
    public static void main(String[] args) {
        LocalDate iso = LocalDate.of(2024, 1, 1);
        HijrahDate hijrah = HijrahDate.from(iso);

        System.out.println("id = " +
                HijrahChronology.INSTANCE.getId());
        System.out.println("calendarType = " +
                HijrahChronology.INSTANCE.getCalendarType());
        System.out.println("roundTrip = " +
                LocalDate.from(hijrah));
        System.out.println("sameEpochDay = " +
                (hijrah.toEpochDay() == iso.toEpochDay()));
        System.out.println("monthIs29Or30 = " +
                (hijrah.lengthOfMonth() == 29 ||
                 hijrah.lengthOfMonth() == 30));
        System.out.println("yearIs354Or355 = " +
                (hijrah.lengthOfYear() == 354 ||
                 hijrah.lengthOfYear() == 355));
        System.out.println("sameChronology = " +
                (Chronology.from(hijrah) ==
                 HijrahChronology.INSTANCE));
    }
}
```

```bash
javac HijrahCalendarDemo.java
java HijrahCalendarDemo
```

```text
id = Hijrah-umalqura
calendarType = islamic-umalqura
roundTrip = 2024-01-01
sameEpochDay = true
monthIs29Or30 = true
yearIs354Or355 = true
sameChronology = true
```

The example verifies **lunar month/year invariants** and preservation of the physical date without hardcoding a specific Hijrah date string in stdout. Formatting Hijrah dates requires selecting the right calendar type/locale and testing against the deployed JDK/tzdb/chronology data.

### 8.1. Limits and Versioning of Hijrah Data

Oracle documentation notes that variants can be defined via calendar configuration data containing ID, type, ISO anchor points, and month lengths over a range of years. This data source can be extended or adjusted in JDK updates or vendor configurations.

Consequently:

- `HijrahDate.from(isoDate)` can throw `DateTimeException` if out of range.
- Never hardcode a universal lower/upper bound across all JDKs and variants.
- For auditable systems, store the **corresponding ISO date**, the Hijrah variant identifier, and the data version used if historical display must be reproduced.
- If an app handles religious calendars or dates declared by a specific authority, cross-check with that authoritative calendar source rather than assuming `Hijrah-umalqura` is the only option.

Technical note: `Chronology.getAvailableChronologies()` may return additional provider-supplied calendars. Never rely on a fixed count of "definitely five systems" across environments.

## 9. Creating Dates via `Chronology` or Concrete Classes

When the calendar type is known at compile time, using the concrete class is usually best:

```java
JapaneseDate japanese = JapaneseDate.from(iso);
MinguoDate minguo = MinguoDate.from(iso);
ThaiBuddhistDate thai = ThaiBuddhistDate.from(iso);
HijrahDate hijrah = HijrahDate.from(iso);
```

*This is a snippet with `iso` of type `LocalDate` and matching imports. Works only when the date falls within the target chronology's supported range.*

When the input selects the chronology at runtime, you can use:

```java
Chronology calendar = Chronology.of("Japanese");
ChronoLocalDate result = calendar.date(iso);
LocalDate stable = LocalDate.from(result);
```

*Snippet assumes `iso`, `Chronology`, `ChronoLocalDate`, and `LocalDate` are declared/imported.*

Other forms:

- `chronology.date(year, month, day)` uses the chronology's **proleptic-year**, not an arbitrary `year-of-era`.
- `chronology.date(era, yearOfEra, month, day)` lets you pass an explicit era when needed.
- `chronology.dateEpochDay(iso.toEpochDay())` constructs the date for the same epoch day.
- `chronology.dateNow(clock)` creates today's date using an injected clock for testing; avoid hardcoding "now" in unit tests.

**Do not confuse `JapaneseChronology`'s `date(2024, 1, 1)` with `ThaiBuddhistChronology`'s `date(2024, 1, 1)`.** The number `2024` is the **proleptic-year of the chosen calendar**, so they correspond to **two different ISO dates**.

## 10. Selecting a Chronology by ID or BCP 47 Locale Extension

`Chronology.of(String)` looks up a calendar by supported ID or calendar type. `Chronology.ofLocale(Locale)` supports the Unicode locale extension `u-ca-...` to specify a calendar explicitly.

Common identifiers:

| Chronology | ID | Calendar type / `u-ca` |
| --- | --- | --- |
| ISO | `ISO` | `iso8601` |
| Japanese | `Japanese` | `japanese` |
| Hijrah Umm al-Qura | `Hijrah-umalqura` | `islamic-umalqura` |
| Minguo | `Minguo` | `roc` |
| Thai Buddhist | `ThaiBuddhist` | `buddhist` |

`Locale.JAPAN` or choosing language `ja` does not automatically enforce the Japanese imperial era calendar. To **specify the calendar explicitly**, use `u-ca-japanese` or `withChronology(JapaneseChronology.INSTANCE)` when formatting.

Save `ChronologyLookupDemo.java`:

```java
import java.time.chrono.Chronology;
import java.time.chrono.IsoChronology;
import java.util.List;
import java.util.Locale;

public class ChronologyLookupDemo {
    public static void main(String[] args) {
        List<String> locales = List.of(
                "ja-JP-u-ca-japanese",
                "zh-TW-u-ca-roc",
                "th-TH-u-ca-buddhist",
                "en-US-u-ca-islamic-umalqura");

        for (String tag : locales) {
            Locale locale = Locale.forLanguageTag(tag);
            System.out.println(tag + " -> " +
                    Chronology.ofLocale(locale).getId());
        }

        System.out.println("idMinguo = " +
                Chronology.of("Minguo").getId());
        System.out.println("plainJapanISO = " +
                (Chronology.ofLocale(Locale.JAPAN)
                        == IsoChronology.INSTANCE));
    }
}
```

```bash
javac ChronologyLookupDemo.java
java ChronologyLookupDemo
```

```text
ja-JP-u-ca-japanese -> Japanese
zh-TW-u-ca-roc -> Minguo
th-TH-u-ca-buddhist -> ThaiBuddhist
en-US-u-ca-islamic-umalqura -> Hijrah-umalqura
idMinguo = Minguo
plainJapanISO = true
```

**Practical takeaway:** Locale has two separate aspects:

1. **Language and display conventions**: e.g., month/era names in Japanese.
2. **Calendar system**: only activated by a calendar extension `u-ca-...` or explicit chronology configuration.

Never infer a calendar system solely from country or language without user intent. In multilingual systems, make the calendar choice an explicit setting and persist it.

## 11. `YEAR`, `YEAR_OF_ERA`, and `ERA`

Three `ChronoField` concepts to distinguish:

- `YEAR`: the chronology's proleptic year, which may be zero/negative depending on the calendar.
- `YEAR_OF_ERA`: the year number within an era, typically starting at 1.
- `ERA`: the era element, such as `JapaneseEra.REIWA` or `MinguoEra.ROC`.

Examples:

| ISO Date | Chronology | ERA | YEAR_OF_ERA | YEAR |
| --- | --- | --- | ---: | ---: |
| `2019-05-01` | Japanese | Reiwa | 1 | 2019 |
| `2024-01-01` | Japanese | Reiwa | 6 | 2024 |
| `2024-01-01` | Minguo | ROC | 113 | 113 |
| `2024-01-01` | ThaiBuddhist | BE | 2567 | 2567 |

In the Japanese calendar, `YEAR` and `YEAR_OF_ERA` diverge widely. When formatting imperial era dates, retain `ERA`. Storing only `YEAR_OF_ERA` into a generic `year` column easily corrupts reports or year conversions.

Specifically, pattern `yyyy` in `DateTimeFormatter` is **year-of-era**; `uuuu` is **proleptic year**. When parsing with `STRICT` without an explicit era, `yyyy` may lack sufficient information to resolve. For Japanese era dates, the formatter needs an **era** (e.g., pattern `G y-MM-dd`), chronology, and matching locale.

`Chronology.eraOf(int)` retrieves an `Era` from a numeric code, yet numeric codes are chronology-specific and not interchangeable across calendars. Use each chronology's enum/era class or API queries matching the data.

## 12. Comparing Dates Across Chronologies: `equals` Is Not `isEqual`

Suppose we have:

```text
ISO             2024-01-01
Japanese        Reiwa 6-01-01
Minguo          ROC 113-01-01
ThaiBuddhist    BE 2567-01-01
```

These represent the **same epoch day**, yet they are **not equal value objects in the same chronology**.

- `ChronoLocalDate.equals(...)` checks both the date and the chronology.
- `ChronoLocalDate.isEqual(other)` checks **same epoch day** regardless of chronology.
- `ChronoLocalDate.isBefore/isAfter` checks ordering on the timeline.
- `ChronoLocalDate.compareTo` compares the timeline first, then **chronology** to stay consistent with `equals`: two different calendars on the same day can produce `compareTo != 0`.
- `ChronoLocalDate.timeLineOrder()` provides a `Comparator` that considers **epoch day only**.

This affects `TreeSet`, `TreeMap`, sorting, and deduplication. If a collection needs to retain **both representations** of the same day, compare full date+chronology. If you want **one entry per physical day**, use `timeLineOrder()` or normalize to `LocalDate` first.

Save `ChronoDateComparisonDemo.java`:

```java
import java.time.LocalDate;
import java.time.chrono.ChronoLocalDate;
import java.time.chrono.JapaneseDate;
import java.time.chrono.MinguoDate;
import java.util.Set;
import java.util.TreeSet;

public class ChronoDateComparisonDemo {
    public static void main(String[] args) {
        LocalDate iso = LocalDate.of(2024, 1, 1);
        JapaneseDate japanese = JapaneseDate.from(iso);
        MinguoDate minguo = MinguoDate.from(iso);

        System.out.println("equalsISO = " +
                japanese.equals(iso));
        System.out.println("sameDay = " +
                japanese.isEqual(iso));
        System.out.println("before = " +
                japanese.isBefore(minguo));
        System.out.println("compareToZero = " +
                (japanese.compareTo(iso) == 0));
        System.out.println("timelineZero = " +
                (ChronoLocalDate.timeLineOrder()
                        .compare(japanese, minguo) == 0));

        Set<ChronoLocalDate> byFullValue = new TreeSet<>();
        byFullValue.add(iso);
        byFullValue.add(japanese);
        byFullValue.add(minguo);

        Set<ChronoLocalDate> byEpochDay =
                new TreeSet<>(ChronoLocalDate.timeLineOrder());
        byEpochDay.add(iso);
        byEpochDay.add(japanese);
        byEpochDay.add(minguo);

        System.out.println("fullValueSize = " +
                byFullValue.size());
        System.out.println("epochDaySize = " +
                byEpochDay.size());
    }
}
```

```bash
javac ChronoDateComparisonDemo.java
java ChronoDateComparisonDemo
```

```text
equalsISO = false
sameDay = true
before = false
compareToZero = false
timelineZero = true
fullValueSize = 3
epochDaySize = 1
```

**Pitfall:** If an application stores multiple chronologies in a `TreeMap<ChronoLocalDate, V>` with the `timeLineOrder` comparator, keys from different calendars with the same epoch day are treated as **one key**. This is right when deduplicating by physical date, yet can discard "original calendar label" info if both variants need to be retained.

### 12.1. Why Not Compare `YEAR`/`MONTH`/`DAY` Directly?

Because `2024` in ISO differs from `2024` in Buddhist/Minguo, and Hijrah has a different month model. To compare **physical dates**, use `EPOCH_DAY`/`isEqual`; to compare **labels within the same calendar system**, ensure both objects share the same chronology before comparing fields.

## 13. Arithmetic with `ChronoLocalDate`: Using the Right Calendar's Rules

`ChronoLocalDate.plus(amount, ChronoUnit.DAYS/MONTHS/YEARS)` performs addition according to the object's chronology.

- Adding one `DAYS` advances one day on the timeline, increasing epoch day accordingly.
- Adding `MONTHS`/`YEARS` uses **month/year lengths of that calendar system**, which differs substantially for Hijrah.
- To "add exactly 30 actual days", never use `plus(1, MONTHS)`, because ISO months have 28–31 days and Hijrah months typically have 29–30 days.
- To get "the same month and day next year", establish **which calendar** is the source of truth.

Save `ChronologyArithmeticDemo.java`:

```java
import java.time.LocalDate;
import java.time.chrono.ChronoLocalDate;
import java.time.chrono.HijrahDate;
import java.time.chrono.JapaneseDate;
import java.time.chrono.MinguoDate;
import java.time.chrono.ThaiBuddhistDate;
import java.time.temporal.ChronoUnit;

public class ChronologyArithmeticDemo {
    public static void main(String[] args) {
        LocalDate leapEve = LocalDate.of(2024, 2, 28);

        ChronoLocalDate japanese =
                JapaneseDate.from(leapEve).plus(1, ChronoUnit.DAYS);
        ChronoLocalDate minguo =
                MinguoDate.from(leapEve).plus(1, ChronoUnit.DAYS);
        ChronoLocalDate thai =
                ThaiBuddhistDate.from(leapEve)
                        .plus(1, ChronoUnit.DAYS);

        System.out.println("japaneseISO = " +
                LocalDate.from(japanese));
        System.out.println("minguoISO = " +
                LocalDate.from(minguo));
        System.out.println("thaiISO = " +
                LocalDate.from(thai));

        HijrahDate hijrah =
                HijrahDate.from(LocalDate.of(2024, 1, 1));
        long monthLength = hijrah.lengthOfMonth();
        HijrahDate firstOfMonth = hijrah.with(
                java.time.temporal.ChronoField.DAY_OF_MONTH, 1);
        ChronoLocalDate nextMonth = firstOfMonth.plus(
                1, ChronoUnit.MONTHS);

        System.out.println("hijrahMonthLengthValid = " +
                (monthLength == 29 || monthLength == 30));
        System.out.println("hijrahMonthSpanMatches = " +
                (nextMonth.toEpochDay()
                 - firstOfMonth.toEpochDay()
                 == firstOfMonth.lengthOfMonth()));
    }
}
```

```bash
javac ChronologyArithmeticDemo.java
java ChronologyArithmeticDemo
```

```text
japaneseISO = 2024-02-29
minguoISO = 2024-02-29
thaiISO = 2024-02-29
hijrahMonthLengthValid = true
hijrahMonthSpanMatches = true
```

**Note:** `HijrahDate` can have 29 or 30 days in the current month depending on configuration data. We check the epoch-day span from the first of this month to the first of next month against `lengthOfMonth()`, rather than hardcoding 29 or 30 for the sixth month.

### 13.1. `ChronoPeriod` and Month/Year Units

`ChronoPeriod` represents a years/months/days amount tied to a chronology. It is **not** equivalent to a fixed-seconds `Duration`. Do not apply a "1 Hijrah month" period to an ISO date without specifying how chronologies are handled.

`Chronology.period(years,months,days)` creates a `ChronoPeriod` for that specific chronology; when adding to a date, ensure the date and period use the same calendar system. Calculations involving two dates from different chronologies should normalize to one chronology or ISO first to avoid wrong assumptions.

## 14. Chronology Dates and Time/Time Zone Are Separate Layers

A Hijrah/Japanese/Minguo/ThaiBuddhist date does not by itself define **a UTC instant**. A `ChronoLocalDate` holds only a date; to produce an instant, you must add a time of day and a zone.

A sound model is:

```text
ChronoLocalDate (calendar-specific date)
       + LocalTime
       -> ChronoLocalDateTime (no ZoneId yet)
       + ZoneId / ZoneOffset
       -> ChronoZonedDateTime
       -> Instant (timeline)
```

`ChronoZonedDateTime` applies `ZoneId` rules; DST gaps/overlaps can still occur when picking a local time, regardless of chronology. Never confuse lunar/era rules with UTC offset changes.

Save `ChronoZonedTimeDemo.java`:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.chrono.ChronoLocalDateTime;
import java.time.chrono.ChronoZonedDateTime;
import java.time.chrono.JapaneseDate;

public class ChronoZonedTimeDemo {
    public static void main(String[] args) {
        JapaneseDate date =
                JapaneseDate.from(LocalDate.of(2024, 1, 1));
        ChronoLocalDateTime<?> localDateTime =
                date.atTime(LocalTime.NOON);
        ChronoZonedDateTime<?> inTokyo =
                localDateTime.atZone(ZoneId.of("Asia/Tokyo"));
        Instant instant = inTokyo.toInstant();

        System.out.println("calendar = " +
                inTokyo.getChronology().getId());
        System.out.println("zone = " + inTokyo.getZone());
        System.out.println("instant = " + instant);
        System.out.println("isoDate = " +
                LocalDate.from(inTokyo));
        System.out.println("roundTripEpochDay = " +
                (LocalDate.from(date).toEpochDay()
                 == LocalDate.from(inTokyo).toEpochDay()));
    }
}
```

```bash
javac ChronoZonedTimeDemo.java
java ChronoZonedTimeDemo
```

```text
calendar = Japanese
zone = Asia/Tokyo
instant = 2024-01-01T03:00:00Z
isoDate = 2024-01-01
roundTripEpochDay = true
```

On `2024-01-01` at **12:00 in Tokyo**, the UTC offset is `+09:00`, so the instant is `03:00Z`. Using `JapaneseDate` does **not** automatically attach Japan's time zone; `ZoneId.of("Asia/Tokyo")` is supplied separately. If an event falls on the same lunar/Japanese date yet occurs in different regions, the instants can differ due to time and zone.

## 15. Formatting and Parsing by Chronology: `DateTimeFormatter.withChronology`

`DateTimeFormatter` has `withChronology(Chronology)` to **override the chronology used when formatting/parsing** per the formatter contract. `withLocale(Locale)` selects the language for era/month names and does not guarantee switching the calendar system as you might expect.

For example, the Japanese calendar needs **era name + year-of-era**. Pattern `G y-MM-dd` uses era symbol `G` and year-of-era `y`. With `ResolverStyle.STRICT`, providing the era explicitly is crucial: year-of-era without an era may not resolve unambiguously.

Save `ChronologyFormatterDemo.java`:

```java
import java.time.LocalDate;
import java.time.chrono.JapaneseChronology;
import java.time.chrono.JapaneseDate;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Locale;

public class ChronologyFormatterDemo {
    public static void main(String[] args) {
        JapaneseDate source =
                JapaneseDate.from(LocalDate.of(2019, 5, 1));

        DateTimeFormatter formatter = DateTimeFormatter
                .ofPattern("G y-MM-dd", Locale.JAPAN)
                .withChronology(JapaneseChronology.INSTANCE)
                .withResolverStyle(ResolverStyle.STRICT);

        String text = formatter.format(source);
        JapaneseDate restored =
                JapaneseDate.from(formatter.parse(text));

        System.out.println("sourceEra = " +
                source.getEra());
        System.out.println("hasEraText = " +
                !text.isBlank());
        System.out.println("roundTrip = " +
                restored.equals(source));
        System.out.println("isoAfter = " +
                LocalDate.from(restored));
        System.out.println("formatterChronology = " +
                formatter.getChronology().getId());
    }
}
```

```bash
javac ChronologyFormatterDemo.java
java ChronologyFormatterDemo
```

```text
sourceEra = Reiwa
hasEraText = true
roundTrip = true
isoAfter = 2019-05-01
formatterChronology = Japanese
```

**Why not hardcode the Japanese text `令和` in stdout?** Era names and rendering can depend on Locale, localization data providers, and Java versions. This test checks **exact round-trip** and the post-parse ISO date, while a production UI can still display the formatted string.

### 15.1. Locale Does Not Specify All Business Semantics

- `G` requests localized era names; `Locale.JAPAN` yields Japanese era text.
- `y` is `YEAR_OF_ERA`; `u` is proleptic year; never swap them.
- `DateTimeFormatter.withChronology` affects both formatting and parsing; clarify whether the output should be `JapaneseDate` or `LocalDate`.
- `LocalDate.parse(text, japaneseFormatter)` converts resolved fields to an ISO date if successful; if the goal is preserving Japanese calendar and era information, use `JapaneseDate.from(formatter.parse(text))` or `Chronology.date(...)`.
- Test era start/end boundaries, leap years, and invalid chronology inputs.

**Do not treat `DateTimeFormatter.ISO_LOCAL_DATE` as the formatter for every calendar.** Values meant to be presented in Thai/Hijrah calendars need their own chronology and format; the ISO formatter is for transmitting **standard ISO dates**.

## 16. Converting Data for Storage and Communication

Suppose a UI lets a user choose the Thai calendar:

1. User enters **2567-01-01** in Thai Buddhist calendar, with chronology and era clearly identified.
2. Application resolves it to `ThaiBuddhistDate.of(2567,1,1)`.
3. Convert to ISO `LocalDate.from(thaiDate)` to store the physical date **2024-01-01**.
4. When returning to the UI, convert the ISO date to the chosen chronology for display.
5. If you need to remember *which calendar the user selected*, store the chronology ID (and required variant/metadata) in user settings or business metadata.

Similarly, for Hijrah, you must track the **variant** used during input/conversion. Sending only `year=1445,month=6,day=19` without a chronology ID risks misinterpretation. If data lies outside the JDK's supported range, enforce a policy to report an error or consult an appropriate calendar source rather than silently falling back to ISO or another calendar.

Save `CalendarPersistenceDemo.java`:

```java
import java.time.LocalDate;
import java.time.chrono.Chronology;
import java.time.chrono.MinguoDate;
import java.time.chrono.ThaiBuddhistDate;

public class CalendarPersistenceDemo {
    public static void main(String[] args) {
        ThaiBuddhistDate entered =
                ThaiBuddhistDate.of(2567, 1, 1);

        LocalDate storedISO = LocalDate.from(entered);
        String calendarId = entered.getChronology().getId();

        Chronology requested = Chronology.of(calendarId);
        ThaiBuddhistDate shownAgain =
                ThaiBuddhistDate.from(
                        requested.date(storedISO));

        MinguoDate sameDayOtherCalendar =
                MinguoDate.from(storedISO);

        System.out.println("storedISO = " + storedISO);
        System.out.println("calendarId = " + calendarId);
        System.out.println("displayYear = " +
                shownAgain.get(
                        java.time.temporal.ChronoField.YEAR_OF_ERA));
        System.out.println("sameDayMinguo = " +
                shownAgain.isEqual(sameDayOtherCalendar));
        System.out.println("roundTrip = " +
                entered.equals(shownAgain));
    }
}
```

```bash
javac CalendarPersistenceDemo.java
java CalendarPersistenceDemo
```

```text
storedISO = 2024-01-01
calendarId = ThaiBuddhist
displayYear = 2567
sameDayMinguo = true
roundTrip = true
```

This is a **conceptual pattern for date-only data**. When storing timestamps of real events, store `Instant` or UTC representations with full zone/offset; `LocalDate` does not pinpoint an instant. When storing recurring schedules ("every 1st of the Hijrah month"), store the **calendar rule** and zone, not just a snapshot of the first ISO occurrence.

### 16.1. Avoiding Loss of Era or Chronology Data in JSON Exports

At least three pieces should be distinguished:

- **Timeline date**: e.g., `"2024-01-01"` in ISO.
- **Calendar label**: `"ThaiBuddhist"`, `"Japanese"`, `"Hijrah-umalqura"`.
- **Original year/era**: e.g., `"Reiwa 6"` or `"ROC 113"` if the original entered intent must be displayed accurately.

When an API sends only `"year":113` with no chronology, the receiver cannot tell whether it is Minguo or ISO. When storing only the ISO date without the user's calendar preference, you can still reconstruct the date in a target calendar, yet you cannot tell which calendar the user chose in the UI without additional metadata.

**Extra care for Hijrah:** to faithfully reproduce a lunar date label computed at transaction time, you may also need to persist the variant and data version, because mappings can shift when provider data is upgraded.

## 17. Error Handling and Range Limits

### 17.1. Japanese Dates Too Far in the Past

Oracle Java supports the Japanese chronology from Meiji 6 / 1873 onward under the modern Gregorian model. Do not assume historical data from arbitrary older eras can be instantiated via `JapaneseDate.from(...)`.

### 17.2. Nonexistent Calendar ID

`Chronology.of("UnknownCalendar")` does not silently fall back to ISO; it throws `DateTimeException`. Likewise, `Chronology.ofLocale(locale)` with an unsupported calendar extension can fail. Validate selections from API/UI and present a list of supported calendars instead of guessing.

### 17.3. Hijrah Dates Outside Supported Range

A `HijrahDate` can fail because the month/year lies outside the variant's data table. Do not interpret that error as "this date does not exist in any Islamic calendar"; accurately, **the active JDK/variant cannot construct it**.

### 17.4. Do Not Mix Chronologies in the Same Operation

A Minguo `ChronoPeriod` does not automatically become a ThaiBuddhist `ChronoPeriod`. Arithmetic across dates in different chronologies triggers compatibility checks. Choose one chronology as the calculation authority or normalize to ISO dates first.

Save `ChronologyValidationDemo.java`:

```java
import java.time.DateTimeException;
import java.time.LocalDate;
import java.time.chrono.Chronology;
import java.time.chrono.JapaneseDate;

public class ChronologyValidationDemo {
    public static void main(String[] args) {
        try {
            JapaneseDate.from(LocalDate.of(1872, 12, 31));
            System.out.println("unexpected historical success");
        } catch (DateTimeException ex) {
            System.out.println("japanese historical date rejected");
        }

        try {
            Chronology.of("UnknownCalendar");
            System.out.println("unexpected chronology success");
        } catch (DateTimeException ex) {
            System.out.println("unknown chronology rejected");
        }

        System.out.println("japaneseModern = " +
                LocalDate.from(
                        JapaneseDate.from(
                                LocalDate.of(2024, 1, 1))));
    }
}
```

```bash
javac ChronologyValidationDemo.java
java ChronologyValidationDemo
```

```text
japanese historical date rejected
unknown chronology rejected
japaneseModern = 2024-01-01
```

**Exception handling principle:** distinguish "unsupported calendar ID input", "date out of range", "invalid date within era", and "malformed format". Never catch every `DateTimeException` and substitute today's date, which creates silent business bugs.

## 18. Choosing Representations by Product Requirement

| Requirement | Preferred Type | Notes |
| --- | --- | --- |
| Date of birth, invoice date needing only a date | ISO `LocalDate` | If UI uses another calendar, convert at input/output |
| An event that occurred at a specific instant | `Instant` | Calendars do not replace timestamps |
| Date in Japanese imperial era | `JapaneseDate` and `JapaneseEra` | Era start/end must be valid |
| Republic of China year numbering | `MinguoDate` | 2024 ISO = ROC 113 |
| Thai Buddhist date | `ThaiBuddhistDate` | ISO year +543 per API |
| Hijrah Umm al-Qura date | `HijrahDate` | Variant-driven data; check range |
| UI letting user pick among multiple calendars | `Chronology` + `ChronoLocalDate` | Generalize only when genuinely needed |
| Persistence in DB / inter-service communication | ISO `LocalDate`/`Instant` | Store chronology metadata if needed |
| Monthly schedule in a non-ISO calendar | Store chronology ID + rule + zone | Never assume every month is 30 days |
| Comparing "same physical day" across calendars | `toEpochDay()`, `isEqual()` | Do not compare `YEAR`/`MONTH` numbers directly |
| Comparing "two calendar objects with same notation" | `equals()` | Checks chronology as well |
| Printing era names by locale | `DateTimeFormatter.withChronology` | Verify locale and formatter |

An important design criterion: **display needs** differ from **calculation needs**. You can support Japanese/Thai/Hijrah calendars in the UI while keeping ISO `LocalDate` as the underlying data. Keep non-ISO chronologies in domain logic only when the business genuinely calculates dates according to non-ISO months, days, or eras.

## 19. Practice Exercises with Solutions

**Exercise 1.** Take `LocalDate.of(2024,1,1)`. Convert to `JapaneseDate`, `MinguoDate`, and `ThaiBuddhistDate`. Print `YEAR_OF_ERA` and verify all three share the same `toEpochDay()`.

**Exercise 2.** For `JapaneseDate` 2019-04-30 and 2019-05-01, explain why `YEAR_OF_ERA` jumps from 31 to 1 while the physical date advances by one consecutive day. Is it valid to create Reiwa 1 on 2019-04-30?

**Exercise 3.** Create the Hijrah date corresponding to ISO `2024-01-01`, verify `lengthOfMonth()` is 29 or 30, and convert back to ISO. Why should you never hardcode "every Hijrah month is always 30 days"?

**Exercise 4.** Use `Chronology.ofLocale(Locale.forLanguageTag("th-TH-u-ca-buddhist"))` and compare with `ThaiBuddhistChronology.INSTANCE`.

**Exercise 5.** Insert a `JapaneseDate` and a `MinguoDate` with the same epoch day into a default `TreeSet`, and then into a `TreeSet` using `ChronoLocalDate.timeLineOrder()`. Explain why the set sizes differ.

**Exercise 6.** Choose a storage design for an app with a recurring schedule "1st day of the Hijrah month" and a historical event. State when you need to store variant, zone, or `Instant` instead of just `LocalDate`.

### 19.1. Java Solution

Save `ChronologyPractice.java`:

```java
import java.time.LocalDate;
import java.time.chrono.ChronoLocalDate;
import java.time.chrono.Chronology;
import java.time.chrono.HijrahDate;
import java.time.chrono.JapaneseDate;
import java.time.chrono.MinguoDate;
import java.time.chrono.ThaiBuddhistDate;
import java.time.temporal.ChronoField;
import java.util.Locale;

public class ChronologyPractice {
    public static void main(String[] args) {
        LocalDate iso = LocalDate.of(2024, 1, 1);
        JapaneseDate japanese = JapaneseDate.from(iso);
        MinguoDate minguo = MinguoDate.from(iso);
        ThaiBuddhistDate thai = ThaiBuddhistDate.from(iso);
        HijrahDate hijrah = HijrahDate.from(iso);

        System.out.println("japaneseYearOfEra = " +
                japanese.get(ChronoField.YEAR_OF_ERA));
        System.out.println("minguoYearOfEra = " +
                minguo.get(ChronoField.YEAR_OF_ERA));
        System.out.println("thaiYearOfEra = " +
                thai.get(ChronoField.YEAR_OF_ERA));

        System.out.println("sameDay = " +
                japanese.isEqual(minguo) + ", " +
                thai.isEqual(hijrah));
        System.out.println("hijrahISO = " +
                LocalDate.from(hijrah));

        Chronology selected = Chronology.ofLocale(
                Locale.forLanguageTag(
                        "th-TH-u-ca-buddhist"));
        ChronoLocalDate byLocale = selected.date(iso);
        System.out.println("selectedCalendar = " +
                selected.getId());
        System.out.println("backToISO = " +
                LocalDate.from(byLocale));
    }
}
```

```bash
javac ChronologyPractice.java
java ChronologyPractice
```

```text
japaneseYearOfEra = 6
minguoYearOfEra = 113
thaiYearOfEra = 2567
sameDay = true, true
hijrahISO = 2024-01-01
selectedCalendar = ThaiBuddhist
backToISO = 2024-01-01
```

Hint for Exercise 5: a default `TreeSet` compares via `ChronoLocalDate.compareTo()`, which tie-breaks by chronology, so it retains both objects sharing the same epoch day. `timeLineOrder()` omits that tie-break, merging them into one day. Exercise 6 requires separating **when an event occurred** (`Instant`/timeline) from **the recurring calendar rule** (chronology variant, local day/month, zone, and policy).

## 20. Code Review Checklist

- Am I working with an **ISO `LocalDate`** or a `ChronoLocalDate` from another calendar? Am I misinterpreting the `YEAR` field?
- Am I using **epoch day** or `isEqual()` when comparing dates across chronologies?
- Am I distinguishing `YEAR_OF_ERA` from `YEAR`, and storing `ERA` when required?
- For the Japanese calendar, am I validating era start dates and the API's historical range?
- For Minguo, am I applying ROC years via the API, without confusing `1912 = ROC 1` and `1911 = ROC 1`?
- For Thai Buddhist, am I using the chronology instead of scattering `+543` arithmetic that drops era or ISO dates?
- For Hijrah, have I specified the Umm al-Qura variant or officially recognized calendar, its range, and data version?
- Am I assuming Hijrah months have 28–31 days like ISO? If so, fix it.
- Is the formatter configured with the proper `withChronology`, `Locale`, and era?
- Does `Chronology.ofLocale` actually recognize the intended `u-ca` extension?
- For JSON/DB, have we standardized on **ISO dates** and kept calendar ID/variant metadata when needed?
- When combining time and zone, are DST gaps/overlaps checked separately?
- When using `ChronoPeriod`, do the date and period belong to the same calendar?
- Could a `TreeSet`/`TreeMap` with `timeLineOrder` unintentionally collapse distinct chronology representations?
- Are samples/tests deterministic without hardcoding Hijrah dates that JDK data updates could shift?
- Are legacy date-time classes avoided in favor of current `java.time` APIs?

## 21. Official Documentation Sources

- Oracle Java SE 26 — `Chronology`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/chrono/Chronology.html
- Oracle Java SE 26 — `ChronoLocalDate`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/chrono/ChronoLocalDate.html
- Oracle Java SE 26 — `IsoChronology`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/chrono/IsoChronology.html
- Oracle Java SE 26 — `JapaneseChronology` and `JapaneseDate`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/chrono/JapaneseChronology.html
- Oracle Java SE 26 — `JapaneseEra`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/chrono/JapaneseEra.html
- Oracle Java SE 26 — `HijrahChronology`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/chrono/HijrahChronology.html
- Oracle Java SE 26 — `MinguoChronology`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/chrono/MinguoChronology.html
- Oracle Java SE 26 — `ThaiBuddhistChronology`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/chrono/ThaiBuddhistChronology.html
- Oracle Java SE 26 — `ChronoZonedDateTime`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/chrono/ChronoZonedDateTime.html
- Oracle Java SE 26 — `DateTimeFormatter`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html
- Oracle Java SE 26 — `java.time` package: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/package-summary.html

**Conclusion:** `Chronology` does not create a second timeline; it provides **rules for naming and partitioning days**. ISO, Japanese, Hijrah, Minguo, and Thai can all represent the exact same `EPOCH_DAY` despite differing years, eras, or months. Prefer ISO `LocalDate`/`Instant` at storage and network boundaries; use specific chronologies where calendar requirements explicitly demand them, alongside the necessary era, variant, and metadata. When comparing dates across calendars, ask "**same physical day or same representation?**" before choosing `isEqual` or `equals`.
