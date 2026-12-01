# Protecting Sensitive Data and Avoiding Data Leaks Through Key Names

## 1. Why can key names leak data too?

When discussing database security, most people think first about encrypting **values** stored in records. Yet in NoSQL systems, **the keys used to identify and route data** also show up in many places: query commands, application logs, admin tools, indexes, backups, monitoring telemetry, and error messages.

Consider a system using Redis to cache user profiles:

~~~text
# Do not name keys like this
profile:email:lan.nguyen@example.invalid
customer:phone:+84901234567
session:eyJhbGciOiJIUzI1NiJ9.example.signature
order:citizen-id:012345678901
~~~

Those strings expose email addresses, phone numbers, government IDs, or authentication credentials **right in the key name**, even if the underlying value is encrypted.

Any admin permitted to scan the keyspace, a query log entry, or an APM system that captures full key names can read that sensitive information. Worse still, for keys embedding session tokens or access credentials, anyone seeing the key sees an **active access secret**, not merely personal data.

A better design usually looks like:

~~~text
profile:v2:user:u_f4b2c7a1
customer:v2:user:u_7ea93d10
session:v2:2gxmI...<opaque digest>
order:v2:o_91c3a45f
~~~

These examples only illustrate structure; in real deployments, random IDs and digests should be sufficiently long, unpredictable, and safely generated. The core idea is that **key names describe the data category plus an opaque surrogate identifier that does not directly expose sensitive data**.

> Core principle: **Treat key names, partition keys, sort keys, and record identifiers as observable metadata**, and design them so they never carry unnecessary secrets or personal data.

## 2. What meanings does "key" have in NoSQL?

NoSQL engines cover multiple data models, so "key" does not always refer to the exact same construct.

| Concept | Example | Role | Risk if containing sensitive data |
|---|---|---|---|
| Key in a key–value store | Redis key `cache:user:42` | Looks up a value by key name | Exposed via keyspace scans, command logs, traces |
| Document ID | MongoDB `_id` | Identifies a document | Surfaces in APIs, logs, URLs, exports |
| Partition key | Cassandra `user_id`; DynamoDB `PK` | Determines partition or data group | Appears in queries, tables/indexes, logs, backups |
| Sort/clustering key | DynamoDB `SK`; Cassandra clustering column | Orders and locates records within a partition | Can encode sensitive timestamps, relationships, or business details |
| Secondary index key | Attribute indexed by GSI/LSI or secondary index | Supports alternative access paths | Sensitive info persists inside indexes, replicas, and query logs |
| Field name/path | `customer.email`, `profile.phone` | Describes document structure | Static field names are usually safe, yet dynamic values stuffed into field names leak data |

**Important distinction:** a "data key" in this lesson means a **key/identifier used to store and query data**. It is completely different from a **cryptographic key** used for encryption or HMAC. Cryptographic keys must stay secret and be managed separately—never placed into database key names.

Different engines use different names; what matters is inspecting **which values identify, distribute, query, and trace records**.

## 3. Types of information never to put directly in key names

### 3.1. Personally identifiable information (PII)

Common examples:

- Email addresses, phone numbers, home addresses, dates of birth.
- National ID numbers, personal tax IDs, bank account numbers.
- Full names paired with sensitive traits or histories.
- Medical records, health data, counseling histories.
- IP addresses or device identifiers when linkable to an individual in application context.

Improper examples:

~~~text
app:profile:email:lan.nguyen@example.invalid
app:orders:phone:+84901234567
app:health:patient:nguyen-van-a:diagnosis
~~~

Even if the value stored at those keys is empty, the key structure itself reveals facts about a person or data category.

### 3.2. Authentication secrets and access credentials

Strictly avoid embedding in key names:

- Passwords or password-reset codes.
- Bearer-style session IDs usable directly for authentication.
- Access tokens, refresh tokens, API keys.
- OTP codes, one-time verification codes.
- Private keys, secret keys, or encryption keys.

Examples:

~~~text
# Dangerous: anyone who can read keys sees authentication secrets
auth:session:<raw-access-token>
reset-password:<reset-token>
otp:+84901234567:382914
api-key:<raw-api-key>:usage
~~~

Several of these can leak via operational diagnostics because tools routinely treat keys as troubleshooting metadata. Never treat key metadata as a secrets vault.

### 3.3. Confidential business attributes

Personal data is not the only thing worth protecting. Key names such as:

~~~text
salary:employee-name:amount
customer:company-x:contract-price
fraud:account-123:high-risk
treatment:patient-456:oncology
~~~

reveal salaries, client relationships, risk flags, or sensitive medical contexts even without exposing the record body.

