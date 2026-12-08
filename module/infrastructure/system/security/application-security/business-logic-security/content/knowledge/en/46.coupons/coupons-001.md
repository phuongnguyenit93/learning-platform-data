# Coupon code uniqueness — Ensuring coupon code uniqueness

## 1. Why are duplicate coupon codes a business logic vulnerability?

A coupon code is a value entered by a user or received via a link for the system to look up a promotion. If the same code can point to two different records within the same usage context, coupon selection becomes ambiguous: an order may receive the wrong discount amount, the wrong owner, or the wrong usage limit policy.

For example, campaign A has issued `SAVE2026`. Another campaign B creates the code `save-2026`, while the code application API strips hyphens and ignores case. The database may see two different strings, but the user is effectively using the same code according to the application's rules.

**Coupon code uniqueness** is an invariant ensuring that a canonicalized code identifies at most one coupon within the chosen scope. This invariant must hold during manual creation, automatic generation, bulk import, retry handling, and concurrent requests.

```text
For every namespace N and canonical code K:
  the number of records owning the pair (N, K) does not exceed 1.
```

In this lesson, the chosen namespace is the tenant. A code already issued within a tenant must not be reassigned to another coupon, even if the old coupon has expired, been revoked, or been redeemed. This is an intentional illustrative policy to prevent old links from acquiring new meaning.

Uniqueness does not by itself prove that a coupon is still valid, that the submitter has the right to use it, or that its usage limit has not been exhausted. Those conditions must be checked after the system resolves the exact coupon.

## 2. Distinguishing four commonly confused properties

| Property | Question | Typical mechanism |
| --- | --- | --- |
| Uniqueness | Can this code point to two coupons in the same namespace? | Canonical key and unique constraint |
| Unpredictability | Can an outsider easily find a code that currently has value? | Sufficiently large code space, appropriate random generation, rate limiting guessing |
| Authorization / right subject | Is the actor allowed to use this coupon for this order? | Checking actor, order owner, and authorized recipient |
| No over-redemption | Can the coupon be held or consumed beyond its limit? | State machine, transactions, and conditional updates |

A sequential code can be unique yet easy to guess. A long random code can be hard to guess yet still have a probability of collision. A code that is both unique and hard to guess can still be used by another account if the server does not verify ownership.

It is also necessary to distinguish between **shared coupons** and **individually issued coupons**:

- For shared codes such as a public campaign, there can be a single code record with multiple entitlement or usage records underneath.
- For individually issued codes, each coupon can be bound to a specific beneficiary; knowing the code does not by itself prove the beneficiary's entitlement.

Do not create thousands of coupon records with the same code just to represent thousands of recipients. You can keep a stable coupon identifier and model distribution and consumption using separate tables or objects.

## 3. Choosing the right uniqueness scope

The word “unique” is incomplete without specifying the scope the system uses to resolve the code.

| Scope | Business key | When it may be appropriate | What must be ensured |
| --- | --- | --- | --- |
| Platform-wide | `code_key` | A shared code entry portal with no tenant context | All issuers use the same code allocation mechanism |
| Per tenant | `(tenant_id, code_key)` | Orders always belong to a defined tenant | The API derives tenant from the verified object and permissions |
| Per store | `(tenant_id, store_id, code_key)` | Campaigns and code entry actions are always store-bound | Never look up codes by tenant and code alone |
| Per campaign | `(tenant_id, campaign_id, code_key)` | The user explicitly selects the campaign before entering the code | Every application path knows the exact campaign |

This lesson uses per-tenant uniqueness. Two tenants may both have `SAVE2026`, but the same tenant must not have two coupons owning that code, even if they belong to two different campaigns.

If an API only accepts a code and an order identifier while a tenant has multiple campaigns, a per-campaign unique constraint will not be sufficient for that lookup pattern. Adding `campaign_id` to the unique key may make the constraint easier to satisfy, but it drops the invariant that needs protection.

A useful design rule:

```text
+ The scope used for code lookup
+ The scope of the unique key
+ The scope of the cache
+ The scope of access permissions
must match the same namespace definition.
```

