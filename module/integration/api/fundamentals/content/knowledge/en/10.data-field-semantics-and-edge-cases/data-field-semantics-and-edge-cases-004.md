# Representing Dates, Instants, Durations, and Time Zones

## 1. Why Do Dates and Times Easily Break API Contracts?

An integration API may receive a very simple-looking request:

~~~json
{
  "deliveryDate": "2026-11-28",
  "deliveryTime": "09:00",
  "expiresIn": 3600
}
~~~

At first glance, the data looks clear. Yet the receiving system still has to ask: **where is the calendar date** for delivery; is `09:00` **warehouse time, destination time, or UTC**; is `expiresIn` measured in **seconds or milliseconds**; and if the location transitions through Daylight Saving Time (DST), which actual instant will be chosen?

Such ambiguities can shift deliveries by a day, expire tokens incorrectly, double-book appointments, or miss payment deadlines. Unlike JSON syntax errors that fail immediately, temporal semantic bugs sometimes surface only at midnight, across New Year's Eve, or during timezone transitions.

In the **“Data Field Semantics and Edge Cases”** chapter of **INTEGRATION_API_FUNDAMENTALS**, the goal is not merely to pick a nice-looking date-time format. Because an API is a **communication contract between systems**, it must specify value types, timezones, units, precision, comparison semantics, edge cases, errors, and compatibility. Examples in this lesson are hypothetical for learning purposes and are not imposed on any specific real-world system.

After this lesson, you will be able to distinguish calendar dates, local times, instants, offsets, rule-based time zones, and durations; design clear schemas; and evaluate error-prone integration scenarios.

## 2. Seven Concepts to Distinguish Before Choosing a Field

| Concept | What Question Does It Answer? | Example | Watch Out For |
| --- | --- | --- | --- |
| **Calendar date** | “Which day on the calendar?” | `2026-11-28` | Does not by itself denote a UTC instant |
| **Local time (time of day)** | “What time is on the clock?” | `09:30:00` | Lacks a date and timezone |
| **Local date-time** | “Which date and clock time locally?” | `2026-11-28T09:30:00` | Does not uniquely identify an instant without zone/offset |
| **Instant** | “At what point on the timeline did it occur?” | `2026-11-28T02:30:00Z` | Needs offset or resolution rules to UTC |
| **UTC offset** | “How far is the local clock from UTC?” | `+07:00`, `-05:00` | An offset contains no seasonal transition rules |
| **Time zone (with rules)** | “Which region's clock rules apply?” | `Asia/Ho_Chi_Minh`, `America/New_York` | Offset may change depending on the instant |
| **Duration** | “How much time separates two instants?” | `PT45M`, `2700` seconds | Different from “add one calendar month” |

**Local date-time** combines a date and time, yet still must be modeled separately from an instant.

### 2.1. Same Representation, Different Business Meaning

The following fields all look like “date-time”, yet **do not share the same semantic type**:

- `birthDate`: calendar birth date, e.g., `1998-02-15`. Do not store it as `1998-02-15T00:00:00Z` and display it in every timezone; in some places it becomes the previous day.
- `createdAt`: an **instant** for auditing and ordering transactions.
- `storeOpensAt`: opening hour **by the clock at the location**, typically requiring a zone and daily recurrence rules.
- `deliveryWindowStart`: instant when a delivery window opens, or local date-time with zone if the contract preserves local clock time.
- `retryAfterSeconds`: **wait duration**, not a timestamp.
- `billingPeriod`: **calendar accounting period**, with start and end dates.

Do not use a single `string` type named `dateTime` for every field without documenting the differences.

## 3. Representing Dates and Instants with Standard Strings

### 3.1. Calendar Date: YYYY-MM-DD

The date `2026-11-28` in ISO 8601 extended format is commonly used for **date-only** values:

~~~json
{
  "shippingDate": "2026-11-28",
  "billingDate": "2026-11-30"
}
~~~

Publish clearly that these fields are **Gregorian calendar dates** and state the **business timezone or location used to determine the date** if rules depend on it. A calendar date **carries no inherent offset**. Appending `T00:00:00Z` to “make it a full timestamp” can corrupt the original meaning.

Calendar dates must be **validated for existence**: `2026-02-29` does not exist because 2026 is not a leap year. A regex checking four digits–two digits–two digits is insufficient to confirm a valid calendar date.

### 3.2. Instant: RFC 3339 / ISO 8601 with Offset

For order creation instants, JSON APIs should use date-time strings with an **explicit offset**, typically RFC 3339 format:

~~~json
{
  "createdAt": "2026-11-27T09:30:00+07:00",
  "receivedAt": "2026-11-27T02:30:00Z"
}
~~~

Both strings refer to the **exact same instant**:

~~~text
2026-11-27 09:30 at UTC+07:00
                  |
                  | subtract 7 hours
                  v
2026-11-27 02:30 at UTC
~~~

