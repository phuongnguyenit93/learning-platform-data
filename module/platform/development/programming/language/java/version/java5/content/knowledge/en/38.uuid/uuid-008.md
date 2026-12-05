# Distinguishing UUID Identifiers from Authentication Secrets

## 1. What question does a UUID answer?

A UUID (Universally Unique Identifier) is a 128-bit identifier designed to generate values with a very low probability of duplication across multiple machines and systems. Java has provided the `java.util.UUID` class since Java 5 to generate, parse, compare, and read fields of a UUID.

UUIDs are commonly used to identify records, requests, events, jobs, resources, or entities exchanged across services. A UUID can appear in URLs, logs, or messages to reference an object.

Authentication secrets solve a different problem: proving the caller possesses an issued secret or credential. Examples include access tokens, refresh tokens, session secrets, or API keys.

**A UUID is an identifier. It does not grant access permissions on its own and is not inherently an authentication secret.** Relying on an unpredictable UUID as the sole protection layer for a resource creates an access-control risk.

## 2. UUID structure and representation forms

A UUID has 128 bits. The standard text representation usually consists of 32 hexadecimal digits divided into five groups:

~~~text
xxxxxxxx-xxxx-Mxxx-Nxxx-xxxxxxxxxxxx
~~~

In this format:

- The groups have lengths of 8-4-4-4-12 hexadecimal characters.
- The version field lies in the third group.
- The variant bits lie in the fourth group.
- There are 36 characters in total when counting the four hyphens.

Example:

~~~text
550e8400-e29b-41d4-a716-446655440000
~~~

A UUID can be stored as a database native UUID type, 16 binary bytes, or a canonical string. Choose one consistent representation for APIs and persistence; do not arbitrarily strip hyphens or change byte order if systems must exchange the same identifier.

## 3. Generating UUIDs in Java

`UUID.randomUUID()` generates a version 4 UUID based on a cryptographically strong pseudo-random number generator per the Java API contract:

~~~java
import java.util.UUID;

UUID id = UUID.randomUUID();

System.out.println(id);
System.out.println(id.version()); // 4
System.out.println(id.variant()); // 2 với UUID theo layout RFC
~~~

This is the common way to create a random identifier for a record or request. Version 4 allocates most bits to random data; certain bits are fixed to indicate version and variant.

UUID version 4 has 122 random bits. Strong randomness makes the probability of guessing it very low, yet it does not turn every place containing a UUID into an authentication mechanism. Access permissions must still be checked per user, tenant, and action.

## 4. UUID collision probability is not strictly zero

UUID version 4 has 122 random bits. With n independently generated and well-distributed UUIDs, the birthday bound approximation for the probability of at least one collision is:

\[
P(\text{collision}) \approx \frac{n(n-1)}{2^{123}}
\]

When n is much smaller than the UUID space, the probability is very low, yet not zero. Random source quality and implementation details also affect this assumption.

The database should still have a unique constraint on the UUID column. If an insert encounters a key conflict, the application can generate another UUID and retry under a bounded policy. Do not use low probability as an excuse to skip uniqueness checks at the storage layer.

## 5. What do version and variant mean?

Version describes how a UUID is generated or how its bits are interpreted. Variant describes the UUID layout/format family.

Some versions defined in RFC 9562:

| Version | Core idea | Characteristics to note |
| --- | --- | --- |
| v1 | Timestamp and node identifier | May expose creation time and node information |
| v3 | Name-based, MD5 hash | Same namespace/name bytes produce deterministic output |
| v4 | Random | Does not carry a UUID creation timestamp |
| v5 | Name-based, SHA-1 hash | Same namespace/name bytes produce deterministic output |
| v6 | Reordered timestamp | Supports better time ordering than v1 |
| v7 | Unix timestamp in milliseconds combined with random/counter data | Time-ordered property, reveals approximate creation time |
| v8 | Custom layout per specification | Meaning depends on the system's convention |

RFC 9562 is the current UUID specification replacing RFC 4122. Not every version is generated automatically by a JDK factory method. The `UUID` class provides built-in generation for v4 and name-based v3; other formats can be parsed/held as UUIDs if valid per the API, while generating them requires an appropriate implementation.

## 6. What does the Java UUID API support?

Common methods of `java.util.UUID`:

| API | Purpose |
| --- | --- |
| `UUID.randomUUID()` | Generates a version 4 UUID |
| `UUID.fromString(String)` | Parses a UUID from text representation |
| `UUID.nameUUIDFromBytes(byte[])` | Generates a name-based version 3 UUID from input bytes |
| `toString()` | Returns the canonical text representation |
| `version()` | Reads the version |
| `variant()` | Reads the variant |
| `getMostSignificantBits()` | Reads the high 64 bits |
| `getLeastSignificantBits()` | Reads the low 64 bits |
| `timestamp()`, `clockSequence()`, `node()` | Fields reserved for version 1 UUIDs; do not use as general accessors for all versions |

The Java API does not provide a standard `UUID.randomUUIDv7()` factory. If a system chooses UUID v7, use a library or implementation evaluated against RFC 9562, and standardize generation and parsing across services.

## 7. Parsing and validating UUID format

Strings can be parsed using `UUID.fromString`. Unparseable strings raise `IllegalArgumentException`.

~~~java
import java.util.UUID;

String text = "550e8400-e29b-41d4-a716-446655440000";
UUID id = UUID.fromString(text);

System.out.println(id.toString());
System.out.println(id.version());
~~~

If an API requires strictly the 36-character canonical form, validate the format rules at the boundary instead of relying on every parser behavior detail across JDKs. After parsing, output can be normalized using `toString()`.

Do not treat successful parsing as an access-control check. A valid UUID only proves the string can be interpreted as a UUID; it does not prove the caller owns the resource or is permitted to operate on it.

## 8. Where can public UUID identifiers appear?

UUIDs are well suited as exchangeable identifiers:

- Primary key or public ID of a record.
- ID of a job, event, request, or correlation.
- Resource identifier in a REST API.
- Idempotency key issued per an API contract.
- Reference ID across independent services.

Example endpoint:

~~~text
GET /api/orders/550e8400-e29b-41d4-a716-446655440000
~~~

The UUID in the URL identifies the order. The server must still verify whether the current user has permission to read that order. Knowing or guessing an ID is not sufficient condition for access.

Do not place secret data, personal information, or permissions into custom UUID bits without a proper specification and controls.

## 9. Why does a UUID not replace authorization?

Suppose an API receives `orderId` from the URL. If the server simply loads the order by ID and returns data without checking the owner, a caller can replace the ID with another order's UUID and read unauthorized data.

This is a form of Broken Object Level Authorization (BOLA), often called IDOR in some contexts.

Required processing flow:

1. Authenticate the caller using session/token/credential.
2. Extract identity and tenant from the authenticated context.
3. Load the resource by UUID.
4. Verify the caller is authorized to perform the action on that specific resource.
5. Return data only after authorization succeeds.

Do not use a hard-to-guess UUID to replace step 4. Permission checks must be enforced on the server for each object and each action.

## 10. Unpredictable UUID v4 still should not default to a secret

UUID v4 has 122 random bits and Java generates it using a cryptographically strong pseudo-random source. This makes guessing an unknown UUID very difficult if the random source works properly.

However, an identifier frequently appears in logs, URLs, traces, analytics, referrers, or support data. Those places may be shared or retained outside credential boundaries. Treating the same value as both an ID and a bearer secret turns any ID leak into an authentication incident.

A clearer design is:

- Public UUID to look up records.
- Separate credential to authenticate.
- Separate authorization to decide permissions on resources.

If a system intentionally uses a bearer capability, it must design and manage it as a credential: entropy, scope, expiry, revocation, transport, storage, and logging. Do not infer those semantics simply from a string having UUID form.

## 11. Authentication tokens need dedicated randomness and lifecycles

A secret token should be generated with `SecureRandom`, with entropy length chosen according to the threat model. Java 5-compatible example generating 32 random bytes and hexadecimal-encoding them:

~~~java
import java.security.SecureRandom;

static String newSecretToken(SecureRandom random) {
    byte[] bytes = new byte[32];
    random.nextBytes(bytes);

    char[] hex = "0123456789abcdef".toCharArray();
    char[] result = new char[bytes.length * 2];

    for (int i = 0; i < bytes.length; i++) {
        int value = bytes[i] & 0xff;
        result[i * 2] = hex[value >>> 4];
        result[i * 2 + 1] = hex[value & 0x0f];
    }

    return new String(result);
}
~~~

32 bytes produce 256 random bits before encoding. The hexadecimal string has 64 characters, yet entropy remains 256 bits, not 64 independent characters.

Tokens must be transmitted over TLS, not written to logs, and have expiration and revocation capabilities. For browser session cookies, configure appropriate cookie attributes such as Secure, HttpOnly, and SameSite per application architecture.

