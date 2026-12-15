# Display name

## 1. What problem does display name solve in IAM?

**Display name** is the text label an application uses to introduce a subject to other people: a comment author, a student in a class, an invitation sender, or an administrator performing an operation.

For example, an account on a learning platform has a profile:

```json
{
  "subjectId": "71e8c059-69cd-4b52-a185-efcb08693ed0",
  "displayName": "Nguyễn Minh An"
}
```

The user can change the name to "Minh An" to fit how they are addressed in class. The account keeps the same identifier key; submissions, tenant permissions, and activity history continue referencing the original subject.

Display names make interfaces easier for humans to read, but they do not by themselves prove who is performing an action. Two accounts can have the same name, one account can change its name, and a name that looks like an administrator's name can still be self-chosen by a user.

In an IAM platform, two relationships must be managed simultaneously:

- **Data relationship:** the display name belongs to the profile of a subject that already has a stable identifier.
- **Trust relationship:** who may set the name, which source may update it, and how much trust the UI should convey.

After this lesson, learners should know how to design the display name attribute, handle multilingual names, restrict edit permissions, synchronize data from an IdP, and render names without turning them into identifiers or authorization evidence.

## 2. Distinguishing display name from other attributes

| Attribute | Purpose | Suitable as a subject key? |
| --- | --- | --- |
| Subject identifier | Stably reference an account within a defined scope | Yes, per issuance contract |
| Display name | Name the subject in the UI | No |
| Username or handle | Log in or mention by product rules | Not by default; may change or be reassigned |
| Email | Contact or look up account in a login flow | Not by default |
| Legal name | Name used for a business process with specific verification needs | Does not replace account key |
| Given name, family name | Name components if the business truly needs them | No |
| Role or verified badge | Represent permissions or a scoped verification result | Must be managed by an authoritative system |

Display name is not necessarily a legal name. A learning forum may allow nicknames; an enterprise system may pull names from a directory. Product rules should be stated explicitly instead of calling every entered name a "verified name."

If a name is needed for printing certificates, the application should have a separate field or workflow. Changing one's display name in comments should not automatically alter names on issued certificates.

