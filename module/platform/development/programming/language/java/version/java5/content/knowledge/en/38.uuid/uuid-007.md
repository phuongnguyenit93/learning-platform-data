# Collision Probability and Uniqueness Guarantees

A UUID is a 128-bit identifier designed to produce values with a very high probability of uniqueness across multiple systems and independent machines. However, "extremely low collision probability" does not mean "impossible to collide". For UUID version 4 (v4), collision probability can be estimated using the birthday paradox problem over a 122-bit random space.

When using a UUID as a primary key, a `PRIMARY KEY` or `UNIQUE` constraint is still needed at the storage layer. UUIDs help reduce the need for centralized ID allocation; a unique constraint is the final mechanism preventing two records with the same key from being accepted. A UUID also does not automatically guarantee business uniqueness, does not replace an idempotency key, and should not be treated as proof of access authorization.

This lesson belongs to the **UUID** chapter of the `JAVA_VERSION_JAVA5` module. The module systematizes Java 5 foundations that remain practical in modern Java; its content focuses on the probability model of UUID v4, the limits of uniqueness, and how to protect data integrity in distributed systems.

## 1. A UUID is a 128-bit identifier

A UUID (Universally Unique Identifier) is an identifier value that is 128 bits long. Java represents a UUID with the `java.util.UUID` class, having two parts: `mostSignificantBits` and `leastSignificantBits`.

The standard string representation has 36 characters, consisting of 32 hexadecimal digits and 4 hyphens:

```text
xxxxxxxx-xxxx-Mxxx-Nxxx-xxxxxxxxxxxx
```

In this representation, certain bits are reserved for version and variant. These bits indicate the UUID's structure and generation method; not all 128 bits are random data.

## 2. UUID v4 and the number of random bits

`UUID.randomUUID()` in Java generates a version 4 UUID. UUID v4 uses:

- 4 bits to indicate version 4.
- 2 bits for the variant according to the RFC format.
- The remaining 122 bits for random data.

Therefore, the number of possible UUID v4 values is:

\[
N=2^{122}\approx 5.3169\times 10^{36}
\]

The Java API states that `randomUUID()` generates UUID v4 using a cryptographically strong pseudo-random number generator. The underlying probability model assumes generated values are independent and uniformly distributed over the 122-bit space. The quality of the random source is an essential part of this assumption.

## 3. Why does collision probability grow with quantity?

When generating a new UUID, the probability of it colliding with an already generated UUID increases with the number of previously created UUIDs. This has the same structure as the birthday paradox problem: only one matching pair is needed, not all values matching.

If the space has `N` values and `n` independent UUIDs are generated, the probability of no collision is:

\[
P(\text{no collision})=
\prod_{k=0}^{n-1}\left(1-\frac{k}{N}\right)
\]

Therefore:

\[
P(\text{at least one collision})=
1-\prod_{k=0}^{n-1}\left(1-\frac{k}{N}\right)
\]

When `n` is much smaller than `N`, the birthday bound approximation can be used:

\[
P(\text{collision})\approx
1-\exp\left(-\frac{n(n-1)}{2N}\right)
\]

When the probability is still very small, approximate further:

\[
P(\text{collision})\approx\frac{n(n-1)}{2N}
\]

For UUID v4, substitute `N` with `2^122`.

## 4. Meaning of the birthday paradox

Collision probability does not grow linearly with the number of generated UUIDs. The main term in the formula is `n²`, so when the count doubles, the small probability in the approximation region increases nearly fourfold.

For example, if a system increases the number of generated UUIDs from one billion to two billion, the collision probability does not merely double. By the birthday approximation, it increases nearly fourfold because the number of pairs that can collide increases nearly fourfold.

This does not mean UUID v4 easily collides in ordinary use. A 122-bit space is enormous; even huge numbers of identifiers have a tiny collision probability under the ideal random model.

## 5. Reference probability milestones

With `N = 2^122`, the approximate probabilities are as follows:

| Number of UUID v4 generated (`n`) | Approximate probability of at least one collision |
| ---: | ---: |
| \(10^6\) | \(9.4\times10^{-26}\) |
| \(10^9\) | \(9.4\times10^{-20}\) |
| \(10^{12}\) | \(9.4\times10^{-14}\) |
| \(10^{15}\) | \(9.4\times10^{-8}\) |
| \(10^{18}\) | about 8.98% |

These numbers are probabilities of the ideal model, not statistical guarantees for every implementation. They assume a sufficiently strong random source, independent generations, and shared use of the UUID v4 space.

## 6. The ~50% mark is not a safety threshold

The probability of at least one collision reaches about 50% when:

