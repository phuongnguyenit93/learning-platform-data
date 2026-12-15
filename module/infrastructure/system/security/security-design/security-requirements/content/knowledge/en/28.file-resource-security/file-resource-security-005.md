# Filename normalization

## 1. Security objective of filename normalization

Filename normalization is the process of transforming a filename into a deterministic representation per policy so that components can store, compare, and display it consistently. In security requirements design, it is necessary to specify the input data, transformation, acceptance criteria, and how the result is used. Saying "sanitize filenames" does not specify any of those.

A learning platform accepts assignments and documents in Vietnamese. Learners may upload names containing diacritics, names matching previous submissions, or strings resembling paths. If the application concatenates user-supplied names into storage directories, a naming bug can become an out-of-scope write, overwrite, or wrong-resource access. If it simply strips diacritics to create storage names, distinct filenames can collapse into the same name.

Normalization must work together with validation, resource identifiers, authorization, and safe storage operations. A valid display name does not prove file content is safe; an NFC-normalized name does not become an allowed path; and a hard-to-guess ID does not replace permission checks.

[OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html#filename-safety) recommends using application-generated storage names and placing limits on user-supplied names. This lesson concretizes that choice into requirements for upload, rename, background processing, download, and export in the File and resource security module.

The rules and numbers below are an assumed profile for exercise materials. They illustrate how to translate risks into measurable conditions rather than a universal filename rule set for every operating system or product.

## 2. Distinguishing user names, display labels, and storage identifiers

A single `filename` field is often overloaded for too many purposes. Design should define distinct values and their sources:

| Value | Source | Role and limits |
|---|---|---|
| Protocol-received name | Client or import system | Untrusted data, still dependent on channel parser/encoding |
| `displayName` | Server-normalized and validated per policy | User-facing label; does not decide storage location or access permissions |
| `assetId` | Server-generated | Resource record identifier, used in authorization checks and APIs |
| `storageKey` | Server-generated from internal identifiers and structure | Actual object/file address, never built directly from `displayName` |
| `downloadName` | Server-chosen per output policy | Download filename hint, must match content type and header encoding |
| Archive entry name | Export/import per dedicated contract | Carries relative path semantics, must be validated per entry |

Post-validation metadata might look like:

```json
{
  "assetId": "asset-7e41",
  "tenantId": "tenant-a",
  "ownerSubjectId": "student-18",
  "displayName": "Bài tập tuần 1.pdf",
  "namePolicyVersion": "assignment-name-v2",
  "metadataVersion": 4,
  "storageKey": "objects/7e/7e41b9c0a2604df78921456d1d0075a8",
  "resourceState": "QUARANTINED"
}
```

These IDs and keys merely illustrate structure. Tenant, owner, and key must come from verified context; never let clients declare a `storageKey` to write into an existing resource. Asset IDs need not be secret; the server always verifies the caller's permissions on that asset.

Changing `displayName` does not require moving blobs or changing physical keys in this design. A resource keeps the same asset ID/storage key and receives a new metadata version. Replacing content requires a separate content-versioning workflow to avoid turning rename into an uncontrolled overwrite.

Original names, if retained for investigation, must have bounds, read permissions, and safe representation. Do not log full headers or unvalidated names by default. When retaining raw inputs is unnecessary, avoid creating extra copies of personal data merely for debugging convenience.

## 3. Locking down the decoding contract at each boundary

Names may arrive via multipart, JSON, URLs, queues, or archives. Each channel has distinct parsing/encoding rules. Know what the adapter has already done before calling the normalization function: character decoding, quoting, escaping, or parameter conversions. Never apply a blanket `URL decode` chain across all sources.

An illustrative pipeline:

```mermaid
flowchart LR
    A[Bounded protocol data] --> B[Contract-compliant parser and decoder]
    B --> C[Validate valid Unicode string and preliminary size]
    C --> D[Normalize to NFC]
    D --> E[Enforce name policy on final result]
    E --> F[Store metadata with server-generated key]
    F --> G[Check authorization and state on use]
```

With JSON, escapes like `\u002f` in the wire representation must be processed by the parser for the exact JSON layer. The name function receives the post-parse string value and must reject slash characters if the profile forbids them. It must not further decode strings that look like escapes merely because percent signs or backslashes appear in the data.

For instance, a JSON string containing literal `%2F` does not inherently mean a slash at the metadata layer. This lesson's profile forbids `%`, so it rejects that name by allowlist rather than treating it as a path and taking the basename. If a product needs `%` in labels, keep its literal meaning and verify downstream consumers do not decode it again.

URL-encoded names in path/query APIs must be handled per the route's contract; the application must know whether the framework already decoded them. If one layer checks pre-decode while storage uses post-decode, the two layers can interpret differently. The core rule is a single deterministic transformation chain checked on the actual representation used—not "decode as many times as possible to be safe."

Undecodable input must yield a clear outcome. The profile mandates a strict decoder for the configured channel rather than silently replacing bad bytes with replacement characters and treating them as the same name. JSON escapes can produce unpaired surrogates in some libraries, so post-parse Unicode validation remains necessary.

Also specify duplicate or conflicting parameters. If a single part has multiple name sources and the adapter cannot determine one uniquely per contract, reject rather than letting the validator inspect the first while storage uses the last. Do not reuse response `Content-Disposition` parsers as the default rule for multipart uploads.

## 4. Choosing a Unicode form and defining equivalence

An accented character can be represented as a precomposed character or a base character plus combining marks. For Vietnamese labels, the profile selects NFC to yield a uniform representation for canonically equivalent forms while preserving diacritics and original letters.

[Unicode UAX #15](https://www.unicode.org/reports/tr15/) distinguishes NFC/NFD based on canonical equivalence from NFKC/NFKD which add compatibility mappings. Because compatibility mappings can alter meaningful textual distinctions, choose deliberately for the purpose rather than using NFKC as a generic "sanitizer."

Examples written with escapes to show exact data:

```text
"B\u00E0i.pdf"        -> NFC -> "B\u00E0i.pdf"
"Ba\u0300i.pdf"       -> NFC -> "B\u00E0i.pdf"

NFC does not turn a slash-lookalike character into an ASCII slash.
Another pipeline using NFKC might produce ASCII punctuation from compatibility characters.
Every subsequent transformation must sit within the contract and be re-validated.
```

NFC does not automatically fold case, strip diacritics, detect all homoglyphs, or establish file ownership. `Bài.pdf` and `Bai.pdf` are two distinct labels in the profile. Visually similar Latin and non-Latin characters must not be conflated merely because they look alike to a reader.

If a case-insensitive comparison key is required, define it as a separate value with explicit algorithm, locale/version, and scope. Never use the host machine's default locale for ad-hoc lowercasing. Never treat two labels sharing a comparison key as grounds to overwrite someone else's resource.

Display controls must consider directional control characters and invisible characters. The exercise-document profile rejects invisible format characters and bidi controls in labels; this is a product character-set restriction. It still permits standard letters and combining marks within the supported set. For products serving scripts needing different rules, adjust the policy and presentation rather than blindly stripping all non-ASCII characters.

Limits must be checked both before and after normalization. Length in code points, UTF-16 code units, UTF-8 bytes, and user-perceived graphemes are not identical. A limit written as "120 characters" must specify how it is counted; never treat Java's `String.length()` as visual character count in all cases.

## 5. Defining a verifiable name profile

The lesson's `assignment-name-v2` profile applies to assignment document labels ending in `pdf`, `png`, `jpg`, `txt`. File content upload is checked separately; passing the name allowlist does not immediately authorize serving the file.

| Attribute | Illustrative profile rule |
|---|---|
| Input to function | A protocol-parsed string; non-null/non-empty, no unpaired surrogates |
| Preliminary limit | Max 1,024 UTF-16 code units post-parse; adapter header/body limits set separately |
| Unicode normalization | NFC, executed server-side using a version-managed library |
| Post-NFC limit | Max 120 Unicode code points and 240 bytes when UTF-8 encoded |
| Allowed characters | Unicode letters, Unicode decimal digits, combining marks Mn/Mc; ASCII space, `_`, `-`, `.` |
| Leading character | Letter or digit; must not start with dot, hyphen, or space |
| Trailing character | No trailing ASCII space or dot; do not auto-trim to accept |
| Dots | Reject `..`; single dots allowed for version labels and suffix |
| Extension | Non-empty stem and final ASCII suffix in allowlist, case-insensitive comparison |
| Reserved names | Reject policy's Windows device-name group, even with a suffix |
| Path/control | No `/`, `\`, colon, NUL, CR/LF, or characters outside allowlist |
| Effect on rejection | Create no accessible resource, do not overwrite, and do not "helpfully fix" into another name |

The 240-byte limit is an application limit, not a claim that every filesystem shares that limit. The profile's physical names are server-generated with a separate cap smaller than the storage target's verified capacity. For exports, total path length and directory segments must also be considered.

The profile lets `bai-tap.v1.pdf`, `Bài tập tuần 1.PDF`, or `ghi_chu.txt` proceed to further checks. `../ghi_chu.txt`, `.hidden.pdf`, `ghi_chu.pdf.`, `ghi_chu.pdf `, and names with out-of-set characters are rejected. Do not strip slashes, collapse dots, or truncate extensions to make dangerous names appear valid.

Not every profile needs to forbid `..` inside a basename; here it is a simple, conservative policy. What protects writes remains server-controlled storage names and properly scoped storage operations. Banning a string pattern does not replace path controls if another flow still accepts user-chosen paths.

Missing names may be substituted by another API with a server label like `document-<assetId>.pdf` if the contract permits. In this label-validation profile, empty names are rejected. Distinguish intentional product decisions from library default behaviors upon parse failure.

## 6. Handling special names and platform differences

A name that works on a Linux host is not guaranteed safe when downloaded on Windows, packed into a ZIP, or opened by other software. [Microsoft Naming Files, Paths, and Namespaces](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file) describes reserved characters, device names, path interpretation, and case differences. This profile applies a conservative compatibility set at the label layer and uses independent keys for storage.

| Group | Test input examples | Outcome under profile |
|---|---|---|
| Relative paths | `..\report.pdf`, `folder/report.pdf` | Reject separators/paths instead of silently taking basename |
| Drive or rooted paths | `C:\report.pdf`, `C:report.pdf`, `/tmp/report.pdf` | Reject; never choose namespace or storage location |
| UNC/device namespace | `\\server\share\a.pdf`, `\\?\C:\a.pdf` | Reject at label layer |
| Alternate data stream | `report.pdf:extra` | Reject colon, create no auxiliary streams or suffixes |
| Device names | `NUL.txt`, `CON.pdf`, `COM1.txt` | Reject per reserved-name list |
| Unstable trailing chars | `report.pdf.`, `report.pdf ` | Reject without relying on downstream stripping |
| Case differences | `Report.pdf`, `report.pdf` | Must not cause overwrite; duplicate-label policy defined separately |

Windows lists also include names like `COM¹`, `COM²`, `COM³` and corresponding LPT variants. In this profile's character allowlist, superscript digits are not decimal digits and are already disallowed; reserved-name checks must still be explicitly maintained if the character policy changes.

To match device names, the profile takes the portion before the first dot, strips trailing ASCII spaces solely for forbidden-name detection, and compares ASCII case-insensitively. This is a conservative check, not a display-renaming rule. It rejects `CON .pdf` rather than trimming and saving under a different name.

Never assume paths are dangerous only when starting with `..`. Rooted namespaces, drive-relative names, short aliases, or links can create alternative references. Server-generated storage names eliminate client control over those references; every read/write API using asset IDs continues enforcing resource scope.

Do not treat one environment's path limit as universal. Providers, filesystems, configurations, archive tools, and recipient software can differ. Targets supported by the product must be in the verified environment list.

## 7. Name collisions, canonical equivalence, and anti-overwrite

Two byte-distinct raw names can become the same `displayName` after NFC. Two case-differing names can collide on a case-insensitive export target. Two truncated or diacritic-stripped names can also collapse to the same string. Policy must define what happens rather than letting storage overwrite behavior decide.

The profile allows two assets to share a label within one submission if business logic allows; each asset has a distinct ID/key. If a virtual folder requires unique labels, enforce a unique constraint on the comparison key and proper scope, plus controlled check-and-write under concurrent requests. Never merely query "name not seen" and then write under that name.

Options may include rejecting with a duplicate-label error, suggesting a new name, or generating a label with an identifier suffix. If auto-generating an alternative name, return the actual name and re-verify all limits, suffixes, and uniqueness after appending the suffix. Never truncate security suffixes or extensions to fit length.

Object creation uses conditional create-new operations or equivalent guarantees rather than overwriting existing keys. Rarity of random ID collisions is no reason to omit controls. On conflict, regenerate the key or return an error per design; replacing content must be a separate authorized, versioned operation.

Renaming `displayName` uses metadata versioning/conditional updates so concurrent renames do not lose updates. Renaming does not change owner, tenant, access rights, content inspection state, or storage key. Never reset a quarantined file to ready simply because the new name carries an allowed suffix.

When exporting multiple resources, use formats like `assetId-safe-label.ext` or short server names in the archive alongside a manifest mapping IDs to labels. Policy must keep entry names unique across supported targets, including case and Unicode equivalence. Never merge two assets merely because user-facing names look alike.

## 8. Controlling write locations and archive entry names

Filename normalization and path normalization are distinct operations. In a design using server-generated storage keys, the storage adapter accepts only managed key structures. It does not accept a `displayName` and resolve it into a directory. Tenant prefixes must also be determined server-side, never letting clients switch them to pick another resource space.

When a component must write local files, requirements must cover allowed roots, directory permissions, links/reparse points, exclusive creation, and races between check and open. Simple prefix string comparison can confuse `/uploads` with `/uploads-other`. Path-component comparison improves syntactic checks but still requires actual filesystem resolution.

[Java Path API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Path.html#normalize()) notes that `normalize()` does not access the filesystem; eliminating `..` can alter meaning if symbolic links exist. Therefore, `resolve(...).normalize()` does not guarantee I/O stays within root, and calling `toRealPath()` then opening in a later step still faces race windows.

The requirement here is that every create/read/delete must stay within the permitted zone at the moment of I/O, using platform-appropriate mechanisms: root and parent directories unmodifiable by untrusted subjects, operations anchored to trusted directory handles where supported, and no following out-of-policy links. Exclusive creation prevents overwrites but does not automatically resolve links in parent directories. Guarantees must be verified in the real target environment.

Archives have different semantics from upload labels. An entry `chapter1/report.pdf` can be valid in a package structure yet cannot be passed raw to a basename-only function. A dedicated contract is needed: supported separators, depth/entry/length limits, dot-segment policies, device names, and post-transformation collisions for the extraction target.

The assumed package-import profile rejects entries with roots, drives, special namespaces, `.`/`..` dot segments, backslashes if only `/` separators are supported, or disallowed links. Never normalize `a/../report.pdf` and treat it as harmless while ignoring that the input violated structure. When creating files, maintain containment and link controls at I/O time.

Extract into a non-served quarantine area rather than writing directly into application directories. Collisions between two post-normalization entries must be detected before they overwrite one another; if streaming, design staging/commit mechanisms or equivalent guarantees. Limits on decompressed size, entry counts, and time are additional requirements, never inferred from filename limits.

## 9. Extensions and file content require separate cross-checking

The name `report.pdf` is merely a label claim. Extension allowlists help enforce policy but do not prove the actual file is a valid PDF, free of dangerous content, or authorized for access. Client-sent `Content-Type` does not establish that proof either.

The profile checks the suffix after parsing and NFC, taking the part after the final ASCII dot and comparing against `pdf`, `png`, `jpg`, `txt` under deterministic rules. Label case may be preserved; comparison suffixes use canonical ASCII form. Never validate via `contains(".pdf")` or truncating before NUL.

| Name | Name-layer outcome | What still must be checked |
|---|---|---|
| `report.v1.pdf` | Potentially valid per profile | Content, permissions, and inspection state |
| `report.pdf.exe` | Rejected due to disallowed final suffix | Never convert to `.pdf` by stripping the end |
| `report.exe.pdf` | Syntactically valid name | Never treat label as content proof; may add anti-confusion policy |
| `report.PDF` | Suffix matched per profile rules | Cross-check against verified content type |
| Name containing NUL or CR/LF | Rejected | Prevent native/header layers from seeing a truncated name |

If content mismatches allowed types, reject or hold in quarantine per upload flow. Never automatically append a safe extension and serve uninspected content. If the system transcodes content, derived artifacts receive their own ID/version, content type, and `downloadName`, never silently altering the original's meaning.

Previews/converters must receive server-controlled keys, run with appropriate privileges and resources, and never concatenate `displayName` into shell commands. A basename without slashes can still carry special meaning to CLI tools if misused. Never use filename normalization as a substitute for execution controls and sandboxing.

## 10. Generating context-appropriate download and display names

Names appearing in HTML, JSON, logs, URLs, and HTTP headers need different representations. A function producing NFC does not automatically produce HTML-safe or header-safe strings. Output must be encoded using context-appropriate mechanisms after validating data and permissions.

[RFC 6266, Section 4.3](https://www.rfc-editor.org/rfc/rfc6266.html#section-4.3) describes `filename` in response `Content-Disposition` as advisory, along with risks from paths, suffixes, and misleading characters. This RFC does not define how to parse `Content-Disposition` in multipart upload parts. Separate the two boundaries in specifications and library choices.

An illustrative response for a PDF satisfying serving conditions might use:

```http
Content-Type: application/pdf
Content-Disposition: attachment; filename="download-7e41.pdf"; filename*=UTF-8''B%C3%A0i.pdf
X-Content-Type-Options: nosniff
```

Here `filename` is a server-generated ASCII fallback, while `filename*` represents the Unicode name using extended-parameter encoding. Both must correspond to the same resource and approved suffix. The example illustrates headers only; it does not replace checking permissions, file state, or browser content-handling policies.

Use a header builder/library with a clear contract rather than concatenating raw filenames into response strings. Prevent CR/LF from injecting second headers, avoid conflicting duplicate parameters, and do not use URL form encoding as a default substitute for filename parameter encoding. Test actual emitted headers through gateways/CDNs and supported client behaviors.

In the UI, render names using text/context encoders rather than raw HTML. Display file types and statuses from verified metadata rather than icons inferred from misleading labels. When truncating long names for display, users still need a way to view the full name and suffix; UI truncation must not change the download identifier.

Server storage names, internal paths, and secrets in signed URLs must not leak solely through error responses. URLs or APIs using asset IDs must verify permissions at access time or use a specified capability mechanism. Allowing identical display names across two tenants must not cause caches or routers to return the wrong file.

## 11. Java example for the label normalization layer

The following example implements the core of the `assignment-name-v2` label profile. It accepts a contract-parsed string, returns an NFC `displayName`, and performs no I/O, URL decoding, content validation, authorization, or storage-key generation. Those controls belong to their respective boundaries and resource flows.

```java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Locale;
import java.util.Set;

public final class ExampleFilenamePolicy {
    private static final Set<String> EXTENSIONS =
            Set.of("pdf", "png", "jpg", "txt");
    private static final Set<String> BASIC_DEVICES =
            Set.of("CON", "PRN", "AUX", "NUL");

    public static String normalizeDisplayName(String decodedName) {
        if (decodedName == null || decodedName.isEmpty()
                || decodedName.length() > 1024) {
            throw invalid("INVALID_NAME_INPUT");
        }
        // codePoints() still exposes lone surrogates as values in this range.
        if (decodedName.codePoints()
                .anyMatch(cp -> cp >= 0xD800 && cp <= 0xDFFF)) {
            throw invalid("INVALID_UNICODE");
        }

        String name = Normalizer.normalize(decodedName, Normalizer.Form.NFC);
        if (name.isEmpty()
                || name.codePointCount(0, name.length()) > 120
                || name.getBytes(StandardCharsets.UTF_8).length > 240) {
            throw invalid("NAME_LENGTH_LIMIT");
        }
        if (!Character.isLetterOrDigit(name.codePointAt(0))
                || name.endsWith(" ")
                || name.endsWith(".")
                || name.contains("..")) {
            throw invalid("INVALID_NAME_STRUCTURE");
        }
        if (name.codePoints().anyMatch(cp -> !allowedCodePoint(cp))) {
            throw invalid("INVALID_NAME_CHARACTER");
        }

        int firstDot = name.indexOf('.');
        int lastDot = name.lastIndexOf('.');
        if (firstDot < 1 || lastDot == name.length() - 1) {
            throw invalid("MISSING_OR_INVALID_SUFFIX");
        }
        String extension = name.substring(lastDot + 1).toLowerCase(Locale.ROOT);
        if (!EXTENSIONS.contains(extension)) {
            throw invalid("SUFFIX_NOT_ALLOWED");
        }

        // Strip trailing ASCII spaces from stem solely for forbidden-name detection.
        // Do not alter returned name to silently accept a different name.
        String deviceStem = name.substring(0, firstDot)
                .replaceFirst(" +$", "")
                .toUpperCase(Locale.ROOT);
        if (BASIC_DEVICES.contains(deviceStem)
                || deviceStem.matches("(?:COM|LPT)[1-9¹²³]")) {
            throw invalid("RESERVED_NAME");
        }
        return name;
    }

    private static boolean allowedCodePoint(int cp) {
        int category = Character.getType(cp);
        return Character.isLetter(cp)
                || Character.isDigit(cp)
                || category == Character.NON_SPACING_MARK
                || category == Character.COMBINING_SPACING_MARK
                || cp == ' ' || cp == '_' || cp == '-' || cp == '.';
    }

    private static IllegalArgumentException invalid(String reason) {
        return new IllegalArgumentException(reason);
    }
}
```

`Normalizer.normalize` is Java's Unicode normalization API; the library does not provide product filename policies by itself. [Java Normalizer API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html) documents this functionality. The character set recognized by `Character` depends on runtime/version and must be managed across deployment environments and verification datasets.

The allowlist excludes slashes, backslashes, colons, percent signs, controls, format characters, and characters outside the profile. A letter or mark defined by Unicode but not yet recognized by the runtime version in use may fail policy; the application should communicate supported bounds rather than behaving differently across instances. Emoji are excluded from this illustrative profile.

The function preserves `displayName` case; it lowercases only the suffix and uppercases with `Locale.ROOT` for forbidden-name checks. It does not strip diacritics, trim labels, or extract basenames to mask input paths. Re-invoking on an accepted result must yield the same label under the same policy/runtime.

The function also does not check duplicate labels. If a virtual folder requires uniqueness, perform check-and-write using the comparison key and defined scope at the authoritative store. When auto-appending a suffix or building `downloadName`, validate the final result against the output policy; concatenating individually checked parts does not guarantee all properties of the complete name.

## 12. Errors, logging, and policy changes

Error codes may separate `INVALID_NAME_CHARACTER`, `NAME_LENGTH_LIMIT`, `RESERVED_NAME`, `SUFFIX_NOT_ALLOWED`, and metadata conflicts. Messages only need to help users rename files without leaking storage roots, private buckets, stack traces, or others' resource names. Never echo raw dangerous names back into HTML/logs to explain errors.

If partial content was received before detecting an invalid name, use controlled staging and cleanup. That content must not become a downloadable asset; cleanup must not rely on the raw filename to choose which file to delete. Internal IDs, staging deadlines, and quotas must suffice to prevent storage leaks when clients repeat failing requests.

Auditing should record asset ID, actor/tenant per policy, operation, metadata version, name policy version, and reason code. Store names only when needed, bounded and safely encoded. For control/bidi characters in rejected input, escaped representations or classification metadata are preferable to letting those characters alter log lines and mislead investigators.

Filenames can contain personal names, student IDs, or personal data. Log read permissions, support data, and retention must account for that data type. Never use `displayName` as an unbounded-cardinality metric label or let full filenames propagate across every trace beyond necessary scope.

Policy changes require versioning and a migration plan. When switching from non-NFC to NFC or changing case-comparison keys, first identify collisions within allowed scope. Never run bulk renames that overwrite existing data. Historical labels can be kept for protected display, blocking non-compliant new actions and prompting authorized users to rename per workflow.

Old names failing a new policy must never become a reason to use raw names to access content. Asset ID/storage key remains the source of identity. When exporting a historical name, apply the active output policy to generate a safe name and preserve proper mapping rather than bypassing guards because the resource is old.

## 13. Linking risks to evidence-backed requirements

| Risk ID | Scenario to control |
|---|---|
| R-FN-01 | Name or entry interpreted as an out-of-scope path/namespace |
| R-FN-02 | Two name forms collide after normalization, case mapping, or truncation and cause overwrite |
| R-FN-03 | NFC/suffix validated in one form but downstream tier decodes/transforms into another |
| R-FN-04 | Name misleads UI, headers, or logs to disguise file type or inject content |
| R-FN-05 | Name fails on Windows/clients/export or references special resources |
| R-FN-06 | Valid name used to bypass authorization/content checks or escape quarantine |
| R-FN-07 | Very long strings, combining-mark sequences, or error operations exhaust resources |
| R-FN-08 | Rename/migration/cleanup causes data loss or lacks evidence |

| ID | Illustrative profile requirement | Risks | Acceptance evidence |
|---|---|---|---|
| FN-01 | `displayName` never participates in choosing storage key/path or access rights; keys are server-generated | R-FN-01, R-FN-06 | Observe metadata and storage during upload/rename |
| FN-02 | Adapters have a single parse/decode contract, data limits, and conflict handling | R-FN-03, R-FN-07 | Tests per actual supported multipart/JSON/URL channel |
| FN-03 | Reject invalid Unicode; apply NFC server-side and record name policy version | R-FN-03 | Precomposed/decomposed pairs, lone surrogates, and decoder errors |
| FN-04 | Post-NFC max 120 code points and 240 UTF-8 bytes; preliminary cap 1,024 UTF-16 code units | R-FN-07 | Boundary tests and multi-byte/multi-code-point strings |
| FN-05 | Enforce allowlist, structure, suffix, and reserved-name policy from sections 5–6; never silently fix to accept | R-FN-01, R-FN-04, R-FN-05 | Dangerous-name suite and valid Vietnamese names |
| FN-06 | All transformations producing output names checked on final result; no out-of-contract re-decoding | R-FN-03 | Downstream, header, and export tests |
| FN-07 | Collision-controlled key generation; new uploads never overwrite existing resources | R-FN-02 | Concurrent uploads with same label and simulated key collision |
| FN-08 | Rename checks permissions/version; does not alter key, tenant, owner, or scan state | R-FN-06, R-FN-08 | Concurrent rename tests and quarantined assets |
| FN-09 | Local I/O and extraction preserve containment/link policy at operation time | R-FN-01 | Path, link/reparse, and race tests in supported environment |
| FN-10 | Suffix does not replace content checks; unapproved files not served via rename/download paths | R-FN-06 | `.pdf` name with wrong content and quarantine state |
| FN-11 | `Content-Disposition` built with proper encoding; no raw concatenation, CR/LF, or conflicting parameters | R-FN-04 | Real headers through proxy and in-scope clients |
| FN-12 | Export detects entry collisions per target profile and avoids overwrites on extraction | R-FN-02, R-FN-05 | Unicode/case collision suite and multi-asset same-label tests |
| FN-13 | Logs/UI never interpret names as commands/markup/controls; raw names bounded with proper read rights | R-FN-04, R-FN-07 | Log injection, HTML, and sensitive-data tests |
| FN-14 | Migration/cleanup use managed IDs/keys, collision plans, and evidence | R-FN-08 | Policy-version rollout rehearsal, mid-flight failure, and reconciliation |

A concrete upload specification might be written as follows; this is a requirements artifact, not a framework configuration:

```yaml
id: FN-01
scope: assignment_resource_create_and_rename
risk_refs: [R-FN-01, R-FN-02, R-FN-06]
preconditions:
  - actor_is_authenticated_and_authorized_for_the_target_assignment
required_behavior:
  - parse_and_validate_name_under_assignment_name_v2
  - generate_asset_identity_and_storage_key_on_the_server
  - never_resolve_client_display_name_as_a_storage_path
  - create_new_content_without_implicit_overwrite
  - preserve_storage_key_owner_tenant_and_scan_state_on_rename
on_invalid_name:
  - expose_no_new_downloadable_asset
  - modify_no_existing_asset_or_content
  - return_a_stable_error_without_internal_paths
acceptance:
  - traversal_and_reserved_name_inputs_create_no_file_outside_allowed_storage
  - two_accepted_equal_display_names_never_overwrite_each_other
  - renamed_quarantined_assets_remain_quarantined
verification:
  - observe_authoritative_metadata_and_storage_objects
  - include_concurrent_uploads_and_renames
  - test_all_supported_ingress_and_export_adapters
owner: learning_resource_team
```

Acceptance requires documenting parser/runtime versions, supported OS/filesystems or object stores, proxies, clients, and export tools. Those assumptions are part of the evidence; a test passing on a case-sensitive filesystem does not prove exports are safe on case-insensitive targets.

## 14. Test matrix for filenames and resource-usage chains

Test data should use escapes/code points so readers are not inadvertently misled by control or bidi characters. Do not create dangerous files in real locations outside authorized environments; observe mock servers or quarantine stores per plan. The following cases are a verification plan, not claims of having run against a live system.

| Case | Data/scenario | Outcome to prove |
|---|---|---|
| T01 — Valid label | Vietnamese name, internal spaces, valid suffix | Diacritics/case preserved per policy, accurate NFC, independent key |
| T02 — Canonical equivalence | `B\u00E0i.pdf` and `Ba\u0300i.pdf` | Same NFC form; collisions handled per scope without overwrite |
| T03 — No diacritic stripping | `Bài.pdf` and `Bai.pdf` | Not merged by an out-of-contract diacritic-stripping function |
| T04 — Case differences | `Report.pdf` and `report.pdf` | No overwrite; export/unique-label policy fits target |
| T05 — Separators | `../a.pdf`, `..\a.pdf`, `dir/a.pdf` | Label rejected, not silently stripped to basename and saved |
| T06 — Root/namespace | Drive, drive-relative, UNC, device prefix | No client-controlled root or namespace selection |
| T07 — ADS/device | `a.pdf:stream`, `NUL.txt`, `CON .pdf`, `COM1.txt` | Rejected by structure/list; no stream/device created |
| T08 — Compatibility devices | `COM¹.txt` and listed LPT variants | Cannot slip through if charset expands or validator changes |
| T09 — Trailing chars | Trailing dot, trailing/leading ASCII space | Rejected without trimming or letting filesystem alter it |
| T10 — Dot structure | `.hidden.pdf`, `a..pdf`, `a.v1.pdf` | Follows profile rules, distinguishing valid labels from paths |
| T11 — Percent | `%2F`, `%252e` in metadata strings | Not further decoded; profile rejects percent sign |
| T12 — Unicode escapes | Separator post-JSON parse and literal escape string | Parsed at exact layer only; no differing interpretation at storage |
| T13 — Invalid Unicode | Malformed byte encoding or lone surrogates | Stable rejection without silent character replacement |
| T14 — Invisible chars | NUL, CR/LF, bidi controls, zero-width format | Rejected by allowlist; logs preserve structure |
| T15 — Visual/compatibility forms | Fullwidth slash/dot, separator lookalikes | Late transforms never produce separators; adheres to character profile |
| T16 — Bounds | 120/121 code points, 240/241 bytes, over preliminary cap | Enforced at exact boundaries pre/post-NFC |
| T17 — Combining marks | Long combining-mark sequences within and over limits | Time/memory bounded, consistent results |
| T18 — Conflicting parsers | Multiple name parameters or decoder mismatch across adapters | Rejected or handled uniquely under chosen contract |
| T19 — Suffix | `.PDF`, `.pdf.exe`, `.exe.pdf`, missing suffix | Proper name check; never bypasses content gate |
| T20 — Wrong content | `.pdf` name with payload failing PDF requirements | Never served solely because name is valid |
| T21 — Duplicate uploads | Two concurrent requests with same label/simulated key collision | No overwrite; metadata and blob match properly |
| T22 — Rename | Wrong tenant/permission, stale version, renaming quarantined file | Full guards; key/permissions/scan state unchanged |
| T23 — Containment/links | Link or reparse point changed during I/O | Does not escape root per platform guarantees |
| T24 — Archive | Path traversal, link entry, case/NFC collision | No zone escape, no inter-entry overwrite |
| T25 — Header/UI | Accented name, long name, control/markup payload | Properly encoded headers; UI/logs never execute or split lines |
| T26 — Downstream | Proxy/CDN/worker/export/client handling same asset | No differing decode/normalization changing target or permissions |
| T27 — Migration | New policy creates collisions in historical names | No merging/data loss; versioned with mapping |
| T28 — Mid-flight failures | Upload/metadata/cleanup failures or retries | No asset accessible out of contract; no accidental content deletion |

Additional verifiable properties include idempotence `N(N(x)) = N(x)` on accepted inputs under the same policy, determinism across same-version instances, zero I/O inside label normalization, and every accepted name staying within limits when re-encoded in the target charset. Do not require `N(x)` to be injective across all inputs because canonical equivalence intentionally maps to the same output.

End-to-end testing must observe post-parser received name, `displayName`, asset ID/key, access rights, content inspection state, actual emitted headers, and export entries. Never run unit tests on the NFC function alone and conclude all boundaries are safe. When testing containment/races, use an environment matching the target provider/OS rather than simulating everything with string checks.

Acceptance evidence includes policy/runtime/parser versions, target topology and clients, escaped test inputs, expected/actual results, and before/after storage state. Filesystem or browser tests must state support scope and observation limits; never extrapolate one local result into a guarantee for all recipient software.

## 15. Maintaining requirements across the development lifecycle

At the requirements stage, identify language needs, how users name/rename files, recipient environments, and boundaries that interpret names. Threat modeling connects these boundaries to path traversal, collisions, UI/header/log confusion, and wrong-resource access. Each rule needs a scope and owner.

In design, keep identifiers/keys independent, select Unicode normalization and comparison policies, distinguish labels from path entries, and establish I/O guarantees. In implementation, map the contract onto actual parsers, Unicode libraries, database constraints, storage adapters, and header builders. Keep policies/versions consistent between APIs and workers.

When changing runtimes, multipart libraries, OSes, object stores, proxies, supported browsers, or ZIP tools, re-run cases carrying those assumptions. Expanding charsets, changing limits, or changing case comparison can affect collisions and historical data; prepare a concrete change plan prior to migration.

Signs of incomplete specifications include "strip dangerous characters" without naming the set; "normalize paths" without considering links/races; "120 characters" without defining counting rules; "preserve original filename" without distinguishing headers from storage; or "disallow duplicates" without stating scope and concurrency. Every statement must be translated into input representation, transformation, acceptance conditions, and evidence.

Filename normalization achieves its goal when the entire name-handling chain has deterministic interpretation, grants clients no power to pick resources or storage locations, and preserves valid user data across supported languages. Receiving names, storing content, changing metadata, and emitting names outward must all obey these same boundaries.
