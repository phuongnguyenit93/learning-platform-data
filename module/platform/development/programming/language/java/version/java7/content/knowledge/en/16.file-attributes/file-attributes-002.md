# File Creation, Modification, and Access Times with `FileTime` in Java 7+

> **Topic:** Reading and handling the three timestamps of a file/directory: **creation time** (`creationTime`), **last modified time** (`lastModifiedTime`), and **last access time** (`lastAccessTime`). Java NIO.2 provides `java.nio.file.attribute.FileTime`, `BasicFileAttributes`, `BasicFileAttributeView`, and `Files` methods since **Java 7**. These APIs **remain in active use in Java 17+**. This lesson clearly distinguishes values on the timeline, time-zone display formatting, file-system precision, availability of each attribute, update operations, and risks of using timestamps as business evidence.

## 1. What Timestamps Can a File Have?

A path such as `reports/summary.txt` has more than just a name and contents. A file system can maintain metadata describing **points in time associated with the object**.

| Attribute | Java API | Question Answered | Caveat |
| --- | --- | --- | --- |
| **Creation time** | `creationTime()` | When was the object created according to file-system metadata? | Not every system stores a true creation time |
| **Last modified time** | `lastModifiedTime()` | When was content/metadata most recently considered modified per the provider? | May change on write, be updated manually, or be rounded |
| **Last access time** | `lastAccessTime()` | When does metadata record the last access? | Many file systems disable, delay, or throttle atime updates |

They are often referred to as **birth/creation time**, **mtime**, and **atime** in operating-system documentation. Do not equate **creation time** with the Unix/POSIX **ctime** field: in many Unix contexts, *ctime* is the **status/metadata change time**, not the file creation time. The `BasicFileAttributes.creationTime()` API must not be assumed by default to mean Unix ctime.

### 1.1. Scenario Example

A file created at 09:00, rewritten at 10:30, and then read at 11:00 might have:

```text
creationTime      = 09:00  (when created per metadata)
lastModifiedTime  = 10:30  (when content was modified)
lastAccessTime    = 11:00  (if the file system updates access time)
```

This is a **conceptual model**, not a rule that all file systems always store these three values that way. Some systems lack creation time, some do not update last access on every read, and some applications deliberately adjust timestamps after copying or importing.

**Main takeaway:** the three attributes have distinct names and meanings, but do not necessarily reflect an accurate, complete, or tamper-proof activity log.

### 1.2. `Path` and `FileTime` Have Different Roles

- `Path` identifies **a file/directory location** for a provider, such as `Path.of("data","report.txt")`.
- `Files` performs **file-system access** and reads/writes metadata.
- `BasicFileAttributes` is the **read attribute set** at a point in time, containing the three timestamps and properties like `size` and `isRegularFile`.
- `FileTime` is a **data type representing a point in time**, not an open-file object; it contains no path and does not update automatically when a file changes.

Do not confuse creating a new `FileTime` with changing a file's timestamp. Only calls to `Files.setLastModifiedTime`, `BasicFileAttributeView.setTimes`, or equivalent attribute APIs **request a metadata update** on the file.

## 2. Imports and APIs to Know

Common imports:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.LinkOption;
import java.nio.file.attribute.FileTime;
import java.nio.file.attribute.BasicFileAttributes;
import java.nio.file.attribute.BasicFileAttributeView;
import java.time.Instant;
import java.time.ZoneId;
import java.util.concurrent.TimeUnit;
```

Commonly used APIs:

```java
BasicFileAttributes attrs =
        Files.readAttributes(path, BasicFileAttributes.class);

FileTime created = attrs.creationTime();
FileTime modified = attrs.lastModifiedTime();
FileTime accessed = attrs.lastAccessTime();

FileTime justModified = Files.getLastModifiedTime(path);
Files.setLastModifiedTime(path, desiredModifiedTime);

BasicFileAttributeView view =
        Files.getFileAttributeView(path, BasicFileAttributeView.class);
view.setTimes(newModified, newAccessed, newCreated);
```

These are **snippets inside a method that already has `path` and the corresponding `FileTime` values**, and must handle or declare `IOException`. They are not a standalone Java program to copy verbatim into a file.

### 2.1. Do We Need External Libraries?

No. `FileTime` is in the JDK's `java.base` module; `Files`, `Path`, and the basic attribute interfaces are also part of the Java standard library.

**Version milestones:**

- **Java 7:** NIO.2 `Path`, `Files`, `FileTime`, `BasicFileAttributes`, `BasicFileAttributeView`, `FileTime.fromMillis`, `FileTime.from(long,TimeUnit)`, `FileTime.toMillis`, and `setTimes`.
- **Java 8:** `java.time.Instant` and `FileTime.from(Instant)`/`toInstant()` conversions; modern UTC/zone representations.
- **Java 11:** `Path.of(...)`, `Files.writeString(...)`, and `Files.readString(...)` are used to keep Java 17 examples concise.
- **Java 17+:** all of the above APIs remain supported. When a project actually targets Java 7 builds, replace newer helpers accordingly, without needing to fall back to `java.io.File` to read these three timestamps.

## 3. What Does `FileTime` Represent?

`FileTime` is an immutable value type representing **a point on the timeline**. It does not carry a display time zone, is not “local machine date-time”, and does not indicate where the file was created.

When `FileTime` uses an epoch value, the baseline is:

```text
1970-01-01T00:00:00Z  (Unix epoch / UTC)
```

The `Z` denotes UTC. Epoch numbers can be negative for points in time **before** the epoch.

Creating `FileTime`:

```java
FileTime t1 = FileTime.fromMillis(1_577_934_245_123L);
FileTime t2 = FileTime.from(1_577_934_245L, TimeUnit.SECONDS);
FileTime t3 = FileTime.from(
        Instant.parse("2020-01-02T03:04:05.123Z"));
```

This is a Java 8+ snippet because it uses `Instant`. Note: `t1` and `t3` represent the same instant to the millisecond in the example, whereas `t2` only has second precision and is 123 milliseconds earlier.

Reading `FileTime`:

```java
long epochMilliseconds = t1.toMillis();
Instant instant = t1.toInstant();
long seconds = t1.to(TimeUnit.SECONDS);
```

This is a snippet with `t1` already declared.

### 3.1. Do Not Multiply or Divide by 1,000 by Guesswork

`FileTime.fromMillis(value)` interprets its parameter as **milliseconds since the epoch**. `FileTime.from(value, TimeUnit.SECONDS)` interprets its parameter as **seconds**. Passing 1,577,934,245 into the milliseconds overload when the true source is in seconds produces a result wildly far from the intended instant.

Store clear field names such as `epochMillis` and `epochSeconds`; use `TimeUnit` or `Instant` to avoid unit mix-ups.

### 3.2. `equals` and `compareTo`

`FileTime` supports `equals` and `compareTo` to check for the **same instant** or **chronological order**. Do not call `toString()` and compare lexicographically.

Example:

```java
boolean same = first.equals(second);
boolean newer = first.compareTo(second) > 0;
```

This is a snippet with two `FileTime` variables `first` and `second`. Comparison is by timeline instant, independent of how strings are formatted for the UI.

### 3.3. `FileTime` Is Immutable, but File Metadata Is Not Immutable

`FileTime.fromMillis(...)` creates a value object. After `Files.readAttributes` returns a `FileTime` object, if another process modifies the timestamp on disk, **the previously read `FileTime` does not change automatically**. To get fresh data, re-read attributes from the file system.

Conversely, a value created with `FileTime.from(...)` is not automatically persisted to a file. You must use a metadata-writing API and handle potential errors.

## 4. Program 1: `FileTime`, `Instant`, UTC, and Time Zones

Save as `FileTimeValuesDemo.java`:

```java
import java.nio.file.attribute.FileTime;
import java.time.Instant;
import java.time.ZoneId;
import java.util.concurrent.TimeUnit;

