# Unicode, String Normalization, and Case-Insensitive Comparisons

In an integration API, two strings that **look identical on screen** can still contain different Unicode code point sequences and byte representations. Conversely, a case-insensitive comparison can collapse two initially distinct strings into **the same key**. If an identity system, CRM, data warehouse, and partner application apply different rules, the result can be missing resources, duplicate accounts, misassigned permissions, or data synchronization failures.

For instance, the two names `café` and `café` can render nearly identically. The first string contains a precomposed `é`; the second contains `e` followed by a combining acute accent. If system A compares bytes while system B normalizes Unicode, they may disagree on whether **these are one username or two different names**.

This lesson belongs to the **Data Field Semantics and Edge Cases** chapter in the foundational module on designing APIs as communication contracts between systems. The goal is to define exact string semantics, normalization, and per-field comparison rules—ensuring consistency, security, performance, and compatibility across HTTP/JSON integrations.

After this lesson, you should be able to:

- Distinguish visual characters, Unicode code points, UTF-8 bytes, and length units.
- Understand NFC, NFD, NFKC, and NFKD and choose among them intentionally.
- Distinguish Unicode case folding from lowercase, language-specific collation, and accent-insensitive search.
- Design canonical keys, unique indexes, validation, and contract errors.
- Handle edge cases such as `ß`, `İ`, Vietnamese diacritics, emoji, confusable characters, and security-sensitive fields.
- Write tests ensuring clients, backends, databases, and related systems interpret strings under one shared rule.

## 1. Unicode, UTF-8, and What a “Character” Means

**Unicode** assigns code points to characters and symbols. **UTF-8** encodes code points into bytes for storage and transmission. A single visual “letter” seen by a user can consist of **multiple code points**.

~~~text
Displayed:         é

Precomposed form:  U+00E9
UTF-8:             C3 A9

Decomposed form:   U+0065 U+0301    (e + combining acute accent)
UTF-8:             65 CC 81
~~~

Both strings above can render as a single `é`, yet bytewise comparison treats them as different. HTTP transmits bytes, so this difference affects hashes, request signatures, persisted data, resource names, and matching results.

### Do Not Confuse Code Points, Bytes, and Grapheme Clusters

| Unit | What Does It Measure? | Where It Matters |
| --- | --- | --- |
| UTF-8 byte | Number of transmitted or stored bytes | Payload limits, databases, logs |
| Unicode code point | Number of code points in the string | Certain programming languages and JSON Schema |
| UTF-16 code unit | UTF-16 encoding unit | `string.length` in JavaScript |
| Grapheme cluster | User-perceived character | Display name limits, UI character counters |

The emoji `👩‍💻` usually displays as one glyph, yet contains multiple Unicode code points. If the UI enforces a 30-“character” limit by grapheme while the backend enforces 30 code points or 30 bytes, the two sides can produce conflicting outcomes.

**The API contract must specify the unit for length limits.** Never simply write “max 64 characters” if complex Unicode strings may be received.

### JSON Does Not Automatically Normalize Unicode

~~~json
{
  "name1": "é",
  "name2": "e\u0301"
}
~~~

JSON supports Unicode characters and escapes like `\uXXXX`. After parsing, `"\u00E9"` and `"é"` yield the same code point `U+00E9`, while `"e\u0301"` holds a different code point sequence. **JSON escaping is not Unicode normalization.**

## 2. Four Normalization Forms: NFC, NFD, NFKC, and NFKD

Unicode defines normalization forms to convert equivalent code point sequences into a consistent form.

| Form | Meaning | Characteristics |
| --- | --- | --- |
| **NFD** | Canonical Decomposition | Decomposes canonically equivalent characters |
| **NFC** | Canonical Decomposition + Composition | Decomposes, then recomposes where possible |
| **NFKD** | Compatibility Decomposition | Additionally decomposes compatibility equivalents |
| **NFKC** | Compatibility Decomposition + Composition | Compatibility decomposition followed by composition |

### NFC and NFD: Canonical Equivalence Normalization

~~~text
String A: "café"       (contains U+00E9)
String B: "cafe\u0301"  (contains U+0065 U+0301)

Code point comparison A == B before normalize → false
NFC(A) == NFC(B) → true
NFD(A) == NFD(B) → true
~~~

