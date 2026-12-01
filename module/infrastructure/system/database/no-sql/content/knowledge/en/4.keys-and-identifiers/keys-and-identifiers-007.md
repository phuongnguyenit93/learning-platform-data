# Key String Normalization, Unicode, Case Folding, and Delimiters

## 1. Why is key normalization a correctness requirement?

In NoSQL databases, keys are frequently the primary access path to data: the application writes a record under a key and later looks it up using that exact key. Key–value stores may treat keys as direct identifiers; document databases rely on document IDs; distributed engines may use partition keys and sort/clustering keys to route and organize data.

Even a tiny discrepancy in a **key string** can cause reads to miss records, create logically duplicate records, or access the wrong data:

~~~text
user:alice
user:Alice
user:ALICE
~~~

These three strings are three distinct values at the character level. Whether they represent the same user identity depends on **business rules**, not developer preference. If accounts are identified case-insensitively, the application must produce a single consistent canonical representation. If product codes are case-sensitive, blindly lowercasing them can collapse two distinct codes together.

The issue becomes subtler with Unicode: two visually identical strings can contain completely different sequences of Unicode code points, while two characters that look identical can have different meanings and code points.

Example:

~~~text
Café     = "Caf" + U+00E9 (precomposed é)
Café     = "Cafe" + U+0301 (combining acute accent)
~~~

A human reader sees the same word "Café". Yet the first representation has a single code point for **é**, while the second uses **e** followed by a combining mark. If the application writes one form and queries with the other without a consistent normalization rule, key matching will fail.

**The goal of key normalization** is to define an intentional, stable transformation from an input value to the stored/queried identifier. The goal is not to force every visually similar string into the same key.

## 2. Separating four layers that often get mixed together

Before designing, distinguish:

| Layer | Question | Example |
| --- | --- | --- |
| Raw input | What did the user or external system send? | **Alice**, **Café**, order code **Ab-09** |
| Business-canonical value | Which variants are considered the same identity? | Are **Alice** and **alice** the same account? |
| Encoded component | How is it represented to assemble keys unambiguously? | Encode tenantId, userId, orderId separately |
| Final storage key | What does the database use to read, route, and sort? | **PK**, **SK**, document **_id**, Redis key |

A typical transformation pipeline:

~~~mermaid
flowchart LR
    A["Input value"] --> B["Validate business rules"]
    B --> C["Normalize each component"]
    C --> D["Encode each component"]
    D --> E["Assemble versioned key"]
    E --> F["Read/write using exact key"]
~~~

At each step, the application must know which fields may be transformed. **Display values** should be stored separately whenever you need to preserve how the user originally entered them. For instance, the account lookup key can be **alice**, while the display name remains **Alice**.

A suggested data model:

~~~json
{
  "userId": "u_8f12c9",
  "usernameOriginal": "Alice",
  "usernameCanonical": "alice",
  "displayName": "Alice Nguyễn"
}
~~~

**userId** is the stable internal ID; **usernameCanonical** serves lookup and duplicate-prevention rules. When a user changes their display name, you do not have to rewrite every storage key.

## 3. Unicode: characters, code points, and bytes are not the same

### 3.1. Three different ways to measure length

A Unicode string can be measured in:

- **Code points:** Unicode scalar/code point values such as U+0065 (**e**) or U+1F600 (emoji).
- **Code units:** encoding units in memory. Java `String` uses UTF-16, so a code point outside the Basic Multilingual Plane takes two code units.
- **Bytes:** encoded bytes, typically UTF-8 on the wire and in storage keys. One code point can take one to four UTF-8 bytes.

Java example:

~~~java
String s = "😀";

System.out.println(s.length());                         // 2 UTF-16 code units
System.out.println(s.codePointCount(0, s.length()));    // 1 code point
System.out.println(s.getBytes(
    java.nio.charset.StandardCharsets.UTF_8
).length);                                               // 4 UTF-8 bytes
~~~

Therefore, if a NoSQL engine specifies key size limits in **bytes**, never check **String.length()** and assume it suffices. Encode in the target charset and measure actual bytes, including delimiters, key namespaces, and prefixes.

### 3.2. NFC and NFD: two canonical forms

Unicode defines several normalization forms:

| Form | Idea | Illustration |
| --- | --- | --- |
| NFC | Canonical composition: composes canonically equivalent sequences where possible | **e + U+0301** becomes **é** |
| NFD | Canonical decomposition: decomposes into canonical constituent sequences | **é** becomes **e + U+0301** |
| NFKC | Compatibility composition: also collapses compatibility variants into a common form | Full-width Latin **Ａ** becomes **A** |
| NFKD | Compatibility decomposition | Decomposes compatibility variants further |

