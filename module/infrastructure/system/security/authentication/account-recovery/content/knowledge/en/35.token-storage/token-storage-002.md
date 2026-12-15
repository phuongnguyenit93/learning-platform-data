# Token lookup strategy

## 1. Token lookup finds a candidate, not authorization

In account recovery, a **token lookup strategy** is how the server locates the record corresponding to a token presented by a user. A good strategy must look up quickly, avoid storing the token secret in plaintext, and never accidentally allow a token to affect the wrong account or wrong purpose.

There are three separate questions:

1. **Lookup:** Which record could this token belong to?
2. **Verification:** Does the presented secret match the stored verification data?
3. **Authorization and consumption:** Does that record still permit this action, and did the request win the single-use claim?

For example, finding a record with a matching selector does not mean the sender knows the secret portion. Even when the secret matches, the token may be expired, revoked, already used, or belong to a canceled recovery flow.

```text
Input
  → validate format
  → find candidate record
  → verify secret
  → check account, tenant, flow, purpose, and state
  → atomically consume alongside the authorized action
```

Password reset tokens need to be securely generated, bound to the user, securely stored, time-limited, and single-use. These requirements are stated in the [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html). The lookup approaches in this article are illustrative designs to satisfy those requirements, not a mandatory OWASP schema.

## 2. Choosing a strategy by secret type

Storage and lookup cannot be decided merely because a data field is named `token`.

| Data type | Characteristics | Typically suitable lookup direction |
| --- | --- | --- |
| Long random token from CSPRNG | Guessing space is large enough if generated and kept secret properly | Indexed digest or selector + verifier |
| Short code such as OTP | Few possible values to try | Identify challenge/flow first, then verify code and rate-limit attempts |
| Backup code | Single-use; entropy depends on generation | Search within the exact account's code set, protect verifier according to entropy |
| Signed token such as JWT | Structure and signature can be verified, yet still has a lifecycle | Fully validate token and check state if revocation or single-use is needed |

A signed JWT does not solve the single-use problem on its own. If the system needs to know whether `jti` has already been used or whether the recovery flow has been revoked, server-side state is still required.

This article mainly uses the example of a **sufficiently strong random** recovery token. The fast-hash choices in the examples must not be applied mechanically to user passwords or six-digit codes.

### 2.1. Avoid storing plaintext tokens just for easy lookup

The following design is convenient, but turns a database copy into a store of still-valid recovery authority:

```sql
SELECT *
FROM recovery_token
WHERE raw_token = :presented_token;
```

Encryption at rest or disk encryption does not replace minimizing secrets in the table. If an application or a dump can read plaintext tokens, an attacker can try presenting them again.

A verifier design does not need to recover the original token just to compare. The server transforms the input using a chosen rule and compares it against the stored data.

Do not place plaintext tokens in indexes, SQL logs, tracing, cache keys, or error messages. Keeping only digests in the primary table means little if the proxy tier still logs full URLs containing tokens.

## 3. Option A: direct lookup by digest

Suppose the server generates 32 random bytes using a CSPRNG and encodes them into a base64url string in a fixed format. This is an illustrative parameter of the design.

When issuing the token:

```text
secret = CSPRNG(32 bytes)
token_to_user = base64url_without_padding(secret)
lookup_digest = SHA-256(secret)

Store:
  lookup_digest
  account_id, recovery_flow_id, purpose
  expires_at, consumed_at, revoked_at
```

When receiving the token:

```text
Decode strictly according to the issued format.
Compute SHA-256 over the same byte representation.
Look up using an indexed lookup_digest.
Check all usage conditions before modifying the account.
```

The rationale for choosing a fast hash here is that the secret has high entropy, not because SHA-256 makes every kind of input hard to guess. If the input only has one million values, a hash still allows exhausting that small space when an attacker holds a dump.

### 3.1. Keyed digest

Another option is:

```text
lookup_digest = HMAC-SHA-256(K_lookup, encode(context, secret))
```

Where:

- `K_lookup` is a server-managed key kept separate from token data.
- `context` may include token type, tenant, and purpose under a fixed rule.
- `encode` must clearly delimit fields, such as length prefixing; avoid arbitrary string concatenation that introduces ambiguity.
- Records carry a key version to support the key lifecycle.

HMAC helps separate the ability to verify secrets from merely possessing a dump, provided the key is not leaked alongside the data. If both the application and the key are compromised, do not treat this as an intact layer of protection.

The server must compute the digest from the received token. An endpoint that accepts a client-supplied `lookup_digest` instead of the secret turns the digest stored in the database into another bearer token.

### 3.2. Indexes and uniqueness

A query pattern for a key-versioned HMAC design:

```sql
SELECT id, account_id, recovery_flow_id,
       expires_at, consumed_at, revoked_at, version
FROM recovery_token
WHERE tenant_id = :tenant_id
  AND purpose = :server_selected_purpose
  AND lookup_key_version = :key_version
  AND lookup_digest = :computed_digest;
```

A unique constraint can be placed on the same tuple of fields if that is the design's identity contract. The digest column should be a byte type or fixed representation with exact comparison; do not use case-insensitive collation rules for cryptographic data.

