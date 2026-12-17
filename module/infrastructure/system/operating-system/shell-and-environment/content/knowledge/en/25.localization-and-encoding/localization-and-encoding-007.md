# `TZ` and Program Time Zone Selection

## 1. Scenario: Same Machine, Two Commands Display Different Times

On many Unix systems with appropriate time zone data, compare:

```bash
TZ=UTC0 date '+%Y-%m-%d %H:%M:%S %z %Z'
TZ=Asia/Ho_Chi_Minh date '+%Y-%m-%d %H:%M:%S %z %Z'
```

Both commands run seconds apart, so they refer to **the same actual instant** (differing by a second or two in execution time), yet their local-time displays currently differ by **7 hours**. You do not need to change the hardware clock or the entire operating system's time zone to produce this difference.

This is the core of **“`TZ` and Program Time Zone Selection”** in the **Localization and Encoding** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module aims to master command-line environments, quoting, environment variables, I/O streams, pipelines, exit codes, `PATH` configuration, and Bash vs. PowerShell differences for verifiable automation.

After this lesson, you will be able to:

1. Distinguish UTC instants, local civil time, UTC offsets, time zones, and language/locale.
2. Use the `TZ` environment variable on **supporting** systems/runtimes without confusing it with OS time zone configuration.
3. Understand IANA identifiers, POSIX `TZ` notation, and the difference between a fixed offset and DST/historical rules.
4. Read `date` output, compare UTC with local time, and verify where a process obtains time zone rules.
5. Use PowerShell/.NET APIs to select explicit time zones, recognizing `$env:TZ` limitations on Windows and Windows vs. IANA ID differences.
6. Design scripts, schedulers, containers, CI jobs, and logs without relying on an implicit default time zone.
7. Avoid date-rollover bugs, DST gap/fold pitfalls, and unsafe handling of untrusted time zone input.

## 2. Five Concepts That Must Stay Separate

| Concept | Example | Nature |
|---|---|---|
| **Instant** | An event occurring at a specific UTC point | Does not change when viewers switch time zones |
| **UTC** | `2024-11-03T06:30:00Z` | Common reference time scale for data exchange |
| **UTC offset** | `+07:00`, `-05:00` | Shift relative to UTC *at a specific instant* |
| **Time zone** | `Asia/Ho_Chi_Minh`, `America/New_York` | Rule set mapping instants to offsets over time |
| **Locale** | `vi_VN`, `en_US`, `C` | Language presentation, month names, numbers, text classification |

A single time zone can adopt multiple offsets across years, seasons, or historical decrees. **A time zone is not synonymous with a fixed offset number.**

For example, `Asia/Ho_Chi_Minh` currently uses UTC+07:00 without current DST; that **does not prove every historical or future instant forever obeys the exact same rule**.

## 3. Diagram: Instant Stays Fixed, Display Changes

```mermaid
flowchart TD
    I["Instant: 2024-11-03T06:30:00Z"] --> U["Render UTC: 06:30 +00:00"]
    I --> H["Render Asia/Ho_Chi_Minh: 13:30 +07:00"]
    I --> N["Render America/New_York: 01:30 -05:00"]
    T["TZ / runtime config / OS zone"] -. "Selects render rules" .-> H
    T -. "Selects render rules" .-> N
    L["LC_TIME / locale"] -. "Selects text/language format" .-> U
```

All shown values represent the exact same instant. The offset in `America/New_York` is `-05:00` at 06:30 UTC on 2024-11-03 because the autumn transition had already occurred by that instant.

Software should store **instants with clear time-zone/offset semantics** or canonical UTC timestamps for past events, then render in whichever time zone the user requests. Never “convert time” by manually adding 7 or subtracting 5 hours when DST may apply.

## 4. At Which Layer Is the Time Zone Selected?

A program can obtain its time zone through **multiple mechanisms, depending on runtime**:

```mermaid
flowchart TD
    A["App needs to interpret or render time"] --> B{"Explicit zone chosen?"}
    B -->|"Yes"| C["Use app's zone ID / TimeZone object"]
    B -->|"No"| D{"Does runtime inspect TZ?"}
    D -->|"Yes and valid"| E["Rules from TZ + timezone data"]
    D -->|"No / unsupported"| F["Default local zone chosen by OS/runtime"]
    C --> G["Convert instant to civil time"]
    E --> G
    F --> G
    G --> H["Format per app locale/format"]
```

This is a **common selection model**, not a universal precedence table for every library. An application might ignore `TZ` completely, read a zone from its own config file, default to UTC, or cache zone settings at startup.

**The key question is not merely “what is `TZ` set to?” but “which API/runtime is interpreting `TZ`?”**

## 5. System Clock Differs from Time Zone

The system clock tracks elapsed time and the current instant; time zone selection primarily governs **conversion to local calendar/wall-clock display**.

- Changing `TZ` for one command **does not adjust** the system clock.
- Changing the OS time zone **does not change** the current UTC instant or speed up/slow down NTP.
- A file timestamp or epoch count holds the same instant across two zones, while rendered local dates/times differ.
- Altering the system clock to “match logs” is the wrong fix and can break TLS, token expiration, schedulers, and audits.

Also distinguish the **RTC/hardware clock**, NTP/time synchronization, and the **time zone database**. They solve separate problems even when shown together in admin tools.

## 6. UTC Offset: What Do `+` and `-` Mean?

In offset notations like ISO 8601/RFC 3339:

- `2024-06-01T12:00:00+07:00` has local time **7 hours ahead** of UTC.
- `2024-06-01T12:00:00-04:00` has local time **4 hours behind** UTC.
- `2024-06-01T05:00:00Z` is 05:00 UTC, the same instant as 12:00 at `+07:00`.

Mental formula:

```text
local civil time = UTC instant + applicable UTC offset
UTC instant      = local civil time - applicable UTC offset
```

This formula is safe only when the offset **is known for that exact instant**. Converting “01:30 on some date in New York” to UTC requires the date, zone, and DST transition handling.

## 7. What Are IANA Time Zone Identifiers?

Names such as `Asia/Ho_Chi_Minh`, `Europe/Berlin`, and `America/New_York` are **zone IDs** in the IANA Time Zone Database (*tzdb*, also called *zoneinfo*). They reference historical and current civil-time rules for those regions.

| ID | Example purpose |
|---|---|
| `Etc/UTC` or `UTC` where supported | UTC rules |
| `Asia/Ho_Chi_Minh` | Civil time for Ho Chi Minh City region per tzdb |
| `Asia/Tokyo` | Japan time |
| `Europe/London` | London, including DST transition rules |
| `America/New_York` | New York, with active DST |
| `Australia/Sydney` | Sydney, Southern Hemisphere DST schedule |

Do not infer time zone from **country** when a country spans multiple zones (e.g., US, Australia), and do not use abbreviations like `CST`/`IST` as general zone IDs: abbreviations are ambiguous.

**An IANA ID is not a network address.** It is a lookup key; programs need a **matching tzdb**. If data is missing, IDs may go unrecognized or fall back depending on runtime.

## 8. Why Can't a Fixed Offset Replace a Time Zone?

Suppose an application schedules a meeting for `09:00` **every Monday New York time**. Storing a fixed `-05:00` shifts the meeting by an hour relative to local clocks whenever DST (`-04:00`) is active.

Two needs must be modeled differently:

1. **Past events:** store the instant, e.g., a UTC timestamp, optionally with the zone/offset used for display.
2. **Future civil-time schedules:** store local date/time **plus zone ID** and DST gap/fold policy; resolve instants against tzdb when scheduling/executing.

When governments change DST laws, tzdb gets updated. Future schedules should be recomputed under updated rules rather than pre-generating infinite epoch timestamps from an old fixed offset without a recalculation plan.

