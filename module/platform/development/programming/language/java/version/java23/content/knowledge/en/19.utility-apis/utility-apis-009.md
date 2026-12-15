# Testing OS, Locale, and Timezone Differences

Java utility APIs frequently interact with the runtime environment: user locale, system timezone, charset, filesystem, and file change notification mechanisms. The same code can produce different results when run on Windows, Linux, macOS, containers, or another filesystem provider. These differences are not necessarily JDK bugs; many behaviors are intentionally dependent on platform configuration or capabilities.

For reliable testing, distinguish two groups:

- **Application logic testing:** pin `Locale`, `ZoneId`, `Clock`, `Charset`, and input data so results do not depend on the machine running the test.
- **Environment integration testing:** deliberately run across multiple OSes, filesystems/providers, locales, and timezones to verify the application handles real-world differences properly.

Do not use your development machine's defaults as canonical expectations for every environment. Pin deterministic inputs, record environment details, and check filesystem capabilities before asserting a feature is supported.

## 1. Sources of Variation to Control

| Source | What Can Change? | How to Stabilize Tests |
| --- | --- | --- |
| OS and user settings | Default locale, timezone, environment charset, paths, and file attributes | Record environment; pass locale/timezone/charset explicitly |
| Locale and locale data | Decimal separator, thousands grouping, month/day names, currency display | Use explicit `Locale`; pin JDK/vendor when comparing localized strings verbatim |
| Timezone and TZDB | Offsets, DST, gaps/overlaps, future transition schedules | Use region `ZoneId`, `Clock.fixed`, record TZDB version |
| Charset | How bytes map to characters | Specify `StandardCharsets.UTF_8` or data contract charset |
| Filesystem provider/store | Case sensitivity, permissions, symlinks, attribute views, path syntax | Use temp directories, check actual capabilities and provider |
| `WatchService` | Event kinds, repeat counts, timing, ordering, overflow | Wait with timeout, accept coalescing, handle `OVERFLOW` by rescanning |

## 2. Recording the Environment Before Running Tests

When a test fails on a specific machine, you first need to know the actual JVM and environment. Do not record just "Windows" or "Linux"; record the JDK build, OS version, locale, timezone, charset, filesystem provider, and file store.

```java
import java.nio.charset.Charset;
import java.nio.file.FileSystems;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.ZoneId;
import java.time.zone.ZoneRulesProvider;
import java.util.Locale;

static void printEnvironment(Path probePath) throws Exception {
    var fileSystem = FileSystems.getDefault();
    FileStore store = Files.getFileStore(probePath);
    ZoneId zone = ZoneId.systemDefault();

    System.out.println("java.runtime.version=" + System.getProperty("java.runtime.version"));
    System.out.println("java.vendor=" + System.getProperty("java.vendor"));
    System.out.println("os.name=" + System.getProperty("os.name"));
    System.out.println("os.version=" + System.getProperty("os.version"));
    System.out.println("os.arch=" + System.getProperty("os.arch"));
    System.out.println("locale.default=" + Locale.getDefault().toLanguageTag());
    System.out.println("locale.format=" + Locale.getDefault(Locale.Category.FORMAT).toLanguageTag());
    System.out.println("locale.display=" + Locale.getDefault(Locale.Category.DISPLAY).toLanguageTag());
    System.out.println("timezone.default=" + zone.getId());
    if (zone.getRules().isFixedOffset()) {
        System.out.println("timezone.rules=fixed offset");
    } else {
        System.out.println("timezone.versions="
            + ZoneRulesProvider.getVersions(zone.getId()).keySet());
    }
    System.out.println("charset.default=" + Charset.defaultCharset().name());
    System.out.println("filesystem.provider="
        + fileSystem.provider().getClass().getName());
    System.out.println("filesystem.scheme=" + fileSystem.provider().getScheme());
    System.out.println("filesystem.separator=" + fileSystem.getSeparator());
    System.out.println("filesystem.store=" + store.name() + " / " + store.type());
    System.out.println("filesystem.posix=" + store.supportsFileAttributeView("posix"));
    System.out.println("filesystem.dos=" + store.supportsFileAttributeView("dos"));
}
```

Invoke this method with an existing temporary file or directory. Do not print sensitive information such as home paths, usernames, or environment variables containing secrets into public CI logs. For timezones, `ZoneRulesProvider.getVersions(zoneId)` reports the rule versions supplied by the provider; version formatting is provider-dependent, while TZDB typically uses a year followed by a letter.

