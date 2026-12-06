# Strong ETags, Weak ETags, and Comparison Semantics

## 1. Scenario: One Version Token Serving Two Different Needs

In a REST API, clients commonly need to answer two questions:

1. **"Is the data I cached or already displayed still identical to the current representation?"** This is **cache revalidation**: if unchanged, there is no need to re-download the entire response.
2. **"Can I modify the resource based on the version I read without overwriting someone else's changes?"** This is **optimistic concurrency control**: if the resource has changed, the write must be rejected or the conflict resolved.

HTTP provides **conditional requests** using headers such as `ETag`, `If-None-Match`, and `If-Match` to solve both problems. Yet they **do not use the same comparison rules**. HTTP distinguishes **strong entity-tags** (strong ETags) and **weak entity-tags** (weak ETags), along with two operations: **strong comparison** and **weak comparison**.

For example, Alice and Bình both read an order:

~~~mermaid
sequenceDiagram
    participant A as Alice
    participant API as Order API
    participant DB as Database
    participant B as Bình
    A->>API: GET /v1/orders/o-42
    API->>DB: Read order version 7
    DB-->>API: total=100, version=7
    API-->>A: 200 + ETag "order-v7"
    B->>API: PATCH Order with If-Match "order-v7"
    API->>DB: Update to version 8
    API-->>B: 200 + ETag "order-v8"
    A->>API: PATCH Order with If-Match "order-v7"
    API-->>A: 412 Precondition Failed
~~~

If the API accepts Alice's update without checking the version, Bình's change can suffer a **lost update**. For public content, by contrast, a client might simply want to ask "has the article changed significantly?" to receive **304 Not Modified** and reuse its cached copy.

This lesson belongs to the **Conditionals and Concurrency** chapter of the **INTEGRATION_API_REST** module: designing REST APIs around clear resources, URIs, methods, status codes, and contracts; connecting caching, idempotency, authorization, error handling, OpenAPI, and testing with **Java/Spring** or an equivalent stack.

**Lesson objectives:** read/write syntactically valid ETags; distinguish strong/weak tags and comparison algorithms; use `If-Match` for conditional writes and `If-None-Match` for caching; handle `If-Range` and `304`/`412`/`428`; design validators per representation and variant; verify with realistic tests.

> **Remember:** An ETag is not a security lock, not proof of authorization, and not automatically a database version. It is a **validator of the selected representation**, issued by the server under the HTTP contract.

## 2. What Is an ETag? Syntax and Scope

### 2.1. Entity-Tag in Responses

A GET response may contain:

~~~http
GET /v1/articles/java-rest HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "article-rev-17"
Cache-Control: public, max-age=60

{"slug":"java-rest","title":"Designing REST APIs"}
~~~

The `ETag` header carries an **opaque tag** chosen by the server. Clients **must not interpret** the meaning of the string inside the quotes. It may be a version identifier, hash, release ID, or other token, provided it obeys the validator guarantees the server advertises.

Illustrative syntax:

~~~http
ETag: "v7"
ETag: "sha256-8dd1f3"
ETag: W/"article-semantic-rev-3"
~~~

In HTTP syntax:

- **Strong ETag**: `"v7"`, i.e., **without** the weak prefix.
- **Weak ETag**: `W/"v7"`, using **uppercase `W/`** before the entity-tag.
- The part inside double quotes is the **opaque tag**, and **only this string** is compared for matching; the `W/` prefix indicates **validator strength**.
- Double quotes are a **mandatory part of the syntax**, not decoration. `ETag: v7` is not valid entity-tag syntax.
- `ETag` is not synonymous with `Last-Modified`; both are validators, but they have different precision and semantics.

**Do not place** secrets such as access tokens, passwords, emails, or sensitive internal identifiers inside an entity-tag. Clients and proxies may record headers in logs; ETags are observable metadata.

### 2.2. Validator of a Representation, Not Merely a Row

A single URI may have multiple **representation variants** based on `Accept`, `Accept-Language`, `Content-Encoding`, API version, or permission scope. For example:

~~~http
GET /v1/help/articles/intro
Accept-Language: vi

HTTP/1.1 200 OK
Content-Language: vi
Vary: Accept-Language
ETag: "intro-vi-r9"
~~~

~~~http
GET /v1/help/articles/intro
Accept-Language: en

HTTP/1.1 200 OK
Content-Language: en
Vary: Accept-Language
ETag: "intro-en-r9"
~~~

These two representations differ in language and usually in bytes, so they **must not share the same strong validator** when representation content differs in a way a strong validator must distinguish. `Vary` tells caches which request fields participate in selecting a representation. Resource scope and selected representation also govern how preconditions are evaluated.

A `@Version` field on an entity is a **useful input** for generating an ETag, but it does not automatically guarantee a strong validator if the DTO also changes due to external data, serialization, permission-dependent links, or content encoding. The lesson revisits this in the design section.

## 3. How Do Strong and Weak Validators Differ?

### 3.1. Strong ETag

A **strong validator** carries strict guarantees so the server distinguishes observable representation data changes when transferring an entire representation; per HTTP semantics, it suits cases requiring precision, such as **checking write preconditions** and **combining partial responses**.

For example, the server issues:

~~~http
ETag: "article-17"
~~~

When the representation changes in a way that alters the GET representation data, the strong validator must be updated. A strong ETag **does not have to be a content hash**: the server may use a version token as long as it ensures the same tag is not accidentally reused for two different representations within the relevant comparison scope.

### 3.2. Weak ETag

A **weak validator** lets the server treat two representations as **semantically equivalent** for caching purposes, even when their bytes differ. Examples:

- HTML for the same article where whitespace or decorative markup changes.
- A list with secondary metadata that does not alter core content per application policy.
- The server cannot guarantee strong-validator precision yet still wants to support revalidation.

Example:

~~~http
ETag: W/"article-semantic-17"
~~~

**A weak ETag does not mean "unreliable" or "wrong."** It expresses a **relaxed definition of equivalence**: suitable for deciding whether a representation can be reused in many read/cache cases, yet **insufficient** as a strong validator for `If-Match` or `If-Range` entity-tags.

### 3.3. Comparison

| Criterion | Strong ETag | Weak ETag |
|---|---|---|
| Syntax | `"v7"` | `W/"v7"` |
| Guarantee on representation change | Must change whenever representation data changes per strong-validator rules | May remain unchanged across changes deemed semantically equivalent |
| GET revalidation via `If-None-Match` | Yes | Yes |
| Conditional updates via `If-Match` | Can match under strong comparison | **Does not** match under strong comparison |
| Used as entity-tag in `If-Range` | Valid when it is an appropriate strong validator | **Must not** send a weak entity-tag as `If-Range` |
| Combining partial representations | Suitable if other conditions hold | Insufficient to confirm byte ranges belong to the same representation |
| Generation example | Strict representation version or per-variant byte hash | Semantic version unchanged across acceptable variations |

**Do not assume** "hash = strong, version = weak": strong vs. weak capability depends on **upholding the validator's contract**, not the token-generation algorithm.

## 4. Two Entity-Tag Comparison Functions

Standard semantics in **RFC 9110** define **strong comparison** and **weak comparison**. This is the core of the lesson.

### 4.1. Strong Comparison

Two entity-tags **strongly match** if and only if:

1. **Neither has** the `W/` prefix.
2. Their **opaque tags are identical**, matched byte-for-byte per HTTP syntax.

If either side is weak, **strong comparison returns false**, even if the strings inside the quotes are identical.

### 4.2. Weak Comparison

Two entity-tags **weakly match** when their **opaque tags are identical**, **regardless** of whether either has the `W/` prefix. If the opaque tags differ, they do not match.

### 4.3. Truth Table

| Request Entity-Tag | Current ETag | Strong Comparison | Weak Comparison |
|---|---|---|---|
| `"v7"` | `"v7"` | **Match** | **Match** |
| `W/"v7"` | `"v7"` | **No** | **Match** |
| `"v7"` | `W/"v7"` | **No** | **Match** |
| `W/"v7"` | `W/"v7"` | **No** | **Match** |
| `"v7"` | `"v8"` | **No** | **No** |
| `W/"v7"` | `W/"v8"` | **No** | **No** |

**The deciding factor is not GET vs. PUT, but which conditional header is used.** `If-Match` uses strong comparison; `If-None-Match` uses weak comparison. `If-Range` with an entity-tag requires a strong validator and strong comparison.

### 4.4. Counter-Intuitive Example