public class FileTimeValuesDemo {
    public static void main(String[] args) {
        Instant instant = Instant.parse("2020-01-02T03:04:05.123Z");
        FileTime exact = FileTime.from(instant);
        FileTime millis = FileTime.fromMillis(instant.toEpochMilli());
        FileTime seconds = FileTime.from(instant.getEpochSecond(), TimeUnit.SECONDS);

        System.out.println("instant=" + exact.toInstant());
        System.out.println("epochMillis=" + exact.toMillis());
        System.out.println("millisEqual=" + exact.equals(millis));
        System.out.println("secondsEqual=" + exact.equals(seconds));
        System.out.println("secondsInstant=" + seconds.toInstant());
        System.out.println("hcmLocal=" +
                exact.toInstant().atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
                        .toLocalDateTime());
        System.out.println("exactIsLater=" + (exact.compareTo(seconds) > 0));
    }
}
```

Compile and run with JDK 17:

```bash
javac -encoding UTF-8 --release 17 FileTimeValuesDemo.java
java FileTimeValuesDemo
```

**Compiled and verified** stdout:

```text
instant=2020-01-02T03:04:05.123Z
epochMillis=1577934245123
millisEqual=true
secondsEqual=false
secondsInstant=2020-01-02T03:04:05Z
hcmLocal=2020-01-02T10:04:05.123
exactIsLater=true
```

### 4.1. Line-by-Line Explanation

- `instant` ends with `Z` -> instant in UTC.
- `epochMillis=1577934245123` is the millisecond count since the epoch, unattached to any time zone.
- `millisEqual=true` because the source has millisecond precision; `FileTime.fromMillis` restores the same instant.
- `secondsEqual=false` because the seconds-based version drops the fractional 123 milliseconds.
- `hcmLocal` displays the **same instant** in the `Asia/Ho_Chi_Minh` time zone on the example date, namely UTC+07:00. No operation “changed the file timestamp value”.
- `exactIsLater=true` because `exact` is 123 milliseconds later than `seconds`.

In applications, `FileTime.toInstant()` pairs well with `ZonedDateTime` or `DateTimeFormatter` when displaying in a user's time zone. **Do not** manually add 7 hours to epoch milliseconds and store it as a different timestamp.

### 4.2. How Do `Instant` and `LocalDateTime` Differ?

`Instant` identifies an absolute point on the UTC timeline. `LocalDateTime` is a date-time representation **without time-zone/offset information**. In the demo, `atZone(ZoneId.of(...))` converts `Instant` to local time **for display**. `toLocalDateTime()` only strips the zone information from the final **display value**.

If an application stores `LocalDateTime` instead of `Instant` without storing the time zone or offset rule, discrepancies can occur when moving machines, switching zones, encountering DST in other regions, or parsing historical instants. Prefer storing `Instant`/epoch or `FileTime` per contract, then formatting at the UI layer.

## 5. Precision: Nanoseconds, Milliseconds, and Provider Limits

`FileTime` can represent instants at different resolutions, but **a file system is not required to store timestamps accurately down to the nanosecond**.

There are **two levels of precision**:

1. **Java `FileTime` value:** can be created from nanoseconds, microseconds, milliseconds, seconds, etc., via `TimeUnit`.
2. **Timestamp on the file system:** constrained by the resolution, epoch, and range supported by the file store/provider. When set, the value may be rounded/truncated or unsupported.

Do not confuse “the data type can represent nanoseconds” with “the user's disk always stores timestamps to the nanosecond”.

### 5.1. Program 2: Precision Loss When Converting to Milliseconds

Save as `FileTimePrecisionDemo.java`:

```java
import java.nio.file.attribute.FileTime;
import java.util.concurrent.TimeUnit;

public class FileTimePrecisionDemo {
    public static void main(String[] args) {
        FileTime precise = FileTime.from(1_234_567_890L, TimeUnit.NANOSECONDS);
        FileTime truncated = FileTime.fromMillis(precise.toMillis());
        System.out.println("instant=" + precise.toInstant());
        System.out.println("millis=" + precise.toMillis());
        System.out.println("millisEqual=" + precise.equals(truncated));
        System.out.println("negativeSecond=" +
                FileTime.from(-1, TimeUnit.SECONDS).toInstant());
    }
}
```

```bash
javac -encoding UTF-8 --release 17 FileTimePrecisionDemo.java
java FileTimePrecisionDemo
```

Verified stdout:

```text
instant=1970-01-01T00:00:01.234567890Z
millis=1234
millisEqual=false
negativeSecond=1969-12-31T23:59:59Z
```

**Why is `millisEqual=false`?** The original value has 1 second + 234,567,890 nanoseconds. `toMillis()` reduces it to **1,234 milliseconds**, losing the trailing 567,890 nanoseconds; reconstructing `FileTime.fromMillis(1234)` only represents 1,234,000,000 nanoseconds since the epoch.

`negativeSecond` shows how pre-1970 instants are represented: negative values are completely valid, not a “timestamp error”.

### 5.2. Is `toMillis()` Always the Best Way to Compare?

No. Two `FileTime` values differing by a few microseconds or nanoseconds can have the **same** `toMillis()`. If you want to know which `FileTime` is newer at the available precision, use `compareTo`; if you need to work along the Java 8+ timeline, use `toInstant()`, noting that extremely large ranges can clamp during conversion.

According to the Javadoc, `FileTime` can represent instants beyond the range of `Instant`; out-of-range `toInstant()` calls saturate to `Instant.MIN`/`Instant.MAX`. `toMillis()` also has saturation rules when conversion exceeds the `long` range. Normal file metadata rarely hits these bounds, but do not treat converting and comparing as an exact proof for all extreme values.

### 5.3. Setter Tests Must Tolerate Rounding

If an application sets `2020-01-02T03:04:05.123456789Z` and reading it back yields only `.123Z`, that **may be due to file-system precision**. When testing across providers:
- Choose values within the supported range.
- Define an acceptable tolerance per the file-system contract.
- Distinguish an “unsupported timestamp” error from a “rounded” result.
- Do not assume `actual.equals(requested)` is always true on every file store.

## 6. Reading All Three Timestamps with `BasicFileAttributes`

This is the most direct and practical approach:

```java
BasicFileAttributes attributes =
        Files.readAttributes(path, BasicFileAttributes.class);