**Namespace names also reveal semantics.** A prefix like `fraud:high-risk:` discloses that an entity is flagged for fraud whenever the ID can be linked back to a real person. For high-sensitivity domains, evaluate both namespace naming and who can observe it.

## 4. Through what channels can key names leak?

### 4.1. Admin tools and enumeration commands

In Redis, authorized tools can list the keyspace or watch live commands. Using `SCAN` returns raw key names to administrative consoles. Monitoring commands like `MONITOR` can capture commands and arguments depending on deployment, ACLs, and configuration.

An operator inspecting cache usage usually needs **counts, memory footprints, or key groups**—not raw emails or tokens embedded in key names.

### 4.2. Application logs and error messages

A seemingly harmless log line:

~~~java
logger.warn("Cache miss for key {}", redisKey);
~~~

pushes the full key name into centralized logging platforms. If the key contains an email or session token, sensitive data is copied into another system with separate access controls, retention windows, and backups.

The same happens when exception messages, stack traces, or crash reports include raw query commands and arguments.

### 4.3. Tracing, APM, and metrics

Observability platforms often auto-capture query strings, statements, span attributes, tags, or resource names.

Examples to avoid:

~~~text
metric: cache_lookup_total{key="profile:email:lan.nguyen@example.invalid"}
trace:  db.redis.key = "session:<raw-token>"
log:    "GET customer:phone:+84901234567"
~~~

Beyond leaking data, metric labels like `key` varying per user cause **high cardinality**, exploding time-series counts and spiking observability memory, storage, and cost.

Log aggregated attributes instead:

~~~text
cache_lookup_total{namespace="profile",result="miss"}
cache_lookup_total{namespace="session",result="hit"}
db_operation_duration{operation="GET",namespace="profile"}
~~~

### 4.4. Backups, replicas, and test environments

Key names and identifier values end up inside:

- Snapshots, backups, and restores of Redis or NoSQL clusters.
- Data copies restored into staging/test environments.
- Data exports for analytics.
- Replication streams, change streams, or sync pipelines.
- Incident dumps captured for troubleshooting.

Even when production databases lock down access tightly, copies and logs often linger elsewhere longer than expected. Before copying production datasets to lower environments, apply **anonymization, pseudonymization, and sensitive-data scrubbing** to both keys and values.

### 4.5. APIs, URLs, and inter-service messages

Some apps expose database keys directly in URLs or cache endpoints:

~~~text
GET /profiles/email:lan.nguyen@example.invalid
GET /cache/session:<raw-token>
~~~

URLs end up in access logs, browser histories, analytics tools, proxies, and monitoring systems. Replacing database keys with safe public identifiers resolved server-side is far safer.

Never pass keys containing sensitive info to downstream systems that have no business needing that data.

## 5. Designing keys with opaque surrogate IDs

### 5.1. Use internal identifiers instead of business values

Suppose a user registers with `lan.nguyen@example.invalid`.

Direct storage:

~~~text
# Avoid
user:email:lan.nguyen@example.invalid:profile
~~~

Identifier-based storage:

~~~text
# Better design pattern
user:v1:u_8e47af59d61b4f59b890a4b6207d9832:profile
~~~

Accounts can carry an internal ID independent of email, name, or phone number. When email changes, the user ID stays constant, and profile updates do not require migrating keys built from the old email.

Benefits of internal identifiers:

1. Never directly expose emails or phone numbers.
2. Independent of mutable user attributes.
3. Avoids special-character escaping bugs in key names.
4. Simplifies namespacing and storage evolution.
5. Reduces correlation of users to external identities if keys leak.

### 5.2. How should IDs be generated?

Depending on needs:

- **UUID version 4:** random-bit ID suited when you need unpredictable codes containing no personal data.
- **CSPRNG random tokens:** suited when high-entropy secrets are required, such as session or recovery tokens.
- **ULID or UUID version 7:** useful for roughly time-ordered IDs, though embedded timestamps leak approximate creation time—weigh carefully if timing itself is sensitive.
- **Sequential IDs:** compact and easy to implement, yet expose creation order and object volume. Unsuitable when relying on unpredictability.

Java example using UUID v4:

~~~java
import java.util.UUID;

public class UserIdGenerator {
    public static String newUserId() {
        return "u_" + UUID.randomUUID().toString().replace("-", "");
    }
}
~~~

Randomly generated IDs **never replace access control**. Knowing or guessing an ID must never imply permission to read the record. Servers must still authenticate callers and enforce permissions for the right tenant, organization, and resource.

### 5.3. Key structure conventions

A manageable key format might look like:

~~~text
<application>:<version>:<namespace>:<non-sensitive-identifier>
~~~

Examples:

~~~text
shop:v2:profile:u_8e47af59d61b4f59b890a4b6207d9832
shop:v2:cart:u_8e47af59d61b4f59b890a4b6207d9832
shop:v2:order:o_e77db3a24c7844f99a70d6c7393e63a6
shop:v2:tenant:t_7b3d99a2:user:u_8e47af59d61b4f59b890a4b6207d9832
~~~

Component roles:

| Component | Purpose | Notes |
|---|---|---|
| `shop` | Identifies application | Avoids leaking customer details |
| `v2` | Key format version | Aids structural evolution |
| `profile`/`cart`/`order` | Data classification | Use only when the namespace itself does not reveal overly sensitive traits |
| `u_...`/`o_...` | Internal identifier | Free of emails, phone numbers, or tokens |
| `tenant:t_...` | Tenant scope | Uses internal tenant ID; authorization checks still mandatory |

Some systems rely on special characters like colons, hashes, or braces to structure keys. Restrict ID alphabets (e.g., UUID hex or URL-safe Base64URL) and sanitize/validate any external segments to prevent prefix collisions.

**Never blindly concatenate raw user input into keys** when strings might contain delimiters, wildcards, or private data. Prefer validated, normalized internal identifiers.

## 6. What if lookup by email or phone number is strictly required?

Many workflows must look up users by email or phone—such as login or finding an account for notifications. The challenge is supporting fast lookups without putting raw values directly into primary key names.

Two primary approaches exist.

### 6.1. Preferred approach: separate the lookup table/index from primary data keys

Store profiles under a random `user_id`:

~~~text
profile:u_8e47af59...
~~~

Keep source records or email lookup indexes in a tightly access-controlled store. Once `user_id` is resolved, all further accesses use the internal ID.

This curbs PII duplication across myriad cache keys. Still, **the primary email index itself remains PII** and requires access controls, appropriate encryption, retention, auditing, and data governance.

### 6.2. When a deterministic lookup key is required: use keyed HMAC

If the app genuinely needs the same email to map deterministically to the same key, compute a **deterministic pseudonym** from the normalized email using HMAC:

~~~text
real email       -> normalize per business rules
                 -> HMAC-SHA-256 with application secret
                 -> Base64URL encoding
                 -> lookup:email:v1:<digest>
~~~

HMAC-SHA-256 combines a **secret key** with the input to emit a fixed-length digest. Without the secret, an outsider observing Redis key names cannot easily test a dictionary of candidate emails by recomputing digests.

This differs fundamentally from unkeyed SHA-256:

~~~text
# Insufficient if inputs are guessable emails/phone numbers
lookup:email:SHA256("lan.nguyen@example.invalid")
~~~

Emails and phone numbers inhabit guessable spaces, letting attackers precompute hashes over candidate lists and match them. **Base64, URL encoding, or unkeyed SHA-256 are not reliable ways to hide PII** in these scenarios.

HMAC remains **pseudonymization**, not absolute anonymization. Anyone holding the secret or able to invoke the HMAC oracle on arbitrary inputs can probe candidates. Therefore, protect both the secret and access to lookup endpoints.

### 6.3. Java example deriving key names with HMAC

This example uses standard JDK APIs with a secret **injected from a secrets manager**. It separates namespaces for email lookups and sessions.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SafeNoSqlKeys {
    private static final SecureRandom RANDOM = new SecureRandom();

    private SafeNoSqlKeys() {}

    // Generate a random 256-bit bearer token to send to the client over a secure channel.
    public static String newSessionToken() {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }

    // canonicalEmail must already be normalized according to product rules.
    public static String emailLookupKey(
            String canonicalEmail,
            byte[] hmacSecret) throws GeneralSecurityException {
        return "lookup:email:v1:"
                + hmacDigest("email-lookup:v1", canonicalEmail, hmacSecret);
    }

    // Never use a raw bearer token as a storage key name.
    public static String sessionStorageKey(
            String bearerToken,
            byte[] hmacSecret) throws GeneralSecurityException {
        return "session:v1:"
                + hmacDigest("session-storage:v1", bearerToken, hmacSecret);
    }

    private static String hmacDigest(
            String purpose,
            String input,
            byte[] secret) throws GeneralSecurityException {

        if (input == null || input.isEmpty()
                || secret == null || secret.length < 32) {
            throw new IllegalArgumentException("Invalid HMAC input or key");
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));

        // Separate usage purposes to prevent collisions across namespaces.
        mac.update(purpose.getBytes(StandardCharsets.UTF_8));
        mac.update((byte) 0);
        byte[] digest = mac.doFinal(input.getBytes(StandardCharsets.UTF_8));

        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(digest);
    }
}
~~~

Best practices for using this properly:

1. Load `hmacSecret` from a secrets manager or equivalent vault—never hard-code it in source or commit it to Git.
2. Generate high-entropy random secrets; checking `length >= 32` verifies byte length only, **not actual secret entropy**.
3. Define stable canonicalization rules. For emails, do not blindly lowercase the local-part unless product policy specifies it; faulty normalization can merge distinct addresses or break lookups.
4. For phone numbers, normalize to an accepted standard (such as E.164 where appropriate) rather than stripping characters ad hoc and guessing country codes.
5. Use distinct namespaces/purposes for email lookups, sessions, recovery tokens, external IDs, and separate systems.
6. Plan secret rotation, tagging records with version or non-secret key IDs and managing transition windows.
7. Never log raw input emails, user-linked digests, or secrets without explicit justification and controls.

**Why separate purposes?** If the same string appears in two domains under the same hashing formula, identical digests allow cross-linking records across tables. Domain-separating the HMAC input mitigates cross-domain correlation.

### 6.4. Considerations when rotating HMAC secrets

Records keyed under an old secret will not be found using a new secret. Run a structured rotation plan:

- Embed version tags (`v1`/`v2`) or non-secret key IDs into the namespace.
- During transition, write using the new key version while reads can fall back across still-valid versions per policy.
- Migrate or refresh durable records; for TTL-backed caches, let legacy entries expire naturally if acceptable.
- Monitor migration progress and retire the old secret once zero dependencies remain.
- Prepare an incident response plan for compromised secrets, including revoking affected sessions/tokens.

Never rotate a secret automatically while assuming existing keyed lookups keep working seamlessly.

## 7. Session tokens, OTPs, and recovery tokens: special cases

### 7.1. Session tokens are authentication secrets

A session token grants direct account access. Anyone obtaining an active token can impersonate that session depending on auth mechanics.

Avoid:

~~~text
# The Redis key name itself is the token
session:<raw-session-token> -> {"userId":"u_42"}
~~~

Prefer:

~~~text
# Client-side token generated with strong randomness
token = <random 256-bit bearer token>

# Storage key derived via HMAC with server secret
session:v1:<HMAC(secret, token)> -> {"userId":"u_42"}
~~~

Send the token to the client over a secure channel—such as a cookie flagged `Secure`, `HttpOnly`, and `SameSite` per app needs. Upon receiving the token, the server recomputes the HMAC to fetch the session. The raw token never appears in the key.

Another option for **high-entropy random** bearer tokens is storing a strong cryptographic hash digest; HMAC adds server-side secret keying and domain separation. Never apply "unkeyed hash is good enough" reasoning to guessable inputs like emails or short OTP codes.

### 7.2. Short OTPs should never appear in key names

A 6-digit OTP has only one million combinations before rate limits apply. Putting an OTP in a key name leaks the code outright; an unkeyed hash alone is likewise easily brute-forced.

Better design pattern:

~~~text
otp:v1:<opaque-challenge-id> ->
    {
      "userId": "<opaque-user-id>",
      "verificationDigest": "<server-keyed digest of OTP>",
      "expiresAt": "...",
      "attemptsRemaining": 3
    }
~~~

Combine short TTLs, attempt limits, online brute-force protections, single-use invalidation, and strict verification lifecycle controls. Renaming the key alone does not secure OTPs.

### 7.3. Access tokens and JWTs leak substantial metadata

Putting an entire JWT into a key pushes it into logs, traces, and backups. JWT payloads are also readable in plaintext when signed (JWS) rather than encrypted (JWE). Use random IDs or opaque digests in keys, and strip raw tokens from telemetry.

## 8. Data encryption does not automatically fix key-name leaks

Separate the protection layers:

| Control | What it protects | What it does NOT automatically protect |
|---|---|---|
| TLS in transit | Protects network traffic against eavesdropping when properly configured | Logs, traces, or keyspaces inspected by authorized viewers |
| Storage/disk encryption | Protects data at rest within the encryption threat model | Key names visible in plaintext once DB decrypts and serves queries |
| Field-level encryption | Hides field payloads from readers lacking decryption keys | Key names that still embed emails or tokens |
| Random IDs or HMAC keys | Prevents PII leaks via identifiers and key names | Sensitive record values, access control, auxiliary metadata |
| ACLs, RBAC, and auditing | Restricts who can view/read/write data | Key-name leaks pushed into broadly shared logs |
| Log masking/redaction | Reduces sensitive copies entering observability | Primary records/keys if they themselves contain PII |

For instance, encrypting a profile payload:

~~~text
profile:email:lan.nguyen@example.invalid -> <encrypted profile>
~~~

still leaks the email on the left side. By contrast:

~~~text
profile:v2:u_8e47af59... -> <encrypted profile>
~~~

eliminates key-name leakage, while decrypted values still demand strict access controls.

**Defense in depth:** combine safe identifiers, least-privilege access, transport and storage encryption, log redaction, and payload protection matched to your threat model.

## 9. Engine-specific NoSQL considerations

### 9.1. Redis and key–value stores

Redis places key names directly inside `GET`, `SET`, `DEL`, `EXPIRE`, and `SCAN` commands.

~~~text
# Avoid
GET user:email:lan.nguyen@example.invalid
GET session:<raw-token>

# Recommended under proper design
GET user:v2:u_8e47af59d61b4f59b890a4b6207d9832
GET session:v1:<opaque-digest>
~~~

Key points to watch:

- Admin keyspace browsing exposes key names.
- Slow-logs, monitors, or keyspace notifications can capture key names depending on settings and privileges.
- RDB/AOF snapshots and backups retain keys needing equivalent protection.
- Redis ACLs and network rules should restrict commands and allowed key namespaces per service account.
- Cache/session TTLs must match data lifecycles; TTL expiration does not wipe historical logs or backups.
- Never let raw user input construct key names or scan patterns that could escape namespace boundaries.

Restricting keyspace inspection and admin commands remains essential even when keys are pseudonymized.

### 9.2. MongoDB and document IDs

In MongoDB, `_id` is the document identifier. Using email as `_id`:

~~~json
{
  "_id": "lan.nguyen@example.invalid",
  "displayName": "Lan"
}
~~~

embeds email into the identifier field. Whenever APIs return `_id`, slow queries log, or collections export, that PII propagates.

Instead, use:

~~~json
{
  "_id": "u_8e47af59d61b4f59b890a4b6207d9832",
  "email": "lan.nguyen@example.invalid",
  "displayName": "Lan"
}
~~~

`email` remains PII and still needs protection. The gain is that document identifiers no longer leak email and remain stable across email changes. Any suitable generated ID works—UUIDs are not strictly mandatory if your database/app uses another strong format.

If querying by email still requires an index, review field-level permissions, encryption, index storage, and query logging risks. Never assume changing `_id` to a UUID alone secures the `email` field.

### 9.3. DynamoDB: partition keys, sort keys, and GSIs

In DynamoDB, partition key and sort key values are item attributes. They appear in query expressions, streams, exports, and secondary indexes.

Avoid modeling:

~~~text
PK = USER#lan.nguyen@example.invalid
SK = PROFILE
~~~

Use instead:

~~~text
PK = USER#u_8e47af59d61b4f59b890a4b6207d9832
SK = PROFILE
~~~

To support email lookups, maintain a dedicated GSI or lookup table keyed by an HMAC pseudonym if it fits your queries. Protect the underlying source data, handle email updates cleanly, and restrict who can invoke the lookup.

Audit **secondary index keys**, not just base tables. Stripping PII from the base primary key while leaving raw email as a GSI partition key still leaves an exposure surface.

### 9.4. Cassandra: partition keys and clustering keys

In Apache Cassandra, partition keys govern record placement. Example:

~~~sql
CREATE TABLE events_by_user_day (
    tenant_id text,
    user_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((tenant_id, user_id, event_day), occurred_at, event_id)
);
~~~

Here `tenant_id` and `user_id` are clean internal IDs, and `event_day` supports per-day queries. Substituting email or national ID for `user_id` puts sensitive data into keys, queries, and monitoring surfaces.

Never blindly hash every partition key just to hide values: **partition keys directly dictate load distribution and supported query shapes**. Balance privacy alongside lookup paths, routing, pagination, and data skew.

### 9.5. Dynamic field names and nested keys

In document databases or Redis hashes, some designs use user data as attribute names:

~~~json
{
  "scoresByEmail": {
    "lan.nguyen@example.invalid": 85
  }
}
~~~

Even outside the primary key, the email entered a **field name** and can leak into schema logs, field statistics, or exports.

Alternative layout:

~~~json
{
  "scores": [
    {
      "userId": "u_8e47af59d61b4f59b890a4b6207d9832",
      "score": 85
    }
  ]
}
~~~

Choosing arrays, maps, or separate collections depends on query shapes and document sizes, yet keeping PII out of field names remains a sound rule.

## 10. Keeping key names safe yet operable

Completely unstructured keys make debugging and TTL management painful; overly descriptive keys risk leaking secrets. Balance both with **stable namespaces + opaque IDs**.

Examples:

~~~text
app:v3:session:<opaque-token-lookup>
app:v3:profile:<opaque-user-id>
app:v3:cart:<opaque-user-id>
app:v3:order:<opaque-order-id>
app:v3:rate-limit:<opaque-principal-id>
~~~