## 3. Testing `Locale`: Do Not Depend on Machine Defaults

`Locale` represents language and cultural conventions, not timezone or charset. APIs like `NumberFormat`, `DateTimeFormatter`, and `Locale` display names may fall back to the default locale when no explicit locale is passed.

The default locale is initialized at JVM startup from the host environment and system properties such as:

- `user.language`, `user.script`, `user.country`, `user.variant`, `user.extensions`.
- Category-specific variants, such as `user.language.format`, `user.country.format`, `user.language.display`, and `user.country.display`.

Java distinguishes two primary categories:

| Category | Purpose |
| --- | --- |
| `Locale.Category.FORMAT` | Formatting numbers, dates, times, currency, and localized data |
| `Locale.Category.DISPLAY` | Display names for languages, countries, and locale values |

Locale data is supplied by the runtime or installed `LocaleServiceProvider` implementations and can change across JDK releases. Therefore, tests comparing verbatim localized strings should pin the JDK/vendor/build and locale provider. When testing only business logic, verify parsed values or result structure instead of hard-coding an exact display sentence.

### Passing `Locale` Explicitly

```java
import java.text.NumberFormat;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Locale;

Locale vietnamese = Locale.forLanguageTag("vi-VN");
Locale german = Locale.GERMANY;

NumberFormat vietnameseNumber = NumberFormat.getNumberInstance(vietnamese);
NumberFormat germanNumber = NumberFormat.getNumberInstance(german);

System.out.println(vietnameseNumber.format(12345.67));
System.out.println(germanNumber.format(12345.67));

LocalDate date = LocalDate.of(2026, 11, 29);
DateTimeFormatter localized = DateTimeFormatter
    .ofLocalizedDate(FormatStyle.LONG)
    .withLocale(vietnamese);

System.out.println(localized.format(date));
```

Display results depend on locale data. Do not call `NumberFormat.getInstance()` or `DateTimeFormatter.ofLocalizedDate(...)` without a locale in tests and expect every machine to return the same string.

### Using `Locale.ROOT` for Machine-Readable Formats

If a string is a protocol, file format, or value that must remain stable across machines, use a fixed format and a neutral locale:

```java
LocalDate date = LocalDate.of(2026, 11, 29);
DateTimeFormatter machineFormat =
    DateTimeFormatter.ofPattern("uuuu-MM-dd", Locale.ROOT);

String serialized = machineFormat.format(date);
if (!"2026-11-29".equals(serialized)) {
    throw new AssertionError("Unexpected machine date: " + serialized);
}
```

`Locale.ROOT` is suited for data not tied to a user's language. For display content, choose the locale from the user profile or request rather than reading the global default.

### Do Not Mutate the Default Locale in Parallel Tests

`Locale.setDefault(...)` and `Locale.setDefault(category, ...)` mutate JVM-wide state. Other concurrently running tests may inadvertently pick up the new locale, causing order-dependent or flaky failures. Prefer passing `Locale` directly into APIs.

If default behavior must be tested, launch a separate JVM with system properties set from the start:

```bash
java \
  -Duser.language=vi \
  -Duser.country=VN \
  -Duser.language.format=vi \
  -Duser.country.format=VN \
  -Duser.language.display=en \
  -Duser.country.display=US \
  -jar utility-tests.jar
```

Do not rely on `System.setProperty("user.language", ...)` mid-test to change the default locale; the `Locale` Javadoc states that an already-established default does not automatically update when system properties change. If a test must call `Locale.setDefault`, run it isolated or sequentially and restore the original value in a `finally` block.

## 4. Testing Timezones and DST with `java.time`

A timezone is a set of rules converting between `Instant` and local date-times. Use region IDs such as `Asia/Ho_Chi_Minh`, `Europe/Paris`, or `America/New_York` when historical rules and DST are needed. Fixed offsets like `+07:00` do not carry a region's policy-driven transition schedule.

Do not use three-letter abbreviations such as `CST`, `PST`, or `AST` to select regions. They are ambiguous and deprecated in `TimeZone` because the same abbreviation can denote multiple different timezones. Use unambiguous IANA region IDs.

### Pin `Clock` Instead of Calling `now()` Directly

Zero-argument `LocalDate.now()`, `LocalDateTime.now()`, and `ZonedDateTime.now()` use the system clock and default timezone. This makes tests depend on execution time, host timezone, and prone to failing around midnight.