- `T` separates date and time.
- `+07:00` is the offset from UTC at the represented instant.
- `Z` denotes UTC with zero offset.
- Seconds and fractional seconds can express appropriate precision, e.g., `2026-11-27T02:30:00.125Z`.

A field published as an **instant** should not accept offsetless strings like `2026-11-27T09:30:00`, because different clients might assume it is UTC, server local time, or user local time.

### 3.3. Identical-Looking Strings Do Not Guarantee the Same Type

~~~json
{
  "localMeetingTime": "2026-11-27T09:30:00",
  "eventInstant": "2026-11-27T09:30:00Z"
}
~~~

`localMeetingTime` is a **local date-time without a zone**, which may require a `timeZone` field to resolve to an instant. `eventInstant` already defines a point in time in UTC.

Both are JSON strings. **The field name, schema, and contract description** tell the client which type to process. Do not infer semantics merely because a parser returns a date-time object.

### 3.4. Normalizing to UTC Does Not Mean Erasing Local Context

For past events, storing instants in UTC is usually helpful for logs, audits, sorting, and cross-system comparison. However, if the business needs to display “09:30 AM at the store”, retain the zone or original display context when needed. Storing only a UTC instant is sometimes insufficient to explain **why the user chose that hour**, especially for future scheduled appointments.

## 4. UTC Offsets and Rule-Based Time Zones Are Two Different Things

An offset such as `+07:00` only states that the local clock differs from UTC by seven hours at **one represented instant**. It does not tell whether that region observes DST, had historical changes, or will adopt new rules in the future.

An IANA time zone identifier, for example:

~~~json
{
  "timeZone": "Asia/Ho_Chi_Minh"
}
~~~

specifies a **clock-rule region**. Time zone data provided by operating systems and libraries usually comes from the **IANA Time Zone Database (tzdb)**. It enables determining the offset at a specific instant and historical rules supported by the timezone data.

### 4.1. When Is an Offset Enough?

If we only need to specify an **instant that already occurred**:

~~~json
{
  "paymentCapturedAt": "2026-11-27T16:45:12+07:00"
}
~~~

an offset suffices to convert to UTC. If the goal is a **recurring schedule in a geographic region** such as “every Monday at 09:00 in New York”, a fixed offset **is not enough**, because the region's offset can change seasonally and by local regulation.

### 4.2. When Must a Time Zone Be Stored?

For example, a partner wants pickup at **09:00 store local time**, regardless of the day:

~~~json
{
  "pickupLocalTime": "09:00:00",
  "timeZone": "America/New_York",
  "recurrence": "WEEKDAYS"
}
~~~

This rule requires a time zone and must not be replaced with a permanent `utcOffset: "-05:00"`. On days observing daylight saving time, `America/New_York` uses `-04:00` instead of `-05:00`.

A `timeZone` field should specify using **IANA zone IDs**, not mixing in abbreviations like `EST`, `CST`, or `IST`, which can be ambiguous or interpreted differently across languages and libraries.

### 4.3. Time Zones Are Evolving Data

Local clock regulations can change, and tzdb versions on different machines can differ. If a future appointment must preserve the **wall-clock hour** at a location, converting it to an instant may need recalculation when local rules change. The contract should clarify which party is responsible for handling such changes rather than assuming `+07:00` or `-05:00` is an immutable regional identity.

## 5. Calendar Dates and Local Times: Display Pitfalls

### 5.1. Birth Dates, Invoice Dates, and Date-Based Deadlines

A `dueDate` like `2026-12-01` could mean:

- Due by **end of day Dec 01** in Vietnam headquarters time.
- Due by **start of day Dec 01** in UTC.
- Due by end of day in the **customer's time zone**.

The outcomes differ significantly. If deadline rules carry financial impact, specify **whether the date is inclusive**, the applicable region, and holiday handling.

Clearer contract example:

~~~json
{
  "paymentDueDate": "2026-12-01",
  "businessTimeZone": "Asia/Ho_Chi_Minh",
  "dueDatePolicy": "INCLUSIVE_CALENDAR_DAY"
}
~~~

If the system needs an actual instant to reject late transactions, it can compute an **exclusive end boundary** at the start of the next day in the business time zone, rather than constructing `23:59:59.999` and accidentally dropping higher-precision timestamps.

### 5.2. Local Time Without Date or Zone

`"09:00:00"` may work for “store opens at 09:00 daily”. Yet using it for “flight departs at 09:00” is incomplete without date, zone, and clock-change handling rules.

When recurrence rules exist, you may also need effective dates, holidays, and a time zone. A standalone time string does not fully describe a schedule.

## 6. Numeric Timestamps: Unix Epoch, Seconds, Milliseconds, and Precision

Some APIs use **Unix timestamps** to represent instants as units of time since the Unix epoch (`1970-01-01T00:00:00Z`). Though convenient for arithmetic, this carries several contract traps.

