# Limits of Calendar System Conversion Under Business Semantics

## 1. Why Can Converting Chronologies Break Business Logic?

In Java, `LocalDate` represents an ISO-8601 date; `java.time.chrono` additionally provides the Thai Buddhist, Japanese, Minguo, and Hijrah calendars. The same ISO date `2024-06-10` can be represented as `ThaiBuddhist BE 2567-06-10`, `Japanese Reiwa 6-06-10`, `Minguo ROC 113-06-10`, or `Hijrah-umalqura AH 1445-12-04` in the tested JDK data.

Three distinct problems **must never be equated**:

1. **Changing the representation of the same real date:** converting ISO to Thai Buddhist/Japanese/Hijrah based on a shared `EPOCH_DAY`. The date on the timeline stays unchanged.
2. **Reinterpreting year–month–day numbers:** taking `YEAR`/`MONTH_OF_YEAR`/`DAY_OF_MONTH` from calendar A and constructing a date in calendar B. This usually yields **a completely different day**, even though the code throws no error.
3. **Transferring a business rule:** "add one Hijrah month", "same lunar holiday next year", or "due in 30 days" are not representation conversions; they require **preserving the exact calendar system and operations defined by the contract**.

This lesson clarifies `TemporalAccessor`, `Chronology`, `ChronoLocalDate`, `Clock`, `EPOCH_DAY`, calendar arithmetic, eras, date-range support, persistence, and testing. These are Java 8 APIs that **remain applicable in modern Java**. The examples were tested on **JDK 17+** and use no legacy technology.

**Key principle:** A successful Java conversion only proves the data is representable; it **does not prove** you preserved the true meaning of a birth date, anniversary, holiday, or legal deadline.

## 2. API Groups and Information Scope

| API | What information does it carry? | Key limitations to remember |
| --- | --- | --- |
| `LocalDate` | ISO date, no time/zone | Not a timestamp |
| `Chronology` | Calendar system, eras, factories, and arithmetic | Does not imply a time zone |
| `ChronoLocalDate` | Date in a specific calendar system | Different calendars have different year/month/era semantics |
| `ThaiBuddhistDate` | Thai Buddhist date | BE year is not ISO year |
| `JapaneseDate` | Japanese imperial era date | Requires era + year-of-era when entering by era |
| `MinguoDate` | Minguo calendar date | Different year numbering from ISO |
| `HijrahDate` | Date in a Hijrah variant | Month lengths and calendar range depend on variant/data |
| `ChronoField.EPOCH_DAY` | Common day index from ISO 1970-01-01 | No time or zone |
| `ChronoLocalDate.timeLineOrder()` | Compares dates by epoch-day | Ignores chronology name |
| `Clock` + `ZoneId` | Current instant and applicable time zone | "Today" is not identical in every region |
| `Instant` | Point on the UTC timeline | Does not carry a user's date label |
| `DateTimeFormatter.withChronology` | Chronology-aware formatting/parsing | Strings lacking a calendar ID can still be misinterpreted |

`ChronoLocalDate` is intended for advanced globalization. Oracle recommends that most applications use ISO `LocalDate` in the core data layer and convert to local calendar systems only at input/output boundaries, unless **the entire domain genuinely operates in another calendar**.

### 2.1. Differences Between Calendars

- `ThaiBuddhistChronology` and `MinguoChronology` share ISO's month/day structure, yet number years differently.
- `JapaneseChronology` has eras; year-of-era resets whenever a new era begins.
- `HijrahChronology` has lunar months usually lasting 29 or 30 days, with variants backed by runtime calendar data.
- A chronology may not support every epoch-day supported by ISO `LocalDate`.
- A month in the Hijrah calendar does not necessarily have the same number of days as the corresponding ISO month.

## 3. Converting the Same Date via EPOCH_DAY

`EPOCH_DAY` is the number of days from `1970-01-01` ISO (which is day 0). This definition is shared across `java.time.chrono` so chronologies can convert the **same physical date**.

```java
// Illustrative code: java.time.* and java.time.chrono.* imported.
LocalDate iso = LocalDate.of(2024, 6, 10);

ChronoLocalDate thai =
    ThaiBuddhistChronology.INSTANCE.date(iso);

ChronoLocalDate japanese =
    JapaneseChronology.INSTANCE.date(iso);

boolean same =
    iso.toEpochDay() == thai.toEpochDay()
    && iso.toEpochDay() == japanese.toEpochDay();
```

Proper ways to convert the same date:

```java
// Illustrative snippet; targetChronology is already defined.
ChronoLocalDate target = targetChronology.date(iso);

ChronoLocalDate sameByEpoch =
    targetChronology.dateEpochDay(iso.toEpochDay());

LocalDate backToIso = LocalDate.from(target);

LocalDate backByEpoch =
    LocalDate.ofEpochDay(target.toEpochDay());
```

`Chronology.date(TemporalAccessor)` generally uses `EPOCH_DAY`. This is **not** copying numeric fields into the target calendar.

**Limitation:** If the target calendar does not support the epoch-day in question, calling the factory can throw `DateTimeException`. Never clamp a date to the nearest supported value without an explicit business policy.

### Example 1 — SameDayDemo.java

```java
import java.time.LocalDate;
import java.time.chrono.ChronoLocalDate;
import java.time.chrono.HijrahChronology;
import java.time.chrono.JapaneseChronology;
import java.time.chrono.MinguoChronology;
import java.time.chrono.ThaiBuddhistChronology;

public class SameDayDemo {
    public static void main(String[] args) {
        LocalDate iso = LocalDate.of(2024, 6, 10);

        ChronoLocalDate thai =
            ThaiBuddhistChronology.INSTANCE.date(iso);

        ChronoLocalDate japanese =
            JapaneseChronology.INSTANCE.date(iso);

        ChronoLocalDate minguo =
            MinguoChronology.INSTANCE.date(iso);

        ChronoLocalDate hijrah =
            HijrahChronology.INSTANCE.date(iso);

        System.out.println("iso=" + iso);
        System.out.println("thai=" + thai);
        System.out.println("japanese=" + japanese);
        System.out.println("minguo=" + minguo);
        System.out.println("hijrah=" + hijrah);

        boolean same =
            iso.toEpochDay() == thai.toEpochDay()
            && iso.toEpochDay() == japanese.toEpochDay()
            && iso.toEpochDay() == minguo.toEpochDay()
            && iso.toEpochDay() == hijrah.toEpochDay();

        System.out.println("epochAllEqual=" + same);
        System.out.println("backIso=" +
            LocalDate.ofEpochDay(thai.toEpochDay()));
    }
}
```

```bash
javac SameDayDemo.java
java SameDayDemo
```

Stdout in the tested JDK:

```text
iso=2024-06-10
thai=ThaiBuddhist BE 2567-06-10
japanese=Japanese Reiwa 6-06-10
minguo=Minguo ROC 113-06-10
hijrah=Hijrah-umalqura AH 1445-12-04
epochAllEqual=true
backIso=2024-06-10
```

The result `epochAllEqual=true` is the key invariant. Those different year/month/day numbers **are not different days** in this example. The Hijrah date and supported range can depend on the JDK's calendar variant/data: verify the authoritative calendar source whenever it is a legal or business requirement.

## 4. Never Copy YEAR/MONTH/DAY Across Calendars

If you obtain the Thai Buddhist date matching ISO `2024-06-10`, the `YEAR` field has value `2567`. Calling:

```java
// Semantically wrong when trying to keep the same ISO date.
LocalDate wrong = LocalDate.of(2567, 6, 10);
```

constructs **ISO year 2567**, not ISO date `2024-06-10` at all. Java runs without error because the result is still a valid ISO date.

Distinguish clearly:

- `ThaiBuddhistChronology.INSTANCE.date(2567,6,10)`: creates the **Thai Buddhist date** when the input is explicitly declared as ThaiBuddhist.
- `LocalDate.from(thaiBuddhistDate)`: converts the **same physical date** back to ISO.
- `LocalDate.of(2567,6,10)`: creates the **ISO date corresponding to the numbers passed in**.

Never guess the calendar solely from a large year number or the user's language.

### Example 2 — FieldMisuseDemo.java

```java
import java.time.LocalDate;
import java.time.chrono.ThaiBuddhistChronology;
import java.time.chrono.ThaiBuddhistDate;
import java.time.temporal.ChronoField;

public class FieldMisuseDemo {
    public static void main(String[] args) {
        ThaiBuddhistDate thai =
            ThaiBuddhistChronology.INSTANCE.date(
                LocalDate.of(2024, 6, 10)
            );

        int year = thai.get(ChronoField.YEAR);
        int month = thai.get(ChronoField.MONTH_OF_YEAR);
        int day = thai.get(ChronoField.DAY_OF_MONTH);

        LocalDate wrong =
            LocalDate.of(year, month, day);

        LocalDate right =
            LocalDate.from(thai);

        System.out.println("thaiFields=" +
            year + "-" + month + "-" + day);

        System.out.println("wrongISO=" + wrong);
        System.out.println("rightISO=" + right);

        System.out.println("sameDateWrong=" +
            (wrong.toEpochDay() == thai.toEpochDay()));

        System.out.println("sameDateRight=" +
            (right.toEpochDay() == thai.toEpochDay()));

        System.out.println("explicitThai=" +
            ThaiBuddhistChronology.INSTANCE.date(
                2567, 6, 10
            ));
    }
}
```