## 9. `TZ` Is an Environment Variable, Not a Universal Process Property

On many POSIX/Unix systems, local-time conversion libraries read `TZ` from the environment or use the OS local-time config when unset.

```bash
# Example on Unix implementations supporting TZ=UTC0:
TZ=UTC0 date '+%Y-%m-%d %H:%M:%S %z'
```

This sets `TZ` only in the **environment of that `date` command invocation** (and its children if any). It **does not modify** `TZ` in the parent terminal when using a prefix assignment.

`TZ` has no mechanism to force every app to switch time zones: programs may bypass C/POSIX timezone APIs, read private config, or cache data. On Windows, `TZ` interpretation varies across libraries/runtimes.

## 10. IANA Format and POSIX Format for `TZ` Are Different

Common `TZ` values include:

| Example `TZ` | Meaning | Caution |
|---|---|---|
| `UTC0` | POSIX rule for UTC with zero offset | Portable across many POSIX environments |
| `Asia/Ho_Chi_Minh` | Looks up IANA zoneinfo on supporting systems | Requires tzdb and implementation support |
| `America/New_York` | Looks up New York rules on supporting systems | DST/history depend on tzdb |
| `EST5EDT,M3.2.0/2,M11.1.0/2` | POSIX rule string for standard/daylight | Lacks full historical tzdb transitions |
| `UTC-7` | In POSIX: western offset **minus 7**, meaning UTC+7 | Sign is easily misread; not recommended for beginners |
| `Etc/GMT-7` | tzdb zone name using POSIX-inverted sign convention | Depends on tzdb; sign is counterintuitive |

**Never write `TZ=UTC+7` assuming it equals `Asia/Ho_Chi_Minh`.** In POSIX syntax, the offset sign is **inverted relative to ISO 8601**: `UTC-7` denotes local time 7 hours ahead of UTC.

The safer choice for civil time is an **explicit IANA ID**. Use POSIX rule strings only when you truly understand their semantics and target deployment.

## 11. Inverted Sign Convention in POSIX `TZ`

A POSIX `TZ` string generally follows:

```text
std offset [dst [offset] [,start[/time],end[/time]]]
```

Here `offset` in POSIX means the value **added to local time to obtain UTC**. Therefore:

```text
ISO 8601: local = UTC + 07:00
POSIX TZ:  UTC  = local - 07:00  → TZ=UTC-7

ISO 8601: local = UTC - 05:00
POSIX TZ:  UTC  = local + 05:00  → TZ=EST5
```

Additional characteristics:

- `std` and `dst` are POSIX syntax abbreviations; they do not automatically load historical rules.
- When DST applies, start/end transition rules or implementation defaults are used.
- Full tzdb data contains historical rule changes absent from simplified POSIX rule strings.

**Conceptual trap:** `UTC-7` here is a POSIX TZ string, not an ISO offset notation. Never mix both notations in one API.

## 12. `TZ=... command` Differs from `export TZ=...`

In Bash and POSIX-like shells, **prefix assignments** scope strictly to the command:

```bash
printf 'Shell TZ before: <%s>\n' "${TZ-}"

TZ=UTC0 date '+%Y-%m-%d %H:%M:%S %z %Z'
TZ=Asia/Ho_Chi_Minh date '+%Y-%m-%d %H:%M:%S %z %Z'

printf 'Shell TZ after: <%s>\n' "${TZ-}"
```

Whereas:

```bash
# Illustrates export only; DO NOT run to alter your active working
# session without preparing to restore it.
# export TZ=Asia/Ho_Chi_Minh
# date
```

`export TZ=...` updates the environment inherited by **subsequent child processes**, unlike a per-command prefix assignment.

A process started before you changed `TZ` **does not automatically pick up the new value** from the parent shell.

## 13. Temporarily Changing `TZ` in a Subshell Without Polluting the Current Session

To run multiple commands under one time zone setting, use a subshell `(...)`:

```bash
printf 'Parent TZ before: <%s>\n' "${TZ-}"

(
  export TZ=UTC0
  printf 'Subshell TZ: <%s>\n' "$TZ"
  date '+%Y-%m-%d %H:%M:%S %z'
)

printf 'Parent TZ after: <%s>\n' "${TZ-}"
```

After the subshell exits, the parent shell's `TZ` **remains unmodified** by the inner `export`. Unlike `{ ...; }` in Bash, brace groups run in the current shell and can mutate caller variables.

If a script genuinely modifies `TZ` mid-process, verify whether that process's time library caches zone rules. **Never assume mutating the environment automatically updates already-created time objects or cached rules.**

## 14. What Does `unset TZ` Mean?

In many Unix runtimes, when `TZ` is unset, local time libraries use the **system default** rules (typically from localtime data). Unset `TZ` does **not** universally mean “always UTC”.

A side-effect-free test:

```bash
(
  unset TZ
  printf 'TZ is <unset> in subshell\n'
  date '+%Y-%m-%d %H:%M:%S %z %Z'
)
```

Meanwhile, an empty `TZ=''` is not always treated identically to unset across all implementations; some environments treat empty `TZ` as UTC or apply custom fallbacks. **Do not rely on `TZ=` as a portable way to pick the system default zone**; unset the variable or call an explicit local-zone API instead.

## 15. Reading `date` Output Without Guessing the Time Zone

On many Unix-like environments, `date` supports format codes:

```bash
date '+%Y-%m-%d %H:%M:%S %z (%Z)'
date -u '+%Y-%m-%d %H:%M:%S UTC'
```

| Format | Typically represents | Notes |
|---|---|---|
| `%Y`, `%m`, `%d` | Year, month, day | Numeric digits per utility/locale |
| `%H`, `%M`, `%S` | 24-hour hour, minute, second | Local time unless UTC selected |
| `%z` | Numeric UTC offset such as `+0700` | Traditionally has no `:` |
| `%Z` | Zone name/abbreviation such as `+07`, `ICT`, `EST` | Not a reliable IANA ID |
| `-u` | Selects UTC for `date` output | Available on many Unix/GNU/BSD systems |
| `%s` | Seconds since Unix epoch | Widely available, though absent in some minimal environments |

**`%Z` is not a substitute for a zone ID.** Abbreviations can be ambiguous and vary across locales and implementations; never store `%Z` instead of `Asia/Ho_Chi_Minh` in schedules.

`date -u` affects only how `date` formats/interprets UTC for that invocation; it **does not enable NTP or alter the system clock**.

## 16. UTC ISO-Like Output for Shell Logs

A common way to emit clear **UTC** timestamps for logs:

```bash
timestamp="$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
printf 'timestamp=%s event=%s\n' "$timestamp" 'job-start'
```

`Z` marks UTC; here it is a literal character in the format string and is valid because `-u` is passed. This gives an ISO 8601/RFC 3339-like representation at second precision. For milli/micro/nanoseconds, format support differs between GNU `date` and BSD `date`; **do not assume `%N` is portable**.

Never append `Z` to an unconverted local timestamp. That produces semantically false data despite looking valid.

In production logs, include request/job IDs, UTC timestamps, error codes, and relevant context—avoid relying solely on local wall-clock time that can repeat during DST fall-back.

## 17. Epoch and Why Changing `TZ` Does Not Change the Instant

A Unix timestamp counts seconds from the Unix epoch `1970-01-01T00:00:00Z` under Unix time conventions, independent of display time zone.

```bash
date +%s
TZ=UTC0 date +%s
TZ=Asia/Ho_Chi_Minh date +%s
```

Outputs may differ by 1–2 seconds because three invocations run sequentially, yet **never by 7 hours**, because `TZ` governs only local-time conversion. Comparing **the same instant** across zones yields equivalent Unix epoch values.