Operators can tell whether a key belongs to sessions, profiles, or orders without ever seeing user emails or phone numbers.

Operational practices that help:

- Encode data types via namespaces rather than personal details.
- Record metrics by namespace and operation, never per individual key.
- To trace a request, use a per-request/session random correlation ID with controlled lookup access.
- Keep mappings from internal IDs back to real entities inside an access-controlled authoritative service.
- Define explicit retention windows and access ACLs for logs and backups.
- Restrict full-keyspace scans, bulk exports, and raw payload reads.
- When debugging PII-related incidents, use audited, permission-checked admin tools instead of enabling raw key logging.

Remember that **opaque IDs can still act as indirect identifiers** when shared across systems or resolvable via a mapping table. Never automatically treat an ID as public just because it lacks letters from an email address.

## 11. Logs and observability: what to record so you can still debug?

### 11.1. Replace sensitive values with aggregate attributes

Example cache read:

~~~java
// Avoid, because the key name may contain sensitive information
logger.debug("cache GET key={}", key);

// Better: log operation type and outcome, not the raw key
logger.debug("cache read namespace={} hit={}", "profile", cacheHit);
~~~

You can include `durationMs`, `errorCode`, `retryCount`, `nodeRole`, or `tenantTier` after reviewing their privacy impact and cardinality.

Never log full tokens inside exceptions, traces, events, or tags. When libraries auto-instrument database calls, verify argument-redaction settings; skipping explicit `logger` calls in app code does not prevent drivers or APM agents from capturing raw arguments.

### 11.2. Hashing in logs does not automatically anonymize data

Someone might suggest:

~~~text
log_key = SHA256(email)
~~~

If the input is an email, another party can still precompute SHA-256 across an email list to match entries. Furthermore, a stable per-user hash enables **correlating activity across services and over time**.

If correlation is truly needed, prefer per-request/session random IDs or purpose-scoped HMACs with short TTLs and strict access controls, limiting where digests are persisted. Never stuff per-user digests into metric labels.

### 11.3. Where is redaction needed?

Areas to audit:

| Emission point | Data at risk of leaking | Mitigation |
|---|---|---|
| API logs | URL paths, query parameters, headers, user IDs | Keep PII/tokens out of URLs; scrub/redact sensitive fields |
| DB driver logs | Queries/commands with keys or key values | Disable/cap verbose query logging in prod; redact parameters |
| Traces/APM | Span attributes, query statements, cache keys | Emit aggregate attributes; configure redaction processors |
| Metrics | `key`, `email`, `userId` tags | Keep only approved low-cardinality labels |
| Exceptions/reports | Failed commands, tokens, raw payloads | Map to safe error codes and sanitized context |
| Backups/exports | Raw keys and values | Enforce ACLs, encryption, retention, and sanitized target envs |

Audit **the entire telemetry pipeline**, because once logs leave an app they are often replicated, indexed, retained long-term, and read by multiple teams.

## 12. Multi-tenancy: opaque IDs are not enough—enforce access boundaries

A multi-tenant app might use:

~~~text
tenant:t_a8d2:user:u_41b9:profile
tenant:t_b7e1:user:u_41b9:profile
~~~

Separating namespaces by tenant aids organization, yet proves nothing about isolation. If tenant A's service accepts a tenant B key from a request parameter, it can still read the wrong tenant's data.

Verify:

1. Tenant ID comes from **a trusted authentication context**, never trusted blindly from client-supplied fields.
2. Every read, write, update, and delete validates caller authorization against that resource.
3. Database/IAM/ACL policies restrict data scope where supported.
4. No API accepts arbitrary raw keys supplied by clients for direct lookup.
5. Secondary read models and indexes enforce the exact same tenant scope.
6. Test same-user-ID across different tenants to confirm cross-tenant access is denied.

**Opaque IDs are not authorization.** An unguessable ID never justifies skipping permission checks; if an ID leaks via logs or cross-system links, the server must still block unauthorized access.

## 13. Matching protections to each key type

| Use case | Preferred design | Additional safeguards required |
|---|---|---|
| User profile keys | Random/stable internal user ID | Enforce read authorization on profiles |
| Shopping cart keys | Opaque user or cart ID | Authorization, TTL if allowed by business |
| Email lookup keys | Access-controlled mapping; keyed HMAC if deterministic key needed | Secrets manager, canonicalization rules, email-change handling |
| Session keys | Digest/HMAC of random bearer token | TTL, revocation, secure cookies, anti-theft controls |
| OTP keys | Random challenge ID | Server-keyed OTP digest, attempt caps, short TTL |
| Rate-limit keys | Opaque principal ID or HMAC of rate-limited attribute | Avoid logging IPs/emails; prevent bypasses |
| Device data keys | Internal device ID | Query authorization and ownership mapping |
| Event partition keys | Internal tenant/user ID + time bucket | Load balancing, hot-partition avoidance |
| Search index keys | Opaque document ID | Never rely on search indexes for authorization decisions |
| Query cache keys | Purpose-scoped digest of canonicalized query | Keep raw PII queries out of keys; manage consistency and invalidation |