```bash
javac FieldMisuseDemo.java
java FieldMisuseDemo
```

Stdout:

```text
thaiFields=2567-6-10
wrongISO=2567-06-10
rightISO=2024-06-10
sameDateWrong=false
sameDateRight=true
explicitThai=ThaiBuddhist BE 2567-06-10
```

**Takeaway:** Parse and construct dates in the **source chronology**, then convert via `EPOCH_DAY`. For calendars with eras or non-ISO months, copying fields directly is even more hazardous.

## 5. Comparing Across Chronologies: equals, isEqual, and compareTo

`ChronoLocalDate` provides comparison methods with distinct semantics:

| API | Rule |
| --- | --- |
| `a.isEqual(b)` | Same **epoch-day**, ignoring chronology |
| `a.isBefore(b)`/`isAfter(b)` | Earlier/later on the local timeline |
| `a.equals(b)` | Same value and **same chronology** |
| `a.compareTo(b)` | Compares date, then chronology if on the same day |
| `ChronoLocalDate.timeLineOrder()` | Comparator comparing epoch-day only |

Do not use `equals` to decide whether two dates from two calendars represent the same physical day. Conversely, if business auditing requires keeping **both calendar labels**, do not merge them just because they share the same epoch-day.

### Example 3 — CrossChronologyCompareDemo.java

```java
import java.time.LocalDate;
import java.time.chrono.ChronoLocalDate;
import java.time.chrono.ThaiBuddhistDate;

public class CrossChronologyCompareDemo {
    public static void main(String[] args) {
        ChronoLocalDate iso =
            LocalDate.of(2024, 6, 10);

        ChronoLocalDate thai =
            ThaiBuddhistDate.from(iso);

        System.out.println("isEqual=" +
            iso.isEqual(thai));

        System.out.println("equals=" +
            iso.equals(thai));

        System.out.println("sameEpoch=" +
            (iso.toEpochDay() == thai.toEpochDay()));

        System.out.println("compareToIsZero=" +
            (iso.compareTo(thai) == 0));

        System.out.println("timeLineOrderIsZero=" +
            (ChronoLocalDate.timeLineOrder()
                .compare(iso, thai) == 0));
    }
}
```

```bash
javac CrossChronologyCompareDemo.java
java CrossChronologyCompareDemo
```

Stdout:

```text
isEqual=true
equals=false
sameEpoch=true
compareToIsZero=false
timeLineOrderIsZero=true
```

**Impact on Sets/Maps:** `HashSet<ChronoLocalDate>` relies on `equals` and can retain two chronologies for the same day. A `TreeSet` using `timeLineOrder()` treats them as the same key and keeps only one. If the requirement is "one record per physical day", use ISO `LocalDate` or `EPOCH_DAY` as the key; if the requirement is "one record per calendar representation", preserve chronology metadata.

## 6. Eras: Year-of-Era Does Not Uniquely Identify a Date

In `JapaneseChronology`, when the imperial era changes, `YEAR_OF_ERA` resets. For example:

```text
2019-04-30 ISO -> Japanese Heisei 31-04-30
2019-05-01 ISO -> Japanese Reiwa 1-05-01
```

Storing only year-of-era `1` is ambiguous. You must store or derive the **`ERA`** per contract. `Chronology.date(int prolepticYear, ...)` does not treat its parameter as `yearOfEra`; when input belongs to an era, use the overload taking `JapaneseEra` explicitly.

### Example 4 — JapaneseEraDemo.java

```java
import java.time.DateTimeException;
import java.time.LocalDate;
import java.time.chrono.JapaneseChronology;
import java.time.chrono.JapaneseDate;
import java.time.chrono.JapaneseEra;
import java.time.temporal.ChronoField;

public class JapaneseEraDemo {
    public static void main(String[] args) {
        JapaneseDate before =
            JapaneseDate.from(
                LocalDate.of(2019, 4, 30)
            );

        JapaneseDate after =
            JapaneseDate.from(
                LocalDate.of(2019, 5, 1)
            );

        System.out.println("before=" + before);
        System.out.println("after=" + after);

        System.out.println("yearOfEra=" +
            after.get(ChronoField.YEAR_OF_ERA));

        System.out.println("back=" +
            LocalDate.from(after));

        try {
            JapaneseChronology.INSTANCE.date(
                JapaneseEra.REIWA,
                1, 4, 30
            );
            System.out.println("invalidEra=ACCEPTED");
        } catch (DateTimeException ex) {
            System.out.println("invalidEra=REJECTED");
        }
    }
}
```