Suppose:

~~~http
ETag: "order-v7"
~~~

The client sends:

~~~http
If-None-Match: W/"order-v7"
~~~

The `If-None-Match` condition **matches**, because it uses **weak comparison**. For an appropriate GET or HEAD, the server can return **304 Not Modified**.

However, if the client sends:

~~~http
If-Match: W/"order-v7"
~~~

The `If-Match` condition **does not match**, even though the current ETag is `"order-v7"`. For normal PATCH/PUT operations, the server **must not process the update as if the condition passed**; it typically responds with **412 Precondition Failed**, barring standard-permitted exceptions where the server determines the requested state change has already occurred.

### 4.5. Opaque Tags and Lists

The `If-Match` and `If-None-Match` fields can contain **a list of entity-tags** or the special value `*`. Clients must not slice strings assuming version numbers, e.g., comparing "v7 is greater than v6"; servers must also not use `String.contains("v7")` to check matches.

Example:

~~~http
If-None-Match: "v4", W/"v5", "v7"
If-Match: "v6", "v7"
If-None-Match: *
If-Match: *
~~~

In a list, the condition matches if **at least one member matches** under that header's comparison function. The asterisk `*` does not mean "any version string"; it **tests the presence/absence of a current representation of the target resource** with its own semantics, covered in the resource creation section.

## 5. If-None-Match: Cache Revalidation and 304 Responses

`If-None-Match` says: **"Process normally only if the current representation does not match any of the tags I listed."** The server evaluates the condition using **weak comparison**. Thus both strong and weak ETags sharing the same opaque tag can indicate that cached content **does not need to be re-downloaded**.

### 5.1. Conditional GET with a Strong ETag

First, the client fetches the document:

~~~http
GET /v1/help/articles/rest HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "rest-article-v12"
Cache-Control: public, max-age=60

{"slug":"rest","title":"HTTP và REST","body":"..."}
~~~

When the cached entry expires or the client needs to revalidate:

~~~http
GET /v1/help/articles/rest HTTP/1.1
If-None-Match: "rest-article-v12"

HTTP/1.1 304 Not Modified
ETag: "rest-article-v12"
Cache-Control: public, max-age=60
~~~

**304 has no response body** containing the article JSON. The client/cache reuses the stored representation and updates relevant metadata from the 304 response. Do not write a body like `{"status":"not_modified"}` under 304.

### 5.2. Conditional GET with a Weak ETag

The server issues:

~~~http
ETag: W/"rest-semantic-v12"
~~~

The client revalidates:

~~~http
GET /v1/help/articles/rest HTTP/1.1
If-None-Match: W/"rest-semantic-v12"
~~~

If the server judges the current representation still equivalent under the weak validator, it returns **304**, even if minor byte-level changes occurred. This makes sense when caches do not need to re-download the representation solely for server-deemed semantically equivalent variations.

**Consider business impact:** if the UI depends on a field whose changes the server treats as "insignificant," a weak ETag can leave users seeing an inappropriately stale copy. Weakness must be defined by **how clients consume the representation**, not merely to issue fewer ETag changes.

### 5.3. When If-None-Match Does Not Match

If the current ETag changes to `"rest-article-v13"` while the client still sends `If-None-Match: "rest-article-v12"`, the condition **succeeds** (no match). For a normal GET, the server returns **200 OK** with the new representation and ETag:

~~~http
HTTP/1.1 200 OK
ETag: "rest-article-v13"
Content-Type: application/json

{"slug":"rest","title":"HTTP và REST","body":"Updated version"}
~~~

### 5.4. GET/HEAD vs. Other Methods

When `If-None-Match` **matches**:

- For **GET or HEAD**, the typical conditional outcome is **304 Not Modified**.
- For **methods other than GET/HEAD** such as PUT, POST, or PATCH, the typical outcome is **412 Precondition Failed** if a current representation matches; the condition follows target resource semantics.

When there is no match, the request proceeds **if other conditions**, permissions, and state are valid. In other words, `If-None-Match` does not turn GET into a write or guarantee a successful response; it is simply a precondition.

### 5.5. When Does 304 Truly Save Work?

304 saves representation transfer bytes and often avoids serialization or body generation work. However, the server still needs enough information to determine **the selected representation, access permissions, and current validator**. A DB query or permission check may still be required; ETag does not make every conditional GET zero-cost.

If a cache entry is still **fresh** per `Cache-Control: max-age` and cache policy permits, the client/cache can reuse it without sending a request. When revalidation is needed, it sends the validator; **max-age** and ETag solve **two distinct aspects** of caching: how long a copy may be used directly and how to verify it afterward.

## 6. If-Match: Write Preconditions and Lost Update Control

`If-Match` says: **"Execute the request only if the current representation strongly matches at least one validator I listed."** It uses **strong comparison** because write operations must rely on the exact state the client expects, not loose semantic equivalence.

### 6.1. Conditional Update

The client reads the order:

~~~http
GET /v1/orders/o-42 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
ETag: "order-o42-v7"

{
  "id": "o-42",
  "status": "DRAFT",
  "note": "Giao buổi sáng",
  "version": 7
}
~~~

Then wants to update the note:

~~~http
PATCH /v1/orders/o-42 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "order-o42-v7"

{"note":"Giao buổi chiều"}

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-o42-v8"
Cache-Control: no-store

{
  "id":"o-42",
  "status":"DRAFT",
  "note":"Giao buổi chiều",
  "version":8
}
~~~

The condition is that **the current ETag of `/v1/orders/o-42` itself** still strongly matches the tag provided by the client. If someone else changed the note or status so the ETag became `"order-o42-v8"`, a request with `If-Match: "order-o42-v7"` is normally rejected:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.com/problems/precondition-failed",
  "title":"Precondition Failed",
  "status":412,
  "detail":"The resource has changed; please reload before updating."
}
~~~

**Never silently overwrite newer changes** just to return 200. The client should GET the new representation again, review the diff, and decide whether to send PATCH with the new validator.

### 6.2. A Weak ETag Cannot Substitute for a Strong Precondition

If the server returns `ETag: W/"order-o42-v7"`, the client **cannot turn it into a suitable validator for `If-Match` just by copying it**. Under strong comparison, a weak tag fails to match even with the same opaque tag. An API supporting optimistic concurrency with `If-Match` must issue a standards-compliant **strong validator**, rather than expecting clients to strip `W/`.

### 6.3. 412 Differs from 409 and 428

| Code | When Used | Example |
|---|---|---|
| **412 Precondition Failed** | A conditional HTTP header was sent, but the condition failed | `If-Match` differs from the current strong ETag |
| **428 Precondition Required** | The API requires a precondition, but the request omitted it | PATCH missing `If-Match` in an API enforcing preconditions |
| **409 Conflict** | The operation conflicts with business state or invariants | Order is already PAID so note cannot be edited; demoting the last OWNER |
| **400 Bad Request** | Request/header syntax violates contract | Malformed If-Match header or invalid JSON syntax |
| **403 Forbidden** | Principal knows the resource exists but lacks permission to act | Viewer only has GET permission, not PATCH |
| **404 Not Found** | Resource does not exist or may not be disclosed | Order belongs to another tenant under a hiding policy |

**Multiple failures can occur together**, for instance an unauthorized caller, stale `If-Match`, and an Order already in `PAID` state. The API must apply a **safe evaluation order**: do not leak information about forbidden resources via 412/409; HTTP preconditions are evaluated once the request is eligible to be processed under server semantics and policy. For an authorized resource, return 412 for a failed HTTP condition instead of silently running the write.

### 6.4. Locking or CAS at Write Time Is Required, Not Just ETag Checks Before Writing

A common implementation bug:

~~~text
SELECT version FROM orders WHERE id = :id;   # sees v7
if request If-Match == "v7":
    UPDATE orders SET note = :newNote;        # does not check version!
~~~

Between SELECT and UPDATE, another transaction can update the version to v8. Therefore, **conditional HTTP** must be combined with **atomic database write control**, such as:

~~~sql
UPDATE orders
SET note = :note,
    version = version + 1
WHERE id = :id
  AND tenant_id = :authenticatedTenantId
  AND version = :expectedVersion
  AND status = 'DRAFT';
~~~

If the updated row count is **1**, the CAS (*compare-and-swap*) operation succeeded. If **0**, look up within the same authorization scope to distinguish invisible/missing resource, failed precondition, and disallowed business state. For invariants spanning **multiple rows**, such as order totals or the last OWNER, checking a single row's version may be insufficient; transactions/locks matching the **aggregate boundary** are needed.

