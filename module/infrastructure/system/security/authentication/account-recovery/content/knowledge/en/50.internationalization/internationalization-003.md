# Localized date handling — Handling dates and times by language and time zone

In an account recovery flow, a message such as "Link expires at 09:10" is useful only when the user understands which date and which time zone it refers to. The recipient may be traveling, using a Vietnamese UI on a device located in another country, or reading the email hours later.

This lesson belongs to the SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY module. The goal is to present time clearly during password, MFA, passkey, and authenticator device recovery while keeping security decisions on the server. The lifetimes and APIs in this article are design examples, not universal parameters for every system.

## 1. Four concepts to separate

| Concept | Question answered | Example |
| --- | --- | --- |
| Instant (absolute point in time) | At what point on the timeline did the event occur? | `2026-11-23T02:10:00Z` |
| Time zone | What civil time does that point correspond to in a region? | `Asia/Ho_Chi_Minh` |
| Locale (language and regional conventions) | How are dates, months, and times written? | `vi-VN`, `en-US` |
| Duration | How far apart are two points in time? | 10 minutes |

In Java, `Instant` represents a point on the timeline. This is the appropriate type for modeling issuance or expiration timestamps. [Oracle: Instant](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Instant.html)

For example, the same instant `2026-11-23T02:10:00Z` can be presented under the following fixed offsets:

| Display offset | Corresponding time |
| --- | --- |
| UTC | 02:10 on 23/11/2026 |
| UTC+07:00 | 09:10 on 23/11/2026 |
| UTC−05:00 | 21:10 on 22/11/2026 |

This table uses fixed offsets to clarify the conversion; it does not describe year-round transition rules for a geographical region.

Three foundational rules:

1. Changing locale does not change the expiration instant.
2. Changing time zone only changes how the instant is viewed; it does not grant extra usage time.
3. Localized strings are for human reading and must never be used as input for token validation.

## 2. Locale is not time zone

A user may select Vietnamese while living in Paris. A user in Vietnam may also select an English interface.

Therefore, do not make the following inferences:

- `vi-VN` always means `Asia/Ho_Chi_Minh`.
- An email domain suffix or phone number is enough to determine the current time zone.
- Browser language determines local time.
- The server's default time zone is the recipient's time zone.

In this article's design example, display choices are resolved independently:

| Information | Illustrative priority order |
| --- | --- |
| Locale | Saved preference → supported browser language → product default locale |
| Time zone | Saved preference → hint from current device → explicitly labeled UTC |

Device hints serve display purposes only. They do not prove physical location or account ownership, nor do they automatically update the user profile.

`ZoneId` distinguishes fixed offsets from regions with transition rules. A region ID such as `Europe/Paris` can have different offsets at different times. [Oracle: ZoneId](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZoneId.html)

Avoid abbreviations like `CST` when precision is required. Full labels or the region ID alongside the offset at the displayed instant help users and support staff cross-reference more easily.

## 3. Timing contract for the recovery flow

Before formatting, define the meaning of each data field.

| Field | Meaning | Authoritative source |
| --- | --- | --- |
| `issuedAt` | Time the server issued the request or secret | Backend |
| `expiresAt` | End of validity | Backend and recovery policy |
| `serverNow` | Time the server generated the current response | Backend |
| `resendAvailableAt` | Earliest time a resend can be requested under current state | Backend |
| `displayLocale` | Presentation conventions | Supported UI selection |
| `displayTimeZone` | Display time zone | Valid UI selection |

`serverNow` must be sampled fresh for the response; it is not a copy of `issuedAt` from an earlier issuance.

Illustrative API response:

```json
{
  "issuedAt": "2026-11-23T02:00:00Z",
  "expiresAt": "2026-11-23T02:10:00Z",
  "serverNow": "2026-11-23T02:00:05Z",
  "resendAvailableAt": "2026-11-23T02:00:30Z"
}
```

The example's contract uses UTC timestamps with `Z` and fractional seconds up to millisecond precision. Epoch numbers, if used instead of strings, must explicitly state whether the unit is seconds or milliseconds.