```bash
javac JapaneseEraDemo.java
java JapaneseEraDemo
```

Stdout:

```text
before=Japanese Heisei 31-04-30
after=Japanese Reiwa 1-05-01
yearOfEra=1
back=2019-05-01
invalidEra=REJECTED
```

**Application:** When legal/administrative documents record dates by imperial era, converting to ISO enables data interoperability, yet you should not discard the source era if you must prove what was originally declared. Never take a small year-of-era and add a constant to guess the ISO year.

## 7. "One Month" Is a Calendar-Specific Concept

A common deadline-calculation bug: a Hijrah source date is converted to ISO, and then code calls `iso.plusMonths(1)` even though the contract says **one Hijrah month**.

Because chronologies have different month lengths:

- `LocalDate.plusMonths(1)`: adds according to **ISO**.
- `HijrahDate.plus(1, ChronoUnit.MONTHS)`: adds according to **Hijrah**.
- `plusDays(30)`: adds **30 days**, not necessarily one month in any calendar.
- Month-end dates may require adjustment/validation according to the target calendar's rules.

### Example 5 — CalendarArithmeticDemo.java

```java
import java.time.LocalDate;
import java.time.chrono.HijrahDate;
import java.time.temporal.ChronoUnit;

public class CalendarArithmeticDemo {
    public static void main(String[] args) {
        LocalDate iso =
            LocalDate.of(2024, 1, 1);

        HijrahDate hijrah =
            HijrahDate.from(iso);

        LocalDate isoNext =
            iso.plusMonths(1);

        HijrahDate hijrahNext =
            hijrah.plus(1, ChronoUnit.MONTHS);

        LocalDate hijrahNextAsIso =
            LocalDate.from(hijrahNext);

        System.out.println("iso=" + iso);
        System.out.println("hijrah=" + hijrah);
        System.out.println("isoNext=" + isoNext);

        System.out.println("hijrahNextAsIso=" +
            hijrahNextAsIso);

        System.out.println("different=" +
            !isoNext.equals(hijrahNextAsIso));

        System.out.println("hijrahNext=" +
            hijrahNext);

        System.out.println("plusOneDayEquals=" +
            iso.plusDays(1).equals(
                LocalDate.from(
                    hijrah.plus(1, ChronoUnit.DAYS)
                )
            ));
    }
}
```

```bash
javac CalendarArithmeticDemo.java
java CalendarArithmeticDemo
```

Verified stdout on the JDK's `Hijrah-umalqura`:

```text
iso=2024-01-01
hijrah=Hijrah-umalqura AH 1445-06-19
isoNext=2024-02-01
hijrahNextAsIso=2024-01-31
different=true
hijrahNext=Hijrah-umalqura AH 1445-07-19
plusOneDayEquals=true
```

Starting from the exact same date `2024-01-01`, adding one month leads to **2024-02-01 in ISO** and **2024-01-31 when adding in Hijrah**. Both are valid arithmetic, yet **only one** matches the required business rule.

When transactions, religious observances, or legal contracts require Hijrah, identify the calendar variant and authoritative data source. A result computed by the JDK does not override holidays or dates officially announced by a competent authority.

## 8. Clock/ZoneId: "Today" Changes by Locality

`Chronology.dateNow(Clock)` returns "today" in that chronology and the **Clock's time zone**. A fixed `Instant` can be June 10 in UTC while already June 11 in Ho Chi Minh City:

```text
2024-06-10T23:30:00Z

UTC:                 ISO 2024-06-10
Asia/Ho_Chi_Minh:    ISO 2024-06-11
```

This difference affects expiration dates, cut-offs, minimum-age birthdays, effective dates of rules, and local "today" evaluations.

- `dateNow()` uses the system default clock/time zone, unsuitable for reproducible tests.
- `dateNow(ZoneId)` uses an explicit zone yet the real system clock.
- `dateNow(Clock)` uses an injected time source, suitable for controlled testing.

### Example 6 — ClockChronologyDemo.java

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.chrono.ThaiBuddhistChronology;