Inject `Clock` instead:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-11-29T16:30:00Z"),
    zone
);

LocalDate today = LocalDate.now(fixedClock);
```

The test always sees the same instant and timezone. When advancing time must be tested, wrap the fixed clock with `Clock.offset(...)` rather than waiting on a real clock.

### Understanding Gaps and Overlaps During DST Transitions

When clocks change, mapping from `LocalDateTime` to an offset has three cases:

| Case | Valid Offsets | Meaning |
| --- | ---: | --- |
| Normal | 1 | Local date-time has exactly one offset |
| Gap | 0 | Clocks spring forward; an interval of local time does not exist |
| Overlap | 2 | Clocks fall back; an interval of local time occurs twice |

`ZoneRules.getValidOffsets(localDateTime)` returns the list of valid offsets. `getTransition(localDateTime)` returns the transition if the time lies in a gap or overlap. Do not simply call `getOffset(localDateTime)` and assume the returned offset is the sole valid offset for a local time inside a transition.

Example verifying transitions in `America/New_York`:

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.zone.ZoneRules;
import java.time.zone.ZoneOffsetTransition;
import java.util.List;

ZoneId zone = ZoneId.of("America/New_York");
ZoneRules rules = zone.getRules();

LocalDateTime gapTime = LocalDateTime.of(2024, 3, 10, 2, 30);
List<ZoneOffset> gapOffsets = rules.getValidOffsets(gapTime);
ZoneOffsetTransition gap = rules.getTransition(gapTime);

if (!gapOffsets.isEmpty() || gap == null || !gap.isGap()) {
    throw new AssertionError("Expected a DST gap");
}

LocalDateTime overlapTime = LocalDateTime.of(2024, 11, 3, 1, 30);
List<ZoneOffset> overlapOffsets = rules.getValidOffsets(overlapTime);
ZoneOffsetTransition overlap = rules.getTransition(overlapTime);

if (overlapOffsets.size() != 2 || overlap == null || !overlap.isOverlap()) {
    throw new AssertionError("Expected a DST overlap");
}

ZonedDateTime earlier = ZonedDateTime.ofLocal(
    overlapTime, zone, overlapOffsets.get(0)
);
ZonedDateTime later = ZonedDateTime.ofLocal(
    overlapTime, zone, overlapOffsets.get(1)
);

if (earlier.toInstant().equals(later.toInstant())) {
    throw new AssertionError("Overlap must identify two different instants");
}
```

These dates are historical transitions for the chosen zone. For integration tests relying on TZDB, log the JDK build and rule version to know which timezone data was used.

### Default Behavior of `ZonedDateTime`

When constructing a `ZonedDateTime` from a `LocalDateTime` and `ZoneId`:

- In a gap, `ZonedDateTime.of(...)` pushes the local time forward by the gap duration.
- In an overlap, it picks the earlier offset unless a prior offset is preserved.
- You can choose explicitly via `withEarlierOffsetAtOverlap()` or `withLaterOffsetAtOverlap()`.

Tests should confirm the desired business policy—for example, whether an appointment at 02:30 during a gap is rejected, moved to the next valid time, or converted to an instant under a custom rule. Do not let default API behavior inadvertently dictate scheduling or billing policy.

### Pinning Timezone Data and Separating Logic Tests from TZDB Tests

Timezone rules are set by governments and can change. The JDK uses TZDB by default; a JDK update can bring new rule data. For integration tests depending on a real transition, record:

```java
var versions = ZoneRulesProvider.getVersions("America/New_York");
System.out.println("TZDB versions: " + versions.keySet());
```

For algorithm tests that must be completely independent of host data, you can construct synthetic `ZoneRules` using `ZoneRules.of(...)` and `ZoneOffsetTransition.of(...)`. This is suited for deterministically testing gap/overlap handling; integration tests should still run against real region IDs to catch TZDB updates.

## 5. Testing Default Timezone in Isolation

`ZoneId.systemDefault()` obtains the JVM's default timezone via `TimeZone.getDefault()`. This default may be derived from `user.timezone` or platform timezone settings and cached. `ZoneId.systemDefault()` updates when the system default timezone is changed.

To test whether the application uses the default timezone properly, run a separate process:

```bash
java -Duser.timezone=UTC -jar utility-tests.jar
```