### 6.5. What If Data Changes While Version Does Not?

A field in the response computed from another table or from a permission policy might change without incrementing `orders` version. Then ETag `"order-o42-v7"` no longer strongly represents the **entire representation**. To keep validators accurate, design a token reflecting all observable changes, split out a sub-resource/representation with its own lifecycle, or compute a hash over the exact variant representation.

Never claim an ETag is strong merely because `"v7"` lacks `W/`; **the server must actually maintain the strong-validator invariant**.

## 7. If-None-Match: * and If-Match: *

The asterisk `*` is a special case, not a quoted entity-tag.

### 7.1. Creating a Resource Only If It Does Not Yet Exist

A client wants to create a resource at a specific URI without **overwriting** an existing resource:

~~~http
PUT /v1/users/u-123/preferences HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
If-None-Match: *

{"theme":"dark"}
~~~

If there is no current representation at the target URI, the condition passes; if PUT is allowed to create the resource, the server may return:

~~~http
HTTP/1.1 201 Created
Location: /v1/users/u-123/preferences
ETag: "preferences-v1"
~~~

If a current representation already exists, `If-None-Match: *` fails, so for a typical PUT the server returns **412 Precondition Failed**. This mechanism expresses **create-if-absent** in HTTP semantics.

**Note:** "no current representation" does not necessarily mean "no row in the DB" — a resource might be hidden, soft-deleted, or its URI reserved by policy. Creation permissions and URI reuse rules must still be checked. To guarantee two concurrent creation requests cannot both succeed, the backend needs a **unique constraint/transaction**.

### 7.2. If-Match: * Requires the Resource to Currently Exist

~~~http
DELETE /v1/users/u-123/preferences HTTP/1.1
If-Match: *
Authorization: Bearer <access-token>
~~~

The `If-Match: *` condition holds if the server has a current representation for the target resource. It is useful for **only-if-exists** operations; however, it **does not detect whether someone changed the content since it was read**. Thus `If-Match: *` **does not replace** a specific strong ETag like `If-Match: "preferences-v4"` when lost-update protection is needed.

An API enforcing "must supply a **specific version validator**" needs to clearly state that wildcards do not satisfy the product's lost-update policy, even though wildcards are valid HTTP syntax. Never interpret `*` as an ordinary strong entity-tag.

### 7.3. Comparing the Two Wildcards

| Header | When Resource Has a Current Representation | When No Representation Exists |
|---|---|---|
| `If-Match: *` | Condition succeeds | Condition fails |
| `If-None-Match: *` | Condition fails | Condition succeeds |

For example, with GET, `If-None-Match: *` when a representation exists typically yields **304**, whereas with PUT it yields **412** when the condition fails. The same header leads to different status codes depending on the HTTP method per standard rules.

## 8. If-Range and Partial Downloads: Why Weak ETags Are Insufficient

A client downloading a large file may pause mid-way and request a **Range** for the remaining bytes. If the file has changed, concatenating old and new parts produces corrupted content. The `If-Range` header lets the server decide to send a partial response only if the representation is still compatible.

### 8.1. When the Strong ETag Still Matches

A client has downloaded the first 1,000 bytes of a file with ETag `"file-a-v8"` and wants bytes 1000 onward:

~~~http
GET /v1/files/f-9/content HTTP/1.1
Range: bytes=1000-
If-Range: "file-a-v8"
~~~

If the strong validator still matches and the Range is satisfiable, the server can return:

~~~http
HTTP/1.1 206 Partial Content
ETag: "file-a-v8"
Content-Range: bytes 1000-4999/5000
Content-Length: 4000
Content-Type: application/octet-stream

<4000 bytes of data>
~~~

If the file's ETag has changed, `If-Range` fails and the server **ignores the Range**, returning the full representation with **200 OK** (assuming GET is valid and the resource exists). Do not use 412 for a normal `If-Range` mismatch. If the Range applies but is unsatisfiable, **416 Range Not Satisfiable** may be appropriate per Range semantics.

### 8.2. Weak ETags Must Not Be Used as If-Range

`If-Range` with an entity-tag requires a **strong validator**. Clients **must not send** `If-Range: W/"file-a-v8"`. Reason: two "semantically equivalent" representations may differ in bytes; splicing byte chunks requires stronger consistency than ordinary revalidation.

If the server lacks a strong validator for the file, the client can re-download the entire file or use another HTTP-supported valid mechanism. `If-Range` also supports an **HTTP-date** form, but the date condition must meet strong-validator requirements; do not carelessly use a one-second-resolution `Last-Modified` timestamp if it is not strong enough for the case.

### 8.3. Crucial Resource Boundary

Fetching `/v1/files/f-9/content` differs from GETting metadata at `/v1/files/f-9`. The ETag of the **JSON metadata** is not by default a strong ETag of the **file byte stream**. If the two resources can change independently, issue separate validators and only use `If-Range` from the representation of the **exact content URI** previously read.

## 9. HTTP Condition Evaluation Order and Relationship to Last-Modified

A request may contain multiple conditional headers. The server must not evaluate them arbitrarily in a way that violates semantics. **RFC 9110, Section 13.2** defines the evaluation order where applicable.

| Header | Comparison / Criterion | Primary Purpose |
|---|---|---|
| `If-Match` | **Strong** entity-tag comparison, or wildcard | Write only when expected representation still matches |
| `If-Unmodified-Since` | Compare modification time per HTTP-date semantics | Time-based conditional write when If-Match is absent |
| `If-None-Match` | **Weak** entity-tag comparison, or wildcard | Cache revalidation, create-if-absent |
| `If-Modified-Since` | Compare HTTP-date for GET/HEAD | Time-based revalidation when If-None-Match is absent |
| `If-Range` | Strong validator or qualifying date | Send Range if representation has not changed incompatibly |

### 9.1. Basic Precedence Rules

- If a request contains **`If-Match`**, `If-Unmodified-Since` must not be used to override its entity-tag condition.
- If a request contains **`If-None-Match`**, `If-Modified-Since` is ignored per HTTP rules; ETag is generally a more precise validator than modification time.
- `If-Range` relates to **Range** and is evaluated after other relevant preconditions; it is not a duplicate of `If-Match`.
- A matching precondition **does not grant permission** or turn an invalid method into a valid one.

### 9.2. Why Can Modification Time Be Weaker Than an ETag?

`Last-Modified` typically has **one-second** resolution in HTTP-date format. If a resource is modified **twice within the same second**, relying purely on time may fail to detect the newer write. For optimistic concurrency needing high accuracy, a strong ETag based on a reliable version/representation is usually more suitable.

A modification timestamp can qualify as a strong validator under certain standard-permitted conditions, but **never assume** every timestamp is strong. Rules around intervals and precision vary by clock source, server, data store, and usage requirements.

### 9.3. HEAD and Bodyless Responses

`HEAD` follows the same metadata-retrieval intent as GET but **has no response body**. Clients can send `If-None-Match` on HEAD and receive 304 when conditions match. The HTTP API must still check read authorization for the resource before allowing ETags or status codes to become a side channel leaking existence.

## 10. Generating and Maintaining Correct Validators on the Server

### 10.1. Strong ETag from Business Version

If the JSON response depends solely on the **Order entity and versioned fields**, the server can construct a tag:

~~~text
Order(id=o-42, version=7)
   -> ETag: "order-o42-json-v7"

After transaction updating note/quantity/status:
Order(id=o-42, version=8)
   -> ETag: "order-o42-json-v8"
~~~

Conditions for this tag to be **truly strong**:

- Every update changing observable representation data yields a new token.
- No update path bypasses incrementing version, including migrations, batch SQL, or worker tasks.
- Data from related tables, computed prices, permission-based links, or schema/serializer changes must be reflected in the validator strategy.
- Representation variants must not improperly share a strong tag when their bytes/representation data differ.
- Version wraparound must not reuse the same tag for a different state within the relevant scope.

For responses containing permission-dependent hypermedia links, an Order version alone **may not suffice**: a manager and an owner might both see Order version 7 while receiving different available actions. Compute the validator for the **actual representation** or opt out of conditional caching for such dynamic variants.

### 10.2. Strong ETag from Content

Another approach is hashing a deterministically generated representation, e.g.:

~~~text
strongTag = SHA-256(bytes-of-selected-representation)
ETag = quote(encode(strongTag))
~~~