public class ClockChronologyDemo {
    public static void main(String[] args) {
        Instant instant =
            Instant.parse("2024-06-10T23:30:00Z");

        Clock utc = Clock.fixed(
            instant, ZoneOffset.UTC
        );

        Clock hcm = Clock.fixed(
            instant,
            ZoneId.of("Asia/Ho_Chi_Minh")
        );

        System.out.println("utcIso=" +
            LocalDate.now(utc));

        System.out.println("hcmIso=" +
            LocalDate.now(hcm));

        System.out.println("utcThai=" +
            ThaiBuddhistChronology.INSTANCE.dateNow(utc));

        System.out.println("hcmThai=" +
            ThaiBuddhistChronology.INSTANCE.dateNow(hcm));

        System.out.println("clockInstantSame=" +
            Instant.now(utc).equals(Instant.now(hcm)));
    }
}
```

```bash
javac ClockChronologyDemo.java
java ClockChronologyDemo
```

Stdout:

```text
utcIso=2024-06-10
hcmIso=2024-06-11
utcThai=ThaiBuddhist BE 2567-06-10
hcmThai=ThaiBuddhist BE 2567-06-11
clockInstantSame=true
```

Neither clock is wrong: **same `Instant`, yet different dates in the two regions**. When computing deadlines in a user's or organization's region, state the `ZoneId` explicitly instead of taking the server's time zone.

**Limitation:** `EPOCH_DAY` is date-only; it does not pinpoint a timestamp. If you need 09:00 local time, you also need `LocalTime`, `ZoneId`, and DST gap/overlap policies.

## 9. Instant: Same Event, Different Date Labels

`Instant` is an absolute point in time. Given an `Instant` and a `ZoneId`, you can build an ISO `ZonedDateTime` or a `ChronoZonedDateTime` in another chronology:

```java
// Illustrative code.
Instant time = Instant.parse("2024-06-10T13:00:00Z");
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime iso = time.atZone(zone);

ChronoZonedDateTime<?> thai =
    ThaiBuddhistChronology.INSTANCE
        .zonedDateTime(time, zone);
```

Both representations can print different years, yet `toInstant()` must point to the exact same moment. A calendar describes the date label; **it is not the timestamp itself**.

### Example 7 — InstantChronologyDemo.java

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.chrono.ChronoZonedDateTime;
import java.time.chrono.ThaiBuddhistChronology;

public class InstantChronologyDemo {
    public static void main(String[] args) {
        Instant instant = Instant.parse(
            "2024-06-10T13:00:00Z"
        );

        ZoneId zone =
            ZoneId.of("Asia/Ho_Chi_Minh");

        ChronoZonedDateTime<?> thai =
            ThaiBuddhistChronology.INSTANCE
                .zonedDateTime(instant, zone);

        ZonedDateTime iso =
            instant.atZone(zone);

        System.out.println("iso=" + iso);
        System.out.println("thai=" + thai);

        System.out.println("sameInstant=" +
            iso.toInstant().equals(thai.toInstant()));

        System.out.println("sameEpochDay=" +
            (iso.toLocalDate().toEpochDay()
                == thai.toLocalDate().toEpochDay()));
    }
}
```

```bash
javac InstantChronologyDemo.java
java InstantChronologyDemo
```

Stdout:

```text
iso=2024-06-10T20:00+07:00[Asia/Ho_Chi_Minh]
thai=ThaiBuddhist BE 2567-06-10T20:00+07:00[Asia/Ho_Chi_Minh]
sameInstant=true
sameEpochDay=true
```

**Takeaway:** Changing the chronology of a timestamp for display does not alter the event. However, that **does not automatically generate Hijrah recurrence rules** or future appointments: you still need explicit business rules and the right `ZoneId`.

## 10. Formatters Must Know the Source Chronology When Parsing

`DateTimeFormatter.withChronology(...)` specifies the chronology used for formatting/parsing. Formatting ISO `2024-06-10` with `ThaiBuddhistChronology` yields `2567-06-10`. Parsing that string with **the same formatter** and extracting `LocalDate` yields ISO `2024-06-10`.

If the receiving side parses `2567-06-10` as ISO, it will interpret it as ISO year 2567—a bug that **throws no exception**.

Locale extensions can also request a calendar: `Locale.forLanguageTag("th-TH-u-ca-buddhist")` selects `ThaiBuddhist` via `Chronology.ofLocale` in the example.

### Example 8 — ChronologyFormatterDemo.java

