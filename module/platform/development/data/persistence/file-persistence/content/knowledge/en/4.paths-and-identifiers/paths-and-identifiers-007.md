# Handling Unicode, Letter Case, and File Name Characters

File names are part of the storage interface. The same Unicode string can be represented by multiple equivalent sequences of code points; two names differing only in letter case can be two distinct files on one file system yet point to the same name on another. A character permitted on Linux can also be rejected or interpreted specially on Windows.

Therefore, a Java application should not treat a file name as an arbitrary string and concatenate it directly onto a path. You need to define a file naming policy, normalize Unicode consistently, decide case-sensitivity rules, validate characters and lengths, detect collisions before creating files, and protect paths from escaping the data directory.

## 1. Java Strings and Unicode File Names

Java represents `String` using UTF-16. A Unicode character can occupy one or two code units; a character seen by the user can also be formed by multiple combining code points.

Three concepts to distinguish:

| Concept | Meaning | Example |
|---|---|---|
| UTF-16 code unit | The unit counted by `String.length()`. | Characters outside the BMP typically take two code units. |
| Unicode code point | A character value in the Unicode code space. | An emoji can be one code point or a sequence of multiple code points. |
| Grapheme cluster | A unit close to a character as perceived by the user. | A letter plus combining marks can render as a single character. |

Consequently, `String.length()` is neither the number of user-perceived characters nor the number of bytes stored on the file system. When enforcing name limits, explicitly state whether the limit is measured in code units, code points, or encoded bytes. The file system may also apply its own limit per path component.

### 1.1. Two Equivalent Representations

Unicode allows certain characters to have multiple canonically equivalent representations. For example, the letter `é` can be represented by:

- A single precomposed code point: `U+00E9` (LATIN SMALL LETTER E WITH ACUTE).
- Two code points: `U+0065` (LATIN SMALL LETTER E) followed by `U+0301` (COMBINING ACUTE ACCENT).

The two strings can look identical yet fail raw string comparison via `String.equals`. When used as file names, the outcome depends on the file system and how the provider handles Unicode. Some file systems preserve the input form verbatim; others have their own normalization or equivalence comparison rules.

### 1.2. NFC and NFD Normalization

Java provides `java.text.Normalizer` to convert strings into a normalized form:

```java
import java.text.Normalizer;

String nfc = Normalizer.normalize(input, Normalizer.Form.NFC);
String nfd = Normalizer.normalize(input, Normalizer.Form.NFD);
```

- **NFC** prefers canonically composed forms where possible. This is typically the practical choice for display names and names stored in application metadata.
- **NFD** decomposes characters into canonical components.
- **NFKC/NFKD** also apply compatibility equivalence. They can merge characters with similar visual appearance or presentational meaning, so they should not be applied indiscriminately to display names or original data.

Normalization does not turn every visually similar character into the same character. For instance, the Latin letter `a` and the Cyrillic letter `а` are two distinct code points even though their shapes can look very similar. Nor does normalization eliminate directional control characters, zero-width characters, or all name-spoofing issues.

### 1.3. Choosing a Normalization Policy

If the application allows Unicode names, select a single normalization form for names used as business keys. A common policy is:

1. Receive the Unicode string from input.
2. Check for null and enforce an input size limit before expensive processing.
3. Normalize to NFC.
4. Check for forbidden characters, special names, and length limits.
5. Check for collisions according to the application's comparison policy.
6. Only then construct a `Path` and perform file system operations.

Do not batch-rename existing names to normalize them without a collision and recovery plan. Two legacy files can collapse into the same name after normalization. Detect and resolve conflicts before migrating data.

## 2. Letter Case and Comparison Rules

### 2.1. File Systems May Be Case-Sensitive or Case-Insensitive

There is no single rule across all machines:

| Common environment | Typical behavior | Notes |
|---|---|---|
| Linux with ext4, XFS, and many Unix file systems | Case-sensitive. | `Report.txt` and `report.txt` can be two separate files. |
| Windows with default NTFS | Usually case-insensitive while preserving the casing used at creation. | Per-directory case-sensitivity can be enabled. |
| macOS with default APFS | Usually case-insensitive. | Case-sensitive APFS volumes can be created; Unicode rules should also be tested on the actual volume. |
| Network file systems or custom providers | Depends on the server and provider. | A Java client cannot reliably infer policy from OS name alone. |

For example, `Data.bin` and `data.bin` can refer to the same object on a case-insensitive volume. If an application is developed on a case-sensitive file system and then deployed to a case-insensitive environment, two previously valid names can collide.