\[
n\approx\sqrt{2N\ln 2}
\]

For UUID v4:

\[
n\approx 2.7\times10^{18}
\]

This is a milestone for understanding the birthday paradox law, not a quantity to wait for before starting duplicate checks. Probability grows smoothly from very small values; there is no threshold before which it is "guaranteed not to collide" and after which it "definitely collides".

A system requiring data integrity must protect uniqueness from the very beginning, regardless of how small the theoretical probability is.

## 7. Expected colliding pairs differs from collision probability

The quantity:

\[
\lambda=\frac{n(n-1)}{2N}
\]

is the expected number of colliding pairs in the model. When `lambda` is very small, it is close to the probability of at least one collision. When `lambda` is no longer small, it cannot be read directly as a probability percentage.

For example, at the \(10^{18}\) scale, `lambda` is approximately 0.094. The probability of at least one collision is:

\[
1-e^{-0.094}\approx 0.0898
\]

which is about 8.98%, not 9.4%. Distinguish the expected number of pairs from the probability that at least one pair occurs.

## 8. Computing approximate probability in Java

You can write a function illustrating the birthday approximation for a count of UUID v4 values:

```java
static double approximateV4CollisionProbability(long count) {
    if (count < 0) {
        throw new IllegalArgumentException("count must not be negative");
    }

    double n = count;
    double space = Math.scalb(1.0, 122); // 2^122
    double lambda = n * (n - 1.0) / (2.0 * space);

    return -Math.expm1(-lambda);
}
```

`Math.scalb(1.0, 122)` creates a double value corresponding to `2^122`. `Math.expm1(x)` computes `e^x-1` with better precision than writing `Math.exp(x) - 1` directly when `x` is close to zero.

This is an estimation function for scale analysis, not a duplicate-UUID checker and not an exact probability calculation. `long` limits the input count; if a model needs larger scales or higher arithmetic precision, use appropriate count representations and arithmetic.

## 9. Independence and uniform distribution assumptions matter

The birthday bound is only useful when UUID generations approximate independent samples from a uniformly distributed space. If the random source is weak or generator state repeats, the model no longer holds.

Implementation risks that can make actual collision probability much higher:

- Using a pseudo-random generator with a fixed seed or repeated seed.
- Improperly initializing generators in a multi-process environment.
- Cloning VM state or process snapshots and continuing generation from the same state.
- Manually building UUIDs by combining timestamp, counter, or low-entropy data without synchronization control.
- Reusing an already stored UUID due to retry logic or record copying.

In Java, use `UUID.randomUUID()` instead of inventing a custom UUID v4 generator. Do not assume that two separate machines necessarily have independent random states if the application manages generators manually or the deployment environment uses snapshots/clones.

## 10. Probabilistic collision and application-induced duplicates are two different problems

A matching pair of UUID v4 values caused by drawing the same value from the 122-bit space is a probabilistic collision. However, many systems encounter duplicate IDs due to processing-flow bugs, such as:

- A UUID generated once and accidentally assigned to two records.
- A retried request resending the same payload where the code creates a new record without idempotency.
- Copied data records keeping the ID of the source record.
- Tests or staging environments using a fixed seed.
- Imported data inserted without checking existing keys.

These cases are not described by UUID v4's birthday probability. They are bugs in identifier lifecycle, synchronization, copying, or business logic, and require separate safeguards.

## 11. UUID is not proof of uniqueness at the database layer

