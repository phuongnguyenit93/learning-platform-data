# Bounding Secret Lifetimes

> **Chapter:** Case study secrets  
> **Topic:** Bounding secret lifetimes  
> **Context:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES — apply least privilege, secure defaults, defense in depth, and fail-secure error handling; identify trust boundaries, reduce attack surface, and evaluate architectures before deployment.

## Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish a credential's true validity lifetime from cache durations or rotation schedules.
2. Explain issued-at, not-before, expiry, lease, refresh, maximum lifetime, and revocation.
3. Select lifetimes suited to scope, sensitivity, exposure level, availability, and business requirements.
4. Design short-lived credentials or just-in-time authorization for workloads.
5. Recognize limitations of static API keys, signed URLs, refresh tokens, and long-lived encryption keys.
6. Control issuance, renewal, key rotation, revocation, caching, and fail-secure error handling.
7. Verify that expired or revoked credentials are genuinely rejected by the resource server.
8. Organize a hardening roadmap, test matrix, auditing, and incident response in a real system.

## 1. Problem: Keys Without Expiration Dates

Suppose the multi-tenant learning platform LearningHub operates an Export Worker that compiles reports and calls an external API to convert data into documents. The worker holds a static API key created years ago. The key has been copied into production and staging environment variables as well as several CI jobs, grants full access to every file in the service account, and has never been disabled.

Following a security review, the team proposes reducing `SECRET_CACHE_TTL` from one hour to ten minutes. Yet **if the vendor still accepts that exact key after ten minutes**, this change does not shorten how long the credential remains usable. It merely changes how often the application re-reads the secret.

That is the central design flaw examined in this lesson: **time limits must be enforced where the credential is accepted**, not merely where it is stored, logged, refreshed, or configured.

### 1.1. Threat Scenario

An attacker obtains the API key from the worker's logs. They can call the API directly for days even if containers restart or the secret manager refreshes every ten minutes, because the vendor has not revoked the key.

This scenario highlights three separate issues:

- The secret is widely distributed and leaks through telemetry.
- The credential carries an overly broad scope.
- The credential lacks verifier-enforced expiry or an effective revocation workflow.

Time bounding is only one layer; it must work alongside least privilege, scope reduction, environment separation, auditing, and defense in depth.

## 2. Secrets, Credentials, and Keys: Choose Distinct Policies

A **secret** is information requiring confidentiality. A **credential** is evidence enabling a system to authenticate or authorize. A **capability** is authority to perform a specific action, which may be represented by a handle or token.

| Type | Example | Time control |
|---|---|---|
| Access token | API access token. | Expiry/`nbf` enforced by resource server. |
| Temporary cloud credential | Workload token/role session. | Expiry enforced by issuer and target service. |
| Dynamic DB credential | User/password for temporary task. | Lease, renewal, and revocation enforced at the DB. |
| Signed URL | Link to read an object. | Signature, expiry, object/method scope enforced by storage. |
| Session identifier | Browser session. | Idle/absolute timeouts and invalidation if supported. |
| Refresh token | Proof to obtain new access tokens. | Rotation, lifetime, revocation, and reuse policy. |
| Static vendor API key | Long-lived integration key. | Rotation and revocation; provider may not support expiry. |
| Signing key | Key signing tokens or messages. | Key versioning, rotation, and old-version acceptance window. |
| Data encryption key | Key protecting stored data. | Cryptoperiod, deactivation, retirement, and legacy decryption needs. |
| One-time code | OTP/recovery token. | Short TTL, attempt limits, and replay protection. |
| User password | Secret known by a user. | Separate policy; never mechanically apply token TTLs. |

### 2.1. Do Not Equate Tokens with Encryption Keys

An access token may expire in minutes, whereas the signing key that produced it may live longer. A data encryption key may need to retain the ability to decrypt older records and backups long after ceasing to encrypt new data. Deleting encryption keys on an access-token TTL causes data loss.

## 3. Why Shortening Lifetimes Helps

An exposed secret is dangerous while unauthorized parties can still use it. Enforced expiration narrows the **window of abuse for a stolen credential**.

~~~text
Secret exposed ------- credential no longer accepted by verifier
            |<-- usable window of exposed secret -->|

Token with enforced expiry:
  Window is bounded by remaining lifetime, clock-skew policy,
  revocation, caches, and connection behavior.

Key without enforced expiry:
  Window persists until revocation or other controls actually block it.
~~~

However, short lifetimes do not replace permission scoping. A token allowed to download every tenant's data for 60 seconds can still cause severe damage. Simultaneously constrain:

- Target object/resource.
- Action (read/write/delete).
- Tenant.
- Audience and target service.
- Authorized holder (when sender binding is available).
- Lifetime.
- Usage quota or rate budget where supported.
- Delegation and refresh rights.

### 3.1. Token Expiry Does Not Recall Extracted Data

Once expired, a compliant verifier rejects new operations using the old token. Yet downloaded data, created permissions, or committed transactions persist. Incident response must investigate **consequences** and downstream privileges rather than merely invalidating tokens.

## 4. Time Concepts Never to Confuse