Inside that process, verify `ZoneId.systemDefault().getId()` or `TimeZone.getDefault().getID()`. Do not modify `user.timezone` via `System.setProperty` inside the same JVM and assume cached timezones will update as desired. If a test must alter the default, use `TimeZone.setDefault(...)` in isolation, sequentially, and restore state in `finally`.

For application logic, passing `ZoneId` or `Clock` explicitly is preferable. Test the default timezone only at the environment-integration layer, where host-dependent behavior is genuinely what needs verification.

## 6. Charset: Default UTF-8 Does Not Mean Relying on Defaults

Since JDK 18, UTF-8 is the default charset across operating systems per JEP 400. In JDK 27, `Charset.defaultCharset()` returns UTF-8 unless an implementation permits overriding it in its own way. Oracle JDK supports `-Dfile.encoding=COMPAT` to reproduce pre-JDK-18 host-environment charsets; this is a compatibility mode for migration testing, not something to rely on for new file formats.

For interchange data, configuration files, machine-readable logs, or test fixtures, specify the charset explicitly:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

String expected = "Tiếng Việt — café — 日本語 — 😀";
Path file = Files.createTempFile("charset-test-", ".txt");

Files.writeString(file, expected, StandardCharsets.UTF_8);
String actual = Files.readString(file, StandardCharsets.UTF_8);

if (!expected.equals(actual)) {
    throw new AssertionError("UTF-8 round-trip failed");
}
```

This test verifies a UTF-8 round-trip independently of the host's default charset. You can add tests reading pre-generated fixture files from another system to verify byte-level compatibility.

### Distinguishing Default Charset from Console Encodings

`Charset.defaultCharset()` is not necessarily the charset of `System.in`, `System.out`, or `System.err`. The JDK exposes separate properties `stdin.encoding`, `stdout.encoding`, and `stderr.encoding`; these values are set according to the platform/user environment and may differ from `file.encoding`. `Console.charset()` provides the `Console`'s charset when a `Console` exists.

Therefore:

- Use an explicit charset when reading/writing files and protocols.
- When testing interactive input/output, inspect the encoding of the corresponding stream.
- Do not compare console output bytes against `Charset.defaultCharset()` without verifying `stdout.encoding`.
- In CI without a terminal, `System.console()` may be `null`; console tests should run in a real terminal environment or be separated.

If you need to test the default charset, launch a separate process with the target JVM configuration and log `Charset.defaultCharset()`, `file.encoding`, and `native.encoding`. Do not change `file.encoding` via `System.setProperty` after JVM startup expecting APIs using the default charset to follow suit.

## 7. Filesystem: Providers, Paths, and Capabilities

`Files` is a facade; most operations delegate to the `FileSystemProvider` associated with the `Path`. The default provider has URI scheme `file` and exposes the filesystem accessible to the JVM on the host. Additional providers can be installed for other filesystems, such as archive filesystems or virtual filesystems.

Do not assume every `Path` belongs to the default filesystem. A `Path` is tied to the provider that created it; `Path` objects from different providers may not be comparable or combinable. `Path.toFile()` is also unsupported for many providers incompatible with `java.io.File`.

### Constructing `Path` by Components Rather Than Hard-Coding Separators

```java
import java.nio.file.FileSystems;
import java.nio.file.Path;

var fileSystem = FileSystems.getDefault();
Path config = fileSystem.getPath("config", "application.properties");

System.out.println("separator=" + fileSystem.getSeparator());
System.out.println("path=" + config);
```

Avoid string concatenation like `"config\\application.properties"` or assuming every OS uses `/`. `Path.of("config", "application.properties")` also constructs a path from components using the default filesystem.

### Recording the Provider and Installed Providers

```java
import java.nio.file.FileSystems;

var defaultFileSystem = FileSystems.getDefault();
System.out.println(defaultFileSystem.provider().getClass().getName());
System.out.println(defaultFileSystem.provider().getScheme());

FileSystems.installedProviders().forEach(provider ->
    System.out.println(provider.getScheme() + " -> "
        + provider.getClass().getName())
);
```

Do not assert the order of `installedProviders()`: provider loading order is implementation-specific. The default provider may also be wrapped by another provider if `java.nio.file.spi.DefaultFileSystemProvider` is configured.

### Checking Capabilities Instead of Guessing the OS

Filesystems and file stores may support different attribute views. For example, `posix` provides owner/group and permission bits; `dos` provides read-only, hidden, system, and archive attributes. Do not assume that running on Linux means every mount supports full POSIX semantics, or that running on Windows means every volume supports the same set of attributes.

```java
import java.nio.file.Files;
import java.nio.file.Path;