```java
import java.time.LocalDate;
import java.time.chrono.Chronology;
import java.time.chrono.ThaiBuddhistChronology;
import java.time.chrono.ThaiBuddhistDate;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Locale;

public class ChronologyFormatterDemo {
    public static void main(String[] args) {
        LocalDate iso =
            LocalDate.of(2024, 6, 10);

        DateTimeFormatter formatter =
            DateTimeFormatter.ofPattern("uuuu-MM-dd")
                .withResolverStyle(ResolverStyle.STRICT)
                .withChronology(
                    ThaiBuddhistChronology.INSTANCE
                );

        System.out.println("shownThai=" +
            formatter.format(iso));

        System.out.println("asISO=" +
            LocalDate.parse("2567-06-10", formatter));

        System.out.println("thaiDate=" +
            ThaiBuddhistDate.from(
                formatter.parse("2567-06-10")
            ));

        Chronology chronology =
            Chronology.ofLocale(
                Locale.forLanguageTag(
                    "th-TH-u-ca-buddhist"
                )
            );

        System.out.println("localeChrono=" +
            chronology.getId());
    }
}
```

```bash
javac ChronologyFormatterDemo.java
java ChronologyFormatterDemo
```

Stdout:

```text
shownThai=2567-06-10
asISO=2024-06-10
thaiDate=ThaiBuddhist BE 2567-06-10
localeChrono=ThaiBuddhist
```

`uuuu` is proleptic year; `yyyy` is year-of-era; `G` is era; and `Y` is week-based year. When parsing Japanese dates written with eras, keep the full era/year-of-era. A locale used for display does not replace an **explicitly business-confirmed calendar ID**.

## 11. Date Bounds: Not Every ISO Date Can Be Converted

ISO `LocalDate` spans a vast range of dates. Other chronologies can be more restricted:

- `JapaneseChronology` supports the Gregorian period used from Meiji 6 onward.
- `HijrahChronology` has month/year data by variant within a runtime-supported range, with no guarantee for distant historical or far-future dates.
- Calendar results can depend on JDK data/variants; when legal or religious rules require another source, use the approved one.

Never "interpolate" a Hijrah date outside the supported region by adding constants when the date provider reports an error.

### Example 9 — RangeFailureDemo.java

```java
import java.time.DateTimeException;
import java.time.LocalDate;
import java.time.chrono.HijrahChronology;
import java.time.chrono.JapaneseDate;

public class RangeFailureDemo {
    public static void main(String[] args) {
        LocalDate historic =
            LocalDate.of(1600, 1, 1);

        try {
            HijrahChronology.INSTANCE.date(historic);
            System.out.println("oldHijrah=SUPPORTED");
        } catch (DateTimeException ex) {
            System.out.println("oldHijrah=REJECTED");
        }

        try {
            JapaneseDate.from(
                LocalDate.of(1800, 1, 1)
            );
            System.out.println("oldJapan=SUPPORTED");
        } catch (DateTimeException ex) {
            System.out.println("oldJapan=REJECTED");
        }
    }
}
```

```bash
javac RangeFailureDemo.java
java RangeFailureDemo
```

Stdout in the tested JDK:

```text
oldHijrah=REJECTED
oldJapan=REJECTED
```

When rejected, an API should report `DATE_OUTSIDE_SUPPORTED_RANGE` or an appropriate error payload, **not silently switch to another calendar and continue** without notice. Checking `chronology.range(field)` can assist with general range checks, yet a specific date combination is only confirmed by the target chronology's factory/parser.

## 12. Designing According to Business Semantics

| Requirement | What must be preserved | How to implement |
| --- | --- | --- |
| Display ISO in Buddhist year | **Same physical date** | `ThaiBuddhistDate.from(iso)` |
| User enters 2567-06-10 Buddhist | **Calendar ID and year meaning** | Construct with `ThaiBuddhistChronology`, then `LocalDate.from` |
| User enters Reiwa 1 | **Era + year-of-era** | `JapaneseChronology.date(JapaneseEra.REIWA,...)` |
| Same day across 2 chronologies | **Epoch-day** | `isEqual` or `toEpochDay()` |
| Exact same original record | **Calendar ID + source fields** | Compare metadata and schema values |
| Add 1 Hijrah month | **Hijrah month rules** | Perform on `HijrahDate` |
| Add 1 ISO month | **ISO month rules** | `LocalDate.plusMonths(1)` |
| Add exactly 30 days | **30 days, not a month** | Pick day addition per contract |
| Annual anniversary in Hijrah | **Hijrah month-day and year** | Store recurrence rule and generate each occurrence in that chronology |
| "Today" in Ho Chi Minh City | **Business `ZoneId`** | `dateNow(clock)` or `LocalDate.now(clock)` |
| Transaction timestamp | **`Instant`** | Store `Instant` and change calendar only for display |
| Official public holidays | **Authoritative published source** | Use domain-approved legal calendar/source |

