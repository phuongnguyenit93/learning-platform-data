# Identity store availability

## 1. Identity store availability is availability for which operations?

A learning platform may still load its homepage while learners cannot log in, instructors cannot load permission groups, and administrators cannot suspend accounts. Saying "the system is still running" does not accurately describe IAM status.

**Identity store availability** is the ability to provide identity-related data and operations when the system needs them, within defined time bounds and correctness conditions.

An identity store that answers fast yet returns permissions revoked long ago fails the requirements of an action needing current permissions. Conversely, rejecting a wrong password per policy is not an availability incident just because the user failed to log in.

In this lesson, an identity store can be a directory, an account database, or a service providing identity status. Do not assume every store has the same protocol, replication model, or failover mechanism.

The goal is scoped availability design: knowing which paths need current data, which paths can proceed with still-valid evidence, when to stop, and how to recover without resurrecting revoked permissions.

## 2. Distinguishing data types often lumped together as "identity store"

| Data type | Examples | Consequence when unreachable |
| --- | --- | --- |
| Profile | Display name, language | Can display fallback labels or cached data per policy |
| Identity link | Issuer/subject mapping to internal account | May fail to recognize the right login account |
| Credentials and auth status | Verifier data or authenticator bindings | Cannot complete certain authentication flows |
| Account status | Active, disabled, deleted | Unknown whether current request may proceed |
| Membership and permissions | Tenants, groups, roles, grant basis | Cannot evaluate or have only stale data to evaluate |
| Sessions and revocations | Sessions, grants, invalidation markers | May fail to verify current validity |
| Evidence and assurance | Proofing results, authentication context | Insufficient basis for actions with specific requirements |

These data types can sit across multiple components. Adding a replica to the user database does not automatically make MFA services, DNS, signing key stores, or session stores available.

One must also distinguish the identity store from authoritative sources. HR can pause temporarily while the user store keeps serving logins; what is missing is new HR updates. Yet if a source must be queried on every login, its outage sits directly on the user serving path.

Do not call all stale data "harmless cache." A stale display name and a stale suspension status carry different consequences.

## 3. Measuring availability by user behavior and accurate outcomes

### 3.1. SLIs, SLOs, and latency

An SLI is a quantitative indicator of service level; an SLO is the target for that indicator. Availability is typically measured from valid requests handled properly, while latency indicates response time. [Google SRE — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/).

For IAM, clearly define the operation and what constitutes a good outcome. Illustrative example:

```text
Operation:
  check account status for a valid request.

Good outcome:
  return accurate conclusion per data contract within time budget.

Valid conclusions:
  account active;
  account suspended;
  non-existent, if source confirms authoritatively.

Service error:
  timeout, internal error, or unable to determine required conclusion.
```

An accurate `DISABLED` conclusion can still be a successful check operation. An HTTP 200 response lacking a trustworthy conclusion should not be counted as served properly.

### 3.2. Separating serving paths

Useful SLIs may include:

- Latency and error rate of new logins.
- Identity mapping lookup latency.
- Ability to verify existing sessions.
- Ability to write or read revocation state.
- Ability to update memberships.
- Latency from removing permissions until permissions cease taking effect.
- Ability to execute emergency administrative operations.

Do not use profile-read success rates to mask all login requests timing out. Also do not exclude load-shed requests from metrics just to make availability look better when legitimate users are genuinely unserved.

### 3.3. Error budgets must have units

An illustrative SLO is 99.9% over a 30-day window. If calculated by time, the unavailability allowance equals 0.1% × 30 days, or 43.2 minutes.

If the SLI is request-based, the error budget is the count of failed requests allowed out of total eligible requests, which does not automatically translate to the same number of minutes. A brief burst of errors during peak hours can burn more requests than a longer outage during low load.

These numbers illustrate calculation methods, not mandatory targets for every IAM system.

Beyond rates and latency, retain indicators for correctness, freshness, and revocation. "Zero outages" is not an appropriate conclusion if the system lets suspended users keep permissions past committed limits.

## 4. Map real dependencies before adding servers

A login flow may depend on:

```mermaid
flowchart LR
    U["User"] --> E["Application portal"]
    E --> I["Authentication service"]
    I --> D["Identity store"]
    I --> M["MFA or external auth source"]
    I --> K["Keys and signing service"]
    I --> S["Session / grant store"]
    D --> N["DNS, network, and trust"]
```