A file system can preserve the casing entered while still comparing case-insensitively. Therefore, "case-preserving" does not mean "case-sensitive".

### 2.2. Do Not Use the Default Locale to Build Name Keys

Lowercasing via no-arg `String.toLowerCase()` depends on the process's default locale. Results can vary across machines with different locales. For text keys independent of UI language, at minimum use `Locale.ROOT`:

```java
import java.util.Locale;

String key = name.toLowerCase(Locale.ROOT);
```

However, `toLowerCase(Locale.ROOT)` is still not an exact simulation of every file system's comparison rules. Unicode case folding and individual file system name-matching rules can differ; simple lowercasing also does not handle all Unicode expansions or equivalences.

`String.equalsIgnoreCase` is useful for certain application-level case-insensitive comparisons, yet it is no guarantee that two names will or will not collide on the target file system. Neither API should be used to assert upfront that a path is guaranteed unique across all platforms.

### 2.3. Clearly Define the Identity Policy

Three distinct needs are often conflated:

- **Display name:** preserves the spelling chosen by the user and may contain Unicode.
- **Business key:** determines whether two names are considered the same item in the application.
- **Physical name:** the name component used to create the file on the file system.

For critical data, a safe approach is to use an application-generated stable ID as the physical name while storing the Unicode name in metadata:

```text
data/
  objects/
    2f8a...c91.dat
    90bd...2a4.dat
  metadata/
    2f8a...c91.json
    90bd...2a4.json
```

The ID can be a UUID or a sufficiently strong random identifier. The display name is stored as a data field and can change without renaming the file. This reduces reliance on file system Unicode and case-sensitivity rules while preventing user-supplied names from becoming a direct part of the path.

If business requirements mandate using user-supplied names as file names, publish a concrete comparison policy. For ASCII-only name sets, a clear ASCII lowercase rule can be applied. For full Unicode, a well-defined, tested, and consistently maintained case-folding rule is needed; a specialized Unicode library may be required. Never claim that rule matches every file system.

## 3. Valid Characters in File Names

### 3.1. Operating System Differences

On POSIX-style systems, `/` is the path separator and the NUL byte cannot appear in a name component. Many other characters are permitted at the file system level, though they may not be friendly to shell tools or interchange protocols.

Windows enforces more restrictions in standard Win32 interfaces. Characters typically disallowed in a name component include:

```text
< > : " / \ | ? *
```

In addition, standard Windows names must not end with a dot or a space. Several device names are reserved, such as `CON`, `PRN`, `AUX`, `NUL`, `COM1` through `COM9`, and `LPT1` through `LPT9`; these names can still be reserved when given an extension, e.g., `CON.txt`. Additional device name variants depend on Windows versions and rules.

The rules above describe practical compatibility for standard Windows paths, not an exhaustive list for every low-level API or file system. If the application must run across multiple platforms, select a portable name set narrower than the intersection of target environments.

### 3.2. Control Characters and Operationally Difficult Characters

Even when permitted by the file system, the following characters often cause trouble:

- Control characters such as newline, tab, and C0/C1 characters.
- Zero-width or formatting characters that can make a displayed name differ from its actual contents.
- Bidirectional text control characters such as RIGHT-TO-LEFT OVERRIDE, which can make extensions appear in misleading positions.
- Trailing spaces or dots in names on Windows environments.
- Names starting with a dot if operational tools treat them as hidden files.
- Names exceeding limits of the file system or backup tools.

It is not strictly necessary to ban all Unicode characters. Instead, explicitly define which characters have business meaning, which can cause display confusion, and which are incompatible with deployment environments.

### 3.3. Name Length

Length limits may be measured in bytes, code units, or file-system-specific rules. Some file systems enforce limits per name component, and some also limit the total path. On Windows, path limits also depend on the API used and long-path support configuration.

Do not assume a single fixed limit applies to all environments. Applications should set a business limit lower than the limits of supported file systems and tools, and measure along multiple dimensions:

- Unicode code point count for bounding user experience.
- Byte count after UTF-8 encoding if required by metadata formats or protocols.
- Actual limits enforced by the target provider/file system when creating the file.

Pre-checking length yields clearer error messages, though file creation can still fail due to real limits, permissions, quotas, or environment changes.

## 4. Building a Portable File Name Policy

A portable policy does not need to forbid Unicode. It needs to separate display names from storage names, normalize consistently, and eliminate constructs that vary across platforms.

For example, if user-supplied names must be stored directly, a baseline policy can:

1. Normalize to NFC.
2. Reject empty strings, `.`, and `..`.
3. Reject both `/` and `\\` so the name is always a single component across platforms.
4. Reject control characters and commonly prohibited Windows characters.
5. Reject trailing dots or spaces.
6. Reject Windows reserved device names.
7. Enforce application-defined code point and UTF-8 byte limits.
8. Check for collisions after normalization and according to the application's uniqueness rules.

Java example:

```java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Locale;
import java.util.Set;

public final class FileNamePolicy {
    private static final Set<String> WINDOWS_RESERVED = Set.of(
            "CON", "PRN", "AUX", "NUL");

    private FileNamePolicy() {}

    public static String validate(String raw, int maxCodePoints,
                                  int maxUtf8Bytes) {
        if (raw == null) {
            throw new IllegalArgumentException("Name is required");
        }

        String name = Normalizer.normalize(raw, Normalizer.Form.NFC);
        if (name.isBlank() || name.equals(".") || name.equals("..")) {
            throw new IllegalArgumentException("Invalid empty or dot name");
        }

        for (int offset = 0; offset < name.length();) {
            int cp = name.codePointAt(offset);
            if (Character.isISOControl(cp)
                    || cp == '/' || cp == '\\'
                    || cp == '<' || cp == '>' || cp == ':'
                    || cp == '"' || cp == '|' || cp == '?'
                    || cp == '*') {
                throw new IllegalArgumentException(
                        "Name contains a prohibited character");
            }
            offset += Character.charCount(cp);
        }

        if (name.endsWith(".") || name.endsWith(" ")) {
            throw new IllegalArgumentException(
                    "Name cannot end with dot or space");
        }

        int dot = name.indexOf('.');
        String deviceBase = (dot >= 0 ? name.substring(0, dot) : name)
                .toUpperCase(Locale.ROOT);
        if (WINDOWS_RESERVED.contains(deviceBase)
                || deviceBase.matches("COM[1-9]")
                || deviceBase.matches("LPT[1-9]")) {
            throw new IllegalArgumentException("Reserved device name");
        }

        int codePoints = name.codePointCount(0, name.length());
        int utf8Bytes = name.getBytes(StandardCharsets.UTF_8).length;
        if (codePoints > maxCodePoints || utf8Bytes > maxUtf8Bytes) {
            throw new IllegalArgumentException("Name is too long");
        }

        return name;
    }
}
```

This is an illustrative policy, not a complete validator for every rule of every Windows version or file system. If strict Windows compatibility is needed, add platform-reserved device name variants, verify path limits, and test on real Windows systems. The code point and byte limits in the example must be configured by the application; they do not replace file system limits.

The function returns the normalized name. Callers must use this exact returned string for uniqueness checks and path construction; checking one string and storing a different input string leads to inconsistent rules.

## 5. Checking Duplicate Names and Collisions

### 5.1. Normalize Before Checking Uniqueness

If the application's policy considers two canonical Unicode forms to be the same name, normalize both the new name and stored names to the same form before comparing. For example, under an NFC policy, the key can begin with:

```java
String normalized = Normalizer.normalize(name, Normalizer.Form.NFC);
```

If business logic is also case-insensitive, add a well-defined case-folding rule. Do not rely solely on `toLowerCase(Locale.ROOT)` and assert the result matches Windows, macOS, Linux, and every network file system.

A simple way to reduce risk is to generate a separate storage ID and enforce uniqueness on the ID. If display names must be unique, manage a business index following the chosen Unicode policy and update the index alongside the journal or manifest within the same commit protocol.

### 5.2. Path.equals Does Not Prove the Same File

`Path.equals` compares path representations according to the provider. It is not a physical identity check. Two different paths can point to the same file via symbolic links or hard links; two different spellings can also be treated as the same object by a case-insensitive file system.

When both paths already exist, `Files.isSameFile(pathA, pathB)` can check whether they refer to the same file according to the provider:

```java
boolean same = Files.isSameFile(pathA, pathB);
```

This check may access the file system and throw `IOException`. It cannot be used to reserve a nonexistent name, nor does it eliminate race conditions between checking and creating a file.

### 5.3. Use CREATE_NEW to Avoid Unintended Overwrites

If the goal is to create a new file and fail when the name already exists, use `CREATE_NEW`:

```java
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

try (OutputStream out = Files.newOutputStream(
        target,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE)) {
    out.write(content);
}
```

`CREATE_NEW` requires creation to fail if the file already exists; checking and creation are performed as a single file system operation per the provider. This is better than the "check `exists`, then create" pattern, because another process can create the file between those two steps.

If the application needs to replace an existing version, use a temporary-file write, sync, and atomic publish workflow designed for the target file system. Do not carelessly use `CREATE` or `TRUNCATE_EXISTING` on user-controlled paths.

