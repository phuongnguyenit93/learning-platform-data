# Dates, Times, Time Zones, and Compatible Data Types

## Lesson Objectives

In Spring Web Flow, data submitted from forms usually arrives as strings. When users enter a check-in date, appointment time, or event start instant, Web Flow must convert those strings into the model's Java types before running validation and transitions. When re-rendering, the application also needs to convert Java values back into strings that the UI can display.

For dates and times, type conversion must also answer **what the value represents**:

- A calendar date, independent of time zone?
- A time of day, not yet tied to a specific date?
- An absolute instant on the timeline?
- A local time in the venue's time zone?

Choosing the wrong data type can cause off-by-one-day displays, misscheduled appointments, or conflicting interpretations of the same request.

After this lesson, you will be able to:

1. Choose `LocalDate`, `LocalTime`, `LocalDateTime`, `Instant`, `OffsetDateTime`, or `ZonedDateTime` based on business semantics.
2. Distinguish **formatting**, **type conversion**, **locale**, and **time zone**.
3. Configure `ConversionService` for Spring Web Flow and share formatters with Spring MVC.
4. Use `@DateTimeFormat`, `Formatter`, `Converter`, and `DateTimeFormatterRegistrar`.
5. Bind values from HTML date/time controls onto a `view-state` model.
6. Handle Daylight Saving Time (DST) gaps and repeated hours when converting local time to an absolute instant.
7. Maintain compatibility with `java.util.Date`, `java.sql.Date`, `Timestamp`, and legacy data.
8. Test malformed inputs, different time zones, leap days, and boundary instants.

## 1. Dates and Times Have Different Meanings

Never pick a Java type merely because a property is named `date`, `time`, or `createdAt`. Clarify the meaning first.

| Business need | Java type to consider | Example |
| --- | --- | --- |
| A calendar date | `LocalDate` | Birth date, leave day, check-in date |
| A time of day | `LocalTime` | Opening hours, shift start time |
| Local date and time without a time zone | `LocalDateTime` | User enters 09:30 on 20/05 |
| An absolute instant on the timeline | `Instant` | Record creation time, time an event occurred |
| Date/time with a specific UTC offset | `OffsetDateTime` | `2026-05-20T09:30:00+07:00` |
| Date/time with region zone ID and rules | `ZonedDateTime` | 09:30 in `Asia/Ho_Chi_Minh` |
| A standalone UTC offset | `ZoneOffset` | `+07:00`, `Z` |
| An IANA time zone region | `ZoneId` | `Asia/Ho_Chi_Minh`, `Europe/Paris` |

### 1.1. `LocalDate` Is Not an Instant

`LocalDate.of(2026, 5, 20)` represents the date May 20, 2026. It contains no hour, offset, or time zone. A birth date `2000-10-31` does not become a different day just because the server runs in UTC while the user is in another region.

Therefore, do not turn a `LocalDate` into a `Date` by attaching the machine's default time zone and storing a timestamp when business logic only needs a calendar date. Reading it back in another time zone can shift the date by a day.

### 1.2. `LocalDateTime` Is Not an Absolute Instant

`LocalDateTime.of(2026, 5, 20, 9, 30)` only states “09:30 on May 20, 2026.” It does not state where 09:30 occurs.

If two people in two time zones both enter `09:30`, those represent two different physical instants. Converting local time to an absolute instant requires adding a `ZoneId` or `ZoneOffset`.

### 1.3. `Instant` Represents a Point on the Timeline

`Instant` is normalized to UTC and fits:

- Record creation/update timestamps.
- Request receipt timestamps.
- When an event occurred.
- Moments that must be compared, sorted, or used for duration math across the system.

Example:

```java
Instant occurredAt = Instant.parse("2026-05-20T02:30:00Z");
```

This value is a single unique instant. When displaying in another region, the application converts `Instant` to the target time zone; the `Instant` itself never changes.

### 1.4. `OffsetDateTime` and `ZonedDateTime` Differ

`OffsetDateTime` holds date/time plus an offset, such as `+07:00`. An offset indicates the difference from UTC at that moment, but carries no full regional rules.

`ZonedDateTime` also holds a `ZoneId`, such as `Europe/Paris`. It can apply that region's seasonal clock changes (DST).

A single offset `+01:00` cannot represent Paris's rules across the entire year. At another time of year, Paris uses `+02:00`.

## 2. Locale, Time Zone, and Format Are Three Separate Concepts

Three concepts are frequently conflated:

| Concept | Question answered | Example |
| --- | --- | --- |
| **Locale** | Which language conventions does the user use for dates/months/numbers? | `vi-VN`, `en-US` |
| **Time zone** | Which region of the world does the local time belong to? | `Asia/Ho_Chi_Minh`, `Europe/Paris` |
| **Format/pattern** | Which string syntax formats the date/time? | `dd/MM/uuuu`, `yyyy-MM-dd'T'HH:mm` |

Locale `vi-VN` does not automatically imply time zone `Asia/Ho_Chi_Minh`. A Vietnamese speaker may live in Paris; an app may display English while scheduling appointments in a hotel's local time zone.

Spring's `Formatter<T>` receives `Locale` in `parse` and `print`, whereas time zones must be handled explicitly through data types and business rules. Do not expect changing locale to automatically shift instants from UTC to local time.

### Example: Same Instant, Two Representations

```java
Instant instant = Instant.parse("2026-05-20T02:30:00Z");

ZonedDateTime vietnam =
        instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));

ZonedDateTime paris =
        instant.atZone(ZoneId.of("Europe/Paris"));
```