**NFC** is usually a solid choice for text keys when you want canonically equivalent Unicode representations treated as identical. **NFD** is also valid if applied consistently across the whole system, though it can yield longer code-point sequences. NFC and NFD must never be arbitrarily mixed across write and read paths.

**NFKC/NFKD** are more aggressive: they can erase distinctions that users or business rules treat as meaningful. For example, NFKC converts full-width digits/letters and certain presentation characters into plain equivalents. Do not use NFKC by default for arbitrary business codes, personal names, SKUs, or passwords.

Java 21 example:

~~~java
import java.text.Normalizer;

String composed = "Caf\u00e9";
String decomposed = "Cafe\u0301";

System.out.println(composed.equals(decomposed)); // false

String key1 = Normalizer.normalize(composed, Normalizer.Form.NFC);
String key2 = Normalizer.normalize(decomposed, Normalizer.Form.NFC);

System.out.println(key1.equals(key2));          // true
~~~

Unicode normalization is a rule-based transformation and **does not mean stripping Vietnamese diacritics**. For example, **ma**, **má**, **mà**, and **mã** are distinct words with different meanings; collapsing all of them into **ma** can break identifier uniqueness.

### 3.3. Unicode normalization does not prevent lookalike spoofing

Two characters can look nearly identical yet not be canonically equivalent. For example:

~~~text
a        (Latin: U+0061)
а        (Cyrillic: U+0430)
~~~

These are two different characters. NFC does not merge them. Likewise, invisible characters, bidirectional control characters, and letters from other scripts can create names nearly indistinguishable by eye.

If an identifier is used for login, authorization, or resource routing, enforce an **allowed character policy**, confusable checks, or appropriate warnings. You cannot rely solely on NFC or lowercasing to defeat Unicode spoofing.

For internal IDs that humans do not need to type, using auto-generated IDs from a restricted alphabet (UUID/ULID or random identifiers per system policy) is far simpler than using natural names as primary keys.

## 4. Letter casing and matching rules

### 4.1. Case-sensitive vs. case-insensitive is a business decision

Define rules **per field**:

| Field type | Viable policy | Rationale |
| --- | --- | --- |
| System-generated internal ID | Fixed format, syntax-checked | Avoids depending on user input variations |
| System-issued tenant ID | Single canonical form, typically ASCII | Serves as a stable routing key |
| Username if policy is case-insensitive | Unicode normalization + case policy | Prevents creating two accounts differing only by case |
| Externally issued product code | Preserve verbatim or follow supplier contract | **AB-01** may differ from **ab-01** |
| User display name | Preserve original | Displays as the user intended |
| Email | Product-specific policy | Local-part and domain do not necessarily follow the same rule; avoid blindly normalizing everything |
| Secrets, tokens, passwords | Follow exact authentication rules | Must never be arbitrarily lowercased or normalized |

**Do not call lowerCase() on every string before writing to NoSQL.** Doing so can alter business semantics or corrupt data uniqueness.

### 4.2. Locale pitfalls: the Turkish letter I

Casing is not always a simple ASCII mapping:

~~~text
I  (Latin capital I)
i  (Latin small i)
İ  (Latin capital I with dot)
ı  (Latin small dotless i)
~~~

Lowercasing results depend on language rules when using locale-specific casing. In Java, **explicitly specify the locale** or use standard Unicode case folding when the business requires locale-independent Unicode case-insensitive matching:

~~~java
import java.util.Locale;

String raw = "IDENTIFIER";

String stable = raw.toLowerCase(Locale.ROOT);
System.out.println(stable); // identifier
~~~

**Locale.ROOT** avoids depending on the host machine's default locale. However, Java's **toLowerCase(Locale.ROOT)** is not the **Unicode full case folding** algorithm. Certain string pairs are considered equivalent under Unicode case folding even when simple lowercasing yields different outputs.

For example, **Straße** and **STRASSE**: treating these two names as identical requires an explicit policy, typically relying on Unicode case folding rather than simple lowercasing. When full case-insensitivity is required, use a dedicated Unicode library with an explicit version and contract (such as ICU4J), or use database collations after verifying uniqueness behavior. Never assume every library and every database uses the exact same algorithm or Unicode version.

### 4.3. Order of operations must be consistent

An illustrative pipeline for a **username defined as case-insensitive under simple lowercasing rules**:

~~~text
receive username
    -> validate input value
    -> Unicode NFC
    -> lowercase with Locale.ROOT
    -> Unicode NFC again
    -> check post-normalization character/byte limits
    -> use as usernameCanonical
~~~

Running NFC again after lowercasing keeps the canonical form intact in case a case mapping introduces combining sequences.

No single pipeline order fits every system. Once an application commits to Unicode full case folding or a database-defined collation, account creation, lookup, updates, and duplicate checks must all follow **that exact contract**.

## 5. Whitespace and invisible characters

The strings below look similar yet are not equal:

~~~text
"alice"
" alice"
"alice "
"alice  "       (two spaces)
"alice<TAB>"
"alice<NBSP>"    (non-breaking space U+00A0)
~~~

Business rules must specify:

- Is leading/trailing whitespace allowed? If not, **reject** it or **silently trim** it?
- Is one space distinguished from two spaces?
- Are tabs, newlines, non-breaking spaces, zero-width spaces, or bidirectional control characters allowed?
- Are usernames from multiple scripts allowed?

In Java, **trim()** and **strip()** behave differently; neither removes "every invisible character a user cannot see." Do not pick an arbitrary whitespace-stripping method and treat it as a formal identity rule.

For example, if the product forbids leading/trailing spaces in usernames, returning a clear validation error is easier to reason about than silently mutating it into another account name. Conversely, for a free-text search box, trimming leading/trailing spaces may be desirable. Two fields with different purposes should not blindly share one pipeline.

For keys printed in logs or CLI tools, newlines and control characters can cause misreading or log injection. Sanitize or reject them before storing keys, and never log raw secrets or tokens.

## 6. Delimiters: readable, but prone to collisions

Applications commonly assemble keys using colons, pipes, slashes, or hashes:

~~~text
tenant:T01:user:alice:profile
tenant|T01|user|alice|profile
TENANT#T01#USER#alice
~~~

This style is easy to read in logs and group by domain. However, if any component contains the delimiter character, naive concatenation breaks one-to-one mapping.

### 6.1. Collisions from direct concatenation

~~~text
(tenant="AB", user="C") -> "ABC"
(tenant="A",  user="BC") -> "ABC"
~~~

Two distinct component tuples yield the same key: this is an **encoding collision**, not a hash collision.

Adding a fixed delimiter still fails if inputs can contain that delimiter:

~~~text
(tenant="A|B", user="C") -> "A|B|C"
(tenant="A", user="B|C") -> "A|B|C"
~~~

Once persisted, a simple split can no longer recover the original two fields unambiguously.

### 6.2. Safer ways to encode components

| Approach | Illustration | Caveats |
| --- | --- | --- |
| Forbid delimiter in components | IDs restricted to **[a-z0-9_-]** | Works well for internally generated IDs; restricts user-entered strings |
| Escape delimiters | Escape **A\|B** per reversible rules | Must also escape the escape character; parser must decode exactly once |
| Length-prefix | **3:A\|B1:C** | Must specify length in bytes vs. characters; parser must match |
| Per-component Base64url | UTF-8 → unpadded base64url | Never contains **\|**; original lexicographical sort order is lost |
| Contracted tuple codec | Platform/SDK tuple encoder | Must adhere to codec version, limits, and comparison rules |
| Separate key fields | **tenantId**, **userId** as distinct fields | Usually superior when the NoSQL engine natively supports multi-part keys |

For instance, using **UTF-8 byte length + colon + payload**, a two-field key becomes:

~~~text
3:A|B1:C
~~~

Because **A|B** is 3 ASCII bytes, the parser reads exactly 3 bytes and moves to the next segment. For Vietnamese text or emojis, measure length in **UTF-8 bytes**, never assuming Java **String.length()** equals bytes. Use an encoder/decoder with strict bounds checking.

### 6.3. Escaping must guarantee single-pass decoding

A homebrew rule like replacing **|** with **\|** easily breaks when data already contains **\\** or escape sequences. If you escape delimiters without escaping backslashes, parsers cannot distinguish literal backslashes from escape markers.

If using URL-style percent encoding, explicitly specify allowed characters, UTF-8 encoding, hex uppercase/lowercase, and encode/decode order. Never **decode twice**: an input containing percent signs can change meaning on a second decode pass. If slashes appear in resource paths, separate storage keys from **URL paths**: URL and API gateway escaping rules can differ from storage key rules.

A more deterministic approach for string key identifiers is **encoding each UTF-8 component with unpadded base64url**, then joining with **|**. Because the base64url alphabet never includes **|**, component boundaries are completely unambiguous. This suits **exact full-component lookups**; it does not suit **prefix scans on partial raw strings** or sorting by original text.

## 7. A key design with explicit versioning, boundaries, and scope

Suppose a system stores per-user settings within each tenant. Requirements:

- Different tenants can share the same username.
- Usernames are case-insensitive per the chosen policy.
- Characters like **|**, **:**, or **#** inside a name cannot corrupt key boundaries.
- Keys are versioned to support future normalization changes.
- Display names are not used as permanent internal IDs.

An illustrative design:

~~~text
Key = v1|tenant|<encoded-tenant>|user|<encoded-canonical-username>|settings

v1       : version of rule set and key format
tenant   : label identifying component kind
user     : label identifying entity kind
settings : resource type
~~~

Suppose:

~~~text
tenantId       = T01
usernameInput  = A|B
usernameCanon  = a|b
~~~

After UTF-8 to base64url encoding:

~~~text
T01 -> VDAx
a|b -> YXxi
~~~

Final key:

~~~text
v1|tenant|VDAx|user|YXxi|settings
~~~

A username containing **|** can never inflate the segment count produced by splitting on delimiters. Another user with components **A**, **B** can never collide with username **A|B** via delimiter alignment.

Note: literals **v1**, **tenant**, **user**, **settings** are fixed application-generated tags, not user-entered data. Changing them requires updating both writers and readers.

## 8. Java 21 example: normalizing and encoding keys by contract

The code below illustrates a **concrete policy**:

1. Tenant IDs accept only ASCII letters/digits, underscores, and hyphens, up to 48 characters, normalized to lowercase.
2. Usernames must be non-empty, not silently trimmed, and free of control characters or invalid surrogates. The product defines case-insensitivity via **NFC + lowercase(Locale.ROOT)**—simple lowercasing rather than Unicode full case folding.
3. Each normalized component is UTF-8 encoded and base64url-encoded independently.
4. The final key carries a fixed version and unambiguous segment separators.
5. Total byte length of the assembled key is checked against an example application limit; in production, enforce the actual database limit.

~~~java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Base64;
import java.util.Locale;
import java.util.Objects;
import java.util.regex.Pattern;

public final class UserSettingsKeys {
    private static final Pattern TENANT_ID =
            Pattern.compile("[A-Za-z0-9_-]{1,48}");

    // Illustrative application limit only, not a universal NoSQL limit.
    private static final int MAX_KEY_BYTES = 512;

    private UserSettingsKeys() {}

    public static String canonicalTenant(String raw) {
        Objects.requireNonNull(raw, "tenantId");
        if (!TENANT_ID.matcher(raw).matches()) {
            throw new IllegalArgumentException("Invalid tenantId");
        }
        return raw.toLowerCase(Locale.ROOT);
    }

    public static String canonicalUsername(String raw) {
        Objects.requireNonNull(raw, "username");
        if (raw.isEmpty()) {
            throw new IllegalArgumentException("Empty username");
        }
        // Do not trim silently: whitespace is either part of data or rejected
        // by a separate product validation rule.
        String normalized = Normalizer.normalize(
                raw, Normalizer.Form.NFC);

        String lower = normalized.toLowerCase(Locale.ROOT);
        String canonical = Normalizer.normalize(
                lower, Normalizer.Form.NFC);

        if (canonical.codePoints().anyMatch(cp ->
                Character.isISOControl(cp)
                || (cp >= 0xD800 && cp <= 0xDFFF))) {
            throw new IllegalArgumentException(
                    "Control character or invalid surrogate");
        }
        if (canonical.isEmpty()) {
            throw new IllegalArgumentException("Empty username");
        }
        return canonical;
    }

    private static String segment(String canonical) {
        byte[] bytes = canonical.getBytes(StandardCharsets.UTF_8);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }

    public static String settingsKey(String tenantId, String username) {
        String key = "v1|tenant|"
                + segment(canonicalTenant(tenantId))
                + "|user|"
                + segment(canonicalUsername(username))
                + "|settings";

        int bytes = key.getBytes(StandardCharsets.UTF_8).length;
        if (bytes > MAX_KEY_BYTES) {
            throw new IllegalArgumentException("Key too large");
        }
        return key;
    }

    public static void main(String[] args) {
        String a = settingsKey("T01", "Caf\u00e9");
        String b = settingsKey("t01", "Cafe\u0301");
        System.out.println(a.equals(b));  // true

        String c = settingsKey("T01", "A|B");
        String d = settingsKey("T01", "A");
        System.out.println(c.equals(d));  // false
    }
}
~~~

This demonstrates **key formatting and normalization policy**, not a complete account-management module. Before production use, add username length limits, whitespace policies, allowed character sets, lookalike-spoofing defenses where appropriate, atomic conditional writes for duplicate prevention, and compatibility checks with your specific database.

Note: with the Java code above, two Unicode names equivalent under **full case folding** may still differ under simple lowercasing. If you need a different Unicode case-insensitive standard, replace the canonicalizer with a library/algorithm having a **controlled version** and plan migration for existing keys.

## 9. Repeatability, idempotency, and uniqueness

A sound normalizer should satisfy clear, verifiable properties:

### 9.1. Idempotent stability on re-execution

Given the same valid input and policy version, the generated key must match everywhere:

~~~text
canonicalize(canonicalize(x)) = canonicalize(x)

makeKey(T01, Alice) == makeKey(T01, ALICE)
// Only true if policy defines Alice and ALICE as the same identifier.
~~~

Repeatability ensures clients, APIs, workers, and retry jobs target the exact same record. This only holds when every component uses the same algorithm, Unicode/case policy version, and encoding.