Path directory = Files.createTempDirectory("fs-capability-");
var store = Files.getFileStore(directory);

System.out.println("store=" + store.name() + " / " + store.type());
System.out.println("posix=" + store.supportsFileAttributeView("posix"));
System.out.println("dos=" + store.supportsFileAttributeView("dos"));
System.out.println("acl=" + store.supportsFileAttributeView("acl"));
```

Run assertions on POSIX permissions only if `supportsFileAttributeView("posix")` returns `true`. When creating a file with initial permissions, actual values may differ from requested ones due to policies like umask. If a feature is unsupported, tests should be marked inapplicable or skipped with a reason rather than reporting an application failure.

### Case Sensitivity and File Names

There is no universal case-sensitivity rule across all filesystems. A single OS can mount multiple volumes with different semantics. Use a temporary directory to probe rather than hard-coding assumptions:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path directory = Files.createTempDirectory("case-probe-");
Path original = directory.resolve("CaseProbe.txt");
Path alternateCase = directory.resolve("caseprobe.txt");

Files.writeString(original, "probe", StandardCharsets.UTF_8);

boolean alternateExists = Files.exists(alternateCase);
boolean sameFile = alternateExists && Files.isSameFile(original, alternateCase);

System.out.println("alternateExists=" + alternateExists);
System.out.println("sameFile=" + sameFile);
```

If `alternateCase` resolves to the same file, the filesystem treats names case-insensitively for that probe. If it does not exist, the filesystem may be case-sensitive. Use `Files.isSameFile(...)` to verify file identity; `Path.equals(...)` only compares path representations per provider semantics and does not replace a file-identity check.

Beyond case sensitivity, test accented names, Unicode normalization, forbidden characters, reserved names, path lengths, symlinks, and access permissions. These rules can depend on filesystem, mount options, user privileges, and OS version.

### Symlinks and Permissions Are Not Uniform Capabilities

`Files.createSymbolicLink(...)` may be unsupported or rejected by OS privileges. In some Windows environments, creating symlinks depends on privileges or Developer Mode; on Unix, permissions and mount options also affect it. Classify `UnsupportedOperationException`, `AccessDeniedException`, and I/O errors according to environmental conditions, and keep a dedicated test on the real deployment target if the application strictly requires symlinks.

## 8. Testing `WatchService` by Semantics, Not Rigid Event Sequences

`WatchService` watches changes in a registered directory or object. Providers may use native notification facilities or polling mechanisms. Thus, event delivery timing, order, event count, and detection of very short-lived files can all differ across OSes and providers.

Things not to assume:

- A single file write always produces exactly one `ENTRY_MODIFY`.
- `ENTRY_CREATE`, `ENTRY_MODIFY`, and `ENTRY_DELETE` always arrive in a fixed order.
- Events arrive instantaneously.
- Every change on a remote filesystem is detected.
- Files created and deleted very rapidly are always detected by a polling provider.
- A modify event means the writing program has finished writing the file.

When a provider drops events due to overload, `WatchService` can emit `OVERFLOW`. Upon receiving `OVERFLOW`, the consumer must rescan directory state to synchronize rather than trying to infer lost changes from remaining events.

### `WatchService` Test Pattern

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardWatchEventKinds;
import java.nio.file.WatchEvent;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

Path directory = Files.createTempDirectory("watch-test-");
Path createdFile = directory.resolve("new-entry.txt");

