# Hashing Across Multiple Nodes: Password Consistency and Security in Distributed Systems

When an authentication service moves from a single process to **multiple nodes** behind a load balancer, creating and verifying password hashes still relies on familiar cryptographic principles: **passwords must not be stored in plaintext, hashes must be produced by an approved password KDF with a unique salt and appropriate work factor, and verification must use the exact parameters of the stored record**. However, distributed systems introduce harder problems: **inconsistent library versions, database replicas reading stale data, rehash running concurrently with reset, unevenly applied resource limits, pepper/key service outages, and slow propagation of session revocation state**.

**Hashing across multiple nodes** is not a new cryptographic algorithm, nor is it "splitting a password into pieces and computing a distributed hash" for every login. In this article, the term refers to how **multiple application servers simultaneously perform password hash creation/verification and jointly manage a credential store** while still preserving security invariants under concurrency, failures, and rolling deployments.

This article belongs to the **Distributed Systems** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module's scope covers how to store and verify passwords against offline guessing attacks, distinguishing one-way password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, using salts, tuning computational cost, upgrading hashes, and protecting the login flow. This article connects that knowledge to multi-node architecture, consistency, availability, and safe operations at scale.

**Key takeaway:** a password hash created by node A must be verified accurately by node B according to the **stored metadata**; at the same time, no node may overwrite a newer credential, grant access based on revoked authentication state, or lower the work factor to evade overload. These guarantees require coordinating **cryptography, database transactions, rate limiting, session management, and deployment policy**.

## 1. Security Invariants That Must Hold on Every Node

Before designing, identify what **must not change** when the node count grows from one to hundreds.

1. **One authoritative hash creation policy:** new hashes use the server-approved algorithm and work factor; clients never decide cost, salt, or algorithm.
2. **Unique salt on every creation:** whichever node creates a hash uses a suitable CSPRNG to generate a new salt, independent of hostname or timestamp.
3. **Verify according to the record:** whichever node verifies uses the **stored** salt, cost, algorithm, and encoding policy, not new-hash creation parameters to guess how to verify old records.
4. **No plaintext storage:** do not put passwords into queues, shared caches, tracing, logs, or events for another node to hash "when idle".
5. **Prevent old updates from overwriting new ones:** rehash/change/reset are coordinated using credential versions and conditional updates.
6. **Enforce account state:** account locks, forced resets, MFA, and session revocation must take effect at every access-granting point.
7. **Aggregate load limits:** scaling out nodes must not let a bot try unlimited passwords or exhaust KDF RAM across the cluster.
8. **Compatibility during rolling deployment:** old nodes must be able to read formats written by new nodes, or writing the new format must wait until sufficient verification capability is deployed.
9. **Risk-based failure handling:** network partitions, KMS errors, and replica lag must not automatically become excuses to skip MFA, drop pepper, or create weak hashes.
10. **Observability without leaking secrets:** track errors, latency, policy versions, and conflicts without outputting passwords or tokens.

These invariants matter more than the choice of framework or orchestrator. A Kubernetes cluster, a VM fleet, and a serverless environment can all violate them if policy is not enforced uniformly.

## 2. Why Multiple Nodes Create a New Class of Risks

In a single-process application, every request can run the same code version and configuration at any given time. In a distributed application:

- A registration request might hit **node A**, while a login request hits **node B**.
- Node A has raised the Argon2id work factor, but B still runs an **older library or policy**.
- Node C verifies against a database **replica that has not yet received a password reset**.
- Node D has a local rate limit, but a bot distributes requests across all nodes.
- Node E runs memory-heavy rehashes while node F handles a burst of resets.
- KMS may be available in one region while timing out in another.
- A session JWT issued by node G might still be accepted by node H even though the account was just revoked.

### Reference Architecture

~~~mermaid
flowchart TD
    U["User / Client"] --> EDGE["TLS endpoint + WAF / gateway"]
    EDGE --> LB["Load balancer"]
    LB --> A["Auth node A"]
    LB --> B["Auth node B"]
    LB --> C["Auth node C"]
    A --> RL["Distributed abuse / rate-limit service"]
    B --> RL
    C --> RL
    A --> KMS["KMS / HSM / Secret manager if using pepper"]
    B --> KMS
    C --> KMS
    A --> DBP["Credential authoritative store / primary"]
    B --> DBP
    C --> DBP
    DBP --> DBR["Read replica that may lag"]
    A --> SESS["Session / revocation state"]
    B --> SESS
    C --> SESS
    DBP --> O["Transactional outbox"]
    O --> N["Notification worker"]
~~~

Not every product needs every component. However, the diagram clarifies **responsibilities**:

- **Application nodes:** receive requests, normalize input according to policy, run bounded KDFs, and enforce login/MFA.
- **Credential store:** serves records and atomic updates; protects credential versions.
- **Shared risk controls:** rate-limit/abuse state broad enough that it cannot be bypassed by switching nodes.
- **Session service or epoch mechanism:** ensures reset/revocation is enforced at token-accepting APIs.
- **KMS/HSM:** manages additional secrets such as pepper if used by the architecture.
- **Outbox:** ensures events/notifications related to credential changes are neither lost nor emitted before commit.

**A load balancer is not a password hash security mechanism.** Sticky sessions can reduce complexity for a single flow, but they do not replace persistent state, CAS, shared rate limiting, or epoch checks.

## 3. Hashing the Same Password on Two Nodes: Same or Different?

Suppose the same plaintext password `P` is sent to node A and node B:

~~~text
Node A:
  salt_A = secureRandom(16 bytes)
  hash_A = Argon2id(P, salt_A, m, t, p)

Node B:
  salt_B = secureRandom(16 bytes)
  hash_B = Argon2id(P, salt_B, m, t, p)
~~~

**`hash_A` and `hash_B` are normally different**, because `salt_A` and `salt_B` are independent. Creating a new hash **is not an operation that produces identical outputs across nodes** when it generates its own salt.

If node B needs to verify a record created by node A:

~~~text
stored = {
  algorithm: Argon2id,
  salt: salt_A,
  params: {m, t, p},
  digest: hash_A
}

Node B:
  prepared = preparePassword(candidate, stored.encodingPolicyId)
  valid = verifyKdf(stored.algorithm, prepared, stored.params, stored.salt, stored.digest)
~~~

If the candidate is correct and the record is intact, verification must succeed on B even if B has **different default parameters for creating new hashes than A**. The condition is that node B **supports and accepts the stored format/algorithm/parameters**.

### Two Types of Consistency

| Type | Question | Required Condition |
|---|---|---|
| **Verification consistency** | Can node B verify a hash created by A? | Same byte rules, format, algorithm, salt, and parameters from the record |
| **Creation policy consistency** | Do two nodes at the same time create hashes matching the target policy? | Controlled distribution and rollout of config/versions |

Do not use a "`hashA === hashB`" test to check consistency across nodes. **The right test** is "a hash created at A must verify at B; a hash created at B must verify at A", given valid inputs and metadata.

## 4. Cluster-Wide CSPRNG Salts: No Central Salt Generator Needed

A salt is a **random, non-secret** value, usually stored directly inside the encoded hash. Each node can generate its own salt using the OS CSPRNG or an approved password hashing library.