| Concept | Meaning | Note |
|---|---|---|
| Issued at (`iat`) | Timestamp when credential was issued. | Does not create an expiration by itself. |
| Not before (`nbf`) | Earliest valid timestamp for use. | Does not replace permission checks. |
| Expiry (`exp`) | Timestamp after which verifiers must reject. | Must be validated at the point of use. |
| TTL | Duration associated with the described object. | Cache TTL differs from credential TTL. |
| Lease | Temporary grant that may be renewed/revoked. | May require an overall lifetime ceiling. |
| Refresh | Requesting a new token/credential. | Must not issue if underlying authority was lost. |
| Rotation | Replacing A with B. | Does not guarantee A is invalidated. |
| Revocation | Actively terminating authority. | May incur propagation latency. |
| Retention | How long data or audits are kept. | Not how long a credential remains usable. |

Additional concepts: **idle timeout** (inactive session), **absolute timeout** (hard session age cap), **grace period** (accepting old/new during transition), and **refresh margin** (buffer to request a new token before `exp`).

### 4.1. Illustrative Example

~~~text
Token issued_at       = 10:00
Token not_before      = 10:00
Token refresh_after   = 10:07
Token expires_at      = 10:10

Application cache TTL = 30 minutes
~~~

A cache might retain a token for 30 minutes, yet the resource server must still reject it at 10:10 per contract. Conversely, refreshing a static-key cache every 10 minutes does not expire the key at the vendor.

## 5. Who Actually Enforces Lifetimes?

A system must clearly identify:

- **Issuer:** the authoritative component creating credentials.
- **Requester/holder:** the workload or user requesting/using credentials.
- **Verifier/resource server:** the endpoint receiving requests and validating credentials.
- **Policy engine:** the evaluator checking identity, action, and resource permissions.
- **Secret manager:** storage/distribution system, optionally issuing dynamic secrets depending on platform capabilities.
- **KMS/HSM:** protects key material or performs cryptographic operations.
- **Audit:** records issuance, usage, renewal, revocation, and outcomes.

A secret manager may hold a broad API key yet cannot unilaterally force the vendor to stop accepting it. If the vendor knows only an unexpired key, limiting local cache TTL provides no equivalent security boundary.

### 5.1. Minimum Credential Contract

~~~text
issuer          = authorized broker
audience        = conversion-api
subject         = verified worker identity
tenant_id       = T9
resource_id     = report R7
action          = document.convert
issued_at       = issuer-controlled
not_before      = start of allowed usage
expires_at      = bounded expiry
grant_id        = identifier for audit/revocation
renewal_policy  = recheck current authority
revocation      = explicit strategy and propagation target
~~~

Not every field must sit inside the token; opaque tokens can point to server-side metadata. However, the **resource server must enforce** the required constraints. Decoding claims without verifying signatures/state is not authorization.

## 6. Legacy Diagram and Exposure Points

~~~mermaid
flowchart LR
    A["Learning API"] --> Q["Queue"]
    Q --> W["Export Worker"]
    W --> ENV["Static vendor API key"]
    ENV --> V["Document Vendor"]
    CI["CI/CD"] --> ENV
    STG["Staging"] --> ENV
    W --> LOG[("Debug logs")]
    V --> S[("Output file")]
~~~

| Boundary | Risk | Control |
|---|---|---|
| CI → Runtime | Broadly distributed secrets. | Workload identity, narrow IAM, no baked-in secrets. |
| Staging → Production vendor | Shared credentials across environments. | Separate keys and accounts. |
| Queue → Worker | Forged jobs steering a privileged service. | Committed-job lookup, producer permissions, tenant/resource validation. |
| Worker → Vendor | Non-expiring, overly broad keys. | Dynamic tokens or separated rights, revocation, adapter. |
| Worker → Logs | Credentials leaked in headers. | Redaction, secret-free structured audits. |
| Vendor → Output | Learner data may be exported. | Data minimization, controlled storage and retention. |

## 7. Target Architecture: Fetch Tokens Just Before Use

~~~mermaid
sequenceDiagram
    participant A as Learning API
    participant Q as Queue
    participant W as Export Worker
    participant ID as Workload Identity
    participant B as Token Broker
    participant V as Vendor
    A->>Q: Enqueue committed job reference
    Q->>W: Deliver job ID
    W->>W: Verify job, tenant, resource, permission
    W->>ID: Authenticate workload
    ID-->>W: Verified workload assertion
    W->>B: Request scoped token for operation
    B->>B: Authorize scope, expiry and requester
    B-->>W: Short-lived credential
    W->>V: Request with credential
    V->>V: Validate issuer, audience, scope and expiry
    V-->>W: Authorized result
~~~

Conditions:

1. API never puts raw vendor tokens into the queue.
2. Worker never trusts `authorized=true` in a message as sufficient proof.
3. Token Broker knows which credential types the requester may mint.
4. Tokens cover only the needed operation/resource/tenant.
5. Tokens are issued close to use and expire at the verifier.
6. Refresh/reissue depends on current authority.
7. No static admin credential fallback exists when the broker fails.

### 7.1. When a Vendor Accepts Only Static Keys

You can place a **mediating adapter** holding the key in a restricted zone and validating each operation via workload identity, resource policies, and audits. However, if the underlying key leaks and the vendor still permits direct calls, the adapter **cannot block** out-of-band use. Revoke at the vendor, split credentials, narrow permissions, or consider another provider.