### 9.2. Distinct business values must not merge accidentally

If the product allows **SKU-Ab** and **SKU-ab** to exist independently, lowercasing breaks one-to-one mapping. If the product allows **A|B** and **A** as distinct names, component encoding must preserve that distinction.

A **canonical collision** occurs when two distinct inputs normalize to the same identifier. In a case-insensitive system, **Alice** and **ALICE** colliding canonically is **intentional**. Conversely, collapsing two distinct SKUs into one key is a business bug. Explicitly define allowed equivalence classes before creating unique indexes or writing data.

### 9.3. Normalization does not replace atomic writes

Suppose two requests register **Alice** and **ALICE** simultaneously. Both yield **usernameCanonical = alice**; that alone does not prevent duplicates if both execute:

~~~text
READ usernameCanonical=alice -> does not exist
READ usernameCanonical=alice -> does not exist
WRITE user A
WRITE user B
~~~

Uniqueness must be enforced by a suitable database write primitive—such as **conditional put**, **unique index**, or a key-constrained transaction. Never rely on "read-then-write" alone under concurrent writes.

In multi-tenant apps, scope uniqueness accurately: **(tenantId, usernameCanonical)**, instead of accidentally forbidding two tenants from sharing a username.

## 10. Key strings and behavior across specific NoSQL engines

### 10.1. Redis: keys are byte sequences; do not rely on lookalike names

In Redis, keys can hold arbitrary bytes. When an application uses UTF-8 strings as keys, **user:Alice** and **user:alice** are two distinct keys without an application normalization layer. Delimited segments are never parsed into business fields by Redis.

~~~text
SET user:Alice 1
GET user:alice
~~~

If **user:alice** does not exist, GET returns null even though **user:Alice** exists. To support case-insensitivity, both SET and GET must pass names through the exact same key builder.

Do not abuse key-scanning commands to compensate for unstructured keys: **SCAN MATCH user:*** does not turn Redis into an efficient business prefix index and does not replace a properly designed lookup structure. If you need a tenant's user list, consider a set/sorted set or your primary database with a sync mechanism.

In Redis Cluster, substrings inside **{...}** have special meaning for hash slots. If deriving hash tags from input, understand hash tag selection rules, escaping, and the risk of overloading one slot. Never embed raw user-supplied **{** or **}** characters into hash tag templates without safe encoding.

### 10.2. DynamoDB: partition key must match the full value

DynamoDB primary keys are either a single partition key or a partition key + sort key pair. For String attributes, normalization and encoding typically live in the application. **PK = "TENANT#T01#USER#alice"** differs from **PK = "TENANT#T01#USER#Alice"** if the app sends those exact strings.

~~~text
PK = TENANT#T01
SK = USER#alice#SETTINGS
~~~

To Query a tenant's data, **PK = TENANT#T01** is the starting point. To Query a user group, you can structure SK with an appropriate prefix and use **begins_with** on the sort key. However, a prefix on the **partition key** does not let Query match partial PKs; Query requires the full partition key value.

Numeric/date strings inside SK need order-preserving encodings because string sorting differs from numeric sorting. Base64url-encoding every component guarantees clean key boundaries, yet **does not preserve chronological or numeric order**; avoid it in SK segments needing meaningful range scans unless paired with an order-preserving encoding.

Consistency during username renames also requires planning: if username is part of PK, renaming a user effectively means inserting an item under the new key and deleting the old one; changing keys is not an in-place field update. Stable internal IDs usually avoid migrating all name-dependent records.

### 10.3. MongoDB: document ID and collation are separate mechanisms

In MongoDB, a document has `_id` for identity. If storing username in a separate field, you can index it for queries and uniqueness. String comparison under a **collation** alters case or diacritic sensitivity depending on configuration.

Illustrative example when a product wants tenant + username uniqueness with a custom collation:

~~~javascript
db.users.createIndex(
  { tenantId: 1, username: 1 },
  {
    unique: true,
    collation: { locale: "en", strength: 2 }
  }
);
~~~

This merely illustrates **collation**: strength and locale dictate comparison rules, which may not match Java's **NFC + Locale.ROOT lowercase**. In particular, if one side uses **usernameCanonical** and another uses a different collation, discrepancies can arise over whether two names collide.

The application should pick a single contract:

- Either normalize in the application and create a unique index on **(tenantId, usernameCanonical)** with matching semantics.
- Or rely on a database-defined collation, ensuring all queries and indexes specify that exact same collation.

Do not carelessly mix both without understanding edge cases for casing, accents, and special characters. When an index uses a collation, queries must specify the matching collation to use that index as expected.

### 10.4. Cassandra: text keys and byte representations must align

In Cassandra, primary keys can contain **text** columns; applications must send consistent values for partition/clustering key columns. If **tenant_id** or **username** is part of the key, changing canonical form changes its partition or sort placement.