**Do not:**

- Use `nodeId + timestamp` instead of entropy.
- Use email/account ID as the salt.
- Share one salt across the entire cluster so that "every node produces the same result".
- Generate salts via an insecure pseudo-random generator seeded with time.
- Force every node to call an unnecessary central salt-issuing API, creating a bottleneck and single point of failure.

When using independently generated 128-bit salts, the probability of collision is low in a practical system. One can note the approximate collision probability via the *birthday bound*:

\[
\Pr[\text{salt collision}] \approx \frac{n(n-1)}{2^{129}}
\]

with `n` salt generations and assuming uniform, independent sampling from a 128-bit space in the small-probability regime. There is no need to scan the entire database to guarantee absolute uniqueness on every hash creation.

**Salt is not pepper.** Salt is usually public; pepper is a server-side secret requiring a completely different distribution and key management mechanism. Do not use a "secret cluster salt" to replace pepper or per-record salts.

## 5. Hash Formats and Metadata Must Be Self-Describing

A mixed cluster may store Argon2id, bcrypt, scrypt, and PBKDF2 during a migration.

| Algorithm | Metadata Needed for Verification | Cluster Sensitivity |
|---|---|---|
| **Argon2id** | Version, memory `m`, time `t`, parallelism `p`, salt, digest | New/old nodes must parse PHC strings without exhausting RAM |
| **bcrypt** | Prefix/version, cost, salt, digest | Libraries may differ on 72-byte behavior and encoding |
| **scrypt** | `N/r/p`, `dkLen`, salt, digest, schema | A node must not accept arbitrary costs that cause OOM |
| **PBKDF2-HMAC** | PRF, iterations, `dkLen`, salt, digest | Legacy verifiers must read old iterations instead of new defaults |

Illustrative PHC format example:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
~~~

The string above only describes structure, not a valid hash. Metadata outside PHC may include `encodingPolicyId`, `pepperKeyVersion`, `credentialVersion`, and `hashPolicyVersion`.

### A Clear Record Contract

~~~text
AccountCredential:
  accountId
  encodedPasswordHash
  encodingPolicyId
  hashPolicyVersion
  pepperKeyVersion            # if applicable
  credentialVersion
  changedAt
~~~

Do not store only a bare hex digest without algorithm or salt. When running multiple application versions, missing metadata makes it **impossible for node B to know how to verify** a record created by node A.

### Pre-KDF Guards

A malformed hash string or corrupted record can declare huge memory costs, abnormal iterations, or an unsupported format. Before allocating RAM/CPU, the verifier must:

1. Validate record size and syntax.
2. Check that the algorithm/version is in the allowlist.
3. Check that cost parameters and salt/digest lengths are within permitted bounds.
4. Select the exact implementation for the stored format.
5. Enforce KDF concurrency/rate limits and return a generic login failure.

Record metadata in the database does not mean it is **always unconditionally trustworthy**. In the event of data tampering or a record-writing bug, an attacker could exploit expensive verification calls to cause DoS.

## 6. Every Node Must Apply the Same Password → Byte Rules

Password KDFs operate on bytes, not visual characters on screen. Two visually similar Unicode strings can have different byte sequences.

Example:

~~~text
"é" precomposed:   U+00E9        -> UTF-8 C3 A9
"e" + accent:      U+0065 U+0301 -> UTF-8 65 CC 81
~~~

If node A uses `NFC` while B uses raw UTF-8, the same user could register on A and then be rejected when logging in on B. If A automatically `trim`s while B preserves whitespace, the password can be altered unintentionally.

**Mandatory rules:**

- Maintain a **versioned encoding/normalization policy**; for example, `utf8_raw_v1` or `utf8_nfc_v2`.
- Verify according to the **stored record's policy**, not the node's new default policy.
- Create/change/reset according to the current server-approved target policy.
- Do not automatically `trim`, lowercase, strip diacritics, drop zero-width characters, or switch NFC/NFKC without an explicit policy.
- Never let the frontend or an individual node dictate the verification version of a record.
- Check input length in bytes and library behavior; with bcrypt, note that many implementations **only process the first 72 bytes**, not 72 characters.

### Risk of Changing Libraries Together With Policy

A newer version of a bcrypt or password hasher library may handle input/encoding differently from an older version. If you switch from bcrypt to Argon2id at the same time as changing NFC/NFKC, it is very hard to separate KDF issues from byte-policy issues. **Phase changes separately when possible** and use cross-node test vectors to ensure compatibility.

## 7. Rolling Deployment: Deploy Reader Before Writer

A very common mistake:

~~~text
Node A (v2): creates a new Argon2id hash.
Node B (v1): only has a bcrypt verifier.
User registers on A -> then logs in to B -> cannot verify.
~~~

To avoid this, separate **read/verify capability** from the **decision to write new hashes**.

### Safer Phases

1. **Inventory:** know all stored algorithms/formats and the new target.
2. **Deploy reader:** all nodes can verify the target format, while still creating hashes under the existing unmigrated policy.
3. **Contract test:** verify that hashes produced by the new library verify on every serving node version.
4. **Controlled writer activation:** switch create/change/reset to the new algorithm for a small percentage.
5. **Rehash on authentication:** upgrade old records with a new salt using CAS.
6. **Ramp rollout:** monitor verification error rates, p95/p99, CPU/RAM, and credential version conflicts.
7. **Retire legacy:** only when there is a plan for remaining records and approved recovery.

### Rollback Scenarios

A rollback can **turn off writing new hashes** to stop generating incompatible records. However, rollback does not mean **converting upgraded hashes back to a weak algorithm**. Rolled-back nodes must continue to verify committed new records; otherwise, maintain compatible verifiers and controlled deployments.

**Feature flags should only control new creation/rehash policy**, and must not disable verification of formats already present in the database while users still need to log in.

## 8. Distributed Storage: Primary, Replicas, and Stale Credentials

A database replica can lag by milliseconds or longer during network faults. For less sensitive transactional data, eventually consistent reads are sometimes acceptable. For credentials, a stale read can break security assumptions.

### Dangerous Example

~~~text
T0: Node A reads version=5 from replica, password P_old.
T1: User resets to P_new on primary, version=6.
T2: Replica has not yet applied the update.
T3: Node B verifies P_old against replica -> succeeds.
T4: B issues a full session if it does not check authoritative state.
~~~

Even when the primary database has updated the hash, **issuing a session from stale data** can still happen if a node accepts a stale replica as the final decision source.

### Risk Mitigation

- Prefer **authoritative reads** for credential/security state at authentication decision points, or provide equivalent designed and verified freshness guarantees.
- Never treat caches/replicas as the final source of truth during **password changes, forced resets, or revocation**.
- Recheck **credential version/account security epoch** at session issuance to ensure the verification result is still valid.
- If using optimistic reads/caching, define primary fallback paths when versions are stale and defined behavior when the primary is unavailable.
- Prevent replica lag from letting the system accept a revoked password during a high-risk window.

**A successful password verification only proves the password matched the record checked at that moment**; it does not by itself prove the account is still authorized at session issuance time. The system must tie authorization decisions to the latest security state under its chosen consistency model.

