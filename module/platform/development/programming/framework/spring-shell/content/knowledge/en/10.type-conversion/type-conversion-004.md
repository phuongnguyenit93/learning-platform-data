# Dates, Times, Formats, and Time Zones to Publish

When a user enters a date or timestamp into a command, Spring Shell receives the input as text and converts it to the Java type declared by the command method. For date and time data, simply declaring `LocalDate`, `LocalDateTime`, or `ZonedDateTime` is not enough to provide a clear CLI interface: the application must publish which input string format is expected, whether an offset or time zone is required, and which time zone is used to display results.

In the SPRING_SHELL module, this topic connects directly to type conversion, validation, help text, and scriptability. A stable date-time convention helps operators enter valid data and enables automated systems to invoke the CLI without depending on the host machine's regional settings.

## 1. Choosing the Right Temporal Type Before Choosing a Format

Java provides the `java.time` API to model different temporal concepts. Choose the type based on data semantics rather than whichever is easiest to parse.

| Java Type | Represents | Has Offset/Time Zone? | Use Case |
| --- | --- | --- | --- |
| `LocalDate` | Calendar date, e.g., `2026-11-26` | No | Birthdates, report dates, effective dates |
| `LocalTime` | Time of day, e.g., `09:30:00` | No | Opening hours, daily job execution times |
| `LocalDateTime` | Date and time, e.g., `2026-11-26T09:30:00` | No | Wall-clock time when the time zone is managed separately |
| `Instant` | A point on the UTC timeline | UTC semantics, does not retain a regional time zone | Event timestamps, storage and interchange timestamps |
| `OffsetDateTime` | Date-time with a UTC offset, e.g., `2026-11-26T09:30:00+07:00` | Has offset, does not retain zone rules | Protocol exchange or data needing only an offset |
| `ZonedDateTime` | Date-time, resolved offset, and zone ID, e.g., `2026-11-26T09:30:00+07:00[Asia/Ho_Chi_Minh]` | Has regional time zone | Appointments, location-based schedules and local time rules |

Common choices:

- Use `LocalDate` for dates not tied to a specific instant. A birthday does not need to be converted to UTC.
- Use `Instant` for when an event occurred. When displaying to users, convert the `Instant` to the time zone published by the interface.
- Use `LocalDateTime` when the value is a wall-clock time and the application accepts the time zone separately, e.g., `--at 2026-11-26T09:30:00 --zone Asia/Ho_Chi_Minh`.
- Use `OffsetDateTime` when the input string already includes a UTC offset and there is no need to preserve a zone ID.
- Use `ZonedDateTime` when you need to retain a zone ID such as `Asia/Ho_Chi_Minh` to apply that region's time rules.

`LocalDateTime` does not represent a unique global instant. Two people in different time zones can both enter `2026-11-26T09:30:00` while referring to two different UTC instants. Therefore, never store or transmit a `LocalDateTime` as a global timestamp without specifying a time zone.

## 2. Publishing Input Formats for Commands

A CLI should use a readable, stable format that does not depend on the operating system's locale. For commands used in scripts, ISO-8601 is usually the right choice:

| Input Data | Format to Publish | Example |
| --- | --- | --- |
| Date | `uuuu-MM-dd` | `2026-11-26` |
| Time | `HH:mm:ss` | `09:30:00` |
| Local date and time | `uuuu-MM-dd'T'HH:mm:ss` | `2026-11-26T09:30:00` |
| Date-time with offset | ISO offset date-time | `2026-11-26T09:30:00+07:00` |
| Date-time with zone ID | ISO zoned date-time | `2026-11-26T09:30:00+07:00[Asia/Ho_Chi_Minh]` |
| UTC instant | ISO instant | `2026-11-26T02:30:00Z` |

Avoid forcing users to guess whether `03/04/2026` means April 3 or March 4. If business rules mandate `dd/MM/uuuu`, state that explicitly in the option description and use a formatter with that exact pattern. For automated CLIs, never vary formats automatically based on the machine's language or region.

### Using Built-in ISO Formatters

`DateTimeFormatter` provides formatters for common temporal types. ISO formatters standardize how data is parsed and printed:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;

LocalDate date = LocalDate.parse(
        "2026-11-26",
        DateTimeFormatter.ISO_LOCAL_DATE
);

LocalDateTime localDateTime = LocalDateTime.parse(
        "2026-11-26T09:30:00",
        DateTimeFormatter.ISO_LOCAL_DATE_TIME
);

OffsetDateTime offsetDateTime = OffsetDateTime.parse(
        "2026-11-26T09:30:00+07:00",
        DateTimeFormatter.ISO_OFFSET_DATE_TIME
);