try (WatchService watcher = directory.getFileSystem().newWatchService()) {
    directory.register(
        watcher,
        StandardWatchEventKinds.ENTRY_CREATE,
        StandardWatchEventKinds.ENTRY_MODIFY,
        StandardWatchEventKinds.ENTRY_DELETE
    );

    Files.writeString(createdFile, "first version", StandardCharsets.UTF_8);

    boolean overflow = false;
    boolean createObserved = false;
    long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(10);

    while (!createObserved && !overflow) {
        long remaining = deadline - System.nanoTime();
        if (remaining <= 0) {
            break;
        }

        WatchKey key = watcher.poll(remaining, TimeUnit.NANOSECONDS);
        if (key == null) {
            break;
        }

        for (WatchEvent<?> event : key.pollEvents()) {
            if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
                overflow = true;
                continue;
            }

            if (event.kind() == StandardWatchEventKinds.ENTRY_CREATE
                    && event.context() instanceof Path relative
                    && relative.getFileName().toString().equals("new-entry.txt")) {
                createObserved = true;
            }

            // event.count() can be greater than 1 if events were coalesced.
        }

        if (!key.reset()) {
            throw new AssertionError("Watch registration is no longer valid");
        }
    }

    if (!createObserved && !overflow) {
        throw new AssertionError("No create event received before timeout");
    }

    if (overflow) {
        // Rescan directory and rebuild the application's view of its contents.
        try (var entries = Files.list(directory)) {
            entries.forEach(System.out::println);
        }
    }

    // Use actual file state to verify postconditions.
    if (!Files.exists(createdFile)) {
        throw new AssertionError("Created file is missing");
    }
}
```

In real tests, you may need to loop `poll(...)` until a deadline to receive relevant events, because a key can be signalled multiple times and an event can represent multiple occurrences via `count()`. Do not wait indefinitely; use a timeout and log the provider/OS on failure. On `OVERFLOW`, rescanning is a mandatory synchronization step.

`FileSystem.newWatchService()` is an optional operation for filesystem providers in general; unsupported providers may throw `UnsupportedOperationException`. The JDK's default provider must support `WatchService`, but observation details still depend on OS, filesystem, and local/remote storage.

## 9. Multi-Environment Test Matrix

You do not need to run every full Cartesian combination if costs are too high. Pick a matrix covering the variations that affect the application:

| Axis | Recommended Test Set | What to Verify |
| --- | --- | --- |
| OS | Windows, Linux, macOS | Paths, permissions, symlinks, file stores, and `WatchService` |
| JDK | Production JDK 27 build/vendor; other supported JDKs if needed | Locale data, TZDB, charset behavior, and runtime compatibility |
| Locale | `vi-VN`, `en-US`, `de-DE`, `Locale.ROOT` | Decimal/grouping, date formats, display names, parsing |
| Timezone | `UTC`, `Asia/Ho_Chi_Minh`, `America/New_York`, or business DST zones | Default timezone, offsets, gaps/overlaps, and instant/local conversions |
| Charset | Explicit UTF-8; default charset; `COMPAT` only when testing migration on supporting JDKs | File round-trips, import/export, console separately |
| Filesystem | Default local FS; auxiliary providers used by app; network mounts if any | Case, Unicode names, attribute views, symlinks, file locking |
| `WatchService` | Local directories; other/network providers if supported in deployment | Event latency, coalescing, overflow, reset, and rescan |

A sensible CI pipeline can run unit tests with pinned locale/timezone/charset on every OS, then run dedicated integration tests for filesystem and `WatchService` on each runner. If production uses NFS, SMB, container bind mounts, or cloud provider volumes, include a stage running on that corresponding storage type; local filesystem tests do not represent remote storage.

## 10. Separating Unit Tests, Integration Tests, and Process-Default Tests

| Test Type | Objective | How to Configure |
| --- | --- | --- |
| Unit test | Verify formatting algorithms, time conversions, parsing | Pass explicit `Locale`, `ZoneId`, `Clock`, `Charset` |
| TZDB integration test | Verify real region rules and DST | Pick region IDs, record JDK/TZDB version, specify expected transitions |
| Process-default test | Verify JVM-detected default locale/timezone/charset | Fork a new JVM with `-Duser.*`, `-Dfile.encoding` as appropriate |
| Filesystem integration test | Verify provider, attributes, permissions, symlinks, paths | Temp directory on target file store and OS |
| `WatchService` integration test | Verify event notification and rescan | Existing directory on target provider, bounded timeout, and overflow handling |

Do not mutate JVM-wide default locale/timezone/charset in parallel unit tests. These global settings should be established at process startup or passed as explicit dependencies.

## 11. Common Pitfalls

- **Using `Locale.getDefault()` in logic needing deterministic output:** pass an explicit locale; use `Locale.ROOT` for machine-readable data.
- **Testing only the default FORMAT locale:** display names can use a separate DISPLAY locale.
- **Comparing localized output verbatim across different JDKs:** locale data can change; pin the JDK or verify structure/parsed values.
- **Using timezone abbreviations like `CST` or `PST`:** choose explicit IANA region IDs.
- **Using `LocalDateTime.now()` in tests:** inject `Clock.fixed(...)` to control the point in time.
- **Assuming a local time always has one offset:** check gaps and overlaps using `ZoneRules.getValidOffsets(...)`.
- **Ignoring TZDB changes:** record rule versions and re-test when upgrading JDKs or updating timezone data.
- **Assuming the default charset still follows Windows codepages:** JDK 18+ defaults to UTF-8; specify charsets in every file/protocol contract.
- **Equating file charset with console charset:** inspect `stdout.encoding`, `stdin.encoding`, or `Console.charset()` when testing consoles.
- **Hard-coding path separators or assuming case sensitivity:** build `Path` by components and probe the filesystem.
- **Assuming POSIX/DOS attributes always exist:** check `FileStore.supportsFileAttributeView(...)` first.
- **Asserting a single `WatchService` event:** allow event counts/coalescing and do not hard-code ordering.
- **Ignoring `OVERFLOW`:** rescan the directory to synchronize state.
- **Treating `ENTRY_MODIFY` as a completed file write:** coordinate with the producer, using atomic renames or an explicit completion protocol.
- **Testing only on local disk when production uses remote mounts:** add integration tests on the actual storage type.

## 12. Workflow for Designing Reproducible Tests

1. Identify which behaviors depend on locale, timezone, charset, OS, or filesystem.
2. For pure logic, pass `Locale`, `ZoneId`, `Clock`, and `Charset` explicitly.
3. For default-setting tests, fork a new process and pin system properties from startup.
4. Use fixed dates/times; test normal times, DST gaps, and overlaps separately.
5. Record the JDK build and TZDB version when tests depend on real timezone rules.
6. Use temporary files/directories on the target filesystem; record provider, `FileStore`, and attribute views.
7. Probe case sensitivity, symlinks, and permissions instead of guessing from OS names.
8. For `WatchService`, wait with timeouts, handle event counts and `OVERFLOW`, and reconcile filesystem state.
9. Run CI across OSes, locales, timezones, and storage representative of production.
10. Archive the environment snapshot alongside test logs so failures can be reproduced.

Good multi-environment testing does not try to force every machine to produce the same defaults. It separates deterministic logic from legitimately platform-dependent behavior, pins inputs where reproducibility is needed, and checks capabilities before relying on optional features. This approach catches real bugs caused by locale, DST, encoding, filesystem, and `WatchService` differences without turning valid OS variations into false test failures.

## References

- [Locale — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Locale.html) — default locale, DISPLAY/FORMAT categories, BCP 47, and locale data.
- [DateTimeFormatter — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/format/DateTimeFormatter.html) — formatters with explicit locale, zone, and patterns.
- [Clock — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Clock.html) — `fixed`, `offset`, and dependency injection for time testing.
- [ZoneId — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/ZoneId.html) — region IDs and system default timezone.
- [ZoneRules — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/zone/ZoneRules.html) — valid offsets, transitions, gaps, and overlaps.
- [ZoneRulesProvider — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/zone/ZoneRulesProvider.html) — TZDB provider and rule versions.
- [Charset — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/Charset.html) — default charset UTF-8 and `file.encoding`.
- [Supported Encodings — Java SE 27](https://docs.oracle.com/en/java/javase/27/intl/supported-encodings.html) — default charset, `COMPAT`, native encoding, and console stream encodings.
- [FileSystems — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/FileSystems.html) — default filesystem and provider loading.
- [FileSystem — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/FileSystem.html) — path factory, file stores, attribute views, and `WatchService`.
- [FileSystemProvider — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/spi/FileSystemProvider.html) — provider SPI and schemes.
- [Path — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Path.html) — path components, provider association, and interoperability.
- [FileStore — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/FileStore.html) — checking supported attribute views.
- [PosixFileAttributeView — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/attribute/PosixFileAttributeView.html) — POSIX permissions and umask.
- [DosFileAttributeView — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/attribute/DosFileAttributeView.html) — DOS attributes.
- [WatchService — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchService.html) — platform dependencies, event timing, remote filesystems, and overflow.
- [WatchKey — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchKey.html) — `pollEvents`, `reset`, and lifecycle.
- [WatchEvent — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchEvent.html) — event kind, count, and context.
- [JEP 400: UTF-8 by Default](https://openjdk.org/jeps/400) — change to the default charset since JDK 18.