This is a logical diagram. Shared dependencies such as secret managers, time sources, or storage infrastructure must also be considered per deployment.

Two identity service instances accessing one database, one DNS endpoint, and one mis-rotated credential can still fail simultaneously. Process count does not capture full fault tolerance.

If a path requires all dependencies to succeed together, end-to-end availability depends on the entire chain. In a simple model with independent components and the same measurement window, one can estimate using the product of success probabilities. Independence rarely holds completely when components share networks, failure zones, or configuration.

Do not use an ideal formula to conclude the architecture is guaranteed to meet its SLO. Measure real serving paths and examine common-cause failures.

Questions to answer include: which faults take out an entire tenant, which affect only one zone, which components are shared, and does the administrative path depend on the exact component it needs to repair?

## 5. Common failure modes

| Failure mode | Examples in identity systems |
| --- | --- |
| Process or node failure | Service stopped, out of memory |
| Zone or network failure | Instance running yet clients cannot reach it |
| Overload | Connection pools, CPU, or queues exhausted |
| Configuration | Wrong base DN, wrong endpoint, incompatible schema mapping |
| Trust and secrets | Expired certificates, missing truststore, unsynchronized service credential change |
| Data or indexes | Slow queries, corrupted indexes, long-locking migrations |
| Replication | Replicas returning stale state or unable to keep up with writer |
| Dependencies | DNS, KMS, session store, or MFA unavailable |
| Bad rollout | All nodes simultaneously receive a buggy version |
| Malicious load | Credential stuffing, expensive queries, or data corruption |

A readiness endpoint returning only "process alive" does not prove identity flows work. Conversely, if every pod marks itself unready just because one shared dependency fails, the system can lose functions it could still serve.

Design health checks around instance role and serving capability. Liveness mainly detects processes needing restarts; readiness helps decide whether an instance should take suitable traffic. Avoid making probes so heavy that they overload the store themselves.

A synthetic login probe using a dedicated account can test the real path, yet must limit frequency, protect secrets, and avoid side effects like locking accounts or spamming MFA.

## 6. Replication, failover, and identity state

### 6.1. Multiple copies do not guarantee fresh data

Replication maintains copies, yet modes carry trade-offs in lag, potential data loss, and when changes become readable.