Strong hashing is convenient for immutable objects or cached content. However:

- **Cost:** requires rendering/reading content or storing hashes; expensive on I/O/CPU for large files.
- **Variants:** gzip-encoded and identity data are distinct representations requiring corresponding strong validators.
- **Serialization:** field ordering, whitespace, formatted timestamps, schema, locale, and permission links can alter bytes.
- **Collision/security:** use a sufficiently strong algorithm, and never treat a hash as authorization or a digital signature.

Not every strong ETag must be SHA-256; the hashing algorithm is an **implementation choice**, whereas the strong-validator guarantee is an **HTTP contract**.

### 10.3. When Is a Weak ETag the Right Choice?

For a public page whose core content is unchanged while presentation changes, the server can issue:

~~~http
ETag: W/"help-article-semantic-v5"
~~~

If the application deliberately treats whitespace or minor presentation details as equivalent, it may leave the weak tag unchanged. Still, verify that **representation consumers** truly accept that equivalence. APIs returning charts, monetary amounts, legal terms, or security notices may not consider seemingly "minor" changes insignificant.

### 10.4. Content-Encoding Creates Important Variants

For example, the same document served with **identity** and **gzip**:

~~~http
HTTP/1.1 200 OK
Content-Encoding: gzip
Vary: Accept-Encoding
ETag: "article-gzip-v9"
~~~

~~~http
HTTP/1.1 200 OK
Vary: Accept-Encoding
ETag: "article-identity-v9"
~~~

**Do not reuse the same strong ETag for two representations with different bytes** when the strong validator must distinguish them to protect Range/cache integrity. If policy deems the two forms semantically equivalent, weak validators may share an appropriate opaque tag. Account for proxies/CDNs that compress or transform responses, altering bytes in transit.

Likewise, `Accept-Language`, `Accept`, serializer versions, and principal-specific fields must be considered when issuing validators. `Vary` tells caches which headers influence representation selection; it **does not automatically fix a misgenerated ETag**.

### 10.5. ETag Generation Mistakes to Avoid

| Mistake | Why It Is Problematic | Remediation |
|---|---|---|
| Issuing `ETag: W/"v7"` while relying on `If-Match` against lost updates | Weak tags fail strong comparison | Issue valid strong validators or choose another mechanism |
| Hashing only the resource ID | Content changes without ETag changing | Reflect version/representation data |
| Deriving tag from `updatedAt` rounded to seconds | Two updates in one second can get the same tag | Atomic version or strong representation hash |
| Ignoring relations/permission fields in the token | Representation changes while strong ETag stays constant | Compute per variant and displayed data |
| Using metadata ETag for file bytes | Range assembly can become inconsistent | Dedicated validator for content representation |
| Giving identical strong ETag to gzip and identity differing in bytes | Fails byte-identity guarantee | Variant-specific strong tags or weak tags where appropriate |
| Putting secrets/PII into opaque tags | Metadata leaks via responses/logs | Opaque tokens free of sensitive data |
| Assuming `@Version` alone solves all races | Aggregates can span multiple rows and side effects | Properly scoped CAS/transactions and invariant enforcement |
| Thinking ETag replaces unique constraints | Two clients can create the same new resource | Unique constraints and transactions for create-if-absent |

## 11. Caching, Security, and Tenant Scope

### 11.1. Conditional GET Does Not Bypass Authorization

A client may send an ETag obtained from another account. The server must not return **304** to confirm the existence of an out-of-scope resource. Authenticate, resolve the **authorized** resource/representation, and only then evaluate applicable preconditions.

Example:

~~~text
GET /v1/orders/o-42
Authorization: Bearer <tenant-b-token>
If-None-Match: "order-o42-v7"
~~~

If Order belongs exclusively to tenant-a and is hidden from tenant-b, the API per this lesson's policy returns a neutral **404 Not Found**. Never reveal "your tag matched" via 304 or an ETag response.

### 11.2. Cache-Control Must Match Data Sensitivity

| Resource | Recommended Policy | Notes |
|---|---|---|
| Public article with ETag | `Cache-Control: public, max-age=60` (example) | Serve from cache while fresh, revalidate via If-None-Match |
| Sensitive personal data | `Cache-Control: no-store` | Prevent caching info; ETag can still serve as a write precondition token |
| Private data allowing client-side caching | `Cache-Control: private, no-cache` | Private cache may store but must revalidate before reuse |
| Language-variant page | `Vary: Accept-Language` and per-representation validator | Prevent serving English copy to Vietnamese client |
| Gzip/identity content | `Vary: Accept-Encoding` and appropriate validator | Avoid mixing variants or corrupting Range assembly |

**no-cache does not mean "do not store"**: it requires successful revalidation before reusing a stored copy. **no-store** directs caches not to store the response per caching policy. For highly sensitive data, `no-store` is usually more predictable.

### 11.3. ETags and Permissions Can Change Independently

If responses vary by role, a permission change can alter links/actions in the body even though the Order itself was not modified. A strong ETag must reflect the new representation; when principals differ, shared caches must never serve the wrong variant.

`Vary: Authorization` alone cannot substitute for private cache design: CDNs differ in how they handle cache keys and credentials. Before enabling shared caching for principal-dependent data, thoroughly verify user/tenant/permission isolation, invalidation on role changes, and metadata protection.

### 11.4. Can ETags Act as User Tracking Tokens?

Because ETags can persist in caches for a long time, careless implementations can turn them into **tracking identifiers** across requests. Avoid generating per-user persistent ETags for common public content unnecessarily; never use ETags as session IDs. Apply appropriate cache policies, TTLs, and privacy controls, especially across third-party domains or sensitive apps.

## 12. Java/Spring: Implementing Conditional GET

Examples use **Java 17+, Spring Boot 3, Spring MVC**. Code snippets illustrate responsibility boundaries; imports, entities/repositories, services, security configuration, and application exceptions must be added to run as a complete project.

### 12.1. Semantically Accurate ETag Comparison Functions

First separate **header parsing** from **comparison rules**:

~~~java
record EntityTag(boolean weak, String opaque) {}

final class EntityTagComparison {
    private EntityTagComparison() {}

    static boolean strongEquals(EntityTag a, EntityTag b) {
        return !a.weak() && !b.weak()
            && a.opaque().equals(b.opaque());
    }

    static boolean weakEquals(EntityTag a, EntityTag b) {
        return a.opaque().equals(b.opaque());
    }
}
~~~

These two methods express the **comparison algorithm after successful parsing**. Never pass a raw header like `W/"v7"` or a list `"v5", "v7"` into `opaque()`; the parser must extract `W/`, quotes, and list members according to HTTP syntax.

A service might expose:

~~~java
interface HttpEntityTagConditions {
    // True If-None-Match semantics: list + wildcard + weak comparison.
    boolean ifNoneMatchMatches(
        String rawHeader,
        String currentEntityTag,
        boolean representationExists
    );

    // True If-Match semantics: list + wildcard + strong comparison.
    boolean ifMatchMatches(
        String rawHeader,
        String currentEntityTag,
        boolean representationExists
    );
}
~~~

This is an **illustrative interface for an RFC-compliant header processor**, not a built-in Spring class. In practice, prefer framework-provided and tested conditional request support; if implementing manually, parse quotes, lists, wildcards, and strong/weak flags properly. **Never use naive `split(",")`**, because valid opaque tags may contain commas inside quoted strings, and never use `String.contains` to match validators.

### 12.2. Public GET with a Weak ETag

Suppose a public article has a `semanticRevision`, and the backend deliberately treats minor presentation changes as equivalent:

~~~java
@RestController
@RequestMapping("/v1/help/articles")
class PublicArticleController {
    private final ArticleService articles;
    private final HttpEntityTagConditions conditions;

    PublicArticleController(
            ArticleService articles,
            HttpEntityTagConditions conditions) {
        this.articles = articles;
        this.conditions = conditions;
    }

    @GetMapping("/{slug}")
    ResponseEntity<ArticleDto> get(
            @PathVariable String slug,
            @RequestHeader(
                value = HttpHeaders.IF_NONE_MATCH,
                required = false
            ) String ifNoneMatch) {

        ArticleDto article = articles.findPublished(slug);
        String weakTag = "W/\"article-semantic-v"
            + article.semanticRevision() + "\"";
        CacheControl cache = CacheControl
            .maxAge(Duration.ofSeconds(60)).cachePublic();

        if (ifNoneMatch != null
                && conditions.ifNoneMatchMatches(
                    ifNoneMatch, weakTag, true
                )) {
            return ResponseEntity
                .status(HttpStatus.NOT_MODIFIED)
                .header(HttpHeaders.ETAG, weakTag)
                .cacheControl(cache)
                .build();
        }

        return ResponseEntity.ok()
            .header(HttpHeaders.ETAG, weakTag)
            .cacheControl(cache)
            .body(article);
    }
}
~~~