No single mechanism fits every key. **Random identifiers** excel when the app can store mappings; **deterministic HMACs** help when keys must be recomputed directly from inputs without a lookup step. Both still demand authorization and monitoring.

## 14. Practical case study: redesigning a customer profile cache

### 14.1. Initial design

An application keys its cache by phone number:

~~~text
cache:customer:+84901234567:profile
cache:customer:+84901234567:orders
cache:customer:+84901234567:cart
~~~

When a user changes phone numbers, the app must migrate or purge multiple keys. Worse, operators inspecting cache key lists directly see customer phone numbers.

### 14.2. Improved design

Accounts issue an internal `user_id` containing no phone number:

~~~text
cache:v2:profile:u_8e47af59d61b4f59b890a4b6207d9832
cache:v2:orders:u_8e47af59d61b4f59b890a4b6207d9832
cache:v2:cart:u_8e47af59d61b4f59b890a4b6207d9832
~~~

When resolving an account from a phone number:

1. Verify caller permission to invoke the lookup.
2. Normalize the phone number per business rules.
3. Account service resolves `user_id` from a protected store or matching HMAC index.
4. Using `user_id`, access cache keys under the fixed namespace.
5. Logs record only operation type, outcome, latency, and safe request IDs.

Changing phone numbers leaves primary data keys untouched because `user_id` stays constant.

### 14.3. Managing the transition

When an app already uses legacy key names, never flip formats overnight and break active cache reads.

A controlled rollout plan:

- Introduce versioned namespace `v2`.
- From cutover onward, write new keys using internal `user_id`.
- For TTL-backed caches, let legacy entries expire naturally once new read paths stabilize, if business permits.
- For durable storage, run verified migrations with complete mappings and permissions.
- Remove every code path constructing keys from phone/email in apps, jobs, scripts, and dashboards.
- Review legacy logs and backups containing PII under existing retention policies and purge plans.

Note: **deleting old cache keys does not erase data from logs, backups, or replicas**. Assess residual exposure under your retention policy and compliance obligations.

## 15. Common mistakes

### "Keys aren't values, so they don't need protection."

False. Keys can contain PII or secrets and routinely pass through admin consoles and observability tools. In many environments, keys are far easier to observe than encrypted payloads.

### "Base64-encoding the email is enough."

False. Base64 is a reversible encoding, not cryptographic protection.

~~~text
Base64("lan.nguyen@example.invalid") != protecting email
~~~

URL encoding, hex encoding, or replacing dots with underscores changes nothing about this.

### "SHA-256 hashing a phone number cannot be reversed."

False for guessable input spaces. Attackers don't invert the math—they precompute digests for candidate phone numbers and look up matches. Keyed HMAC with a protected secret is far stronger when deterministic indexes are needed, while still requiring lookup access controls.

### "UUID v4 is secret, so user authentication isn't needed."

False. UUID v4 is simply harder to enumerate than sequential integers. IDs can still leak via URLs, logs, or shared outputs. Every resource still requires authorization.

### "Disk encryption is on, so key names in logs don't matter."

False. Encryption at rest never strips key names from app memory, logs, metrics, or admin consoles querying the database.

### "HMAC makes data completely anonymous."

False. HMAC produces a deterministic pseudonym reproducible with the secret. It still allows linking records belonging to the same entity within that key scope and never replaces personal-data privacy policies.

### "Putting raw JWTs in keys is fine because the token is signed."

False. Signed tokens often have plaintext-readable payloads and—more critically—active JWTs are bearer credentials. Putting them into keys risks credential theft.

### "A tenant prefix prevents cross-tenant reads."

False. Tenant isolation must be enforced across authentication, authorization, queries, and infrastructure. Prefixes are merely naming conventions.

### "Masking app logs is enough."

Insufficient. Drivers, APM agents, proxies, admin tools, streams, and backups can still record metadata. Audit the full metadata path.

## 16. Checklist for designing a new key

Before shipping a key convention to production, answer:

1. **Does the key contain PII or secrets?** If yes, replace it with an internal ID or suitable surrogate.
2. **Can keys be enumerated or end up in logs/traces?** Audit admin consoles and telemetry pipelines.
3. **Does the ID stay stable if email, phone, or name changes?** If not, use an independent ID.
4. **Can the key be guessed or leaked?** Regardless of the answer, enforce authorization.
5. **Do we need reverse lookups from sensitive data?** Use access-controlled mappings or keyed HMAC with managed canonicalization and rotation.
6. **Is this an access token or OTP?** Never store raw tokens in key names; apply TTLs and dedicated auth controls.
7. **Does the namespace reveal sensitive status?** Review prefixes and linked labels.
8. **Does the key flow into other indexes or partitions?** Check primary keys, secondary indexes, dynamic field names, and replicas.
9. **Is the key derived from untrusted input?** Validate formats, delimiters, length bounds, and namespace collisions.
10. **What happens on deletion or secret rotation?** Plan TTLs, deletes, migrations, backups, and recovery.
11. **Who is authorized to observe keys?** Lock down admin tools, logs, monitoring, and staging copies.
12. **Have key-generation rules been tested or linted?** Add guards preventing emails, phones, tokens, or sensitive traits from entering keys before deployment.

These questions focus on **the link between key naming and data leaks**, while ensuring the system remains queryable and operable.

## 17. Applied exercises

### Exercise 1: classifying key names

Given these keys:

~~~text
A. profile:email:an@example.invalid
B. profile:u_8e47af59d61b4f59b890a4b6207d9832
C. password-reset:<raw-reset-token>
D. orders:o_e77db3a24c7844f99a70d6c7393e63a6
E. fraud:high-risk:an@example.invalid
F. session:v1:<HMAC-of-random-token>
~~~

Identify which keys risk leaking data and which have safer structures.

**Hints:**

- A exposes email; C exposes a secret; E exposes both email and a risk flag.
- B and D use surrogate IDs; F uses only an HMAC digest of a random token.
- B, D, and F still require authorization, logging hygiene, and lifecycle management.

### Exercise 2: fixing an OTP verification design

A system stores:

~~~text
otp:email:an@example.invalid:482931 -> expires in 5 minutes
~~~

Propose a design that leaks neither the email nor the OTP in the key.

**One approach:** issue a random challenge ID, use key `otp:v1:<challenge-id>`, store a server-keyed digest of the OTP inside the value, enforce a short TTL, cap attempts, and invalidate/delete after success. Verification flows must also guard against brute force.

### Exercise 3: deciding between random IDs and HMAC

System A already has internal `user_id` and wants to cache profiles. System B only receives an email in incoming requests and needs to query a cache by email.

**Hints:**

- System A should key its cache using internal `user_id`.
- System B should consider calling the email → user ID mapping service first. If a deterministic key is strictly required and the added complexity is acceptable, use HMAC with a managed secret and strict canonicalization.
- Never use raw emails or unkeyed SHA-256 of emails as a privacy protection.

### Exercise 4: catching leaks via observability

An app switched from emails to UUID v4 in Redis. However, APM still records `db.statement` attributes containing raw MongoDB queries with plaintext emails, and `cache_access` metrics attach a `userId` label for every user.

**Question:** Why does risk remain, and what must be fixed?

**Hint:** Risk shifted into logging/tracing and metrics. Scrub/redact PII from captured queries, dial down verbose telemetry, and remove high-cardinality per-user IDs from metric labels. Using UUIDs in Redis does not fix other leakage channels.

### Exercise 5: multi-tenancy and opaque identifiers

An API exposes:

~~~text
GET /api/cache/tenant:t_abc:user:u_123:profile
~~~

and reads the Redis key directly from the URL. All IDs are random UUIDs.

**Question:** Is this system secure yet?

**Hint:** No. APIs must never let clients supply arbitrary keys. Authenticate callers, derive tenant from a trusted context, and verify resource authorization before reading. Opaque IDs only slow down guessing; they never block unauthorized access once a key leaks.

## 18. Conclusion

In NoSQL, **keys are not merely lookup handles—they are observable data that can leak** through queries, admin consoles, logs, metrics, backups, and APIs. Key names containing emails, phone numbers, government IDs, or session tokens undermine security goals even when values are encrypted.

To reduce exposure:

- Use random, stable internal IDs for entities.
- Keep PII and authentication secrets out of key names, partition keys, and sort keys wherever possible.
- Use access-controlled mappings or keyed HMAC when deterministic lookups from sensitive inputs are truly unavoidable.
- Design structured namespaces that never disclose private traits.
- Combine authorization, encryption, redaction, TTLs, secrets management, and lifecycle controls.
- Audit primary keys, secondary indexes, dynamic field names, logs, traces, and replicas alike.

The goal is preserving **the queryability, operability, and scalability of NoSQL** without turning key names into a sensitive-data leak vector.