~~~sql
CREATE TABLE user_preferences (
    tenant_id text,
    username_key text,
    setting_name text,
    setting_value text,
    PRIMARY KEY ((tenant_id, username_key), setting_name)
);
~~~

Writing **username_key = "alice"** and reading with **"Alice"** misses the row. For case-insensitive usernames, normalize inputs prior to writes and queries. To search by display name or fuzzy match, build a separate access path; primary keys do not provide natural-language search semantics.

## 11. Composite keys and prefix queryability: how do they interact with normalization?

There are two distinct meanings of **prefix**:

1. **Component prefix:** full `tenantId` and `userId` are known, and you want all resources for that user.
2. **Content prefix:** the first few characters of a name are known (e.g., **al**), and you want all names starting with those characters.

These two problems require different designs.

### 11.1. Full-component prefix

In an ordered key store supporting prefix ranges, a layout like:

~~~text
v1|tenant|VDAx|user|YWxpY2U|settings
v1|tenant|VDAx|user|YWxpY2U|profile
v1|tenant|VDAx|user|YWxpY2U|sessions
~~~

allows scanning a group of keys by prefix **v1|tenant|VDAx|user|YWxpY2U|** if the storage engine supports prefix scans. Encoding each component with base64url and adding **|** boundaries prevents a prefix for username **ali** from accidentally matching username **alice** when targeting one exact user.

In a hash-based key–value store lacking prefix ranges, sharing leading characters in key names creates no automatic index.

### 11.2. Leading-character content prefix

If you want to find users whose names start with **al**, base64url-encoding each component does not preserve prefixes of the raw string for text search. When keys are encoded, the application may need:

- A secondary index on **usernameCanonical** supporting prefix queries.
- A dedicated search index for autocomplete.
- A trie/sorted-set/auxiliary structure suited to the app's scale and workload.

Even when an index supports string prefixes, clarify its semantics: is "starts with" evaluated by **bytes**, **code points**, or **collation**? Does it ignore diacritics, casing, combining marks, and compatibility variants? Never treat prefix search over display names as raw byte comparison if user experience expects natural-language matching.

### 11.3. Normalization must happen before indexing and prefixing

If a search index stores **usernameCanonical** while queries pass unnormalized input strings, names like **Café** in NFC vs. NFD can mismatch. Normalize both indexed data and query inputs using **the exact same policy and version** before constructing prefix bounds or index queries.

If a policy applies order-destroying steps like base64url, hashing, or hash partitioning, do not expect range queries on pre-encoded values to still work post-encoding.

## 12. Beware hashing, sorting, and cross-language consistency

If hashing to choose a partition or derive a key, normalize **before hashing**:

~~~text
input
  -> validate
  -> canonicalize
  -> encode UTF-8
  -> hash / derive key
~~~

If Java hashes NFC while another service hashes NFD, the two services can route the exact same business identifier to different partitions.

**Never use Java's String.hashCode()** as a durable cross-system ID. It has a narrow 32-bit range, collides easily, and is not a cross-platform protocol hash. When hashed identifiers are needed, explicitly specify the algorithm, input encoding, output representation, and collision strategy; for sensitive inputs, evaluate brute-force guessing risks over small input domains.

String sorting must also be standardized:

~~~text
"2", "10"   -> lexicographical order can put "10" before "2"
"02", "10"  -> fixed-width format preserves numeric order within the chosen range
~~~

Timestamps used in sort keys should normalize to UTC with fixed precision and format, e.g.:

~~~text
2026-11-03T09:05:07.000Z
2026-11-14T08:30:00.000Z
2026-12-01T00:00:00.000Z
~~~

Two timestamps representing the same instant with different timezone offsets sort out of order as strings. Converting timestamps to fixed-width UTC yields consistent ordering under compatible lexicographical/byte comparisons.

## 13. Normalization versioning and key evolution over time

Normalization rules are part of the **storage contract**. Once millions of records exist, switching from NFC to NFKC, simple lowercasing to Unicode full case folding, or changing delimiters alters keys for existing data.

Suppose the system currently uses:

~~~text
v1|tenant|...|user|...|settings
~~~

and decides to migrate to a new policy:

~~~text
v2|tenant|...|user|...|settings
~~~

Never update the key generator and assume old data automatically "follows" the new rules. A migration workflow typically includes:

1. **Define the v2 policy** with explicit Unicode, case-mapping, encoding, and validation rules.
2. **Check for key merges:** two names distinct under v1 may collapse into one under v2. Establish a business collision-resolution policy instead of silently overwriting records.
3. **Backfill** data or build a v2 secondary index, accounting for read/write throughput, rate limits, and idempotent retries.
4. **Controlled cutover:** run planned dual-read or dual-write phases if needed, defining the primary source of truth and partial-failure handling.
5. **Measure drift and verify reads:** read via v2, reconcile counts, and detect orphaned keys.
6. **Retire v1** once all data, clients, and dependent jobs have safely migrated.