~~~json
{
  "createdAtEpochSeconds": 1795746600,
  "createdAtEpochMilliseconds": 1795746600000
}
~~~

The two numbers above illustrate the **same instant** when interpreted with their respective units. Note that switching from seconds to milliseconds does not change the instant's meaning, yet **the numeric value is 1,000 times larger**. Clients must not guess the unit from “digit count”; specify it via field names and schemas.

### 6.1. String or Number?

| Option | Strengths | Risks / What Must Be Defined |
| --- | --- | --- |
| RFC 3339 string with offset | Human-readable, self-describing zone/offset in value, widely supported | Needs strict parser, agreed precision and format |
| Epoch seconds | Fits protocols requiring seconds; easy instant comparison | Easily confused with milliseconds, fractional seconds |
| Epoch milliseconds | Convenient for some runtimes | Easily confused with seconds, precision issues at larger scales |
| Epoch microseconds/nanoseconds | High precision | Easily exceeds exact integer range of platforms; needs special types |

JSON defines `number` without guaranteeing every environment preserves all 64-bit integers accurately. In JavaScript, `Number` accurately represents integers only up to `Number.MAX_SAFE_INTEGER` (`2^53 - 1`). For epoch microseconds/nanoseconds or large IDs, decimal strings or big-integer library types may be required by contract.

**Precision** differs from **clock accuracy**: a timestamp with nine fractional digits does not mean the clock is actually synchronized to the nanosecond. The contract should state resolution, accuracy, and rounding behavior where relevant.

### 6.2. Do Not Store Timestamps as Unspecified Floats

A value `1795746600.125` might mean epoch seconds with fractional seconds; if another system interprets it as milliseconds or rounds it, bugs occur. Explicitly name `epochSeconds` or use RFC 3339, and test pre-/post-epoch values, negatives, fractional seconds, and very large numbers.

### 6.3. Do Not Assume Two Systems Have Perfectly Synchronized Clocks

Clients and servers can drift by several seconds or more if misconfigured. Distributed events should not be ordered or deduplicated **solely by untrusted client timestamps**, especially for idempotency, payments, or auditing. Include server-received/recorded timestamps, event IDs, sequences, or versions when business logic needs reliable ordering.

## 7. Durations, Periods, and Calendars: “One Day” Is Not Always 24 Hours

A **duration** measures elapsed time between instants. Other business logic needs a **calendar period**: adding one calendar day, one calendar month, or one calendar year according to timezone/calendar rules.

### 7.1. Common Representations

| Representation | Intended Meaning | Notes |
| --- | --- | --- |
| `3600` named `timeoutSeconds` | Duration of 3,600 seconds | Unit must be published explicitly |
| `PT45M` | ISO 8601 duration: 45 minutes | Suitable for fixed elapsed durations |
| `PT24H` | 24 exact hours | Not always equal to “next calendar day” in DST regions |
| `P1D` | One day per API's calendar duration/period rules | Must state whether calendar addition or fixed duration conversion applies |
| `P1M` | One calendar month | Number of days varies by month and year |
| `P1Y` | One calendar year | Needs rules for Feb 29 |

ISO 8601 uses `P` for period and `T` to separate the time part; `M` **before `T` means months**, while **after `T` it means minutes**. An API should not loosely accept “1m” without agreeing whether `m` means minute or month.

### 7.2. P1D and PT24H Can Differ

In a region observing DST, when the clock jumps from 02:00 directly to 03:00, **one calendar day** between two equal wall-clock times corresponds to only **23 actual hours**. When clocks fall back, a calendar day corresponds to **25 actual hours**.

Consequently:

- “Token expires after exactly 24 hours” should use **elapsed duration in seconds** or an expiration instant.
- “Daily recurring meeting at 09:00 local time” should use **calendar date/time + time zone**, not repeatedly adding 86,400 seconds.
- “Next monthly billing cycle” needs **calendar month addition** rules, not substituting a fixed 30 days.

### 7.3. Months Without a Matching Day

If a subscription starts on Jan 31 and bills monthly, February does not have a 31st day. The contract must pick a clear policy: **clamp to last day of month**, **skip period**, **roll into next month**, or **return error**. Never let differing library defaults determine financial obligations.

### 7.4. Time Ranges and Intervals

A validity window can be represented by two instants:

~~~json
{
  "validFrom": "2026-11-27T02:00:00Z",
  "validUntil": "2026-11-27T03:00:00Z"
}
~~~

A **half-open** convention `[validFrom, validUntil)` is recommended: inclusive start, exclusive end, so adjacent intervals do not overlap. Publish the convention and handle equal endpoints, start after end, or an open-ended boundary.

## 8. DST: Nonexistent Times and Ambiguous Times

DST (*Daylight Saving Time*) is a common error source for **local date-time + time zone**. Some regions adjust clocks seasonally, causing certain wall-clock hours not to exist or to occur twice.