The client must not arbitrarily choose a tenant and cause the server to apply that tenant's code to another order. The server must authenticate the actor, verify permissions on the order, derive the order's tenant, and match it against the loaded coupon.

### 3.1. Internal ID and display code serve different roles

`coupon_id` is a stable internal identifier. `code_key` is a lookup key governed by the code entry rules. Orders and usage history should reference `coupon_id`, rather than resolving back to the coupon via the code string during reconciliation.

A UUID used as `coupon_id` does not prevent two rows from having the same `code_key`. Conversely, a unique key on the code does not replace the record's primary key and foreign-key relationships.

## 4. Canonicalizing codes before checking for duplicates

### 4.1. Defining a single canonicalization function

The system needs a single, specification-consistent canonicalization function across all creation and usage paths:

```text
canonicalize(rawCode) -> code_key or format error
```

Illustrative policy in this lesson:

1. Input must be non-empty and at most 64 characters long before processing.
2. Only ASCII letters, ASCII digits, ASCII hyphen `-`, and leading/trailing ASCII spaces are allowed.
3. Trim leading and trailing ASCII spaces; do not strip internal whitespace.
4. Convert `a-z` to `A-Z` using ASCII mapping.
5. Remove ASCII hyphens, as they are purely for presentation.
6. The resulting string must be 8 to 32 characters long, consisting only of `A-Z` and `0-9`.
7. Do not automatically treat `O` as `0`, `I` as `1`, or accept Unicode lookalike characters.

| Input | Result | Meaning |
| --- | --- | --- |
| `SAVE2026` | `SAVE2026` | Standard code |
| `save-2026` | `SAVE2026` | Same code under the policy |
| ` SAVE-2026 ` | `SAVE2026` | Leading and trailing spaces stripped |
| `SAVE 2026` | Error | Internal whitespace is invalid |
| `SAVE–2026` | Error | En-dash `–` is not an ASCII hyphen |
| `ＳＡＶＥ２０２６` | Error | Fullwidth characters are not accepted |
| String with only spaces or hyphens | Error | No valid code remains after canonicalization |

This is a simple choice for illustration. If a product needs Unicode or needs to keep hyphens as part of the identifier, a different rule must be defined consistently. Never silently change the rules once codes have already been issued.

### 4.2. Same rule across every write and read path

All of the following paths must obey the exact same specification:

- Manual coupon creation API.
- Automatic code generator.
- Imports and synchronization jobs from other systems.
- Coupon validation or application APIs.
- Operational tools and authorized data-repair paths.
- Cache keys, lookup fingerprints, and duplicate reports.

Checking for duplicates on the raw string and canonicalizing only at redemption time is the wrong order. Canonicalize first, then claim ownership of `code_key` within the namespace.

Database collation and data types must also be chosen intentionally. Do not allow one layer to consider two codes distinct while another layer considers them equal. The model in this lesson stores only the ASCII canonical key, using a variable-length string type and comparison semantics suited to that key.

## 5. Enforcing the invariant at the database

### 5.1. Why checking existence before inserting is insufficient

The following flow contains a race condition:

```text
Request A: SELECT code SAVE2026 -> does not exist
Request B: SELECT code SAVE2026 -> does not exist
Request A: INSERT coupon A with SAVE2026
Request B: INSERT coupon B with SAVE2026
```

Both checks may be true at read time. Without an atomic mechanism protecting the key pair, both writes can succeed.

Early checks can help provide feedback to an operator, but the final outcome must rely on a constraint-protected write operation. In-process locks or `synchronized` only coordinate threads sharing that lock within a single process; they do not cover other instances, import jobs, or other tools.

### 5.2. Illustrative schema with PostgreSQL 17

The DDL below focuses on coupon identity. The campaign table is simplified to show the tenant relationship without including full promotion policies.