**Leap-second caution:** Unix time and scales like TAI handle leap seconds differently; in routine operations, `date +%s` is an epoch check, not a leap-second analyzer.

## 18. Is `TZ` Fully Portable Across Every Unix?

**Not completely.** POSIX specifies `TZ` semantics for compliant time functions, yet:

- Names like `Asia/Ho_Chi_Minh` rely on **zoneinfo/tzdb extensions**, not basic POSIX rule syntax alone.
- File-based zoneinfo syntax, `:` prefixes, absolute paths, and fallbacks vary across libc/runtimes.
- Some programs manage time zones internally without consulting `TZ`.
- Minimal containers may omit zoneinfo or use a libc with different support.
- Restricted execution environments may ignore or filter environment variables.

`TZ=UTC0` is usually convenient when testing UTC on POSIX-like hosts; when business rules require a local time zone, pin both the **ID and tzdb version/deployment** for the application.

## 19. `tzdb`/`zoneinfo`: Time Rule Data Evolves

IANA IDs require current time zone rule data. On Unix, systems often store zoneinfo files in a directory like `/usr/share/zoneinfo`, though paths and packaging vary across OSes and distributions.

Deployment considerations:

- A VM with updated `tzdata` reflects newly enacted local time rules.
- An older container image may hold stale tzdb even if the host was updated.
- Runtimes with bundled tzdb (Java, packaged apps, custom libraries) can **differ** from the OS libc.
- Long-running processes may cache time zone rules until reloaded or restarted per runtime behavior.
- Time zone IDs can be aliases or renamed across tzdb releases; never hardcode an immutable list of IDs.

**Never patch timezone data files manually** for a one-off bug; track package/runtime updates, test key transition dates, and record environment versions in deployment pipelines.

## 20. Inspecting System Time Zone Without Modifying It

On Linux systems with `systemd` and `timedatectl`:

```bash
# Read-only; does not change timezone:
timedatectl status

# Print only the Timezone property if supported:
timedatectl show -p Timezone
```

These commands are not portable across all Linux distros, containers, or macOS. On some other systems, you can inspect `/etc/localtime`:

```bash
# Inspect metadata only; DO NOT write to the file:
ls -l /etc/localtime
```

Do not assume `/etc/localtime` is **always a symlink**: some systems store a binary zoneinfo copy. Some distros also include a text `/etc/timezone`, which is not a universal POSIX standard.

**Never modify `/etc/localtime` or run `timedatectl set-timezone` merely to run one command in another zone.** Scope `TZ` to the process or use the app's time zone API.

## 21. Changing the OS Time Zone Requires Separate Privileges and Process

An OS time zone is a **host/session configuration**, not a temporary per-command setting. Changing it can affect:

- Applications relying on the OS default local time.
- How logs display and when schedulers fire.
- UI-displayed timestamps.
- Newly launched jobs/daemons depending on launcher/runtime.

It **does not guarantee** already-running processes refresh cached zones or recompute previously scheduled instants. Many programs require restart or reload.

Accordingly, this lab never recommends changing the system time zone. In production, changing OS zones is an administrative operation requiring scope review, authorization, dependency checks, maintenance windows, and rollback plans.

## 22. C Runtime, `tzset()`, and Local Time Values

C/POSIX libraries provide functions like `localtime`, `gmtime`, `strftime`, and `tzset`. When `TZ` changes inside a **running process**, the program may need to call `tzset`/reload mechanisms per API/runtime rules to refresh local time rules.

There is no universal guarantee that “every language's time library immediately sees a new `TZ`”. Differences arise from:

1. Processes reading or caching local time zone before the environment changed.
2. Runtimes bundling their own time zone database.
3. APIs passing `UTC` or an **explicit** zone ID rather than consulting default local zone.
4. Library reload behavior and thread-safety constraints.
5. Launcher security/environment filtering.

**Testable design:** set the zone before starting the process, or pass an explicit zone object to conversion functions instead of mutating process-wide environment mid-flight.

## 23. Child Processes Inherit `TZ`; Parent Processes Do Not

In a Bash script:

```bash
(
  export TZ=Asia/Ho_Chi_Minh
  printf 'Subshell TZ=%s\n' "$TZ"
  date '+%Y-%m-%d %H:%M:%S %z'
)

printf 'Original shell TZ=<%s>\n' "${TZ-}"
```

`date` invoked **after** `export TZ` inside the subshell receives it via standard environment inheritance. The outer parent shell's variable stays unchanged.

Conversely, an already-running daemon will not update simply because you open a new terminal and run `export TZ=UTC0`. Configure the daemon's launcher/service unit or app config, then restart/reload per contract.

## 24. Why Can `date` and an Application Disagree?

Suppose in a container:

```bash
TZ=America/New_York date '+%z %Z'
```

returns `-0400 EDT` on a summer date, yet another application still prints UTC. Possible reasons include:

- The application defaults to UTC or uses its own configured time zone.
- The runtime cached the local zone before the environment variable changed.
- The application runs in another container/process not receiving the same `TZ`.
- The program reads a config file rather than `TZ`.
- The runtime and `date` use two different tzdb sources or versions.
- Output formatting/locale causes misreading of the zone.

**Do not just add another `export TZ` assuming the app must obey.** Observe **which process** launched with which environment and **which API** actually produces the timestamp.

## 25. Windows Uses Its Own Time Zone Identifier System

Windows maintains its own time zone data and **Windows IDs**, which do not always match IANA names:

| Region | Common IANA ID | Windows time zone ID |
|---|---|---|
| Vietnam | `Asia/Ho_Chi_Minh` | `SE Asia Standard Time` |
| New York | `America/New_York` | `Eastern Standard Time` |
| London | `Europe/London` | `GMT Standard Time` |
| Tokyo | `Asia/Tokyo` | `Tokyo Standard Time` |
| UTC | `Etc/UTC` or `UTC` | `UTC` |

A Windows ID like `Eastern Standard Time` contains the word *Standard* yet still carries **daylight saving rules** for applicable dates. Never treat it as “a fixed `-05:00` offset all year”.

Modern .NET versions support Windows/IANA ID mapping depending on OS, version, and globalization support; **do not assume every PowerShell 5.1 and PowerShell 7+ host accepts both ID systems equally**.

## 26. Windows: Inspecting Time Zone Without Changing System Settings

In **CMD or PowerShell on Windows**, inspect using:

```cmd
tzutil /g
tzutil /l
```

`/g` prints the current time zone ID, while `/l` lists Windows-recognized zones (long output). `tzutil` is not a standard Unix utility.

**Never run `tzutil /s ...` in this lab:** that modifies the OS time zone—an administrative action requiring authorization, job-schedule checks, and assessment of running applications.

## 27. PowerShell: .NET's Local Zone Is Not Always Governed by `TZ`

```powershell
$localZone = [TimeZoneInfo]::Local

Write-Output "Local ID: $($localZone.Id)"
Write-Output "Display name: $($localZone.DisplayName)"
Write-Output "Supports DST: $($localZone.SupportsDaylightSavingTime)"
```

`TimeZoneInfo.Local` represents the **local zone used by the runtime**. `Id` on Windows is typically a Windows time zone ID, whereas on Unix it may be an IANA ID. `DisplayName` is for UI display and varies by OS/locale—never use it as a data identifier key.

An application may explicitly use UTC or another zone and therefore differ from `[TimeZoneInfo]::Local`. Runtimes may also cache time zone information.

## 28. Getting UTC Timestamps in PowerShell 5.1 and 7+

```powershell
$utcNow = [DateTimeOffset]::UtcNow
Write-Output $utcNow.ToString('o')
```

`DateTimeOffset` stores an instant with its offset; `'o'` emits a round-trip ISO-like string with `+00:00` for `UtcNow`. No `$env:TZ` setting is needed.