Accented Vietnamese letters can likewise appear as precomposed characters or base characters with combining marks. A policy to **store NFC** helps applications exchange personal names, product names, and descriptions consistently.

Still, NFC does not convert uppercase to lowercase, trim whitespace, or strip diacritics. It handles only **Unicode canonical equivalence**.

### NFKC and NFKD: Compatibility Equivalence

~~~text
"①"  → NFKC → "1"
"Ａ"  → NFKC → "A"
"ﬀ"  → NFKC → "ff"
~~~

These are examples of characters with distinct presentation forms that can be folded into a compatibility form. For search or a specifically designed identifier profile, this can be useful. However, for product codes, brand names, scientific documents, or issued identifiers, **NFKC can merge values the business wants kept distinct**.

Do not switch from NFC to NFKC merely assuming “more normalization is better”. Changing normalization can introduce **unique-key collisions**, alter lookups, or break existing data.

### Python Example

~~~python
import unicodedata

a = "café"
b = "cafe\u0301"

print(a == b)  # False
print(unicodedata.normalize("NFC", a)
      == unicodedata.normalize("NFC", b))  # True

print(unicodedata.normalize("NFKC", "①"))  # "1"
print(unicodedata.normalize("NFKC", "Ａ"))  # "A"
print(unicodedata.unidata_version)         # Unicode data version
~~~

Each normalization form is a well-defined transformation. Re-applying the same form to an already normalized string leaves it unchanged. Yet **that does not mean you can indiscriminately normalize every field**, especially when data serves as digital signatures, tokens, or reference keys.

## 3. Case-Insensitive Comparison Is a Separate Decision

There are at least four very different requirements:

1. **ASCII-insensitive:** treats `A` and `a` as equivalent, solely within ASCII Latin letters.
2. **Unicode default caseless matching:** uses Unicode case-folding rules.
3. **Locale-sensitive comparison:** compares according to a specific language/region's rules, e.g., Turkish.
4. **Flexible search:** may strip accents, ignore certain punctuation, and support fuzzy matching or ranking.

An endpoint should not simply state “case-insensitive” and leave each client to pick its own implementation. **Usernames, sorting customer names, and product search may use different rules.**

### Lowercasing Is Not Full Case Folding

~~~python
print("Straße".lower())       # "straße"
print("Straße".casefold())    # "strasse"
print("STRASSE".lower())      # "strasse"
print("STRASSE".casefold())   # "strasse"
~~~

Using `lower()` alone leaves `Straße` and `STRASSE` different. Unicode `casefold()` targets case-insensitive matching and can map a single character to multiple characters.

Example login-key policy:

~~~python
import unicodedata

def username_key(value: str) -> str:
    nfc = unicodedata.normalize("NFC", value)
    folded = nfc.casefold()
    return unicodedata.normalize("NFC", folded)

assert username_key("Straße") == username_key("STRASSE")
assert username_key("café") == username_key("cafe\u0301")
assert username_key("ma") != username_key("má")
~~~

This is an **illustrative application rule**: NFC → casefold → NFC. It does not automatically substitute for every case-insensitive matching algorithm under specialized identity standards. If an API must conform to a specific standard/protocol, follow that standard's exact profile.

### Case-Insensitive Does Not Mean Accent-Insensitive

~~~text
"ma" and "MA"  → may share the same case-insensitive key
"má" and "MÁ"  → may share the same case-insensitive key
"ma" and "má"  → remain distinct without a separate accent-stripping rule
~~~

Vietnamese has many word pairs where diacritics determine meaning. Do not strip accents unconditionally just to make usernames “easier to find”. A system may allow accent-insensitive search, yet that is **query semantics**, not necessarily **identity semantics**.

## 4. Critical Edge Cases: German, Turkish, Greek, and Vietnamese

### `ß` in German

~~~text
"Straße".casefold()    → "strasse"
"STRASSE".casefold()   → "strasse"
~~~

If two distinct usernames were previously issued and you later switch to full casefold, both names can collapse into **one canonical key**. That is a potentially breaking contract change.

### `I`, `İ`, `i`, `ı` in Turkish