## 9. Caching Hashes and Credential Versions Across Multiple Nodes

Local or shared caches reduce database round-trips, but can retain **old hashes and old account flags**.

| Cache Type | Benefit | Risk |
|---|---|---|
| In-process credential cache | Low latency | Nodes do not know another node just changed the password |
| Redis/shared credential cache | Shared across nodes | Stale entries, cache access control, invalidation propagation |
| Read replica | Higher read throughput | Replica lag after reset |
| Account/MFA state cache | Fewer queries | May issue sessions even if MFA changed or forced reset was enabled |
| Session revocation cache | Lower latency | Window where revoked tokens are still accepted |

**Plaintext passwords must never be cached.** Password hashes are also sensitive authentication data: caches must have proper access controls, TTLs, and invalidation paths, and hashes must not be placed into a cache shared with unrelated business data.

### Viable Patterns

1. **No credential caching at login:** read the authoritative store and pay the latency cost to simplify correctness.
2. **Versioned cache with invalidation:** use credential-change events to delete cache entries; **do not treat asynchronous events as instant synchronization guarantees**.
3. **Read-through with final authoritative check:** verification may run against a cached record, but before granting access, check that the credential/security epoch is still valid; cost and correctness must be measured in practice.
4. **Short-lived sessions and downstream revocation:** reduce impact if a policy-defined consistency window is accepted, but never describe it as "instant revocation" when real delay exists.

For high-risk actions, prioritize **security correctness** over saving a few milliseconds from a cache.

## 10. Concurrent Rehash Across Nodes: The CAS Principle

When changing work factors or migrating bcrypt/PBKDF2/scrypt to Argon2id, multiple nodes may verify the same account simultaneously and both want to rehash.

### Classic Race

~~~text
T1: Node A verifies P_old, reads credential version=7.
T2: Node B starts resetting password to P_new.
T3: B commits new hash, version=8.
T4: A computes Argon2id hash of P_old with a new salt.
T5: If A overwrites unconditionally -> old password is resurrected.
T6: If A runs UPDATE WHERE version=7 -> 0 rows, stale hash is discarded.
~~~

Argon2id hashing can take noticeable time. Do not hold a **database lock/transaction on the credential** across the entire KDF computation, to avoid lock contention and long transactions.

### Correct Update Pattern

~~~sql
UPDATE account_credential
SET encoded_hash = :new_encoded_hash,
    hash_policy_version = :target_policy_version,
    encoding_policy_id = :target_encoding_policy_id,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :observed_version
  AND hash_policy_version = :observed_policy_version;
~~~

- **1 row updated:** rehash is committed, subject to transaction completion.
- **0 rows updated:** the record changed or no longer meets the condition; **do not retry with an unconditional update**.
- After a CAS conflict, if about to issue a session, recheck security state so it is not based on an old password that was just reset.

### Rehash Should Not Write on Every Login

With multiple nodes, if every successful verification rehashes even when the record already meets policy, the cluster wastes KDF capacity, increases write load, and causes unnecessary conflicts. Use `needsRehash(storedHash, currentPolicy)` or an equivalent metadata decider, but **the `needsRehash` check never replaces password verification**.

## 11. Password Change and Reset: Atomicity Across Services

A credential change can involve multiple pieces of state:

- Password hash and credential version.
- `RESET_REQUIRED` or `ACCOUNT_LOCKED` status.
- Unused recovery challenges.
- Session epoch/revocation.
- User notifications and audit events.

Never assume a simple SQL transaction can be **atomic across the credential database, Redis session store, email service, and KMS**. Separate:

1. **Authoritative decisions** and mandatory state changes that can commit in a single store transaction.
2. **External side effects** via an outbox or reliable protocol.
3. **Access protections** that do not depend on email delivery completing.

### Safe Reset Flow

~~~mermaid
sequenceDiagram
    actor U as User
    participant A as Auth node A
    participant DB as Authoritative credential DB
    participant KDF as Quota-bounded KDF worker
    participant S as Session / epoch checks
    participant O as Outbox notification
    participant B as Auth node B

    U->>A: POST reset token + new password (TLS)
    A->>DB: Read challenge and credential version
    DB-->>A: Current state/purpose/expiry
    A->>A: Rate limit + password policy check
    A->>KDF: Hash new password, CSPRNG salt
    KDF-->>A: Policy-compliant encoded hash
    A->>DB: Transaction recheck token, consume, CAS credential, advance epoch, outbox
    alt Commit succeeds
        DB-->>A: New credential version + security epoch
        A->>S: Ensure revocation policy is enforced
        A-->>U: Safe reset result
        O-->>U: Security notice via trusted channel
        U->>B: Log in again via node B
        B->>DB: Verify against new record
    else Expired / token used / conflict
        DB-->>A: Rollback, password unchanged
        A-->>U: Safe retry/recovery instructions
    end
~~~

### Commit Acknowledgment and Notification Accuracy

Only declare "password changed" after a **successful commit**. An email written to an outbox or accepted by an email provider API **does not prove the email reached the user**. Mail delivery can use retries/idempotency; never create a different credential just because sending mail failed.

**In particular:** session revocation requirements must be enforced at token validation/consumption points. Enqueueing a `revoke_request` before it takes effect is not enough to promise that **all sessions are invalidated**.

## 12. Reset Tokens, TTL, and Clocks Across Nodes

Reset tokens require high entropy, a TTL, proper account/purpose scoping, and **single-use** semantics. In a distributed cluster, a token may be created on node A, opened on node B, and submitted on node C.

**Never store live reset tokens only in the memory of the creating node**, unless the system has a specifically engineered coordination/availability model; if a pod restarts or requests hit another node, users will lose the ability to reset.

### Time-Based Policy

A usable condition:

\[
\mathrm{usable} = (\mathrm{trustedNow} < \mathrm{expiresAt}) \land
\neg\mathrm{consumed} \land \neg\mathrm{revoked} \land \mathrm{purposeValid}.
\]

In a multi-node environment:

- Choose an **authoritative time source** for the final check (such as store/transaction time by design); never trust client clocks.
- Synchronize infrastructure clocks and monitor clock skew.
- Do not extend token lifetimes due to inter-node clock skew without an explicit policy.
- Recheck expiry and single-use at **transaction commit**, because a token can expire while KDF computation is running.
- Use CAS or transactions so two nodes cannot consume the same token concurrently.

### Email Scanners and GET

Email security systems may automatically fetch links to inspect them. **GET requests must never consume tokens or change credentials.** Password changes must only occur after intentional, server-verified action within a POST/transaction flow.

### Never Leak Tokens via Other Channels

Reset tokens must never be logged raw in logs/tracing, analytics, uncontrolled query histories, public caches, or support tickets. You may store a digest/HMAC of a sufficiently high-entropy random token for store lookup, with controlled lifetime and read access.

## 13. Distributed Rate Limiting: Local Counters Are Usually Not Enough

A node enforces a limit of `10 attempts/min` per account. With **20 nodes**, if a bot can rotate requests across them, relying solely on local counters can allow far more attempts than intended.

~~~text
Node 1: 10 attempts/min
Node 2: 10 attempts/min
...
Node 20: 10 attempts/min