`vietnam` and `paris` represent the exact same `Instant`, yet their local hour values differ. Formatting strings can vary by locale without altering the underlying instant.

## 3. How Do HTML Forms Submit Dates and Times?

HTML date/time controls define their own wire value formats. Browser UIs may display values using the OS language, yet the **submitted value** follows HTML's standard format.

| HTML control | Sample submitted value | Suitable Java type |
| --- | --- | --- |
| `<input type="date">` | `2026-05-20` | `LocalDate` |
| `<input type="time">` | `09:30` or `09:30:15` | `LocalTime` |
| `<input type="datetime-local">` | `2026-05-20T09:30` | `LocalDateTime` |
| Free-form text input | `20/05/2026` | Type matching configured formatter |

**`datetime-local` sends neither a time zone nor an offset.** It submits only the local date and time chosen by the user. If that represents an appointment at a specific venue, the form must also pass `ZoneId` or the application must obtain the venue's time zone from a trusted source.

UI example:

```html
<label for="arrivalDate">Check-in date</label>
<input id="arrivalDate"
       name="arrivalDate"
       type="date"
       value="2026-05-20">

<label for="arrivalTime">Check-in time</label>
<input id="arrivalTime"
       name="arrivalTime"
       type="time"
       value="09:30">

<label for="meetingAt">Local date/time</label>
<input id="meetingAt"
       name="meetingAt"
       type="datetime-local"
       value="2026-05-20T09:30">
```

These HTML values are not the only display formats. Browsers may present localized UI widgets while still sending standardized machine strings in requests. Hence, for standard HTML controls, prefer ISO-compatible formats rather than forcing the server to parse `dd/MM/yyyy`.

## 4. How Does Spring Web Flow Convert Form Data?

When a `view-state` binds a model, request parameters arrive as strings. Web Flow must convert strings to property types before assigning them:

```xml
<view-state id="enterBookingDetails"
            view="booking/details"
            model="booking">
    <binder>
        <binding property="arrivalDate" required="true" />
        <binding property="arrivalTime" required="true" />
    </binder>
    <transition on="review" to="reviewBooking" />
</view-state>
```

If the model declares:

```java
private LocalDate arrivalDate;
private LocalTime arrivalTime;
```

Web Flow needs a conversion/formatting service capable of handling those types. Once binding succeeds, model validation runs next. If a string fails to parse, Web Flow records a binding/conversion error and re-renders the view so the user can fix it.

### Converter and Formatter

Spring provides two main abstractions:

| Abstraction | Purpose | When to use |
| --- | --- | --- |
| `Converter<S, T>` | Converts one object type to another | `String` → enum, ID → value object, `Date` → `Instant` |
| `Formatter<T>` | Parses/prints between `String` and an object type with `Locale` support | Dates/times entered by users and rendered in forms |

`Formatter<T>` extends `Printer<T>` and `Parser<T>`. It is typically the right choice for web fields because both directions must be handled:

```text
Request string → parse → LocalDate
View model     → print → Request/display string
```

Do not write a converter that only parses from `String` if the view also needs to print Java values into forms; a formatter handles both directions.

## 5. Choosing `java.time` for the Model

For modern Java applications, prefer `java.time` APIs over the mutable, time-zone-confusing legacy date/time classes.

Model example:

```java
import java.io.Serializable;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.LocalDateTime;

import org.springframework.format.annotation.DateTimeFormat;

public class BookingDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
    private LocalDate arrivalDate;

    @DateTimeFormat(iso = DateTimeFormat.ISO.TIME)
    private LocalTime arrivalTime;

    @DateTimeFormat(pattern = "uuuu-MM-dd'T'HH:mm")
    private LocalDateTime localArrival;

    private String zoneId;

    // Getters/setters
}
```

Explanation:

- `arrivalDate` accepts ISO date strings like `2026-05-20`.
- `arrivalTime` accepts times such as `09:30`.
- `localArrival` accepts local date/time from `datetime-local`, without an offset.
- `zoneId` stores the time zone ID separately, such as `Asia/Ho_Chi_Minh`.

In production apps, validate `zoneId` with `ZoneId.of(...)` and verify whether the user is permitted to pick that zone. If the time zone is determined by a venue, read it from venue configuration instead of trusting a tamperable form field.

### Do Not Arbitrarily Attach a Time Zone to `LocalDate` or `LocalTime`

`LocalDate` needs no time zone. `LocalTime` likewise needs no time zone when representing opening hours or a schedule slot without a specific calendar date. If converting them into an `Instant`, both date and time zone information must be supplied.

## 6. Formatting Dates and Times with `@DateTimeFormat`

Spring provides `@DateTimeFormat` to control how values are parsed and printed during data binding.

### 6.1. Prefer ISO When Possible

```java
@DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
private LocalDate date;

@DateTimeFormat(iso = DateTimeFormat.ISO.TIME)
private LocalTime time;

@DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME)
private OffsetDateTime occurredAt;
```

ISO keeps formats consistent across browsers, servers, and APIs. For `LocalDateTime` bound from HTML `datetime-local`, you can specify the exact pattern:

```java
@DateTimeFormat(pattern = "uuuu-MM-dd'T'HH:mm")
private LocalDateTime localMeetingTime;
```

Do not expect an offset on a `LocalDateTime` field when the client sends none. If the form sends `2026-05-20T09:30+07:00`, `OffsetDateTime` is the more appropriate type.

### 6.2. Use a Pattern When Business Requirements Dictate

Example text input displaying `20/05/2026`:

```java
@DateTimeFormat(pattern = "dd/MM/uuuu")
private LocalDate arrivalDate;
```

Common pattern symbols:

| Symbol | Meaning | Example |
| --- | --- | --- |
| `dd` | Day of month | `20` |
| `MM` | Month | `05` |
| `uuuu` | Proleptic ISO year | `2026` |
| `HH` | 24-hour clock hour | `09`, `17` |
| `hh` | 12-hour clock hour | `09` |
| `mm` | Minute | `30` |
| `ss` | Second | `45` |
| `XXX` | Offset like `+07:00` | `+07:00` |
| `VV` | Time zone ID | `Asia/Ho_Chi_Minh` |
| `a` | AM/PM | `AM` |

Very common pattern mistakes:

- `MM` is month; `mm` is minute.
- `HH` is 24-hour; `hh` is 12-hour.
- `yyyy` is year-of-era; `YYYY` is week-based year, which can differ around year boundaries.
- For strict calendar formatting, `uuuu` is usually the clearest choice for proleptic year.

If formatting must adapt to locale, consider `style` or a `Locale`-aware formatter. For machine/API data, ISO or fixed patterns are much easier to keep compatible than locale-dependent formats.

### 6.3. Compatibility with Newer JDKs

Locale-dependent and environment-dependent format styles can shift across JDK versions. Starting with JDK 20+, certain locale-based date/time/number formatting behaviors differ from older runtimes. For persisted data, inter-service payloads, or HTML controls, prefer **ISO or fixed application-controlled patterns**; do not rely on `SHORT` style when consistent strings across environments are needed.

## 7. Configuring `ConversionService` for Spring Web Flow

Spring Web Flow relies on Spring's type conversion and formatting system for most data binding needs. However, the `ConversionService` created by default for Web Flow is **not necessarily the same instance** as Spring MVC's conversion service.

Once you start registering custom formatters, wire both sides explicitly to avoid situations like:

```text
Spring MVC controller parses LocalDate fine
but Spring Web Flow view-state reports typeMismatch
```

### 7.1. Creating a Shared `FormattingConversionService`

XML configuration example:

```xml
<bean id="applicationConversionService"
      class="org.springframework.format.support.FormattingConversionServiceFactoryBean">
    <property name="formatters">
        <set>
            <bean class="com.example.format.LocalDateDmyFormatter" />
        </set>
    </property>
</bean>

<bean id="webFlowConversionService"
      class="org.springframework.binding.convert.service.DefaultConversionService">
    <constructor-arg ref="applicationConversionService" />
</bean>

<mvc:annotation-driven
        conversion-service="applicationConversionService" />

<webflow:flow-builder-services
        id="flowBuilderServices"
        conversion-service="webFlowConversionService" />

<webflow:flow-registry
        id="flowRegistry"
        flow-builder-services="flowBuilderServices">
    <webflow:flow-location
            path="/WEB-INF/flows/booking/booking.xml" />
</webflow:flow-registry>
```

The XML shows how the conversion services connect:

- `applicationConversionService` is Spring's `FormattingConversionService` holding the formatters.
- Spring MVC uses it via `mvc:annotation-driven`.
- Web Flow Binding's `DefaultConversionService` delegates to that same service.
- `flow-builder-services` supplies the conversion service to the flow registry when building flows.

Ensure the application declares the `beans`, `mvc`, and `webflow` XML namespaces and matching schemas. If `flow-builder-services` already exists elsewhere, configure it on the registry actually serving your flows; do not accidentally define two registries and leave flows on the default one.

Some older flows declare named converters directly on bindings, e.g., `<binding property="arrivalDate" converter="shortDate" />`. Spring Binding's named converter mechanism is kept for backwards compatibility but is deprecated; for modern apps, register `Converter`/`Formatter` in Spring's `ConversionService` so MVC and Web Flow share the same rules.

### 7.2. Registering JSR-310 Formatters for `java.time`

You can use `DateTimeFormatterRegistrar` to register formatters for `java.time` types:

```java
import org.springframework.format.FormatterRegistry;
import org.springframework.format.datetime.standard.DateTimeFormatterRegistrar;
import org.springframework.format.support.FormattingConversionServiceFactoryBean;

public class ApplicationConversionServiceFactoryBean
        extends FormattingConversionServiceFactoryBean {

    @Override
    protected void installFormatters(FormatterRegistry registry) {
        DateTimeFormatterRegistrar registrar =
                new DateTimeFormatterRegistrar();
        registrar.setUseIsoFormat(true);
        registrar.registerFormatters(registry);
    }
}
```

`setUseIsoFormat(true)` instructs JSR-310 formatters to use ISO standards instead of locale-dependent styles. If you want custom global patterns for `LocalDate`, `LocalTime`, or `LocalDateTime`, call `setDateFormatter(...)`, `setTimeFormatter(...)`, or `setDateTimeFormatter(...)` before `registerFormatters(...)`.

Example:

```java
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import org.springframework.format.FormatterRegistry;

void registerDateTimeFormatters(FormatterRegistry registry) {
    DateTimeFormatterRegistrar registrar =
            new DateTimeFormatterRegistrar();

    registrar.setDateFormatter(
        DateTimeFormatter.ofPattern("dd/MM/uuuu")
                .withResolverStyle(ResolverStyle.STRICT));
    registrar.setTimeFormatter(
        DateTimeFormatter.ofPattern("HH:mm")
                .withResolverStyle(ResolverStyle.STRICT));
    registrar.setDateTimeFormatter(
        DateTimeFormatter.ofPattern("dd/MM/uuuu HH:mm")
                .withResolverStyle(ResolverStyle.STRICT));

    registrar.registerFormatters(registry);
}
```