For example, PostgreSQL documentation describes the data-loss window of asynchronous log shipping when the primary fails before data is transmitted. Do not assume every standby already holds every primary commit. [PostgreSQL — Log-Shipping Standby Servers](https://www.postgresql.org/docs/current/warm-standby.html).

In IAM, changes that have not yet reached a replica may be:

```text
Account was suspended.
A session was revoked.
Credential was rotated.
A privileged group was removed.
```

The fact that a replica can answer is insufficient to pick it for actions requiring current state.

### 6.2. Separating read availability and write availability

A topology may continue reading when the write source fails while being unable to write changes. In that case:

- Displaying some profiles can continue.
- Provisioning new accounts may have to wait or fail clearly.
- Changing credentials must not report success unless durably written per contract.
- Removing permissions needs an effective enforcement point, not just writing to a queue.
- Requests requiring latest-state confirmation may have to stop.

Do not turn a "request accepted" response into "permissions revoked." If operations are asynchronous, verifiable states and completion criteria are required.

### 6.3. Failover requires write-authority control

When suspecting the primary failed, do not let every replica accept writes independently. If both sides accept changes without an appropriate mechanism, state can diverge: one side locks an account while another continues issuing credentials or permissions.

Election, fencing, and writer-management mechanisms depend on the product. Ensure the old writer is no longer treated as authoritative once the new writer enters service.

Quorum configuration or node counts do not automatically prove linearizability for every operation type. Protocol contracts, read data, and partition-handling policies must be understood.

### 6.4. Cross-region failover must preserve the right trust domain

A standby region needs matching data, keys, tenant configs, trust, and policies. Switching to an arbitrary faster-responding endpoint can select the wrong identity source.

Do not fail over an unfound user to another directory and accept someone with the same email or username as the same account. Mapping still requires source namespaces and stable identifiers.

## 7. RTO, RPO, and recoverability

| Concept | Question |
| --- | --- |
| RTO — Recovery Time Objective | Within what target duration must functions be restored? |
| RPO — Recovery Point Objective | What is the maximum acceptable data loss measured by recovery point? |
| High availability | When some components fail, under what contract can functions continue? |
| Disaster recovery | When environment or data suffers major disruption, how is the system recovered? |
| Durability | Is accepted data durably retained per commitments? |

Replication does not replace backups. Accidental deletions or bad writes can replicate to every replica. Backups also do not replace HA if restoring takes longer than permitted disruption targets.

An identity store recovery plan must also account for security data: mappings, suspension states, credentials, sessions or revocation positions, encryption keys needed to read data, and related configuration versions.

In particular, restoring an old snapshot can resurrect `ACTIVE` state, memberships, or credentials revoked after the snapshot. Data recovery must go hand in hand with reconciling security changes and session decisions, not just reopening database ports.

Restore testing must verify data usability, appropriate access permissions, and working dependencies; an existing backup file does not prove RTO or RPO are achieved.

## 8. Timeouts, deadlines, and retries without unbounded load

A slow identity store can hold many threads and connections of calling services. When clients retry in unison, new load piles onto unfinished load.

Timeouts, backoff, jitter, and retry safety must be designed together; errors or timeouts do not prove prior operations had no effect. [Amazon Builders' Library — Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).

An illustrative budget:

```text
Login request deadline: 2 seconds.

Inside:
  budgets for connect, TLS, and reading response;
  remaining time for application processing;
  retries, if permitted, must fit within remaining deadline.
```

Setting 2-second timeouts at all three layers and retrying multiple times at each layer does not guarantee the request finishes within 2 seconds.

Operations must be classified:

| Operation | What to consider before retrying |
| --- | --- |
| Reading profile | Can re-read, yet still adds load and has freshness requirements |
| Checking password | Can affect failure counters or anti-guessing controls |
| Verifying one-time OTP | Outcome may already have been consumed |
| Changing password | Timeout can happen after the change already applied |
| Adding group or granting permission | Needs duplicate handling and current state checks |
| Refresh token with rotation | First request may already have invalidated the old token |

Do not retry a credential rejected as invalid as if it were a network error. Do not let frontend, gateway, service, and SDK each retry independently without a shared budget.

Time values must be chosen from serving-path requirements and real metrics. Do not copy a sample timeout and assume it fits every directory, location, and authentication mechanism.

## 9. Fault isolation and overload control

A slow store should not be allowed to exhaust resources for every function in the application.

Mechanisms that can be used include:

- Bounded connection pools with explicit wait timeouts.
- Concurrency limits per dependency.
- Bounded-size, deadline-aware queues to avoid accepting more work than capacity allows.
- Per-tenant or per-client-group quotas so one load source does not take down all tenants.
- Circuit breakers to pause calls with high failure probability while a dependency is degraded.
- Isolating interactive load from batch or large sync jobs.
- Shedding non-essential work per predefined policy.

Overload handling can include serving degraded functionality or rejecting part of the load to protect the system. [Google SRE — Handling Overload](https://sre.google/sre-book/handling-overload/).

For IAM, "degrading" does not mean skipping authorization or MFA checks. You can pause avatar syncing, yet never grant unsubstantiated privileges just because the store is slow.

An open circuit breaker only signals that the call path is being protected from further load. It does not prove the account is active, the user has permissions, or the dependency is definitely dead. The decision layer still must choose the right outcome for each operation.

When a dependency recovers, do not slam all backlogs and retries at once. Ramp recovery rates, probe partial load, and monitor latency, pools, and queues.

Capacity must also be reserved for emergency administration and revocation. If full-user-list exports consume every connection across all paths, the system may have no resources left to suspend a compromised account.

## 10. Controlled graceful degradation

### 10.1. Distinguish missing data from a negative conclusion

```text
Source confirms:
  account is suspended.

Source unresponsive:
  no fresh conclusion from source yet.

Source confirms:
  no account within authoritative scope.
```

Three cases must not collapse into one `null` value with identical fallback. If the current source confirmed `DISABLED`, do not use an `ACTIVE` cache to invert the conclusion.

A not-found result also requires exact adapter semantics. A directory search lacking visibility permissions or hitting size limits is not an authoritative "does not exist" conclusion.

### 10.2. Per-action matrix

| Action | Illustrative behavior when mandatory source is failing |
| --- | --- |
| Display name on an open page | Use fallback label or profile cache per view permissions |
| Read a function with an existing session | Continue only if evidence and policy permit existing state |
| New login needing source verifier | Return temporary error when unable to authenticate |
| Mandatory step-up | Do not treat outage as completed step-up |
| Change credentials or recovery channel | Do not record success when conditions and outcome are undetermined |
| Grant administrative permissions | Do not allow by default because policies or states cannot be read |
| Revoke permissions | Record accurately what executed vs. what has not taken effect; apply designed emergency handling |

The matrix is a decision-making example, not a universal policy forcing every application to accept the same level of stale data.

### 10.3. Accepted snapshots must be scoped

A snapshot used for access decisions may require:

```text
subject, tenant, and relevant context
specific status or permission conclusion
data source and version
meaningful freshness confirmation timestamp
policy version
expiration and revocation conditions
```

Do not take a profile cache and infer the user retains all previous permissions. Do not use tenant A's cache for tenant B.

Specifically, a recent `cachedAt` does not mean fresh source data. Copying a stale entry across two cache tiers must not reset the evidence age. Replica lag and sync lag must be factored into freshness requirements per contract.

### 10.4. Maintain exact session bounds

A valid session can let an application continue certain interactions without re-authenticating on every request, yet still has termination and re-authentication conditions. [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/).

Do not automatically extend session or token lifetimes just because the identity store is down. Once a session reaches its re-authentication deadline, being able to read a stale permission cache does not replace the re-authentication requirement.

If an action demands immediate revocation or prohibits stale current state, the bounded cache mode illustrated below is unsuitable. That function must use a check path meeting requirements or stop when lacking sufficient grounds.

## 11. Java: read decision with bounded snapshot

The example uses Java 17+ and standard library only. A hypothetical policy permits route `GET /me/progress` to use a snapshot confirmed at most 120 seconds ago when the source is temporarily unreachable.

This is an intentional choice of the example, not a safe default for all data. Accepting this window must be defined upfront; it means changes not yet observed within the window might not yet affect decisions.

Preconditions:

- `SessionEvidence` is created by the server from a verified session; clients cannot supply `verified = true`.
- `StateSnapshot` comes from an authoritative data path or protected cache.
- `observedAt` preserves the true confirmation timestamp, never reset when copying caches.
- `mayReadOwnProgress` permission speaks only to reading the actor's own data in that tenant.
- Resource queries after the decision still use the server's subject and tenant, not an arbitrary owner from the client.

```java
import java.time.Duration;
import java.time.Instant;

public final class IdentityStoreAvailabilityDemo {

    enum LookupStatus {
        FOUND, NOT_FOUND, UNAVAILABLE
    }

    enum Decision {
        ALLOW,
        ALLOW_BOUNDED_FALLBACK,
        DENY,
        REAUTHENTICATE,
        TEMPORARILY_UNAVAILABLE
    }

    record SessionEvidence(
            String subjectId,
            String tenantId,
            String sessionId,
            Instant expiresAt,
            Instant reauthenticateBy,
            boolean verified) {
    }

    record StateSnapshot(
            String subjectId,
            String tenantId,
            String sessionId,
            boolean accountActive,
            boolean mayReadOwnProgress,
            Instant observedAt,
            String policyVersion) {
    }

    record LookupResult(LookupStatus status, StateSnapshot snapshot) {
    }

    private static final Duration MAX_STATE_AGE = Duration.ofSeconds(120);

    static Decision decideReadOwnProgress(
            SessionEvidence session,
            LookupResult lookup,
            StateSnapshot cached,
            String currentPolicyVersion,
            Instant now) {

        if (session == null
                || !session.verified()
                || session.subjectId() == null
                || session.tenantId() == null
                || session.sessionId() == null
                || session.expiresAt() == null
                || session.reauthenticateBy() == null
                || !now.isBefore(session.expiresAt())
                || !now.isBefore(session.reauthenticateBy())) {
            return Decision.REAUTHENTICATE;
        }

        if (lookup == null || lookup.status() == null) {
            return Decision.TEMPORARILY_UNAVAILABLE;
        }

        if (lookup.status() == LookupStatus.NOT_FOUND) {
            return Decision.DENY;
        }

        boolean fallback = lookup.status() == LookupStatus.UNAVAILABLE;
        StateSnapshot state = fallback ? cached : lookup.snapshot();

        if (state == null
                || state.observedAt() == null
                || state.observedAt().isAfter(now)
                || currentPolicyVersion == null
                || !currentPolicyVersion.equals(state.policyVersion())) {
            return Decision.TEMPORARILY_UNAVAILABLE;
        }

        if (!session.subjectId().equals(state.subjectId())
                || !session.tenantId().equals(state.tenantId())
                || !session.sessionId().equals(state.sessionId())) {
            return Decision.DENY;
        }

        Duration age = Duration.between(state.observedAt(), now);
        if (age.compareTo(MAX_STATE_AGE) > 0) {
            return Decision.TEMPORARILY_UNAVAILABLE;
        }

        if (!state.accountActive() || !state.mayReadOwnProgress()) {
            return Decision.DENY;
        }

        return fallback
                ? Decision.ALLOW_BOUNDED_FALLBACK
                : Decision.ALLOW;
    }

    public static void main(String[] args) {
        Instant now = Instant.parse("2026-11-26T04:00:00Z");
        String policyVersion = "own-progress-v3";

        SessionEvidence session = new SessionEvidence(
                "S1", "tenant-a", "session-21",
                now.plusSeconds(600),
                now.plusSeconds(300),
                true);

        StateSnapshot fresh = new StateSnapshot(
                "S1", "tenant-a", "session-21",
                true, true, now.minusSeconds(30), policyVersion);
        StateSnapshot stale = new StateSnapshot(
                "S1", "tenant-a", "session-21",
                true, true, now.minusSeconds(121), policyVersion);
        StateSnapshot disabled = new StateSnapshot(
                "S1", "tenant-a", "session-21",
                false, true, now.minusSeconds(5), policyVersion);

        LookupResult online = new LookupResult(
                LookupStatus.FOUND, fresh);
        LookupResult down = new LookupResult(
                LookupStatus.UNAVAILABLE, null);
        LookupResult disabledOnline = new LookupResult(
                LookupStatus.FOUND, disabled);
        LookupResult notFound = new LookupResult(
                LookupStatus.NOT_FOUND, null);

        System.out.println("Online: " + decideReadOwnProgress(
                session, online, fresh, policyVersion, now));
        System.out.println("Down, fresh cache: " + decideReadOwnProgress(
                session, down, fresh, policyVersion, now));
        System.out.println("Down, stale cache: " + decideReadOwnProgress(
                session, down, stale, policyVersion, now));
        System.out.println("Disabled overrides active cache: "
                + decideReadOwnProgress(
                        session, disabledOnline, fresh, policyVersion, now));
        System.out.println("Not found does not use cache: "
                + decideReadOwnProgress(
                        session, notFound, fresh, policyVersion, now));
    }
}
```

Expected output:

```text
Online: ALLOW
Down, fresh cache: ALLOW_BOUNDED_FALLBACK
Down, stale cache: TEMPORARILY_UNAVAILABLE
Disabled overrides active cache: DENY
Not found does not use cache: DENY
```

The program illustrates the decision logic of one defined route; it does not implement database clients, token verification, or distributed revocation mechanisms.

Key points to understand:

1. `UNAVAILABLE` differs from `NOT_FOUND` and differs from a suspended account.
2. An invalid or incomplete current source response does not cause the code to fall back to a positive cache to ignore the issue.
3. Freshness is checked on both the live and cache branches per the example's contract; a freshly received response carrying a stale timestamp is still rejected from use.
4. The code does not know whether newer changes have not yet reached the snapshot. Age limits protect only within the stated stale-data acceptance model.
5. Session expiration or re-authentication deadlines cannot be bypassed using caches.
6. Do not reuse this function for changing recovery channels, granting roles, or other actions just because they share the same subject.

If policy requires knowing for certain the account has not been revoked at request time, a mechanism enabling that condition check must be used. A 30-second-old snapshot still does not prove no change happened in the past 30 seconds.

## 12. Observing both the source and degraded functionality

A system can serve some requests from cache while the origin is failing. Keep two perspectives:

```text
Functional availability:
  can users perform the operation within contract?

Source health:
  is the store responding accurately, sufficiently fresh, and within required time?
```

Looking only at frontend request successes can mask an origin outage until caches expire simultaneously.

Indicators to choose per system include:

| Group | Examples |
| --- | --- |
| Requests | Source error rates, timeouts, p95/p99 latency |
| Resources | Active/waiting connections, threads, CPU, queues |
| Replication | Lag, current writer, change-apply errors |
| Security data | Revocation latency, unreconciled state |
| Cache | Data age, fallback usage rate, decisions blocked due to staleness |
| Degraded mode | Affected tenants/functions, duration sustained |
| Recovery | Backlog, processing speed, error rate as load returns |

High cache hit rates do not prove security state is fresh. HTTP 2xx responses from a health endpoint also do not reflect the entire login flow.

External path checks can be combined with internal telemetry. Synthetic requests need dedicated accounts and data, bounded load, and avoidance of triggering unnecessary sensitive operations.

Alerts must tie to impact and error-budget burn; simultaneously maintain separate alerts for correctness violations such as overly slow permission revocation. Do not wait for high error rates before caring that a replica is serving stale permissions.

Logs and traces can record source, operation type, result category, correlation ID, policy version, and fallback usage status. Do not log passwords, usable tokens, or full identity profiles.

Also do not place subject identifiers as metric labels on every request if doing so causes excessive series cardinality or leaks unnecessary data. Choose granularity fitting diagnostics and telemetry access permissions.

## 13. Restoring service to a trustworthy state

When the store begins answering again, do not immediately treat all operations as back to normal.

An illustrative recovery sequence:

1. Identify which component failed and which data source is currently authoritative.
2. Confirm endpoints, trust, writer, and replication status.
3. Review critical security changes during the outage.
4. Confirm caches, mappings, and policy versions remain compatible.
5. Restore partial load and observe errors, latency, and pools.
6. Process backlogs in a bounded way and skip superseded tasks per business rules.
7. Reconcile operations with undetermined outcomes.
8. Close degraded mode only when completion criteria are met.

For a timed-out credential change request, find out whether it applied. Do not rewrite an old password or rerun a change command from a pre-outage snapshot just to make systems "consistent."

A queued group-grant task must not execute if the account is now suspended and current policy no longer allows it. Backlog recovery must understand current states and versions.

If recovery from an old backup copy is detected, review related sessions, grants, and revocation markers. Restoring the user table while missing session-control data can make serving paths operate with wrong state.

Deployment rollbacks also require data compatibility. Do not assume old binaries can read every post-migration schema, or that rolling back config will automatically undo executed identity updates.

## 14. Emergency administration paths and break-glass

If identity system administration permissions can only be granted through the very store that is failing, operations teams can lose the ability to recover. Architectures must inspect dependencies of the administrative path, not just regular users.

An emergency access mechanism can be prepared in advance with:

- Dedicated administrative identities and scope, appropriately protected.
- Limits on authorized users and activation conditions.
- Credentials or evidence not completely dependent on the component needing repair, if risk models permit.
- Recording of actor, timestamp, reason, and actions.
- Time bounds, approvals, and post-use reconciliation per policy.
- Periodic testing to verify the mechanism still works when needed.

This path needs just enough permission to recover and must be protected from use as routine admin login. Do not create an unconditional fallback for every user when the directory stops answering.

Do not embed a shared admin password into the application and try it when source authentication fails. That completely alters account control models and turns an outage into a condition opening a powerful access path.

If the organization lacks a prepared, approved emergency access mechanism, incident response must follow existing authoritative operational channels. An exception-catching handler in code is not the place to self-grant emergency privileges.

## 15. End-to-end scenario: identity store outage during class hours

Suppose the platform has predefined:

```text
Public content:
  does not require identity store lookup per read.

Read own progress route:
  requires valid session;
  may use eligible snapshot up to 120 seconds old.

New login:
  requires completing authentication with configured source.

Change recovery or grant privileges:
  requires current checks and corresponding authentication;
  never uses progress-read fallback.
```

Illustrative timeline, timestamps in the same time zone:

| Time | Event | Outcome per example policy |
| --- | --- | --- |
| 08:59:30 | Eligible snapshot confirmed for S1 | Saves timestamp and scope, preserves age on cache copy |
| 09:00:00 | Origin starts timing out | Opens incident handling and limits dependency load |
| 09:00:30 | S1 reads progress via valid session | May use 60-second-old snapshot if all other conditions pass |
| 09:00:40 | S1 attempts to change recovery | Cannot use read-route fallback permission to allow change |
| 09:01:31 | S1 continues reading, no fresh snapshot | 121-second-old snapshot no longer meets limit |
| 09:02:00 | Origin recovers and confirms S1 suspended | Does not use old ACTIVE cache to keep allowing access |
| Post-recovery | Process pending requests and jobs | Checks current state, does not blindly execute all old items |

Unauthenticated users can still view public content, while new logins temporarily fail to complete. Users with valid sessions also cannot extend sessions past limits or use them for actions requiring uncompleted step-up.

The example shows availability can differ by function. Communicating status clearly helps users understand which operations are temporarily affected without receiving misleading messages like "incorrect password" for a source error.

## 16. Verifying fault tolerance

HA designs must be verified in authorized environments and scopes. The scenarios below are illustrative test plans, not executed operations.

| Test scenario | What to observe |
| --- | --- |
| One node stops | Does serving path fail over properly and keep sufficient capacity? |
| DNS or routing failure | Are instances truly independent or do they lose the source together? |
| Store responds very slowly | Do deadlines, pools, and queues hold their bounds? |
| Login load spikes | Are tenants isolated and critical admin paths preserved? |
| Stale replica | Are actions requiring fresh data properly blocked? |
| Permission removed during partition | Does stale-effect window stay within policy? |
| Credential/certificate rotation | Do serving paths switch cleanly and detect bad trust? |
| Backup restore | Are mappings, statuses, and revocation data restored accurately? |
| Origin returns | Do retries and backlogs cause a secondary overload? |
| Undetermined write outcome | Does the system reconcile before retrying or reporting success? |

Testing "node dead" is insufficient when real causes can be simultaneous misconfiguration, missing trust anchors, or bad data writes. Logic failures and data failures must be covered alongside server failures.

Pass criteria should be concrete behaviors: completing within deadlines, no privilege escalation, no resurrection of old credentials, accurate data recovery, and meeting defined objectives. A dashboard turning green is a signal, not yet proof across serving paths.

## 17. Self-practice scenarios

### Scenario A: user database has three replicas yet login still fails

A shared MFA source stops responding.

**Expected outcome:** analyze all login dependencies. Three replicas do not fix another mandatory component on the authentication path; never treat MFA failures as having passed that factor.

### Scenario B: cache still ACTIVE, source returns DISABLED

A live request confirms the account was suspended, while a 20-second-old cache still records active.

**Expected outcome:** respect the current conclusion. Never use fallback to override a confirmed negative result.

### Scenario C: cache still valid yet session expired

A fresh permission snapshot was fetched, the session reached its re-authentication deadline, and the source is failing.

**Expected outcome:** caches do not extend sessions. Transition to an appropriate authentication prompt or report the function temporarily cannot continue per designed flow.

### Scenario D: replication drops a revocation command

Primary fails before a revocation change reaches the standby chosen for recovery.

**Expected outcome:** handle per RPO and security data reconciliation procedures. Do not claim all sessions were revoked solely because a prior primary once returned success.

### Scenario E: timeout after password change

The client does not know the final outcome of a credential change.

**Expected outcome:** check outcome via designed mechanisms and preserve request constraints. Do not infinitely retry or restore the old password from cache.

### Scenario F: source error turned into non-existent user

The adapter returns `null` for both timeout and not found.

**Expected outcome:** fix the result contract to distinguish inconclusive from authoritative negative conclusions. Decision layers should not be forced to guess state from an ambiguous value.

### Scenario G: service recovers yet stays overloaded

All client retries and backlogs run simultaneously.

**Expected outcome:** pace recovery rate, bound concurrency, and handle duplicates safely. Accepting new connections again does not mean the source has capacity for the entire queued backlog.

### Scenario H: snapshot copied across multiple tiers

Each new cache resets `cachedAt`, making stale data always appear fresh.

**Expected outcome:** preserve source timestamp and freshness semantics end-to-end. Local storage timestamps can help operations, yet must not replace the timestamp of the evidence used by policy.

## 18. Decisions to lock down in design

An identity store availability design must define which operations are essential, which dependencies are mandatory, what latency is acceptable, and how fresh data must be.

For each failure mode, know on what basis serving paths continue, when to return temporary errors, when to require re-authentication, and when to deny. Fallback is meaningful only when its scope, data age, and risks have been defined.

Availability also includes the ability to write security changes, revoke permissions, and recover data accurately. An identity store with multiple nodes is only part of the solution; the ultimate goal is sustaining required IAM behaviors with grounded data and permissions.