With even distribution and no shared limit:
  potentially up to ~200 attempts/min against the same target.
~~~

This is an illustrative example, not a guaranteed throughput, as it depends on load balancing, policy, and networking. The lesson is that **local limits do not equal cluster-wide limits**.

### Multi-Layered Model

| Layer | Role | Limitation |
|---|---|---|
| Gateway/edge | Reduce bot traffic, limit by source/IP/route | IPs can be shared via NAT or distributed |
| Shared rate limit | Enforce per-account/identifier/flow and cluster-wide caps | Depends on availability/atomicity of rate-limit backend |
| Per-node admission control | Bound KDF CPU/RAM per instance | Does not by itself bound total cluster-wide guesses |
| Global KDF budget | Bound total cost/capacity when needed | Requires system coordination and adds latency |
| MFA/risk checks | Limit exploitation of valid credentials | Does not prevent offline cracking or KDF cost of wrong passwords |

**Differentiate request types:** wrong logins, reset token requests, email resends, registrations, password changes, and rehashes have different costs and urgency. Do not apply a single coarse counter that repeatedly locks out legitimate users sharing an IP.

### Atomic Updates in Shared Limiters

If two nodes read a counter and increment it non-atomically, both may be allowed through even when the limit is exhausted. Atomic operations/transactions or an appropriately guaranteed control algorithm are required. For keys based on email/account, avoid exposing unnecessary PII in telemetry; an **HMAC with an application secret** can map a normalized identifier to a shared key, subject to key management policy.

### What If the Shared Limiter Fails?

No single "fail open" setting fits every system:

- For login, if a limiter outage allows unlimited password attempts, a brute-force window can open.
- If it always fails closed, a limiter incident can lock out all legitimate users.
- Design a **safe degraded mode**: stricter local limits, global KDF admission, risk tiers, fail-closed for sensitive actions, and clear monitoring.

Decide in advance, run chaos tests, and never let an unexpected network error bypass all controls.

## 14. Memory-Hard KDFs and Cluster-Wide Resource Budgets

Argon2id and scrypt intentionally consume memory to make offline guessing expensive. Across multiple nodes, resources can be exhausted **per node** before the cluster as a whole runs out of aggregate capacity.

### Capacity Calculation Example

Suppose each Argon2id call is configured with `m = 65_536 KiB`, or about **64 MiB** of working memory. One node allows at most **6** concurrent calls:

\[
M_{\mathrm{KDF,node}} \approx 6 \times 64\ \mathrm{MiB} = 384\ \mathrm{MiB}.
\]

With **8 nodes**, the total configured working-memory budget if all run at full capacity is:

\[
M_{\mathrm{KDF,cluster}} \approx 8 \times 384\ \mathrm{MiB}
= 3072\ \mathrm{MiB}\;(3\ \mathrm{GiB}).
\]

This is a **theoretical estimate for KDF working memory alone**. Actual RSS also includes heap/runtime, native allocator, HTTP buffers, stacks, caches, and overhead; throughput also depends on CPU and **memory bandwidth**. Do not assume 3 GiB of RAM is enough to run the cluster.

### Recommended Limit Tiers

1. **HTTP request size limits** and data type validation before KDF.
2. **Gateway/shared-store rate limits** before running expensive verification.
3. **Per-node KDF semaphore** with bounded queue and timeout.
4. **Separate concurrency quota for rehashes** so migrations do not starve legitimate logins.
5. **Global budget/circuit breaker** if an attack could saturate the whole cluster.
6. **Bounds on cost read from stored records** so modified metadata cannot trigger huge RAM allocations.
7. **Measure p50/p95/p99 and RAM/RSS**, not just single-hash latency.

### Wrong Decisions Under Overload

- **Never automatically lower the work factor** on overloaded nodes. New hashes created on those nodes will have weaker protection, and a bot could intentionally induce load to trigger a downgrade.
- **Never switch directly from Argon2id to SHA-256** because a cluster is low on RAM.
- **Never push plaintext passwords into a durable queue** for another node to process hours later; that expands the secret's exposure to brokers, backups, and logs.
- **Never create an unbounded in-memory queue** holding thousands of requests that still contain passwords.

Scaling out adds capacity, but does not replace limits on **online guess cost** or bot protection.

## 15. Pepper Across Multiple Nodes: Secret Distribution and KMS/HSM

**Pepper** is a server-side secret, distinct from public salt. If used, every node authorized to verify the same credential set must be **able to execute the exact pepper protocol matching the record**, though that does not mean every node must receive the **raw key**.

### Some Architectures

| Architecture | Advantage | Limitation / Risk |
|---|---|---|
| Pepper fetched from secret manager and cached per node | Simple, few round-trips | Raw secret may exist in heap/core dumps across many nodes |
| Regional pepper with shared key version | Reduces cross-region dependency | Distribution/rotation must stay synced; version mismatch causes verify failures |
| HMAC via KMS/HSM with non-exportable key | Restricts where the raw key resides | Adds latency, quota limits, and service dependency |
| Key version in credential metadata | Supports verifying old records during rotation | Requires managing old keys and decommissioning criteria |

**KMS does not automatically guarantee pepper is absent from application memory.** If an API returns a raw key to the node, the secret can still be dumped. If an HSM/KMS performs the MAC with a non-exportable key, the boundary differs, though request inputs and outputs must still be protected.

### Pepper Rotation and Rolling Deployment

If node A uses pepper version 2 to create new credentials while B only knows version 1, B may fail to verify them. You must:

- Explicitly version how pepper/KDF are combined and mapped in records.
- Deploy **verification capability for the new version** before enabling creation of records using that version.
- Protect key usage permissions, auditing, and old-key retention windows according to migration progress.
- **Fail closed** when a key is missing or KMS fails; never silently drop pepper.
- Never store pepper in the database alongside credentials or write it to logs.

Do not blindly concatenate `password + pepper` across all algorithms without evaluating encoding, bcrypt's 72-byte limit, and prehash/posthash designs. The integration method must be approved and compatibility-tested across nodes.

## 16. Session Management, MFA, and Revocation Across Nodes

Good password hashing does not stop an attacker from using a **stolen session token**. In a cluster, a session issued on node A can be accepted on node B or at a downstream API that never queries credentials again.

### Pending MFA Must Have Restricted Privileges

~~~text
Password verification succeeds on node A
    -> create a narrowly scoped pre-auth challenge/session
    -> user completes MFA on node B
    -> B checks challenge, account, and security epoch
    -> only then issue a full-privilege session
~~~

Never issue a full-scope JWT **immediately after a valid password** and merely show an MFA form on the frontend. If the MFA provider fails in one region, never default to granting a password-only session when policy requires MFA.

Pre-auth state can reside in a shared store or in a signed challenge/token bound to the exact account, purpose, TTL, and security version, with method-specific replay protection. **Sticky sessions do not replace** replay protection and restricted permissions.

### Revocation and Account Security Epoch

One model:

~~~text
Current account security epoch = 12
Session issued before reset has epoch = 11

Token-accepting API:
  if session.epoch < authoritativeAccountEpoch:
      reject / require reauthentication
~~~