## 8. Choosing TTLs Based on the Threat Model

No single TTL fits every system. Consider:

1. What the privilege can do and how much data it affects.
2. Exposure likelihood across browsers, plugins, workers, logs, or queues.
3. How rapidly operations can be executed if a token is stolen.
4. Call duration and number of dependency hops.
5. Whether the issuer/secret manager has availability and capacity for refreshes.
6. Revocation speed and how long permission caches remain stale.
7. Clock skew and connection behavior.
8. Differences across one-time tokens, sessions, long-running jobs, and data keys.

| Task | Guidance |
|---|---|
| Downloading one export file | Scoped read grant with short TTL matched to sensitivity. |
| Service-to-service API | Workload token with explicit audience/action and expiry. |
| Multi-hour batch job | Issue tokens in stages rather than matching the entire job duration. |
| Temporary admin rights | JIT/approval, scoped resource, action, and duration. |
| Database | Dynamic credentials/leases, proper connection handling. |
| Vendor static key | Narrow scope, rotation/revocation, protected distribution. |
| Encryption keys | Distinct cryptoperiod, retirement, and backup/recovery lifecycle. |

**Never set TTLs so short that frequent failures pressure operations into disabling expiry checks.** Designs must be operable without lowering the security floor.

## 9. Leases, Renewal, and Lifetime Ceilings

A lease is a temporary grant renewable when policy permits. Yet short leases lose long-term containment if a requester renews indefinitely without re-evaluating authorization.

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> DENIED: unauthorized
    REQUESTED --> ISSUED: authorized
    ISSUED --> ACTIVE: not_before reached
    ACTIVE --> RENEWING: request renewal
    RENEWING --> ACTIVE: policy permits
    RENEWING --> EXPIRED: denied or timeout
    ACTIVE --> EXPIRED: expires_at reached
    ACTIVE --> REVOKED: emergency action
    EXPIRED --> [*]
    REVOKED --> [*]
    DENIED --> [*]
~~~

Policies must specify:

- Maximum duration of a single lease.
- Whether a hard maximum lifetime cap applies across renewals when needed.
- Whether renewal re-checks principal, resource, tenant, and scope.
- Whether delegation to new secrets is allowed and that privileges cannot escalate.
- How revoking a parent grant affects child grants.
- How lease expiration affects already-open connections.

## 10. Rotation Does Not Equal Revocation

Issuing key B and migrating consumers from A to B can still leave A accepted by the verifier unless A is explicitly disabled/revoked.

~~~mermaid
sequenceDiagram
    participant O as Owner
    participant I as Issuer or Vendor
    participant M as Secret Manager
    participant W as Workload
    O->>I: Create B with limited permissions
    I-->>O: B metadata
    O->>M: Store B under controlled IAM
    M-->>W: Distribute B
    W->>I: Test B usage
    I-->>W: Scoped success
    O->>O: Verify all consumers migrated
    O->>I: Revoke A after approved cutoff
    O->>I: Confirm A now rejected
    O->>O: Audit and close change
~~~

A rotation plan requires:

- Owner and migration window.
- Inventory of all consumers, cron jobs, replicas, and CI/CD.
- Testing the new key before revoking the old one.
- Bounded dual-key window only if truly needed.
- Old-key negative tests after cutoff.
- Rollbacks that never resurrect compromised credentials.
- Handling connections/workers still using A.

**Rotation is not complete** merely when the secret manager marks version B as latest; prove A no longer holds authority per target goals.

## 11. Revocation Is a Separate Emergency Path

When a secret leak is detected, do not wait for expiry if consequences could be severe.

| Type | Revocable via | Limitations to document |
|---|---|---|
| Opaque token | State lookup: mark revoked. | Caches/replicas/propagation. |
| Offline signed token | Denylist, introspection, key rotation, or awaiting expiry. | No built-in instant per-token revocation. |
| Static vendor key | Disable/delete at vendor. | Provider dictates latency. |
| Dynamic DB credential | Disable/drop role/user. | Open connections may need extra handling. |
| Signed URL | Provider policy, object/credential state, or expiry. | Not all providers support per-URL revocation. |
| Session | Server-side invalidation/refresh chain. | Stateless sessions and caches can lag. |
| Encryption key | Disable/retire per key lifecycle. | May render old ciphertext unreadable. |

### 11.1. Secret Exposure Playbook

1. Identify the secret, scope, issuer, environment, and suspected exposure time.
2. Cut off the leak vector, secure logs, and restrict access.
3. Revoke at the verifier/provider, not only deleting local copies.
4. Issue a narrowly scoped replacement and migrate workloads under control.
5. Test the old version at the resource server to confirm rejection.
6. Reconcile usage, data, and side effects.
7. Scrub secrets from CI, logs, artifacts, and backups per procedure and policy.
8. Record timeline, owners, residual risks, and preventive improvements.

## 12. Clock Skew and Boundary Validation

If issuer and verifier clocks drift, a token near expiry can be wrongly rejected or accepted longer than intended. Ensure:

- Reliable time synchronization sources.
- Validation of `nbf`, `exp`, `iat`, and total lifetime caps when required by contract.
- Small, policy-defined and monitored leeway.
- Callers cannot pick expirations exceeding bounds.
- Never widen leeway to hours to mask clock-sync bugs.
- Test across verifiers if the architecture spans multiple regions.

Test cases should cover before-`nbf`, currently valid, at `exp`, past leeway, wrong audience, wrong issuer, and tampered claims.

## 13. Refresh and Risk of Issuer Overload

Hundreds of workers refreshing tokens simultaneously can overload the issuer. Implement:

- Proactive refresh before expiry with an appropriate margin.
- Jitter to spread refresh timing.
- Single-flight within a process when threads share a scope.
- Exponential backoff and bounded retry attempts.
- Never retry 403/permission-denied responses hoping to become allowed.
- Never log tokens into error telemetry when refresh fails.
- Never use expired credentials during an issuer outage.
- Rate-limit issuances by workload and purpose.

**Refresh must reauthorize.** If a user/workload lost authority, the issuer must not continue issuing tokens merely because an older token was once valid.

## 14. Pseudocode: Issuing Authority for Committed Jobs

~~~python
# Pseudocode illustrating the contract, not a complete security library.
def acquire_token(job_id, job_store, broker, workload_identity):
    job = job_store.get_committed(job_id)
    if job is None or job.state not in {"QUEUED", "RUNNING"}:
        raise Forbidden()

    principal = workload_identity.verify()
    require_permission(
        principal,
        action="credential.issue",
        purpose="document.convert",
    )
    require_operation_scope(
        principal,
        job.tenant_id,
        job.resource_id,
        job.operation_id,
    )

    grant = broker.issue(
        caller=principal,
        audience="document-vendor",
        tenant_id=job.tenant_id,
        resource_id=job.resource_id,
        action="convert",
        max_lifetime_seconds=600,
    )
    validate_grant_metadata(
        grant,
        expected_audience="document-vendor",
        expected_resource=job.resource_id,
        max_lifetime_seconds=600,
    )
    return grant
~~~

Consumer validation of grant metadata is defense in depth. **The broker must make its own authorization decision and the resource server must enforce token validation.** Never trust self-declared tenant/resource fields from a queue.

## 15. Pseudocode: Fail-Secure Refresh

~~~python
# Pseudocode: omits clock, concurrency, and revocation details.
def token_for_call(cache, broker, operation, clock):
    cached = cache.peek(operation.scope_key)
    if cached and cached.valid_now(clock):
        if not cached.needs_refresh(clock):
            return cached

    with cache.single_flight(operation.scope_key):
        cached = cache.peek(operation.scope_key)
        if cached and cached.valid_now(clock):
            if not cached.needs_refresh(clock):
                return cached

        try:
            fresh = broker.issue_for_authorized_operation(operation)
            require_scope_lifetime(fresh, operation, clock)
            cache.store(fresh)
            return fresh
        except BrokerUnavailable:
            # Reuse cached credential only if still valid and policy permits.
            if cached and cached.valid_now(clock):
                return cached
            raise RetryLaterWithoutPrivilegeEscalation()
~~~

No fallback to admin keys, no self-extending expiry, no resurrecting revoked credentials. If permissions are revoked, `valid_now` must reflect real architectural revocation state rather than comparing timestamps alone.

## 16. Secrets Expiring Mid-Request or Mid-Connection

A request starting before expiry might commit after expiry. A database connection authenticated before lease expiration may continue working depending on DB mechanics.

Clarify explicitly:

- Does the verifier check credentials only at start or at multiple checkpoints?
- Are open streams severed when tokens expire?
- At which commit boundary must workers reauthorize?
- When a role is revoked mid-operation, does the task abort or complete?
- Does connection pooling carry old privileges beyond intended boundaries?
- If a request committed but the response was lost, how are retries handled?

These behaviors are **business and security decisions** requiring real testing; never deduce them solely from `exp`.

## 17. Batch Jobs: Never Pass Bearer Tokens Through Queues

LearningHub export jobs can sit queued for 45 minutes, while vendor tokens live only 10 minutes. A common broken design looks like:

~~~text
Learning API:
  Verify user; mint vendor token.
  Publish queue message containing raw vendor token.

Queue:
  Job waits 45 minutes; raw token retained in queue and DLQ.

Worker:
  Receives expired token; retries using shared admin key.
~~~

Flaws:

1. Token is minted too early and can expire before use.
2. Queues, DLQs, and logs become storage for bearer secrets.
3. Workers trust payloads without verifying current authority.
4. Admin key fallback violates least privilege and fail secure.
5. Token issuance is decoupled from committed jobs, risking misuse against wrong resources.

### 17.1. Better Flow Design

~~~text
API:
  Authenticate principal.
  Resolve resource in verified tenant.
  Authorize report.export.
  Commit job + outbox event; no raw credential in queue.

Worker:
  Verify producer/event provenance and committed job.
  Recheck execution policy or scoped delegation.
  Request short-lived token near the actual vendor API call.
  Use idempotent operation and record outcome.
  Do not fallback to static administrator credential.

Download:
  After completion, reauthorize user.
  Issue separate short-lived scoped download capability.
~~~