### 12.1. ISO-First Storage and Metadata When Auditing Is Needed

Many APIs/databases work cleanly with ISO dates. You can store:

```json
{
  "isoDate": "2024-06-10",
  "sourceCalendarId": "ThaiBuddhist",
  "sourceEra": "BE",
  "sourceYear": 2567,
  "sourceMonth": 6,
  "sourceDay": 10
}
```

This is an **illustrative application schema**, not a JSON format defined by `java.time`. If original input details do not need to be retained, an ISO date may suffice; if legal auditability is required, keep the calendar ID/era and original fields per contract.

A Hijrah recurrence rule must store `calendarId`, `month`, `dayOfMonth`, year/month rules, nonexistent-day policy, and—if time-of-day is involved—`ZoneId`, local time, and DST policy. Never store only the first ISO date and call `plusYears(1)`.

### 12.2. Age, Deadlines, and Holidays

- **Birth dates:** Even converting the source date accurately to ISO does not determine which calendar's years count toward "turning 18". That requires a business/legal rule.
- **Contract deadlines:** Distinguish "30 days", "one ISO month", and "one Hijrah month"; results can diverge.
- **Lunar holidays:** Calendar libraries may compute from a variant; certain regulations require dates officially proclaimed by an authority.
- **Appointments:** A chronology date does not determine an `Instant`; local time and zone are needed to resolve, including DST.

## 13. Validation and Business Errors

An input handling pipeline can look like:

1. Identify `calendarId`/variant/era from the schema.
2. Validate year, month, and day **in the source chronology**.
3. Construct with `Chronology.date(...)`; catch `DateTimeException` on invalid or out-of-range input.
4. If the corresponding ISO date is needed, convert via `LocalDate.from(...)`.
5. Perform month/year/recurrence arithmetic **in the chronology chosen by business rules**.
6. If an actual time is needed, select `ZoneId`/local time and handle DST.
7. Persist the ISO date/`Instant` along with source metadata if auditing demands it.
8. Return stable error codes; never use `ex.getMessage()` strings as an API contract.

Example error codes might be `UNKNOWN_CALENDAR`, `UNSUPPORTED_VARIANT`, `INVALID_ERA`, `INVALID_CALENDAR_DATE`, `DATE_OUTSIDE_SUPPORTED_RANGE`, `BUSINESS_RULE_FAILED`, `AMBIGUOUS_LOCAL_TIME`. These are **application-defined codes**, not Java enums.

## 14. Mistakes and How to Prevent Them

- **Copying YEAR/MONTH/DAY across calendars:** Use `EPOCH_DAY` when the goal is the same day.
- **Dropping the era:** Keep `ERA` when years are era-based.
- **Adding ISO months for Hijrah rules:** Perform arithmetic in the rule's chronology, then convert.
- **Equating equals and isEqual:** Choose equality matching record vs. timeline semantics.
- **Using compareTo to deduplicate days:** `compareTo` checks chronology and may not return 0.
- **Using HashSet to deduplicate by epoch-day:** Normalize to ISO/epoch-day when uniqueness is by timeline.
- **Assuming every ISO date converts to every calendar:** Check supported bounds.
- **Thinking all Hijrah variants are identical:** Confirm variant/data source.
- **Relying on system default zone for today:** Pass `Clock`/`ZoneId` explicitly.
- **Treating epoch-day as a timestamp:** Supply local time and `ZoneId` when an `Instant` is needed.
- **Parsing Buddhist strings with ISO:** Configure the source chronology.
- **Using Locale as legal policy:** Locale does not determine jurisdiction or variant.
- **Repeating Hijrah dates via ISO plusYears:** Generate occurrences in the target calendar.
- **Discarding source metadata when auditing is needed:** Keep calendar ID, era, and fields as required.
- **Not testing JDK/calendar data changes:** Re-verify boundary dates and variants.
- **Treating formatter success as valid business data:** Formatting validation and business rules are separate layers.

## 15. Testing Checklist