This sets default patterns for the respective JSR-310 types. If the same app mixes HTML `date` controls with text fields using `dd/MM/uuuu`, avoid a global configuration that prevents ISO strings submitted by browsers from parsing. Use field-specific `@DateTimeFormat` or separate purpose-built formatters instead.

Note: `setDateTimeFormatter(...)` applies to `LocalDateTime`, `OffsetDateTime`, and `ZonedDateTime`. The `dd/MM/uuuu HH:mm` pattern above fits only local date/time values without offset/zone. If the model contains `OffsetDateTime` or `ZonedDateTime`, use formats containing offset/zone parts or declare field-specific formatters.

The global patterns in this example use `ResolverStyle.STRICT` to reject non-existent dates rather than silently adjusting them. When writing your own `Formatter`, pick your strictness intentionally; for reservations or critical business dates, never silently normalize an invalid date.

### 7.3. Using Java Configuration

In Spring MVC, formatters can be registered through `WebMvcConfigurer`:

```java
@Configuration
public class WebFormattingConfiguration implements WebMvcConfigurer {

    @Override
    public void addFormatters(FormatterRegistry registry) {
        DateTimeFormatterRegistrar registrar =
                new DateTimeFormatterRegistrar();
        registrar.setUseIsoFormat(true);
        registrar.registerFormatters(registry);
        registry.addFormatter(new LocalDateDmyFormatter());
    }
}
```

For Web Flow, `FlowBuilderServices` must also receive the matching conversion service. Depending on your Java/XML setup, create Spring Binding's `DefaultConversionService` delegating to the same `FormattingConversionService` and call `setConversionService(...)` on the builder. Do not configure MVC alone and assume Web Flow automatically uses that same instance.

## 8. Writing a Custom `Formatter<LocalDate>`

When a text field needs to accept `20/05/2026`, a custom formatter controls both parse and print.

```java
package com.example.format;

import java.text.ParseException;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.Locale;

import org.springframework.format.Formatter;

public class LocalDateDmyFormatter implements Formatter<LocalDate> {

    private DateTimeFormatter formatter(Locale locale) {
        return DateTimeFormatter.ofPattern("dd/MM/uuuu", locale)
                .withResolverStyle(ResolverStyle.STRICT);
    }

    @Override
    public LocalDate parse(String text, Locale locale)
            throws ParseException {
        try {
            return LocalDate.parse(text, formatter(locale));
        } catch (DateTimeParseException ex) {
            ParseException parseException = new ParseException(
                    "Date must match dd/MM/yyyy",
                    Math.max(0, ex.getErrorIndex()));
            parseException.initCause(ex);
            throw parseException;
        }
    }

    @Override
    public String print(LocalDate value, Locale locale) {
        return value == null ? "" : formatter(locale).format(value);
    }
}
```

The formatter handles both directions:

- `parse`: converts client strings into `LocalDate`.
- `print`: converts `LocalDate` into display strings.

`DateTimeFormatter` is immutable and thread-safe, making it safe to build per locale as shown. If using a fixed, locale-independent pattern, a single shared `static final` formatter can be reused.

In the error message, the pattern displays `dd/MM/yyyy` for user readability, while the technical pattern uses `uuuu`. The two do not conflict: `uuuu` is ideal for parsing/formatting calendar years in `DateTimeFormatter`.

### Formatters Do Not Replace Business Validation

A formatter only confirms a string can become a valid date type. For instance, `31/02/2026` is not a real date so parsing fails. Yet `20/05/2026` may parse cleanly and still fail business rules if that date has already passed or the hotel does not allow check-ins then.

Separate responsibilities as:

```text
Request string
  → Formatter: parse into LocalDate
  → Validator: check date against business rules
  → Transition: proceed only when error-free
```

## 9. `Converter` for Custom Date/Time Types or Value Objects

`Converter<S, T>` fits object-to-object conversions that do not need `Locale`. For example, an app defines a `BusinessDate` value object:

```java
import java.time.LocalDate;
import java.util.Objects;

public record BusinessDate(LocalDate value) {
    public BusinessDate {
        Objects.requireNonNull(value);
    }
}
```

Converter:

```java
import java.time.LocalDate;
import org.springframework.core.convert.converter.Converter;

public class StringToBusinessDateConverter
        implements Converter<String, BusinessDate> {

    @Override
    public BusinessDate convert(String source) {
        return new BusinessDate(LocalDate.parse(source));
    }
}
```

Registering in the formatter/conversion service:

```java
import org.springframework.format.FormatterRegistry;

void registerConverters(FormatterRegistry registry) {
    registry.addConverter(new StringToBusinessDateConverter());
}
```

This example expects ISO `yyyy-MM-dd` strings. If input depends on locale or needs to be rendered back into a UI, use `Formatter<BusinessDate>` instead of a one-way converter alone.

### Limit Ambiguous Converters

Avoid writing generic catch-all converters like:

```text
String → Date
```

that try to guess whether a string is `dd/MM/yyyy`, `MM/dd/yyyy`, or ISO from its content. The string `03/04/2026` could mean March 4 or April 3. Specify the format on the field or API contract; never guess.

## 10. Time Zones: Converting Local Time to an Instant

Suppose a user schedules a meeting:

```text
Date: 20/05/2026
Time: 09:30
Location: Paris
```

The form model can hold:

```java
LocalDate date;
LocalTime time;
String zoneId;
```

When an actual instant is needed:

```java
LocalDateTime localDateTime =
        LocalDateTime.of(date, time);

ZoneId zone = ZoneId.of(zoneId);
ZonedDateTime zonedDateTime =
        localDateTime.atZone(zone);

Instant scheduledInstant =
        zonedDateTime.toInstant();
```

`scheduledInstant` is a point on the timeline. `zoneId` should be saved separately if the application still needs to display the appointment in its original region or explain its local wall-clock time.

### Never Use `ZoneId.systemDefault()` as a Business Rule

The server might run in a UTC container, a developer's machine in another time zone, and a customer might book in a third location. `ZoneId.systemDefault()` reflects the host machine's configuration, not necessarily the user's or venue's time zone.

Obtain the zone from:

- Saved venue/branch configuration.
- Valid user time zone preference.
- Event or work schedule business rules.

Never trust an arbitrary time zone string without validating it:

```java
ZoneId zone;
try {
    zone = ZoneId.of(requestedZoneId);
} catch (DateTimeException ex) {
    throw new InvalidTimeZoneException(requestedZoneId);
}
```

`InvalidTimeZoneException` is an illustrative application-defined exception. You can also restrict input to an allowlist of supported regions rather than accepting every ID in the tz database.

## 11. DST: Local Times Can Be Non-Existent or Repeated

Some regions shift clocks seasonally. During the spring transition, a local time range is skipped. During the fall transition, a local time range occurs twice.

For example, in `Europe/Paris`:

- A local time falling inside the forward jump **does not exist**.
- A local time falling inside the backward jump corresponds to **two different offsets**.

That is why `LocalDateTime` plus `ZoneId` is occasionally insufficient to pinpoint a unique `Instant` without an explicit DST policy.

### 11.1. Checking Valid Offsets

```java
LocalDateTime local =
        LocalDateTime.of(2026, 10, 25, 2, 30);
ZoneId zone = ZoneId.of("Europe/Paris");

List<ZoneOffset> offsets =
        zone.getRules().getValidOffsets(local);
```

Outcomes:

- `offsets.isEmpty()`: local time falls in a non-existent range (DST gap).
- `offsets.size() == 1`: exactly one valid offset exists.
- `offsets.size() == 2`: local time is repeated (DST overlap), creating two interpretations.

For overlaps, an app can ask the user whether they mean the first or second occurrence, or apply an explicit, documented policy. Never silently pick one offset for critical moments like flights, medical appointments, or financial transactions.

### 11.2. `atZone()` Can Adjust Automatically

`localDateTime.atZone(zoneId)` applies `ZoneRules`. For times in a gap, Java shifts forward by the gap duration; for overlaps, it picks a default offset policy. If business rules require rejecting non-existent times or letting users pick an offset, inspect `getValidOffsets(...)` before calling `atZone(...)`.

### 11.3. A Conversion Function with an Explicit Policy

```java
public Instant toInstantStrict(LocalDateTime local, ZoneId zone) {
    List<ZoneOffset> offsets = zone.getRules().getValidOffsets(local);

    if (offsets.isEmpty()) {
        throw new IllegalArgumentException(
                "Local time does not exist due to Daylight Saving Time transition");
    }

    if (offsets.size() > 1) {
        throw new IllegalArgumentException(
                "Local time is ambiguous; an explicit offset is required");
    }

    return local.toInstant(offsets.get(0));
}
```

This method chooses to **reject overlaps**, forcing the caller to handle ambiguity explicitly. If the application permits overlaps, capture a user-chosen `ZoneOffset` and verify that it belongs to `offsets`.

## 12. Compatibility with Legacy Data Types

Many older Spring apps use `java.util.Date`, `Calendar`, `java.sql.Date`, or `java.sql.Timestamp`. Understand what each represents before migrating to `java.time`.

| Legacy type | Approximate meaning | Modern type to consider |
| --- | --- | --- |
| `java.util.Date` | An epoch-millisecond instant | `Instant` |
| `java.sql.Date` | SQL calendar date, not a regular timestamp | `LocalDate` |
| `java.sql.Time` | SQL time of day | `LocalTime` |
| `java.sql.Timestamp` | SQL timestamp, with nanosecond precision in API | `LocalDateTime` or `Instant`, depending on schema/semantics |
| `Calendar` | Date/time combined with time zone/calendar state | `ZonedDateTime`, or separate instant and zone |

### 12.1. Converting Between `java.util.Date` and `Instant`

```java
Date legacyDate = new Date();
Instant instant = legacyDate.toInstant();

Date backToDate = Date.from(instant);
```

`Date` is fundamentally a timestamp and carries no time zone. Printing a `Date` with `toString()` uses the environment's default time zone, so the exact same object can display differently on two machines.

### 12.2. Converting SQL Date/Time Types

```java
java.sql.Date sqlDate = java.sql.Date.valueOf(
        LocalDate.of(2026, 5, 20));
LocalDate localDate = sqlDate.toLocalDate();

java.sql.Time sqlTime = java.sql.Time.valueOf(
        LocalTime.of(9, 30));
LocalTime localTime = sqlTime.toLocalTime();
```

For `java.sql.Timestamp`, you can call `toInstant()` when the column and driver represent an absolute instant. If an older schema used a timezone-less timestamp column to store local wall-clock time, determine the intended time zone before converting; never blindly assume UTC.

### 12.3. Do Not Convert Every `Date` into `LocalDate`

If a legacy `Date` represents an order creation instant, converting it to `LocalDate` discards hours/minutes/seconds and instant semantics. Conversely, if a SQL `DATE` column represents a birth date, converting it to `Instant` fabricates a time zone that does not exist in the domain.