According to [PostgreSQL documentation on unique indexes](https://www.postgresql.org/docs/18/indexes-unique.html), a unique constraint can apply to a single column or a combination of columns. Uniqueness prevents ambiguous data; it does not perform recovery authorization checks on its own.

## 4. Option B: selector for lookup, verifier for proof

A token can consist of two independent parts:

```text
r1.<selector>.<verifier>
```

Design example:

- `r1` identifies the format version.
- Selector is 16 random bytes, used as the record lookup key.
- Verifier is another 32 random bytes, used as the authorizing secret.
- Both parts are base64url-encoded under a fixed rule.

The selector must not be treated as a secret sufficient for account recovery. Leaking the selector might expose activity correlation or help an attacker focus attempts, but it must never allow resetting a password on its own.

When issuing the token, the server stores the selector and verification info for the verifier, not the plaintext verifier:

```text
verifier_mac =
  HMAC-SHA-256(
    K_version,
    encode("recovery-verifier-v1",
           tenant_id, account_id, recovery_flow_id,
           purpose, selector, verifier)
  )
```

The formula is an illustrative model. The `encode` format, versioning, and key management must be defined consistently in the implementation.

When redeeming:

1. Parse the token and extract the selector.
2. Locate the single candidate record using the selector.
3. Read the key version and context from the stored record.
4. Compute the MAC from the user-presented verifier and that context.
5. Compare the MAC against the stored value using a comparison function whose timing does not depend on the position of the differing byte.
6. Only upon a match, proceed to check authorization and state.

Do not accept a client-supplied `account_id` to override the record's account. If the endpoint has an account or tenant in its context, it must verify them against the retrieved record.

### 4.1. Why not scan every hash?

If each token is stored using a function with its own salt, the same input does not produce the same hash string. You cannot compute a single hash from the input and use equality to query across all records directly.

An anti-pattern is reading all active tokens and running a CPU-expensive verification function row by row. As data grows, every invalid request can force the server to perform many costly computations.

A selector decouples finding the row from verifying the secret. After locating a single candidate, the server can apply the verifier mechanism suited to the secret type without scanning the whole table.

For sufficiently strong random tokens, HMAC or a digest may fit depending on the threat model. For low-entropy secrets, an appropriate offline-resistant storage method must be chosen; do not assume that having a selector makes a fast hash safe enough.

## 5. Illustrative schema and queries

The PostgreSQL schema below is for the selector + verifier MAC option with long random tokens:

```sql
CREATE TABLE recovery_token (
    id                  UUID PRIMARY KEY,
    selector            BYTEA NOT NULL UNIQUE,
    verifier_mac        BYTEA NOT NULL,
    mac_key_version     SMALLINT NOT NULL,
    tenant_id           UUID NOT NULL,
    account_id          UUID NOT NULL,
    recovery_flow_id    UUID NOT NULL,
    purpose             TEXT NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL,
    expires_at          TIMESTAMPTZ NOT NULL,
    consumed_at         TIMESTAMPTZ,
    revoked_at          TIMESTAMPTZ,
    version             BIGINT NOT NULL DEFAULT 0,
    CHECK (octet_length(selector) = 16),
    CHECK (octet_length(verifier_mac) = 32),
    CHECK (expires_at > created_at)
);
```

Relationships to account, tenant, and recovery flow need to be protected with constraints or transactional logic suited to the actual system. This schema illustrates lookup data; it does not replace the module's full domain model.

Because the selector has a table-wide unique constraint, the query cannot arbitrarily pick among multiple candidates:

```sql
SELECT id, selector, verifier_mac, mac_key_version,
       tenant_id, account_id, recovery_flow_id, purpose,
       expires_at, consumed_at, revoked_at, version
FROM recovery_token
WHERE selector = :decoded_selector
  AND tenant_id = :resolved_tenant
  AND purpose = 'PASSWORD_RESET';
```

Tenant and purpose are not permissions that a token declares for itself. The endpoint determines the allowed purpose; the tenant is derived or verified through a validated routing context.

A unique selector simplifies the lookup path. If a duplicate selector is generated during token issuance, generate a new value; do not update an old record to “reuse” a selector.

Do not use `LIKE`, prefix matching, or verifier truncation to speed up queries. Queries must locate the exact candidate and verify the full secret. The fact that the selector is a searchable public part does not relax protection requirements for the verifier.

### 5.1. Adding indexes for real queries

Besides the lookup index, the system may need:

- An index on `expires_at` for batch cleanup.
- An index by account and purpose to revoke related tokens.
- An index by recovery flow to manage a process's lifecycle.

Do not add every column combination mechanically. Indexes increase write cost and storage size; a cleanup index does not necessarily substitute for a token lookup index.

For multi-column indexes, column order affects how the search range is narrowed. See [PostgreSQL documentation on multicolumn indexes](https://www.postgresql.org/docs/18/indexes-multicolumn.html). Design must be based on actual query predicates; do not assume that having an index somewhere makes every lookup path efficient.

## 6. From lookup to token consumption

A processing flow can be described as follows:

```text
validateInputFormat(request.token)

parts = decodeStrictly(request.token)
candidate = findBySelector(parts.selector, expectedTenant, expectedPurpose)

if candidate does not exist:
    reject with generic message

key = allowedKeyRegistry.get(candidate.macKeyVersion)
if key is unusable:
    grant no permission; handle operational error appropriately

computedMac = mac(key, storedContext(candidate), parts.verifier)
if not constantTimeEquals(computedMac, candidate.verifierMac):
    record attempt appropriately and reject

BEGIN
    Recheck the token, account, and related recovery flow.
    Confirm version and constraints have not changed after verification.
    Confirm not expired, not used, and not revoked.
    Confirm required evidence and risk conditions.

    Consume the token via conditional update.
    Perform the permitted action in the same transaction
      when the data resides in the same database.
    Write audit/outbox if applicable.
COMMIT
```

An illustrative consumption statement after the verifier has been verified:

```sql
UPDATE recovery_token
SET consumed_at = clock_timestamp(),
    version = version + 1
WHERE id = :verified_token_id
  AND tenant_id = :verified_tenant_id
  AND account_id = :verified_account_id
  AND recovery_flow_id = :verified_flow_id
  AND purpose = 'PASSWORD_RESET'
  AND version = :verified_version
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > clock_timestamp()
RETURNING id;
```

If exactly one row is not updated, do not change the password or create new recovery authority. If the mandatory business change fails, the transaction must roll back the consumption state as well.

The `version` column only helps when every modification relevant to token verification follows the version-update rule. It does not automatically protect state stored in the account or recovery flow tables; those objects require their own locking or version checks per design.

A request may succeed at lookup yet lose to another request at consumption time. Therefore, an earlier read result must not be cached as a reusable authorization decision.

## 7. Input parsing and avoiding multiple representations for the same secret

The lookup path is typically a public endpoint, so work must be bounded before accessing the data store or calling a key service.

For the `r1.selector.verifier` format, the server must clearly specify:

- Maximum total length and exact number of segments.
- Accepted character set.
- Supported format versions.
- Whether padding is permitted.
- Byte length of each segment after decoding.
- How non-canonical base64url encodings are handled.

Do not arbitrarily lowercase tokens, truncate characters, strip internal whitespace, or URL-decode multiple times. These operations can collapse different tokens into one value or cause proxies and applications to interpret input differently.

A simple option is to accept only the canonical representation issued by the server: decode, check length, and re-encode under a fixed rule to compare. If additional representations must be supported for compatibility, the rule must be defined consistently across every processing path.

Queries must use bound parameters. Never concatenate selectors or tokens into SQL strings. Parse errors must be handled with bounds, without producing stack traces containing the raw token in logs.

## 8. Short codes and backup codes need dedicated strategies

### 8.1. Do not look up an account solely by an OTP

A six-digit code can appear simultaneously across multiple challenges. Do not do:

```text
Find record where code = "123456"
Take the first account found
Allow resetting that account's password
```

Instead, identify the challenge or recovery flow via a context-bound identifier, and then check the code against that exact record:

```text
challenge_id → one specific challenge
challenge → account, tenant, flow, purpose
submitted_code → verify that challenge's secret
```

A challenge ID does not grant authority on its own either. It only identifies where the code should be checked.

With short codes, an attacker holding a dump can exhaust the input space if the verification data allows it. A per-record salt does not make the number of tryable values larger; a fast salted hash can still be exhausted when the code space is small.

Choose verifier protection suited to the threat model, separate keys if using a keyed mechanism, and enforce online attempt limits. If the secret type or requirements call for salted, computationally expensive password hashing, locate the challenge first and then verify a single verifier; do not fall back to storing plaintext codes just because indexing is hard.

Failure counters must be updated atomically. Limiting by IP alone is insufficient when an attacker distributes requests; challenge, account, or other appropriate scopes must also be considered. Do not inadvertently lock out an account just because a stranger sends recovery requests to it.

### 8.2. Backup codes are not all alike

If backup codes are generated long and randomly, protection can differ from a short code meant for easy manual entry. Evaluate actual entropy rather than inferring from displayed character count if part of it is just separators or public metadata.

A code ID or selector can be used to locate a code, or verification can check within a small bounded set belonging to the exact account after context has been established. Do not scan backup codes across all users.

After successful verification, the backup code must still be consumed atomically. Locating the right verifier does not allow the code to be used a second time.

## 9. Key rotation, caches, and data replicas

### 9.1. Key version differs from format version

`r1` may describe how to parse the token, whereas `mac_key_version` describes the key used to generate the MAC. The two concepts must be managed separately.

With selector + verifier, the server locates the record first and reads the key version from managed data. That version must belong to an allowlist. Never turn a client-supplied string or anomalous record value into an arbitrary path to the secret manager.

With full-token HMAC lookup, the server needs to know which key to use to compute the search value. Options include:

- Including a public version identifier in the token format and validating it against an allowlist.
- Trying a small, fixed number of currently accepted keys during a transition period.

Do not try the entire key history or scan all tokens when a lookup fails to match. Never fall back to plaintext tokens or a weaker algorithm just to “make the lookup work.”

From an old MAC, the server cannot compute a new MAC for the same secret without the original secret. Therefore, key rotation plans must account for token lifetimes: keep old keys for an allowed transition window, revoke affected tokens, or migrate when the user actually presents the secret in a controlled operation.

Emergency rotation after an incident may force invalidating pending tokens. Do not keep accepting a key assessed as compromised merely to spare users from restarting the flow.

### 9.2. Cache must not become an independent source of authority

A cache may hold a selector-to-token-ID mapping to reduce lookup cost. However:

- Do not use plaintext tokens as cache keys.
- Do not treat a cache hit as proof that the verifier matched.
- Do not use a stale `ACTIVE` result to bypass current consumption state.
- Final acceptance must rely on authoritative state and an atomic operation.
- A cache miss is not proof that an account does not exist.

If Redis is used as the primary state store, the design must specify the atomicity of check-and-consume operations, data-loss policy, replication, and failover. Merely setting a TTL on a key does not guarantee single-use semantics across all scenarios.

### 9.3. Replicas and backups can carry stale state

A lagging read replica might not yet see a newly issued token or might still show a token as unconsumed. Do not make final decisions solely from state read off a replica.

Lookups on replicas, if any, require a clear consistency policy; confirmation and consumption operations must resist stale data. Do not retry by dropping state predicates after seeing differing results across nodes.

A restored backup can also resurrect the “unused” state of an already-consumed token. The recovery plan must specify how to invalidate old recovery authority, such as a consistently managed valid key/epoch or revoking all pending tokens where appropriate. Simply restoring a table and trusting all old state can create a replay path.

## 10. Responses, observability, and design choices

### 10.1. Failed lookups must not leak secrets

Cases such as missing selector, wrong verifier, expired token, already used, or revoked can be classified internally. Public responses need not reveal the corresponding account, consumption time, or device status.

Using an appropriate comparison function for verifiers reduces leaks from the comparison itself, but does not automatically make the whole endpoint take strictly equal time. Database queries, caches, key-service calls, and execution branches still affect latency. Error paths must be designed consistently, with abuse controls, and avoid disclosing unnecessary details.

Do not use long sleeps as the sole mitigation for timing differences. That can turn the endpoint into a cheap resource-exhaustion vector for attackers.

### 10.2. Operational telemetry

Useful signals to observe:

- Lookup latency and number of candidates returned.
- Rates of format errors, missing records, or verifier mismatches.
- Key retrieval errors and usage rate of old key versions.
- Number of consumption conflicts after a successful lookup.
- Cleanup throughput and index size.

Do not put tokens, verifiers, OTP codes, or full MACs into logs and metric labels. Use correlation IDs or internal token record IDs when investigation is needed, with appropriate access controls and retention periods.

Expired records can be cleaned up in batches, but cleanup does not replace checking `expires_at` on the redemption path. A row still existing in the table does not mean the token is valid.

### 10.3. Decision table

| Condition | Options to consider | Invariants to preserve |
| --- | --- | --- |
| Long, random token; simple design needed | Indexed digest | Canonical parsing, never accept digest instead of secret, check state |
| Want to decouple lookup key and secret | Selector + verifier | Selector grants no authority, verify full verifier |
| Need to separate verification capability from dumps | Separately managed keyed mechanism | Key lifecycle, allowed version list, no weak fallback |
| Short code or low-entropy backup code | Locate exact challenge/code set first, then verify | Offline guessing protection and online attempt limits |
| Multiple instances or caching | State store with consistent consumption decision | Never authorize from cache hit or stale copy |

For example, a request containing selector S and verifier V may locate a record for account A. If V is wrong, no authority is granted. If V is right but the token is already used, no new authority is granted either. Only when the secret matches, all constraints remain valid, and the consumption update succeeds is the token-authorized action committed.

A lookup design meets its goal when candidate retrieval is cheap enough to operate, stored data does not become a replayable secret, and every lookup result still passes through an accurate authorization decision.