An application can generate UUIDs with an extremely low collision probability and still must place a unique constraint where data is written:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL
);
```

The `UUID` type in the example is a data type supported by some database systems; other databases may store 128 bits in binary or an equivalent representation. The key point is that the ID column has `PRIMARY KEY` or `UNIQUE`.

This constraint protects data even when:

- Two concurrent requests attempt to insert the same ID.
- Two machines happen to generate the same UUID.
- Imported data contains duplicate keys.
- A bug reuses an already existing ID.

A unique constraint is the enforcement point for uniqueness in storage; low probability only makes conflicts rare.

## 12. Do not use the check-then-insert pattern

An unsafe approach is checking that an ID does not exist yet before inserting:

```java
if (!repository.exists(id)) {
    repository.insert(id, order);
}
```

Two transactions can both check and both receive "does not exist" before either inserts. This is a race condition. Checking beforehand does not replace a database unique constraint.

Perform the insert under a `PRIMARY KEY`/`UNIQUE` constraint. If the database rejects it specifically for the generated ID's constraint, the application can generate a new UUID and retry under a bounded policy. Do not blindly retry all write errors; connection errors, validation errors, or business constraint violations must be handled separately.

## 13. Handling key conflicts on insert

General workflow:

1. Generate a new UUID using `UUID.randomUUID()`.
2. Send the insert command to a database with a unique constraint.
3. If the insert succeeds, use that ID.
4. If the database reports a duplicate specifically on the generated ID key, generate a new UUID and retry with a bounded number of attempts.
5. If the error belongs to another constraint or is an unknown error, propagate the error per application policy instead of treating it as a UUID collision.

In typical systems, retries due to UUID v4 collisions almost never happen. This mechanism mainly protects integrity and ensures deterministic behavior if a conflict actually occurs.

## 14. A unique UUID does not mean unique business data

A UUID identifies a record, and does not by itself prevent two records from representing the same business entity.

Examples:

- Two accounts with different UUIDs sharing the same email.
- Two orders with different UUIDs sharing the same external order code.
- Two data imports creating two customer records for the same person.
- Two transactions with different IDs representing the same retried payment request.

If email, order code, or partner code must be unique, create a unique constraint on the corresponding business key, either as a single key or a composite key scoped by tenant/boundary.

Do not rely on UUID collision probability as a substitute for business deduplication rules.

## 15. UUID and idempotency key solve two different problems

A new UUID is typically used to identify a record or a resource creation. An idempotency key is used to identify the same logical request when a client resends it due to a timeout or lost response.

For example, a client sends a payment creation request:

- The first attempt was processed by the server, but the response was lost.
- The client resends the same request.
- If the server generates a new UUID and treats it as a new request, it may create a second payment.
- If the client resends the same idempotency key within the defined scope, the server can return the already processed result instead of executing it again.

Idempotency keys must be stored and uniquely constrained under the appropriate scope, such as tenant + operation + key. Do not generate a new idempotency key for every retry of the same logical request.

## 16. A UUID is not an authentication secret

UUID v4 has a large number of random bits and Java generates it using a cryptographically strong pseudo-random generator. However, a UUID is still an identifier, and does not automatically create an access-control mechanism.

Do not:

- Treat a URL containing a hard-to-guess UUID as a substitute for authorization.
- Allow reading or modifying a record just because the caller knows the UUID.
- Use a UUID as a password or long-lived access token without a dedicated security design.
- Expose a UUID and assume the resource is protected.

Every request must still verify identity, access permissions, and tenant scope. If a bearer token or secret is needed, use a dedicated secret generation and management mechanism with appropriate lifecycle, revocation, and controls.

## 17. UUID v4 and other UUID types

UUIDs have multiple versions with different formation methods and characteristics. The 122-bit probability formula in this lesson applies to UUID v4 in an independent random model, and must not be applied mechanically to every UUID.

For example, time-based or time-ordered UUIDs have different bit structures, and randomness depends on timestamp, counter, or random portions depending on each version. When choosing another version, read that version's specification and corresponding collision model carefully.

In Java, `UUID.randomUUID()` creates v4. If a system uses UUIDs generated by another library or service, determine the version, generation method, and entropy source quality before applying the estimation in this lesson.

## 18. Storage and indexing do not change mathematical probability

Storing a UUID as a hexadecimal string or 16 bytes does not alter the 128-bit value if converted accurately. However, storage format affects space, index performance, and interoperability between systems.

Some considerations:

- Use the native UUID type when the database supports it and the driver maps it accurately.
- If storing in binary, standardize byte order across Java, the database, and other services.
- If storing as strings, standardize the canonical hyphenated form and letter-casing normalization.
- Create a unique index on the exact identifier column.
- Do not truncate a UUID to a few characters to use as a unique key; truncation shrinks the identifier space.

Storage decisions do not increase a UUID's random bits. If values are transformed or shortened, collision likelihood must be re-evaluated over the new space.

## 19. How to test uniqueness?

You cannot prove an extremely low collision probability by running a test that generates a few thousand or a few million UUIDs and concluding "it cannot collide". Practical tests can only catch certain implementation bugs or logic errors within the executed scope.

What should be tested:

1. `UUID.randomUUID()` returns version 4 and the correct variant per the API.
2. Parsers and serializers preserve the UUID value intact.
3. The database rejects inserting two records with the same primary key.
4. Retry handling triggers only when the exact ID constraint is violated.
5. Imports and replication do not overwrite or duplicate keys unintentionally.
6. The same idempotency key within the same scope does not produce repeated business effects.
7. Business unique constraints such as email or order code operate independently of the UUID.

If a custom generator must be evaluated, use statistical analysis and specialized testing for the random source. Do not use simple uniqueness tests to prove entropy or cryptographic security.

## 20. Example of generating and checking a UUID in Java

```java
import java.util.UUID;