~~~python
print("I".casefold())    # "i"
print("İ".casefold())    # "i\u0307" (i + combining dot above)
print("i".casefold())    # "i"
print("ı".casefold())    # "ı"
~~~

Unicode default folding does not equal `tr-TR` locale casing rules. If an API uses locale-sensitive comparison, define the applicable language explicitly rather than letting the server's OS locale silently dictate identity.

### Sigma in Greek

Greek lowercase sigma has medial form `σ` and final form `ς`. Full case folding maps both to the same comparison key. Simple lowercasing in some environments cannot substitute for properly defined caseless matching.

### Vietnamese Diacritics and Combining Characters

A name like `Thắng` may be encoded with precomposed letters or base letters plus combining marks. NFC unifies canonically equivalent forms; however, `Thắng` and `Thăng` differ in tone/vowel marks and must not be merged merely because they “look similar”.

### Emoji and Invisible Characters

Composite emoji, zero-width joiners, combining marks, and bidirectional control characters can affect string length, sorting, and rendering. Never strip all invisible characters from all strings: some are valid components of scripts or emoji. Instead, **define per-field policies**: usernames can be tightly constrained, `displayName` can be more flexible, and secrets/tokens must follow their own protocol rules.

## 5. Per-Field Policy Table

No single `normalizeEverything()` function fits all APIs. The following fields serve different roles:

| Field | Role | Rules to Consider |
| --- | --- | --- |
| `displayName` | Display text | Support Unicode; optionally store NFC and preserve intended casing |
| `username` | Login key | Versioned normalization + casefold policy, unique within clear scope |
| `userId` | Server-issued opaque ID | Exact match per contract; never auto-casefold |
| `sku` | Business product code | May be case-sensitive or insensitive per organization policy |
| `orderReference` | Third-party reconciliation code | Follow exact semantics of issuing system |
| `email` | Mailbox address | Distinguish domain rules, local-part rules, and verification policy |
| `searchQuery` | Search keywords | May normalize and be case/accent-insensitive, but never use as unique key |
| `accessToken` / `apiKey` | Authentication secret | Never alter code points or bytes arbitrarily |
| `password` | Authentication secret | Transform only per published profile, consistently across signup/login |
| `eventId` / `idempotencyKey` | Request or event identifier | Exact match per contract; never merge differing cases |
| `countryCode` | Standard catalog code | Follow code table and case rules of the corresponding standard |

These are **design suggestions**, not universal laws. One business may define SKUs as case-insensitive while another treats them as case-sensitive. The API contract must state this explicitly rather than relying on programming language habits.

### What a Field's Documentation Must Answer

1. Is broad Unicode accepted or only a subset?
2. Is NFC, NFKC, or no normalization applied?
3. Is case folding, ASCII lowercasing, or locale-specific comparison used?
4. Are accents stripped, strings trimmed, or whitespace collapsed?
5. Is the length unit bytes, code points, or graphemes?
6. Does uniqueness apply globally, per tenant, or per parent resource?
7. Who computes the canonical key and enforces uniqueness?
8. Will clients see the original value, the NFC value, or both?
9. When rules change, how are existing resources and legacy clients supported?

## 6. Display Name, Username, and ID Are Not the Same Thing

Suppose a user has:

~~~json
{
  "id": "usr_17",
  "username": "Straße",
  "displayName": "Nguyễn Văn An",
  "organizationId": "org_a"
}
~~~

These three identifiers/attributes serve different roles:

- `id` is the stable ID for other systems to store and reference.
- `username` is the login value, which may require case-insensitive matching.
- `displayName` is for presentation, can change, can duplicate, and is normally not an identity key.

If the identity system uses `username_key = "strasse"`, a billing service should not synthesize a foreign key by case-folding `displayName` or `username`. It should store `userId` issued by the identity-owning system.

### Example: Two Tenants with the Same Username

~~~text
organizationId = org_a, username_key = strasse → usr_17
organizationId = org_b, username_key = strasse → usr_82
~~~

If uniqueness is scoped per tenant, these are two valid accounts. A lookup using only `username_key` without `organizationId` can return the wrong user. Authorization must bind to the authenticated user ID and organization, **not the spelling of a username**.

## 7. Canonical Keys and Unique Constraints at the Data Owner

An effective pattern stores the **display value** and **comparison key** separately:

~~~text
username       = "Straße"
username_key   = "strasse"
organizationId = "org_a"
userId         = "usr_17"
~~~

`username_key` is generated by a deterministic, versioned algorithm. Every write and lookup path uses the exact same rule. The database enforces a unique constraint on `(organizationId, username_key)`.

~~~mermaid
flowchart LR
    A["Input username"] --> B["Parse UTF-8 / validate"]
    B --> C["Normalize NFC"]
    C --> D["Unicode casefold"]
    D --> E["Normalize NFC"]
    E --> F["Unique key per tenant"]
    F -->|"Valid"| G["Persist user ID and key"]
    F -->|"Already exists"| H["409 Conflict"]
~~~

### Why Is a Unique Constraint Mandatory?

If you only check first:

~~~text
Request A: SELECT username_key = "strasse" → not found
Request B: SELECT username_key = "strasse" → not found
Request A: INSERT succeeds
Request B: INSERT succeeds if no unique constraint exists
~~~

two concurrent requests can create duplicate records. Pre-checks help produce clear messages, yet **cannot replace the atomicity of a unique constraint in the data store**.

Illustrative SQL:

~~~sql
CREATE TABLE users (
    id              VARCHAR(64) PRIMARY KEY,
    organization_id VARCHAR(64) NOT NULL,
    username        TEXT NOT NULL,
    username_key    TEXT NOT NULL
);

CREATE UNIQUE INDEX users_username_key_unique
    ON users (organization_id, username_key);
~~~

The application layer must compute the key per policy, save it in the same transaction, and handle unique-constraint errors. Across multiple microservices, there must be **one authoritative owner defining uniqueness** rather than each service computing canonical keys independently.

### Duplicate Username Error

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/username-unavailable",
  "title": "Username is unavailable",
  "status": 409,
  "code": "USERNAME_NOT_AVAILABLE",
  "field": "username"
}
~~~

`code` and `field` are API-defined extension fields. In certain registration flows, such a specific response can reveal account existence; **anti-user-enumeration** policies may require a different response strategy. Identity protection and permissions are decided together with the security contract.

## 8. Database Collation, Case Folding, and Search Are Not Interchangeable

Database **collation** governs how strings are compared and sorted. It may depend on locale, case/accent sensitivity, and ICU/Unicode version. A case-insensitive collation does not automatically equal the published casefold algorithm in the API.

| Need | Example | Solution to Consider |
| --- | --- | --- |
| Username equality | `Straße` vs `STRASSE` | Explicit canonical key and unique constraint |
| Sorting personal names | Vietnamese customer list | Locale-appropriate collation |
| Accent-insensitive search | `ca phe` matches `cà phê` | Dedicated search analyzer/ranking |
| Opaque ID equality | `ord_A1` vs `ord_a1` | Exact match per contract |
| Record deduplication | Two profiles for the same real person | Business verification rules, not just a single string |

Some collations are also **accent-insensitive**, causing `ma` and `má` to compare equal. That can work for search, yet is dangerous for IDs or usernames if the contract should preserve diacritics.

Across multiple databases, search engines, caches, and message buses, do not assume every component executes identical collations. For critical identity keys, storing a **canonical key computed by the authoritative service** is easier to control than letting each downstream system infer its own.

## 9. Emails, URIs, and Tokens Are Special Cases

### Do Not Unconditionally Apply `lowercase(email)` Everywhere

In an email address, the domain part follows domain-name rules; the local-part before `@` has different semantics and actual mail providers may enforce their own policies.

~~~text
User@Example.com
user@example.com
~~~

You cannot assert that both addresses always refer to the same mailbox across every system merely by lowercasing the whole email. Similarly, never strip dots or `+tag` suffixes in the local-part based on one provider's behavior and apply that to all email providers. If an API uses email for login or matching, specify an **explicit verification and matching policy** rather than calling it a default Unicode rule.

### Do Not Automatically Lowercase IDs in URIs

~~~text
GET /v1/orders/ord_A1
GET /v1/orders/ord_a1
~~~

Two URIs can refer to two distinct objects if `orderId` is a case-sensitive opaque ID. Username rules must not be applied mechanically to path parameters, SKUs, event IDs, or idempotency keys.