In SCIM, `displayName` is the label used to display a user; the schema does not require uniqueness. It is distinct from the components of the `name` attribute and distinct from `nickName`. [RFC 7643, §4.1.1 and §8.1](https://www.rfc-editor.org/rfc/rfc7643.html#section-4.1.1).

These are SCIM semantics, not a requirement that every database use the same column naming. When integrating systems, attributes must be mapped according to each source's contract.

## 3. Things you must never base on display name

### 3.1. Do not use as a unique account lookup key

The following design is insufficient to identify a subject:

```sql
SELECT subject_id
FROM subject_profile
WHERE display_name = :name;
```

The query can return multiple rows. Even if only one row exists today, someone else can choose the same name or the original user can rename themselves later.

In a screen that searches for people to add to a class, the name only helps find a **list of candidates**. When the operator selects a row, the request must send that exact row's subject identifier; the server then checks permission to send the invitation or modify membership.

### 3.2. Do not use to make authorization decisions

The following rules are all flawed in terms of trust model:

```text
displayName == "Admin"       -> allow administration
displayName contains "Teacher" -> allow grading
displayName ends with "@X"   -> treat as employee of organization X
```

Roles and organizational relationships must come from authoritative authorization data. A user editing their own name must never alter any role or membership.

If an ABAC policy uses a profile attribute, it must specify who controls that attribute and why it can be trusted. A self-declared display name is generally unsuitable as evidence for valuable permissions.

### 3.3. Do not use for account linking

Two IdPs both returning "Nguyễn An" does not mean it is the same person. Similar names, accent-stripped names, or matching avatars are not enough either.

Linking must be based on verified identities and a workflow confirming account control. Display name only assists presentation during the confirmation step; it does not replace evidence.

## 4. Designing name fields for multilingual users

Personal names do not always follow a "first name + last name" template. Component order, word count, spacing, and scripts vary by cultural context. Do not force splitting names into two parts just to display a label. [W3C — Personal names around the world](https://www.w3.org/International/questions/qa-personal-names).

For an international learning community, you can use a single "Display name" field and explain:

```text
This name appears in classrooms and comments.
You may use the name you are commonly called.
Display name is not used to log in.
```

Some illustrative data to consider in the design:

```text
Nguyễn Thị Minh Anh
O'Connor
Anne-Marie
李明
محمد
Sukarno
```

This list only illustrates diversity, not a complete sample set to build a "valid name" regex.

Automatic operations that easily cause errors:

- Forcing every name to have a space to infer a family and given name.
- Allowing only `A-Z`, dropping accented names or other scripts.
- Capitalizing the first letter of every word using a fixed rule.
- Stripping apostrophes or hyphens because they are treated as dangerous characters.
- Reversing name parts automatically based on UI language.
- Forcing users to enter a dummy family name to pass validation.

If the business requires structured names, collect that structure for the right purpose while still keeping clear name-formatting rules. Do not try to reconstruct all name components from a display name string by splitting on spaces.

For workloads, a display name might describe a service like "Grade Sync Service." Subject kind must be a separate structured field; do not infer whether a subject is a human or a service account from how the name is written.

## 5. Unicode: display, normalization, and length

### 5.1. Visually identical strings can have different representations

An accented character can be encoded as a precomposed character or as a base letter plus combining mark. NFC is a canonical equivalence normalization form; it is not a spoofing detector and does not erase differences between all visually similar strings. [Unicode UAX #15](https://unicode.org/reports/tr15/).

Design example:

```text
José
Jose + U+0301
```

An application may choose to store display names in NFC to reduce representation differences. This is a text-storage choice; it does not make names unique.

Do not replace NFC with a pipeline that "strips accents, lowercases, and removes punctuation" to store the official name. Those steps may serve a separate search index, but they destroy the spelling the user wants displayed.

### 5.2. "100 characters" must be defined

When setting limits, distinguish:

| Unit | Implementation meaning |
| --- | --- |
| UTF-8 byte | Encoded size for transmission or storage |
| UTF-16 code unit | Unit counted by Java's `String.length()` |
| Unicode code point | Unicode value; one code point may require two code units |
| Grapheme cluster | Group that a user typically perceives as one visible character |

Java example:

```java
String label = "An 😀";
int codeUnits = label.length();  // 5
int codePoints = label.codePointCount(0, label.length()); // 4
```

A name with combining marks or compound emojis can also have a different grapheme cluster count than code point count. Do not claim "100 user-visible characters" if the implementation only checks `length()`.

This lesson's example contract chooses a maximum of 100 code points after normalization and 400 UTF-8 bytes. This is an illustrative product limit, not a limit mandated by IAM or Unicode. The UI must communicate accurately and the backend is the authoritative enforcement point.

### 5.3. Do not truncate strings arbitrarily

Truncating by byte count can corrupt UTF-8 data; truncating between two code units can split a surrogate pair. Truncating by code points can still split a grapheme cluster.

If a name exceeds storage limits, return a clear error rather than silently truncating and saving a different name. If only truncating visually in the UI, keep the original data intact and provide a way to read the full name where appropriate.

## 6. Handling control characters and bidirectional text

User names are untrusted data even when they come from an authenticated IdP. Verifying the token source does not automatically make every profile attribute safe for every display context.

A name with a newline can make a table listing or line-based log look like it has an extra record. Direction-control characters can make adjacent content hard to read accurately. W3C describes the differences between bidi control characters and the need to isolate content when mixing text directions. [W3C — How to use Unicode controls for bidi text](https://www.w3.org/International/questions/qa-bidi-unicode-controls).

In the illustrative product, display name is a single line. Input policy rejects control characters, line separators, and user-inserted bidi controls. The UI is responsible for presenting text direction using fixed markup.

This **does not mean banning Arabic or Hebrew**. Natural content in right-to-left scripts remains accepted. Banning certain control characters and banning an entire script are two different things.

UI example:

```html
<span class="member-label">
  <bdi dir="auto" id="member-name"></bdi>
</span>
```

`bdi` helps isolate the directionality of the name from surrounding content. The name value must be assigned as text; do not insert user strings as HTML. [W3C — Inline markup and bidirectional text in HTML](https://www.w3.org/International/articles/inline-bidi-markup/).

Do not strip all characters with Unicode category `FORMAT` using a simple rule without considering language. Some characters like zero width joiner or non-joiner are meaningful in script rendering. Policies need clear scope and testing across supported languages.

## 7. Safe name rendering in the UI

### 7.1. Keep names in text context

Example user input:

```text
<img src=x onerror=alert(1)>
```

It can pass a length check and contain no control characters. That does not mean it can be inserted straight into HTML.

With a standard text element:

```javascript
const nameNode = document.getElementById("member-name");
nameNode.textContent = profile.displayName;
```

`textContent` on an appropriate element keeps the value as text rather than interpreting it as markup. If using templates, preserve the framework's context-aware escaping mechanism. [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html).

Do not use:

```javascript
// Wrong: the name string is interpreted as HTML.
nameNode.innerHTML = profile.displayName;
```

Name validation and output handling solve different problems. An input filter does not replace using the right rendering API.

Do not HTML-encode and store names like `O&#39;Connor` in the primary profile field. Store Unicode text and encode when placing it into a context that requires encoding; otherwise, other clients may display literal entities or double-encode.

### 7.2. Badges must be separated from names

A self-declared name "Admin ✓" or "Platform Support" is not a verified role. The UI should clearly separate them:

```text
[avatar] Minh An         [Instructor of this class]
         self-declared   system-generated badge
```

Badges may only be displayed from authoritative data with a specific scope. "Instructor of class A" does not mean "platform-wide administrator."

If a product restricts names that impersonate support staff, that is an anti-abuse policy. Authorization mechanisms must remain independent of whether a name is approved.

### 7.3. Distinguishing users with the same name without leaking data

Two students both named "Minh An" are still two valid accounts. The UI can add an organization label, class label, or reference ID appropriate for the viewer.

Do not automatically expose emails, phone numbers, or HR employee IDs to the entire class just to disambiguate names. Secondary info must go through profile-viewing permission rules.

In sensitive actions like granting admin rights, the confirmation screen needs sufficient context for the operator to pick the right account. The server still acts on the selected row's subject identifier.

## 8. Who may edit the name and which source is authoritative?

An application may receive names from users, enterprise directories, provisioning, or support workflows. If multiple sources write to the same column without precedence rules, the name will overwrite back and forth.

Three common design choices:

| Model | Source deciding the UI name | What needs clarification |
| --- | --- | --- |
| User-managed | Value set by user | Does the IdP only populate initially, or may it overwrite? |
| Directory-managed | Authoritative organizational source | Can users request corrections or use a preferred name? |
| Split by purpose | Directory name and common name are separate fields | Which field does the UI choose in each context? |

Example of a split model:

```json
{
  "subjectId": "71e8c059-69cd-4b52-a185-efcb08693ed0",
  "directoryDisplayName": "Nguyễn Minh An",
  "preferredDisplayName": "Minh An",
  "effectiveDisplayName": "Minh An"
}
```

This is an illustrative application schema, not a mandatory OIDC or SCIM schema.

`effectiveDisplayName` can be derived data per product rules. Do not let clients submit it as a way to override all sources.

If a tenant has a custom name for the same subject, a per-tenant profile model or scoped override is needed. A name change in tenant A should not unexpectedly alter how someone is addressed in tenant B if the product promised two independent profiles.

When receiving attributes from an IdP, update only after authenticating and identifying the right subject. A name taken from a token may only be used within the chosen profile-update policy; do not use it to locate the account to attach the token to.

## 9. Data model and controlled name updates

The PostgreSQL example below uses one global display name per account. If a product has tenant-specific names, expand keys and update scope; do not use this schema and then treat a global change as a single-tenant change.

```sql
CREATE TABLE iam_subject (
    subject_id UUID PRIMARY KEY,
    lifecycle_state TEXT NOT NULL
        CHECK (lifecycle_state IN ('ACTIVE', 'DISABLED', 'DELETED'))
);

CREATE TABLE subject_profile (
    subject_id UUID PRIMARY KEY
        REFERENCES iam_subject(subject_id),
    display_name TEXT,
    display_name_source TEXT NOT NULL
        CHECK (display_name_source IN ('USER', 'DIRECTORY', 'SYSTEM')),
    profile_version BIGINT NOT NULL DEFAULT 0
        CHECK (profile_version >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (
        display_name IS NULL
        OR (
            char_length(display_name) BETWEEN 1 AND 100
            AND octet_length(display_name) <= 400
        )
    )
);
```

`display_name` has no `UNIQUE` constraint because two people can share a name. `NULL` represents a profile without a name yet or a name cleared per product workflow; it does not mean a whitespace-only string may be stored.

The SQL constraint enforces part of the size limits. It does not yet enforce NFC, control-character rules, or who is allowed to edit. The backend must apply the corresponding policy across every write path: self-service, admin, and provisioning.

A self-service rename request might be:

```http
PATCH /me/profile
Content-Type: application/json

{
  "displayName": "Minh An",
  "expectedVersion": 7
}
```

The server obtains the actor from the security context, confirms the account is permitted to edit this field itself, and checks the current source. Do not accept `role`, `subjectId`, or `displayNameSource` from the body and mass-bind them onto the entity.

After validation, the update statement for the self-service branch can be:

```sql
UPDATE subject_profile p
SET display_name = :validated_display_name,
    display_name_source = 'USER',
    profile_version = p.profile_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE p.subject_id = :actor_subject_id
  AND p.profile_version = :expected_version
  AND EXISTS (
      SELECT 1
      FROM iam_subject s
      WHERE s.subject_id = p.subject_id
        AND s.lifecycle_state = 'ACTIVE'
  )
RETURNING p.subject_id,
          p.display_name,
          p.profile_version,
          p.updated_at;
```

Placeholders are bound using the data-access library's parameterization mechanism. Checking edit permission and source policy must be a consistent part of the transaction or equivalent concurrency control; do not rely on a stale permission read.

If no row is returned, the version may have changed, the profile may not exist, or the account may no longer be active. The application handles it per defined state, does not report success, and does not drop the version check to retry an overwrite.

Renaming does not update `subject_id`, transfer resource ownership, or add memberships. If an admin operation edits someone else's name, it requires separate permission over the target account and explicit logging of the acting actor.

## 10. Java illustration of display name policy

The following program targets Java 17 or later and uses only the standard library. It illustrates validation for a specific product:

- Limit raw input size before normalization.
- Store in NFC and strip leading/trailing whitespace with `String.strip()`.
- Maximum of 100 code points and 400 UTF-8 bytes after normalization.
- Reject control characters, line/paragraph separators, lone surrogates, and a set of bidi controls.
- Require at least one letter or digit; this is a decision of the example, not a universal definition of personal names.
- Preserve subject when renaming.

```java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.UUID;

public class DisplayNameDemo {

    private static final int MAX_RAW_CODE_UNITS = 1000;
    private static final int MAX_CODE_POINTS = 100;
    private static final int MAX_UTF8_BYTES = 400;

    record Profile(UUID subjectId, String displayName, long version) {
    }

    static String requireDisplayName(String raw) {
        if (raw == null || raw.length() > MAX_RAW_CODE_UNITS) {
            throw new IllegalArgumentException("Invalid input size");
        }

        String normalized = Normalizer.normalize(
                raw, Normalizer.Form.NFC);

        normalized.codePoints().forEach(cp -> {
            int type = Character.getType(cp);
            boolean forbidden =
                    type == Character.CONTROL
                    || type == Character.LINE_SEPARATOR
                    || type == Character.PARAGRAPH_SEPARATOR
                    || type == Character.SURROGATE
                    || isBidiControl(cp);

            if (forbidden) {
                throw new IllegalArgumentException(
                        "Control or malformed character");
            }
        });

        String name = normalized.strip();
        int codePoints = name.codePointCount(0, name.length());
        int utf8Bytes = name.getBytes(StandardCharsets.UTF_8).length;

        if (codePoints < 1
                || codePoints > MAX_CODE_POINTS
                || utf8Bytes > MAX_UTF8_BYTES) {
            throw new IllegalArgumentException("Display name is too long or empty");
        }

        boolean hasLetterOrDigit =
                name.codePoints().anyMatch(Character::isLetterOrDigit);

        if (!hasLetterOrDigit) {
            throw new IllegalArgumentException(
                    "Display name needs a letter or digit");
        }

        return name;
    }

    private static boolean isBidiControl(int cp) {
        return cp == 0x061C
                || cp == 0x200E
                || cp == 0x200F
                || (cp >= 0x202A && cp <= 0x202E)
                || (cp >= 0x2066 && cp <= 0x2069);
    }

    static Profile rename(Profile current, String requestedName) {
        String name = requireDisplayName(requestedName);
        return new Profile(
                current.subjectId(),
                name,
                Math.addExact(current.version(), 1L));
    }

    public static void main(String[] args) {
        UUID anId = UUID.fromString(
                "71e8c059-69cd-4b52-a185-efcb08693ed0");
        UUID anotherId = UUID.fromString(
                "c6edcf59-b76e-4dcc-9e6b-b938056bf211");

        Profile before = new Profile(anId, "Nguyễn Minh An", 7L);
        Profile after = rename(before, "  Minh An  ");
        Profile another = new Profile(anotherId, "Minh An", 0L);

        System.out.println("Subject unchanged: "
                + before.subjectId().equals(after.subjectId()));
        System.out.println("Display name: " + after.displayName());
        System.out.println("Version: " + after.version());
        System.out.println("Duplicate name allowed: "
                + after.displayName().equals(another.displayName()));
        System.out.println("NFC example: "
                + requireDisplayName("Jose\u0301"));

        try {
            requireDisplayName("An\nAdmin");
        } catch (IllegalArgumentException expected) {
            System.out.println("Newline rejected");
        }

        String htmlLikeName = "<img src=x onerror=alert(1)>";
        System.out.println("HTML-like text remains text data: "
                + requireDisplayName(htmlLikeName).equals(htmlLikeName));
    }
}
```

Expected output:

```text
Subject unchanged: true
Display name: Minh An
Version: 8
Duplicate name allowed: true
NFC example: José
Newline rejected
HTML-like text remains text data: true
```

`Normalizer.normalize` provides Unicode normalization forms in Java; the example chooses `NFC`. [Java SE 17 — Normalizer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/Normalizer.html).

`String.length()` counts UTF-16 code units; `codePointCount` is used for the example's code point limit. `strip()` relies on Java's whitespace classification, which does not mean stripping every invisible character or every kind of Unicode space. [Java SE 17 — String](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html).

There are three limitations to note when reading the program:

First, it neither authenticates nor authorizes the caller. The `rename` method only illustrates transforming the profile after the application has checked permissions. Do not treat the method accepting a `Profile` as evidence that the caller owns that account.

Second, incrementing `version` in memory does not stop two real requests from overwriting each other. An `expectedVersion` check in storage like the SQL example or equivalent concurrency control is required.

Third, HTML-like strings are still accepted as text. This is intentional to show that name-policy validation is not an HTML sanitizer. Results must be rendered in the right context; if a product wants to disallow markup in names for UX reasons, it can add a separate rule while keeping output protection intact.

The letter-or-digit policy also does not detect every confusing name, every string with misplaced combining marks, or every Unicode spoofing case. It is an example with specific limits, not a personal-name verifier.

## 11. End-to-end renaming workflow

An update flow can be structured as follows:

```mermaid
sequenceDiagram
    participant U as User
    participant API as Profile API
    participant A as Update policy
    participant DB as Database
    participant UI as UI

    U->>API: New name and expectedVersion
    API->>A: Authenticated actor, target account, name source
    A-->>API: Allow editing display name
    API->>API: Normalize and validate
    API->>DB: UPDATE with subject_id and version
    DB-->>API: Updated profile or no matching row
    API-->>UI: Result with new version
    UI->>UI: Render name as text
```

The diagram shows the permitted branch. If policy rejects or validation fails, no update is performed.

Renaming usually does not require issuing a new account or changing the login session. However, if the session or token holds a copy of the old name, the UI may continue seeing the old value until data refreshes. There should be a clear profile source for display, avoiding each screen picking a different copy.

Reissuing all tokens is not strictly necessary just to fix a display label. If an application chooses to sync tokens or sessions, it must explain the propagation delay and not confuse updating a label with granting or revoking permissions.

When anti-abuse limits on frequent renaming are needed, rate limits or change history for dispute resolution can be added. This is a product policy and should be kept separate from subject immutability so users are not forced to create a new account just to fix a typo.

## 12. Syncing names from SSO or provisioning

### 12.1. Do not overwrite arbitrarily on every login

Suppose a user sets their common name to "Minh An," while the directory still sends "Nguyễn Minh An." If every SSO login overwrites the display name, the user's edit disappears.

A clear rule should be chosen, such as:

```text
User-managed name:
  IdP only suggests when the profile has no name yet.
  Once the user sets a name, login does not overwrite it.

Directory-managed name:
  The directory source is authoritative for updates.
  The UI explains why it cannot be edited directly.

Split model:
  Directory updates directoryDisplayName.
  User updates preferredDisplayName.
  UI computes effectiveDisplayName by context.
```

These three models are alternatives, not three steps to run simultaneously.

### 12.2. Distinguish missing attribute, null, and delete request

A message without a name could mean the source does not issue that attribute, the scope does not permit reading it, or the data is missing. Do not turn absence by default into a command to delete the existing name.

Conversely, an attribute removal explicitly defined by a protocol or provisioning contract may need to be applied. Parsers and adapters must preserve the difference between "do not update this field," "set a new value," and "clear the value."

Do not collapse all cases into one statement:

```text
profile.displayName = incoming.displayName or ""
```

Updates must establish which source has authority over which field, whether the value is normalized, and whether there is a conflict with the current version.

### 12.3. Organizational names still need safe rendering

Directories can contain typos or data from upstream sources. An organizationally managed attribute is not exempt from length rules, text-only rendering, view-permission checks, or logging restrictions.

If source data does not satisfy the target policy, log an integration error and choose a controlled handling path: keep the current valid name, use a fallback label, or request a fix at the source. Do not silently fall back to trusting another name key for account linking.

## 13. Searching, sorting, and selecting users

Display name is very useful for search, but search results are a candidate set.

An illustrative API:

```json
{
  "items": [
    {
      "subjectId": "71e8c059-69cd-4b52-a185-efcb08693ed0",
      "displayName": "Minh An",
      "contextLabel": "Basic Java Class"
    },
    {
      "subjectId": "c6edcf59-b76e-4dcc-9e6b-b938056bf211",
      "displayName": "Minh An",
      "contextLabel": "Application Security Class"
    }
  ]
}
```

`contextLabel` is information the caller is authorized to view in this example. It is not data that gets returned simply because it exists in the database.

When selecting a person to assign a task or grant permissions, the client submits the `subjectId` of the selected result. The server re-checks the account, tenant, relationship, and current permissions at execution time.

An accent-folded or locale-aware search index can be built if appropriate for target users. That index is derived search data; do not overwrite the original name and do not use it as a uniqueness constraint.

Sorting must also be defined per product requirements. Default string comparison order is not automatically the name order expected by users in every language.

If multiple rows share the same name, a stable secondary key is needed for consistent pagination, such as the subject identifier within the query scope. Display names can change between reads, so a system needing strict pagination also needs an appropriate snapshot or cursor mechanism.

Do not expose a directory that enables user enumeration just because the name field is not a credential. Search permissions and result scoping are part of IAM design.

## 14. Auditing: current name vs. name at event time

If history only stores the string "Minh An deleted the post," a user renaming themselves to "System" can make the past story confusing or easy to abuse.

Event records should use the subject identifier as the primary reference:

```json
{
  "eventType": "PROFILE_DISPLAY_NAME_UPDATED",
  "actorSubjectId": "71e8c059-69cd-4b52-a185-efcb08693ed0",
  "targetSubjectId": "71e8c059-69cd-4b52-a185-efcb08693ed0",
  "profileVersion": 8,
  "source": "USER",
  "occurredAt": "2026-11-26T04:00:00Z"
}
```

This is an illustrative event, not real operational data.

In support operations, `actorSubjectId` and `targetSubjectId` can differ. Storing them separately shows who changed whose name.

There are two ways to display names in history, which should be chosen deliberately:

| Display approach | Advantage | Consideration |
| --- | --- | --- |
| Look up current name by subject | Viewer recognizes current profile | Old labels can vanish from the event narrative |
| Also store a name snapshot when the event occurs | Preserves context at that point in time | Must protect and manage old name data |

A snapshot does not replace the subject identifier. If storing old names, there must be a business reason, reader scope, and appropriate retention period. Do not automatically expose all previous names on a user's profile.

For text logs, use structured logging and handle control characters properly. Do not concatenate name strings onto a single line and assume validation on a single endpoint protects all data sources.

## 15. Privacy, fallback labels, and usability

A display name may be less sensitive than authentication data, but it is still personal data or may reveal organizational relationships. It must be defined where the name is visible: in a class, within a tenant, in search results, or on a public page.

The same default should not be used for every screen:

```text
Classroom:
  name shown per member-viewing permissions.

Public page:
  public name allowed by user or policy.

Support console:
  name and extra context for authorized staff.

Deleted account:
  fallback label per retention and UI policy.
```

If a name is missing, a label like "User" may be appropriate in non-sensitive contexts. Administrative screens may need a reference ID to aid disambiguation, but authorization decisions should not be allowed based solely on a generic fallback label.

Never automatically extract the local part before `@` of an email as a public name. It may contain a real name, employee ID, or information the user did not intend to publish.

When truncating long names on screen, provide access to the full content suitable for keyboards and assistive technologies; do not rely solely on a hover tooltip. Avatars or initials help recognition; they are not proof of identity.

Do not infer titles, gender, nationality, or organizational authority from a display name if a feature needs authoritative data for those purposes.

## 16. Practice scenarios

### Scenario A: two people with the same name

Two accounts S1 and S2 both have the display name "Lê Minh." An admin wants to grant grading permission to S2.

**Handling:** search returns both candidates with authorized context. The permission-granting action uses S2's subject identifier and checks permissions within the class or tenant. Do not force a rename or append a suffix to the subject key to create artificial uniqueness.

### Scenario B: name imitating an administrator

A student changes their name to "Admin Board ✓."

**Handling:** the name does not generate any role. The UI only renders official badges from verified data, applying anti-impersonation policies if the product has them. Approvers of sensitive requests must see enough context to avoid misidentification.

### Scenario C: user edits name, then SSO reverts it

After changing to "Minh An," the next login turns the name back into "Nguyễn Minh An."

**Handling:** define the update-authority model. If user-managed, login does not overwrite the current choice. If directory-managed, the UI must explain the source and correction workflow. Do not add request-order overwrite logic.

### Scenario D: string with combining marks

Two inputs represent the same name using precomposed and combining-mark forms.

**Handling:** apply the chosen normalization policy consistently, then check limits in the documented unit. Matching normalized names is not a reason to merge accounts.

### Scenario E: name containing HTML-like string

An integration source sends a string containing `<` and `>`.

**Handling:** the data remains untrusted text. Use context-appropriate APIs or templates. Product policy may reject such names for UX reasons, but rejection does not replace output-protection requirements.

### Scenario F: two windows editing the profile simultaneously

Two windows both read version 7, then submit two different names.

**Handling:** the first update succeeds and creates version 8. The request still using version 7 must not silently overwrite. The application reports a conflict or reloads the latest profile for the user to handle.

### Scenario G: user renames after a past action

A history viewer needs to determine who performed an action last month.

**Handling:** trace by subject identifier, not by searching current names. If history displays a name snapshot, explain that it was the name at event time and enforce viewing permissions on historical names.

### Scenario H: name outside familiar languages

A user has a name with no spaces or written in a right-to-left script.

**Handling:** do not automatically conclude the name is invalid. Keep an appropriate input model, handle display directionality, and enforce published technical policies rather than imposing one language's name structure.

## 17. Questions to answer during implementation

Before introducing display name into a feature, determine: in what context is the name used, who can view it, who can edit it, which source has overwrite authority, what unit measures limits, and where normalization happens.

Then check the feature's relationships: does renaming keep the subject unchanged; does selecting someone with a duplicate name send the right ID; are badges separated from self-declared content; is data rendered as text; does synchronization handle missing fields and conflicts; and is history still traceable after a rename?

A clear IAM design keeps display name in its proper role: helping humans recognize and communicate, while stable identity, authentication evidence, and authorization decisions are managed by separate authoritative mechanisms.