### 8.1. Nonexistent Local Time (Gap)

In `America/New_York`, on the spring DST transition day in 2026, clocks skip from around 02:00 to 03:00. Therefore the local time:

~~~json
{
  "localDateTime": "2026-03-08T02:30:00",
  "timeZone": "America/New_York"
}
~~~

is a **nonexistent local time** under that day's timezone rules. Do not silently treat it as `03:30` or “keep 02:30” unless the contract defines that policy.

Published choices include: reject the input, shift to the next valid instant, or apply a documented business policy with a warning.

### 8.2. Ambiguous Local Time (Overlap)

When clocks turn back in autumn, certain hours occur **twice**. For example, `2026-11-01T01:30:00` in `America/New_York` can map to two offsets:

~~~text
2026-11-01T01:30:00-04:00 = 2026-11-01T05:30:00Z
2026-11-01T01:30:00-05:00 = 2026-11-01T06:30:00Z
~~~

If the client sends only local date-time and zone, the server cannot know whether the user chose the first or second occurrence. The contract needs a disambiguation mechanism: send offset alongside zone, choose `earlier`/`later` per policy, or require user confirmation.

### 8.3. Clearer Scheduling Model

A request for an appointment in New York might look like:

~~~json
{
  "startLocalDateTime": "2026-11-01T01:30:00",
  "timeZone": "America/New_York",
  "preferredOffset": "-04:00",
  "durationSeconds": 1800
}
~~~

If the API accepts both offset and zone, it **must verify they are consistent** with timezone data for that date. Some schedules need to store both the **resolved instant** and the **intended local wall-clock time**, as the two serve different purposes.

Vietnam's `Asia/Ho_Chi_Minh` timezone does not currently observe DST, yet APIs serving global partners must not generalize one region's rules to everywhere. Historical data and future policy changes still require compliant time libraries.

## 9. Designing Time Fields in JSON and OpenAPI

### 9.1. Classify by Semantics, Not Generic Names

Suppose a delivery dispatch system publishes:

~~~json
{
  "orderId": "ord-501",
  "createdAt": "2026-11-27T02:30:00Z",
  "deliveryDate": "2026-11-28",
  "slotLocalTime": "09:00:00",
  "timeZone": "Asia/Ho_Chi_Minh",
  "scheduledAt": "2026-11-28T02:00:00Z",
  "processingTimeoutSeconds": 45,
  "reservationExpiresAt": "2026-11-27T03:00:00Z"
}
~~~

Meanings:

| Field | Kind | Key Consideration |
| --- | --- | --- |
| `createdAt` | RFC 3339 instant | Server-assigned, used for audit |
| `deliveryDate` | Calendar date | Delivery date in business region calendar |
| `slotLocalTime` | Local time | Display time at pickup/delivery location |
| `timeZone` | IANA zone ID | Applicable timezone rules |
| `scheduledAt` | Settled instant | Computed by server from date, time, zone, and policy |
| `processingTimeoutSeconds` | Duration in seconds | Relative elapsed time, no offset |
| `reservationExpiresAt` | Expiration instant | Absolute boundary for validity checks |

`scheduledAt` and `deliveryDate` serve distinct needs; if the server changes how one is computed, verify consistency with the delivery slot the user selected.

### 9.2. OpenAPI 3.1 Describing `date` and `date-time`

Abbreviated example:

~~~yaml
openapi: 3.1.0
info:
  title: Delivery Integration API
  version: 1.0.0
paths:
  /v1/deliveries:
    post:
      summary: Create a delivery request
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [deliveryDate, slotLocalTime, timeZone]
              properties:
                deliveryDate:
                  type: string
                  format: date
                  description: Calendar delivery date in timeZone
                  example: "2026-11-28"
                slotLocalTime:
                  type: string
                  description: Local time in HH:mm:ss format
                  example: "09:00:00"
                timeZone:
                  type: string
                  description: IANA time zone ID
                  example: Asia/Ho_Chi_Minh
                requestedAt:
                  type: string
                  format: date-time
                  description: RFC 3339 instant with explicit offset
                  example: "2026-11-27T02:30:00Z"
                timeoutSeconds:
                  type: integer
                  minimum: 1
                  maximum: 300
                  description: Wait duration in seconds
      responses:
        "201":
          description: Request created successfully
        "422":
          description: Time invalid under business rules
~~~

In OpenAPI/JSON Schema, `format: date` and `format: date-time` describe structure per standards; **do not assume every validator enforces `format`** merely because it is declared. Verify tool behavior and add actual validation for valid calendar dates, existing zones, DST, string lengths, past deadlines, and business rules.

Note: `format: date-time` normally corresponds to RFC 3339 with offset; an **offsetless local date-time** needs a separate schema/interpretation and must not be mixed into an instant field.

### 9.3. Duration String or Seconds?

Both designs can be valid:

~~~json
{
  "cooldownDuration": "PT45M"
}
~~~

~~~json
{
  "cooldownSeconds": 2700
}
~~~

If choosing ISO 8601 duration strings, publish the **supported subset** (are months/years allowed, fractional seconds, negative values?). If choosing a number, include the unit in the field name and set explicit bounds. Avoid supporting unnecessary variants that lead parsers and clients to diverge.

## 10. Dates and Times in HTTP Headers Differ from JSON Fields

Certain HTTP metadata headers have their own date-time rules. Example:

~~~http
HTTP/1.1 200 OK
Date: Fri, 27 Nov 2026 09:00:00 GMT
Last-Modified: Thu, 26 Nov 2026 18:00:00 GMT
Expires: Fri, 27 Nov 2026 09:05:00 GMT
ETag: "catalog-v42"
Cache-Control: public, max-age=300
~~~

Headers like `Date`, `Last-Modified`, and `Expires` use **HTTP-date**, commonly generated in **IMF-fixdate** format per RFC 9110, not RFC 3339 values like a JSON `createdAt` field.

### 10.1. `Retry-After` Has Two Forms

Under HTTP semantics, `Retry-After` can be a **delay in seconds** or an **HTTP-date**:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
~~~

or:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Fri, 27 Nov 2026 09:01:00 GMT
~~~

Clients must distinguish both forms per the specification; **`30` in this header means seconds**, not milliseconds or an epoch timestamp. For 429/503 responses and multi-party systems, apply retry limits, exponential backoff, and jitter to prevent overload.

### 10.2. `If-Modified-Since` and Caching

A conditional GET can use `If-Modified-Since` with an **HTTP-date**, not a JSON timestamp:

~~~http
GET /v1/catalog HTTP/1.1
If-Modified-Since: Thu, 26 Nov 2026 18:00:00 GMT
~~~

The server may return `304 Not Modified` when the condition holds. For caching, `ETag`/`If-None-Match` is usually stronger than the one-second resolution of `Last-Modified`. Never confuse **HTTP Date headers**, **business calendar dates**, and **RFC 3339 JSON instants** merely because all contain dates and times.

## 11. Edge Cases: Date, Month, Year Boundaries, and Precision

### 11.1. Day Rollover Across Different Time Zones

The instant `2026-11-27T23:30:00Z` in `Asia/Ho_Chi_Minh` corresponds to **06:30 on 2026-11-28**. If a product team uses the UTC date to count “today's orders” while stores operate on local dates, reports can be off by a day.

The contract must define “business day” based on the **business zone**, rather than calling `date(instantUTC)` out of habit.

### 11.2. Leap Years and End-of-Month Dates

Test suites should check that `2024-02-29` is valid, `2026-02-29` is invalid, and `2026-04-31` is invalid. Month-addition rules for days 29/30/31 must be specified, especially for recurring billing.

### 11.3. Equal Endpoints and Half-Open Intervals

If an API filters history from `from` to `to`, specify:

- Both endpoints inclusive `[from, to]`?
- Start inclusive only `[from, to)`?
- Is `from == to` allowed?
- Is precision seconds, milliseconds, or microseconds?

A **half-open** interval `[start, end)` is usually convenient for joining adjacent time windows without double-counting boundary events.

### 11.4. Leap Seconds and Strict Parsers

Some RFC 3339-based formats include rules for **leap seconds**. Many libraries do not support second `60`; the server should not arbitrarily accept and silently normalize it. The contract should decide how inputs like `23:59:60` are handled and distinguish them from syntax/invalid-value errors. Do not leave business behavior to an arbitrary parser.

### 11.5. Differing Precisions

One system stores `2026-11-27T02:30:00.123456Z`, while another stores only down to milliseconds or seconds. Truncating fractional seconds can alter the order of close events, change comparison outcomes, or break signatures. State the **precision the API accepts/returns/stores**, rounding or truncation rules, and consistent formatting.

### 11.6. Distant Dates or Pre-Unix-Epoch Dates

Some environments use 32-bit integers for Unix seconds and hit limits around the year 2038; other runtimes support wider year ranges. Do not assume all clients support the same year span. Test historical dates, far-future dates, and pre-1970 data if the domain requires them.

## 12. Security, TTL, Tokens, and Distributed Clocks

Dates and times can determine **access rights and business side effects**, so validate them carefully.

### 12.1. Token Expiration Is Not a Calendar Date

Time claims in JWTs such as `exp`, `nbf`, and `iat` use **NumericDate**, which is seconds since the Unix epoch per the JWT specification. **Do not treat them as milliseconds** merely because a frontend library typically uses milliseconds.

Example:

~~~json
{
  "sub": "partner-a",
  "iat": 1795746600,
  "exp": 1795750200
}
~~~