```sql
CREATE TABLE coupon_campaign (
    tenant_id uuid NOT NULL,
    campaign_id uuid NOT NULL,
    PRIMARY KEY (tenant_id, campaign_id)
);

CREATE TABLE coupon_registry (
    coupon_id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    campaign_id uuid NOT NULL,
    code_key varchar(32) COLLATE "C" NOT NULL,
    state text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_coupon_tenant_code
        UNIQUE (tenant_id, code_key),

    CONSTRAINT ck_coupon_canonical_code
        CHECK (code_key ~ '^[A-Z0-9]{8,32}$'),

    CONSTRAINT ck_coupon_state
        CHECK (state IN (
            'RESERVED', 'ISSUED', 'REDEEMED', 'REVOKED', 'EXPIRED'
        )),

    CONSTRAINT fk_coupon_campaign
        FOREIGN KEY (tenant_id, campaign_id)
        REFERENCES coupon_campaign (tenant_id, campaign_id)
);
```

`UNIQUE (tenant_id, code_key)` protects the key pair. `NOT NULL` is a separate requirement: in PostgreSQL, default unique constraints do not treat null values as equal. `CHECK` validates the canonical key format and does not replace `NOT NULL`. These behaviors are described in the [PostgreSQL 17 Constraints documentation](https://www.postgresql.org/docs/17/ddl-constraints.html).

DDL does not automatically enforce all business permissions. The application layer must still authenticate the creator, check permissions on the campaign, and select the right tenant. Database accounts used for issuance should also be scoped according to the operational model.

This model preserves the unique key across all states. Coupon expiration does not automatically free the code string for another coupon.

### 5.3. Inserting with targeted conflict handling

The example below uses named parameters to illustrate semantics; data access libraries must map them to actual parameter binding mechanisms.

```sql
INSERT INTO coupon_registry (
    coupon_id, tenant_id, campaign_id, code_key, state
)
VALUES (
    :coupon_id, :tenant_id, :campaign_id, :code_key, 'ISSUED'
)
ON CONFLICT ON CONSTRAINT uq_coupon_tenant_code
DO NOTHING
RETURNING coupon_id;
```

With this statement, returning a row means the record was inserted in the current transaction; it does not yet mean the transaction has committed. Returning no rows means it was not inserted due to a conflict on the specified unique key. `DO NOTHING` and `RETURNING` behave this way according to the [PostgreSQL 17 INSERT documentation](https://www.postgresql.org/docs/17/sql-insert.html).

Specifying the exact constraint avoids conflating a duplicate code error with a primary key, foreign key, or invalid data error. Errors other than a code conflict must be handled according to their actual cause.

Do not use `ON CONFLICT DO UPDATE` to automatically transfer an existing coupon to a new campaign or owner. A duplicate code is a failure to allocate a new code; it does not grant permission to modify someone else's coupon.

If catching unique-violation exceptions instead of using the statement above, adhere to the transaction layer's rollback or savepoint mechanism. Do not assume you can catch the exception and keep using the same transaction as if the operation had never failed.

## 6. Random code generation: reducing collisions while still claiming the key

### 6.1. Code space and collision probability

If the alphabet has `A` characters and the random portion has length `L`, the number of possibilities is:

```text
M = A^L
```

When generating `n` independent, uniformly distributed codes, the probability of at least one colliding pair can be approximated as:

```text
P(collision) ≈ 1 - exp(-n × (n - 1) / (2 × M))
```

When the exponent magnitude is very small, `n × (n - 1) / (2 × M)` can be used as an approximation. This is a probabilistic model for an ideal generator; it does not account for seed bugs, state cloning, or manually entered codes.

Examples derived from the formula with a 32-character alphabet and one million codes:

| Random length | Code space | Approximate probability of at least one collision |
| --- | --- | --- |
| 8 characters | `2^40` | About 36.5% |
| 12 characters | `2^60` | About `4.34 × 10^-7` |
| 16 characters | `2^80` | About `4.14 × 10^-13` |

Even when the probability is small, the generator is not proof of uniqueness. The constraint at the key allocation store still determines whether a candidate is actually owned.

A fixed prefix like `VIP-` adds no entropy if everyone knows the prefix. A checksum character helps detect some entry typos, but does not replace the random portion or the unique constraint.

### 6.2. Java example for canonicalization and candidate generation

The example uses Java 17. The generator picks 16 characters from a 32-character alphabet, omitting `I`, `O`, `0`, and `1` to reduce input confusion. The canonicalization function still accepts all ASCII letters and digits per the defined policy, because manual codes may use a broader character set than the generator.

`SecureRandom` is the appropriate generator for random output requiring unpredictability; do not seed it manually with timestamps or account identifiers. Class behavior is described in the [Java 17 SecureRandom API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html).

```java
import java.security.SecureRandom;

public final class CouponCodes {
    private static final char[] ALPHABET =
        "ABCDEFGHJKLMNPQRSTUVWXYZ23456789".toCharArray();
    private static final int GENERATED_LENGTH = 16;
    private static final SecureRandom RANDOM = new SecureRandom();

    private CouponCodes() {}

    public static String canonicalize(String raw) {
        if (raw == null || raw.isEmpty() || raw.length() > 64) {
            throw new IllegalArgumentException("Invalid raw code length");
        }

        int start = 0;
        int end = raw.length();
        while (start < end && raw.charAt(start) == ' ') {
            start++;
        }
        while (end > start && raw.charAt(end - 1) == ' ') {
            end--;
        }

        StringBuilder key = new StringBuilder(32);
        for (int i = start; i < end; i++) {
            char ch = raw.charAt(i);
            if (ch == '-') {
                continue;
            }
            if (ch >= 'a' && ch <= 'z') {
                ch = (char) (ch - 'a' + 'A');
            }
            if (!((ch >= 'A' && ch <= 'Z')
                    || (ch >= '0' && ch <= '9'))) {
                throw new IllegalArgumentException("Invalid code character");
            }
            key.append(ch);
            if (key.length() > 32) {
                throw new IllegalArgumentException("Canonical code too long");
            }
        }

        if (key.length() < 8) {
            throw new IllegalArgumentException("Canonical code too short");
        }
        return key.toString();
    }

    public static String nextCandidate() {
        char[] code = new char[GENERATED_LENGTH];
        for (int i = 0; i < code.length; i++) {
            code[i] = ALPHABET[RANDOM.nextInt(ALPHABET.length)];
        }
        return new String(code);
    }
}
```

`nextCandidate()` only creates a candidate. The caller must not expose the code to users before the record owning the code is committed. If the candidate collides, generate another candidate and retry insertion up to an explicit attempt limit.

Length 16 here is an illustrative choice. Choosing the length for a valuable code requires considering the number of active codes, guessing feasibility, validity period, and benefit value. Do not infer from “low collision probability” that “all code-guessing scenarios are safe.”

## 7. Atomic issuance and distinguishing manual from auto-generated codes

### 7.1. Issuance flow

The pseudocode below assumes the coupon record, idempotency result, and issuance event reside within the same transaction boundary.

```text
issueCoupon(actor, campaignId, requestKey, requestedCode):
    begin transaction

    load campaign in authorized scope
    authorize actor to issue coupons for that campaign
    derive tenant from the campaign

    claim requestKey scoped to actor + tenant + issuance operation
    bind it to campaign and issuance parameters
    if same intent already committed:
        return persisted result after access checks
    reject same key with a different intent

    if a manual code was requested:
        canonicalize the requested code
        attempt the constrained insert once
        if code conflict:
            reject CODE_UNAVAILABLE without changing the existing coupon
    else:
        repeat up to a configured small attempt limit:
            generate and canonicalize a candidate
            attempt the constrained insert
            if inserted:
                stop the loop
        if no insert succeeded:
            fail issuance; do not return an unowned candidate

    persist beneficiary binding and issuance metadata if required
    persist idempotent result and publication event
    commit transaction
    return committed result
```

For manual codes, automatically appending characters to avoid a conflict can violate the operator's intent or approved marketing copy. Return a conflict error so they can choose another code through the proper workflow. For auto-generated codes, retrying internally with a new candidate is reasonable behavior.

If the expected collision probability is very low yet the retry limit is repeatedly hit, inspect the generator, code truncation rules, namespace, or imports. Do not retry infinitely, and do not delete an existing record owning the code to “free up” a candidate.

### 7.2. Publish only committed codes

```mermaid
sequenceDiagram
    participant W as Issuance Worker
    participant D as Database
    participant P as Notification Dispatcher
    W->>D: Begin transaction
    W->>D: Insert code with unique key
    D-->>W: Inserted or conflict
    W->>D: Save result and outbox event if succeeded
    W->>D: Commit
    P->>D: Read committed event
    P-->>P: Send exact code bound to coupon ID
```

If an email is sent before commit, the recipient may receive a code whose transaction later rolls back. If the commit succeeds but the response is lost, a retry without idempotency can issue an extra coupon even though every code string is unique.

The notification dispatcher must process redelivered events using a stable identifier. A code must not be regenerated just because sending an email failed; it must reference the already issued coupon.

## 8. Uniqueness and idempotency protect two different invariants

Suppose the same coupon issuance request is sent twice, each time generating a different code:

```text
Request 1 -> code A committed, but response lost
Request 2 -> code B committed
```

No code is duplicated, yet the customer receives two entitlements instead of one. A unique key on the code cannot prevent this discrepancy.

Conversely, an idempotency key does not guarantee that two independent requests do not choose the same code. Both must be protected:

```text
Each identified issuance intent -> at most one issuance result.
Each (tenant, code_key) -> at most one coupon owning the code.
```

### 8.1. Defining issuance intent

An idempotency record should have a clear scope and be bound to an intent fingerprint. Depending on the API, the fingerprint may include the campaign, beneficiary, quantity, issuance type, and canonicalized manual code.

Reusing a key with different parameters must be rejected rather than returning the coupon from the prior intent as if they were equivalent. Reading a persisted result must still verify caller identity and object access permissions.

Two concurrent requests with the same key must contend on an atomically protected idempotency record. The coupon, recipient entitlement, and success result should commit together if they reside in the same database.

Do not store keys only in the memory of a single instance. Retries can arrive at another instance or occur after a process restart.

### 8.2. Classifying errors properly for retries

| Situation | Appropriate behavior |
| --- | --- |
| Auto-generated candidate hits `uq_coupon_tenant_code` | Generate a new candidate and retry within the limit |
| Manual code already has an owner | Return code-unavailable error without altering the existing record |
| Same idempotency key, same committed intent | Return persisted result after permission checks |
| Same key but different intent | Reject key usage conflict |
| Foreign key or write permission error | Handle data/permission error; do not disguise it as a random collision |
| Transaction aborted due to retryable conflict | Retry the unit of transaction per system mechanism, preserving the intent |
| Connection lost with unknown commit outcome | Recover status using the key; do not blindly issue a new coupon |

If a client or job changes the key on every timeout, it changes the intent identifier and can create additional coupons. Therefore, the retry contract must be specified alongside the issuance API, not hidden solely inside a code-generation function.

## 9. Code lifecycle and reuse risks

### 9.1. Preserving the code-to-coupon mapping

An illustrative state machine for a single-use coupon:

```mermaid
stateDiagram-v2
    [*] --> RESERVED: Code reservation committed
    RESERVED --> ISSUED: Issuance completed
    RESERVED --> REVOKED: Issuance canceled
    ISSUED --> REDEEMED: Successfully consumed
    ISSUED --> REVOKED: Revoked
    ISSUED --> EXPIRED: Business expiration
```

All states retain the same `coupon_id`, tenant, and `code_key`. For multi-use shared codes, a single redemption does not necessarily transition the entire code to `REDEEMED`; a separate usage ledger is needed according to that coupon type's policy.

`RESERVED` in the diagram refers to reserving the code identity, not holding a discount slot for an order. These two types of reservation must be kept distinct in the domain model and API naming.

The valid state list in the DDL only restricts column values and does not prevent invalid state transitions. Transition operations must check the source state, permissions, and corresponding version. Never use a “re-issue” operation to move a consumed coupon back to an unused state.

### 9.2. Why not reissue expired codes under this policy?

Suppose code `GIFT2026` was once exclusively assigned to customer A. After expiration, the system deletes the record or enforces uniqueness only on active codes. That code is then issued to customer B. Customer A's old email or old link can now resolve to a new coupon.

Risks include:

- Holders of old messages accessing the new meaning of the code.
- Reporting and support confusion between two entitlement rounds.
- Stale caches or delayed jobs applying the wrong coupon.
- Old callbacks mutating the state of a record looked up by code.

Under the illustrative policy, retain a registry or tombstone record so the code cannot be reissued. If personal data deletion is required, separate recipient PII from the namespace-reservation record using an appropriate storage design; you do not automatically have to keep all personal data alongside the code forever.

A unique index applied only to `state = 'ISSUED'` enforces a weaker invariant: codes do not collide within the currently issued set. It does not satisfy the lesson's non-reissuance policy.

If a product intentionally reuses code strings seasonally, it must explicitly design namespaces or generations, safe cool-down windows, old link resolution, and cache rules. A simpler approach is to use a distinct code like `SUMMER2027` and keep old mappings stable.

### 9.3. Do not mutate identifier keys as ordinary attributes

After issuance, changing a coupon's `tenant_id` or `code_key` can break distributed links and audit trails. If a code needs to be changed, it is usually better to revoke the old coupon and issue a new one with a recorded replacement relationship.

Callbacks, redemptions, and orders should reference internal IDs along with version or generation where required by the model. Never look up an arbitrary coupon by code string and update its state just because a callback mentions that string.

## 10. Bulk import and multiple issuers

### 10.1. In-batch checks do not replace system-wide checks

In a batch containing both `save-2026` and `SAVE2026`, duplicate detection must occur after canonicalization. An in-memory `Set` can catch duplicates within the batch, but cannot reliably detect records committed by concurrent requests while the import is running.

A proper import flow must:

1. Verify the actor is authorized to issue for the target tenant and campaign.
2. Validate format, canonicalize, and detect intra-batch duplicates.
3. Explicitly choose all-or-nothing or partial-success semantics.
4. Insert through the registry under the same unique key as the regular API.
5. Record deterministic outcomes keyed by batch and row number or row identifier.
6. Publish only coupons that committed successfully.

If partial success is allowed, retries must recognize already-completed rows so they are not reissued. If all-or-nothing is chosen, ensure no codes are dispatched before the transaction for the entire committed unit finishes.

Do not disable unique constraints for faster imports with the intention of deduplicating later. During that window, ambiguous codes can already be issued and redeemed.

### 10.2. A single source of namespace ownership

When APIs, marketing jobs, CRMs, and support tools all issue coupons, they must go through the same registry or a coordination mechanism with equivalent guarantees. Synchronizing via events after each party has already allocated codes only detects duplicates after benefits may already have been published.

For sharded systems:

- Local unique keys on two shards do not automatically establish uniqueness for a namespace spanning both shards.
- If all codes for a tenant are routed to a consistent owner, that registry can protect the tenant scope.
- If partitioning the code space by prefix, the sub-spaces must be genuinely disjoint and enforced across all writers, including manual codes.
- Failover or multi-region writes must preserve the same guarantees; a distributed cache or leased lock does not replace a durable unique key if writes are not correspondingly constrained.

Never claim “globally unique” merely because a column name contains `global` or because each region runs its own random generator.

### 10.3. Lookups and caches must use the same namespace

After canonicalizing the input, coupon lookup must use both the authoritative tenant and `code_key`. A cache key containing only the code can return another tenant's coupon.

Never use `findFirstByCode` to mask duplicate data. If multiple results are encountered in a legacy system, treat it as an invariant violation and block ambiguous decisions through error handling, rather than picking a record in arbitrary order.

Lagged read replicas may not yet reflect a newly issued code. A “not found” read from a replica neither permits bypassing the registry during issuance nor definitively proves a code is invalid where read-after-write consistency is required.

## 11. Secret codes, fingerprints, and key rotation

The example schema stores `code_key` in plaintext to focus on uniqueness. For individually issued codes that act as secrets, evaluate storage, export, and masking in operational tools.

One design option is looking up via a deterministic fingerprint, such as an HMAC of the canonicalized code and unambiguously encoded context. The unique key can then be based on `(tenant_id, fingerprint)` rather than plaintext. This requires key protection and a recovery or resend mechanism if the product requires one.

Key points to preserve:

- The same canonical code in the same namespace must always map to the same uniqueness-checking domain.
- Never use a per-row random salted hash as a uniqueness key and expect duplicate codes to produce the same stored value.
- Overly truncated fingerprints increase collisions; hashing is not an absolute proof that all distinct inputs produce distinct outputs.
- Never handle a fingerprint collision by treating it as ownership of an existing coupon.
- Mask codes in logs; do not use secret codes as metric labels or place them in public URLs when the flow does not require it.

Key rotation can cause the same code to produce a different fingerprint. If the unique key includes `key_id` without a cross-key-version reconciliation mechanism, the same code can be issued again under the new key.

A guaranteed migration strategy is required, such as keeping a stable uniqueness-enforcing fingerprint domain per key management policy, or coordinating transitions and preventing mixed write paths from creating duplicates. Do not assume adding `key_id` to the unique key solves uniqueness.

This is an additional storage choice; it does not replace recipient, expiration, and usage limit checks. High-secrecy codes still need anti-guessing defenses and responses that avoid disclosing other users' coupons.

## 12. Test scenarios

Tests must observe committed state, not just HTTP status codes. For transaction tests, use constraints and concurrency mechanisms matching the deployed database; mock repositories cannot prove a unique constraint actually works.

| Scenario | Test action | Expected result |
| --- | --- | --- |
| Identical code | Create the same code twice in one tenant | Only one coupon owns the code |
| Case difference | Create `save2026` after `SAVE2026` | Conflict after canonicalization |
| Formatting difference | Create `SAVE-2026` after `SAVE2026` | Same `code_key`, no second owner |
| Leading/trailing spaces | Create or apply ` SAVE2026 ` | Resolves to the same key per policy |
| Disallowed characters | Use fullwidth, NBSP, or Unicode dashes | Format rejected; no out-of-spec variants created |
| Length boundaries | Canonical input lengths 7, 8, 32, and 33 | Only 8 and 32 are valid among the four |
| Two campaigns, same tenant | Same code across two campaigns | Conflict under the chosen namespace |
| Two different tenants | Same code across two tenants | Allowed; each flow resolves only its own tenant |
| Tenant spoofing | Client sends a tenant different from the authorized order or campaign | Blocked before cross-scope issuance or application |
| Concurrent creation of same code | Two transactions attempt to claim the same key simultaneously | At most one owning record commits |
| First owner rolls back | Transaction that won the lock first rolls back | No code published for the failed transaction; another transaction may attempt ownership per DB semantics |
| Auto-generated candidate collision | Test generator returns an existing code, then a new one | Bounded retry, and only the successfully inserted code is issued |
| Candidates always collide | Test generator always returns an existing code | Controlled failure; never returns an unowned candidate |
| Non-duplicate-code error | Trigger FK, permission, or connection error | Does not mask the error behind a code-regeneration loop |
| Retry with same intent | Commit succeeds, response lost, resend with same key | Same coupon ID and result; no second coupon issued |
| Key reused for different intent | Change campaign or beneficiary while keeping the key | Idempotency conflict rejected |
| Two independent keys, same manual code | Two intents create the same code | Unique key still blocks a second owner |
| Expired or redeemed code | Recreate the same code on a new coupon | Blocked under the non-reissuance policy |
| Import with duplicate variants | One batch contains two forms of the same canonical code | Intra-batch duplicate detected without bypassing DB constraints |
| Import vs. API contention | Concurrent issuance of the same code across two write paths | Both governed by the registry protection |
| Under-scoped cache | Two tenants query the same code sequentially | No cross-tenant coupon returned |
| Pre-commit publication | Force rollback after the insert step | No notification contains an uncommitted coupon |
| Fingerprint rotation | Same code attempted under two key versions | Does not create two owners in the same namespace |

### 12.1. Creating real contention in tests

To test race conditions, advance two transactions to the same lock-acquisition step and release them using a test synchronization barrier. Two sequential calls succeeding and failing do not prove concurrent safety.

When two transactions both attempt to commit the same `(tenant, code_key)`, verify:

```text
COUNT(coupon_registry for the key pair) <= 1
every successful issuance result points to the exact committed record
no issuance event exists for the rolled-back coupon
the existing coupon does not change campaign, recipient, or state due to the conflict
```

In candidate collision tests, the generator may be replaced with a controlled source of values. That serves to reproduce failures; the production generator must still use an appropriate cryptographic random source.

### 12.2. Properties of the canonicalization function

For every valid input under the policy:

- `canonicalize(canonicalize(x))` must equal `canonicalize(x)`.
- The returned key always matches `[A-Z0-9]{8,32}`.
- Adding ASCII hyphens for formatting or lowercasing ASCII letters does not change the key, provided the input stays within length limits.
- No input consisting solely of spaces and hyphens produces a valid key.
- Issuance and redemption layers must produce identical results on the same canonical test corpus.

These properties help prevent a parser change from drifting code semantics. They do not replace DB, authorization, or idempotency tests.

## 13. Introducing constraints into a system with existing data

Do not simply add a unique key and assume legacy data is safe. If raw codes were stored previously, canonicalization may cause multiple rows to converge on a single key.

A migration plan must specify:

1. The namespace and canonicalization rules to be used post-migration.
2. Groups of records sharing the same canonical key, including expired or soft-deleted codes.
3. How to resolve each group without shifting usage history onto the wrong coupon.
4. How to block or coordinate write paths while adding keys and constraints.
5. When all lookup paths switch over to the canonical key.
6. How to maintain compatibility for already-sent links, if required by policy.

Do not arbitrarily pick the newest row as the “correct record” and delete the rest. Orders, recipient entitlements, and issuance evidence may reference each coupon ID. Conflict resolution is a business decision requiring reconciliation data.

Changing canonicalization rules is also semantically a namespace change. For example, starting to strip hyphens can merge two codes that were previously treated as distinct. Check for conflicts before rolling out new rules rather than just editing the input parser.

## 14. Error monitoring and limiting information disclosure

For code creation APIs used by authorized operators, reporting that a code is unavailable helps them choose another value. However, there is no need to return full details of the coupon occupying that code if the actor lacks permission to view that record.

For customer-facing code entry APIs, responses must avoid turning the endpoint into an enumeration oracle for personal coupons or owners. Object-level authorization must still run after code resolution, even when codes have high randomness.

Useful operational telemetry can include tenant, campaign, issuance type, candidate retry count, conflicting constraint name, and request ID. For individually issued codes, log internal identifiers or masked values instead of full codes. Never log the secret key used for fingerprints.

An abnormal collision rate relative to the expected code space may indicate generator bugs, string truncation, faulty canonicalization, or multiple issuers not sharing the registry. Separate code collision metrics from idempotency errors and transaction errors to avoid fixing the wrong root cause.

## 15. Applying this when designing or reviewing coupons

Start by writing the exact statement of “where and for how long a code is unique.” Next, define the canonicalization function, key storage type, and resolution logic shared by every endpoint.

Trace the issuance flow up to commit: identify the unique key protecting the namespace, how colliding candidates are handled, how retries with the same intent work, and where codes are published. Trace the redemption flow: identify where the tenant comes from, the actor's permissions on the order, and the relationship between the coupon and the beneficiary.

A system that protects uniqueness well does more than generate visually distinct strings. It preserves a stable mapping from canonical code to coupon, even under concurrent writers, dropped connections, re-imported data, or coupons that have reached the end of their usage lifecycle.