If one service runs a different Unicode version or library producing different canonical forms, catch it before broad rollout. Embedding a **version** in keys identifies the convention, yet remains safe only if the whole system respects that version.

### 13.1. Renaming a username can mean changing the primary key

If the storage key embeds username:

~~~text
PK = TENANT#T01#USER#alice
~~~

renaming to **alice.new** can require moving data to a new key. Depending on the NoSQL engine, there is no in-place "rename primary key"; the app may need to create a new record, migrate related records, and safely delete the old key.

A more resilient design for many domains:

~~~text
Primary identity: tenantId + userId (stable ID)
Unique lookup:    tenantId + usernameCanonical -> userId
Display value:    usernameOriginal
~~~

When the username changes, only the lookup mapping and display name update under an appropriate uniqueness guard. All other resources remain linked to the stable **userId**. Design transactions or compensating steps when swapping mappings to avoid windows where two names point inconsistently or an old name is reused prematurely.

## 14. Security and multi-tenancy in key design

### 14.1. Never let user input shift tenant boundaries

Suppose an app concatenates:

~~~text
tenant:{tenantId}:user:{username}:profile
~~~

If `tenantId` or `username` contains delimiters and a parser splits positionally, crafted input can shift segments. This can cause authorization bypasses if the query layer trusts misaligned parsed segments.

Prevention: obtain `tenantId` from the server's verified auth context; validate/canonicalize every part; encode boundaries unambiguously; and enforce authorization against **verified tenant identity** on reads and writes rather than trusting client-supplied key strings.

**Putting `tenantId` in a key does not automatically create security isolation.** Authorization must still be enforced by the application or database access controls.

### 14.2. Prevent lookalike names from becoming sensitive access confusion

Homoglyphs, invisible characters, and right-to-left overrides can mislead operators in admin screens and logs. For user-created usernames, tenant slugs, or namespaces, enforce character allowlists, flag confusable names, and display stable IDs during sensitive confirmations.

Unicode normalization does not replace authentication, authorization, or anti-abuse controls.

### 14.3. Avoid leaking sensitive data via key names

Key strings often surface in traces, metrics, logs, dashboards, and backups. Never embed passwords, access tokens, emails, or raw phone numbers in keys solely for debugging convenience. Use internal identifiers, or encryption/hashing suited to your threat model and lookup needs. Note that simple hashes over low-entropy inputs remain vulnerable to dictionary attacks; do not treat hashing as automatic security.

## 15. Real-world scenario: designing a tenant-and-user settings store

A SaaS application stores UI settings. Users can enter Unicode usernames, names can change, and each tenant has its own user pool.

### Common but risky approach

~~~text
key = tenantId + ":" + username + ":" + settingName
~~~

Potential failures:

| Scenario | Consequence |
| --- | --- |
| Write **Alice**, read **alice** | Lookup miss if keys differ |
| Username contains **:** | Key splits incorrectly if parser uses naive split |
| Username **Café** entered in NFC vs. NFD | Two distinct keys without normalization |
| User renames username | Every username-keyed record must migrate or alias |
| Two tenants share a username | Easy collision if flow omits `tenantId` |
| Two concurrent registrations for the same name | Read-then-write check suffers race condition |

### Design with clear boundaries

Maintain a stable **userId** and a unique per-tenant mapping from canonical username to `userId`:

~~~text
Users:
  PK = TENANT#<tenantId>
  SK = USER#<userId>

Username lookup:
  PK = TENANT#<tenantId>
  SK = USERNAME#<encoded-usernameCanonical>
  value = <userId>

Settings:
  PK = TENANT#<tenantId>#USER#<userId>
  SK = SETTING#<encoded-settingName>
~~~

This is an illustrative logical structure, not a universal optimal schema for every engine. When implementing in DynamoDB, Cassandra, Redis, or MongoDB, adapt to each database's key format, size limits, query features, and transaction support.

An account creation flow might look like:

~~~mermaid
flowchart TD
    A["Receive username + tenant from auth session"] --> B["Validate and canonicalize"]
    B --> C["Compute mapping key"]
    C --> D{"Mapping does not exist yet?"}
    D -->|"Yes, conditional write succeeds"| E["Create userId and user record"]
    D -->|"Already exists / contention"| F["Report username already taken"]
    E --> G["Grant permissions by stable userId, tenantId"]
~~~

The diagram highlights **duplicate-handling intent**. In production, creating both the mapping and user record must be coordinated via multi-item transactions or an idempotent workflow with compensation, preventing orphaned mappings without user records.