FileTime created = attributes.creationTime();
FileTime modified = attributes.lastModifiedTime();
FileTime accessed = attributes.lastAccessTime();
```

This is a snippet with an existing `Path path`, inside a method handling or declaring `IOException`.

`BasicFileAttributes` also holds information like `size()`, `isRegularFile()`, `isDirectory()`, `isSymbolicLink()`, and `fileKey()`. Therefore, when a file needs **all three timestamps along with file type**, reading attributes in one call is usually cleaner than calling multiple separate methods.

**However:** `readAttributes` reads a set of attributes as a bulk operation, yet the Javadoc **does not require every provider to read them atomically with respect to all other file-system operations**. If the file is being concurrently modified, do not treat it as a system-wide immutable snapshot.

### 6.1. Which Timestamps Can Be Missing?

The `BasicFileAttributes` API returns `FileTime` for all three methods, but **the values are not necessarily real times tracked by the file system**:

- If **creation time** is unsupported, the provider may return a default value, often last-modified time or the epoch.
- If **last-access time** is unsupported, the provider may return last-modified time or the epoch.
- If **last-modified time** is unsupported, the provider may return a default value, typically the epoch.

This is **documented** behavior, not a reason to assume “`creationTime()` always measures the exact moment the file was created”. In particular, a **non-null** `FileTime` object does not prove the underlying file store genuinely supports birth time.

### 6.2. Why Can All Three Timestamps Be Equal?

There are several possibilities:

- The file was created and written within the same very short interval.
- The system stores only coarse resolution (for example, rounded to the second).
- An attribute is unsupported and the provider uses a fallback such as `lastModifiedTime`.
- The file was copied/imported with metadata preserved or rewritten.
- An authorized application intentionally adjusted the timestamps.

Do not use `created.equals(modified)` to infer a certainty such as “the file has never been modified since creation”.

## 7. Program 3: Reading Creation/Modification/Access Times and File Attributes

Save as `FileTimesReadDemo.java`:

```java
import java.io.IOException;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributeView;
import java.nio.file.attribute.BasicFileAttributes;