**Incrementing the epoch in the database alone is not enough** if API B never checks or receives epoch updates. A self-contained JWT verified only by signature can still be accepted until expiration if there is no revocation/epoch enforcement. The design must explicitly state any **propagation window** that may exist and which requests require immediate state checks.

### Logout After Password Reset

For resets triggered by suspected compromise, it may be necessary to:

- Revoke other refresh tokens/sessions.
- Invalidate remembered devices or partial-auth sessions per policy.
- Retain or restore MFA requirements per procedure; never disable MFA just because a password changed.
- Audit recent email/recovery-channel changes.
- Send security notifications over trusted channels without including passwords.

Enforcement must apply across **all nodes and downstream services**, not just the node handling the reset.

## 17. Separating Authentication Service and Dedicated KDF Workers?

Some systems offload password hashing to a dedicated service tier to control CPU/RAM. This **can** make sense in a specific architecture, but it changes the secret boundary.

### Hashing on Auth Nodes

**Pros:** plaintext traverses fewer services, simpler networking and consistency; can use a local KDF semaphore. **Trade-off:** auth nodes must have sufficient RAM/CPU and bounded concurrency.

### Hashing on a Dedicated Internal Service

**Pros:** isolates workload, dedicated resource budget, easier independent benchmarking and scaling. **Trade-off:** plaintext passwords must cross an internal connection to the KDF service during processing; requires mTLS, service authentication, least privilege, request size bounds, no logging, queue limits, timeouts, and a no-plaintext-storage policy.

| Question | Security Implication |
|---|---|
| Which services are allowed to receive plaintext passwords? | Constrains the trust boundary |
| Do internal connections use TLS/mTLS and workload identity verification? | Never assume an internal network is inherently trusted |
| Does any queue retain plaintext after the request? | If so, secret scope and lifetime expand |
| Does the KDF service choose salt/cost itself or does the caller? | Server policy must be protected; clients must not force weak params |
| Are there retries on timeout? | Retries can run multiple KDFs and produce hashes with different salts |
| What if a hash is returned but DB commit fails? | A new hash does not mean the credential was updated |
| What if the KDF service is overloaded? | Must have admission control, never fall back to a fast hash |

**You do not need a "hashing microservice" for a distributed system to be secure.** For many products, a high-level KDF library running inside properly bounded auth nodes is simpler and exposes fewer paths.

## 18. Retries, Idempotency, and Non-Deterministic Hash Outputs

Because salts are generated randomly, calling `hash(P)` twice produces **two different encoded hashes** by design. In distributed environments, client-server timeouts trigger retries. You must never determine whether "two requests are identical" by checking whether **encoded hashes match**.

### Password Change Retry Example

~~~text
Request 1:
  node A hashes P_new with salt_1
  DB commits credential version=22
  Response is lost

Client retry:
  node B may hash P_new with salt_2
  If UPDATE is unconditional -> unnecessary version=23
  If endpoint lacks idempotency -> may disrupt sessions/notifications
~~~

**Approach:** use operation IDs / idempotency semantics for sensitive operations where appropriate, check commit state in a trusted store, and use credential versions / conditional transactions. Never store plaintext in an idempotency store; store only necessary metadata and safe results. An idempotency key prevents duplicate retries, **not replacing authorization checks or single-use reset tokens**.

### Do Not Use Hash Strings as Deduplication Keys

Because salts differ, two hash records for the same password will differ. Never use a digest/encoded hash as the key to decide whether a business operation "already happened" or whether a password changed. If policy forbids reusing old passwords, verify the candidate against old credentials under the proper policy rather than comparing two encoded hashes with different salts.

## 19. Pseudocode: Cross-Node Login With Security State Readback

~~~text
function loginOnAnyNode(identifier, candidatePassword, request):
    enforceTLSRequestSizeAndRateLimits(request, identifier)
    normalizedId = normalizeIdentifier(identifier)
    account, credential = authoritativeCredentialLookup(normalizedId)
    record = credential if account else approvedDummyCredential
    requireAllowedHashFormatAndBoundedCost(record)

    preparedBytes = prepareByStoredEncodingPolicy(
        candidatePassword, record.encodingPolicyId
    )
    withBoundedLocalKdfPermit():
        passwordMatched = verifierFor(record.algorithm).verify(
            record.encodedHash, preparedBytes
        )

    if not account or not passwordMatched:
        return genericLoginFailure()

    partial = beginRestrictedAuth(account.id, credential.version)
    if account.requiresMfa:
        requireMfaCompletionWithScopedChallenge(partial)

    current = authoritativeSecurityState(account.id)
    if current.credentialVersion != credential.version:
        # A reset/change may have occurred while verifying the password.
        return requireFreshAuthentication()
    if current.accountDisabled or current.resetRequired:
        return restrictedRecoveryOrFailure()
    if not current.policyAllowsSession:
        return genericLoginFailure()

    # Rehash must never resurrect an old password.
    if needsRehash(record, approvedCurrentPolicy):
        withBoundedMigrationKdfPermit():
            replacement = currentHasher.hash(preparedBytes)
        result = credentialStore.compareAndSwap(
            account.id,
            expectedVersion = credential.version,
            newEncodedHash = replacement,
            newHashPolicy = approvedCurrentPolicy.version
        )
        if result == COMMITTED:
            current = authoritativeSecurityState(account.id)
        else if result == CONFLICT:
            return requireFreshAuthenticationIfStateChanged()

    return issueSessionBoundToCurrentSecurityState(current)
~~~

**This is pseudocode, not production code.** The main points are:

- A node must verify the password against an allowed hash and the **record's encoding policy**.
- MFA is enforced server-side; partial state must not be able to call sensitive APIs.
- **Recheck credential version/security state** before granting access; if a concurrent change occurred, do not issue a session based on stale data.
- Rehash with a new salt and CAS; do not hold DB transactions open across the KDF.
- A real implementation must prevent **TOCTOU between recheck and session issuance**, by binding sessions to an authoritative epoch/version and validating at token consumption or via an appropriate transaction/consistency protocol.

**Do not treat a single non-atomic recheck as magic that eliminates every race.** Final access rights must be tied to a consistent protocol enforced by downstream services.

## 20. Node.js Example: Multi-Node Compatible Hash/Verify API

This snippet uses `argon2` in Node.js to illustrate a **self-describing hash contract**. Every node runs the same contract and can read PHC strings stored in the database. Admission control policy is represented at the caller layer without implementing Redis or a database in the example.

~~~javascript
import argon2 from 'argon2';

const TARGET_HASH_POLICY = Object.freeze({
  type: argon2.argon2id,
  memoryCost: 65536,   // KiB; illustrative only, benchmark required.
  timeCost: 3,
  parallelism: 1,
  hashLength: 32,
});

function assertSafeInput(password) {
  if (typeof password !== 'string') {
    throw new TypeError('Password must be a string');
  }
  const byteLength = Buffer.byteLength(password, 'utf8');
  if (byteLength === 0 || byteLength > 4096) {
    throw new Error('Password size outside supported policy');
  }
}

export async function createNewPasswordHash(newPassword, withPermit) {
  assertSafeInput(newPassword);
  return withPermit(() => {
    // The library generates a distinct CSPRNG salt on each node.
    return argon2.hash(newPassword, TARGET_HASH_POLICY);
  });
}