**`ArticleService.findPublished`** must confirm the article is publicly accessible before issuing an ETag. This example **does not support** `Accept-Language` or other variants; if added, `Vary` and variant-specific validators must be included. If supporting `If-Modified-Since` and other preconditions, use a standard conditional-request processor to avoid incorrect evaluation ordering.

Spring MVC provides conditional request helpers such as `WebRequest.checkNotModified(...)` in suitable contexts. Verify exact behavior for your framework version, especially with content negotiation and cache headers. The custom snippet above intentionally illustrates **If-None-Match** only, and does not claim to be a complete HTTP precondition processor.

### 12.3. Which Headers Should a 304 Response Include?

When returning 304, the server should include required metadata such as `Date`, `ETag`, `Cache-Control`, `Expires`, `Vary`, or `Content-Location` **when they are among the headers expected to appear under 304 and 200 rules**. Send no representation body; do not set `Content-Length` arbitrarily in conflict with the untransmitted content.

Example for the Vietnamese variant:

~~~http
HTTP/1.1 304 Not Modified
ETag: "help-vi-v9"
Cache-Control: public, max-age=60
Vary: Accept-Language
~~~

Caches use both `Vary` and the corresponding request cache key to reuse the right variant. If the resource is authorization-dependent, authentication and principal-based representation selection must complete **before** considering 304.

## 13. Java/Spring: PATCH with If-Match and CAS in a Transaction

The next example uses an **Order** with `@Version` and a PATCH endpoint updating only the `note` field. To illustrate core logic, assume the Order response contains only fields covered by the version and a single stable JSON representation. For representations depending on language, permissions, or other data sources, an expanded validator design is required.

### 13.1. Entity and Repository

~~~java
@Entity
@Table(name = "orders")
class OrderEntity {
    @Id
    private UUID id;

    @Column(nullable = false)
    private UUID tenantId;

    @Column(nullable = false)
    private String status;

    private String note;

    @Version
    private long version;

    // Getters/setters to be added per project.
}
~~~

~~~java
interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("""
        select o from OrderEntity o
        where o.id = :id and o.tenantId = :tenantId
        """)
    Optional<OrderEntity> findForUpdate(
        @Param("id") UUID id,
        @Param("tenantId") UUID tenantId
    );
}
~~~

The example uses a **pessimistic lock** during PATCH together with `@Version` for revision management. Another approach is optimistic-only `@Version` handling conflicts on flush, or `UPDATE ... WHERE version = expected`. **Both mechanisms need not be combined** in every application; choose based on load, contention level, and consistency boundaries.

### 13.2. Service Checking Permissions, State, and Validator

~~~java
record OrderUpdate(
    OrderDto value,
    String strongEtag
) {}

@Service
class OrderCommandService {
    private final OrderRepository repository;
    private final HttpEntityTagConditions conditions;
    private final EntityManager em;

    OrderCommandService(
            OrderRepository repository,
            HttpEntityTagConditions conditions,
            EntityManager em) {
        this.repository = repository;
        this.conditions = conditions;
        this.em = em;
    }

    @Transactional
    OrderUpdate changeNote(
            UUID orderId,
            Actor actor,
            String ifMatch,
            String newNote) {

        UUID tenantId = actor.validatedTenantId();
        OrderEntity order = repository
            .findForUpdate(orderId, tenantId)
            .orElseThrow(HiddenNotFoundException::new);

        requireCanUpdate(actor, order); // 403 if lacking permission

        if (ifMatch == null) {
            throw new PreconditionRequiredException(); // 428
        }
        String currentTag = strongOrderTag(order);
        if (!conditions.ifMatchMatches(ifMatch, currentTag, true)) {
            throw new PreconditionFailedException(); // 412
        }
        if (!"DRAFT".equals(order.getStatus())) {
            throw new OrderStateConflictException(); // 409
        }

        order.setNote(newNote);
        em.flush(); // Ensure @Version has been updated in the DB.

        return new OrderUpdate(
            toDto(order),
            strongOrderTag(order)
        );
    }

    private String strongOrderTag(OrderEntity order) {
        return "\"order-" + order.getId()
            + "-json-v" + order.getVersion() + "\"";
    }
}
~~~

`Actor`, `requireCanUpdate`, `toDto`, and the exceptions are assumed components. `validatedTenantId` must come from a verified identity; never trust a client-supplied tenant. `flush()` updates the version before building the ETag; the transaction must still commit successfully before the HTTP response is considered final.

**Limitations of the example:** if another operation alters the representation without incrementing Order's `@Version`, the validator above is no longer strong. Also, if policy mandates a **specific strong validator**, wildcard `If-Match: *` is insufficient against lost updates despite being valid HTTP; document and handle this policy explicitly. `HttpEntityTagConditions` is an RFC processing layer not implemented in this code; production implementations require a library/logic tested across the full grammar.

### 13.3. Controller Preserving HTTP Status and Headers

~~~java
@RestController
@RequestMapping("/v1/orders")
class OrderCommandController {
    private final OrderCommandService commands;
    private final ActorFactory actors;

    OrderCommandController(
            OrderCommandService commands,
            ActorFactory actors) {
        this.commands = commands;
        this.actors = actors;
    }

    @PatchMapping(
        path = "/{id}",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<OrderDto> changeNote(
            @PathVariable UUID id,
            @RequestHeader(
                value = HttpHeaders.IF_MATCH,
                required = false
            ) String ifMatch,
            @Valid @RequestBody ChangeOrderNoteRequest request,
            @AuthenticationPrincipal Jwt jwt) {

        Actor actor = actors.fromVerifiedJwt(jwt);
        OrderUpdate result = commands.changeNote(
            id, actor, ifMatch, request.note()
        );

        return ResponseEntity.ok()
            .header(HttpHeaders.ETAG, result.strongEtag())
            .cacheControl(CacheControl.noStore())
            .body(result.value());
    }
}
~~~

Here PATCH uses **`application/json` with a dedicated DTO** (`ChangeOrderNoteRequest`), without claiming JSON Merge Patch support. If using `application/merge-patch+json`, proper RFC 7396 null/delete semantics must be implemented. The API may return **204 No Content** if omitting the representation, in which case it may still include the new ETag with no body.

### 13.4. Mapping Errors to Problem Details

~~~java
@RestControllerAdvice
class ConditionalRequestProblemHandler {
    @ExceptionHandler(PreconditionRequiredException.class)
    ResponseEntity<ProblemDetail> missingPrecondition() {
        return problem(
            HttpStatus.PRECONDITION_REQUIRED,
            "A valid If-Match header is required."
        );
    }

    @ExceptionHandler(PreconditionFailedException.class)
    ResponseEntity<ProblemDetail> stalePrecondition() {
        return problem(
            HttpStatus.PRECONDITION_FAILED,
            "The resource version has changed."
        );
    }

    @ExceptionHandler(OrderStateConflictException.class)
    ResponseEntity<ProblemDetail> conflict() {
        return problem(
            HttpStatus.CONFLICT,
            "The order status does not allow updating."
        );
    }