Compare:

```powershell
[DateTimeOffset]::UtcNow.ToString('o')
[DateTimeOffset]::Now.ToString('o')
```

The second retrieves runtime local time with its current offset. Two consecutive calls may differ by a few milliseconds; do not compare digits assuming both captured the exact same instant.

.NET `[datetime]` also carries a `Kind` (`Utc`, `Local`, or `Unspecified`). Never assume a `DateTime` with `Kind=Unspecified` is UTC.

## 29. Converting an Instant Explicitly with `TimeZoneInfo`

```powershell
$instant = [DateTimeOffset]::Parse(
    '2024-11-03T06:30:00+00:00',
    [Globalization.CultureInfo]::InvariantCulture
)

$zone = [TimeZoneInfo]::FindSystemTimeZoneById('UTC')
$result = [TimeZoneInfo]::ConvertTime($instant, $zone)

Write-Output $result.ToString('o')
```

Choosing `UTC` works across standard .NET platforms. For another local zone, supply an ID **recognized by the target runtime**:

```powershell
# Linux/macOS with IANA/tzdb:
# $zone = [TimeZoneInfo]::FindSystemTimeZoneById('America/New_York')

# Windows with Windows time-zone data:
# $zone = [TimeZoneInfo]::FindSystemTimeZoneById('Eastern Standard Time')

# $result = [TimeZoneInfo]::ConvertTime($instant, $zone)
# Write-Output $result.ToString('o')
```

**Never pick a fixed offset and manually add/subtract hours** if DST or historical rules apply. `ConvertTime` evaluates the zone's rules at the converted instant.

## 30. Handling Unsupported Zone IDs Explicitly

`FindSystemTimeZoneById` throws exceptions when a zone ID does not exist or data is corrupt:

```powershell
$requestedId = 'UTC'

try {
    $zone = [TimeZoneInfo]::FindSystemTimeZoneById($requestedId)
    Write-Output "Resolved: $($zone.Id)"
}
catch [TimeZoneNotFoundException] {
    throw "Unknown time zone: $requestedId"
}
catch [InvalidTimeZoneException] {
    throw "Invalid time zone data: $requestedId"
}
```

In production apps, validate config values, confirm OS/runtime/tzdb support, and fail explicitly rather than **silently falling back to local time**, which can skew deadlines or business schedules.

## 31. Does `$env:TZ` in PowerShell Force `Get-Date` to Switch Zones?

**No portable guarantee** exists across PowerShell/.NET/Windows:

```powershell
Write-Output "TZ environment: <$env:TZ>"
Write-Output "Local runtime ID: $([TimeZoneInfo]::Local.Id)"
```

On some Unix runtimes, `TZ` can affect local zone detection; on Windows, mutating `$env:TZ` is not a standard API for changing Windows time zones. Runtimes can also cache results.

```powershell
# NOT a portable way to select Vietnam time:
# $env:TZ = 'Asia/Ho_Chi_Minh'
# Get-Date
```

To convert an instant to a specific zone, use `TimeZoneInfo` as shown earlier. `TimeZoneInfo.ClearCachedData`, when supported by the runtime, manages cached info **rather than changing the system time zone**; do not call it indiscriminately to “fix” app config.

## 32. `Get-Date`, `DateTimeOffset`, and Offset-Less Formats

```powershell
Get-Date
Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
[DateTimeOffset]::UtcNow.ToString('o')
```

`Get-Date` normally uses runtime local time. `-Format` prints clean strings yet **omits offsets and zone IDs**, leaving receivers unable to tell UTC from local time.

In Windows PowerShell 5.1, do not rely on `Get-Date -AsUTC`, which was introduced in newer PowerShell releases. A reliable way to produce UTC timestamps with explicit offsets on both 5.1 and 7+ is `[DateTimeOffset]::UtcNow.ToString('o')`.

**Treat display formatting and business instants as separate layers.** Never re-parse an offset-less time string on another machine assuming it is UTC.

## 33. Python, Java, and Application Runtimes Have Their Own Mechanisms

| Tool/runtime | Explicit zone selection | Do not assume |
|---|---|---|
| Unix `date` | `TZ=zone date` on supporting systems | Every executable reads `TZ` |
| Python 3.9+ | `zoneinfo.ZoneInfo` | Every host already has tzdb |
| Java | `ZoneId`/`ZonedDateTime` | JVM and libc always share identical tzdb |
| JavaScript (`Intl`) | `Intl.DateTimeFormat` with `timeZone` | `TZ` is portable across all JS runtimes |
| .NET/PowerShell | `TimeZoneInfo`/`DateTimeOffset` | Windows and Unix always share zone IDs |
| Database server | DB/session time-zone settings and timestamp types | DB session matches client shell time zone |

**Python 3.9+** example requiring IANA data for `America/New_York`:

```python
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

instant = datetime(2024, 11, 3, 6, 30, tzinfo=timezone.utc)
new_york = instant.astimezone(ZoneInfo("America/New_York"))
print(new_york.isoformat())  # 2024-11-03T01:30:00-05:00
```

The program selects the zone via an explicit object without altering global `TZ`. In environments lacking zoneinfo data (including some Windows setups or minimal containers), the `tzdata` package may be needed.

## 34. GNU `date` and BSD/macOS `date` Differ in Options

```bash
# Common on Unix:
date -u '+%Y-%m-%dT%H:%M:%SZ'

# GNU date supports -d to parse a timestamp:
# TZ=America/New_York date -d '2024-11-03T06:30:00Z' '+%Y-%m-%d %H:%M:%S %z'
```

`-d` is a GNU `date` option, **not equivalent BSD/macOS `date` syntax**. On macOS, `date` uses options such as `-j`, `-f`, and `-r` depending on purpose; consult the target platform's manual.

When parsing ISO timestamps, converting across time zones, and handling DST across Linux, macOS, and Windows, a datetime library with explicit IANA/Windows zone support is usually **far easier to test** than shell scripts relying on `date` flags.

## 35. `LC_TIME` Controls Presentation; `TZ` Controls Zone on Supporting Systems

`LC_TIME` governs date/time language and formatting, whereas `TZ` governs time zone conversion where supported:

```bash
LC_TIME=C TZ=UTC0 date '+%a %b %d %Y %H:%M:%S %z'
LC_TIME=C TZ=Asia/Ho_Chi_Minh date '+%a %b %d %Y %H:%M:%S %z'
```

Sharing locale `C` keeps weekday/month names predictable while offsets and local hours differ. Conversely, changing `LC_TIME` with a fixed `TZ` changes display text **without changing the instant**.

`LANG`, `LC_ALL`, and `LC_TIME` follow locale precedence; never treat them as aliases for `TZ`. Setting `LANG=vi_VN.UTF-8` is **not** how you select Vietnam's time zone.

## 36. Encoding and Unicode Do Not Determine Time Zones Either

A formatted timestamp and UI involve at least four independent choices:

1. **Instant and time zone:** UTC instant, zone ID, calendar-accurate offset.
2. **Format:** `yyyy-MM-dd` vs. `dd/MM/yyyy`.
3. **Language:** months in Vietnamese, English, or Japanese.
4. **Encoding:** UTF-8, UTF-16, or legacy code page.

Fixing a code page does not change `%z`; changing `TZ` does not repair a mis-decoded UTF-8 file. In structured schemas, use explicit UTC/offset timestamps; leave localized month and weekday names to the presentation layer.

On multibyte systems, never slice localized date strings by byte offset when Unicode characters are present. Parse into datetime objects before reformatting.

## 37. Containers: Host Time Zone and Image Time Zone Can Differ

A container may:

- Receive `TZ` from an orchestrator.
- Default its localtime to UTC or an image-configured zone.
- Lack `tzdata`, preventing resolution of IANA IDs.
- Have its own `/etc/localtime` or a policy-mounted one.
- Run apps with bundled tzdb independent of OS files.

Therefore, **a host being in one time zone does not prove apps inside containers use that zone**. Mounting `/etc/localtime` or installing `tzdata` requires considering portability, reliability, versions, and permissions.

Illustrative config concept (**do not run Docker or alter hosts**):

```text
Container job concept:
  TZ=UTC0                    # Process environment, if read by runtime
  application.timezone=UTC  # Explicit app setting if supported
  log_timestamp=UTC         # Explicit timestamp requirement for output
```

If an app needs an IANA zone, **package and test the matching tzdb**. Never turn container zone selection into modifying the host's time zone.

## 38. CI Runners and Reproducibility: Do Not Rely on Implicit Local Zones

A CI runner often executes in UTC while a developer laptop runs in UTC+7. Tests asserting local date/time strings can pass locally and fail in CI.

Narrowly scoped UTC formatting test:

```bash
LC_TIME=C TZ=UTC0 date -u '+%Y-%m-%dT%H:%M:%SZ'
```

When tests need deterministic assertions, **never assert against “now”**. Use a fixed instant, an explicit zone ID, and a controlled runtime tzdb. Record the tzdb version when tests are sensitive to DST law changes.

For PowerShell jobs, use `DateTimeOffset` with UTC and explicit zone conversions. Do not assume `$env:TZ` behaves like Bash on Windows CI runners.

## 39. SSH: Local Machine and Remote Machine Do Not Share Zones by Default

When running:

```bash
# Illustrative SSH command; do not run without an authorized host:
# ssh example-host 'date "+%Y-%m-%d %H:%M:%S %z"'
```

`date` executes **on the remote host**, using the **remote process's** time zone and tzdb, not the local terminal's. Having `TZ=Asia/Ho_Chi_Minh` locally does not guarantee SSH forwards it remotely.

SSH supports `SendEnv`/`AcceptEnv` rules, governed by client/server policy. **Never assume `TZ` was forwarded**; set the zone inside the target command or request explicit UTC output.

For distributed system logs, compare **uniformly formatted UTC timestamps** rather than offset-less local `date` strings.

## 40. Cron and Scheduled Jobs Have Two Different Time Zone Questions

For any cron-style scheduled job, ask:

1. **Which time zone does the scheduler use to evaluate trigger schedules?**
2. **Which time zone does the spawned job process use to display/convert times?**

The two answers can differ. Setting `TZ=UTC0` inside the **executed command** makes `date` print UTC, yet **does not necessarily make cron trigger on UTC**.

Some cron implementations support `CRON_TZ` for schedule expressions; others follow distinct rules or ignore it. **Do not treat `CRON_TZ` as a universal standard** across crontabs.

For production jobs, record both **scheduler implementation/version** and schedule time zone, and test across DST transitions.

## 41. Systemd Timers and Services: Configure the Right Layer

On systemd hosts, service units and timer units serve separate roles:

- **Service:** the environment and command executed by the worker process.
- **Timer:** the trigger schedule, including calendar expressions.
- **System local zone/clock:** can affect how timer calendar expressions resolve when no zone is specified.
- **Application:** may use an explicitly configured zone differing from the timer's zone.

Illustrative service unit environment (do not deploy):

```ini
[Service]
Environment="TZ=UTC0"
ExecStart=/usr/local/bin/example-worker
```

This passes an environment variable to the service process; it **does not guarantee the systemd timer triggers in UTC** or prove the app reads `TZ` if its runtime ignores it.

Systemd supports calendar syntax and zone specifiers depending on version; verify against the deployed systemd manual, especially around DST changes. Never edit system-wide timers or timezones during lab exercises.

## 42. Windows Task Scheduler Is Not Your PowerShell Profile

Windows Task Scheduler evaluates triggers using OS/schedule configuration. A PowerShell script inside a task can emit UTC timestamps via `DateTimeOffset` or convert via `TimeZoneInfo`, yet those calls **do not alter** when the scheduler launches the task.

Key checks:

- Identify which time zone and DST semantics the task trigger uses.
- Identify the user account/host running the task, as its environment differs from an interactive terminal.
- Never infer task timing from your PowerShell profile or `$env:TZ` in an open tab.
- Check scheduler behavior across sleep/wake and missed triggers.
- Write UTC instants in event records and logs, even if the scheduler UI displays local time.

**Test two problems independently:** “when does the task fire?” and “which zone does the task log in?”.

## 43. DST Gap: A Local Time That Never Existed

In `America/New_York`, DST began on **2024-03-10**. When clocks jumped from `01:59:59` to `03:00:00`, local time `2024-03-10 02:30` **did not exist** under that day's zone rules.

```text
America/New_York, 2024-03-10:
01:59:59 -05:00
03:00:00 -04:00

No local time 02:30 exists during this spring-forward gap.
```

If an application receives “02:30 New York time on that date”, it must enforce a policy:

- Reject the nonexistent local time and ask the user to choose another.
- Shift to the next valid instant per documented contract.
- Apply a justified domain-specific rule (appointments, trading, operations).

Never silently **add an hour** without informing the user, as that alters the time they intended.

## 44. DST Fold: A Local Time That Occurs Twice

On **2024-11-03** in New York, clocks fell back from DST to standard time, so local time `01:30` occurred twice:

```text
2024-11-03 01:30 -04:00 = 2024-11-03T05:30:00Z
2024-11-03 01:30 -05:00 = 2024-11-03T06:30:00Z
```

Both local date-times look **identical without offsets**, yet they are **two instants one hour apart**.

When recording check-ins, transactions, or logs, writing only `2024-11-03 01:30` and `America/New_York` is **insufficient** to identify the instant: you need an offset, fold indicator, or explicit disambiguation rule.

That is why storing UTC/offset timestamps + zone metadata in databases is far safer than context-free local strings.

## 45. Do Not Add `24 Hours` Expecting “Same Time Tomorrow”

Two operations differ:

- “After **24 elapsed hours**”: add a fixed duration.
- “**09:00 AM tomorrow** in a time zone”: advance one calendar day, then resolve the offset on that new date.

Across DST transitions, a calendar day lasts **23 or 25 hours** in local time. Never add `86400 seconds` when the business rule is “next day at 09:00 local time”.

For instance, a daily 09:00 New York reminder should store **zone ID + local scheduled time**, not a fixed offset from the first run. Compute future triggers against time zone rules for future dates.

## 46. Every Timestamp Needs Clear Semantics: Instant, Local Deadline, or Duration?

| Need | Suitable representation | What to avoid |
|---|---|---|
| Past event timestamp | UTC instant / offset-aware timestamp | Offset-less local text |
| Meeting at local time | Local date-time + zone ID + DST policy | Storing only `+07:00` if zone rules can change |
| Token expiration after 30 minutes | Instant + duration using right clock | Local DST arithmetic |
| “Business day” report | Business zone + date boundary | Blindly slicing UTC days at midnight |
| Daily cron at 02:30 | Scheduler zone + gap/fold policy | Assuming every day has a 02:30 |
| Legal transaction audit | UTC instant + zone context, tzdb source | Ambiguous `CST`/`EST` abbreviations |
| Process timeout | Monotonic clock where runtime supports | Measuring timeouts solely by wall clock |

**A time zone is not a timer.** For durations and timeouts, prefer monotonic clocks where APIs provide them, since wall-clock time can jump due to NTP or admin changes.

## 47. Never Use Time Zone Abbreviations as Data Identifiers

Abbreviations like `CST` can mean Central Standard Time, China Standard Time, or others; `IST` is likewise ambiguous. `EST` in Windows zone names may not reflect the active DST offset.