ZonedDateTime zonedDateTime = ZonedDateTime.parse(
        "2026-11-26T09:30:00+07:00[Asia/Ho_Chi_Minh]",
        DateTimeFormatter.ISO_ZONED_DATE_TIME
);

Instant instant = Instant.parse(
        "2026-11-26T02:30:00Z"
);
```

The strings above represent the same instant in two offset/zoned forms: `09:30` in `Asia/Ho_Chi_Minh` corresponds to `02:30Z`. `LocalDateTime` carries no offset, so it cannot infer that equivalence on its own.

## 3. Converting Strings to Date-Time Types in Spring Shell

Spring Shell converts option values from strings to the parameter types of command methods. The Types section of the Spring Shell 3.4 documentation lists common types such as `String`, boolean, numbers, enums, and arrays; it does not publish a dedicated date-time format contract for every `java.time` type. Therefore, if a CLI needs a stable date-time syntax, declare an explicit formatter via a converter or parse the string directly in the command.

### Approach 1: Register a Converter for LocalDate

Spring uses `Converter<S, T>` to convert a source type to a target type. You can create a `String` to `LocalDate` converter and register it as a Spring bean:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;

import org.springframework.core.convert.converter.Converter;
import org.springframework.stereotype.Component;

@Component
public class IsoLocalDateConverter implements Converter<String, LocalDate> {

    @Override
    public LocalDate convert(String source) {
        try {
            return LocalDate.parse(
                    source,
                    DateTimeFormatter.ISO_LOCAL_DATE
            );
        }
        catch (DateTimeParseException ex) {
            throw new IllegalArgumentException(
                    "Date must follow the uuuu-MM-dd format, e.g., 2026-11-26",
                    ex
            );
        }
    }
}
```

The command can then declare its parameter as `LocalDate`:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;

import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ReportCommands {

    @Command(command = "report daily", description = "Generate a daily report.")
    public String daily(
            @Option(
                longNames = "date",
                description = "Date in ISO uuuu-MM-dd format, e.g., 2026-11-26"
            ) LocalDate date) {

        return "Generating report for date " +
                date.format(DateTimeFormatter.ISO_LOCAL_DATE);
    }
}
```

When invoking the command, the user passes a string following the published contract:

```text
shell:> report daily --date 2026-11-26
Generating report for date 2026-11-26
```

The converter is responsible for conversion and format error reporting. The command receives an already-converted `LocalDate`, so business logic does not need to re-parse strings every time.

With the new annotation model in Spring Shell 3.x, the command class must be a Spring bean and included in discovery via `@CommandScan` or `@EnableCommand`. In Spring Boot 3.x applications, `@CommandScan` is typically placed on the application class. Spring Boot 4 enables command scanning automatically, so this annotation is not needed.

With the legacy annotation model in Spring Shell 3.x, methods can use `@ShellComponent`, `@ShellMethod`, and `@ShellOption` with a `LocalDate` parameter. With the 3.x new annotation model, use `@Command(command = ...)` and `@Option(longNames = ...)` as shown in the example. Spring Shell 4.x uses `@Component`, `@Command(name = ...)`, and `@Option(longName = ...)`; the converter still implements Spring's `Converter<String, LocalDate>`. If using custom converters with Spring Shell 4's `@Command` model, use at least version 4.0.3, where the custom converter bug with annotation commands was fixed.

### Approach 2: Parse the String Directly in the Command

If a format is used by only one command, or you want error messages tightly tailored to the business context, you can accept `String` and parse with `DateTimeFormatter`:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;

@ShellMethod(key = "report daily", value = "Generate a daily report.")
public String daily(@ShellOption(value = "--date") String dateText) {
    try {
        LocalDate date = LocalDate.parse(
                dateText,
                DateTimeFormatter.ISO_LOCAL_DATE
        );
        return "Generating report for date " + date;
    }
    catch (DateTimeParseException ex) {
        throw new IllegalArgumentException(
                "The --date value must follow the uuuu-MM-dd format, e.g., 2026-11-26",
                ex
        );
    }
}
```

The advantage of this approach is that the command has full control over error messages and formatting. In return, the parameter type remains `String`, so the command must parse before calling the service. Do not duplicate the same parsing snippet across many commands; when multiple commands accept the same date-time type, a shared converter is easier to maintain.

## 4. Using Custom Formats and Strict Validation

If business rules require dates in `dd/MM/uuuu`, create a dedicated formatter instead of relying on the default locale:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Locale;

private static final DateTimeFormatter VIETNAMESE_DATE =
        DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.ROOT)
                .withResolverStyle(ResolverStyle.STRICT);