A job ID never grants access by itself. Endpoints inspecting jobs or downloading results must still authorize user/tenant/resource or verify a properly designed capability.

### 17.2. Queue Tests

- Job processed after an older token's lifetime would have expired.
- Duplicate event delivery causes no erroneous side effects.
- Issuer timeout after job acceptance.
- User loses authorization while job awaits processing.
- Worker restarts mid-refresh.
- Vendor completes request but response is lost.
- Tenant T9 queue payload attempts to manipulate a T12 job.
- Dead-letter queues record no raw access tokens.

## 18. Dynamic Database Credentials and Connection Pooling

A secret manager can issue temporary DB usernames/passwords, bind leases, and enforce revocation per database capabilities. This removes long-lived admin passwords from apps. However, connections opened prior to expiry behave differently across databases.

| Control | Practical question |
|---|---|
| DB permissions | Can the temporary user only SELECT needed tables, or does it have wildcards? |
| Expiration | Once the lease expires, does the DB reject new logins with that password? |
| Connections | Do already-logged-in sessions keep working? Do they need draining/termination? |
| Transactions | Are active transactions rolled back or completed upon revocation? |
| Pooling | Can a connection leak tenant context into subsequent requests? |
| Failover | Do replicas/backups restore revoked credentials? |
| Auditing | Are lease issuance, renewal, revocation, and DB access reconciled? |

**Never claim a 10-minute lease guarantees cutting off all access at minute 10** without testing actual session/connection semantics.

## 19. Signed URLs: Access Lifetime vs. Data Lifetime

Signed URLs are typically bearer capabilities granting access to an object. They allow downloading reports without handing storage admin credentials to browsers.

### 19.1. Scope Constraints Needed

- Specific object or resource.
- Required HTTP action, usually read.
- Tenant and resource binding.
- Short TTL matched to sensitivity.
- Audience/recipient binding where supported by the platform.
- Object version or content digest if content mutation after link issuance must be prevented.
- Rate/quota and expiration policies.
- Feasible revocation strategy.
- Prevent URL exposure in logs, browser analytics, or referrers.

### 19.2. Never Promise Immediate Revocation for Every URL

Some signed URL schemes lack per-link server state; revoking early may require policy updates, rotating signing credentials, moving/changing objects, or broker-mediated redemption. Exact capabilities depend on the provider. Every design must state **realistic revocation latency and risks of already-downloaded copies**.

URL expiration blocks only future accesses via that link; it does not delete bytes already saved on a recipient's device.

## 20. Encryption Keys and Cryptoperiods

Never apply access-token TTLs to encryption keys. A key encrypting reports may need to persist to decrypt older records and backups.

Distinguish:

1. **Activation:** when the key may begin encrypting new data.
2. **Cryptoperiod:** interval during which it is used for a specific cryptographic purpose.
3. **Deactivation:** ceasing use for new encryption operations per policy.
4. **Decrypt/verify period:** retaining older keys to read prior ciphertexts/signatures.
5. **Rewrap/re-encrypt:** migrating data to a newer key version with verification.
6. **Retirement/destruction:** only when no data, backup, or legal obligation requires that key.

For example, K1 stops encrypting new data and K2 is activated. Immediately deleting K1 while backups still contain K1-encrypted data can break restore capability. Key rotation and token expiry are **two separate lifecycles**.

### 20.1. KMS Outages

When KMS is unavailable, never store reports in plaintext or substitute hardcoded keys for uptime. Defer/deny jobs per policy, keep clear operation state, and retry once the key service recovers.

## 21. Refresh Tokens and Renewal Authority

A 10-minute access token may be renewed via a refresh token or workload credential. If refresh credentials live forever, leak, and go unrevoked, attackers can mint numerous fresh access tokens.

Reviews must determine:

- Where the refresh credential lives and what scope it holds?
- Is there an absolute lifetime or inactivity timeout?
- Are rotation/reuse detection enabled where appropriate?
- Does each refresh re-evaluate user/workload permissions?
- When a user leaves a tenant or loses roles, do newly issued tokens drop privileges?
- Are device/holder/session bindings or audience checks required?
- On compromise detection, are the entire chain and child grants revoked?

**The right to mint new tokens is itself a privilege to govern**, never something to dismiss just because access-token TTLs are short.

## 22. Secrets in CI/CD and Staging Environments

Many secrets leak from pipelines rather than production APIs.

### 22.1. Required Controls

- Build jobs never hold production runtime secrets by default.
- Separate identities and credentials between staging and production.
- Where infrastructure supports it, use workload federation or short-lived credentials.
- Scope permissions per pipeline job and target environment.
- Never issue production secrets to untrusted pull requests.
- Keep secrets out of build arguments, Docker layers, and artifacts.
- Redact logs, error reports, and test fixtures.
- Assign owners and revoke/rotate runbooks for CI/CD compromise.
- Test that old secrets are rejected by verifiers after leak detection.

### 22.2. Removing Secrets from Git Is Not Enough

Once a static key is committed, it can linger in clones, caches, forks, CI logs, and history. Revoke it at the provider, distribute a new key safely, and investigate usage during the exposure window.

## 23. Hardening Roadmap for Legacy Vendors