Classify data by business meaning, not merely by its current Java type.

## 13. Persisting Dates and Times in the Database

Java types, database column types, and time zones must align.

| Meaning | Java type | SQL type to consider | Notes |
| --- | --- | --- | --- |
| Calendar date | `LocalDate` | `DATE` | Independent of time zone |
| Time of day | `LocalTime` | `TIME` | Not an absolute instant |
| Local date/time | `LocalDateTime` | `TIMESTAMP` without time zone | Requires known reference zone to interpret |
| Absolute instant | `Instant` | UTC timestamp or DB instant type | Verify driver/dialect mapping |
| Date/time with offset | `OffsetDateTime` | Timezone-aware timestamp per DB | Many DBs normalize to an instant and drop the original offset |
| Zoned date/time | `ZonedDateTime` | Store instant + zone ID or custom schema | Never assume DBs preserve the full `ZoneId` |

In PostgreSQL, for instance, `timestamp with time zone` stores a normalized instant rather than keeping the original region name like `Europe/Paris`. If the application needs to know which region the user chose for re-display or future scheduling, store `ZoneId` separately.

### Practical Rules

- Store `Instant`/UTC for events that have already occurred.
- Store `LocalDate` for calendar dates.
- Store `LocalTime` for opening hours or fixed daily wall-clock times.
- For future appointments at specific venues, store local date/time plus `ZoneId`, and compute specific instants using your DST policy.
- Avoid faking calendar dates with timestamps without a valid reason.
- Verify the actual mapping of your JPA provider, JDBC driver, and database dialect; never infer behavior purely from SQL type names.

### Future Schedules and Time Zone Rule Changes

Time zone rules can be updated by governments. If an application stores a recurring rule like “09:00 local time every Monday,” storing only an `Instant` cannot reconstruct the original intent after a region changes its rules.

In that case, store:

```text
localDateTime / recurring local rule
zoneId
offset-selection policy on DST overlap
```

Once a specific occurrence has been confirmed, you can also store the computed `Instant` to record the exact moment the system committed to.

## 14. Integrating into a `view-state`: Scheduling Example

Example flow with date/time entry, review, and confirmation screens:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <evaluate expression="appointmentFactory.newDraft()"
                  result="flowScope.appointment" />
    </on-start>

    <view-state id="enterAppointment"
                view="appointment/edit"
                model="appointment">
        <binder>
            <binding property="date" required="true" />
            <binding property="time" required="true" />
            <binding property="zoneId" required="true" />
        </binder>
        <transition on="review" to="reviewAppointment" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="reviewAppointment"
                view="appointment/review">
        <transition on="edit" to="enterAppointment" bind="false" />
        <transition on="confirm" to="saveAppointment" bind="false" />
    </view-state>

    <action-state id="saveAppointment">
        <evaluate expression="appointmentFlowAction.schedule(appointment)" />
        <transition on="saved" to="completed" />
        <transition on="invalidTime" to="enterAppointment" />
        <transition on="slotUnavailable" to="slotUnavailable" />
    </action-state>

    <view-state id="slotUnavailable"
                view="appointment/unavailable">
        <transition on="chooseAgain" to="enterAppointment" bind="false" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

This is an illustrative flow. `appointmentFactory`, `appointmentService`, models, views, and validators must be implemented by the application. If users choose a time zone, the view must present valid zones and the model must validate the ID. If a time is repeated due to DST, the confirmation step or service must request an explicit offset per policy.

### Illustrative Model

```java
import java.io.Serializable;
import java.time.LocalDate;
import java.time.LocalTime;

import org.springframework.format.annotation.DateTimeFormat;

public class AppointmentDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
    private LocalDate date;

    @DateTimeFormat(iso = DateTimeFormat.ISO.TIME)
    private LocalTime time;

    private String zoneId;

    // Getters/setters
}
```

Service validation and conversion:

```java
@Transactional
public AppointmentReceipt schedule(AppointmentDraft draft) {
    ZoneId zone = ZoneId.of(draft.getZoneId());
    LocalDateTime local = LocalDateTime.of(
            draft.getDate(), draft.getTime());

    List<ZoneOffset> offsets =
            zone.getRules().getValidOffsets(local);

    if (offsets.isEmpty()) {
        throw new InvalidAppointmentTimeException();
    }
    if (offsets.size() > 1) {
        throw new AmbiguousAppointmentTimeException();
    }

    Instant instant = local.toInstant(offsets.get(0));
    // Verify permissions, slot, schedule state, and write within transaction.
    return repository.createAppointment(local, zone, instant);
}
```

`AppointmentReceipt`, repository, and exceptions are illustrative components. The example intentionally rejects overlapping hours to avoid silently picking a moment the user did not intend. If users are allowed to pick an offset, bind that selection too and verify it is contained in `offsets`.

`appointmentFlowAction` is a flow-side adapter calling the service and returning string outcomes to Web Flow:

```java
public String schedule(AppointmentDraft draft) {
    try {
        appointmentService.schedule(draft);
        return "saved";
    } catch (InvalidAppointmentTimeException ex) {
        return "invalidTime";
    } catch (AmbiguousAppointmentTimeException ex) {
        return "invalidTime";
    } catch (SlotUnavailableException ex) {
        return "slotUnavailable";
    }
}
```

The adapter catches expected business errors after the transactional service call rolls back. Infrastructure failures or unexpected exceptions must follow normal exception handling; never convert them into `saved`.

**Format validation does not replace schedule checks:** strings may parse cleanly into `LocalDate` and `LocalTime` while the slot is already booked or the local time does not exist in that time zone. The service must verify those conditions right before persisting.