| Case | Expected |
| --- | --- |
| ISO → Thai/Japanese/Minguo/Hijrah → ISO | Same epoch-day when supported |
| Thai YEAR 2567 passed directly to `LocalDate.of` | **Not** the same 2024 date |
| ISO vs. Thai same date | `isEqual=true`, `equals=false` |
| `compareTo` vs. `timeLineOrder` | Can differ when chronologies differ |
| Heisei/Reiwa 2019 boundary | Right era; Reiwa 1-04-30 rejected |
| ISO + 1 month vs. Hijrah + 1 month | Can yield different dates |
| Same Instant UTC vs. HCM near midnight | Different local dates |
| Converting Instant to ISO/Thai in same zone | `toInstant()` unchanged |
| Parsing `2567-06-10` with Thai formatter | ISO `2024-06-10` |
| ISO date 1800 to Japanese | Rejected due to range |
| ISO date 1600 to Hijrah-umalqura | Can be rejected due to data |
| Next year's Hijrah anniversary | Computed in Hijrah, not ISO `plusYears` |

If tests depend on the current date, inject `Clock.fixed`. If tests depend on a calendar variant, document the variant/JDK so results are reproducible. The `Hijrah-umalqura` examples above were verified against the tested JDK's data; in deployment, manage data/versions appropriately.

## 16. Review Questions

**1.** Does `ThaiBuddhistDate.from(LocalDate.of(2024,6,10))` change the epoch-day?

**Answer:** No.

**2.** Does `LocalDate.of(2567,6,10)` mean ISO date `2024-06-10`?

**Answer:** No. It is a date in ISO year 2567.

**3.** When do you use `Chronology.dateEpochDay`?

**Answer:** When you want to represent the same physical date in the target chronology.

**4.** How does `isEqual` differ from `equals`?

**Answer:** `isEqual` compares epoch-day; `equals` also compares chronology.

**5.** Does `compareTo` always return 0 for two dates with the same epoch-day?

**Answer:** No, it also compares chronology.

**6.** Why is `ERA` required for Japanese imperial-era dates?

**Answer:** Year-of-era resets whenever the era changes.

**7.** Are adding one ISO month and one Hijrah month always equivalent?

**Answer:** No, the calendars have different month rules.

**8.** Should next year's Hijrah anniversary be computed with `LocalDate.plusYears(1)`?

**Answer:** No, if the business preserves the Hijrah month and day.

**9.** Can the same `Instant` correspond to two different local dates?

**Answer:** Yes, depending on `ZoneId`.

**10.** Is `EPOCH_DAY` enough to pinpoint a meeting at 09:00 in Paris?

**Answer:** No; time, zone, and DST policy are needed.

**11.** Why might ISO date 1800 fail to convert to `JapaneseDate`?

**Answer:** It is outside the supported Japanese calendar range.

**12.** Should you store just `"2567-06-10"` without specifying the chronology?

**Answer:** No, if it could be interpreted as Buddhist or ISO.

**13.** Are Hijrah holidays computed by a library always the official dates everywhere?

**Answer:** No; they also depend on the variant and official declarations.

**14.** When requiring uniqueness per physical day, what can you use?

**Answer:** ISO `LocalDate` or `EPOCH_DAY`, depending on schema.

**15.** Does `Clock.fixed` help test calendar rollovers?

**Answer:** Yes; if the current date depends on time zone, results become reproducible.

## 17. Current Java Documentation

- [Oracle Java SE 26 — Chronology](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/chrono/Chronology.html): `date`, `dateEpochDay`, `dateNow(Clock)`, and `ofLocale`.
- [Oracle Java SE 26 — ChronoLocalDate](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/chrono/ChronoLocalDate.html): `EPOCH_DAY`, `isEqual`, `equals`, and `timeLineOrder`.
- [Oracle Java SE 26 — JapaneseChronology](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/chrono/JapaneseChronology.html): imperial eras and supported range.
- [Oracle Java SE 26 — ThaiBuddhistChronology](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/chrono/ThaiBuddhistChronology.html): Thai Buddhist calendar.
- [Oracle Java SE 26 — HijrahChronology](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/chrono/HijrahChronology.html): variants and date/month data.
- [Oracle Java SE 26 — DateTimeFormatter](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html): chronology-aware formatting and parsing.
- [Oracle Java SE 26 — Clock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Clock.html): injectable time source.
- [Oracle Java SE 26 — java.time](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/package-summary.html): preferring ISO for system interoperability.

**Remember:** `Chronology.date`/`dateEpochDay` can preserve the **same day on the timeline**, not year-month-day numbers, eras, variants, month-addition rules, or holiday meanings. Whichever calendar a business rule operates in, use that exact calendar; most interoperable date data can be stored in ISO with source metadata when needed, and timestamps should only be constructed after determining time of day and `ZoneId`.
