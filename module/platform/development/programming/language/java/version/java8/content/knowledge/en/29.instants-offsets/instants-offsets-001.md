# Instant and Points on a Timeline in Java

**Topic:** Java 8 → Instants and offsets → Instant and points on a timeline.

**java.time.Instant** is the type that represents **a specific point in time on the timeline**. An Instant is well-suited for recording when an event occurred, record creation times, timestamps, expiration times, and milestones that must be compared independently of a user's geographic location.

Key point to remember: **Instant does not store a local time, a user's calendar date, a regional time zone (ZoneId), or an offset as its own properties**. It represents a position on a standard timeline. To display **year/month/day/time in Hanoi, Tokyo, or New York**, **combine Instant with a ZoneId or ZoneOffset** to convert it into the corresponding date-time type.

**Instant has been available since Java 8 and remains the modern API.** The standalone examples in this lesson run on **Java 17+**; auxiliary syntax such as **record** and **List.of(...)** is explicitly noted when used.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain that **Instant is a point on a timeline**, not a local date or local time.
2. Distinguish between **Instant**, **LocalDate**, **LocalDateTime**, **OffsetDateTime**, **ZonedDateTime**, and **Duration**.
3. Create an Instant using **now()**, **now(Clock)**, **parse(...)**, **ofEpochSecond(...)**, and **ofEpochMilli(...)**.
4. Understand the Java epoch, negative values before the epoch, and the two components **epoch-seconds/nanoseconds**.
5. Read, compare, add/subtract, truncate precision, and calculate the elapsed time between two Instants.
6. Convert the same Instant into date-times across multiple ZoneIds, and convert a valid local date-time back to an Instant.
7. Avoid confusing **seconds with milliseconds**, or confusing **nanosecond precision** with the resolution of the operating system clock or database timestamps.
8. Use **Clock.fixed(...)** to write repeatable tests, and model time intervals as **[startInclusive, endExclusive)**.
9. Understand why **adding 86,400 seconds** is not always equivalent to **advancing to the next calendar day in a time zone with DST**.
10. Choose the appropriate data type for APIs, storage, auditing, and business logic.

## 2. Instant Is a Point in Time, Not a Display Date-Time

Picture a shared timeline across systems:

~~~text
A timeline
───────────●──────────────────────────────────────────────►
           │
           └── Instant: 2026-01-01T23:30:00Z

Same point on the timeline:
UTC                  2026-01-01 23:30
Asia/Ho_Chi_Minh     2026-01-02 06:30 (+07:00)
America/New_York     2026-01-01 18:30 (-05:00, winter 2026)

Three ways to display it, one point in time.
~~~

**2026-01-01T23:30:00Z** is the ISO-8601 representation of an Instant. The letter **Z** denotes a **zero offset** in UTC representation. The letter Z here does not mean that Instant stores an extra ZoneId named "UTC"; an Instant value represents a point on the timeline.

For an event such as **a payment request completed**, the data that needs to be recorded is usually the **actual moment it occurred**. If you only store **LocalDateTime 2026-01-02T06:30** without zone/offset information, you **cannot** reliably determine a specific Instant.

### 2.1. java.time Types Used for Different Meanings

| Type | Data It Carries | Example Use Case |
|---|---|---|
| **Instant** | Point on the timeline | Logs, audit, createdAt, expiresAt |
| **LocalDate** | ISO calendar date, no time/zone | Date of birth, invoice date |
| **LocalTime** | Time of day, no date/zone | Opening hours |
| **LocalDateTime** | Local date and time, no zone | Appointment time when the zone is managed separately |
| **OffsetDateTime** | Date and time with a **UTC offset** | Exchanging date-time data with an offset |
| **ZonedDateTime** | Date and time with a **ZoneId and zone rules** | Appointments at a location with DST |
| **Duration** | Time span based on seconds and nanoseconds | 90-second timeout, difference between two Instants |
| **Period** | Calendar span in years/months/days | Extending by one calendar month |

**Do not use a more complex type when the business requirement only needs a simpler one.** For example, a **date of birth** does not have a single timestamp; choose LocalDate. Recording **when a request was received** requires a point on the timeline; choose Instant.

### 2.2. Instant Uses the UTC Timeline Model Without Carrying a Timezone

Saying **"Instant is a UTC timestamp"** is often helpful at the application level, but it is important to distinguish:

- **Instant is a value on the timeline**, which can be represented and serialized according to the UTC standard.
- **atZone(zone)** and **atOffset(offset)** are operations that **view the same Instant under a date-time coordinate system**.
- Instant **does not remember** whether it was created from New York, Hanoi, or another zone.
- Changing the ZoneId for display does not alter the underlying Instant.

**Do not extract the date from a UTC Instant string and use it as the user's local date.** Around day boundaries, the two values can differ.

## 3. The Epoch Reference: 1970-01-01T00:00:00Z

Java uses the **epoch** at:

~~~text
1970-01-01T00:00:00Z
       epoch-second = 0
~~~

An Instant can be described by:

1. **epochSecond** — signed whole seconds (**long**) from the epoch; negative values represent times before the epoch.
2. **nanoOfSecond** — the nanosecond fraction of the **current second**, an **int** in the range **0..999_999_999**.

**Instant.ofEpochSecond(1, 250_000_000)** is the point **1.25 seconds after the epoch**. It has nothing to do with January 1 in a user's time zone unless you choose a zone to convert to.

### 3.1. Common Factories

~~~java
Instant epoch = Instant.EPOCH;

Instant oneSecond =
        Instant.ofEpochSecond(1);

Instant oneAndQuarter =
        Instant.ofEpochSecond(1, 250_000_000);

Instant fromMillis =
        Instant.ofEpochMilli(1_250);

Instant parsed =
        Instant.parse("1970-01-01T00:00:01.250Z");
~~~

This is an **illustrative snippet** and requires importing **java.time.Instant**.

**oneAndQuarter**, **fromMillis**, and **parsed** represent the same point on the timeline. **Instant.EPOCH** has a fixed value equal to the epoch, not Instant.now().

**Distinguish units:** **ofEpochSecond(...)** takes **seconds**; **ofEpochMilli(...)** takes **milliseconds**. If an API sends an epoch number as a `long` without documenting the unit, it is very easy to misread the timestamp.

### 3.2. How Many Nanoseconds Are in One Second?