### Percent-Encoding Is Not Normalization

~~~text
/v1/users/caf%C3%A9
/v1/users/cafe%CC%81
~~~

After UTF-8 percent-decoding, the two values are canonically equivalent in Unicode yet have different code point sequences. **URI syntax does not by itself define them as one identity.** If usernames are supported in paths, the API must define normalization, routing, and authorization explicitly; gateway/cache layers must not interpret them differently from the backend.

### Tokens, Signatures, OTPs, and Passwords

Some values must be preserved exactly as issued by the protocol. Automatically applying NFC or case folding to API keys or signed request strings can break authentication or accidentally collapse two distinct secrets into one.

For passwords, an authentication profile may define Unicode normalization before hashing; if so, apply it consistently from registration through login and manage changes safely. Never roll out a new case-folding rule for existing passwords without a specific security design and migration plan.

## 10. Unicode Confusables and Identity Spoofing Risks

Some characters from different scripts look alike yet are not equivalent under Unicode normalization:

~~~text
"admin"  → Latin 'a' U+0061
"аdmin"  → Cyrillic 'а' U+0430, rest Latin
~~~

Both strings can look nearly identical in certain fonts. Neither NFC nor NFKC merges them. This is the **homograph/confusable** risk category, affecting display-name spoofing and identity confusion.

Safeguards to consider:

- Choose an allowed character profile for usernames and high-trust keys.
- Restrict mixed scripts when the business has no legitimate need for them.
- Check reserved names like `admin` and `support` using the **same canonical key** applied to normal accounts.
- Base access control on user IDs and actual resource permissions, never display names.
- Handle control characters, bidirectional formatting, zero-width characters, and whitespace per field policy.
- If visual spoofing defense is required, use dedicated confusable detection and evaluate false positives rather than assuming normalization suffices.

**Do not strip all invisible characters** across general Unicode data: some are valid parts of scripts or emoji. Effective security stays scoped to each field's needs.

## 11. Validation: Processing Order, Length Limits, and Schemas

An account creation flow can be structured as:

~~~text
1. Parse valid JSON/UTF-8
2. Enforce request size limit before deep processing
3. Validate data type and allowed character set
4. Apply the field's normalization form
5. Compute canonical key per published algorithm
6. Check post-normalization length limits and business rules
7. Check uniqueness via database constraint
8. Persist representation and canonical key in the same transaction
9. Return ID and values per published schema
~~~

The exact order can vary by contract. Remember that case folding can **change string length**, such as `ß` expanding to `ss`. If input length validation differs from transformed key length limits, return clear error messages instead of cryptic database errors.

### OpenAPI Excerpt

~~~yaml
openapi: 3.0.3
info:
  title: Identity API
  version: 1.0.0
paths:
  /v1/users:
    post:
      summary: Create user
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [username, displayName]
              properties:
                username:
                  type: string
                  minLength: 3
                  maxLength: 64
                  description: >
                    Unicode; server computes unique key via NFC, full
                    casefold, then NFC without stripping accents or trimming.
                    Uniqueness is enforced per tenant.
                displayName:
                  type: string
                  maxLength: 120
                  description: Unicode display name stored in NFC form.
      responses:
        '201':
          description: Created
        '409':
          description: Duplicate username by canonical key
~~~

This is an illustrative excerpt lacking complete security schemes and response schemas. OpenAPI descriptions **do not make frameworks automatically implement the algorithm**; backend, database, and tests must still enforce the rules.

In JSON Schema, `minLength`/`maxLength` count **Unicode code points**, not bytes or grapheme clusters. If the UI enforces “max 120 user-visible characters”, the server may need an additional grapheme rule. Publish the measurement unit explicitly rather than letting each client measure differently.

## 12. Python and JavaScript: Libraries Differ in Capabilities

### Python: Illustrative Canonical Key

~~~python
import unicodedata

def canonical_username(value: str) -> str:
    if not isinstance(value, str):
        raise TypeError("username must be a string")
    nfc = unicodedata.normalize("NFC", value)
    return unicodedata.normalize("NFC", nfc.casefold())

assert canonical_username("Straße") == canonical_username("STRASSE")
assert canonical_username("café") == canonical_username("cafe\u0301")
assert canonical_username("ma") != canonical_username("má")
assert canonical_username("I") != canonical_username("ı")
~~~