These numbers illustrate a one-hour token lifetime, **not a complete JWT or a pattern to trust blindly**. The server must verify signature, issuer, audience, scopes, and expiration policy. A small clock-skew tolerance may be applied per policy, but never ignore `exp` because a client sent another timestamp.

### 12.2. Use the Right Clock for Each Question

- **Instant/UTC clock:** useful for recording when an event occurred and comparing against expiration times.
- **Monotonic clock:** suited for measuring **elapsed duration** within a single process (timeouts, latency), as it cannot jump backward/forward from system clock adjustments like a wall clock. Never exchange monotonic values as timestamps across machines.
- **Local calendar clock:** suited for store opening hours, business days, and zone-based recurring schedules.

If measuring request duration by subtracting `Date.now()` at start and end, system clock adjustments can produce anomalous results. When the runtime provides a monotonic clock, prefer it for elapsed time.

### 12.3. Do Not Trust Client Time for Authorization or Ordering

A client can send `submittedAt`, yet the server should not rely solely on this value to decide “still within payment window” or “eligible for discount”. Use **trusted server time**, transactions/versions, or an agreed business time source. Audits can store both `clientReportedAt` and `serverReceivedAt` for reconciliation, each with its own defined meaning.

### 12.4. Retries, Idempotency, and Time Windows

If an idempotency key has a 24-hour TTL, publish whether that means **24 exact hours** or until the **next calendar day**. If a client retries the exact same operation after a timeout once the TTL window has expired, the API may process it as a duplicate. Thus, retention duration of idempotency keys, identifier scope, and result lookup rules are part of the reliability contract.

## 13. Data Validation and Error Design for Temporal Fields

An invalid request needs a clear error instead of silently shifting times or applying the server's timezone.

Example client request:

~~~http
POST /v1/appointments HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "localDateTime": "2026-03-08T02:30:00",
  "timeZone": "America/New_York"
}
~~~

If the API disallows times falling inside a DST gap, an illustrative response is:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/nonexistent-local-time",
  "title": "Invalid local time",
  "status": 422,
  "detail": "Time 02:30 does not exist in the selected time zone on this date.",
  "code": "NONEXISTENT_LOCAL_TIME",
  "field": "localDateTime"
}
~~~

`code` and `field` are **extension fields defined by the illustrative API**; RFC 9457 does not guarantee every server uses the same error code catalog.

Error cases to distinguish:

| Case | Handling |
| --- | --- |
| `2026-02-29` does not exist | Calendar date validation error |
| Instant missing offset when required by contract | Format/schema error |
| Unsupported zone ID | Zone validation error |
| Local time falls in DST gap | Reject or apply published shifting policy |
| Local time falls in DST overlap | Require offset disambiguation or apply published policy |
| `durationSeconds` negative or too large | Bounds/semantics error |
| `validUntil` before `validFrom` | Cross-field relationship error |
| Epoch seconds interpreted as milliseconds | Contract/serialization bug; prevent with explicit types and names |
| Deadline in the past | Possibly business error, depending on operation |
| Timezone lookup system unavailable | Handle as system error; do not fall back to UTC to “keep going” |

Depending on the contract, syntactic errors can use `400 Bad Request`, syntactically valid but semantically invalid inputs can use `422 Unprocessable Content`, and state conflicts can use `409 Conflict`. The API must choose and document these distinctions rather than relying on mutable message strings.

## 14. Compatibility and Storage Across Multiple Systems

### 14.1. Changes That Easily Break Clients

| Change | Risk |
| --- | --- |
| `createdAt` from epoch seconds to milliseconds | Instant shifts by a factor of 1000 |
| Date-only to midnight UTC timestamp | Users in other zones may see the wrong date |
| Offsetless timestamp changed to include offset | Legacy parsers or local-time assumptions break |
| Changing field from seconds to ISO 8601 duration string | Old clients fail to parse |
| Changing precision from seconds to microseconds | Parsers or databases may truncate or alter ordering |
| Changing zone used for “business day” | Reports and deadlines shift |
| Adding DST gap/overlap handling rules | Scheduled appointments may shift instants |
| Changing inclusive end to exclusive end | Filtered queries miss or duplicate boundary records |

When changing a representation, treat it as a **contract change**: publish a new field, keep the old field during a transition period if needed, reconcile real data, test old clients, and schedule migration. **Do not merely rename a field** while keeping values under an old meaning if the underlying temporal type has changed.

### 14.2. Databases and Applications May Interpret Timestamps Differently

Database management systems use type names like `timestamp`, `datetime`, `timestamp with time zone`, or `timestamp without time zone`, yet **exact semantics vary by DBMS**. For instance, instant-storing types and local-date-time types differ; some DBs store a normalized instant without keeping the original IANA zone name.

Do not assume “a column with `timezone` in its name” preserves both `America/New_York` and the local-hour intent. Verify the driver, ORM, column type, read/write behavior, and zone conversions in your actual stack. For critical appointments, you may need to store **instant + timeZone + original local time**, depending on the domain.