LocalDate date = LocalDate.parse("26/11/2026", VIETNAMESE_DATE);
```

`ResolverStyle.STRICT` requires calendar-valid dates. For instance, `31/02/2026` is rejected instead of being silently adjusted. When using a custom pattern, document the exact pattern in the option's `description` and usage docs:

```text
--date 26/11/2026
```

Do not accept both `yyyy-MM-dd` and `dd/MM/yyyy` while trying to guess the format from the string. Multiple formats introduce ambiguity, make scripts unpredictable, and cause data errors to surface too late.

## 5. Distinguishing Offsets and Regional Time Zones

An offset is a specific difference from UTC at a point in time, e.g., `+07:00`. A regional time zone is an ID like `Asia/Ho_Chi_Minh`, accompanied by maintained time rules for that location. These two concepts are not completely interchangeable.

| Value | What Does It Mean? | Example |
| --- | --- | --- |
| UTC offset | Offset from UTC at that point in time | `+07:00` |
| Zone ID | Region identifier with time rules | `Asia/Ho_Chi_Minh` |
| `ZoneId` | Java type representing a zone ID or offset | `ZoneId.of("Asia/Ho_Chi_Minh")` |
| `ZoneOffset` | Java type representing a fixed offset | `ZoneOffset.of("+07:00")` |

If you store only `+07:00`, the application knows the offset at that moment but not the location's rules at other times of year. If the domain involves location-based schedules, store or accept a regional Zone ID. Avoid abbreviations like `CST`, `IST`, or `ICT` because they can be ambiguous or fail to specify full regional rules.

Example creating a `ZoneId` from input:

```java
import java.time.ZoneId;
import java.time.DateTimeException;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
```

If the zone name is invalid, `ZoneId.of` throws `DateTimeException`. The CLI should turn that error into a message with a valid example, such as `--zone Asia/Ho_Chi_Minh`.

## 6. When a Command Accepts Local Time and Time Zone Separately

A clean design for scheduling is to accept two separate options:

- `--at`: local date and time in ISO local date-time format.
- `--zone`: regional time zone ID, e.g., `Asia/Ho_Chi_Minh`.

The command can combine them into a `ZonedDateTime`:

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.List;

@ShellMethod(key = "meeting schedule", value = "Schedule a meeting by time zone.")
public String schedule(
        @ShellOption(value = "--at") LocalDateTime localDateTime,
        @ShellOption(value = "--zone") String zoneText) {

    ZoneId zone = ZoneId.of(zoneText);
    List<ZoneOffset> validOffsets =
            zone.getRules().getValidOffsets(localDateTime);

    if (validOffsets.isEmpty()) {
        throw new IllegalArgumentException(
                "Local time does not exist in time zone " + zone
        );
    }

    if (validOffsets.size() > 1) {
        throw new IllegalArgumentException(
                "Local time occurs twice in time zone " + zone
                        + "; please provide an offset to disambiguate the instant"
        );
    }

    ZonedDateTime scheduledAt = ZonedDateTime.ofStrict(
            localDateTime,
            validOffsets.get(0),
            zone
    );

    return "Scheduled at " +
            scheduledAt.format(DateTimeFormatter.ISO_ZONED_DATE_TIME);
}
```

Example invocation:

```text
shell:> meeting schedule --at 2026-11-26T09:30:00 --zone Asia/Ho_Chi_Minh
Scheduled at 2026-11-26T09:30:00+07:00[Asia/Ho_Chi_Minh]
```

Checking `getValidOffsets` handles two situations that can happen in regions with daylight saving time transitions:

- No valid offset: the local time falls into a skipped gap when clocks spring forward, e.g., from 01:59 to 03:00.
- Two valid offsets: the local time occurs twice when clocks fall back.

`LocalDateTime.atZone(zone)` resolves these cases automatically under Java's rules: times in a gap are pushed forward, while overlapped times typically choose the earlier offset. If business scheduling needs deterministic behavior, publish the policy and handle it explicitly as shown above, or require users to provide an offset alongside the time.

## 7. Choosing Representations for Storage and Output

A practical convention is to store event timestamps as `Instant`, while storing the regional time zone separately if the domain needs to know the location or reconstruct local wall-clock time.

Example converting a user-provided instant to UTC:

```java
ZonedDateTime scheduledAt = ZonedDateTime.parse(
        "2026-11-26T09:30:00+07:00[Asia/Ho_Chi_Minh]",
        DateTimeFormatter.ISO_ZONED_DATE_TIME
);

Instant storedAt = scheduledAt.toInstant();
String utcText = DateTimeFormatter.ISO_INSTANT.format(storedAt);
String localText = scheduledAt.format(DateTimeFormatter.ISO_ZONED_DATE_TIME);
```

Output:

```text
UTC:   2026-11-26T02:30:00Z
Local: 2026-11-26T09:30:00+07:00[Asia/Ho_Chi_Minh]
```