In data interchange:

- Use **numeric UTC offsets** for specific instants, e.g. `+07:00`.
- Use **IANA IDs** (or Windows IDs with an explicit mapping document) for regional rules.
- Use **UTC instants** to correlate distributed logs and chronological order.
- Never store `date +%Z` text as a unique key for reverse conversion.

Friendly labels like “Vietnam Time” belong in the UI, while stored data still needs a proper **zone ID** for unambiguous interpretation.

## 48. `TZ` Is Configuration Input: Control Trustworthiness

When allowing users to pick a time zone, restrict input to an **allowlist of approved zone IDs** and verify the zone exists in runtime data. Never concatenate untrusted `TZ` input into file paths, shell source code, or OS config commands.

In some Unix libraries, `TZ` accepts file paths or `:` prefixes with implementation-specific semantics. **The `/` character itself is valid** in IANA IDs like `Asia/Ho_Chi_Minh`; the risk lies in letting arbitrary input pick **file paths, special prefixes, or command sources** outside an approved list. Use an explicit ID allowlist and never interpolate input into executable code.

In scripts:

```bash
# Restrict choices to a fixed case allowlist; never run eval:
(
show_time_in_zone() {
  local requested_zone=${1-} tz_value
  case $requested_zone in
    UTC)                tz_value=UTC0 ;;
    Asia/Ho_Chi_Minh)   tz_value=Asia/Ho_Chi_Minh ;;
    America/New_York)   tz_value=America/New_York ;;
    *) printf 'Disallowed zone\n' >&2; return 2 ;;
  esac

  TZ="$tz_value" date '+%Y-%m-%d %H:%M:%S %z'
}

show_time_in_zone UTC
)
```

This illustrates an allowlist pattern. If the runtime lacks tzdb for an ID, check/provision tzdb in deployment. **An allowlist narrows the input surface; it does not verify system tzdb availability by itself.**

## 49. Beware Local-Time Input Missing a Zone or Offset

The string `2024-11-03 01:30` **does not contain an instant**. Interpreting it requires asking:

- Was it recorded in UTC, user local zone, or business zone?
- If local time, which zone ID applied?
- If inside a DST fold, is this the first or second 01:30?
- If inside a DST gap, what is the reject/shift policy?
- If coming from another host, are offset/zone metadata and tzdb/version trustworthy?

**Never append `Z` to a local timestamp just to make a parser accept it.** That silently alters the recorded instant.

When ingesting multiple sources, normalize instants at the **input boundary** and store the business local zone separately when future scheduling needs it.

## 50. Exercise A — Comparing UTC and Vietnam Without Modifying the OS

On Unix with `date` and Vietnam zoneinfo:

```bash
printf '%s\n' 'UTC:'
TZ=UTC0 date '+%Y-%m-%d %H:%M:%S %z (%Z)'

printf '%s\n' 'Asia/Ho_Chi_Minh:'
TZ=Asia/Ho_Chi_Minh date '+%Y-%m-%d %H:%M:%S %z (%Z)'
```

Observe local time and `%z`. Currently Vietnam yields `+0700` while UTC yields `+0000`. `%Z` varies across runtimes, so **do not assert exact abbreviation strings**.

**Question:** Did `TZ=...` change the host's time zone setting? **No**; only each `date` invocation's environment was scoped.

## 51. Exercise B — Testing `export TZ` Without Polluting the Parent Shell

```bash
printf 'Parent before: <%s>\n' "${TZ-}"

(
  export TZ=UTC0
  date '+Subshell time: %Y-%m-%d %H:%M %z'
)

printf 'Parent after: <%s>\n' "${TZ-}"
```

**Expected:** the parent's `TZ` before and after holds the exact same string (or unset state), even though `date` inside the subshell runs in UTC.

Task: replace `UTC0` with `Asia/Ho_Chi_Minh` inside the **subshell** and predict where output changes. Never touch `/etc/localtime`.

## 52. Exercise C — Observing Format Codes and Offsets

```bash
TZ=UTC0 date '+Y=%Y M=%m D=%d h=%H m=%M s=%S z=%z Z=%Z'
TZ=Asia/Ho_Chi_Minh date '+Y=%Y M=%m D=%d h=%H m=%M s=%S z=%z Z=%Z'
```

`%Y`, `%m`, `%d`, `%H`, `%M`, `%S` are local calendar/clock fields; `%z` is numeric offset; `%Z` is zone label/abbreviation.

**Task:** identify which fields can differ for viewers observing the same instant across time zones. Why shouldn't `%Z` replace an IANA ID for DST lookup?

## 53. Exercise D — Observing Inverted Signs in POSIX `TZ`

On a Unix implementation supporting POSIX `TZ`:

```bash
TZ=UTC0  date '+%z'
TZ=UTC-7 date '+%z'
TZ=UTC+7 date '+%z'
```

**Typical expected output:** `+0000`, `+0700`, and `-0700`. Remember this is the **POSIX sign convention**, not ISO 8601 `UTC+07:00`.

This exercise solely highlights the **error-prone inverted sign**; for Vietnam time, use the IANA ID on systems with tzdb rather than choosing `UTC-7` as a business identifier.

## 54. Exercise E — Pinning an Instant with GNU `date`

Requires **GNU date** and New York tzdb:

```bash
TZ=UTC0 date -d '2024-11-03T06:30:00Z' '+%Y-%m-%d %H:%M:%S %z'
TZ=America/New_York date -d '2024-11-03T06:30:00Z' '+%Y-%m-%d %H:%M:%S %z'
```

**Expected:**

```text
2024-11-03 06:30:00 +0000
2024-11-03 01:30:00 -0500
```

`-d` does not mean the same thing in BSD/macOS `date`. On hosts without GNU `date`, use a runtime timezone library or read-only analysis; do not install software on production hosts just to run the exercise.

**Question:** Do the two lines represent two different instants? **No**; the same instant rendered two ways.

## 55. Exercise F — PowerShell Producing Stable UTC Timestamps

Run in Windows PowerShell 5.1 or PowerShell 7+:

```powershell
$instant = [DateTimeOffset]::UtcNow
Write-Output "UTC timestamp: $($instant.ToString('o'))"

$localZone = [TimeZoneInfo]::Local
Write-Output "Runtime local zone: $($localZone.Id)"
```

No registry edits, Windows time zone changes, or `$env:TZ` tweaks occur. Run in PowerShell on Windows and Linux and note that **ID styles differ**.

**Question:** If a runtime has local zone ID `UTC`, does `UtcNow` become “more UTC”? No; `UtcNow` is always defined in UTC regardless of local zone.

## 56. Exercise G — PowerShell Converting an Instant to a Selected Zone

```powershell
$instant = [DateTimeOffset]::Parse(
    '2024-11-03T06:30:00+00:00',
    [Globalization.CultureInfo]::InvariantCulture
)
$utcZone = [TimeZoneInfo]::FindSystemTimeZoneById('UTC')

$converted = [TimeZoneInfo]::ConvertTime($instant, $utcZone)
Write-Output "UTC: $($converted.ToString('o'))"
```

The baseline picks `UTC` for portability. On systems with IANA tzdb or Windows zone data, pick an **actually supported ID** such as `America/New_York` or `Eastern Standard Time`.

Never call `FindSystemTimeZoneById` with an arbitrary string and treat a local fallback as valid. On missing IDs, handle the exception explicitly instead of substituting a guessed offset.

## 57. Exercise H — Choosing DST Fold Explicitly in Python (Optional)

Uses Python 3.9+ and `zoneinfo`, purely in memory:

```python
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ny = ZoneInfo("America/New_York")
first = datetime(2024, 11, 3, 1, 30, tzinfo=ny, fold=0)
second = datetime(2024, 11, 3, 1, 30, tzinfo=ny, fold=1)

print(first.astimezone(timezone.utc).isoformat())
print(second.astimezone(timezone.utc).isoformat())
```

Expected:

```text
2024-11-03T05:30:00+00:00
2024-11-03T06:30:00+00:00
```

**Takeaway:** two local times both written `2024-11-03 01:30` map to two distinct UTC instants. In Python, `fold` distinguishes the two occurrences during fall-back; never try to deduce `fold` from an offset-less string alone.

## 58. Troubleshooting Table for `TZ` and Program Time Zones

| Symptom | Common cause | Diagnostic direction |
|---|---|---|
| `TZ=Asia/Ho_Chi_Minh date` still prints UTC | Missing tzdb, unsupported ID, or libc fallback | Check tzdata/runtime, environment, zone availability |
| `TZ=UTC+7` yields unexpected shift | POSIX `TZ` inverts ISO offset signs | Use IANA ID or POSIX `UTC-7` semantics |
| `date -u` differs from `date` by 7 hours | One renders UTC, the other local zone | Compare `%z`; do not adjust system clock |
| `date +%Z` prints odd label | Zone abbreviation/locale implementation-specific | Never treat `%Z` as an IANA ID |
| New shell sees `TZ`, old daemon does not | Already-running process keeps prior env | Configure launcher; reload/restart per contract |
| App ignores `export TZ` | App doesn't read `TZ` or caches local zone | Use explicit zone API; check runtime caching |
| `unset TZ` still outputs UTC | OS default local zone is UTC | Inspect OS zone; unset does not mean personal laptop zone |
| `TZ=''` differs from unset | Implementations handle empty `TZ` differently | Unset explicitly or use explicit API |
| Same IANA ID gives different offsets across hosts | Differing tzdb versions, fallback, or wrong instant | Check tzdata version and exact instant |
| Container lacks `America/New_York` | Image lacks zoneinfo package | Add tzdb cleanly in image and test |
| Host is UTC+7, container is UTC | Container/process config is independent | Query inside container; never infer from host |
| SSH output differs from local terminal | Command runs on remote host; env not forwarded | Set `TZ` in remote process or emit UTC |
| CI passes/fails by time of day/zone | Tests rely on local wall time or “now” | Use fixed instant and explicit zone |
| Crontab triggers at wrong hour | Scheduler zone differs from job env | Check cron implementation/`CRON_TZ` and DST schedule |
| App logs UTC while scheduler runs local | Two independent time zone layers | Separate trigger schedule from log format |
| Cron `02:30` skipped on DST day | That local time does not exist | Define gap policy or pick safer schedule time |
| Event `01:30` has duplicate records | DST fold produces two instants | Store UTC instant/offset/fold metadata |
| “Tomorrow 09:00” shifts by an hour | Added 86400 s across DST | Compute civil calendar date + zone rules |
| PowerShell `Get-Date` ignores `$env:TZ` | .NET/Windows gives no `TZ` guarantee | Use explicit `TimeZoneInfo` |
| `FindSystemTimeZoneById` fails | Passed IANA ID where only Windows ID works, or missing data | Query runtime-supported IDs |
| Windows ID with *Standard* still applies DST | ID name does not mean fixed offset year-round | Use `ConvertTime`; never hardcode offsets |
| `tzutil` missing on Linux | Windows-only utility | Use target OS API/utility |
| `timedatectl` fails inside container | No systemd or D-Bus running | Query local zone via runtime/OS API |
| `date -d` invalid option on macOS | GNU `date` syntax is not BSD-portable | Use BSD flags or datetime library |
| `%N` prints literal characters on BSD | Fractional seconds specifier not portable | Do not rely on `%N` in cross-platform scripts |
| Time right, month name wrong language | Locale/`LC_TIME` differs | Fix locale/format, not `TZ` |
| Log file shows garbled Unicode | Encoding/code page mismatch | Fix UTF-8/schema, not timezone |
| Timestamp `...Z` actually holds local time | Appended `Z` without UTC conversion | Convert to UTC before formatting |
| Timeout stretches/shrinks when clock jumps | Duration measured with wall clock | Use monotonic timing API |
| Recurring schedule drifts after law change | Stale tzdb or static future instants | Update tzdb/runtime and recalculate schedules |
| User `TZ` input reads unexpected file | Unvalidated input in file-based `TZ` lookup | Allowlist zone IDs; never pass raw paths |
| Two `date +%s` lines differ by 1 second | Two calls executed at slightly different instants | Capture instant once when strict equality needed |

**Helpful diagnostic order:** identify **instant** → identify **which process/runtime** converts it → inspect **zone ID/`TZ`/OS default** actually used → verify **tzdb version** → check **offset at that instant** → finally inspect **locale/encoding/formatter**.

## 59. Checklist for Designing Time-Handling Programs and Scripts

1. **Define the data concept:** instant, local civil time, offset, zone ID, or duration.
2. **Never treat `+07:00` as a substitute for an IANA zone ID** when historical/future rules matter.
3. **Use explicit IANA names** on supporting runtimes; on Windows verify Windows IDs/mappings.
4. **Never use abbreviations like `CST` as unique identifiers.**
5. **Distinguish POSIX `TZ` from ISO 8601 offsets:** signs can be inverted.
6. **Never change the system time zone merely to format one command**; use process scope or explicit APIs.
7. **Do not assume `TZ` works universally across all programs**; test on the actual runtime.
8. **Remember only new child processes inherit updated env**, while older processes may cache.
9. **Use subshells or prefix assignments** to bound Bash experiments.
10. **In PowerShell, prefer `DateTimeOffset` and `TimeZoneInfo`** for explicit conversions.
11. **Do not assume Windows PowerShell 5.1 and PowerShell 7+ share identical timezone APIs/ID mappings.**
12. **Fail loudly on unknown time zone IDs** rather than silently falling back to local time.
13. **Bundle and version-pin tzdb** in containers and reproducible environments.
14. **Separate OS time zone from container, SSH, and CI runner zones.**
15. **Separate scheduler time zone from job process environment.**
16. **Do not treat `TZ` inside a job script as changing the cron trigger time zone.**
17. **Test DST gap and fold dates** for schedules in DST regions.
18. **Define policies for nonexistent or ambiguous local times** before accepting schedules.
19. **Never add a fixed 86400 seconds instead of one calendar day** when needing “same local time tomorrow”.
20. **Use monotonic clocks for timeouts and durations** when runtime supports them.
21. **Store event timestamps as UTC/offset-aware**, preserving business zone metadata where needed.
22. **Log explicit UTC instants**, not merely `%Z` or local wall-clock strings.
23. **Never append `Z` to unconverted local times.**
24. **Never use `%DATE%`, localized month names, or offset-less timestamps as machine interchange formats.**
25. **Keep `LC_TIME`/`LANG` separate from `TZ`**, and encoding separate from zone selection.
26. **Avoid GNU `date -d` in scripts claiming BSD/macOS portability.**
27. **Remember `date +%s` measures epoch** and does not shift by offset for the same instant.
28. **Never let untrusted input set `TZ` to arbitrary file paths**; enforce an allowlist when user zone selection is supported.
29. **Never dump full environments containing secrets**, even when inspecting `TZ`.
30. **Plan tzdb/runtime updates and schedule recalculations** when DST laws change.
31. **Test against fixed instants**, never asserting “current local time” in unit tests.
32. **Verify outputs on real target OSes/runtimes** and document limitations.
33. **Never adjust the OS clock/NTP to tweak timezone display.**
34. **Any administrative zone change needs scope, authorization, testing, and rollback.**
35. **Document “which time zone does the program use?”** with process and API evidence, not hostnames alone.