## 6. Using Path Safely with User-Supplied Names

`Path` represents paths according to the provider. It helps join and normalize path components, but does not automatically verify access permissions or guarantee a path stays inside a root directory.

### 6.1. Accept Only a Single Name Component

If an API only needs a file name, do not accept a full path from the user. Verify it is a single component, then join it with the configured root directory:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static Path createUnder(Path dataDirectory, String rawName,
                        byte[] content) throws IOException {
    String safeName = FileNamePolicy.validate(rawName, 120, 240);

    Path root = dataDirectory.toRealPath();
    Path namePath = root.getFileSystem().getPath(safeName);
    if (namePath.isAbsolute() || namePath.getRoot() != null
            || namePath.getNameCount() != 1) {
        throw new IllegalArgumentException("Expected one file-name component");
    }

    Path target = root.resolve(namePath).normalize();
    if (!root.equals(target.getParent())) {
        throw new IllegalArgumentException("Path escapes data directory");
    }

    try (var out = Files.newOutputStream(
            target,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        out.write(content);
    }
    return target;
}
```

The example assumes the root directory already exists and the caller wants to create a new file. `FileNamePolicy.validate` is the policy from the previous section. If names within subdirectories must be permitted, design per-component rules and directory-creation procedures separately; never relax validation by accepting arbitrary path strings.

### 6.2. normalize Does Not Resolve Symbolic Links

`Path.normalize()` only handles `.` and `..` components lexically. It does not access the file system to resolve symbolic links. For instance, a path may appear syntactically under `data/` while a subdirectory is a symbolic link pointing outside.

`toRealPath()` resolves a path to its real object and normally requires the object to exist. It is useful for establishing the real root directory before operating, yet checking a path and reopening it later can still hit race conditions if another process alters directories or links.

If the data directory can be modified by untrusted users, control permissions on parent directories, prevent them from swapping directories or symlinks during operations, and consider `SecureDirectoryStream` when supported by the provider. Calling `normalize().startsWith(root)` alone is not a complete security boundary.

### 6.3. Do Not Manually Concatenate Separators

Avoid string concatenation such as `base + "/" + name`. Separators and path parsing rules belong to the provider. Use `Path.resolve` to combine components and use `getFileName`, `getParent`, and `getRoot` to inspect structure.

For user-entered names, reject both `/` and `\\` if the policy requires a portable single-component name. On one platform, one of those characters might not be a separator; when data is moved to another platform, it can become a separator.

## 7. Unicode and Display Safety

A file name may be valid to the file system yet mislead operators or users. This is especially important when names appear in admin UIs, logs, download paths, or file listings.

### 7.1. Homoglyphs

Letters from different scripts can look nearly identical. For example, Latin `a` and Cyrillic `а` do not share the same code point. NFC normalization does not merge them.

For systems with sensitive identifiers:

- Display a stable ID alongside user-facing names.
- Warn when a name mixes unusual scripts if appropriate for the business domain.
- Enforce uniqueness rules at the application layer.
- Do not rely on display names as proof of identity or ownership.

### 7.2. Bidirectional Text Control Characters

Unicode includes formatting characters that control display direction. They can make a string appear different from its actual code point order, particularly in names with extensions. For file names shown in logs or admin tools, consider rejecting unnecessary formatting control characters or displaying them in escaped form.

### 7.3. Zero-Width Characters and Combining Marks

Zero-width characters can be invisible while still forming part of the name. Combining marks can make names appear visually identical even when their strings differ. If the business domain does not need these characters, apply a selective rejection policy. Do not automatically strip all non-ASCII characters, as doing so can corrupt valid names in many languages.

When logging, log both an escaped display representation and the object's stable identifier. That way, two visually identical names remain distinguishable during investigations.

## 8. Storing Unicode Names Stably Across Platforms

A design can separate three fields:

```json
{
  "storageId": "2f8a5f1c-...",
  "displayName": "Báo cáo quý I – Đà Nẵng",
  "normalizedName": "Báo cáo quý I – Đà Nẵng",
  "namePolicyVersion": 1
}
```

- `storageId` determines the physical file name and does not depend on Unicode spelling.
- `displayName` preserves the user-entered name per the application's display policy.
- `normalizedName` is the normalized form used for searching or uniqueness checks per policy.
- `namePolicyVersion` identifies which rule was used in case the policy changes in the future.

It is not strictly necessary to store both `displayName` and `normalizedName` if the latter can be recomputed safely. However, if normalization output depends on library versions or upgraded case-folding rules, persisting the policy version enables controlled migrations.

If the naming policy must change:

1. Read and inventory existing names.
2. Compute keys under the new policy without overwriting data.
3. Detect all collisions prior to migration.
4. Decide which names are kept, renamed, or require user action.
5. Write the new mapping using a recoverable snapshot/journal.
6. Delete old metadata only after the new mapping has been verified.

Never silently rename thousands of physical files simply because a new Java or Unicode library version produces different normalization output.

## 9. Testing Naming Policies on Real File Systems

Unit tests for normalization and validation functions can verify application logic. However, behaviors such as case sensitivity, name limits, forbidden characters, and Unicode normalization also depend on the provider and file system. Integration testing on deployment platforms is required.

Recommended test groups:

| Category | Example | What to verify |
|---|---|---|
| Unicode normalization | NFC and NFD of the same name. | Application normalizes and detects collisions per policy. |
| Case sensitivity | `Report.txt` and `report.txt`. | Behavior matches application-level uniqueness and target file system. |
| Forbidden characters | Slash, backslash, colon, control characters. | Name is rejected before file creation. |
| Device names | `CON`, `NUL.txt`, `COM1.log`. | Portable policy rejects reserved names. |
| Length | Names with many code points, non-BMP characters, long UTF-8. | Code point/byte limits and file system limits are handled. |
| Collisions | Two names becoming the same key after NFC or case folding. | Does not overwrite or create ambiguous mappings. |
| Path traversal | `../x`, absolute paths, embedded separators. | Input cannot escape the data directory. |
| Symbolic links | Directory component pointing outside. | Link policy and directory permissions prevent out-of-bounds access. |
| Concurrency | Two processes creating the same name. | Only one `CREATE_NEW` operation succeeds. |

Maintain a test dataset containing precomposed Unicode names, names with combining marks, mixed casing, non-BMP characters, control characters, and reserved names. Run that suite on Windows, Linux, macOS, or network file systems if those environments are supported.

## 10. Error-Prone Assumptions

| Assumption | Why it is dangerous | Mitigation |
|---|---|---|
| Two visually identical strings are equal. | Unicode has multiple canonical representations and homoglyphs. | Normalize and use explicit business keys. |
| `String.length()` is the character count. | It counts UTF-16 code units. | Use `codePointCount` or measure graphemes as needed. |
| All file systems are case-sensitive. | Windows/macOS often have case-insensitive defaults; configurations can vary. | Enforce uniqueness at the application layer. |
| `toLowerCase()` produces stable keys. | Output depends on the default locale. | Use `Locale.ROOT` and a defined case-folding policy. |
| `toLowerCase(Locale.ROOT)` simulates the file system. | File system rules do not match Java lowercasing uniformly. | Do not rely on it to guarantee no physical collision. |
| `normalize()` completely stops path traversal. | It does not resolve symlinks or race conditions. | Accept a single component, control directories and permissions. |
| `Path.equals()` identifies the same file. | It compares provider path representations. | Use `Files.isSameFile` when both objects exist. |
| Names valid on dev machines will work in production. | Character, casing, and length rules differ. | Use a portable policy and test on target file systems. |

## 11. Design Checklist

- [ ] Separate display name, business key, and physical file name.
- [ ] Choose a Unicode normalization form, typically NFC, and apply it consistently.
- [ ] Do not apply NFKC/NFKD to original names without evaluating semantic changes.
- [ ] Define case-sensitivity rules at the application layer.
- [ ] Never use the default locale to generate name keys.
- [ ] Validate control characters, separators, forbidden characters, and device names.
- [ ] Set code point/byte limits appropriate for target platforms.
- [ ] Check uniqueness after normalization and per the documented policy.
- [ ] Use stable IDs for physical names when data is critical.
- [ ] Accept only a single name component when the API does not need arbitrary paths.
- [ ] Use `CREATE_NEW` when creating new files without overwriting.
- [ ] Address symbolic links, TOCTOU, and root directory permissions.
- [ ] Test on real file systems and providers.

## Conclusion

Unicode, letter case, and file name character rules belong to both the application and the file system. Java provides `String`, `Normalizer`, `Path`, `Files`, and related APIs to work with them, yet cannot force every platform to share the same normalization, comparison, or name-limit semantics.

A resilient design chooses explicit policies: consistent Unicode normalization, clear name-comparison rules, character and length validation, collision detection, non-overwriting file creation, and root directory protection. For critical data, use stable IDs as physical names and keep Unicode names in metadata. When these decisions are tested on real file systems, the application avoids many data-loss, accidental-overwrite, and cross-environment bugs.