Both strings represent the same instant. The UTC string is suited for interchange and timestamp storage; the string with a Zone ID is useful when displaying local schedules or auditing regional configuration.

To display an `Instant` in a published time zone, convert explicitly:

```java
ZoneId displayZone = ZoneId.of("Asia/Ho_Chi_Minh");
ZonedDateTime displayed = storedAt.atZone(displayZone);

String output = displayed.format(DateTimeFormatter.ISO_ZONED_DATE_TIME);
```

Do not use `ZoneId.systemDefault()` as an implicit convention for CLIs. Container servers, operator workstations, and CI runners can all have different time zones configured. If a default time zone is part of the domain, configure it as an explicit value and display it in help text or output.

## 8. Publishing Formats and Time Zones in Help Text

Users need to know the format right where they enter options. Command descriptions should answer these questions:

- Does the date-time use ISO-8601 or a custom pattern?
- Is passing an offset or Zone ID required?
- If a time zone is omitted, which zone does the application use?
- Is output printed in UTC or a local time zone?
- For schedules in regions with daylight saving transitions, how does the application handle repeated or non-existent times?

Example option descriptions:

```java
@Command(
    command = "meeting schedule",
    description = "Schedule an event at the specified time and time zone."
)
public String schedule(
        @Option(
            longNames = "at",
            description = "ISO local date-time, e.g., 2026-11-26T09:30:00"
        ) LocalDateTime at,
        @Option(
            longNames = "zone",
            description = "Zone ID, e.g., Asia/Ho_Chi_Minh"
        ) String zone) {
    // ...
}
```

When a command requires a global instant, the description should state clearly that an offset or zone is required. For example: `ISO-8601 date-time with offset, e.g., 2026-11-26T09:30:00+07:00`. If the command accepts `ZonedDateTime`, you can publish a sample containing both offset and Zone ID.

For commands used in scripts, keep output formats stable and machine-parseable. Avoid printing only `26/11/2026 09:30` without a time zone if the timestamp is exchanged between systems.

## 9. Common Errors and How to Handle Them

| Symptom | Common Cause | How to Handle |
| --- | --- | --- |
| `26/11/2026` fails to parse | Converter expects ISO `uuuu-MM-dd` | Enter the published format or change the formatter as required |
| `31/02/2026` is accepted unexpectedly | Formatter is not in strict mode | Use `ResolverStyle.STRICT` for custom patterns |
| Same clock time produces two different timestamps | `LocalDateTime` was interpreted in two different time zones | Accept an offset/Zone ID or mandate an explicit time zone |
| Scheduled time shifts when moving machines | Application relies on the OS default time zone | Use an explicit `ZoneId` and publish it |
| Invalid Zone ID | Wrong region name or unsupported abbreviation | Use an IANA zone ID such as `Asia/Ho_Chi_Minh` |
| Scheduled time falls in a skipped or repeated DST hour | Zone rules cause a local time not to exist or to occur twice | Check `ZoneRules.getValidOffsets` and publish the handling policy |
| Spring Shell reports type cannot be converted | Converter not registered, not discovered by Spring, or version bug | Register converter bean, verify imports/APIs, and check Spring Shell version |
| Output displays a different hour than user entered | `Instant` was converted to a different time zone when rendering | State the display time zone clearly and print with offset/Zone ID |

## 10. Checklist for Designing Date-Time Commands

- Choose Java types by semantics: `LocalDate`, `LocalTime`, `LocalDateTime`, `Instant`, `OffsetDateTime`, or `ZonedDateTime`.
- Publish input formats with concrete examples in `description` or help documentation.
- Use ISO-8601 for CLIs and scripts unless business requirements dictate otherwise.
- When using custom patterns, specify a fixed `Locale` and `ResolverStyle.STRICT`.
- Register converters for shared date-time types; report errors with valid format examples.
- Never guess time zones from the host machine or ambiguous abbreviations.
- Require an offset or Zone ID whenever identifying a global instant.
- Define a policy when local time is repeated or non-existent due to time zone rules.
- Store timestamps in UTC where appropriate; keep Zone ID separately if local schedules must be reconstructed.
- Publish the output time zone and test the same command on machines with different regional settings.

## References

- [Spring Shell 3.4 — Types](https://docs.spring.io/spring-shell/reference/3.4/options/types.html)
- [Spring Shell 4.0.4 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Spring Shell Releases — Custom converters fixed in 4.0.3](https://github.com/spring-projects/spring-shell/releases)
- [Spring Framework — Type Conversion and ConversionService](https://docs.spring.io/spring-framework/reference/core/validation/convert.html)
- [Java SE — java.time Package](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/package-summary.html)
- [Java SE — DateTimeFormatter](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html)
- [Java SE — ZonedDateTime](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html)