When a vendor lacks dynamic credentials, you can still harden the system incrementally:

~~~mermaid
flowchart LR
    A["Inventory static secrets"] --> B["Contain and assess leaked keys"]
    B --> C["Reduce scope and separate environments"]
    C --> D["Control secret storage and distribution"]
    D --> E["Rotate and revoke old credentials"]
    E --> F["Use broker/workload identity if supported"]
    F --> G["Enforced short-lived credential"]
    G --> H["Continuous verification"]
~~~

### 23.1. Initial Phase: Shrink Blast Radius

- Inventory every place the key is used and every consumer.
- Strip keys from logs, source, images, and CI where unneeded.
- Separate environments and resource scopes.
- Restrict IAM of processes allowed to read the key.
- Constrain adapter egress and rate budgets.
- Assign owners, review dates, revocation criteria, and incident plans.

### 23.2. Transition Phase

- Check whether the vendor supports OAuth, token exchange, expirations, per-key scopes, or key-management APIs.
- If available, progressively migrate workloads to short-lived tokens with negative tests.
- Otherwise, introduce an adapter restricting key usage while explicitly documenting direct vendor-use risks of exposed keys.
- Migrate consumers in cohorts and monitor old-key usage.
- Revoke the old key at the provider; test old-key rejection.
- Decommission legacy routes and remove excess IAM rights.

Never label a static key **“short-lived enforced”** merely because its local cache refreshes frequently.

## 24. Failing Securely on Issuer or Secret Manager Outages

| Fault | Correct behavior | Anti-pattern |
|---|---|---|
| Issuer timeout, token still valid | May reuse unexpired token per policy; bounded retries. | Unbounded retries or logging tokens. |
| Issuer timeout, token expired | Defer/deny and reissue upon recovery. | Skipping expiry validation. |
| Policy unavailable | Do not mint grants without verifying permissions. | Default allow. |
| Secret manager unavailable | Use designed fallback without widening privileges. | Static admin key in source. |
| KMS unavailable | Defer sensitive cryptographic operations. | Writing plaintext. |
| Multi-version rotation | Verify old/new keys during bounded transition. | Trusting arbitrary issuers/`kid`s. |
| Slow revocation propagation | Alert, contain, and measure effective denial latency. | Claiming instant revocation without verification. |
| Abnormal clock skew | Fix clocks and monitor. | Opening huge leeway windows. |
| Worker refresh failure | Keep job in clear state; safe retry/deferral. | Activating root credentials. |
| Audit sink failure | Durable buffer or block mandatory operations per policy. | Committing without required evidence. |

### 24.1. During Degraded Operation

Tasks **not requiring sensitive secrets** may continue if permitted by business contracts. Never turn an issuer outage into an excuse to skip export authorization, make buckets public, or use plaintext keys.

## 25. Testing Expiration Enforcement at the Point of Use

Pseudocode illustrating testing with synthetic credentials in an authorized environment.

~~~python
def test_expired_token_is_rejected(issuer, verifier, test_clock):
    worker = synthetic_verified_workload()
    report = synthetic_report(tenant="T9")

    test_clock.set("2026-11-07T10:00:00Z")
    token = issuer.issue(
        principal=worker,
        resource=report,
        audience="conversion-service",
        action="convert",
        lifetime_seconds=120,
    )

    assert verifier.convert(report, token).allowed

    test_clock.set("2026-11-07T10:03:00Z")
    denied = verifier.convert(report, token)

    assert not denied.allowed
    assert verifier.no_unauthorized_side_effect(report)
~~~

To make tests credible:

- Fake clocks must actually govern the verifier, not only the client.
- If the vendor is external, use test credentials and controlled real elapsed time.
- Inspect side effects on vendor/storage/DB, not merely response codes.
- Verify issuer, audience, scope, expiry, and key version.
- If fault injection fails to actually trigger the fault, the result is inconclusive, never pass.

## 26. Full-Lifecycle Test Matrix

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | Token before `nbf`. | Reject. |
| T02 | Token valid and within scope. | Only granted action/resource allowed. |
| T03 | Token past `exp` beyond leeway. | Reject. |
| T04 | `exp` before `iat` or exceeding max lifetime. | Reject per contract. |
| T05 | Wrong issuer. | Reject. |
| T06 | Wrong audience. | Reject. |
| T07 | Token with tampered action/resource. | Reject. |
| T08 | Tenant T9 token used against T12. | Reject. |
| T09 | Grant revoked before expiry. | Reject within defined SLA. |
| T10 | Refresh using revoked source credential. | Must not mint unauthorized new tokens. |
| T11 | User/workload loses authority before renewal. | Broker denies or narrows scope. |
| T12 | Job arrives after old token expired. | Worker fetches fresh valid token. |
| T13 | Issuer outage while token still valid. | Follow approved fallback; no privilege escalation. |
| T14 | Issuer outage while token expired. | Do not reuse expired token. |
| T15 | Old vendor key past rotation cutoff. | Vendor rejects. |
| T16 | Controlled clock skew. | Respects leeway/`nbf`/`exp`. |
| T17 | 100 workers refreshing concurrently. | No uncontrolled retry storm. |
| T18 | Dynamic DB lease expires. | New logins reject old credential. |
| T19 | Open DB session on revocation. | Behaves per connection policy. |
| T20 | Signed URL expires. | No new accesses outside policy. |
| T21 | Signed URL forwarded to someone else. | Behaves per bearer/holder design. |
| T22 | Fake secret leaked in debug log. | Redaction/alert and incident workflow triggered. |
| T23 | Queue contains token. | Schema/test scanner blocks or detects. |
| T24 | App rollback post-revocation. | Does not resurrect old keys. |
| T25 | Duplicate queue event after token refresh. | Does not multiply side effects. |
| T26 | Vendor processed request then response lost. | Status lookup/idempotent retry. |
| T27 | KMS outage. | No plaintext fallback. |
| T28 | Secret manager returns old key version. | Rejected against version/expiry policy. |
| T29 | Staging attempts to use production key. | Blocked or detected per isolation policy. |
| T30 | Emergency revocation. | Measure latency until effective denial. |