This function does not check full length policies, scripts, forbidden characters, or algorithm versioning. It illustrates **key generation**, not a complete account creation handler.

### JavaScript: Normalizes, Yet Lacks Default Full Case Folding

~~~javascript
const a = "café";
const b = "cafe\u0301";

console.log(a === b); // false
console.log(a.normalize("NFC") === b.normalize("NFC")); // true

console.log("Straße".toLowerCase()); // "straße"
console.log("STRASSE".toLowerCase()); // "strasse"

// toLowerCase() is not equivalent to Unicode full casefold.
~~~

JavaScript supports `String.prototype.normalize()`, yet `toLowerCase()` does not fully implement Python's `casefold()` rules. `toLocaleLowerCase()` takes a different locale-dependent path. If clients and backends must derive the same key, share **one versioned algorithm/library or use a single authoritative service**, rather than picking each language's shortest built-in method.

### Distinguish Three Decisions Often Mixed in Code

~~~text
key = input.trim().toLowerCase()
~~~

That one-liner implicitly decides **stripping whitespace**, **changing case**, and **using the runtime's lowercase rules**. It does not handle Unicode normalization properly nor specify accent handling. Using a short method call does not replace documenting the contract.

## 13. Equality, Sorting, Deduplication, and Accent-Insensitive Search

A `name` field can participate in very different operations:

- **Equality:** do two usernames belong to the same account?
- **Sorting:** in which language are customer names ordered?
- **Deduplication:** do two profiles genuinely belong to the same real-world person?
- **Search:** should typing `ca phe` find `cà phê`?

Do not use a single operation for all four questions.

### Search May Strip Accents, Identity Must Not

~~~text
product.name          = "Cà phê sữa"
product.nameSearchKey = "ca phe sua"  (illustrative search analyzer)
product.id            = "sku_17"
~~~

~~~http
GET /v1/products?q=ca%20phe HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [
    {"id": "sku_17", "name": "Cà phê sữa"}
  ],
  "query": "ca phe"
}
~~~

A search key helps retrieval but **is not a unique identifier key**. Many products can share a search key; display names can change; resource IDs must stay stable.

### Collation for Sorting Does Not Decide Username Equality

A list `Anh`, `Ánh`, `Bình` may need Vietnamese collation for proper sorting. Yet that collation does not automatically become the duplicate-username check rule. If one database supports an accent-insensitive collation while another does not, query results can diverge; apply **per-use-case rules and cross-system testing**.

## 14. Changing Normalization Is a Contract Change

Suppose a legacy system allowed:

~~~text
org_a, username "Minh" → usr_17
org_a, username "minh" → usr_18
~~~

Later the team wants to enable case-insensitive login. Both usernames now map to the same canonical key. Updating the unique index or lookup logic immediately without inspecting data can lock users out, return the wrong user, or fail migration.

A safer process:

1. Document the current algorithm version and target version.
2. Compute new canonical keys across all existing data in a test environment.
3. List **every collision** before modifying schemas or indexes.
4. Decide how to resolve collisions using business rules; never merge user IDs automatically.
5. Update read/write services, caches, SDKs, and test suites under a coordinated plan.
6. Enforce a unique constraint so new data introduces no new conflicts.
7. Publish the change, versioning, or transition path if older clients depend on prior behavior.
8. Monitor `409` errors, mis-lookups, and login failures after rollout.

Also account for **Unicode data, ICU, and database collation upgrades**: normalization or comparison outcomes for certain characters can change across versions. A golden vector test suite catches cross-environment drift early.

## 15. Edge-Case Test Suite for APIs

Tests must go beyond `"Alice"`/`"alice"`:

| Input | Expected Under NFC → casefold → NFC Policy | Meaning |
| --- | --- | --- |
| `café` and `cafe\u0301` | Same canonical key | Canonical equivalence |
| `Straße` and `STRASSE` | Same key | Full case folding |
| `Minh` and `minh` | Same key | Case difference |
| `ma` and `má` | Different keys | No default accent stripping |
| `I` and `ı` | Different keys | Default folding is not Turkish locale |
| `①` and `1` | Different keys under NFC + casefold | NFKC merges them, NFC does not |
| `Ａ` and `A` | Different keys without NFKC | Compatibility forms |
| `admin` and `аdmin` (Cyrillic a) | Different keys | Confusables are not merged by normalization |
| `An` and ` An ` | Different keys if untrimmed | Whitespace carries distinct semantics |
| `👩‍💻` | Per field profile | Multiple code points, one visual grapheme |
| `a\u200B` | Per field profile | Zero-width character |
| `ord_A1` and `ord_a1` | For opaque IDs: per separate contract | Do not reuse username key rules |

The `\uXXXX` notations in the table represent code points. When running tests, ensure you construct **actual Unicode strings**, rather than accidentally comparing literal backslash-`u` character sequences.

### Test All Three Data and Communication Layers

~~~text
POST /v1/users {"username":"Straße"} → 201 Created, id=usr_17
POST /v1/users {"username":"STRASSE"} → 409 Conflict in same tenant

GET /v1/users/usr_17 → 200, exact userId
GET /v1/users?username=STRASSE → returns usr_17 if API supports username lookup

Concurrent POST of both spellings → only one record created
~~~

Also verify:

- NFC/NFD data sent as UTF-8 in JSON and URIs.
- Proxies/gateways and backends do not decode or canonicalize paths using conflicting rules.
- Cache keys and search indexes do not return the wrong tenant or user.
- Upgrading Python/JavaScript/ICU does not alter golden vectors unexpectedly.
- Malformed Unicode, exceeded length limits, and forbidden characters produce stable error codes.

## 16. Case Study: Multilingual Usernames in a Multi-Tenant System

**Context:** A SaaS platform manages multiple organizations. `userId` is globally unique; `username` only needs uniqueness within each organization; `displayName` supports Vietnamese and many other languages. Frontend apps use JavaScript, the Identity Service uses Python, and the database uses SQL.

**Chosen policy:**

1. `userId` is server-issued and never changes when username changes.
2. `displayName` may be stored in NFC, never casefolded for display.
3. `username` uses canonical key **NFC → casefold → NFC**, without accent stripping or trimming.
4. Uniqueness is `(organizationId, usernameKey)` at the Identity Service.
5. All other services reference users via `userId`, never deriving username keys as foreign keys.
6. `201 Created` on success; `409 Conflict` on duplicate unique key; validation errors include clear codes and fields.
7. The API publishes character restrictions, length limits, and Unicode version handling policies.
8. Lookups and access control rely on trusted IDs/tenants, never display names.

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Identity API
    participant D as Database
    A->>S: POST username "Straße", tenant org_a
    S->>S: key = "strasse"
    S->>D: INSERT (org_a, strasse)
    D-->>S: Success
    S-->>A: 201 Created + userId usr_17
    B->>S: POST username "STRASSE", tenant org_a
    S->>S: key = "strasse"
    S->>D: INSERT (org_a, strasse)
    D-->>S: Unique conflict
    S-->>B: 409 Conflict
~~~

If B's request belongs to `org_b`, it can succeed under per-organization uniqueness. When a user renames themselves, all systems continue referencing `usr_17`; audit logs and permissions are never re-bound by matching display text.

## 17. Common Pitfalls and How to Fix Them

| Pitfall | Why It Is Wrong | Better Practice |
| --- | --- | --- |
| “UTF-8 gives visually identical strings the same bytes.” | UTF-8 only encodes code point sequences | Choose a normalization form per field |
| “NFC converts uppercase to lowercase.” | NFC only handles canonical equivalence | Define separate casefold/collation rules |
| “NFKC is always better than NFC.” | Merges certain compatibility characters | Use NFKC only when contract allows |
| “Lowercase works for all of Unicode.” | `ß`, sigma, and Turkish `I` have special rules | Use the right algorithm for the goal |
| “Case-insensitive means accent-insensitive.” | Two independent decisions | Separate case-insensitive and accent-insensitive |
| “Database collation syncs all systems automatically.” | Locale, ICU, and implementations can differ | Unified canonical key and testing |
| “Display name can serve as user ID.” | Names can collide and change | Use opaque IDs |
| “SELECT before INSERT prevents duplicates.” | Concurrent requests can pass the check | Unique constraint/transaction |
| “Casefold every string for simplicity.” | Corrupts SKUs, tokens, IDs, and signatures | Field-specific policy |
| “Entire email addresses are always case-insensitive.” | Local-part rules vary | Follow verified email policy |
| “Confusables are merged by NFC.” | Cross-script characters stay distinct | Check script/character profiles when needed |
| “maxLength always counts visible characters.” | Code points/bytes/graphemes differ | State the measurement unit explicitly |
| “Changing normalization won't break clients.” | Keys can collide and lookups change | Migration and version management |