export async function verifyStoredPassword(storedHash, candidate, withPermit) {
  assertSafeInput(candidate);
  // In production, validate PHC/algorithm/cost bounds before KDF.
  return withPermit(async () => {
    return argon2.verify(storedHash, candidate);
  });
}

export function hashNeedsUpgrade(storedHash) {
  // Use after validation; this is not password verification.
  return argon2.needsRehash(storedHash, TARGET_HASH_POLICY);
}
~~~

**Limitations of the example:**

1. `withPermit` is an **unimplemented** callback; production needs a bounded semaphore/queue, timeout, and release handling even on error.
2. `assertSafeInput` uses an illustrative byte limit and does not include Unicode policy versioning, breached-password screening, or legacy encodings.
3. `verifyStoredPassword` only covers compatible Argon2id; if the database still contains bcrypt/scrypt/PBKDF2, a verifier router with an allowlist and cost bounds is required.
4. Hash output is a self-describing string stored persistently; **never send plaintext passwords to a shared queue/log** to run KDF on another node.
5. Registration/change/reset handlers must use **CAS/transactions and proper authorization**, never assuming the credential updated just because the hash function succeeded.
6. The 64 MiB / time 3 configuration is not automatically appropriate for every hardware profile or standard; benchmarking and monitoring are required.

### Cross-Node Contract Test

Using **synthetic** accounts and passwords:

~~~text
1. Node A creates hash_X for password P.
2. Persist hash_X along with encodingPolicyId and version.
3. Node B verify(P, hash_X) -> true.
4. Node B verify(P_wrong, hash_X) -> false.
5. Node C creates hash_Y for P with a new salt.
6. Node A verify(P, hash_Y) -> true.
7. Do NOT assert(hash_X == hash_Y).
8. Repeat with Unicode, legacy records, cost bounds, KMS errors, and rolling versions.
~~~

That is the right test for cross-node compatibility, rather than trying to force every node to produce the exact same digest.

## 21. Failure Modes: Nodes, Database, Limiter, KMS, and Network Partitions

A distributed system needs defined scenarios for when each dependency is unavailable. Faults can affect **authentication**, **rehash**, and **recovery** in different ways.

| Failure | Risk | Required Safe Behavior |
|---|---|---|
| An auth node crashes mid-KDF | Request fails, secret may remain in debug artifacts | Do not persist plaintext for arbitrary retries; protect heap/core dumps |
| Primary DB unavailable | Latest credential state unavailable | Do not issue full sessions from stale replicas in ways that break revocation |
| Read replica lag | Old password still verifies | Authoritative check before granting access, or equivalent consistency guarantee |
| Shared limiter timeout | Rate limit bypassed or users locked out | Bounded safe degraded mode with observability |
| KMS/pepper unavailable | Cannot verify/hash per peppered policy | Fail closed; never silently drop pepper |
| Newly deployed node has format bug | Cross-node login fails | Reader-before-writer, canary, and non-downgrading rollback |
| Email queue/outbox delayed | User has not yet received alert | Enforce account state independently of delivery |
| Session revocation store delayed | Old tokens may remain valid | Epoch enforcement/TTL and explicit validity-window policy |
| Network partition between regions | Two regions have divergent credential states | Approved consistency and failover policy, no split-brain updates |
| Node clock skew | Reset token accepted past expiry or rejected early | Authoritative time source on commit, monitor clock skew |

### Security and Availability Are Intentional Trade-Offs

Do not mask trade-offs with blanket statements like "always fail open" or "always fail closed" for every branch. For example, when the primary DB disconnects:

- **Never** default to accepting credentials from a stale replica if an account was just forced to reset and the system promises immediate revocation.
- **Degraded modes may** be used for clearly designed non-sensitive functions, provided grant conditions are verified.
- For high-privilege accounts, recovery and factor changes may require stronger consistency than ordinary login.

Policy must specify when requests are rejected, when only restricted permissions are granted, when to retry, and what to show the user. Never let a developer handle an exception with `return true` for verification or MFA.

## 22. Multi-Region and Failover: Avoiding Two Sources of Truth

With multiple regions, availability may require replicas or multi-primary setups. **Credentials are contention-sensitive data**, so two regions updating a password for the same account must have a clear ordering or winning condition.

### Split-Brain Example

~~~text
Region East: credential version=9
Region West: credential version=9

East receives change password -> P_A
West receives reset password -> P_B

If each region independently commits version=10:
  Later state reconciliation might pick a record
  that fails to reflect security intent or token revocation.
~~~

**Never mechanically apply "last-write-wins by node timestamp" to credentials.** Skewed clocks or update ordering can cause legitimate recovery actions to be overwritten, or resurrect old secrets.

Designs to consider:

- One **authoritative writer** per account, even when regions read/verify via permitted paths.
- Partitioning data by account with stable routing and a failover protocol featuring explicit fencing/versions.
- Appropriate quorum/transactions to decide new credential versions when needed.
- When quorum is lost or no trusted source of truth is available, restrict sensitive actions rather than accepting blind conflicting updates.

Failover wait time must not be solved by having every region share a static salt or skip verification. **Credential consistency belongs to the storage/transaction layer**, not salt selection.

## 23. Observability: Seeing Failures Without Collecting Secrets

The system must distinguish **wrong password**, **hash format errors**, **node policy drift**, **KDF capacity exhaustion**, **replica lag**, and **CAS conflicts** without logging plaintext.

| Metric / Log Field | Useful For | Note |
|---|---|---|
| Aggregated hash algorithm and policy version | Tracking fleet/legacy migration | Never emit the full encoded hash |
| Login success/failure by non-sensitive code | Detecting anomalies | Prevent account enumeration in public responses |
| KDF duration p50/p95/p99 | Performance per algorithm/cost | Never use latency to trigger automatic cost downgrades |
| KDF queue depth / rejection | Per-node overload | Measure global overload too |
| Process RSS / native memory | Memory-hard KDF resources | Do not monitor only managed heap |
| CAS conflict rate | Concurrent rehash/change/reset | Never auto-retry by overwriting |
| Credential read consistency/version mismatch | Detecting stale replicas/caches | Never log passwords or secrets |
| KMS/key-version failure | Pepper distribution/rotation | Never log key material |
| Rate-limit backend availability | Fail-open / false lockout risk | Maintain clear runbooks |
| Session epoch rejection rate | Enforcing session revocation | Never log raw session tokens |

### Never Log

- Plaintext passwords, even "for debugging Unicode".
- While salt is not secret, **avoid pushing full hash/salt records** into analytics.
- Pepper, TOTP secrets, recovery codes, raw reset tokens, session/refresh tokens.
- Full request bodies of login/reset/registration endpoints.
- Production heap dumps in unprotected ticket/chat channels.

For user IDs in telemetry, restrict read permissions, enforce retention, and consider pseudonymization/keyed hashes for distributed metrics; do not let rate-limit keys become a widely accessible store of personal data.

## 24. Common Design Mistakes