**Key point:** old-key rejection must be measured at the provider/resource server. Tests checking only that the app no longer configures the old key do not prove the key is unusable.

## 27. Observability and Auditing Without Leaking Secrets

### 27.1. Key Events

| Event | Safe fields |
|---|---|
| `credential.requested` | Requester, purpose, requested scope. |
| `credential.issued` | Non-secret grant ID, issuer, scope, `expires_at`. |
| `credential.renewed` | Parent/new grant IDs, result, expiry. |
| `credential.denied` | Principal, action, reason code. |
| `credential.rotated` | Old/new key versions, rollout stage. |
| `credential.revoked` | Actor, grant ID, reason, cutoff, result. |
| `credential.rejected` | Expired/revoked/wrong-scope/wrong-issuer. |
| `leakage.detected` | Detection source and ticket, zero plaintext secrets. |

Never store raw tokens, passwords, signed URLs, or private keys in logs, traces, metrics, tickets, or audits. Correlate using unprivileged grant IDs.

### 27.2. Metrics

- Count of static secrets past review lifecycle.
- Percentage of credentials carrying wildcard/admin scope.
- Issuer latency, error rate, and capacity.
- Refresh failure rate and refresh retry-storm signals.
- Count of requests rejected due to expiry/revocation.
- Latency from revocation decision to effective denial.
- Old-key usage during rotation windows.
- Negative test coverage by credential type.
- Secret detections across repos/logs/artifacts.
- Audit gaps and lost telemetry sources.

Never attach token values or personal data to metric labels.

## 28. Runbook for Mass Token Expiration

Symptoms: spike in 401/403 expired errors, growing queue backlog, issuer timeouts, workers refreshing concurrently.

1. Identify affected service, issuer, verifier, and start time.
2. Check expirations, token versions, clocks, and signing trust.
3. Distinguish normal expiry from compromise-driven revocation.
4. Tune concurrency and retry/backoff to avoid overloading the issuer.
5. Restore valid token issuance paths and check workload identities.
6. Never disable `exp`/signature checks; never enable admin fallbacks.
7. Reconcile accepted jobs and uncertain outcome states.
8. Verify previously revoked credentials have not returned.
9. Run expiry/revocation negative tests post-recovery.
10. Document timeline, root cause, impact, and recurrence preventions.

Rehearse using synthetic workloads within approved bounds, avoiding customer disruption during fault tests.

## 29. Sample ADR: Bounding Vendor Credential Lifetimes

~~~text
ADR ID: CASE-SECRETS-004
Title: Time-bounded credential for document conversion
Status: Proposed / Accepted / Superseded

Context:
  One vendor key is long-lived and shared across environments.
  Queue jobs may wait longer than a desired token lifetime.

Security invariants:
  No raw bearer token in queue, logs or artifacts.
  No broad vendor privilege in ordinary worker.
  Token bound to audience, action, tenant and resource.
  Expired token rejected by vendor verifier.
  Revoked key rejected after effective cutoff.
  Issuer outage must not trigger admin fallback.

Decision:
  API stores committed job reference without secret.
  Worker validates job and current execution authority.
  Worker authenticates to token broker via workload identity.
  Broker issues scoped short-lived token close to use.
  Vendor validates issuer, audience, scope and expiry.
  Rotation and revocation managed separately.

Alternative:
  If vendor only supports static key:
  use environment-scoped keys, restricted adapter,
  controlled secret storage, rotation and provider revoke.
  State that true short-lived vendor credential is unavailable.

Rollout:
  Inventory -> containment -> canary -> new credential
  -> old-key cutoff -> negative tests -> remove legacy route.

Recovery:
  No reactivation of compromised key, no fail-open.
  Deferred jobs can be retried under renewed authority.

Evidence:
  Resource-server expiry test, old-key rejection,
  worker tenant-scope negative tests, issuer outage,
  telemetry redaction and audit completeness.

Residual risks:
  Already downloaded data cannot be recalled.
  Provider revocation may have nonzero latency.

Owners:
  Security, Export Team, Platform, Vendor Integration.
~~~

## 30. Review Checklist