public class UuidExample {
    public static void main(String[] args) {
        UUID id = UUID.randomUUID();

        System.out.println(id);
        System.out.println(id.version()); // 4
        System.out.println(id.variant()); // 2 với RFC variant

        UUID parsed = UUID.fromString(id.toString());
        System.out.println(id.equals(parsed)); // true
    }
}
```

This example illustrates generating a v4 UUID and converting through string form. `equals()` checks whether two UUIDs have the same bit value; it does not query a database or check whether that UUID has been used elsewhere.

## 21. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Saying UUIDs cannot collide | Ignores collision possibility and implementation bugs | Describe accurately as very low probability under assumptions |
| Using 128 bits as the random bit count of v4 | Overly optimistic probability calculation | Use 122 random bits |
| Using the birthday formula for all UUID versions | Wrong probability model | Identify version and bit structure |
| Manually generating UUIDs with unsynchronized timestamp/counter | Values may be reused | Use a standard generator or a design with proven uniqueness |
| Using check-then-insert | Race condition between transactions | Set a unique constraint and insert directly |
| Skipping unique constraints because probability is low | One rare bug can corrupt data | Always protect keys in the database |
| Retrying all database errors with a new UUID | Hides real bugs or creates duplicate business records | Retry only on conflict of the generated key |
| Generating a new UUID for each payment retry | One request can produce multiple side effects | Use a stable idempotency key |
| Using UUID instead of business unique keys | Duplicate business entities are still created | Add unique constraints per business rules |
| Treating UUID as access permission | Leaked IDs can lead to unauthorized access | Enforce authentication and authorization |
| Truncating UUIDs to shorten keys | Shrinks identifier space and raises collision chance | Keep full UUID value or re-analyze the new space |

## 22. Practice exercises

### Exercise 1: Number of random bits

**Question:** UUID v4 has 128 bits but only 122 random bits. Why?

**Answer:** 4 bits identify the version and 2 bits identify the variant; the remaining 122 bits are used for random data.

### Exercise 2: Birthday bound

**Question:** Why does collision probability grow roughly with the square of the number of UUIDs in the small-probability region?

**Answer:** The number of potentially colliding pairs is `n(n-1)/2`. Each pair has probability `1/N` in the uniform model, so the probability is approximately `n(n-1)/(2N)`.

### Exercise 3: Expected pairs and probability

**Question:** If the expected number of colliding pairs is 0.1, is the probability of at least one collision exactly 10%?

**Answer:** Not exact. The Poisson approximation gives a probability of `1 - exp(-0.1)`, about 9.52%.

### Exercise 4: Database uniqueness

**Question:** Why does `exists(id)` followed by `insert(id)` not guarantee uniqueness?

**Answer:** Two transactions can both check before either inserts. A database unique constraint handles conflicts atomically.

### Exercise 5: UUID and idempotency

**Question:** Why should retrying the same payment request not generate a new idempotency key?

**Answer:** The server needs to recognize retries as the same logical request to avoid creating duplicate payment effects.

### Exercise 6: Limits of uniqueness semantics

**Question:** Do two customers with different UUIDs but the same email violate uniqueness?

**Answer:** It does not violate UUID uniqueness, but it may violate email uniqueness rules. A separate business unique constraint is needed.

## 23. Rules for applying in modern Java

1. Use `UUID.randomUUID()` when distributed random identifiers are needed and extremely low collision probability is acceptable.
2. For UUID v4, calculate probability over a 122-bit space, not 128 bits.
3. Use the birthday bound to estimate the probability of at least one colliding pair; distinguish it from the expected number of colliding pairs.
4. State independence and uniform distribution assumptions explicitly; random-source bugs or state cloning can invalidate the model.
5. Always set a `PRIMARY KEY` or `UNIQUE` constraint at the storage layer.
6. Do not use check-then-insert instead of a unique constraint.
7. Only retry when an exact conflict on the generated ID key is identified, and bound the number of attempts.
8. Use separate business unique keys for email, order code, partner code, or entities needing deduplication.
9. Use a stable idempotency key to prevent duplicate execution when requests are retried.
10. Do not treat a UUID as a secret or an authorization mechanism.
11. Identify the exact UUID version before applying a probability model.
12. Preserve all 128 bits in storage and verify consistency when converting between systems.

UUIDs help create distributed identifiers with very low collision probability, but do not provide an absolute mathematical proof of uniqueness. Solid design combines the right generator, an accurate probability model, database unique constraints, and separate idempotency/business rules.

## References

- [UUID — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/UUID.html)
- [RFC 9562: Universally Unique IDentifiers (UUIDs)](https://www.rfc-editor.org/rfc/rfc9562)