| Mistake | Consequence | Correct Design |
|---|---|---|
| Using the same salt across all nodes for "consistent" output | Loses unique salts, enables precomputation reuse | Fresh CSPRNG salt on every hash |
| Creating a new hash on A and expecting B to produce the same encoded hash | Random salts make hashes differ | B verifies against A's stored record |
| B verifies using B's default cost | Legacy hashes fail to match | Read salt/cost from the stored record |
| Deploying a new-format writer before readers roll out fleet-wide | Users are randomly locked out by node | Reader before writer |
| Changing Unicode policy on one node | Accented/emoji passwords fail across nodes | Store `encodingPolicyId` with the record |
| Using local login rate limiters across N nodes | Allows more attempts than intended | Shared limiter + per-node KDF budget |
| Dropping all limits when Redis rate limiter fails | Brute-force / DoS window | Policy-driven safe degraded mode |
| Running unbounded Argon2id per node | RAM/CPU exhaustion under bot attack | Semaphores, bounded queues, capacity limits |
| Lowering Argon2id cost on overloaded nodes | Weak hashes written, policy drift | Shed load / scale out, never downgrade |
| Rehashing without CAS | Old password resurrected after reset | Credential version and conditional transaction |
| Reading credentials from a stale replica and issuing sessions | Changed passwords still accepted | Authoritative/freshness check and epoch |
| Clearing only local sessions on reset | Other nodes still accept old tokens | Cluster-wide revocation/epoch enforcement |
| Storing pre-MFA state in a full JWT | MFA bypass on other APIs | Restricted partial session |
| Dropping pepper on KMS error | Silent security downgrade | Fail closed and manage key versions |
| Pushing plaintext into a queue for another node to hash | Expands secret storage and lifetime | Hash within a controlled boundary |
| Using node timestamps to pick winner in multi-region writes | Split-brain / lost updates | Versions / fencing / authoritative writer |
| Comparing hash strings to check if a password changed | Different salts give different digests | Verify per policy if comparing secrets |
| Treating queued reset email as password change completion | Credential not yet committed | Commit state is the source of truth |
| Skipping MFA when provider fails in one region | Authentication bypass | Fail closed or approved recovery |
| Logging raw hashes/passwords to compare nodes | Creates a new leak incident | Synthetic test vectors and non-secret metrics |

## 25. Practical Scenarios

### Scenario A — Register on Node A, Login on B Fails

Node A just upgraded Argon2id with a new PHC format; node B still runs a library that does not understand that version.

**Analysis:** Not caused by different salts across nodes, but because **format reading capability was not deployed uniformly**. Deploy the new verifier/reader across the fleet, compatibility test, and only then enable writing new hashes. Do not switch to SHA-256 to "make verification easy".

### Scenario B — Two Nodes Produce Different Hashes for the Same Password

QA sees nodes A and B return different encoded hashes for the same test password and concludes the cluster lacks consistency.

**Analysis:** Unique random salts are expected behavior. Test that A verifies B's hash and B verifies A's hash using metadata, not that two hash creations produce identical outputs.

### Scenario C — Bot Rotates Across Nodes to Bypass Rate Limits

The system limits logins to 10/min per account in each instance's RAM. A bot sends requests across 30 nodes and gets far more attempts than intended.

**Analysis:** Atomic distributed limits by target/source/policy, edge rate limiting, and per-node KDF limits are required. Do not lock out everyone behind a shared NAT IP indefinitely.

### Scenario D — Password Reset Committed, Another Node Holds Stale Cache

After a reset on node A, a user tries the old password on node B; B verifies against a pre-reset cached hash and issues a session.

**Analysis:** A consistency/revocation bug, not an Argon2id bug. Invalidation and an **authoritative credential/security epoch check** before granting access are required; do not rely on stale caches when security state has changed.

### Scenario E — Rehash Racing With Password Reset

Node A verifies an old password and computes a hash to upgrade cost. Node B resets the password and commits first; A writes afterwards.

**Analysis:** A must CAS against the old credential version and discard its result on conflict; never overwrite a new plaintext's hash with the old plaintext's hash. Issued sessions must also match the new security epoch.

### Scenario F — Only One Region Loses KMS

Region East can use pepper version 2; region West cannot reach KMS and falls back to hashing without pepper.

**Analysis:** That is a security downgrade and creates inconsistent records. Maintain key-version policy, fail closed, or use an approved path; never change the hash protocol just because a dependency is unavailable.

### Scenario G — Argon2id Causes a Pod OOM

The cluster has many pods, but one pod receives many concurrent logins, each Argon2id call using 64 MiB. The pod lacks a KDF semaphore and OOMs.

**Analysis:** Total pod count does not guarantee individual pod safety. Bound concurrency, local queues, and RSS, coordinate global abuse controls, and never silently reduce cost.

### Scenario H — Reset Token Created on Node A Exists Only in A's Memory

The user opens the reset link via node B and gets a token-not-found error. The team wants to enforce sticky sessions to fix it.

**Analysis:** Tokens/challenges must be stored in a trusted shared store or designed for cross-node verification with replay protection and TTL; sticky sessions do not solve crashes/failover or concurrent single-use checks.

### Scenario I — Different Nodes Handle Accented Vietnamese Differently

Node A normalizes to NFC; node B uses raw UTF-8. Users register with combining diacritics and intermittently fail to log in.

**Analysis:** Encoding/normalization is part of the credential contract. Store the version and verify using the record's policy—do not guess or try multiple variants.

### Scenario J — Two Regions Change Passwords During a Network Partition

East and West both accept password resets for the same account, both committing version 12. After the network heals, the system uses last-write-wins.

**Analysis:** An authoritative writer, quorum/fencing, or explicit transaction rules are needed; timestamp-based last-write-wins can overwrite security intent and resurrect old credentials.

### Scenario K — Notification Email Succeeds While Sessions Remain Unrevoked

The system announces "logged out of all devices" as soon as node A writes an event to the outbox, yet node B still accepts old refresh tokens.

**Analysis:** Do not equate notification with revocation. Verify enforcement across all nodes/APIs and report completion status accurately.

### Scenario L — Microservice Hashing via a Queue

A team stores plaintext passwords in a message broker for idle workers to hash a few minutes later.

**Analysis:** The broker, backups, telemetry, and multiple workers become places where plaintext can leak. Replace this with an authorized processing path with clear timeouts and bounded KDF admission; if using a dedicated KDF service, transmit secrets over a secured channel without persistent storage.

## 26. Multi-Node Acceptance Test Suite