## 15. Conversion Error Messages in Spring Web Flow

When conversion fails, Web Flow creates a binding error such as `typeMismatch` and can resolve localized text from a message bundle by property.

For example, suppose a `Booking` model has a `checkinDate` field. If the user enters `abc`, the message key can be:

```properties
booking.checkinDate.typeMismatch=Check-in date format is invalid
```

Additional keys can be defined:

```properties
booking.arrivalTime.typeMismatch=Check-in time must follow HH:mm format
booking.localArrival.typeMismatch=Date/time must follow yyyy-MM-dd'T'HH:mm format
booking.zoneId.typeMismatch=Invalid time zone
```

Distinguish the two error groups:

| Group | Example | Source |
| --- | --- | --- |
| Binding/conversion error | `20/99/2026`, `abc`, string with offset in a plain `LocalDateTime` field | Converter/Formatter or conversion service |
| Validation/business error | Check-in date in the past, check-out before check-in, time in a DST gap | Validator or business service |

When a conversion error occurs, the model property may not have received a new value. Do not assume model validation can inspect an unparsed string; let the binding error display properly instead.

## 16. Testing Dates, Times, and Time Zones

A formatter may pass on a developer's machine and fail in deployment due to differing locales, default time zones, or JDK versions. Test with fixed inputs and explicitly specified time zones.

| Scenario | Input | Expectation |
| --- | --- | --- |
| Valid ISO date | `2026-05-20` | Parses into exact `LocalDate` |
| Valid leap day | `2024-02-29` | Parses as leap day |
| Non-existent date | `2026-02-29` | Conversion error |
| Valid text pattern | `20/05/2026` with `dd/MM/uuuu` | Parses as May 20 |
| Confused month/minute | Pattern using `mm` for month | Test catches malformed output |
| HTML time | `09:30` | Parses to `LocalTime` |
| HTML datetime-local | `2026-05-20T09:30` | Parses to `LocalDateTime` without adding a zone |
| ISO offset | `2026-05-20T09:30:00+07:00` | Parses to `OffsetDateTime` |
| UTC instant | `2026-05-20T02:30:00Z` | Parses to `Instant` |
| Non-existent zone | `Mars/Olympus` | `ZoneId.of` fails |
| DST gap | Local time missing in target zone | Rejects or applies defined policy |
| DST overlap | Local time with two valid offsets | Prompts selection or applies explicit policy |
| Different locales | `vi-VN`, `en-US` | Text formatter reflects designed rules |
| Server TZ differs from user | UTC server, form zone Paris | Output still follows business zone |
| Different JDK versions | Identical ISO input | Parse/print keeps stable format |
| Legacy timestamp | `java.util.Date` | Converts to `Instant` preserving the exact moment |
| SQL date | `java.sql.Date` | Converts to `LocalDate` without fabricating a time zone |

### 16.1. Formatter Unit Test

```java
class LocalDateDmyFormatterTest {

    private final LocalDateDmyFormatter formatter =
            new LocalDateDmyFormatter();

    @Test
    void parsesAndPrintsVietnameseDate() throws ParseException {
        Locale locale = Locale.forLanguageTag("vi-VN");

        LocalDate value = formatter.parse("20/05/2026", locale);

        assertEquals(LocalDate.of(2026, 5, 20), value);
        assertEquals("20/05/2026", formatter.print(value, locale));
    }
}
```

Example uses JUnit 5. Add tests for empty strings, non-existent dates, other locales, and your application's actual patterns.

### 16.2. Testing the Conversion Service

After registering formatters, verify both directions:

```java
assertTrue(conversionService.canConvert(String.class, LocalDate.class));

LocalDate date = conversionService.convert(
        "20/05/2026", LocalDate.class);

assertEquals(LocalDate.of(2026, 5, 20), date);
```

When using annotation-driven formatters, test through the binder/model binding to confirm annotations are applied. A test calling `LocalDate.parse(...)` directly does not prove Web Flow is using the right `ConversionService`.

### 16.3. Flow Integration Tests

With Web Flow tests or Spring MVC integration tests:

1. Launch the flow and enter `enterAppointment`.
2. Submit `date=2026-05-20`, `time=09:30`, `zoneId=Asia/Ho_Chi_Minh`.
3. Assert the model receives proper `LocalDate`, `LocalTime`, and zone string values.
4. Submit a malformed date; assert the view remains active and contains a `typeMismatch` message.
5. Submit a well-formed date violating business rules; assert the validator emits an error distinct from conversion errors.
6. Assert the service produces the expected `Instant` for the chosen time zone.
7. Run DST gap/overlap tests against a DST-observing zone.

Do not merely assert HTTP 200 status; verify bound model values and computed instants in the service layer.

## 17. Common Pitfalls and How to Fix Them

### 17.1. MVC Parses Fine, but Web Flow Reports `typeMismatch`

**Cause:** the two subsystems use different `ConversionService` instances; the formatter was only registered in MVC.

**Fix:** bridge the formatter into the service passed to `flow-builder-services`, ideally sharing the same `FormattingConversionService` as shown in the configuration example.

### 17.2. Month and Day Swapped in Dates

**Cause:** client sends `MM/dd/yyyy` while formatter parses `dd/MM/yyyy`, or vice versa.

**Fix:** use ISO for controls/APIs; if using text inputs, define an explicit pattern and never guess from the input string.

### 17.3. Date Shifted by One Day on Save/Load

**Cause:** using a timestamp/`Date` for data that represents a `LocalDate`, then converting time zones on render.