RFC 3339 is an Internet profile of ISO 8601 for timestamps. Not every date-like string should be treated as a contract-compliant timestamp. [RFC 3339](https://www.rfc-editor.org/rfc/rfc3339.html)

Error-prone representations:

```text
23/11/2026 09:10
11/23/2026 09:10
2026-11-23T09:10:00
```

The first two lines depend on regional reading conventions. The last line lacks an offset and thus does not identify a global instant.

The contract should also specify:

- Storage and comparison precision must be consistent between the application and the database.
- Do not truncate sub-second precision in one layer and then use the truncated value to extend validity.
- Do not expose account-specific expiration times or private state over a public endpoint before an appropriate context exists.
- A read-only status request must not regenerate `expiresAt` as "now plus lifetime".
- Expired, consumed, or revoked records must still be handled according to transaction state.

Do not embed deadlines into translation strings and try to parse them back out. For example, "Expires at {deadline}" belongs in language resources; `deadline` is formatted from canonical timing data.

## 4. Evaluating validity with absolute instants in Java

Suppose the illustrative policy for a token type is 10 minutes. The valid window is expressed as:

```text
issuedAt <= now < expiresAt
```

The `expiresAt` boundary is an exclusive upper bound. At that exact instant, the token is no longer within its valid window.

The following Java example models only timing data:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Objects;

public final class RecoveryTimePolicy {
    private final Clock clock;
    private final Duration lifetime;

    public RecoveryTimePolicy(Clock clock, Duration lifetime) {
        this.clock = Objects.requireNonNull(clock);
        this.lifetime = Objects.requireNonNull(lifetime);

        if (lifetime.isZero() || lifetime.isNegative()) {
            throw new IllegalArgumentException("Lifetime must be positive");
        }
    }

    public record Lifetime(Instant issuedAt, Instant expiresAt) {
    }

    public Lifetime issueLifetime() {
        Instant issuedAt = clock.instant()
                .truncatedTo(ChronoUnit.MILLIS);
        Instant expiresAt = issuedAt.plus(lifetime);
        return new Lifetime(issuedAt, expiresAt);
    }

    public boolean isWithinLifetime(Lifetime storedLifetime) {
        Instant now = clock.instant();
        return !now.isBefore(storedLifetime.issuedAt())
                && now.isBefore(storedLifetime.expiresAt());
    }
}
```

Illustrative initialization:

```java
RecoveryTimePolicy timePolicy = new RecoveryTimePolicy(
        Clock.systemUTC(),
        Duration.ofMinutes(10)
);
```

In this example, the lifetime configuration should be an integer number of milliseconds within product policy bounds. `issueLifetime()` is called only upon actual issuance; the result must be attached to the persisted transaction record. Do not call that method again each time a user opens an email or reloads the page.

`Clock` allows injecting a time source into components rather than having each component read time in its own way. However, this abstraction does not guarantee server clock accuracy by itself. [Oracle: Clock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Clock.html)

`isWithinLifetime` checks only the time condition. It does not verify secrets, ownership, attempt counts, consumed state, or risk level. Checking and consuming tokens must also maintain consistency under concurrent requests.

Do not replace the comparison above with:

```java
// Wrong design direction: values depend on display formatting and lose instant semantics.
String nowText = java.time.LocalDateTime.now().toString();
boolean accepted = nowText.compareTo(userVisibleDeadline) < 0;
```

Also do not take `LocalDate.now()` and let a token live until the end of the day. "Ten minutes from issuance" and "until the end of the local calendar day" are two different policies.

## 5. Formatting deadlines on the backend

The backend often needs to format timestamps for emails, SMS, or support documentation. Pass explicit locale and time zone instead of relying on the host machine's default settings.

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.chrono.IsoChronology;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Locale;

public final class RecoveryDeadlineText {
    public static String format(
            Instant expiresAt,
            Locale locale,
            ZoneId displayZone
    ) {
        DateTimeFormatter formatter =
                DateTimeFormatter.ofLocalizedDateTime(
                        FormatStyle.MEDIUM,
                        FormatStyle.MEDIUM
                )
                .withLocale(locale)
                .withChronology(IsoChronology.INSTANCE)
                .withZone(displayZone);

        ZoneOffset offset = displayZone.getRules().getOffset(expiresAt);
        String offsetLabel = offset.equals(ZoneOffset.UTC)
                ? "UTC"
                : "UTC" + offset.getId();

        return formatter.format(expiresAt)
                + " (" + displayZone.getId()
                + ", " + offsetLabel + ")";
    }
}
```

Example usage:

```java
String deadline = RecoveryDeadlineText.format(
        Instant.parse("2026-11-23T02:10:00Z"),
        Locale.forLanguageTag("vi-VN"),
        ZoneId.of("Asia/Ho_Chi_Minh")
);
```

In this approach, the product selects the ISO/Gregorian calendar for security notifications. That is an intentional design choice, not an assumption that every locale uses the same calendar system.

The formatter supports locale, chronology, and zone independently. When using patterns, distinguish `u` from `y` and `Y`, and `M` from `m`. For example, `Y` is week-based year, whereas `m` is minute. [Oracle: DateTimeFormatter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html)

If a fixed pattern must be used for operational tooling, a clear option is:

```text
uuuu-MM-dd HH:mm:ss XXX
```

This pattern serves fixed operational tool cases and does not automatically replace localization across user interfaces.

Regarding display choices:

- Use month names when numeric-only date strings could cause confusion.
- Recovery notices should include the full date when an event could span midnight.
- Keep the time zone near the deadline rather than hiding it only in a settings page.
- The offset must be resolved at `expiresAt`, not assumed to be the offset active at send time.
- Punctuation and component order may vary across runtimes or locale data; do not use formatted strings as identifiers or comparison keys.

## 6. Formatting in the browser with Intl

The browser receives canonical timestamps and generates display strings according to user preferences. Never pass translated strings into `Date.parse`.

The example below assumes `expiresAt` already conforms to the API's UTC contract. Checking for `Invalid Date` on the client is only a display safeguard and does not replace server-side validation.

```javascript
const supportedLocales = new Set(["vi-VN", "en-US", "en-GB"]);

function formatRecoveryDeadline(expiresAt, requestedLocale, requestedZone) {
  const instant = new Date(expiresAt);

  if (Number.isNaN(instant.getTime())) {
    throw new Error("Invalid recovery timestamp");
  }

  const localeCandidates = supportedLocales.has(requestedLocale)
    ? [requestedLocale, "vi-VN", "en"]
    : ["vi-VN", "en"];

  const options = {
    dateStyle: "long",
    timeStyle: "long",
    calendar: "gregory"
  };

  let formatter;

  try {
    formatter = new Intl.DateTimeFormat(localeCandidates, {
      ...options,
      timeZone: requestedZone || "UTC"
    });
  } catch (error) {
    if (!(error instanceof RangeError)) {
      throw error;
    }

    formatter = new Intl.DateTimeFormat(localeCandidates, {
      ...options,
      timeZone: "UTC"
    });
  }

  const resolved = formatter.resolvedOptions();

  return {
    text: formatter.format(instant),
    timeZone: resolved.timeZone,
    locale: resolved.locale
  };
}
```

When falling back to UTC, the function returns the actual time zone used. The UI must display that label instead of continuing to print the requested time zone that the runtime rejected.

`Intl.DateTimeFormat` supports language-aware formatting and time options. `resolvedOptions()` reveals the options resolved when creating the formatter. [MDN: Intl.DateTimeFormat](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Intl/DateTimeFormat)

HTML example and content binding:

```html
<p>
  Link valid until:
  <time id="deadline"></time>
  <span id="deadline-zone"></span>
</p>
```

```javascript
const expiresAt = "2026-11-23T02:10:00Z";
const displayed = formatRecoveryDeadline(
  expiresAt,
  "vi-VN",
  "Asia/Ho_Chi_Minh"
);

const timeElement = document.querySelector("#deadline");
timeElement.dateTime = expiresAt;
timeElement.textContent = displayed.text;

document.querySelector("#deadline-zone").textContent =
  " — " + displayed.timeZone;
```

`<time datetime="…">` preserves a machine-readable representation alongside human-readable text. It does not automatically convert or translate dates and times. [WHATWG: The time element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-time-element)

Changing locale or time zone only requires reformatting the same `expiresAt`. Never call a token-issuance endpoint just to change presentation.

If date/time parts must be split for custom UI layout, use an appropriate API such as `formatToParts`. Never `split("/")` or split on commas because separators vary across locales.

## 7. Countdown timers are only UI estimates

Absolute and relative messages complement each other:

```text
Link valid until 09:10 on November 23, 2026, UTC+07:00.
About 8 minutes remaining based on the latest server update.
```

The first sentence helps cross-reference emails and event history. The second reduces the need for mental arithmetic.

Never use the device clock as an authorization source. If a user sets their computer clock back by one hour, token validity must still be decided by the backend.

Example estimation based on `serverNow` and elapsed time on the page:

```javascript
function createRemainingEstimate(serverNow, expiresAt) {
  const serverMillis = Date.parse(serverNow);
  const expiresMillis = Date.parse(expiresAt);

  if (!Number.isFinite(serverMillis) || !Number.isFinite(expiresMillis)) {
    throw new Error("Invalid timing response");
  }

  const receivedAt = performance.now();

  return function remainingSeconds() {
    const elapsedMillis = performance.now() - receivedAt;
    const estimatedMillis = expiresMillis - serverMillis - elapsedMillis;

    return Math.max(0, Math.ceil(estimatedMillis / 1000));
  };
}
```

This is a UI-side estimate. Latency between when the server generated the response and when the page received it can make the remaining count appear larger than reality. When a tab or device sleeps and resumes, fetch fresh state if needed rather than treating stale values as authoritative.

Product conventions for this example:

- On each update, recompute from recorded timestamps; do not just decrement a `seconds` variable by one.
- Do not announce updates to screen readers every second.
- Do not display negative numbers once a code has expired.
- When the timer reaches zero, inform the user that validity may have ended and provide next actions.
- When the user submits, the backend re-checks; remaining seconds on the page are not proof that the token is still valid.
- When formatting relative durations across languages, use proper unit and pluralization mechanisms instead of concatenating strings using one language's grammar.

A button enabled according to the UI timer can still be rejected by the server due to rate limits or state changes. The UI must explain that new response.

## 8. DST: a local day is not always 24 hours

In regions with Daylight Saving Time transitions, civil time can skip forward or repeat an interval. Therefore, "add one calendar day locally" and "add exactly 24 elapsed hours" do not always yield the same result.

For tokens with lifetimes measured in minutes, the consistent expression is:

```java
Instant expiresAt = issuedAt.plus(Duration.ofMinutes(10));
```

Do not convert to local date-time, add minutes, and discard zone information. If there is a separate policy such as "process only after 09:00 on the next business day", that is a calendar rule that must be modeled independently.

Most recovery screens do not require users to enter deadlines. If a support tool allows entering a local time, three cases must be handled:

| Valid offsets count | Meaning | Recommended behavior |
| --- | --- | --- |
| 0 | Time falls in a skipped gap | Require selecting a valid time; do not silently adjust |
| 1 | Time is uniquely determined | Convert to instant |
| 2 | Time falls in a repeated overlap | Require clarifying the occurrence or offset |

`ZoneRules.getValidOffsets` provides the valid offsets for a `LocalDateTime`, allowing detection of these cases. [Oracle: ZoneRules](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/zone/ZoneRules.html)

Example function for internal tools that accepts only unambiguous times:

```java
import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

static Instant resolveUnambiguous(
        LocalDateTime localDateTime,
        ZoneId zone
) {
    List<ZoneOffset> offsets = zone.getRules()
            .getValidOffsets(localDateTime);

    if (offsets.size() != 1) {
        throw new DateTimeException(
                "Choose an unambiguous local time or specify an offset"
        );
    }

    return localDateTime.toInstant(offsets.get(0));
}
```

This is one approach that rejects ambiguous input, not the only policy. If a system allows choosing an offset during a repeated hour, it must verify that the chosen offset is actually valid for that zone and input time.

When time zone data differs across runtimes, formatting may diverge for certain regions or transition dates. Systems should manage time zone data versions; validity checks still rely on stored instants.

## 9. Date-only values are different from timestamps

Not every field containing a date should be shifted across time zones.

| Data | Appropriate semantic type |
| --- | --- |
| Time instructions were sent | Instant |
| Time MFA was re-enrolled | Instant |
| Token deadline | Instant |
| Profile birth date, if truly needed | Calendar date without time |
| Support appointment at a physical location | Local date-time with zone and resolution rules |

For example, the date `1990-04-03` should not shift to the previous day simply because a browser is in another time zone. For pure calendar dates, store and transmit using a date-only contract; do not coerce them into "UTC midnight" and render them as timestamps.

If a form genuinely requires a local date:

- Indicate the day, month, and year order with a clear example.
- Parse according to a defined format rather than guessing multiple patterns for the same string.
- Reject non-existent dates; never silently coerce "April 31" into another date.
- For non-Gregorian calendars, clarify the calendar at input and how conversion works.
- Never use an easily discoverable date such as a birth date as sole proof to grant recovery access.

For normal workflows, users should not have to retype an expiration timestamp to prove account ownership. Timestamps are notification context, not possession secrets.

## 10. Email content and security notifications

Emails may be read multiple times, forwarded to support, or opened on devices in different time zones. Therefore, include sufficient context directly inside the message.

Illustrative content template:

```text
You requested to recover account access.

These instructions are valid until:
[localized date and time] ([time zone/offset used]).

If you did not submit this request, follow the account protection instructions.
```

Content choices that should stay consistent:

- Use absolute timestamps for emails; "10 minutes left" becomes wrong when read late.
- State "from issuance" when mentioning duration, so it does not imply the timer starts when the email is opened.
- Never use "today" or "tomorrow" as the sole time reference.
- When a delay/cooldown applies, distinguish "eligible to continue from…" from "request valid until…".
- If the deadline crosses midnight, display the actual calendar date of the deadline after zone conversion.
- When falling back to UTC, state UTC explicitly rather than leaving users to guess.
- Translations change wording, not validity windows.

For users who need more time, the product can provide a mechanism to request new instructions or an authorized support workflow. Localizing notifications does not automatically extend tokens, bypass session controls, or reduce identity verification requirements.

## 11. Operations, data, and privacy

Dates and times also appear in logs and support agent dashboards. Two people looking at different time zones may think they are discussing two different requests.

One way to organize timing information:

| Usage site | Preferred representation in this design |
| --- | --- |
| Transaction record | Instant and separate status field |
| Inter-component API | Canonical timestamp with explicit unit and precision |
| Technical logs | UTC timestamp with secret-free correlation data |
| User interface | Date and time in selected locale and zone, with labels |
| Support dashboard | Displays user-facing time alongside UTC value for cross-reference |

Never log tokens, backup codes, or full recovery links merely to locate events by time. Locale and time zone can also reflect user preferences or context; collect and store them only according to actual need.

In multi-server systems:

- Clocks across components must be managed and monitored.
- A unified UTC convention does not mean every machine is accurately synchronized.
- If clock skew tolerance exists, policy must specify the scope; do not add extra buffer at every layer.
- The time source used for token consumption must be defined, avoiding unintended discrepancies between application clocks and database queries.
- Extending, revoking, and consuming tokens are controlled state transitions, not date/time formatting operations.

Locale can affect caching of email templates or display strings. Never place per-request recovery data into a shared cache lacking proper isolation scoping.

## 12. Scenarios to clarify requirements

The table below lists scenarios for product design discussions without assuming a specific formatted string appears identically across all runtimes.

| Scenario | What must remain true |
| --- | --- |
| User switches from Vietnamese to English | `expiresAt` does not change |
| User changes time zone while traveling | Displayed hour and possibly date change; validity does not |
| Device clock is set behind | Backend still enforces expiration |
| Request sent near midnight | Notification shows actual date of deadline in display zone |
| User reads email hours later | Absolute timestamp is present instead of relying solely on "a few minutes left" |
| Region ID unsupported by runtime | Fallback explicitly labels the actual time zone used |
| Transaction arrives exactly at `expiresAt` | Handled according to exclusive upper bound |
| DST transition occurs | Lifetime is not computed via zone-less local time |
| Browser sleeps and resumes | Timing state is refreshed when needed |
| Date-only field | Not shifted across time zones like a timestamp |
| Support agent views another zone | UTC value is available to correlate the same event |
| User reloads page repeatedly | Does not generate additional validity time |

The most important question is: **Which presentation of the same point in time is the user viewing, and which component holds authority to decide validity?** Keeping those two responsibilities distinct enables localization to clarify notifications without altering security boundaries.