## 18. String Field Design and Testing Checklist

- [ ] The role of each field is defined: display, identifier, search, business code, or secret.
- [ ] UTF-8/Unicode policy and invalid-string handling are documented.
- [ ] NFC/NFD/NFKC/NFKD or raw preservation is decided per field.
- [ ] Case-sensitive, ASCII-insensitive, Unicode casefold, and locale-sensitive rules are distinguished.
- [ ] Rules exist for accents, whitespace, zero-width characters, control characters, and scripts.
- [ ] Length unit (bytes, code points, or graphemes) is explicitly published.
- [ ] Uniqueness and tenant scope are enforced atomically at the authoritative data store.
- [ ] Clients do not convert display names into IDs or apply username rules to opaque IDs.
- [ ] Tokens, passwords, API keys, and signed payloads are never normalized contrary to protocol.
- [ ] Search matching/ranking is separated from identity equality.
- [ ] Appropriate `400`/`422`/`409` errors have stable codes without leaking sensitive data.
- [ ] Python, JavaScript, DB, and gateway are tested against shared golden test vectors.
- [ ] Concurrent duplicate creation and legacy data audits are tested before policy changes.
- [ ] Compatibility impacts of upgrading Unicode, ICU, or collation libraries are evaluated.
- [ ] OpenAPI/docs explain the algorithm, input–output examples, and server responsibilities.

## 19. Self-Practice

**Scenario 1.** System A allows creating both usernames `café` and `cafe\u0301` because it compares bytes. System B uses NFC. What is the risk?

**Hint:** B may see two equal keys and fail to sync. Never auto-merge accounts; resolve at the identity-owning service.

**Scenario 2.** Client uses `casefold()`, server uses `lower()`. For `Straße` and `STRASSE`, where do they diverge?

**Hint:** Casefold treats both as one key; simple lowercase may not. Share a contract algorithm and enforce a server-side unique constraint.

**Scenario 3.** A system switches from NFC to NFKC while codes `①` and `1` already exist. What can happen?

**Hint:** NFKC can merge them, causing collisions. Audit data and plan migration before rollout.

**Scenario 4.** Users type `ca phe` expecting to find `cà phê`. Should accents be stripped from usernames and product IDs too?

**Hint:** No. Build an accent-insensitive search analyzer, while keeping dedicated equality rules for IDs and usernames.

**Scenario 5.** A client lowercases `GET /orders/ord_A1` into `GET /orders/ord_a1`. Is a `404` result a backend bug?

**Hint:** Not necessarily. Opaque IDs can be case-sensitive; clients must never alter identifiers.

**Scenario 6.** Frontend limits names to 20 “characters”, yet the backend rejects a name with composite emoji even though the UI counted under 20. Why?

**Hint:** The UI may count graphemes while the backend counts code points or bytes. Align on the unit.

**Scenario 7.** Two concurrent requests create the same canonical username and both pass a pre-check SELECT. How to prevent duplicates?

**Hint:** Enforce a unique index/constraint at the authoritative DB; handle conflicts properly instead of relying on pre-checks alone.

## Takeaways

**Unicode defines code points, UTF-8 encodes them into bytes, normalization establishes equivalent representations, and case folding and collation define other comparison rules.** Visually identical strings may not share the same bytes; “case-insensitive” does not imply accent-insensitive; NFKC can introduce collisions; and visually spoofed characters are not resolved by NFC.

In integration APIs, set **per-field Unicode policies**, keep **resource IDs stable**, separate display keys from search/identity keys, enforce unique constraints at the data owner, and version algorithms. When these rules are documented, tested, and applied consistently across client–gateway–backend–database, systems never have to guess what a string means.