### 14.3. Serialization Should Be Consistent

Specify choices such as:

- Are JSON instants returned in UTC `Z` or preserving the source offset?
- Are fractional seconds allowed? At most how many digits?
- Are lowercase `t`/`z` accepted in input even if output normalizes to `T`/`Z`?
- Are seconds mandatory in local times?
- How are two timestamps with different offsets compared?
- After parsing input, does the system echo the original string or serialize in canonical form?

The contract should state the **canonical output format** while defining input acceptance rules to prevent different parsers from diverging.

## 15. End-to-End Scenario: Scheduling Delivery Across Multiple Countries

System A sells in Vietnam and the US; system B handles delivery. A sends a request “deliver at 09:00 local time tomorrow”. If B only receives:

~~~json
{
  "deliveryAt": "2026-11-28T09:00:00"
}
~~~

that is insufficient to determine an instant. Server B must not interpret the value in its data center's time zone.

### 15.1. Proposed Contract

~~~json
{
  "orderId": "ord-501",
  "deliveryDate": "2026-11-28",
  "deliveryLocalTime": "09:00:00",
  "deliveryTimeZone": "Asia/Ho_Chi_Minh",
  "estimatedServiceDurationSeconds": 1800
}
~~~

B processes:

1. Validate that the date exists, the time is valid, and the zone is supported.
2. Authorize schedule creation for the order and location.
3. Check DST gaps/overlaps; apply the published policy.
4. Compute the instant from date + time + zone + policy.
5. Check slot availability, business conflicts, and lead-time limits.
6. Return the settled instant while preserving local-time context if needed for display/reconciliation.

Illustrative response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/deliveries/dlv-801

{
  "deliveryId": "dlv-801",
  "deliveryDate": "2026-11-28",
  "deliveryLocalTime": "09:00:00",
  "deliveryTimeZone": "Asia/Ho_Chi_Minh",
  "scheduledAt": "2026-11-28T02:00:00Z",
  "estimatedServiceDurationSeconds": 1800
}
~~~

**Note:** instants are resolved using the zone rules applicable on that date. When A expands to stores in DST regions, test both nonexistent and repeated hours.

### 15.2. Why Not Send Only an Offset?

If a recurring schedule says “deliver every Monday at 09:00 New York time”, this week's offset cannot serve as the rule for every week. You need the zone along with the recurrence rule, and optionally start date, end date, holidays, and clock-change policy.

### 15.3. Why Not Send Only a UTC Instant?

If specifying a **single settled delivery**, a UTC `scheduledAt` may suffice for execution. Yet if business logic requires preserving “09:00 store time” when a schedule shifts to next week, you also need the **local schedule intent**. Depending on the use case, store both and declare which field is the source of truth.

### 15.4. Acceptance Criteria

| Test | Expected Result |
| --- | --- |
| String `2026-11-28` for `deliveryDate` | Parsed as date-only, does not shift date due to UTC |
| `2026-11-27T09:30:00+07:00` | Equivalent to instant `2026-11-27T02:30:00Z` |
| `2026-02-29` | Rejected because date does not exist |
| New York local time in DST gap | Rejected or handled per documented policy, never silently guessed |
| New York local time in DST overlap | Selects exact instant per offset/policy |
| Duration `1800` seconds | Interpreted as 30 actual minutes, not 1800 milliseconds |
| Half-open interval `[start,end)` | Event exactly at `end` does not belong to the preceding interval |
| Transaction crossing UTC midnight | Business day uses published zone |
| Incorrect client clock | Does not bypass auth/expiration checks using client time alone |
| High-precision timestamp string | Rounded/truncated per published rules |

## 16. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| “Date-only is midnight UTC.” | Date-only is a calendar date, with no inherent instant |
| “Time zone and UTC offset are the same.” | An offset is just a difference at one instant; a zone holds time rules |
| “Having `Z` means the user's time.” | `Z` is UTC; convert to the appropriate display zone |
| “A local date-time always converts to one exact instant.” | DST can create gaps or overlaps |
| “Every day is always 24 hours long.” | Calendar days in some zones can be 23 or 25 hours due to DST |
| “One month equals 30 days.” | Calendar months vary in length |
| “Unix timestamps don't need units specified.” | Seconds/milliseconds/microseconds are easily confused |
| “JSON number represents all 64-bit integers accurately.” | Many runtimes use `double` floats with safe-integer limits |
| “A date string matching regex is a valid date.” | Must validate calendar existence, leap years, and range |
| “JWT `exp` uses JavaScript milliseconds.” | `NumericDate` uses seconds per JWT spec |
| “If a DB stores `timestamp`, it keeps the IANA zone.” | Depends on data type and DBMS; never assume |
| “More fractional digits mean a more accurate clock.” | Serialization resolution differs from clock accuracy |
| “Client time is enough to enforce deadlines.” | Need trusted time sources and server rules |
| “Changing epoch seconds to ISO string is just cosmetic.” | Can break schemas, clients, and semantics if misconverted |
| “`Retry-After: 30` is a timestamp.” | It is delta-seconds, i.e., wait 30 seconds |