public class FileTimesReadDemo {
    public static void main(String[] args) throws IOException {
        Path directory = Files.createTempDirectory("file-times-read-");
        Path file = directory.resolve("sample.bin");
        try {
            Files.write(file, new byte[] {1, 2, 3, 4});
            BasicFileAttributes attrs =
                    Files.readAttributes(file, BasicFileAttributes.class);
            BasicFileAttributeView view =
                    Files.getFileAttributeView(file, BasicFileAttributeView.class);

            System.out.println("regular=" + attrs.isRegularFile());
            System.out.println("bytes=" + attrs.size());
            System.out.println("viewName=" + view.name());
            System.out.println("threeFileTimesPresent=" +
                    (attrs.creationTime() != null &&
                     attrs.lastModifiedTime() != null &&
                     attrs.lastAccessTime() != null));
            System.out.println("modifiedMatchesConvenience=" +
                    attrs.lastModifiedTime().equals(Files.getLastModifiedTime(file)));
            System.out.println("modifiedMatchesView=" +
                    attrs.lastModifiedTime().equals(view.readAttributes().lastModifiedTime()));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(directory);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 FileTimesReadDemo.java
java FileTimesReadDemo
```

Stdout **successfully run on the test environment's default provider**:

```text
regular=true
bytes=4
viewName=basic
threeFileTimesPresent=true
modifiedMatchesConvenience=true
modifiedMatchesView=true
```

### 7.1. Why Not Print Actual Creation/Touch Dates and Times?

Because `Files.createTempDirectory` and `Files.write` run at **different times on each machine**, printing timestamps directly would produce non-reproducible stdout. Instead, the demo checks invariants that learners can observe stably in a normal file-system environment.

- `regular=true`: the newly written temporary file is a regular file.
- `bytes=4`: four bytes were written by `Files.write`.
- `viewName=basic`: the basic attribute view is named `"basic"` by contract.
- `threeFileTimesPresent=true`: the methods return `FileTime` objects, **not proof of native three-timestamp support**.
- The two `modifiedMatches...` lines compare last-modified read through three different API paths in a test **with no concurrent writer**.

If another process modifies the file between reads, those two comparisons can be false without indicating a JDK bug.

### 7.2. What Is `BasicFileAttributeView` Used For?

`Files.getFileAttributeView(path, BasicFileAttributeView.class)` provides a view to:

1. Call `view.readAttributes()` to retrieve `BasicFileAttributes`.
2. Call `view.setTimes(modified, access, created)` to request updating one or more timestamps.

If the provider lacks the requested attribute view, the method can return `null`; production code should check capabilities or handle appropriately rather than unconditionally dereferencing `view`. The default provider in this example supports `basic`.

## 8. `Files.getLastModifiedTime`: Convenience for a Single Timestamp

When only the **last modified time** is needed, you do not have to read the entire attribute set:

```java
FileTime modified = Files.getLastModifiedTime(path);
```

The method also has an overload accepting `LinkOption...`:

```java
FileTime linkOwnTime =
        Files.getLastModifiedTime(link, LinkOption.NOFOLLOW_LINKS);
```

These are snippets inside a method declaring `throws IOException`, with `path`/`link` already defined.

**Important difference:** there are no separate `Files.getCreationTime(path)` or `Files.getLastAccessTime(path)` convenience utilities on `Files`. For those two attributes, use `BasicFileAttributes`/`BasicFileAttributeView` or the dynamic attribute API.

### 8.1. When to Use `readAttributes` Instead of `getLastModifiedTime`?

- Need creation/access/modified together -> `BasicFileAttributes` is usually clearest.
- Need only modified -> `getLastModifiedTime` is shorter.
- Already holding `BasicFileAttributeView` to `setTimes` and read back -> `view.readAttributes()` is convenient.
- Want to fetch an attribute name by string or build an introspection tool -> consider the dynamic API, at the cost of type safety and requiring name/value validation.

### 8.2. How Do Nonexistent Paths Behave?

`Files.getLastModifiedTime` and `Files.readAttributes` perform real file-system queries, so they can throw `IOException` such as `NoSuchFileException` or `AccessDeniedException`. Do not rely on a prior `Files.exists` check as a guarantee that the file still exists: the file can be deleted or replaced between check and read.

## 9. Reading Attributes by Dynamic Name: `Files.getAttribute`/`readAttributes`

NIO.2 also supports working by attribute name:

```java
FileTime created = (FileTime) Files.getAttribute(
        path, "basic:creationTime");

FileTime modified = (FileTime) Files.getAttribute(
        path, "basic:lastModifiedTime");

FileTime accessed = (FileTime) Files.getAttribute(
        path, "basic:lastAccessTime");
```

These are snippets with an existing `Path path`, and the method must handle `IOException`. The `basic:` prefix specifies the attribute view, while the suffix is the attribute name. Because the generic API `getAttribute` returns `Object`, you must cast to the proper type.

To read multiple attributes by dynamic name:

```java
java.util.Map<String, Object> times =
        Files.readAttributes(
            path, "basic:creationTime,lastModifiedTime,lastAccessTime");
```

This is a snippet. The corresponding values have type `FileTime`; map keys are attribute names (for example, `"creationTime"`). This style suits generic tooling, though it is less type-safe than `BasicFileAttributes` for ordinary business code.

### 9.1. Do Not Guess Attribute Names

`BasicFileAttributes.creationTime()` does not mean every file system has a field named `"birthtime"` or `"ctime"` in the dynamic basic view. The standard names in `basic` are:

```text
creationTime
lastModifiedTime
lastAccessTime
```

If POSIX/DOS-specific attributes are needed, consult the specific attribute view/provider. Extra fields are not necessarily portable.

### 9.2. Multiple Reads Are Not a Transaction

If you call `Files.getAttribute` three separate times, another writer can modify the file in between. A single bulk `readAttributes` groups metadata in one API operation, yet **still does not guarantee the entire system is frozen**. For logic requiring high consistency, a dedicated file-system or application-level mechanism is required.

## 10. Modifying the Last Modified Time with `Files.setLastModifiedTime`

This is the most convenient setter when only **last-modified time** needs updating:

```java
FileTime chosen = FileTime.fromMillis(1_577_934_245_000L);
Files.setLastModifiedTime(path, chosen);
```

This is a snippet. The return value is the supplied `Path`, while the actual value stored on the file system must be **read back** to verify precision/provider support. The method can throw `IOException` and lose precision according to the file store.

### 10.1. When Is Setting mtime Intentionally Needed?

- Restoring metadata when moving or copying from a trusted source.
- Creating test fixtures for “modified after threshold T” filters.
- Integrating synchronization/backup tools with a defined metadata policy.
- Implementing an import step that must preserve original modification times.

**Do not treat this setter as a way to record a “certified modification event”.** Timestamps can be altered via API, by the OS, or by privileged users; they are not an immutable audit log.

### 10.2. mtime Differs from a Content Hash

Two files having the same `lastModifiedTime` but **different contents** can certainly happen, for example when:
- Timestamps are rounded to the same time unit.
- A file is edited and its mtime is reset afterward.
- A copy tool preserves old timestamps.
- System clocks malfunction or metadata caches are stale.

Therefore, data synchronizers can use mtime as a **performance heuristic**, but when correctness matters, combine it with size, checksum/hash, version, or another consistency mechanism.

## 11. `BasicFileAttributeView.setTimes`: Updating One or More Timestamps

To request updating the three attributes, NIO.2 provides:

```java
view.setTimes(lastModifiedTime, lastAccessTime, createTime);
```

**Parameter order is critical:**

1. `lastModifiedTime`.
2. `lastAccessTime`.
3. `createTime`.

Do not mistakenly pass `creationTime` as the first argument just because the lesson discusses the three timestamps in creation/modification/access order.

### 11.1. `null` Means Keep the Corresponding Attribute

Ways to call it:

```java
view.setTimes(newModified, null, null);
view.setTimes(null, newAccessed, null);
view.setTimes(null, null, newCreated);
```

These are snippets with an existing `BasicFileAttributeView view` and three `FileTime` variables.

Under the API contract, `null` means no change is requested for that attribute. If **all three** are null, the method has no effect.

**Subtle warning:** an implementation may need to **read current attributes and write them back** when updating only some values; those operations may not be atomic with other file-system operations and may reduce precision. Therefore, “a null parameter does not change the attribute” is not a promise of a lossless read-modify-write transaction under every race.

### 11.2. Are There Separate Setters for `creationTime`/`lastAccessTime`?

There are no separate `Files.setCreationTime(...)` or `Files.setLastAccessTime(...)` methods like `setLastModifiedTime` in the `Files` API. To update them, use `BasicFileAttributeView.setTimes` or `Files.setAttribute` (both subject to provider support).

Example:

```java
Files.setAttribute(
        path,
        "basic:lastAccessTime",
        newAccessed);
```

This is a snippet inside a method declaring `throws IOException`. When using `setAttribute`, pass a `FileTime` rather than a date-time `String`; the method works with Java objects matching the selected attribute view.

### 11.3. Is Creation Time Always Modifiable?

**No.** Some file systems do not track birth time, some providers are read-only or disallow updating it, and some systems restrict the supported time range. The Javadoc for `setTimes` states that behavior when attempting to set an **unsupported** timestamp or a value outside the file store's range is **not strictly specified**: an implementation may or may not throw `IOException`.

Therefore:
- Do not promise `setTimes(null,null,newCreated)` always changes creation time.
- Do not promise that returning normally means every timestamp was written **to exact nanosecond precision**.
- If metadata has business significance, read it back and compare under a precision policy.
- If creation time cannot be preserved but the application strictly requires it, store separate **business metadata** from a trusted source rather than fabricating an “original creation” timestamp from the file system.

### 11.4. Is `setTimes` Atomic?

There is no portable guarantee that updating multiple timestamps with `setTimes` is an atomic operation. A provider may read/modify/write one or more attributes. Nor is there any guarantee that an actual file write together with `setTimes` forms **a single transaction**.

Do not use the three timestamps as the sole commit marker if other operations must observe them synchronously with file contents.

## 12. Program 4: Updating mtime, Using `BasicFileAttributeView`, and Testing atime

Save as `FileTimeUpdateDemo.java`:

```java
import java.io.IOException;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributeView;
import java.nio.file.attribute.BasicFileAttributes;
import java.nio.file.attribute.FileTime;
import java.time.Instant;

public class FileTimeUpdateDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("file-time-update-");
        Path file = dir.resolve("sample.bin");
        try {
            Files.write(file, new byte[] {10});
            FileTime modified = FileTime.from(Instant.parse("2020-01-02T03:04:05Z"));
            Files.setLastModifiedTime(file, modified);
            FileTime readBack = Files.getLastModifiedTime(file);
            System.out.println("modifiedRequested=" + modified.toInstant());
            System.out.println("modifiedReadBack=" + readBack.toInstant());
            System.out.println("modifiedMatches=" + readBack.equals(modified));

            BasicFileAttributeView view =
                    Files.getFileAttributeView(file, BasicFileAttributeView.class);
            FileTime older = FileTime.from(Instant.parse("2019-05-06T07:08:09Z"));
            view.setTimes(older, null, null);
            BasicFileAttributes attrs = view.readAttributes();
            System.out.println("viewModified=" + attrs.lastModifiedTime().toInstant());
            System.out.println("viewMatches=" + attrs.lastModifiedTime().equals(older));

            try {
                FileTime accessed = FileTime.from(Instant.parse("2018-07-08T09:10:11Z"));
                view.setTimes(null, accessed, null);
                FileTime actual = view.readAttributes().lastAccessTime();
                System.out.println("accessUpdate=" +
                        (actual.equals(accessed) ? "EXACT" : "ROUNDED_OR_DIFFERENT"));
            } catch (IOException | UnsupportedOperationException exception) {
                System.out.println("accessUpdate=UNAVAILABLE");
            }
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 FileTimeUpdateDemo.java
java FileTimeUpdateDemo
```

Stdout **verified on the test environment's file store**:

```text
modifiedRequested=2020-01-02T03:04:05Z
modifiedReadBack=2020-01-02T03:04:05Z
modifiedMatches=true
viewModified=2019-05-06T07:08:09Z
viewMatches=true
accessUpdate=EXACT
```

### 12.1. Why Does the Test Deliberately Use Old Instants?

Using a fixed timestamp separated from the **current instant** makes it clear that the setter worked, independent of the date and time the test runs. It also avoids discrepancies when calling `FileTime.fromMillis(System.currentTimeMillis())` where reading back could differ by a few milliseconds due to process timing.

### 12.2. Does Every File System Produce This Exact Output?

**No.** The `modifiedReadBack` and `viewModified` values reflect the file store of the tested machine. Another provider might:
- Store timestamps at coarser precision.
- Round fractional seconds.
- Disallow updating atime or creation time.
- Reject updates due to permissions or metadata limits.
- Return another representative value if the attribute is unsupported.

That is why `accessUpdate` in the code has **three states**: `EXACT`, `ROUNDED_OR_DIFFERENT`, or `UNAVAILABLE`. If it returns `ROUNDED_OR_DIFFERENT`, you must analyze whether that was precision loss, a provider limit, or another operation changing the timestamp; **do not blindly assume the update succeeded in a business sense**.

### 12.3. Why Is Modifying `creationTime` Omitted from the Demo?

Because the goal is an example **that can run across many systems**, and the creation-time attribute may not support setting. Attempting to “modify creation date” might succeed, be ignored, or fail depending on the provider, so it is not included in the standard expected stdout across machines. Section 11 showed how to call `setTimes(null,null,newCreated)` per the API and stated support conditions; when real business needs require it, test on the target deployment file system.

### 12.4. Caution When Rewriting a File After Setting mtime

Calling `Files.write(...)` or `Files.writeString(...)` **after** `Files.setLastModifiedTime(...)` can change mtime again. If you want to preserve a source mtime after transferring contents, finish writing the contents first, set mtime afterward, and still handle concurrent changes per policy.

## 13. Reading/Writing Timestamps with Symbolic Links

A `Path` may be a **symbolic link**, not a regular file. Distinguish:

- **Timestamps of the target file** the symlink points to.
- **Metadata timestamps of the symbolic link itself**.

By default, `Files.readAttributes`/`Files.getLastModifiedTime` usually **follow symbolic links** when supported by the provider. To retrieve attributes **of the link**, pass `LinkOption.NOFOLLOW_LINKS`:

```java
BasicFileAttributes attrsOfLink = Files.readAttributes(
        symlink,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS
);
FileTime mtimeOfLink = Files.getLastModifiedTime(
        symlink,
        LinkOption.NOFOLLOW_LINKS
);
```

This is a snippet with an existing `Path symlink` and requires handling `IOException`.

**Do not confuse the two questions:** if you want the mtime of the **file a user will actually read when following the link**, reading attributes by following the link may be right. If you want to inspect the **symbolic link entry**, `NOFOLLOW_LINKS` is appropriate. This is an explicit semantic choice, not a “flag that must always be enabled”.

### 13.1. Is Updating a Link's Timestamp Different?

`Files.setLastModifiedTime(path,time)` has no overload accepting `LinkOption...`, so do not assume it updates **the symlink itself** without following the link.

If the provider supports an attribute view on the link, you can obtain a view with `NOFOLLOW_LINKS`:

```java
BasicFileAttributeView linkView =
        Files.getFileAttributeView(
            symlink,
            BasicFileAttributeView.class,
            LinkOption.NOFOLLOW_LINKS
        );
```

This is a snippet. Subsequent `linkView.readAttributes()` and `linkView.setTimes(...)` operations apply according to the view and provider semantics. **There is no guarantee every file system permits setting timestamps on a symbolic link**; permissions and system behavior must be tested.

### 13.2. Do Not Use Metadata Pre-Checks as a Race Guarantee

Suppose you check `Files.isSymbolicLink(path)==false` before modifying mtime. Another actor with permission to change directory entries can swap the path between check and use. This is **time-of-check to time-of-use** (TOCTOU). When security boundaries matter, control directory permissions, symlink models, and handle-based opening/access or appropriate APIs rather than a single `NOFOLLOW_LINKS` call.

## 14. Program 5: Distinguishing Timestamps of a Symlink and Its Target

Save as `FileTimeSymlinkDemo.java`:

```java
import java.io.IOException;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;

public class FileTimeSymlinkDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("file-time-link-");
        Path target = dir.resolve("target.bin");
        Path link = dir.resolve("shortcut");
        try {
            Files.write(target, new byte[] {1});
            try {
                Files.createSymbolicLink(link, target.getFileName());
            } catch (IOException | UnsupportedOperationException | SecurityException exception) {
                System.out.println("symlink=SKIPPED");
                return;
            }
            BasicFileAttributes followed =
                    Files.readAttributes(link, BasicFileAttributes.class);
            BasicFileAttributes own =
                    Files.readAttributes(link, BasicFileAttributes.class,
                            LinkOption.NOFOLLOW_LINKS);
            System.out.println("followRegular=" + followed.isRegularFile());
            System.out.println("noFollowIsLink=" + own.isSymbolicLink());
            System.out.println("noFollowModifiedAvailable=" +
                    (Files.getLastModifiedTime(link, LinkOption.NOFOLLOW_LINKS) != null));
        } finally {
            Files.deleteIfExists(link);
            Files.deleteIfExists(target);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 FileTimeSymlinkDemo.java
java FileTimeSymlinkDemo
```

**If symlink creation is supported and permitted**, the program is expected to print:

```text
followRegular=true
noFollowIsLink=true
noFollowModifiedAvailable=true
```

**Actual output in a test environment without privilege to create symbolic links:**

```text
symlink=SKIPPED
```

Do not claim the symlink branch was empirically verified just because the class compiled and exited cleanly via the `SKIPPED` branch. If production functionality relies on symbolic-link behavior, run integration tests on an OS/provider with the required capability and privileges.

### 14.1. Why Not Compare the Two Timestamps by Expecting Them to Differ?

The link's timestamp and the target file's timestamp **can coincidentally be equal**, for example because they were created around the same time or the file system rounds timestamps. The accurate difference to observe here is **the type of object being read** (`regular file` vs. `symbolic link`), not requiring millisecond values to differ.

## 15. Does Copying a File Preserve Timestamps?

`Files.copy(source,target)` in principle creates the target with metadata according to the provider's default policy, **without automatically copying all timestamps/ACLs**.

If the goal is to copy attributes as supported, an option exists:

```java
Files.copy(source, target, StandardCopyOption.COPY_ATTRIBUTES);
```

This is a snippet. The Javadoc states that `COPY_ATTRIBUTES` requests copying metadata; which attributes are preserved and at what precision still depend on file stores and providers, especially across different file-system types.

**Do not claim:** “`COPY_ATTRIBUTES` always preserves `creationTime`, `lastAccessTime`, `lastModifiedTime`, POSIX permissions, owner, and ACL identically”. Which metadata can be copied must be tested per environment. For data synchronization, correctness should usually be designed around **contents and versioning rules** rather than timestamps alone.

### 15.1. Program 6: Copying with `COPY_ATTRIBUTES`

Save as `FileTimeCopyDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.FileTime;
import java.time.Instant;

public class FileTimeCopyDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("file-time-copy-");
        Path source = dir.resolve("source.txt");
        Path target = dir.resolve("target.txt");
        try {
            Files.writeString(source, "COPY", StandardCharsets.UTF_8);
            FileTime requested = FileTime.from(Instant.parse("2021-02-03T04:05:06Z"));
            Files.setLastModifiedTime(source, requested);
            Files.copy(source, target, StandardCopyOption.COPY_ATTRIBUTES);

            System.out.println("dataMatches=" +
                    Files.readString(source, StandardCharsets.UTF_8)
                            .equals(Files.readString(target, StandardCharsets.UTF_8)));
            System.out.println("copyModifiedMatches=" +
                    Files.getLastModifiedTime(source)
                            .equals(Files.getLastModifiedTime(target)));
            System.out.println("sourceStillExists=" + Files.exists(source));
        } finally {
            Files.deleteIfExists(source);
            Files.deleteIfExists(target);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 FileTimeCopyDemo.java
java FileTimeCopyDemo
```

Stdout verified **on the test machine's default provider**:

```text
dataMatches=true
copyModifiedMatches=true
sourceStillExists=true
```

**Interpret the output accurately:** with `COPY_ATTRIBUTES`, the local file store preserved `lastModified` accurately in the test. This result **does not prove** other file stores or providers preserve all metadata, nor does it prove creation/access times are always copied identically.

`sourceStillExists=true` is expected because `Files.copy` creates a copy rather than moving or deleting the source. To move a file, use `Files.move` with its own policy; which metadata a move preserves and whether it is atomic are separate questions.

### 15.2. Is “Preserving mtime” in a Backup Enough?

No. A recoverable backup needs to verify file contents, versioning, permissions, important metadata, partial-failure handling, and the possibility of the file changing during copying. Seeing two identical mtimes does not prove identical contents; the demo checks the `String` to illustrate that these are **two separate factors**.

## 16. When a File Does Not Exist or Metadata Access Is Denied

Timestamp read/write APIs interact with **a real file system**, so errors can occur:

- `NoSuchFileException`: path not found at call time, if the provider uses this subclass.
- `AccessDeniedException`: insufficient permissions per provider/OS.
- Other `IOException`: network I/O failure, faulty file store, unreadable state.
- `UnsupportedOperationException` on certain APIs/providers or capability configurations.
- `IllegalArgumentException`/`NullPointerException` when the caller passes invalid arguments per contract.

**Do not turn everything into the epoch.** If a call actually fails and you return `FileTime.fromMillis(0)`, the caller may mistake it for the file's original metadata. A provider returning a fallback value via `BasicFileAttributes` is a different concept from an application **swallowing errors** and fabricating a timestamp.

### 16.1. Program 7: Handling a Nonexistent File

Save as `FileTimeMissingDemo.java`:

```java
import java.io.IOException;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.nio.file.attribute.FileTime;

public class FileTimeMissingDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("file-time-missing-");
        Path missing = dir.resolve("not-here.txt");
        try {
            try {
                Files.readAttributes(missing, BasicFileAttributes.class);
                throw new AssertionError("read must fail");
            } catch (NoSuchFileException expected) {
                System.out.println("readMissing=NoSuchFileException");
            }
            try {
                Files.getLastModifiedTime(missing);
                throw new AssertionError("get must fail");
            } catch (NoSuchFileException expected) {
                System.out.println("getMissing=NoSuchFileException");
            }
            try {
                Files.setLastModifiedTime(missing, FileTime.fromMillis(0));
                throw new AssertionError("set must fail");
            } catch (NoSuchFileException expected) {
                System.out.println("setMissing=NoSuchFileException");
            }
        } finally {
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 FileTimeMissingDemo.java
java FileTimeMissingDemo
```

Stdout verified on the default provider:

```text
readMissing=NoSuchFileException
getMissing=NoSuchFileException
setMissing=NoSuchFileException
```

**Implication:** all three APIs actually query the file system and throw when the file is absent. `NoSuchFileException` is verified on this provider; multi-provider code should still include appropriate `IOException` handling.

### 16.2. Why Not Check `Files.exists` First?

Pattern:

```java
if (Files.exists(path)) {
    FileTime mtime = Files.getLastModifiedTime(path);
}
```

This is a **snippet** that does not guarantee `getLastModifiedTime` will succeed, because the file can disappear **after** `exists` returns true. Every I/O operation must handle its own errors. `Files.exists` can also return false when there is insufficient information to confirm existence, not necessarily proving the object is definitely absent.

For data-processing workflows, decide clearly:
- File missing -> skip, report error, or create new?
- Insufficient permissions -> report separately or escalate to administration?
- File store does not support attribute -> which business fallback (if any)?
- Metadata changes during reading -> re-verify or accept?

## 17. `lastAccessTime` and atime Are Not an Access Audit Log

A common misconception is “whenever I call `Files.readString`, `lastAccessTime` must change to `Instant.now()`”. In reality there is no such guarantee.

File systems/mounts/configurations may:
- Not support last-access timestamps.
- Disable access-time updates to reduce I/O.
- Update conditionally or lazily (for example, `relatime`-like behavior).
- Be affected by caching, metadata synchronization, or other file-open operations.
- Have insufficient timestamp resolution to distinguish two consecutive reads.
- Return a fallback value such as `lastModifiedTime` when true atime is not stored.

### 17.1. Is Using atime to Know “Who Read the File” Valid?

No. `lastAccessTime` is only metadata about **a timestamp** when supported by the provider; it **does not store identity**, access count, or access details. Even when the timestamp updates, you cannot deduce **which user** read the file from atime alone.

If access auditing is required, use an authenticated audit log/event system with proper retention policies. Do not use atime as legal proof or a sole security log.

### 17.2. Why Not Write a Test Expecting `lastAccessTime` to Increase After One Read?

Because such a test can legitimately fail on systems that do not update atime on every read. Test suites should focus on:
- Whether the API returns/reads `FileTime`.
- When attempting to set atime, whether the provider returns appropriate values/errors/capabilities.
- Whether business logic handles missing or unreliable atime.

If a product **must** track last access, record access events at the **application layer** instead of relying on an optional file-system setting.

## 18. `creationTime` Is Not an Immutable File Identifier

Some developers try to use the triple `(path, creationTime, size)` to verify “this is definitely the same file”. That can fail because:

- The path can be renamed or replaced by another entry.
- Creation time may be unsupported and the provider returns a fallback.
- Timestamps can be copied or reset.
- A new file can happen to share the size and timestamp of an old file.
- File synchronization may create a new file and preserve mtime from the source.
- A system may have multiple file stores with different timestamp rules.

If you need to compare file-system object identity within an appropriate scope, look at `BasicFileAttributes.fileKey()`, though that key **may be null**, has provider-dependent semantics, and is not a portable business ID across copies/renames. If you need content verification, use conditional hashing and appropriate permissions/locking models.

Do not use `creationTime()==lastModifiedTime()` to conclude a file has never been modified. Providers may round timestamps or use `lastModified` as a fallback for creation time.

## 19. Timestamps During Creation, Modification, Copying, Renaming, and Deletion

File-system operations can affect timestamps, though the extent and timing of updates depend on the provider:

| Operation | What May Happen | What Must Not Be Assumed |
| --- | --- | --- |
| Create new file | Provider sets creation/modified/access appropriately | All three are independent and nanosecond-accurate |
| Write contents | Usually causes `lastModified` to change | Every written byte produces a distinct observable mtime |
| Read contents | May update `lastAccess` depending on configuration | Every read updates atime |
| `Files.setLastModifiedTime` | Requests updating mtime | Provider preserves exact nanoseconds |
| `view.setTimes` | Requests modifying one or more timestamps | Multiple timestamps update as a single transaction |
| `Files.copy(..., COPY_ATTRIBUTES)` | Attempts to copy attributes per provider | Preserves all creation/access/mtime/ACL identically on every system |
| Rename/move | Metadata may be preserved or changed depending on operation | “`creationTime` is always preserved absolutely” on every provider |
| Delete and recreate with same name | A new object at the same `Path` | That file has the same identity and timestamps as the old one |

### 19.1. Why Separate **Content** Timestamps from **Directory Entry** Timestamps?

When creating or deleting a file inside a directory, the file system may update the metadata of the **parent directory** because the directory's entry list changed. That does not mean the contents of another child file changed. When building change trackers, be clear whether you are observing a **file's mtime**, a **directory's mtime**, or both.

### 19.2. File-System Time Is Not a Business Clock

The OS clock can be adjusted; file stores may record times at different precisions; applications may restore metadata. If an application needs the event “user uploaded document at T”, record a **server-side event timestamp** in a database/audit log per contract rather than using file-system creation time as the sole source.

## 20. Filtering Files by Instant: `FileTime.compareTo` and `Instant`

Suppose an application scans a list of files and wants to pick files modified after a specified threshold:

```java
FileTime threshold = FileTime.from(
        Instant.parse("2024-01-01T00:00:00Z"));

FileTime actual = Files.getLastModifiedTime(path);
if (actual.compareTo(threshold) > 0) {
    // File has reported mtime after threshold.
}
```

This is a snippet with an existing `Path path`; the method handles `IOException`. `> 0` means **after the threshold**, unlike `>= 0` which allows equality. Pay attention to precision and provider-reported timestamps.

### 20.1. Filtering for “Last 24 Hours” Must Avoid Time-Zone Confusion

A reasonable boundary for “within the past 24 hours” by **elapsed duration** is:

```java
Instant threshold = Instant.now().minus(
        java.time.Duration.ofHours(24));
boolean recent =
        Files.getLastModifiedTime(path).toInstant().isAfter(threshold);
```

This is a Java 8+ snippet; `path` is already declared and the method handles `IOException`.

However, “today in Vietnam time” is a **calendar day range in a time zone**, not necessarily the same as “the past 24 hours”. When handling calendar days, use `ZoneId` and the start of day / start of next day in the user's zone; do not simply subtract 24 hours and assume that always equals a full local day across all time zones and DST transitions.

### 20.2. Is `lastModified` Enough for Incremental Backups?

mtime helps identify **candidates that may have changed**, but does not guarantee detecting every modification. A file's contents can change while mtime is preserved or falls within the same file-system resolution window. When strict correctness is required, also use metadata versioning, checksums, manifests, or an appropriate provider change journal.

### 20.3. Checking Hashes and Metadata Before/After Reading

If a file can change during hashing or copying, reading `lastModifiedTime` before and after can serve as an extra detection layer, yet **does not prove absolutely that the file did not change** (it could be modified and its mtime reset, resolution could be coarse, or changes could happen concurrently). When a consistent snapshot is required, use file-system snapshots/locking or an appropriate storage versioning model.

## 21. Time Zones, DST, and Displaying `FileTime` in the UI

`FileTime` is a point in time, not **“which local time it was created in”**. When displaying:

- Use `toInstant()` to get a UTC instant.
- Use `atZone(ZoneId.of("..."))` to represent it for a geographic region.
- Use `DateTimeFormatter` with the user's locale/zone when rendering UI.
- Do not format times by manually adding or subtracting offsets to `toMillis()`.
- Do not assume a time zone has had the same offset throughout history; zones have transition rules over time.

A custom formatting snippet:

```java
java.time.format.DateTimeFormatter fmt =
        java.time.format.DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss XXX")
                .withZone(java.time.ZoneId.of("Asia/Ho_Chi_Minh"));

String displayed = fmt.format(fileTime.toInstant());
```

This is a Java 8+ snippet with an existing `FileTime fileTime`. `Instant` preserves the timeline instant, while `String displayed` is a display representation. If the goal is data interchange storage, prefer explicit UTC/ISO-8601 or epoch with units rather than zoneless local strings.

### 21.1. Is `FileTime.toString()` Suitable to Store as a Key?

`FileTime.toString()` provides a text representation of an instant, but should not be treated as a **stable business key** or sole proof identifying an object. If data needs to be exchanged across systems, define a clear schema: UTC milliseconds/seconds, ISO instant, precision rules, and null/unsupported policy.

### 21.2. Do Not Confuse File Creation Date with Content Creation Date

A file downloaded from elsewhere may be a **new file on the destination machine** while its contents originated long before. The file's creation time at the destination and the date the document was authored are **two different facts**. Document-management applications should maintain dedicated business metadata when provenance is needed.

## 22. Common Mistakes and Fixes

| Mistake or False Assumption | Why It Is Wrong | Right Approach |
| --- | --- | --- |
| Treating `FileTime` as “local time” | `FileTime` represents a timeline instant | Use `Instant`/`ZoneId` for display |
| Treating `FileTime.fromMillis(x)` as `x` seconds | The method takes milliseconds | Use the right unit or `from(x,SECONDS)` |
| Using `toMillis` and assuming nanoseconds are kept | Conversion can drop fractional parts | Keep `FileTime`/`Instant` at needed precision |
| Comparing `toString` instead of instants | Only a text representation | Use `compareTo`/`equals` |
| Thinking `creationTime()` is definitely true birth time | Provider may return a fallback | Check file-system capabilities/characteristics |
| Thinking atime always updates on read | File system may disable/delay updates | Do not build audits on atime |
| Thinking `lastModifiedTime` cannot be edited | `setLastModifiedTime` can change it | Do not treat mtime as immutable proof |
| Thinking `BasicFileAttributes` is a whole-tree snapshot | Only a bounded metadata read | Handle concurrency/snapshots separately |
| Calling `Files.getCreationTime` | No convenience method with that name exists | Use `readAttributes` or `getAttribute` |
| Using `BasicFileAttributeView.setTimes` in wrong order | Order is modified/access/creation | Use clear variable names |
| Thinking `null` in `setTimes` clears a timestamp | `null` requests no change to that field | Use `null` to skip fields not being set |
| Assuming `setTimes` is atomic | Implementation may read/modify/write | Do not use as a transaction |
| Assuming setting creation time is always supported | Provider may ignore or error | Check capability and read back |
| Assuming setters preserve exact nanoseconds | File stores have their own resolution | Adopt a precision policy |
| Setting mtime then writing the file and expecting mtime to stay | Writing the file can update mtime | Finish writing first, then set mtime |
| Reading symlink metadata while forgetting follow policy | May read target instead of link | Use `NOFOLLOW_LINKS` if link metadata is needed |
| Trusting `isSymbolicLink` then opening is race-free | Directory entries can change | Use proper permissions/TOCTOU design |
| Assuming `COPY_ATTRIBUTES` preserves all attributes identically | Depends on file stores | Test per provider and required metadata |
| Catching `IOException` and returning epoch 0 | Hides missing-file/permission errors | Distinguish errors from unsupported/defaults |
| Trusting `Files.exists` guarantees subsequent get succeeds | Check-then-use race exists | Handle `IOException` at the operation |
| Using mtime as a document identifier | Multiple files can match or have mtime reset | Use proper ID/version/hash |
| Using atime to infer who read a file | Atime stores no identity | Use application-layer audit logs |
| Equating Unix ctime with Java `creationTime` | POSIX ctime is usually status change | Use the proper concept per provider |
| Using `Path.of` while compiling with source target Java 7 | `Path.of` is from Java 11 | On Java 7 use `Paths.get` |
| Expecting every program run to print the same real timestamp | File creation occurs at different instants | Test invariants/readback instead of wall clock |

## 23. Checklist Before Using File-System Timestamps in an Application

1. Do you need **creation**, **modified**, or **access**? Is there an exact business definition?
2. Which file store/provider does the deployment system use? Does it genuinely support that attribute?
3. If creation/access is unsupported, is there a sensible policy for fallback/unknown?
4. What precision does the timestamp need: seconds, millis, micros, or nanos?
5. Should stored data be `FileTime`, `Instant`, or a time-zone display string?
6. Are you accidentally comparing local date-time against UTC epoch?
7. When reading all three fields, are you using `BasicFileAttributes` instead of repeated separate calls?
8. When updating mtime, are you using `setLastModifiedTime` and **reading back** to verify when necessary?
9. When calling `setTimes`, is the modified/access/creation order correct?
10. Are you relying on `setTimes` as an atomic operation? If so, change the design.
11. If the path involves a symlink, do you want the timestamp of the link or the target?
12. If the file can be deleted/modified concurrently, are `IOException` and races handled?
13. When copying files, does preserving metadata require `COPY_ATTRIBUTES` and provider support?
14. For new files on a destination host, do you need the source creation time or separate source metadata?
15. Are you using atime as an audit system? If so, use application logs instead.
16. Are you using mtime as content verification? Add hashes/versions where required.
17. Do tests separate **fixed** timestamps from changing live file creation times?
18. Do symlink tests check capabilities or report `SKIPPED` accurately?
19. Are APIs from Java 7 distinguished from `Instant` (Java 8) and `Path.of` (Java 11)?
20. Do data/error responses accidentally expose full server paths, time zones, or sensitive metadata?

## 24. Practice Exercises with Answers

**Q1.** To retrieve all three timestamps in one typed Java read, which API do you use?  
**Answer:** `Files.readAttributes(path, BasicFileAttributes.class)`; then call `creationTime()`, `lastModifiedTime()`, `lastAccessTime()`.

**Q2.** Can you get last-modified without reading `BasicFileAttributes`?  
**Answer:** Yes, use `Files.getLastModifiedTime(path)`.

**Q3.** What instant is `FileTime.fromMillis(1000)`?  
**Answer:** One second after the epoch, i.e., `1970-01-01T00:00:01Z`.

**Q4.** Does `FileTime.from(1000, TimeUnit.SECONDS)` equal the case above?  
**Answer:** No. That is 1000 seconds after the epoch, not 1000 milliseconds.

**Q5.** How do you display a timestamp in Vietnam time without changing the underlying instant?  
**Answer:** Use `fileTime.toInstant().atZone(ZoneId.of("Asia/Ho_Chi_Minh"))`.

**Q6.** A `FileTime` is 1.234567890 seconds from the epoch; do `toMillis()` followed by `fromMillis(...)` preserve nanoseconds?  
**Answer:** No. It only keeps 1234 milliseconds; the fractional nanoseconds are lost.

**Q7.** If `attrs.creationTime()` is non-null, is it certain the file system supports true creation time?  
**Answer:** No. The Javadoc permits returning a fallback timestamp when creation time is unsupported.

**Q8.** If a file was just read and `lastAccessTime()` did not change, is Java definitely broken?  
**Answer:** No. Atime policy is determined by the OS/provider and may not update on every read.

**Q9.** Which field does `view.setTimes(null, newTime, null)` update?  
**Answer:** `lastAccessTime`, because the second parameter is access time.

**Q10.** Does `view.setTimes(newTime,null,null)` guarantee the precision of other fields is unaffected across every provider?  
**Answer:** Not unconditionally. Implementations may need to read and rewrite existing fields; some fields may lose precision per the Javadoc.

**Q11.** To set `creationTime` via standard APIs, is there a `Files.setCreationTime` method?  
**Answer:** No. You can try `BasicFileAttributeView.setTimes(null,null,newCreated)` or dynamic `setAttribute`, though support is provider-specific.

**Q12.** How do `Files.readAttributes(link, BasicFileAttributes.class)` and the `NOFOLLOW_LINKS` variant differ?  
**Answer:** The default usually reads the target's metadata by following the symlink; `NOFOLLOW_LINKS` requests the metadata of the link itself.

**Q13.** Does `Files.copy(source,target,COPY_ATTRIBUTES)` force all timestamps to match across all file systems?  
**Answer:** No. Attribute preservation and precision depend on the providers and file stores.

**Q14.** Should two `FileTime` instants be compared using `String` or `compareTo`?  
**Answer:** `compareTo` to compare instants; `String` should only be used for display.

**Q15.** If a file does not exist, should you return `FileTime.fromMillis(0)` as a “default” timestamp?  
**Answer:** No. Handle `IOException`/`NoSuchFileException` explicitly so access errors are not confused with a meaningful timestamp.

**Q16.** Can you determine exactly who read a file from `lastAccessTime`?  
**Answer:** No. It holds no identity or operation history; an application audit log is needed.

**Q17.** Does copying a file and setting the destination mtime automatically make file contents identical?  
**Answer:** No. Timestamps and contents are independent; contents must be verified via hashes, sizes, versions, or other policies.

**Q18.** Why shouldn't temp-file creation timestamps be hardcoded in Java test outputs?  
**Answer:** Because files are created at a different real time on each run; test invariants, fixed timestamps via setters, or types instead of relying on the wall clock.

### Practice A — Three Timestamps

Run `FileTimesReadDemo`; add print statements for `attrs.creationTime().toInstant()`, `attrs.lastModifiedTime().toInstant()`, and `attrs.lastAccessTime().toInstant()`. Note why the three values may be equal and why actual output changes across runs.

### Practice B — `FileTime` in Seconds and Milliseconds

Modify `FileTimeValuesDemo` to construct the same instant using `fromMillis` and `from(..., TimeUnit.SECONDS)` when the timestamp has no sub-second fraction. Check `equals` and `compareTo`.

### Practice C — Precision

Run `FileTimePrecisionDemo` and change `1_234_567_890L` to an instant with exact milliseconds (a multiple of 1,000,000 nanoseconds). Observe why `millisEqual` turns true.

### Practice D — mtime Setter

Run `FileTimeUpdateDemo`, changing the requested instant to another date in 2022. Read it back on your current file store and note the observed precision. Do not treat an exact local result as a guarantee for other file systems.

### Practice E — Testing `creationTime`

In a temporary directory you own, try `view.setTimes(null,null,newCreated)` inside an appropriate `try/catch`. Read attributes back. Classify the outcome as accepted-exact, rounded/changed, unsupported, or error; do not assume every OS allows changing birth time.

### Practice F — Link and Target

Run `FileTimeSymlinkDemo` in an environment with privilege to create symlinks. If it outputs `symlink=SKIPPED`, run the test in CI or a supporting provider and record `isSymbolicLink` with `NOFOLLOW` and `isRegularFile` when following.

### Practice G — `COPY_ATTRIBUTES`

Run `FileTimeCopyDemo`, then remove `COPY_ATTRIBUTES` and compare the target's `lastModified`. Separate local file-store observations from portable application requirements.

### Practice H — Missing File

Run `FileTimeMissingDemo`, replacing the `NoSuchFileException` catch policy with a method returning `Optional<FileTime>` when business rules genuinely permit “missing file”. Other `IOException`s must still propagate, not silently become empty.

### Practice I — Data Synchronization

Create two files with identical contents and different mtimes, then two files with different contents and the same mtime. Write a conclusion explaining why mtime is a heuristic rather than a checksum.

### Practice J — UTC Filter

Write a method taking `Path` and `Instant threshold` that returns true when `Files.getLastModifiedTime(path).toInstant().isAfter(threshold)`. Test equal, older, and newer boundaries; use a temp file and fixed timestamps so tests do not depend on the live clock.

## 25. Official Java References

- [Oracle Java SE 17 — FileTime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/FileTime.html): `fromMillis`, `from(long,TimeUnit)`, `from(Instant)`, `toMillis`, `toInstant`, `compareTo`, precision, and extreme values.
- [Oracle Java SE 17 — BasicFileAttributes](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html): `creationTime`, `lastModifiedTime`, `lastAccessTime`, fallbacks when file systems lack support.
- [Oracle Java SE 17 — BasicFileAttributeView](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/BasicFileAttributeView.html): `readAttributes`, `setTimes`, parameter order, `null` semantics, and lack of atomicity/precision guarantees.
- [Oracle Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `readAttributes`, `getAttribute`, `setAttribute`, `getLastModifiedTime`, `setLastModifiedTime`, `copy`, and `getFileAttributeView`.
- [Oracle Java SE 17 — LinkOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/LinkOption.html): `NOFOLLOW_LINKS`.
- [Oracle Java SE 17 — StandardCopyOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/StandardCopyOption.html): `COPY_ATTRIBUTES`.
- [Oracle Java SE 17 — Instant](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Instant.html) and [ZoneId](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/ZoneId.html): absolute instants and time-zone display.
- [Oracle Java SE 17 — TimeUnit](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/TimeUnit.html): time units when constructing `FileTime`.

**Remember:** `FileTime` is a **point-in-time value**, whereas `BasicFileAttributes` is how you read timestamps reported by the file system for **a specific file**. Use `creationTime()`, `lastModifiedTime()`, `lastAccessTime()` to read; `Files.getLastModifiedTime` when only mtime is needed; `setLastModifiedTime` or `BasicFileAttributeView.setTimes` when updates are needed. Separate **UTC timestamps** from **display times**, account for **provider resolution and support**, never treat atime/creation/mtime as immutable proof, and always handle `IOException`/symlinks/concurrency per application contract.