    private ResponseEntity<ProblemDetail> problem(
            HttpStatus status, String message) {
        ProblemDetail detail =
            ProblemDetail.forStatusAndDetail(status, message);
        return ResponseEntity.status(status)
            .cacheControl(CacheControl.noStore())
            .body(detail);
    }
}
~~~

The default `ProblemDetail` body per **RFC 9457** uses `application/problem+json` when configured appropriately in Spring MVC. Add stable `type` and `code` fields so clients distinguish error types without parsing human-readable strings. Never expose SQL, another tenant's version, or hidden resource details in public responses.

## 14. Relationship to Idempotency, Retries, and HTTP Methods

ETags address **conditions on the current representation**, whereas **Idempotency-Key** typically answers **"is this the exact same business intent I sent earlier?"** They are related but **do not replace one another**.

### 14.1. When a PATCH Response Is Lost

Suppose a client sends:

~~~http
PATCH /v1/orders/o-42
If-Match: "order-o42-v7"
{"note":"Giao chiều"}
~~~

The server applies it successfully and increments version to v8, but the response is lost. The client retries the same PATCH with `If-Match: "order-o42-v7"`. The current condition **no longer matches**, and the client may receive **412**. This **is not necessarily a business error**: the first operation may have succeeded.

The client needs to **GET the state again**, verify whether the note changed as intended, or rely on an operation ID/idempotency key if supported by the contract to query the prior outcome. Never strip `If-Match` and resend the PATCH, as that could overwrite someone else's change.

### 14.2. Side-Effecting POSTs

A POST that creates a payment, approval, or new order does not become safely retryable simply because a related resource has an ETag. To prevent duplicates, use an **Idempotency-Key** scoped to principal/tenant/operation, persisting request fingerprints and outcomes durably. Combine transactional outbox, unique constraints, and reconciliation when external dependencies exist.

### 14.3. Idempotent PUT and DELETE Can Still Return 412

PUT and DELETE are **idempotent in intended effect**, yet a request with a stale precondition can still fail with 412 after the resource changes. **Idempotency does not promise every invocation returns the same status code.** With DELETE, if the first request deleted the resource and the response was lost, retrying with the old `If-Match` will normally not match; the client can query the state and consult the deletion contract.

### 14.4. 304 Is Not Used to Report Write Success

**304** is for conditional GET/HEAD when the representation need not be retransmitted. For PUT/PATCH/DELETE, a failed precondition typically yields **412**, not 304. Never return HTTP 200 with JSON `{"status":304}` instead of a genuine HTTP status code.

## 15. Describing the Contract in OpenAPI 3.1

OpenAPI informs clients **which headers to send, which representations carry validators, and which error codes can occur**. It does not enforce conditions in the database; the server must still uphold HTTP semantics.

### 15.1. Abbreviated OpenAPI Example

~~~yaml
openapi: 3.1.0
info:
  title: Conditional Orders API
  version: 1.0.0
paths:
  /v1/orders/{orderId}:
    parameters:
      - name: orderId
        in: path
        required: true
        schema:
          type: string
          format: uuid
    get:
      operationId: getOrder
      summary: Read order and representation strong ETag
      security:
        - bearerAuth: []
      parameters:
        - name: If-None-Match
          in: header
          required: false
          description: >
            List of entity-tags for revalidation using weak comparison.
            When matched on GET, may return 304 without body.
          schema:
            type: string
      responses:
        "200":
          description: Current Order representation
          headers:
            ETag:
              description: Strong validator for the selected representation
              schema:
                type: string
                example: '"order-o42-json-v7"'
            Cache-Control:
              schema:
                type: string
                example: no-store
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "304":
          description: Representation unchanged per If-None-Match, no body
          headers:
            ETag:
              schema:
                type: string
        "401":
          description: Missing or invalid authentication
          headers:
            WWW-Authenticate:
              schema:
                type: string
        "404":
          description: Order does not exist or may not be disclosed
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
    patch:
      operationId: changeOrderNote
      summary: Update note based on strong ETag read earlier
      security:
        - bearerAuth: []
      parameters:
        - name: If-Match
          in: header
          required: true
          description: >
            Specific strong entity-tag of the Order representation.
            API requires a specific version token to prevent lost updates.
          schema:
            type: string
            example: '"order-o42-json-v7"'
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [note]
              properties:
                note:
                  type: string
                  maxLength: 500
      responses:
        "200":
          description: Updated; returns new ETag
          headers:
            ETag:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "400":
          description: Malformed payload/header
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "401":
          description: Invalid authentication
        "403":
          description: Not authorized to update order
        "404":
          description: Order missing or not disclosed
        "409":
          description: Order state does not allow editing
        "412":
          description: If-Match does not match current strong validator
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "428":
          description: Missing mandatory If-Match precondition
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    Order:
      type: object
      required: [id, status, version]
      properties:
        id:
          type: string
          format: uuid
        status:
          type: string
          enum: [DRAFT, PAID, CANCELLED]
        note:
          type:
            - string
            - "null"
        version:
          type: integer
          format: int64
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
~~~

In the example, `orderId` uses a UUID to illustrate a real implementation; `o-42` in the explanatory prose is a short synthetic ID and **not a valid UUID**. When running demo code, seed data with real UUIDs or change the schema/DTO to match the chosen ID format.

### 15.2. Things OpenAPI Should Clarify in Prose

- Whether the returned **ETag is strong or weak**, and which representation variant scope it covers.
- When GET may return 304 and the related caching and `Vary` headers.
- Whether PATCH requires `If-Match`; whether **wildcards** satisfy the product's lost-update policy.
- Distinction between **412 on failed precondition**, **428 on missing precondition**, and **409 on conflicting business state**.
- Security policy: a caller from another tenant may receive a neutral 404 even when sending a valid ETag.
- Rules for **post-commit timeouts**: client re-reads state or uses an idempotency key/operation resource per contract.
- Resource creation conditions with `If-None-Match: *` if the API also supports create-only PUT.

**Declaring `required: true` for If-Match in OpenAPI** does not make Spring or the database enforce the precondition. Header handling, strong matching, and atomic updates must be implemented and tested for both missing and mismatched cases.

## 16. Testing HTTP and Concurrency

### 16.1. ETag Test Matrix

| Test | Current ETag / Input | Expectation |
|---|---|---|
| E01 | Initial GET, resource has data | **200**, syntactically valid ETag |
| E02 | GET `If-None-Match: "v7"`, current `"v7"` | **304**, no body |
| E03 | GET `If-None-Match: W/"v7"`, current `"v7"` | **304**, because weak comparison matches |
| E04 | GET `If-None-Match: "v7"`, current `W/"v7"` | **304**, because weak comparison matches |
| E05 | GET `If-None-Match: "v6"`, current `"v7"` | **200** and current representation |
| E06 | HEAD with matching `If-None-Match` | **304** or precondition status, **no body** |
| E07 | PATCH `If-Match: "v7"`, current `"v7"`, authorized | Update succeeds, new ETag |
| E08 | PATCH `If-Match: W/"v7"`, current `"v7"` | **412**, weak tag fails strong match |
| E09 | PATCH `If-Match: "v6"`, current `"v7"` | **412**, DB unchanged |
| E10 | PATCH omitting If-Match, API requires header | **428** |
| E11 | PUT `If-None-Match: *` when URI does not exist | **201** if creation succeeds |
| E12 | PUT `If-None-Match: *` when resource exists | **412**, no overwrite |
| E13 | DELETE `If-Match: *` when resource exists | Condition passes; method and permissions determine outcome |
| E14 | DELETE `If-Match: *` when resource is absent | Condition fails per appropriate HTTP semantics |
| E15 | GET Range + If-Range matching strong tag | **206** if Range valid and server supports it |
| E16 | GET Range + If-Range mismatched strong tag | Typically **full 200** |
| E17 | Do not send weak tag in If-Range | Client obeys rule; server tested if receiving invalid header |
| E18 | Two ETags with same opaque value, one weak, one strong | Strong **false**, weak **true** |
| E19 | ETag list containing one match | Header evaluated per strong/weak algorithm |
| E20 | ETag list with comma inside opaque tag | Parser does not split erroneously |
| E21 | Strong tags of gzip and identity with different bytes | No shared wrong validator; appropriate `Vary` |
| E22 | Principal changes, Order version unchanged but body/actions differ | Do not wrongly return 304 or serve another user's cache |
| E23 | Tenant B sends tenant A's validator | Do not leak Order A via 304/ETag |
| E24 | Two writers both using v7 | At most one update succeeds; consistent DB outcome |
| E25 | PATCH committed but response lost, client retries v7 | Client handles 412/re-reads; does not overwrite for "false success" |

**Do not test status codes alone.** Verify **new ETags, body/absence-of-body, database state, side-effect count, tenant permissions, and non-overwritten conditions**.

### 16.2. MockMvc Testing Conditional GET

Example assumes a fixture with a public article at `semanticRevision=7` and a controller properly handling `If-None-Match`:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class ArticleConditionalGetTest {
    @Autowired MockMvc mvc;

    @Test
    void weakIfNoneMatchCanMatchWeakCurrentTag() throws Exception {
        mvc.perform(get("/v1/help/articles/{slug}", "etag-guide")
                .header(HttpHeaders.IF_NONE_MATCH,
                    "W/\"article-semantic-v7\""))
            .andExpect(status().isNotModified())
            .andExpect(header().string(
                HttpHeaders.ETAG,
                "W/\"article-semantic-v7\""))
            .andExpect(content().string(""));
    }

    @Test
    void strongRequestTagAlsoWeakMatchesWeakCurrentTag()
            throws Exception {
        mvc.perform(get("/v1/help/articles/{slug}", "etag-guide")
                .header(HttpHeaders.IF_NONE_MATCH,
                    "\"article-semantic-v7\""))
            .andExpect(status().isNotModified())
            .andExpect(content().string(""));
    }

    @Test
    void differentIfNoneMatchReturnsNewRepresentation()
            throws Exception {
        mvc.perform(get("/v1/help/articles/{slug}", "etag-guide")
                .header(HttpHeaders.IF_NONE_MATCH,
                    "\"article-semantic-v6\""))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.semanticRevision").value(7));
    }
}
~~~

The test requires JUnit, Spring Test/MockMvc imports, header matchers, and fixtures, and assumes the public DTO exposes `semanticRevision` as tested. In production, the server might not expose that revision in the body; in that case tests should assert the ETag and representative fields.

### 16.3. MockMvc Testing Conditional Writes

Assume the test fixture creates an Order with a real UUID, valid tenant owner, and version 7:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderConditionalWriteTest {
    @Autowired MockMvc mvc;

    UUID orderId;
    String currentStrongTag;

    @Test
    void weakIfMatchDoesNotAllowUpdate() throws Exception {
        String weak = "W/" + currentStrongTag;
        mvc.perform(
                patch("/v1/orders/{id}", orderId)
                    .with(jwt().jwt(
                        j -> j.claim("tenant_id", "tenant-a")
                    ))
                    .header(HttpHeaders.IF_MATCH, weak)
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{\"note\":\"Giao trưa\"}")
            )
            .andExpect(status().isPreconditionFailed());

        // After test, verify DB still holds the old version and note.
    }

    @Test
    void missingIfMatchIsRejected() throws Exception {
        mvc.perform(
                patch("/v1/orders/{id}", orderId)
                    .with(jwt().jwt(
                        j -> j.claim("tenant_id", "tenant-a")
                    ))
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{\"note\":\"Giao trưa\"}")
            )
            .andExpect(status().isPreconditionRequired());
    }

    @Test
    void staleStrongIfMatchIsRejected() throws Exception {
        mvc.perform(
                patch("/v1/orders/{id}", orderId)
                    .with(jwt().jwt(
                        j -> j.claim("tenant_id", "tenant-a")
                    ))
                    .header(HttpHeaders.IF_MATCH,
                        "\"order-" + orderId + "-json-v6\"")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{\"note\":\"Giao trưa\"}")
            )
            .andExpect(status().isPreconditionFailed());
    }
}
~~~

`spring-security-test`'s `jwt()` constructs a mock principal **without verifying real token signature/issuer/audience**. The fixture must grant edit permission on the Order to the actor; if the actor lacks permission, 403 may trigger **before checking If-Match**, preventing the test from exercising 412/428. Separate integration security tests are needed for invalid credentials, other tenants, and expired tokens.

### 16.4. Concurrency Testing Against a Real Database

A sequential test ("PATCH v7 succeeds, next PATCH v7 returns 412") only proves version checking after one transaction completes. To catch a **lost update race**, you must:

1. Seed Order v7 and two actors authorized to edit it.
2. Launch **two near-simultaneous requests/transactions** both with `If-Match: "order-v7"`, using a barrier or transaction harness to increase collision likelihood.
3. Confirm both updates cannot commit as though both observed v7; transaction CAS/locking/`@Version` must resolve the race.
4. Check final version, written data, rollback, and absence of duplicate audit/outbox entries.
5. Repeat the test on a **production-like database engine**; in-memory databases differ in isolation/locking.

If using JDBC, test the affected row count of `UPDATE ... WHERE version=:expected`. If using JPA, test behavior at `flush/commit` and how stale updates map to appropriate errors **when the client sends a precondition**.

### 16.5. Testing Comparison Properties

With random opaque values and both weak/strong flags, verify invariants:

~~~text
strongEquals(a, b) is true only when:
  !a.weak && !b.weak && a.opaque == b.opaque

weakEquals(a, b) is true when:
  a.opaque == b.opaque

strongEquals(a, b) => weakEquals(a, b)
weakEquals(a, b) DOES NOT imply strongEquals(a, b)
~~~

Add parser tests for entity-tag lists, quotes, wildcards, malformed headers, and opaque tags containing commas. Never write tests built around naive comma-splitting that inadvertently validate a parser bug.

## 17. Practice Exercises and Reference Answers

### Exercise A — Strong or Weak Comparison?

Given the resource's current entity-tag `"order-v9"`, determine whether each request **matches** and its expected HTTP status assuming all other conditions (permissions, body, method) are valid:

| Request | Expected Outcome? |
|---|---|
| GET with `If-None-Match: "order-v9"` | ? |
| GET with `If-None-Match: W/"order-v9"` | ? |
| GET with `If-None-Match: "order-v8"` | ? |
| PATCH with `If-Match: "order-v9"` | ? |
| PATCH with `If-Match: W/"order-v9"` | ? |
| PATCH with `If-Match: "order-v8"` | ? |
| PATCH with `If-Match: *` | ? |
| PUT with `If-None-Match: *` | ? |

**Answers:**

| Request | Match Result | Expected Outcome |
|---|---|---|
| GET + `If-None-Match: "order-v9"` | Weak comparison **match** | **304**, no body |
| GET + `If-None-Match: W/"order-v9"` | Weak comparison **match** | **304**, no body |
| GET + `If-None-Match: "order-v8"` | **No match** | **200** with current representation |
| PATCH + `If-Match: "order-v9"` | Strong comparison **match** | Can update, returning **200/204** per contract |
| PATCH + `If-Match: W/"order-v9"` | Strong comparison **no match** | Typically **412** |
| PATCH + `If-Match: "order-v8"` | **No match** | Typically **412** |
| PATCH + `If-Match: *` | Resource exists, **condition holds** | Can update per HTTP; **does not prevent lost updates** via specific version |
| PUT + `If-None-Match: *` | Resource exists, **condition fails** | Typically **412** |

**Explanation:** `If-None-Match` uses weak comparison, so both weak and strong tags with the same opaque string match. `If-Match` uses strong comparison, so weak tags never match. Wildcards test existence, not version equality. When an API mandates a specific strong version policy, handle and document wildcards explicitly.

### Exercise B — Concurrent Transactions and Lost Response

Suppose Order v12 has `note="Giao sáng"`. Both clients A and B GET it:

~~~text
T1: A GET -> 200, ETag "order-v12", note="Giao sáng"
T2: B GET -> 200, ETag "order-v12", note="Giao sáng"
T3: A PATCH If-Match "order-v12" -> change note="Giao chiều"
T4: A commits version 13, but response is lost
T5: B PATCH If-Match "order-v12" -> wants note="Giao tối"
T6: A retries old request with If-Match "order-v12"
~~~

Questions:

1. At T5 and T6, what should the server do?
2. Can A conclude T3 PATCH failed merely because retry T6 returned 412?
3. If `note` is part of data used in invoice generation, should the client automatically retry without a precondition?

**Solution:** T5 and T6 typically return **412** because the current strong ETag is already v13. A **cannot** deduce T3 failed; the operation may have committed before the response was lost. A must GET again, confirm the state, or use an operation/idempotency key if offered by the contract; B must also GET again and resolve the conflict. Never drop `If-Match` just to "make the retry succeed": that can overwrite a valid edit, which is especially dangerous for invoice-affecting data.

### Exercise C — Validator of a Permission-Dependent JSON

An API returns:

~~~text
GET /v1/orders/o-7 by owner:
  body: {"status":"SUBMITTED","availableActions":["cancel"]}
  ETag: "order-v3"

GET /v1/orders/o-7 by manager:
  body: {"status":"SUBMITTED","availableActions":["approve"]}
  ETag: "order-v3"
~~~

**Question:** If the ETag is advertised as strong, is this design sound? What must caches do?

**Solution:** Two representations with **different content** sharing the same strong validator derived solely from the Order version is inappropriate if the system relies on that validator to distinguish representations. Issue validators tailored to permission variants and body-affecting inputs, or avoid shared/conditional caching for this type of representation. Permissions/tenants, cache keys, and `Cache-Control` must be isolated; 304 must never reuse old actions belonging to another principal. Authorization on command endpoints remains mandatory.

### Exercise D — Gzip and Resuming File Downloads

A server serves the same document in two forms:

~~~text
identity bytes: 5000 bytes
gzip bytes:     1700 bytes
ETag for both: "doc-v4"
~~~

A client has downloaded the start of the identity representation and wants to use `Range` + `If-Range`. What problem can arise?

**Solution:** Giving the same strong tag to two representations with different byte layouts risks splicing mismatched byte chunks during byte-range handling/caching, violating strong-validator precision per representation. Separate strong ETags are needed for identity and gzip along with `Vary: Accept-Encoding`, or another valid variant policy; `If-Range` must use the strong validator of the **exact representation being downloaded**. Weak ETags apply only to semantically equivalent revalidation scenarios, **not `If-Range` entity-tags**.

### Exercise E — Create Resource Only If Absent

Design `PUT /v1/users/u-77/preferences` strictly for **initial creation**, without overwriting existing preferences. Two clients send concurrently:

~~~http
PUT /v1/users/u-77/preferences
If-None-Match: *
Content-Type: application/json

{"theme":"dark"}
~~~

Questions:

1. What does the condition `If-None-Match: *` mean?
2. Is checking existence prior to INSERT via a separate SELECT sufficient?
3. If preferences already exist, which status code is appropriate?

**Solution:** The precondition permits the operation only when the URI **has no current representation**. Two concurrent requests can both observe "absent" before writing, so a **unique constraint + transaction** or atomic storage-level creation mechanism is required. If a representation already exists, a PUT whose condition fails typically returns **412 Precondition Failed** without modifying existing data. Ownership/tenant permissions and creation policies must still be verified.

### Exercise F — Implementing the Comparison Algorithm

Write two functions `strongEquals(a,b)` and `weakEquals(a,b)` after parsing an entity-tag into `(isWeak, opaqueTag)`. Prove:

1. If two tags **strongly match**, they necessarily **weakly match**.
2. Two tags that **weakly match** do not necessarily **strongly match**.
3. `W/"x"` and `"x"` weakly match but do not strongly match.

**Solution:** Refer to `EntityTagComparison` in Section 12. Strong equality requires neither tag to be weak and opaque values equal; weak equality requires only opaque values equal. Never strip the `W/` prefix unconditionally **before every comparison**, as doing so discards strength information.

## 18. Anti-Patterns to Avoid and Implementation Checklist

### 18.1. Common Anti-Patterns

| Anti-Pattern | Consequence | Remedy |
|---|---|---|
| Calling every ETag a "version" without distinguishing strong/weak | Clients send weak tags with If-Match and always fail | Document strength and use the right conditional header |
| Treating `W/"v7"` and `"v7"` as equal in `If-Match` | Breaks strong-comparison semantics | Weak tags never match `If-Match` |
| Treating `W/"v7"` and `"v7"` as different in `If-None-Match` | Misses 304 opportunities for equivalent representations | Weak comparison on opaque tag |
| Using `If-Match: *` to "prevent lost updates" | Checks existence only, not version | Require a specific strong entity-tag when OCC is needed |
| Using weak ETag with `If-Range` | Risk of splicing bytes across versions | Strong validator matching the content representation |
| Parsing tags with naive string equality or comma-splitting | Fails on valid tag lists or quoted commas | Parser following HTTP grammar |
| Building strong ETags from low-resolution timestamps | Two updates can reuse the same tag | CAS version or accurate representation hash |
| Hashing ID instead of body/version | Tag stays unchanged when content changes | Validator reflecting actual representation data |
| Checking If-Match in controller then executing unconditional UPDATE | Race still causes lost updates | CAS/`@Version`/locking within transaction |
| Sharing one strong ETag across byte-different representations | 304/cache/Range corruption | Variant-specific validators and `Vary` |
| Using JSON metadata ETag to resume file byte downloads | Range is not safely guarded | Validator scoped to content URI |
| Returning 304 to another tenant's GET when tag matches | Leaks resource existence and metadata | Authn/authz before validator evaluation |
| Using `Cache-Control: public` on principal-dependent responses | Risks serving another user's data or actions | `no-store`/`private` and verified cache keys |
| Assuming `no-cache` means "do not store" | Caches can still store and revalidate | Use `no-store` when storage must be prevented |
| Returning JSON body with 304 or 204 | Violates bodyless response semantics | Metadata headers only, no body |
| Returning 409 for every stale If-Match | Clients struggle to distinguish HTTP vs. business conflicts | 412 when HTTP precondition fails |
| Returning 412 for every business error | Conflates version with domain state | 409/422 when business invariants fail |
| Retrying PATCH without If-Match after 412 | Overwrites another user's update | GET again and resolve conflict |
| Assuming ETag prevents duplicate POST creations or payments | Side effects can repeat | Idempotency keys and durable result storage |
| Running only sequential tests, no concurrent DB tests | Misses transactional races | Parallel tests checking versions/side effects |

### 18.2. Pre-Release API Checklist

- [ ] Resource URIs and **representations** are clearly defined, including content negotiation and scope.
- [ ] Emitted ETags have **valid syntax** and are classified as **strong** or **weak**.
- [ ] Strong validators change properly whenever representations change per RFC obligations.
- [ ] Weak validators ignore only changes clients can accept as semantically equivalent.
- [ ] `If-Match` uses **strong comparison**; `If-None-Match` uses **weak comparison**.
- [ ] Parser properly supports entity-tag lists, quotes, opaque tags, `W/`, and `*`.
- [ ] Conditional GET/HEAD returns **304** with no body when appropriate; mismatched tags return the current representation.
- [ ] PUT/PATCH/DELETE preconditions are evaluated before side effects; **412** on unmet conditions.
- [ ] APIs mandating `If-Match` return **428** when absent; clearly distinguish 409/403/404 and validation errors.
- [ ] `If-None-Match: *` for create-if-absent uses unique constraints/transactions against races.
- [ ] `If-Match: *` is not mistaken for a specific version check.
- [ ] `If-Range` with entity-tags uses only strong validators of the exact byte representation.
- [ ] `@Version` or CAS/locks are enforced **at the write point**, not just in-memory tag checks.
- [ ] Multi-row aggregates or side effects have dedicated transactional/synchronization strategies.
- [ ] Responses varying by permission/tenant, gzip, language, media type, or dynamic links have matching validator/cache policies.
- [ ] `Vary` and `Cache-Control` are properly configured, preventing leaks across principals.
- [ ] ETags contain no tokens, secrets, or unnecessary tracking identifiers.
- [ ] Post-commit timeouts are handled by re-GETting state or using idempotency/operation resources.
- [ ] OpenAPI contract documents ETag, `If-Match`, `If-None-Match`, 304/412/428, and error codes.
- [ ] Tests cover strong/weak cross-comparisons, wildcards, stale writes, lost responses, Ranges, variants, and cross-tenant isolation.
- [ ] Metrics track 304 ratio, 412/428 counts, cache hit/revalidation, stale-write conflicts, and DB latency.

### 18.3. Technical References

- **RFC 9110 — HTTP Semantics:** `8.8` validator fields, `13` conditional requests, `15` status codes. [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110)
- **RFC 9111 — HTTP Caching:** cache freshness, revalidation, and cache processing. [RFC 9111](https://www.rfc-editor.org/rfc/rfc9111)
- **RFC 6585 — Additional HTTP Status Codes:** `428 Precondition Required`. [RFC 6585](https://www.rfc-editor.org/rfc/rfc6585)
- **RFC 9457 — Problem Details for HTTP APIs:** `application/problem+json` for precondition errors. [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457)
- **RFC 5789 — PATCH Method for HTTP:** partial update semantics. [RFC 5789](https://www.rfc-editor.org/rfc/rfc5789)
- **OpenAPI Specification 3.1:** header parameters, response metadata, security, and schemas. [OpenAPI 3.1](https://spec.openapis.org/oas/v3.1.0)
- **Spring Framework / Spring Data JPA:** verify `WebRequest.checkNotModified`, `ResponseEntity`, `@Version`, and version-specific behavior in your application.

**Conclusion:** Both strong and weak ETags are valuable, but they carry **different guarantees and comparison rules**. `If-None-Match` uses **weak comparison** for GET/cache revalidation; `If-Match` uses **strong comparison** to guard conditional writes; `If-Range` requires a validator strong enough for byte-range assembly. Correct design binds validators to the **actual representation**, checks permissions before disclosing state, and protects mutations with **CAS/transactions** at the point of write rather than header string comparisons alone.