~~~text
1 second      = 1_000 milliseconds
1 second      = 1_000_000 microseconds
1 second      = 1_000_000_000 nanoseconds

250_000_000 ns = 250 ms = 0.25 s
~~~

**Instant stores the nano-of-second part, not just milliseconds.** However, this **does not guarantee that the clock used to create the Instant has nanosecond precision**. Actual clock resolution depends on the JDK, OS, hardware, and data source; when passed through a database/API, precision may be further limited.

### 3.3. The Two Components Form a Normalized Representation

~~~java
Instant a = Instant.ofEpochSecond(1, 250_000_000);
Instant b = Instant.ofEpochSecond(0, 1_250_000_000);

// a.equals(b) == true
// a.getEpochSecond() == 1
// a.getNano() == 250_000_000
~~~

This snippet illustrates the **ofEpochSecond(long, long)** overload: the **nanoAdjustment** parameter can exceed 1 billion or be negative; the factory normalizes it so that the stored nanosecond part stays within **0..999_999_999**.

**Do not** conclude that **getNano()** returns the total nanoseconds since the epoch. It only returns **the fractional part within a single second** of the Instant.

## 4. Complete Program: Epoch Seconds and Nanoseconds

Save as **InstantBasicsDemo.java**:

~~~java
import java.time.Instant;

public class InstantBasicsDemo {
    public static void main(String[] args) {
        Instant epoch = Instant.EPOCH;
        Instant instant =
                Instant.ofEpochSecond(1, 250_000_000);

        System.out.println("epoch=" + epoch);
        System.out.println("instant=" + instant);
        System.out.println("seconds=" + instant.getEpochSecond());
        System.out.println("nanos=" + instant.getNano());
        System.out.println("millis=" + instant.toEpochMilli());
        System.out.println("sameAsMillis="
                + instant.equals(Instant.ofEpochMilli(1250)));

        Instant adjusted =
                instant.plusSeconds(90).minusMillis(250);

        System.out.println("adjusted=" + adjusted);
    }
}
~~~

~~~bash
javac -encoding UTF-8 InstantBasicsDemo.java
java InstantBasicsDemo
~~~

**Stdout:**

~~~text
epoch=1970-01-01T00:00:00Z
instant=1970-01-01T00:00:01.250Z
seconds=1
nanos=250000000
millis=1250
sameAsMillis=true
adjusted=1970-01-01T00:01:31Z
~~~

**Explanation:**

- **getEpochSecond()** returns 1 because the Instant is 1.25 seconds after the epoch.
- **getNano()** returns 250 million nanoseconds because that is the 0.25-second fraction.
- **toEpochMilli()** returns 1,250 milliseconds.
- **equals(...)** checks the timeline value and confirms both ways produce the same Instant.
- **plusSeconds(90).minusMillis(250)** creates a new Instant at **91 seconds after the epoch**. It does not modify the original `instant` object.

## 5. Pre-Epoch Points and Negative Values

Instant is not limited to times after 1970. For example:

~~~java
Instant before = Instant.ofEpochSecond(-1);
// 1969-12-31T23:59:59Z
~~~

**Error-prone case:** a point **1 nanosecond before the epoch**:

~~~java
Instant justBefore =
        Instant.ofEpochSecond(-1, 999_999_999);

// toString(): 1969-12-31T23:59:59.999999999Z
// getEpochSecond(): -1
// getNano(): 999_999_999
// toEpochMilli(): -1
~~~

The fields above **do not contradict each other**. The normalized representation of a pre-epoch Instant uses a **negative epochSecond** and a **non-negative nanoOfSecond**.

### 5.1. Why Negative Epoch Milliseconds Require Care

If you manually convert a negative millisecond count into epochSecond/nano using Java integer division and remainder without accounting for rounding direction, you can construct an unnormalized pair or handle the point in time incorrectly. **Prefer Instant.ofEpochMilli(millis)**.

When converting back:

~~~java
long millis = instant.toEpochMilli();
~~~

This method can **lose sub-millisecond nanoseconds**; for a point just before the epoch, the result can be **-1** millisecond because the value is floored to a millisecond on the timeline. **Do not write a formula that only computes getEpochSecond()*1000** if the nanosecond part matters.

### 5.2. Standalone Example for Negative Timestamps

Save as **InstantNegativeEpochDemo.java**:

~~~java
import java.time.Instant;

public class InstantNegativeEpochDemo {
    public static void main(String[] args) {
        Instant before =
                Instant.ofEpochSecond(-1, 999_999_999);

        System.out.println("instant=" + before);
        System.out.println("seconds=" + before.getEpochSecond());
        System.out.println("nanos=" + before.getNano());
        System.out.println("millis=" + before.toEpochMilli());

        System.out.println("minusOneMilli="
                + Instant.ofEpochMilli(-1));
    }
}
~~~

~~~bash
javac -encoding UTF-8 InstantNegativeEpochDemo.java
java InstantNegativeEpochDemo
~~~

**Stdout:**

~~~text
instant=1969-12-31T23:59:59.999999999Z
seconds=-1
nanos=999999999
millis=-1
minusOneMilli=1969-12-31T23:59:59.999Z
~~~

**Distinguishing the two Instants:** the points **-1 nano** and **-1 milli** are not equal, even though **toEpochMilli()** for both is -1. Never use a millisecond-only timestamp to conclude that two Instants differing at the nanosecond level are the same point in time.

## 6. Getting the Current Instant with Clock

Common usage:

~~~java
Instant now = Instant.now();
~~~

**Instant.now()** reads the system time source. It returns a point on the timeline and **does not need to know the user's default timezone** to represent the value. Regardless of where the user is, the same Instant can be displayed differently when combined with a ZoneId.

**However**, the value of `now()` changes depending on when it is called. Do not use a fixed sample output for **Instant.now()**, and do not write unit tests that expect it to match a specific timestamp.

### 6.1. now(Clock): Injecting a Time Source for Testing

**Instant.now(Clock)** accepts a clock provided by the application; **Clock.fixed(...)** helps freeze time.

Save as **InstantClockDemo.java**:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;

public class InstantClockDemo {
    public static void main(String[] args) {
        Instant fixedTime =
                Instant.parse("2026-01-01T23:30:00Z");

        Clock clock = Clock.fixed(
                fixedTime,
                ZoneId.of("Asia/Ho_Chi_Minh")
        );

        System.out.println("instant=" + Instant.now(clock));
        System.out.println("zone=" + clock.getZone());
        System.out.println("again=" + Instant.now(clock));
    }
}
~~~