## 17. Self-Check Questions

**Question 1.** What UTC instant does `2026-11-27T09:30:00+07:00` correspond to?

**Answer:** `2026-11-27T02:30:00Z`. Offset `+07:00` means the local clock is seven hours ahead of UTC.

**Question 2.** Should birth date `1998-02-15` be stored as a calendar date or a midnight UTC instant?

**Answer:** Calendar date. Converting to midnight UTC easily shifts the date when displayed in other zones.

**Question 3.** Can a recurring schedule “09:00 every Monday in New York” store a single `-05:00` offset year-round?

**Answer:** No. Store the `America/New_York` zone and recurrence rule, because the offset changes with DST.

**Question 4.** Do `P1M` and `PT1M` both mean one minute?

**Answer:** No. `P1M` is one month in the calendar-date section, whereas `PT1M` is one minute.

**Question 5.** When a store needs an exact 24-hour TTL, should it add one calendar day or 86,400 seconds?

**Answer:** Use an elapsed duration of 86,400 seconds (or an expiration instant derived from it) if the contract truly requires 24 exact hours.

**Question 6.** Local time `2026-11-01T01:30` in `America/New_York` maps to two instants. What should the API do?

**Answer:** Require an offset or apply a published disambiguation policy for repeated hours rather than picking arbitrarily.

**Question 7.** A partner sends `createdAt: 1795746600000`, while the API expects seconds. Should it guess based on digit count?

**Answer:** No. Use field names, types, and units from the contract and validation. Milliseconds interpreted as seconds cause severe shifts.

**Question 8.** An API returns `Retry-After: Fri, 27 Nov 2026 09:01:00 GMT` and JSON `expiresAt: "2026-11-27T09:01:00Z"`. Do the two fields use the same format?

**Answer:** No. The header uses **HTTP-date**, while JSON uses an RFC 3339 string. They may represent the same instant, yet their syntax differs.

## 18. Temporal Data Design Checklist

- [ ] Each field is clearly classified: **date-only, local time, local date-time, instant, duration, or period**.
- [ ] Timestamps denoting instants carry an **explicit offset** or use UTC `Z`.
- [ ] Date-only fields are never silently converted to UTC midnight.
- [ ] Local-time schedules include an **IANA time zone ID** and DST policy.
- [ ] Handling for **nonexistent hours, repeated hours**, and calendar-rule changes is defined.
- [ ] For numeric epochs, **unit and precision** appear in names, schemas, and contracts.
- [ ] Values do not exceed exact integer limits of involved runtimes.
- [ ] Durations and calendar periods are distinguished, especially **P1D/PT24H** and **P1M/PT1M**.
- [ ] Deadlines, validity windows, and filter ranges have clear **inclusive/exclusive** conventions.
- [ ] End-of-month dates, leap days, and year boundaries are tested.
- [ ] Invalid inputs are parsed strictly; server default timezone is never substituted for missing input.
- [ ] OpenAPI/schemas document appropriate formats; the server **enforces actual validation**.
- [ ] **HTTP-date headers** are distinguished from JSON RFC 3339; both `Retry-After` forms are handled.
- [ ] TTL, token expiration, idempotency windows, and clock skew follow consistent policies.
- [ ] Monotonic clocks are used for in-process elapsed time where appropriate.
- [ ] Local clock intent is preserved when business needs require it, not solely UTC instants.
- [ ] Changes to format, precision, offset, or zone policies are tested as **contract compatibility changes**.

## 19. Conclusion

**“Date”, “time”, “instant”, and “duration” are not interchangeable.** Date-only answers the calendar date question; local time and time zone describe local wall-clock time; an instant pinpoints a moment on the timeline; a duration measures elapsed time; a calendar period expresses calendar-based progression.

A reliable integration API must document **format, offset/zone, unit, precision, interval boundaries, DST rules, and error handling**. For past events, UTC instants are usually convenient for auditing and exchange. For future appointments or recurring activities, retain the **IANA zone and local-time intent** where needed. For timeouts/TTLs, use **actual elapsed duration** and appropriate clock mechanisms. When these semantics are reflected in schemas and examples, systems can interoperate accurately across differing programming languages, deployment regions, and time rules.

**Reference standards:** RFC 3339 (*Date and Time on the Internet: Timestamps*); ISO 8601 (date, time, and duration representations); RFC 9110 (*HTTP Semantics*, HTTP-date and Retry-After); RFC 7519 (*JSON Web Token*, NumericDate); OpenAPI Specification 3.1/JSON Schema; IANA Time Zone Database. Illustrative fields, URIs, errors, and policies in this lesson must be verified against actual API contracts.