## 12. Separating a UUID selector from a secret token

A useful design pattern splits a credential into two parts:

- A public selector, such as a UUID, used to look up the token record.
- A random secret, used to prove the caller possesses the credential.

The server stores the selector, a hash of the secret, subject, scope, expiration, and revocation status. Upon receiving a request, the server looks up the record by selector, hashes the presented secret, and compares it with the stored hash.

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(byte[] value)
        throws NoSuchAlgorithmException {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    return digest.digest(value);
}

static boolean matchesSecret(byte[] storedHash, byte[] presentedSecret)
        throws NoSuchAlgorithmException {
    byte[] presentedHash = sha256(presentedSecret);
    return MessageDigest.isEqual(storedHash, presentedHash);
}
~~~

The example only illustrates the hashing and comparison step. Real systems must also verify record existence, expiration, revocation, scope, audience, and subject status. For high-entropy random secrets, a SHA-256 hash is appropriate for storing verifiers; user-chosen passwords require dedicated password hashing with salt and cost factor.

Do not store plaintext tokens if the token does not need to be read back. Only display the secret to the caller at issuance time and require issuing a new token if lost.

## 13. UUID v1 and v7 can reveal metadata

UUIDs do not always conceal creation time:

- v1 contains timestamp and node identifier per the version's layout.
- v6 reorders timestamp fields for better ordering.
- v7 contains a Unix timestamp in milliseconds at the front, along with random/counter bits depending on generation method.

UUID v7 is useful for systems needing identifiers that tend to sort by time and achieve better storage locality. In exchange, observers can infer the approximate creation time and some information about ID generation rate.

Do not use v7 as a secret merely because the remaining bits contain random bits. If creation time is sensitive information, weigh metadata exposure and the system's ID policy.

## 14. Name-based UUIDs are not secret tokens

UUID v3 and v5 are deterministically generated from a namespace and name bytes according to their respective algorithms. Identical inputs produce identical UUIDs.

- v3 uses MD5.
- v5 uses SHA-1.
- They are useful when multiple systems need to generate the same ID from a stable logical identifier.
- They do not provide secrecy; anyone knowing the namespace and name can recompute the UUID.

Do not use v3/v5 as authentication tokens or proof that a caller knows a secret. MD5 and SHA-1 are also no longer suitable choices for modern collision-resistant security purposes.

Java `UUID.nameUUIDFromBytes` generates a name-based version 3 UUID from input bytes. If RFC namespace/name UUID rules are needed, the caller must construct the input bytes according to the exact namespace convention and encoding; do not assume the method accepts a separate namespace itself.

## 15. Access control when UUIDs appear in URLs or messages

Every API receiving a client-supplied UUID must treat it as an untrusted reference input:

- Parse and validate the format.
- Load the object within the appropriate tenant scope if applicable.
- Check permissions on the object and action.
- Return errors according to policy so data of other objects is not leaked.
- Record necessary audit events without logging secret tokens.

Do not rely on a UUID being "unguessable" to skip authorization. Attackers can obtain IDs from responses, logs, browser history, messages, or another endpoint.

In multi-tenant systems, do not check only that the caller is logged in; verify the resource belongs to the tenant the caller is permitted to access.

## 16. Storing UUIDs in databases and indexes

A UUID can be stored as a native UUID type, 16 binary bytes, or text form. Some considerations:

| Storage approach | Advantages | Considerations |
| --- | --- | --- |
| Native UUID | Data type clearly expresses intent | Depends on database and driver |
| 16-byte binary | More compact than text | Must agree on byte order across systems |
| Canonical text | Easy to read and debug | Uses more space/index size than binary |

UUID v4 is randomly distributed, so insert order can yield poorer locality than monotonically increasing keys in some indexes. UUID v7 is designed with a timestamp at the front to support time ordering, yet database, generator, and metadata requirements must be evaluated.

Do not arbitrarily swap byte order according to a private convention. If using binary, document conversion in every service and test round-trips.

## 17. Do not confuse a UUID with an idempotency key

A UUID can be used as an idempotency key if the API specifies that client or server generates a unique ID for a logical operation. However, the UUID itself does not automatically create idempotency semantics.

The server must store the key together with its scope, such as caller/tenant, operation, request fingerprint, and processed result. When receiving the key again:

- If the request is equivalent and already completed, return the appropriate result.
- If the key is the same but the payload differs, handle according to the error contract.
- If the request is currently processing, apply a wait policy or return status.
- Clean up key records according to a retention window.