## 60. Self-Check Questions

1. How do `UTC`, `UTC offset`, and `time zone` differ?
2. Does setting `TZ` for one command make the system clock run faster?
3. Why does `Asia/Ho_Chi_Minh` differ from the offset `+07:00`?
4. Which time zones can contain rules changing offsets seasonally?
5. Is `%Z` from `date` an IANA zone ID?
6. What does `TZ=UTC0` typically mean in POSIX environments?
7. Does POSIX `TZ=UTC+7` match or invert ISO `+07:00`?
8. Why does POSIX `TZ=UTC-7` typically correspond to UTC+7?
9. Does `TZ=America/New_York` require zone rule data?
10. Why doesn't `TZ=... command` modify the parent shell variable?
11. Does `export TZ=...` automatically update an already-running process?
12. When `TZ` is unset, do programs always default to UTC?
13. Is `TZ=''` guaranteed to behave identically to unset across all implementations?
14. Does `date -u` change the system clock or just display/interpretation?
15. Does `date +%s` jump by 7 hours when setting `TZ=Asia/Ho_Chi_Minh`?
16. How do `%z` and `%Z` from `date` differ?
17. Why shouldn't you append `Z` to a local timestamp without UTC conversion?
18. Why can the same IANA ID yield different results in two containers?
19. Is `/etc/localtime` always a symlink?
20. Does `timedatectl` work in every Linux container?
21. What does `tzutil /g` read, and on which OS?
22. Which Windows ID typically corresponds to Vietnam?
23. Does Windows' `Eastern Standard Time` exclude DST?
24. In PowerShell, what does `[TimeZoneInfo]::Local` represent?
25. Why doesn't `$env:TZ` guarantee `Get-Date` on Windows displays Vietnam time?
26. Which .NET API converts a `DateTimeOffset` to an explicit zone?
27. Why might `FindSystemTimeZoneById` reject an IANA ID on a target runtime?
28. Does `[DateTimeOffset]::UtcNow.ToString('o')` depend on local zone?
29. Should `DateTimeKind.Unspecified` automatically be treated as UTC?
30. Is `LANG=vi_VN.UTF-8` how you set Vietnam's time zone?
31. What does `LC_TIME` do compared to `TZ`?
32. Why shouldn't GNU `date -d` appear in scripts claiming macOS portability?
33. Why can an SSH remote command print a different time than the local terminal?
34. Does setting `TZ=UTC0` inside a cron job guarantee cron triggers in UTC?
35. Is `CRON_TZ` supported by all cron implementations?
36. What different problems do systemd timer calendars and service environments solve?
37. What is a DST gap? Give an example of a nonexistent local time.
38. What is a DST fold? Give an example of two identical local times with different UTC instants.
39. Why does “tomorrow 09:00” differ from “after 24 hours” across a DST transition?
40. When should you use a monotonic clock instead of local wall-clock time?
41. If an API receives `2024-11-03 01:30` in New York, what information is missing?
42. Why is the abbreviation `CST` a poor zone identifier?
43. Why can a container with `TZ` set yet missing tzdb produce wrong results?
44. When DST laws change for future local schedules, how must data be updated?
45. Why shouldn't unit tests assert a “current local time” string?
46. Are a process's time zone and the OS time zone the exact same configuration scope?
47. If an app hardcodes UTC, will changing the container's `TZ` change the app's logs?
48. Why shouldn't `TZ` accept arbitrary user file/path strings?
49. Which layers must be separated when output shows both the wrong hour and garbled Vietnamese accents?
50. Outline the workflow to verify which zone a process actually uses.

**Guiding answers:** (1) reference time scale, shift at an instant, regional rule set; (2) no; (3) ID carries historical/future rules; (4) regions observing DST; (5) no; (6) UTC without DST under POSIX rules; (7) inverted sign; (8) POSIX offset is added to local to yield UTC; (9) on IANA systems it usually needs tzdb; (10) prefix assignment is command-scoped; (11) no; (12) no, uses OS/runtime default; (13) no; (14) only how `date` formats/reads UTC; (15) no, only execution-time delta; (16) numeric offset vs. name/abbreviation; (17) produces semantically wrong timestamp; (18) different tzdb/runtimes; (19) no; (20) no; (21) system zone ID on Windows; (22) `SE Asia Standard Time`; (23) no; (24) local zone per .NET runtime; (25) Windows/runtime lacks that contract; (26) `TimeZoneInfo.ConvertTime`; (27) mapping/OS/tzdb differences; (28) no; (29) no; (30) no; (31) formatting/language vs. conversion rules; (32) GNU flag differs from BSD `date`; (33) remote process/env/tzdb; (34) no; (35) no; (36) trigger schedule vs. worker process environment; (37) New York 2024-03-10 02:30; (38) New York 2024-11-03 01:30 at `-04:00` and `-05:00`; (39) calendar days can be 23 or 25 hours; (40) timeouts/durations; (41) offset or fold/disambiguation policy; (42) ambiguous; (43) runtime lacks zone rules; (44) update tzdb and recalculate schedules; (45) nondeterministic and zone-dependent; (46) no; (47) no; (48) risk of file-based `TZ` traversal and command-source injection; (49) instant/zone/locale/encoding; (50) identify process → API/runtime → env/explicit zone/OS default → tzdb → offset for instant → locale/format.

## 61. Quick Reference by Environment

| Task | Bash/Unix | PowerShell/.NET | Remember |
|---|---|---|---|
| Print current UTC | `date -u '+%Y-%m-%dT%H:%M:%SZ'` | `[DateTimeOffset]::UtcNow.ToString('o')` | Does not modify OS time zone |
| Print current local time | `date '+%Y-%m-%d %H:%M:%S %z'` | `[DateTimeOffset]::Now.ToString('o')` | Offset at current instant |
| Pick zone for one command | `TZ=Asia/Ho_Chi_Minh date ...` | Use explicit `TimeZoneInfo` | No single syntax across all runtimes |
| View system local zone | `timedatectl` if present / OS API | `tzutil /g` on Windows | Read-only; do not deploy |
| Choose zone ID | IANA/tzdb on common Unix | Windows ID or IANA if runtime supports | Test on target OS |
| Stable English formatting | `LC_TIME=C ...` | `InvariantCulture` / explicit format | Locale is not zone |
| Convert fixed instant | Limited GNU `date -d` / datetime API | `TimeZoneInfo.ConvertTime` | Avoid manual offset math |
| Daily recurring schedule | Scheduler zone and DST policy | Scheduler config and runtime zone | Job time zone ≠ trigger time zone |
| Debug container/CI | Inspect **process** env + tzdb | Query runtime/ID and app config | Never infer from host |
| Test DST | Fixed instant + zone data | Explicit zone conversion/tests | Handle gap and fold |

## 62. Conclusion

On many POSIX systems, `TZ` specifies **local-time conversion rules for a process**; it is not a machine-wide clock knob, and Windows/PowerShell runtimes do not support it identically. A UTC instant, an instant's offset, and a time zone ID carrying historical rules are **three distinct layers of information**. Locale and encoding sit at subsequent layers, shaping presentation rather than defining zones.

When writing shell scripts and automation, the durable pattern is: **store and exchange explicit UTC instants, convert to explicit time zones for display or scheduling, control tzdb and environment scope, and test critical DST boundaries**. In Bash, use `TZ=... command` or subshells for side-effect-free experiments; in PowerShell/.NET, use `DateTimeOffset` and `TimeZoneInfo` for portable results within supported APIs.

Always ask **“which process, which runtime, which rule set, which instant?”** before declaring a displayed time right or wrong. That foundation keeps logs, schedules, tests, and pipelines consistent across Windows, Linux, containers, SSH, and CI.