On rename, update the mapping appropriately while keeping `userId` constant. This decouples display-name policies from core business data structures.

## 16. Test matrix for validating key rules

Before rolling out a key contract broadly, build a suite of test vectors with clear expected outcomes. These are cases **the design must explicitly decide**, not claims that one matching behavior fits every product:

| Input A | Input B | Question to settle |
| --- | --- | --- |
| **Alice** | **alice** | Are usernames case-insensitive? |
| **Café** via U+00E9 | **Café** via e + U+0301 | Is NFC/NFD applied consistently? |
| Full-width **Ａ** | ASCII **A** | Is NFKC intentionally desired? |
| **Straße** | **STRASSE** | Simple lowercasing or full case folding? |
| **I**, **İ**, **ı** | **i** | Locale-dependent or Unicode standard rule? |
| Latin **a** | Cyrillic **а** | Are confusable names checked? |
| **alice** | **alice** + trailing space | Auto-trim or reject? |
| **A|B** | Two parts **A**, **B** | Does delimiter encoding prevent collision? |
| Multi-diacritic Vietnamese text | Same text with combining marks | Does normalization preserve meaning and yield the same key? |
| Emoji in username | Emoji with differing code point/variation selector | Which sequences count as equivalent? |
| Same instant in different timezones | Fixed UTC representation | Does the sort key preserve exact chronology? |
| Username with tab/newline | Normal username | Are control characters blocked? |
| Existing username | Two concurrent registrations | Is the uniqueness guard atomic? |

Run the exact same test suite across every key-producing component (Java APIs, batch jobs, migration scripts, admin tools, services in other languages). When two components diverge, check charset, Unicode version, locale, escaping rules, or transformation order.

## 17. Applied exercises

### Exercise 1: Collision analysis

An application builds keys via:

~~~text
key = tenant + "|" + department + "|" + username
~~~

Given two tuples:

~~~text
A: tenant = "T01|D02", department = "sales", username = "alice"
B: tenant = "T01", department = "D02|sales", username = "alice"
~~~

**Task:** Compute the keys for A and B, explain the bug, and propose two fixes.

**Hint:** Both produce **T01|D02|sales|alice**. You can forbid **|** inside internal domain IDs or encode each component (length-prefix / base64url / tuple codec). Also obtain `tenant` from a trusted server context.

### Exercise 2: Unicode normalization

Given two Java strings:

~~~java
String a = "Ma\u0301i";
String b = "M\u00e1i";
~~~

**Task:** Explain why they differ before NFC; determine the NFC result; evaluate whether Vietnamese diacritics should be stripped for keys.

**Hint:** Two representations of the acute accent collapse to the same string after NFC. Stripping diacritics merges distinct words/names into one; do so only when the product explicitly specifies accent-insensitive search, usually on a dedicated search field rather than primary IDs.

### Exercise 3: Choosing casing policies

A system has two fields:

~~~text
username = "Alice"
externalProductCode = "Ab-009"
~~~

**Task:** If usernames are case-insensitive while supplier product codes are case-sensitive, describe the canonical form for each field.

**Hint:** Username needs an explicit case-insensitive normalization policy. The product code must preserve supplier semantics; never apply a blanket lowercase function to all fields.

### Exercise 4: Prefix reads

A system stores per-component base64url keys:

~~~text
v1|tenant|<enc(tenant)>|user|<enc(username)>|settings
~~~

**Task:** Contrast querying "all settings for an exact username" vs. "all usernames starting with **al**".

**Hint:** In stores supporting prefix ranges, an encoded prefix covering the **full username** groups resources for that user. Base64url does not preserve raw-text prefixes, so prefix autocomplete requires a dedicated index or search mechanism.

### Exercise 5: Changing algorithms

Version v1 used NFC + simple lowercasing. The team wants to move to Unicode full case folding to merge additional username pairs.

**Task:** Describe what happens if two previously distinct usernames share the new canonical form; outline a migration approach that avoids overwriting records.

**Hint:** Detect collisions and resolve them per business rules before backfilling. Use key versioning, migrations, dual-read/write transition rules, and data verification—never just swap the canonicalize function.

## 18. Conclusion

In NoSQL, **key string normalization is a core part of identifier and data-access design**. Unicode allows multiple equivalent representations; casing rules depend on business semantics and locales; delimiters can cause distinct component tuples to collide into the same key. Decisions around NFC/NFKC, case folding, whitespace, escaping/encoding, and component ordering must be codified in one consistent contract executed before every write, read, and index operation.

A resilient design typically combines **stable internal IDs**, **separate canonical values for lookup and uniqueness**, **unambiguous per-component encoding**, and **key versioning when policies may evolve**. Verify byte limits, actual engine sort/prefix behavior, conditional writes against races, and migration plans when key generation changes. These practices protect data correctness even across polyglot services and heterogeneous databases.