- [ ] Identified owners and issuing/verifying systems for every secret.
- [ ] Distinguished cache TTL, token expiry, lease, and rotation.
- [ ] Resource servers enforce not-before, expiry, and scope.
- [ ] Tokens do not exceed policy-allowed lifetimes.
- [ ] Renewals recheck current authority and enforce hard maximums where needed.
- [ ] Workload identity replaces static shared keys where supported.
- [ ] No bearer tokens placed into queues, DLQs, logs, or CI artifacts.
- [ ] Separated staging/production credentials and secret read rights.
- [ ] Applied appropriate lifetimes, scopes, audiences, tenants, and resources.
- [ ] Enforced rate limits/quotas on high-privilege tokens.
- [ ] Configured refresh margins, jitter, single-flight, and retry budgets.
- [ ] Issuer/KMS outages do not fail open.
- [ ] Planned token/key rotation with bounded transition windows.
- [ ] Old keys genuinely rejected by verifiers post-cutoff.
- [ ] Maintained emergency revocation playbooks and measured propagation.
- [ ] Verified DB connection behavior after lease expiration.
- [ ] Signed URLs have realistic lifetimes and revocation models.
- [ ] Encryption keys follow separate cryptoperiod/recovery lifecycles.
- [ ] Negative tests cover pre/post-expiry, wrong audience, and revocation.
- [ ] Tested delayed jobs, duplicates, retries, and revoked roles.
- [ ] Rollbacks never restore compromised keys.
- [ ] Audits/metrics contain zero raw secrets.
- [ ] Residual provider limitations have documented evidence and owners.

## 31. Practical Exercise

**Context:** Export Worker calls API A supporting 10-minute tokens and vendor B supporting only static API keys. Jobs queue for 45 minutes and run for 10 minutes. Users may lose privileges while a job waits.

~~~text
A_ACCESS_TOKEN_TTL = 10 minutes
B_API_KEY_CACHE_TTL = 10 minutes
B_PROVIDER_EXPIRY = none
QUEUE_PAYLOAD = {job_id, tenant_id, user_access_token}
WORKER_FALLBACK = shared_admin_key
LOGGING = full_request_headers
~~~

Answer the following:

1. Which field reflects provider-enforced expiry? Which is merely caching?
2. Why is putting the user token in the queue risky?
3. Redesign how the worker requests token A close to the API call.
4. If the user's authority is revoked, how must the worker behave per contract?
5. If issuer A fails, may `shared_admin_key` be used?
6. For vendor B, how do you reduce scope and separate environments?
7. Is deleting key B from logs enough when the key has leaked?
8. How do you verify old key B is rejected by the vendor after rotation?
9. How should DB connections opened before lease expiry be checked?
10. Does signed URL expiry delete files already downloaded by recipients?
11. List the eight most important negative tests.
12. Which metric actually measures revocation latency?
13. Write a brief ADR noting trade-offs and residual risks.
14. Explain the difference between encryption key retirement and token expiry.

### 31.1. Solution Hints

- Key B cache TTL does not expire vendor B's key after 10 minutes.
- API stores a job reference; worker fetches short-lived token A just before use.
- Token broker must verify workload identity and resource/tenant/action.
- When issuer A is unavailable, defer/deny; never widen authority via admin fallback.
- Key B must be revoked at the provider with an old-key rejection test.
- Queues/telemetry hold no raw secrets.
- Signed URL expiry stops only new access, not already-downloaded data.
- Encryption keys tie to backups/ciphertexts and thus follow a separate lifecycle.

## 32. Anti-Patterns to Remember

**“A secret manager makes all keys expire.”** False if the verifier/vendor enforces no expiry.

**“Refreshing every ten minutes means short-lived credentials.”** False if refreshing the same static key.

**“Successful rotation means the old key is unusable.”** You must revoke and test at the provider.

**“Shorter TTL always means absolute safety.”** Broad scope and flawed refresh still create risk.

**“Token expiry deletes all accessed data.”** Previously extracted copies cannot be recalled via expiry.

**“Deleting the key from Git completes incident response.”** You must revoke at the issuer and investigate usage.

**“When the issuer is down, just use an admin key temporarily.”** This is fail-open and violates secure design.

**“DB lease expiration means all sessions stop immediately.”** Session behavior depends on the database and configuration.

**“Tokens and encryption keys should use the same TTL.”** No; cryptoperiods and decrypt/restore requirements differ.

**“Keep the old key around for safe rollback.”** Compromised keys must never be reactivated.

**“Client-side `exp` checks are enough.”** The resource server must enforce validation.

## 33. Summary

**Bounding secret lifetimes** is a security decision about **when credentials are accepted, renewed, and invalidated**, not a cache configuration knob. Systems must define issuers, verifiers, scopes, lifetimes, refreshes, rotation, revocation, and provider-imposed constraints.

The LearningHub case study yields three practical conclusions: never store access tokens in queues for delayed jobs; issue short-lived credentials under current authority just before use; and when a vendor supports only static keys, acknowledge the limitation, partition privileges, protect storage, genuinely rotate/revoke, and test with the old key at the provider.

Ask when reviewing any secret: **“If leaked right now, what could this credential do, for how long, what actually stops it after expiry, and do we have evidence the old credential is rejected?”** Answering with implementation, negative tests, and audits integrates least privilege, secure defaults, defense in depth, and fail-secure design across the entire secret lifecycle.