Do not reuse a resource's UUID as the idempotency key for all operations if those operations have distinct lifecycles.

## 18. Testing and operating with UUIDs

A UUID test suite should include:

- Generating multiple UUID v4 values and checking version/variant.
- Parsing and serializing to verify round-trip.
- Rejecting malformed strings per the API contract.
- Checking unique constraints and conflict handling.
- Checking authorization when a caller substitutes a UUID with another resource's ID.
- Verifying secret tokens do not appear in logs or unrelated responses.
- Checking expiration, revocation, scope, and tenant of credentials.
- If using v7, verifying timestamp ordering and metadata exposure for the chosen generator.

Absence of collisions cannot be proven simply by generating a finite number of test values. Tests verify implementation and persistence behavior; a unique constraint remains the final protection layer in the database.

## 19. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating a UUID as an authentication secret | Leaked IDs can lead to leaked access if APIs lack checks | Separate IDs, credentials, and authorization |
| Thinking UUID v4 is hard to guess so permission checks are unnecessary | Easily creates BOLA/IDOR | Check permissions on every object/action |
| Using UUID v3/v5 as tokens | Deterministic value from input, not secret | Use SecureRandom for secrets |
| Using UUID v1/v7 as secrets | May expose timestamp or metadata | Use separate random credentials |
| Thinking random UUIDs cannot collide | Skipping unique constraints | Enforce uniqueness and handle conflicts |
| Logging tokens | Secrets can be copied or reused | Redact tokens; log only selectors/correlation IDs |
| Checking only that the caller is logged in | Users can access objects of another tenant | Check authorization and tenant |
| Using UUID for idempotency without storing state | Repeated requests can still execute multiple times | Store key, fingerprint, and result |
| Using binary UUIDs without agreeing on byte order | Services interpret IDs differently | Standardize serialization and test round-trip |
| Assuming the JDK has a built-in UUID v7 generator | Code depends on API not present in standard UUID class | Use an evaluated generator or v4 API |

## 20. Practice exercises

**Exercise 1 — UUID v4.** Generate a UUID using `UUID.randomUUID()`. Print version, variant, canonical string, and test parse/serialize round-trip.

**Exercise 2 — Identifier and access permissions.** Design an endpoint to fetch an order by UUID. Write the flow to authenticate the caller, load the order, and verify permission/tenant. Write a test substituting the UUID with another user's order.

**Exercise 3 — Dedicated token.** Generate 32 bytes using SecureRandom and hexadecimal-encode them. Demonstrate that a secret token has a separate lifecycle from the UUID identifying the token record.

**Exercise 4 — Storing verifiers.** Hash the secret with SHA-256, store the hash alongside the selector UUID, expiry, scope, and revoked state. Write tests for valid/invalid secrets and verify plaintext is not stored.

**Exercise 5 — Version and metadata.** Compare v1, v4, and v7 on data source, ordering, ability to infer time, and intended use. Do not use UUID metadata as authorization.

**Exercise 6 — Name-based UUID.** Use `nameUUIDFromBytes` with identical input bytes to observe determinism. Try different namespace/name encodings and explain why the output changes.

**Exercise 7 — Database uniqueness.** Create a unique constraint for UUID, simulate an insert conflict, and design a bounded retry.

**Exercise 8 — Idempotency.** Use a UUID as an idempotency key for an operation. Store request fingerprint and result; test repeated requests and differing payloads with the same key.

## 21. Key takeaways

- A UUID is a 128-bit identifier; it does not authenticate callers and does not grant access permissions on its own.
- `UUID.randomUUID()` creates version 4 using a cryptographically strong pseudo-random source per the Java API.
- UUID v4 has 122 random bits; collision probability is very low yet not zero, so databases still need unique constraints.
- RFC 9562 defines current versions such as v1, v3, v4, v5, v6, v7, and v8; the standard Java UUID API provides built-in generation for v4 and name-based v3.
- UUID v1/v7 can reveal timestamps or metadata; UUID v3/v5 are deterministic, not secrets.
- Using a UUID in a URL still requires checking permissions on each object and each action to prevent BOLA/IDOR.
- Authentication tokens must be generated with SecureRandom and have dedicated entropy, scope, expiry, revocation, and storage policies.
- If a UUID selector and secret token are needed, store a hash of the secret instead of plaintext; never log tokens.
- A UUID as an idempotency key only has meaning when the server stores state, fingerprint, and result per contract.
- Choose text, native, or binary UUID according to the system; if using binary, agree on byte order and test round-trip.