**Fix:** use `LocalDate` and a `DATE` column for calendar dates; convert to an instant only when business semantics require a specific moment in time.

### 17.4. Times Shifted When Server Runs in UTC

**Cause:** treating `LocalDateTime` as UTC or using `ZoneId.systemDefault()` when the schedule belongs to another location's time zone.

**Fix:** pass/store the business `ZoneId`; convert to `Instant` intentionally.

### 17.5. `datetime-local` Fails to Parse into `OffsetDateTime`

**Cause:** the browser submits `2026-05-20T09:30` without an offset, while the field expects an offset.

**Fix:** bind into `LocalDateTime`, then combine with the resolved zone; or change the form contract to send an explicit offset if `OffsetDateTime` is genuinely needed.

### 17.6. DST Causes Times to Jump or Pick the Wrong Occurrence

**Cause:** converting `LocalDateTime` to `ZonedDateTime` without checking for gaps/overlaps.

**Fix:** inspect `ZoneRules.getValidOffsets(...)`, define gap/overlap policies, and prompt users to disambiguate when necessary.

### 17.7. Using `YYYY` Breaks Dates Near Year Boundaries

**Cause:** `YYYY` is the week-based year, not the calendar year.

**Fix:** use `uuuu` or `yyyy` as appropriate, and test dates around New Year's Eve/Day.

### 17.8. Non-Thread-Safe Formatter

**Cause:** holding a mutable `SimpleDateFormat` in a singleton field without synchronization.

**Fix:** prefer immutable `DateTimeFormatter`; if legacy APIs are unavoidable, create formatters per request or ensure thread safety.

### 17.9. Conversion Succeeds, but Business Data Is Invalid

**Cause:** valid syntax parsed cleanly, but failed to check past dates, booked slots, or hours outside working hours.

**Fix:** separate conversion from validation; verify policies and current state in the service before committing.

## 18. Hands-On Exercise

You are building a consultation scheduling flow:

```text
enterAppointment → reviewAppointment → saveAppointment → completed
```

The form includes:

- `appointmentDate`: consultation date.
- `appointmentTime`: consultation time.
- `zoneId`: branch time zone.
- `customerName`: customer name.

**Requirements:**

1. Use `LocalDate` for date, `LocalTime` for time, and `ZoneId` for branch.
2. Use HTML `date` and `time` controls with ISO strings.
3. Configure `ConversionService` so Web Flow and Spring MVC share formatters.
4. Add a validator checking that the date is not in the past and the time falls within operating hours.
5. In the confirmation service, combine date/time with the time zone and check for DST gaps/overlaps.
6. Persist an `Instant` for the confirmed appointment while keeping `zoneId` for branch-local display.
7. Test leap days, invalid formats, invalid time zones, DST gaps/overlaps, and a server running in UTC.

**Self-check questions:**

- Why is `LocalDateTime` insufficient to identify an absolute instant?
- Why does `datetime-local` not supply a time zone automatically?
- When should you use `Instant` instead of `LocalDateTime`?
- Why might a formatter registered for Spring MVC still go unused by Web Flow?
- Why does checking format not replace checking slot availability inside a transaction?

## 19. Takeaways

- Pick data types by **business semantics**: `LocalDate` for calendar dates, `LocalTime` for time of day, `LocalDateTime` for unzoned local time, `Instant` for absolute instants, `OffsetDateTime` for offsets, and `ZonedDateTime` for rule-governed time zones.
- Locale, pattern, and time zone are three distinct concepts.
- HTML `date`, `time`, and `datetime-local` send canonical strings; `datetime-local` carries no time zone.
- Spring Web Flow uses Spring type conversion/formatting for data binding; explicitly configure Web Flow's `ConversionService` instead of assuming it matches MVC.
- Use `@DateTimeFormat` or `Formatter` for date/time strings; use `Converter` for object-to-object conversions.
- ISO or fixed patterns keep data stable across locales and JDK versions.
- `LocalDateTime` plus `ZoneId` can encounter DST gaps/overlaps; define your policy before creating an `Instant`.
- For legacy data, convert based on the column's actual semantics: `java.util.Date` maps closely to `Instant`, `java.sql.Date` to `LocalDate`.
- Test binding, validation, time zones, transactions, and database mapping across layers; successful parsing never guarantees a valid schedule.

### References

- [Spring Web Flow 3.0.2 Reference Guide — Performing Type Conversion](https://docs.spring.io/spring-webflow/docs/3.0.2-SNAPSHOT/reference/#performing-type-conversion): conversion service, formatters, converters, and `flow-builder-services` configuration.
- [Spring Web Flow 3.0.2 Reference Guide — Binding to a Model](https://docs.spring.io/spring-webflow/docs/3.0.2-SNAPSHOT/reference/#binding-to-a-model): data binding and converting request parameters onto models.
- [Spring Framework Reference — Spring Field Formatting](https://docs.spring.io/spring-framework/reference/core/validation/format.html): `Converter`, `Formatter`, `@DateTimeFormat`, and `java.time` support.
- [Spring Framework Reference — Configuring a Global Date and Time Format](https://docs.spring.io/spring/reference/6.2/core/validation/format-configuring-formatting-globaldatetimeformat.html): `DateTimeFormatterRegistrar` and JSR-310 formatter registration.
- [Java API — `java.time.ZoneRules`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/zone/ZoneRules.html): checking valid offsets and DST rules.
- [Java API — `java.time.format.DateTimeFormatter`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/format/DateTimeFormatter.html): patterns, ISO formatters, and parse/print.