~~~bash
javac -encoding UTF-8 InstantClockDemo.java
java InstantClockDemo
~~~

**Stdout:**

~~~text
instant=2026-01-01T23:30:00Z
zone=Asia/Ho_Chi_Minh
again=2026-01-01T23:30:00Z
~~~

Key points:

- **Clock.fixed** always returns the same Instant.
- **Clock** holds a ZoneId for other date-time conversions, but **Instant.now(clock) still returns an Instant**, without embedding a regional zone in the resulting object.
- Clock.fixed is very useful when testing **createdAt**, **expiresAt**, and expiration conditions.
- **LocalDate.now(clock)** uses the clock's zone to determine the **local date**; that is a different calculation from **Instant.now(clock)**.

### 6.2. Designing Testable Services

A service that generates timestamps should generally accept a Clock via its constructor:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public class EventTimeService {
    private final Clock clock;

    public EventTimeService(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public Instant createdAt() {
        return Instant.now(clock);
    }
}
~~~

This is a **standalone compilable class**, but it has no **main(...)** method and therefore cannot be run directly with **java EventTimeService**. In production, you can pass **Clock.systemUTC()**; in tests, pass **Clock.fixed(...)**. Do not let unit tests depend on the clock of the machine running the tests.

**Do not use Clock.fixed to simulate a real-time changing system**, unless that is specifically the test objective. When a controlled advancing clock is needed, you can create an appropriate test clock abstraction.

## 7. Immutability, Thread Safety, and Value-Based Comparison

**Instant is immutable and value-based**:

~~~java
Instant original = Instant.parse("2026-01-01T00:00:00Z");

Instant next = original.plusSeconds(60);

// original is still 2026-01-01T00:00:00Z
// next is 2026-01-01T00:01:00Z
~~~

Calling **plusSeconds()** does not mutate the old Instant; it returns a new Instant. To update a **variable**, you must reassign it:

~~~java
deadline = deadline.plusSeconds(60);
~~~

**Do not use == to compare two Instants on the timeline**, and do not use an Instant instance as a monitor lock with **synchronized(instant)**. Use:

- **a.equals(b)**: same point on the timeline.
- **a.isBefore(b)**: `a` comes before `b`.
- **a.isAfter(b)**: `a` comes after `b`.
- **a.compareTo(b)**: negative, 0, or positive according to timeline order.

Instant's **compareTo** is consistent with **equals**. There is no need to manually compare epoch-seconds and nanoseconds separately to write a comparator for Instant.

### 7.1. Distinguishing Ordering and Precision

Two Instants can differ by only **one nanosecond**, yet if passed through an API that only stores milliseconds, the two values can collide after conversion. When an application requires **strict event ordering**, relying solely on equal-valued timestamps is not proof of occurrence order in a distributed system; you may need a **sequence number**, log offset, or logical clock depending on the problem.

**Instant is a solid model for points in time**, but it does not by itself provide a perfect global clock across multiple machines or causal ordering of all events.

## 8. Parsing and Serializing Timestamps

**Instant.parse(text)** uses the ISO_INSTANT formatter. ISO timestamps that specify a valid offset can be resolved to the same Instant.

~~~java
Instant a = Instant.parse("2026-01-01T23:30:00Z");
Instant b = Instant.parse("2026-01-02T06:30:00+07:00");

// a.equals(b) == true
~~~

Both representations point to the same instant in time. **Instant.toString()** formats as ISO UTC with the letter **Z**, and fractional seconds are formatted according to the precision required to represent the value; **it does not necessarily always have exactly three millisecond digits**.

### 8.1. Parsing Does Not Guess a Timezone for a Date-Time Without an Offset

~~~java
// Insufficient information to parse directly into an Instant:
Instant.parse("2026-01-02T06:30:00");
~~~

The data only has a local date and time; lacking an offset/zone, it cannot uniquely identify an Instant. **Instant.parse(...)** will throw a **DateTimeParseException** in this case.

**Correct approach:** if the input contains a local date-time and a specified ZoneId, first parse it as a LocalDateTime, then combine it with the zone:

~~~java
LocalDateTime local =
        LocalDateTime.parse("2026-01-02T06:30:00");

Instant event =
        local.atZone(
                ZoneId.of("Asia/Ho_Chi_Minh"))
                .toInstant();
~~~

This is an **illustrative snippet** and requires importing **LocalDateTime, ZoneId, Instant**. **atZone(...)** must resolve cases where a local time does not exist or repeats due to DST; its default behavior follows specific rules. For sensitive business logic, verify the policy for handling gaps/overlaps rather than assuming every local time maps 1-to-1 to an Instant.

### 8.2. Formatting Output Consistently Across Systems

At a REST/JSON boundary, if a field represents a timestamp, for example in JSON:

~~~json
{
  "createdAt": "2026-01-01T23:30:00Z",
  "expiresAt": "2026-01-02T00:00:00Z"
}
~~~

Distinguish between a **date-only field** and a **timestamp field** in the schema. JSON/ORM libraries must be configured to preserve the proper semantics and precision of Instant; do not assume every serializer automatically retains all 9 nanosecond digits.

**Do not send a LocalDate as an Instant at UTC midnight** just to make data types uniform. That can cause date shifts for users in negative-offset regions.

## 9. Converting Instant to a ZoneId or ZoneOffset

Common methods:

~~~java
ZonedDateTime byZone = instant.atZone(
        ZoneId.of("Asia/Ho_Chi_Minh"));

OffsetDateTime byOffset = instant.atOffset(
        ZoneOffset.ofHours(7));
~~~

This is an **illustrative snippet**, assuming `instant` is an already created Instant, and importing **ZonedDateTime**, **OffsetDateTime**, **ZoneId**, **ZoneOffset**.

**Differences:**

- **ZoneOffset** is an offset from UTC, such as **+07:00**, without carrying regional history or rules.
- **ZoneId** such as **America/New_York** or **Asia/Ho_Chi_Minh** can be associated by the JDK with **time-zone rules** and DST history.
- **Instant.atZone(zone)** creates a **ZonedDateTime** representing the same Instant in the regional zone.
- **Instant.atOffset(offset)** creates an **OffsetDateTime** with the same Instant at the chosen offset.
- **Changing the zone does not shift the event to a new point in time**; it only changes the local date/time representation.

### 9.1. Complete Program: Same Instant, Two Calendar Dates

Save as **InstantZoneDemo.java**:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;

public class InstantZoneDemo {
    public static void main(String[] args) {
        Instant event =
                Instant.parse("2026-01-01T23:30:00Z");

        LocalDate utcDate =
                event.atZone(ZoneOffset.UTC).toLocalDate();

        LocalDate vietnamDate =
                event.atZone(
                        ZoneId.of("Asia/Ho_Chi_Minh"))
                        .toLocalDate();

        System.out.println("utcDate=" + utcDate);
        System.out.println("vietnamDate=" + vietnamDate);

        System.out.println("vietnamTime="
                + event.atZone(
                        ZoneId.of("Asia/Ho_Chi_Minh")));

        Instant vietnamStart =
                LocalDate.of(2026, 1, 2)
                        .atStartOfDay(
                                ZoneId.of("Asia/Ho_Chi_Minh"))
                        .toInstant();

        System.out.println("vietnamStart=" + vietnamStart);
    }
}
~~~

~~~bash
javac -encoding UTF-8 InstantZoneDemo.java
java InstantZoneDemo
~~~

**Stdout:**

~~~text
utcDate=2026-01-01
vietnamDate=2026-01-02
vietnamTime=2026-01-02T06:30+07:00[Asia/Ho_Chi_Minh]
vietnamStart=2026-01-01T17:00:00Z
~~~

**Explanation:**

- The event has the same Instant, yet the **date in UTC** is Jan 1 while the **date in Vietnam** is Jan 2.
- The start of Jan 2 in Vietnam under the regional rules at the example time corresponds to **17:00Z on Jan 1**.
- **Instant** answers "when did the event occur"; **LocalDate** answers "what date was the event in a given region".
- ZoneId should be determined from business rules, user settings, or configuration. **Do not implicitly use the server's default timezone** when business logic requires the user's time zone.

### 9.2. Do Not Create an Instant from a LocalDate Alone

~~~java
LocalDate due = LocalDate.of(2026, 1, 2);

// WRONG: LocalDate does not have a standalone toInstant() method.
// Instant x = due.toInstant();
~~~

To interpret "expires at the start of the day", you must choose a zone and a time boundary:

~~~java
Instant boundary = due.atStartOfDay(
        ZoneId.of("Asia/Ho_Chi_Minh"))
        .toInstant();
~~~

**atStartOfDay(zone)** returns the valid start of the day according to regional rules; in some places it may not be exactly **00:00** due to an offset transition. You should not blindly attach **00:00Z** to every calendar date.

## 10. Adding and Subtracting on the Timeline: Duration and Supported Units

**Instant.plusSeconds(...)**, **plusMillis(...)**, **plusNanos(...)**, **minusSeconds(...)**, and **plus(Duration)** create a new point in time.

~~~java
Instant start = Instant.parse("2026-01-01T10:00:00Z");

Instant timeout = start.plusSeconds(90);
Instant plusHalf = timeout.plusMillis(500);
~~~

**Duration** represents a length of time based on seconds and nanoseconds, well-suited for two Instants:

~~~java
Duration elapsed = Duration.between(start, plusHalf);

// elapsed == PT1M30.5S
// elapsed.toMillis() == 90500
~~~

This is an **illustrative snippet** and requires importing **Instant** and **Duration**.

### 10.1. Instant Does Not Support Calendar Month Addition

**Instant** does not know how long a month is in an arbitrary time zone. Therefore, attempting:

~~~java
instant.plus(1, ChronoUnit.MONTHS);
~~~

will throw an **UnsupportedTemporalTypeException**. This is an **illustrative snippet**, requiring `instant` and importing **ChronoUnit**.

If you want "one calendar month later, at the same local time in a zone", you need to:

1. Convert the Instant to a **ZonedDateTime** in the business zone.
2. Perform the month addition on the zoned date-time.
3. Convert the result back to an Instant.

Example:

~~~java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant nextMonthAtLocalTime =
        instant.atZone(zone)
                .plusMonths(1)
                .toInstant();
~~~

**Do not replace a calendar month with 30 * 24 * 60 * 60 seconds** unless the business requirement explicitly specifies "a fixed 30 days, 24 hours per day".

### 10.2. Instant.plus(1, DAYS) Is 86,400 Seconds

For **Instant**, **ChronoUnit.DAYS** is a fixed duration unit of **86,400 seconds**, not the rule "advance to the next local day" in a region with DST.

~~~java
Instant later = instant.plus(1, ChronoUnit.DAYS);
~~~

**later** is the point **86,400 seconds** further along the timeline. When computing the boundary of **tomorrow in regional time**, use **LocalDate.plusDays(1).atStartOfDay(zone).toInstant()** or calendar arithmetic on ZonedDateTime designed for the requirement.

## 11. DST: A Calendar Day Can Be 23 or 25 Hours Long

In zones that observe daylight saving time (DST), two consecutive starts of day can be 23 or 25 actual hours apart.

For example, **America/New_York** in 2024:

- From the start of **2024-03-10** to the start of **2024-03-11**: **23 actual hours**.
- From the start of **2024-11-03** to the start of **2024-11-04**: **25 actual hours**.

Even so, both pairs are **two consecutive calendar days**. The difference comes from the zone rules applied to local time.

Save as **InstantDstDemo.java**:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.temporal.ChronoUnit;

public class InstantDstDemo {
    public static void main(String[] args) {
        ZoneId newYork = ZoneId.of("America/New_York");

        LocalDate date = LocalDate.of(2024, 3, 10);

        Instant start = date
                .atStartOfDay(newYork)
                .toInstant();

        Instant tomorrowStart = date.plusDays(1)
                .atStartOfDay(newYork)
                .toInstant();

        Instant afterFixedDay =
                start.plus(1, ChronoUnit.DAYS);

        System.out.println("start=" + start);
        System.out.println("nextStart=" + tomorrowStart);
        System.out.println("hours="
                + Duration.between(start, tomorrowStart)
                        .toHours());

        System.out.println("fixedDayAtZone="
                + afterFixedDay.atZone(newYork));
    }
}
~~~

~~~bash
javac -encoding UTF-8 InstantDstDemo.java
java InstantDstDemo
~~~

**Stdout:**

~~~text
start=2024-03-10T05:00:00Z
nextStart=2024-03-11T04:00:00Z
hours=23
fixedDayAtZone=2024-03-11T01:00-04:00[America/New_York]
~~~

**Explanation:** **start.plus(1, DAYS)** adds exactly **24 hours**, so in New York it lands at **01:00 on the next day**, not 00:00. If the requirement is **"the start of the next day"**, computing the calendar date with LocalDate and **atStartOfDay(zone)** accurately expresses the requirement.

**Note:** A region's offsets can change over history and due to policy; do not hard-code DST hours for all years and all locations. This example describes the specific historical rule for 2024.

## 12. Difference Between and Comparison of Two Instants

**Duration.between(start, end)** returns the length of time between two points on the timeline:

~~~java
Instant start =
        Instant.parse("2026-01-01T10:00:00Z");

Instant end =
        Instant.parse("2026-01-01T10:01:30.500Z");

Duration elapsed = Duration.between(start, end);

// elapsed == PT1M30.5S
// elapsed.toMillis() == 90500
~~~

This snippet requires importing **Instant** and **Duration**.

### 12.1. Before, After, and Equal

~~~java
boolean before = start.isBefore(end); // true
boolean after = start.isAfter(end);   // false
boolean same = start.equals(end);     // false
int order = start.compareTo(end);     // negative
~~~

For **compareTo**, only check the sign; do not assume the result is always -1 or 1.

### 12.2. Complete Example: Duration and Ordering

Save as **InstantTimelineDemo.java**:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;

public class InstantTimelineDemo {
    public static void main(String[] args) {
        Instant start =
                Instant.parse("2026-01-01T10:00:00Z");

        Instant end =
                Instant.parse("2026-01-01T10:01:30.500Z");

        Duration elapsed = Duration.between(start, end);

        System.out.println("before=" + start.isBefore(end));
        System.out.println("duration=" + elapsed);
        System.out.println("millis=" + elapsed.toMillis());

        Instant precise =
                Instant.parse(
                        "2026-03-01T10:15:30.123456789Z");

        System.out.println("precise=" + precise);
        System.out.println("truncated="
                + precise.truncatedTo(ChronoUnit.MILLIS));

        System.out.println("samePoint="
                + Instant.parse(
                        "2026-01-02T06:30:00+07:00")
                        .equals(Instant.parse(
                                "2026-01-01T23:30:00Z")));
    }
}
~~~

~~~bash
javac -encoding UTF-8 InstantTimelineDemo.java
java InstantTimelineDemo
~~~

**Stdout:**

~~~text
before=true
duration=PT1M30.5S
millis=90500
precise=2026-03-01T10:15:30.123456789Z
truncated=2026-03-01T10:15:30.123Z
samePoint=true
~~~

**Explanation:** **truncatedTo(MILLIS)** strips sub-millisecond fractions from the Instant. **samePoint=true** because the two timestamp strings have different offsets but point to the same point on the timeline.

## 13. Nanosecond Precision and Precision Loss During Conversion

**Instant** supports the nanosecond fraction within a second, but data pipelines often pass through layers that only preserve milliseconds or microseconds.

~~~text
Original Instant:
2026-03-01T10:15:30.123456789Z

Truncate to millisecond:
2026-03-01T10:15:30.123Z

Difference:
456789 nanoseconds were dropped.
~~~

### 13.1. toEpochMilli() Does Not Preserve All Nanoseconds

~~~java
Instant precise =
        Instant.parse("2026-03-01T10:15:30.123456789Z");

long millis = precise.toEpochMilli();

Instant reconstructed = Instant.ofEpochMilli(millis);

// precise.equals(reconstructed) == false
~~~

**Precision is lost** because an integer number of milliseconds cannot represent fractional sub-millisecond nanoseconds. This is not a bug when transmitting data, but you must define the **precision requirements** of the system.

### 13.2. truncatedTo Creates a Copy

~~~java
Instant truncated =
        precise.truncatedTo(ChronoUnit.MILLIS);
~~~

**The original Instant is not modified.** **truncatedTo** reduces precision to an appropriate time unit. When using **Instant.truncatedTo(DAYS)**, the day is calculated along the UTC/epoch timeline, **not** truncated to the start of the day in a local time zone. If you need the start-of-day boundary for a user, use **date.atStartOfDay(zone).toInstant()**.

### 13.3. Clock Resolution Differs from Type Precision

- **Instant** has a nanosecond field with 1 ns representational resolution.
- **Instant.now()** reads time from a real clock, whose resolution or interpolation mechanism depends on the platform.
- **Databases** may only store timestamps down to microseconds or milliseconds.
- **JSON serializers** may round or alter the string representation under certain configurations.
- **System.currentTimeMillis()** returns milliseconds since the epoch, without providing nanosecond representation.
- **System.nanoTime()** is for measuring elapsed time, **not** an epoch timestamp. Do not convert a nanoTime value directly into an Instant.

**Do not treat a "nine-digit nanosecond string" as proof that a timestamp was actually measured with nanosecond accuracy.**

## 14. Real-World Time Measurement and System Clock Issues

An important caveat in applications:

**Instant.now() is a wall-clock time source**. The system clock can be adjusted by time synchronization, configuration changes, or platform mechanisms. Two calls to `now()` are not guaranteed to return monotonically increasing values in all situations.

If the goal is to **measure elapsed time of a piece of code**, you should typically use:

~~~java
long start = System.nanoTime();

// Perform the work to measure here.

long elapsedNanos = System.nanoTime() - start;
~~~

This is an **illustrative snippet**, not a complete benchmark. **System.nanoTime()** is suitable for computing differences within the same JVM; its absolute value is not defined relative to the epoch. Do not send `nanoTime` values as timestamps to other systems.

If the goal is to **record when an event occurred**, use **Instant.now(clock)** (allowing clock injection for testing). If a completely deterministic event order is required in a distributed system, in addition to timestamps you may need an **ID**, **sequence number**, **log offset**, or an appropriate clock synchronization mechanism.

### 14.1. A Timestamp Is Not Automatically a Unique Identifier

Two requests arriving closely together can have the same Instant if the clock/storage layer only distinguishes down to milliseconds. **Do not use Instant.now().toString() by itself as a unique key** for transactions or records; use a proper identifier and use Instant for time.

### 14.2. Do Not Treat Timestamps as Proof of Absolute Causal Order

In a multi-machine system, clocks can drift; an event on machine B can have an earlier timestamp even though it actually occurred after an event on machine A. Instant helps represent observed times, but does not by itself guarantee clock synchronization or causal ordering.

## 15. Modeling Time Intervals as [startInclusive, endExclusive)

For an interval containing **points in time** on a timeline, use the boundaries:

~~~text
[startInclusive, endExclusive)

start is included in the interval;
end is excluded from the interval.
~~~

Condition:

~~~java
boolean inWindow =
        !time.isBefore(startInclusive)
                && time.isBefore(endExclusive);
~~~

This is an **illustrative snippet**; the variables must be Instants.

**Why not arbitrarily use endInclusive?** End-exclusive allows adjacent intervals to be joined without overlapping at the boundary, and avoids subtracting 1 millisecond/nanosecond (which depends on data precision).

### 15.1. Complete Example: Checking Whether a Session Is Active

Save as **InstantWindowDemo.java**:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public class InstantWindowDemo {
    record Window(Instant startInclusive, Instant endExclusive) {
        Window {
            Objects.requireNonNull(startInclusive);
            Objects.requireNonNull(endExclusive);

            if (!startInclusive.isBefore(endExclusive)) {
                throw new IllegalArgumentException(
                        "start must be before end");
            }
        }

        boolean contains(Instant time) {
            Objects.requireNonNull(time);

            return !time.isBefore(startInclusive)
                    && time.isBefore(endExclusive);
        }

        Duration length() {
            return Duration.between(
                    startInclusive, endExclusive);
        }
    }

    public static void main(String[] args) {
        Instant start =
                Instant.parse("2026-01-01T10:00:00Z");

        Window window = new Window(
                start,
                start.plusSeconds(90)
        );

        System.out.println("startIncluded="
                + window.contains(start));

        System.out.println("middleIncluded="
                + window.contains(start.plusSeconds(45)));

        System.out.println("endIncluded="
                + window.contains(start.plusSeconds(90)));

        System.out.println("length=" + window.length());
    }
}
~~~

~~~bash
javac -encoding UTF-8 InstantWindowDemo.java
java InstantWindowDemo
~~~

**Stdout:**

~~~text
startIncluded=true
middleIncluded=true
endIncluded=false
length=PT1M30S
~~~

**Explanation:** The time window is **90 actual seconds** long, unaffected by any user's timezone. The end boundary **excludes** the `end` point. For the requirement "session is valid until before time X", the condition **now.isBefore(expiresAt)** directly expresses the expiration policy.

**Business note:** If a system allows `start==end` to represent an empty interval, validation can be adjusted. This example intentionally forbids empty/inverted intervals. Do not assume `java.time` itself enforces `start<end` for every interval.

## 16. Practical Applications: createdAt, updatedAt, and expiresAt

### 16.1. Creating an Event Timestamp

An event record might consist of:

~~~java
record Event(String id, Instant occurredAt) {}
~~~

This is **Java 17+ illustrative code**, requiring importing **Instant** and a valid enclosing class for the record. **occurredAt** represents a **point on the timeline**. You can store the event source, ID, and other details, without attaching the recipient's timezone to represent the timestamp.

### 16.2. Expiration Calculated with Duration

~~~java
Instant issuedAt = Instant.now(clock);
Instant expiresAt = issuedAt.plus(Duration.ofMinutes(15));

boolean valid = Instant.now(clock).isBefore(expiresAt);
~~~

Illustrative snippet with **Clock clock** passed in externally.

If the business rule states **"valid for exactly 15 minutes from issuance"**, Duration is the right type. If it states **"expires at midnight tomorrow in New York"**, that is a **local date-time** rule requiring ZoneId and a calendar date; do not replace it with a fixed 24-hour Duration.

### 16.3. Setting Timestamps at System Boundaries

Within a single request or transaction, it is usually best to capture **one Instant** if multiple fields must reflect the same point in time:

~~~java
Instant now = Instant.now(clock);

entity.setCreatedAt(now);
entity.setUpdatedAt(now);
~~~

This is **illustrative code** (entity and clock depend on the application). Calling `now()` twice separately can yield two slightly different values—nothing is wrong with that, but it may be undesirable if the business requires identical timestamps upon initial creation.

### 16.4. Application Clock vs. Database Clock

If both the application and the database assign `createdAt`, you must define **the authoritative time source**. Using Instant in Java does not automatically synchronize clocks across components. Do not assume a Java timestamp and a database's **CURRENT_TIMESTAMP** will match exactly.

## 17. Storing and Transmitting Timestamps Over APIs

### 17.1. Over REST/JSON

Readable ISO format:

~~~json
{
  "eventId": "evt-001",
  "occurredAt": "2026-01-01T23:30:00Z"
}
~~~

Or an API may use epoch milliseconds:

~~~json
{
  "eventId": "evt-001",
  "occurredAtEpochMillis": 1767310200000
}
~~~

Always **specify the unit explicitly** in the schema. Some systems return **epoch seconds**, while others use **milliseconds**, microseconds, or nanoseconds. Do not guess the unit just from the `long` type. If you need to display the date for a user, choose the **user's ZoneId** after parsing the timestamp.

**Addition:** the epoch-millis number in the JSON example above only carries timestamp meaning once the API contract explicitly defines the value and unit. In production code, test round-trip conversion between ISO strings and epoch numbers.

### 17.2. In Databases

Some JDBC drivers/ORMs support mapping **Instant** directly to the corresponding timestamp type, but the semantics of **TIMESTAMP** and **TIMESTAMP WITH TIME ZONE** columns, fractional-second precision, and zone conversion depend on the database, driver, and configuration.

**There is no universal guarantee** that every DBMS will store/read **Instant** with full nanoseconds and the same timezone handling. Therefore:

1. Choose a column type that satisfies the semantics of **an absolute point in time**.
2. Test writing/reading the same Instant through the driver and production-like environment.
3. Verify the actual precision (nanoseconds, microseconds, or milliseconds).
4. Explicitly define timezone handling at the conversion or storage layer if the database requires it.
5. Do not mix event timestamps with **DATE** columns meant for calendar dates.
6. Use an authoritative clock/time source; test data near day boundaries.

### 17.3. Epoch Time Is Not Always Display Time

A timestamp as a `long` does not provide a locale, display date-time, or DST rules. The client must apply the appropriate **ZoneId/Locale**. If you only store a **LocalDateTime** without a zone as a "global timestamp", it becomes very difficult later to determine the exact Instant of historical events.

## 18. Supported Range, Exceptions, and the Java Time-Scale

**Instant.MIN** and **Instant.MAX** define the value range supported by the API. Instant is wide enough for many applications, but not infinite. Arithmetic operations that exceed the range, or conversions to a date-time type that cannot represent the corresponding year, can throw **DateTimeException** or **ArithmeticException** depending on the method.

**toEpochMilli()** can throw **ArithmeticException** if the number of milliseconds exceeds the **long** range, even though the Instant itself is valid. Do not assume every Instant can be losslessly encoded into a `long` millisecond value.

### 18.1. Do Not Directly Extract YEAR/MONTH Fields from an Instant

~~~java
// WRONG: Instant does not directly support calendar YEAR.
// instant.get(ChronoField.YEAR);
~~~

If you need the year/month/day of a point in time, you must choose a ZoneId or ZoneOffset, then read it from ZonedDateTime/OffsetDateTime:

~~~java
int year = instant.atZone(zone).getYear();
~~~

This is an **illustrative snippet**; the variables `instant` and `zone` must be declared.

### 18.2. Leap Seconds and Physical Accuracy

The `java.time` API defines the **Java Time-Scale** for Instant and describes how it relates to civil time, including handling around leap seconds. **Do not assume every machine/JVM can observe or individually mark leap seconds using the system clock**, or that the nanoseconds recorded in an Instant always represent a physical measurement accurate to 1 ns.

For most applications needing timestamps, using the Instant and Duration APIs according to their contracts is the right choice. If building scientific time-measurement systems or systems requiring strict leap-second semantics, you must define the time standard and clock source at the system level rather than treating `Instant.now()` as an atomic clock.

## 19. Common Mistakes

### Mistake 1 — Storing LocalDateTime Instead of Instant

~~~java
LocalDateTime createdAt = LocalDateTime.now();
~~~

If the goal is a **global event milestone**, LocalDateTime lacks a zone/offset for interpretation. Choose **Instant.now(clock)**.

### Mistake 2 — Confusing Epoch Seconds and Milliseconds

~~~java
long seconds = 1_000L;

// WRONG if this is epoch seconds:
Instant wrong = Instant.ofEpochMilli(seconds);

// CORRECT:
Instant correct = Instant.ofEpochSecond(seconds);
~~~

Using the wrong unit shifts the timestamp by orders of magnitude. Schemas and variable names should reflect the unit.

### Mistake 3 — Thinking getNano Is Total Nanoseconds Since the Epoch

~~~java
Instant time = Instant.ofEpochSecond(2, 500_000_000);

long seconds = time.getEpochSecond(); // 2
int nanos = time.getNano();           // 500000000
~~~

The two components have distinct meanings; **getNano** is not the cumulative nanoseconds since 1970.

### Mistake 4 — Confusing Instant and ZoneId

~~~java
Instant event = Instant.now();

// There is no event.getZone().
// Only by calling event.atZone(zone) do you get a ZonedDateTime representation.
~~~

ZoneId is used to display or convert to local date-time, not attached to Instant.

### Mistake 5 — Using Instant.parse on a LocalDateTime Without an Offset

~~~java
// Invalid:
Instant.parse("2026-01-02T06:30:00");
~~~

You need a timestamp string with an offset or to convert LocalDateTime with a specified ZoneId.

### Mistake 6 — Adding 24h to Find Tomorrow's Start of Day Everywhere

~~~java
Instant tomorrow = start.plus(Duration.ofHours(24));
~~~

Correct if you need **24 actual hours**, but potentially wrong if the requirement is **the start of the next local day** in a zone with DST.

### Mistake 7 — Adding MONTHS Directly on an Instant

~~~java
// Not supported:
instant.plus(1, ChronoUnit.MONTHS);
~~~

Convert to ZonedDateTime when business logic requires adding **calendar months**.

### Mistake 8 — Expecting Instant to Have Setters

~~~java
instant.plusSeconds(60); // Does not modify the old instance.
~~~

LocalDate/Instant and common `java.time` classes are immutable; assign the result to another variable or back to the same variable.

### Mistake 9 — Comparing Object Identity

~~~java
// Do not use == to check if points are on the same timeline position.
boolean same = a.equals(b);
~~~

Instant is a value-based class; use equals/isBefore/isAfter.

### Mistake 10 — Converting Epoch-Millis Back to Nanosecond Precision

~~~java
Instant reconstructed =
        Instant.ofEpochMilli(original.toEpochMilli());
~~~

**original.equals(reconstructed)** is not guaranteed if `original` has a sub-millisecond fraction.

### Mistake 11 — Using Instant.now for Benchmarking

System time can be adjusted; use **System.nanoTime()** to calculate elapsed time of code within the same JVM (alongside proper benchmarking tools if serious performance measurement is needed).

### Mistake 12 — Using a Timestamp as a Unique Primary Key

Two closely occurring events can collide in timestamp at the precision supported by the clock/database. Use a dedicated ID if business rules require uniqueness.

### Mistake 13 — Displaying a UTC Timestamp and Calling It the "User's Date"

The date can be off by a day. Always convert the Instant to **userZone** before extracting a LocalDate or displaying the time.

### Mistake 14 — Using Millisecond Numbers in JSON Without a Schema

Some languages/systems default to seconds, while others default to milliseconds. Use clear naming and test round-trips.

### Mistake 15 — Assuming Every Instant Can Be Converted via toEpochMilli

A valid Instant far from the epoch can still overflow a `long` millisecond value. Account for exceptions and the system's data domain.

### Mistake 16 — Mixing Business Dates with Audit Timestamps

A **delivery date** with date-only semantics may require LocalDate. **Order modification time** requires Instant. Do not force these two types into one field and depend on display timezone.

## 20. Testing Checklist

A solid test suite should include:

1. **EPOCH**, positive seconds, negative seconds.
2. **ofEpochSecond** with nanoAdjustment greater than 1 billion or negative.
3. **ofEpochMilli** and **toEpochMilli**, including non-millisecond-aligned nanosecond fractions.
4. **Parsing ISO timestamps** with **Z** and offsets, verifying that both strings represent the same Instant.
5. **Parsing without an offset** must be rejected when parsing directly into an Instant.
6. **Clock.fixed** so that `now` results are repeatable.
7. **Changing ZoneId**: the same Instant yields different dates in UTC and Vietnam near day boundaries.
8. **Duration** for intervals of a few seconds, sub-seconds, and negative intervals.
9. **Boundaries [start,end)**: start is included, end is excluded.
10. **DST**: 24 hours on the timeline differs from one calendar day in a zone at a transition.
11. **Immutability**: plus/minus does not mutate the old object.
12. **Values very far from epoch**: methods converting to millis can throw errors.
13. **Precision round-trip** across Java, JSON, and the database.
14. **Injected clock**: no tests relying on wall-clock time or the default timezone.
15. **Expiry rules**: distinguish 15 actual minutes from "end of day in a time zone".
16. **Client timezone**: do not mistakenly display a UTC date as a local date.

### 20.1. Test Output Conventions

For operations based on **Instant.parse(...)** or **Clock.fixed(...)**, fixed stdout can be asserted as in the examples in this lesson. For **Instant.now()**, **do not** expect fixed stdout; running the same code at different times will naturally produce different values.

## 21. Self-Check Exercises

**Question 1.** Does Instant contain a ZoneId or local date-time?

**Question 2.** What is the ISO value of **Instant.EPOCH**? What is its **getEpochSecond()**?

**Question 3.** Do the two strings **2026-01-01T23:30:00Z** and **2026-01-02T06:30:00+07:00** point to the same Instant?

**Question 4.** When calling **Instant.ofEpochSecond(1, 250_000_000)**, what are the values of `getEpochSecond`, `getNano`, and `toEpochMilli`?

**Question 5.** Is **Instant.ofEpochSecond(-1, 999_999_999)** before or after the epoch? What is its **toEpochMilli()**?

**Question 6.** Why is **Instant.now()** unsuitable for comparing against a fixed timestamp in unit tests? Which API should be used instead?

**Question 7.** When UTC is **2026-01-01T23:30Z**, what is the date in **Asia/Ho_Chi_Minh**?

**Question 8.** Can **Duration.between(a,b)** be calculated from two Instants without a ZoneId?

**Question 9.** Why can **Instant.plus(1, ChronoUnit.DAYS)** differ from **the next day on the local calendar**?

**Question 10.** Should a date of birth be stored as an **Instant at 00:00 UTC** when business logic only needs a date-only value?

**Question 11.** If an Instant has a nanosecond fraction that is not an exact millisecond multiple, does **ofEpochMilli(toEpochMilli(...))** preserve the entire Instant?

**Question 12.** Can **System.nanoTime()** be used directly as an epoch timestamp in JSON?

**Question 13.** Does **Instant.parse("2026-01-02T06:30:00")** have enough information to create an Instant?

**Question 14.** In the interval **[start,end)**, is a point equal to `end` considered inside the interval?

**Question 15.** How do you add one calendar month in New York time starting from an Instant?

**Question 16.** Given an Instant, what else is needed to display year/month/day for a customer in Paris?

### Answers

1. **No.** Instant is a point on the timeline and does not carry a zone/offset as its property.
2. **1970-01-01T00:00:00Z**, with `epochSecond` equal to **0**.
3. **Yes.** They are the same point in time, just written with different offsets.
4. **1**, **250,000,000**, **1,250**.
5. **One nanosecond before the epoch**; **toEpochMilli() == -1**.
6. Because `now()` reads the real clock and changes depending on execution time. Use **Instant.now(Clock.fixed(...))** for testing.
7. **2026-01-02**.
8. **Yes.** Duration measures elapsed difference along the timeline without needing a ZoneId.
9. Because **DAYS on Instant = 86,400 seconds**, whereas a calendar day in a zone with DST can be 23 or 25 hours long.
10. **No.** Use **LocalDate** to avoid introducing timezone/timestamp semantics into a calendar date.
11. **No.** Converting through milliseconds loses sub-millisecond precision.
12. **No.** `nanoTime` has an arbitrary origin and serves elapsed-time measurement, not the epoch.
13. **No.** It lacks an offset/zone. You must choose a zone or provide a string with an offset.
14. **No**, because `endExclusive` is excluded from the interval.
15. Convert to **ZonedDateTime** with **ZoneId.of("America/New_York")**, call **plusMonths(1)**, and then **toInstant()**.
16. You need an appropriate **regional ZoneId**, such as **Europe/Paris**, then call **instant.atZone(zone)**.

## 22. Summary and Official Documentation

**Instant is the modern Java type for describing a point on the timeline.** It is suitable for event timestamps, auditing, transactions, expiration times, and Duration intervals. Its representation consists of **epoch seconds** and **nano-of-second**, so do not confuse seconds/milliseconds/nanoseconds when storing or transferring data.

Most important principles:

- **Instant is not LocalDateTime or ZonedDateTime.** It has no local date/time until combined with a ZoneId/offset for conversion.
- **Instant.now(Clock)** enables tests with fixed time; `Instant.now()` reads system time.
- **Instant is immutable**, compared with equals/isBefore/isAfter, and Duration measures the span between Instants.
- **Instant.plus(1, DAYS)** adds exactly 86,400 seconds; the rule "tomorrow in a region" is a calendar calculation with zone and DST.
- **toEpochMilli() can lose nanoseconds** or overflow a `long` if the Instant is too far from the epoch; timestamps require a schema specifying units and precision.
- **LocalDate** is for calendar dates; **Instant** is for specific points in time.
- **Distributed systems** still require proper management of clocks, sequences, and transactions; Instant does not by itself guarantee unique timestamps or causal ordering.

Applicable Oracle Java API documentation:

- [Instant — Java SE 26: point on timeline, epoch seconds/nanos, parse, now, conversion, and arithmetic](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html)
- [java.time package — Java SE 26: date-time model and Java Time-Scale](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/package-summary.html)
- [Clock — Java SE 26: time sources and Clock.fixed](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Clock.html)
- [Duration — Java SE 26: time spans on the timeline](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Duration.html)
- [ZoneId — Java SE 26: regional time-zone rules](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneId.html)
- [ZonedDateTime — Java SE 26: local time and zone changes](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html)
- [DateTimeFormatter — Java SE 26: ISO_INSTANT](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html)