| Test Case | Expected Result |
|---|---|
| Node A hashes new password, node B verifies | Verifies accurately despite differing salt from B's defaults |
| Node B hashes same password, node A verifies | Verification succeeds against B's record |
| Two hash creations for the same password | Independent random salts; encoded hashes normally differ |
| Wrong password on any node | Verifies false, no session created |
| Legacy bcrypt/PBKDF2/scrypt/Argon2id records | Fully rolled-out nodes verify using stored salt/cost |
| Oversized or tampered algorithm/cost metadata | Fails closed before abnormal KDF allocation |
| Node A has a new target work factor | Node B still verifies A's hash using stored cost |
| Rolling deploy reader before writer | No serving node fails to understand the new format |
| New writer enabled before reader in fault test | Canary detects incompatibility and blocks rollout |
| Unicode NFC/NFD, emoji, and whitespace | Consistent `encodingPolicyId`, no off-policy trimming |
| Bcrypt input over 72 bytes | Clear byte-handling policy compatible with legacy |
| Client supplies salt/cost/algorithm | Cannot override server policy |
| Salt generator running on multiple nodes | No predictable seeds; unique salt per new credential |
| Reading credential from lagging replica after reset | No full session issued from stale hash |
| Credential cached on another node after change | Invalidation and authoritative version check protect access |
| Concurrent rehash on two nodes | CAS prevents overwriting newer record |
| Rehash concurrent with password reset | Does not resurrect old password |
| Rehash DB failure or CAS conflict | Not counted as migrated and does not overwrite |
| KDF concurrency exceeds per-node budget | Bounded queue or safe rejection |
| Aggregate bot requests distributed across nodes | Global rate limit / abuse policy remains enforced |
| Shared rate limiter failure | Degraded policy does not allow unlimited guesses |
| KMS/pepper version missing in one region | Never drops pepper or permits weak login |
| KMS rotation during rolling deployment | Old/new records verify under corresponding key versions |
| Reset token created on node A, opened on B, consumed on C | Cross-node TTL/purpose/single-use enforced |
| Two nodes submit the same reset token | At most one transaction commits |
| Token expires while KDF is running | Rechecked and rejected at commit |
| GET link opened by an email scanner | Does not consume challenge or change password |
| Node clocks skewed | Store/trusted time governs expiry |
| Password valid but MFA incomplete | Only narrow partial auth scope, never full session |
| Node A completes password, B completes MFA | Challenge bound to account/session and replay-protected |
| MFA provider outage in one region | No bypass when policy requires MFA |
| Password reset advances security epoch | Downstream APIs stop accepting old sessions per policy |
| Validly signed JWT with stale epoch | Rejected or restricted per revocation policy |
| Change-password retry when response lost | Idempotency/version prevents duplicate credential mutations |
| Credential transaction commits while outbox worker lags | Protection takes effect; notifications retry properly |
| Primary DB down, replica stale | No full session issued from stale state violating policy |
| Network partition between two regions | No blind last-write-wins for credentials |
| Rollback after new hash records exist | No legacy downgrade/rehash; fleet still verifies them |
| Logs/traces/profiles on all nodes | No plaintext passwords, pepper, tokens, or unnecessary encoded hashes |
| Per-node and cluster-wide KDF metrics | Measure CPU/RSS/queue/p95/p99, not node count alone |

**Testing should cover both algorithm and system levels**: cross-node contract tests with synthetic passwords, credential store integration tests, change/reset/rehash concurrency tests, KMS/limiter/DB partition chaos tests, Argon2id/scrypt load tests, and post-revocation access token tests. A single successful login test on one node **does not prove** the whole cluster is correct.

## 27. Multi-Node Hashing Implementation Checklist

- [ ] One **approved hash creation policy** with version, owner, and benchmarked parameters.
- [ ] All nodes creating new hashes use appropriate Argon2id/bcrypt/scrypt/PBKDF2 with **unique CSPRNG salts**.
- [ ] Never use static salts or node ID/timestamp to make hash outputs "identical".
- [ ] Verification always uses the **stored record's** salt/cost/algorithm/encoding, not node defaults.
- [ ] Hash strings or schemas store sufficient metadata and enforce validators/allowlists for cost/algorithm.
- [ ] Contract tests cover A hashes → B verifies and B hashes → A verifies.
- [ ] Unicode/encoding policy is versioned; passwords are never trimmed/lowercased arbitrarily.
- [ ] Bcrypt 72-byte behavior and legacy handling are verified across all nodes/versions.
- [ ] New format verification capability is rolled out **before** nodes start writing new hashes.
- [ ] Rollbacks do not downgrade committed hashes or remove needed verifiers.
- [ ] Credential store supports atomic transactions/CAS and credential versions.
- [ ] Concurrent rehash and change/reset cannot resurrect old passwords.
- [ ] Long DB transactions/locks are not held while running memory-hard KDFs.
- [ ] Authoritative/freshness checks prevent issuing sessions from stale caches/replicas.
- [ ] Session/security epochs are actually enforced across all nodes and downstream APIs.
- [ ] Pending MFA uses narrow-scope state/challenges that work cross-node and prevent replay.
- [ ] CSPRNG reset tokens enforce TTL/purpose/single-use, rechecked at transaction commit.
- [ ] An authoritative clock/time source governs token expiry across nodes.
- [ ] Cluster-wide rate limits by account/source/flow combine with per-node admission.
- [ ] Shared limiter failures have a designed degraded mode rather than bypassing all limits.
- [ ] Each node bounds KDF CPU/RAM concurrency; migrations cannot starve logins.
- [ ] Work factors are never silently reduced to boost throughput or mitigate OOM.
- [ ] Plaintext passwords are never stored in brokers, durable queues, caches, or logs.
- [ ] If using a dedicated KDF service, mTLS, least privilege, size limits, and retry policies are enforced.
- [ ] Pepper/KMS uses key versions, proper permissions, and fail-closed behavior; pepper is never stored with hashes.
- [ ] Account credentials have an authoritative writer / fencing for multi-region failover.
- [ ] Unchecked timestamp last-write-wins is never used to decide which credential is active.
- [ ] Change/reset retries use idempotency/transaction semantics, not hash string comparisons.
- [ ] Outbox and security notices are tied to commit; queued email is not equated with delivered/actioned.
- [ ] Dashboards track per-node/region metrics, hash policy version, KDF latency/RSS, CAS conflicts, and replica lag.
- [ ] Runbooks and chaos tests cover node failure, primary DB failure, limiter failure, KMS outage, clock skew, and network partitions.
- [ ] State never relies on node address or sticky sessions as the sole security mechanism.

## 28. Summary: Distribute Capacity, Not Security Responsibility

Multiple nodes help an authentication service scale capacity and tolerate faults, but **do not automatically make password storage or verification safer**. Every node must still use an approved password KDF with random salts and suitable work factors; verifying nodes must read the **record's exact metadata**, never expecting new hashes across nodes to look identical. New risks emerge from **configuration drift, stale reads, local-only rate limits, rehashes overwriting resets, unrevoked cluster-wide tokens, or failovers creating two sources of truth**.

A sound design combines **reader-before-writer rollouts, credential versions and CAS, authoritative/freshness checks, per-node KDF bounds and shared abuse controls, pepper/KMS management, MFA, and session epochs**, alongside observability and network fault testing. When a password changes, **the commit and effective access state** are what to trust; a hash function call, a queued email, or a cache deletion on one node does not prove the whole system is secure.

**Conclusion:** **Hashing across multiple nodes** is the problem of preserving safe password hashing invariants **across the entire cluster and over time**. Create new hashes with **fresh CSPRNG salts and policy-compliant KDF/costs**, verify using **stored salt/cost/encoding**, prevent stale reads and stale writes, bound total online authentication cost, and ensure **every node enforces MFA, resets, revocation, and access policies**. When these are in place, scaling from one node to multiple deployment regions will not weaken the protection boundary around users' passwords.
