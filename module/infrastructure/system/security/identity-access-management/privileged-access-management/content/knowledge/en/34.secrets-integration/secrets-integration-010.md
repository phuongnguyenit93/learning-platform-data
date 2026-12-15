# Handling secret manager outages

## 1. Why is a secret manager outage a PAM problem?

A secret manager stores or issues sensitive data such as service account passwords, API keys, and system access credentials. In a Privileged Access Management (PAM) system, the secret manager may participate in issuing credentials for administrative sessions, authenticating workloads, rotating passwords, and revoking temporary access. When this component suffers an outage, the impact is not merely an application failing to read a configuration value: the organization may lose the ability to open administrative sessions or verify which credentials remain valid.

The incident handling goal is keeping authorized business operations running within designed limits while preserving least privilege, access durations, revocation capability, and audit evidence. Target connectivity alone should not be treated as sufficient evidence to continue using a privileged credential.

Running example: a payment application fetches database credentials through a secret manager. An operations team uses PAM to open maintenance sessions on the same database. When the secret manager loses connectivity for 20 minutes, the running application may still hold valid connections, whereas a request to open a new administrative session requires a fresh authorization decision. These two cases must have separate policies.

After this lesson, learners can distinguish outage types, determine permitted actions in degraded mode, design bounded caches, and establish recovery runbooks without creating standing administrative privileges.

## 2. Pinpoint the exact failing component

A "cannot fetch secret" message is insufficient to conclude the entire secret manager is down. Failures may lie in the network path, workload identification mechanism, policy, the secret management system itself, or the target system using the credential.

| Observation | Initial investigation direction | What not to infer |
|---|---|---|
| Endpoint timeout | DNS, routing, proxy, firewall, service load | The credential has definitely expired |
| TLS handshake failure | Trust chain, system clock, endpoint hostname | Certificate checks can be disabled to recover |
| Workload auth error | Token, certificate, identity provider, audience config | Target account password needs changing |
| Policy denial | Path read rights, identity, policy changes | It is transient so just keep retrying |
| Secret read succeeds yet target login fails | Credential version, rotation state, target account locked | Secret manager healthy means secret is always valid |
| Only one region or one client fails | Network scope, endpoint, client config | The whole system must switch to break-glass |

These directions are starting points, not confirmed diagnoses. Cross-check sanitized logs, dependency statuses, and a controlled test from the exact affected zone.

Separate secret manager capabilities: reading static secrets, issuing dynamic credentials, renewing leases, authenticating clients, rotating credentials, and writing audits. One capability may fail while others keep working. A generic health indicator does not prove PAM credential-issuance flows are ready.

## 3. Classifying credentials and fail-closed decisions

### 3.1. Static secrets and dynamic credentials

A **static secret** typically persists until changed or revoked, such as a service account password. Having fetched a copy before an outage does not guarantee that copy is still the accepted version.

A **dynamic credential** is issued on demand with a defined lifetime or lease. If renewal fails, the client must operate within existing bounds. Never extend leases locally, recalculate deadlines from the last cache read, or treat successful target connections as confirmation that access was renewed.

Leases in the secret manager and actual state on the target system do not necessarily change simultaneously. A credential past lease expiration yet still accepted by the target may reflect incomplete revocation. This requires control and reconciliation, not a license for overdue usage.

### 3.2. Decisions by action and privilege level

Fail-closed means denying an action when mandatory authorization conditions cannot be proved. Enforcement scope must be specified per flow rather than using a blanket "allow on error" flag.

| Action | Typical pre-designed handling |
|---|---|
| Issue new administrative credential | Deny when authentication, approval, or mandatory authorization checks are missing |
| Expand privilege or resource scope | Deny; outages never create additional permissions |
| Renew temporary credential | Treat as successful only after valid confirmation from authoritative system |
| Reuse cached service credential | Allow only if dedicated policy permits and all limits remain valid |
| Continue open privileged session | Follow pre-defined session duration, monitoring capability, and revocation conditions |
| Start workload without credential | Wait or stop under control; never fetch secrets from unmanaged locations |
| Emergency infrastructure recovery access | Use prepared break-glass workflow with separate scope and duration |

If policy requires real-time verification of revocations or current privileges, losing connectivity to the verification source is enough to block that request. Caching cannot substitute for a mandatory condition the system cannot currently verify.

## 4. Designing degraded mode before an incident

### 4.1. Setting explicit serving limits

For each secret-consuming flow, pre-define:

- Business owner and credential owner.
- Actions allowed to continue, resource scope, and maximum privilege level.
- Whether caching is permitted; max cache age and max degraded duration.
- Lifetimes of credentials, leases, auth tokens, and admin sessions.
- Immediate-stop conditions, such as suspected compromise, revocation requests, or loss of mandatory audit logging.
- How to block new grants while letting in-flight work finish within approved bounds.

Limits are pre-approved configuration, never widened by clients on error. A low-sensitivity read job and an admin session capable of altering permissions must not share one degraded policy simply because both read from the same secret manager.

### 4.2. Operational states

An easy-to-track operational model uses four states:

```text
NORMAL
  | dependency fails, scope confirmed
  v
DEGRADED_BOUNDED
  | limit reached / revocation requested / control conditions unmet
  v
BLOCKED

DEGRADED_BOUNDED or BLOCKED
  | dependency recovers and passes functional checks
  v
RECOVERING
  | version, lease, privilege, and audit reconciliation complete
  v
NORMAL
```

Not every flow may enter `DEGRADED_BOUNDED`. Flows requiring live authorization checks may transition straight from `NORMAL` to `BLOCKED`. An endpoint responding again suffices only to start `RECOVERING`, not to declare all credentials and sessions safe.

## 5. Bounded secret caching

### 5.1. A cache is not a second vault

Caching reduces call volume and can sustain certain flows during dependency outages. In exchange, it lengthens secret copy lifetimes, delays visibility of rotations or revocations, and introduces another surface to protect.

Cache only the exact credential needed by the workload; cache keys must distinguish identity, environment, resource, role, and version appropriately. Never share one cache across workloads with different permissions. Prefer limiting copies to memory if architecture allows; still govern process-read permissions, crash dumps, and diagnostic data exports.

If the design requires persisting caches to disk, evaluate encryption, decryption-key management, file permissions, retention, and recovery. Never let privileged credentials appear in repositories, images, shared config files, logs, or unguarded backups. Cache encryption does not eliminate risk if an attacker can access both the key and the decrypting process.

### 5.2. Computing expiration using the shortest bound

Example: a dynamic credential issued at 09:00 expires at 09:30. Cache policy allows keeping it at most 10 minutes from the last authoritative validation at 09:12. The organization allows degraded mode for at most 8 minutes starting at 09:15. The client reserves a 1-minute safety margin ahead of credential expiration.

```text
Credential limit after safety margin: 09:29
Cache age limit:                      09:22
Degraded mode limit:                  09:23

Time to stop using cache:             09:22
```

These are policy examples, not recommended durations for every system. If approval or session deadlines also apply, take the minimum across all of them. Cut off earlier on revocation events or suspected exposure.

Cache age must be measured from an authoritative verification; cache reads do not refresh cache age. After a process restart, never implicitly start a fresh degraded window. If trustworthy timestamps and required state cannot be reconstructed, the client must deny cache use.

Absolute wall-clock time and monotonic clocks must be used appropriately so clock adjustments cannot stretch usage windows. If clock skew exceeds designed bounds, treat credential validity as unprovable.

### 5.3. Cache check pseudocode

The following is pseudocode describing policy decisions, not a product API:

```text
function mayUseCachedCredential(request, entry, incident, policy, now):
    if not policy.allowsCachedUse(request.action):
        return DENY
    if policy.requiresOnlineAuthorization(request.action):
        return DENY
    if not exactIdentityAndScopeMatch(request, entry):
        return DENY
    if entry.revokedOrSuspectedCompromised:
        return DENY
    if not trustworthyTimeAndPersistedIncidentState(incident, now):
        return DENY
    if not requiredLocalControlsAvailable(request):
        return DENY

    deadline = minimum(
        entry.credentialNotAfter - policy.expirySafetyMargin,
        entry.lastAuthoritativeValidation + policy.maxCacheAge,
        incident.degradedStartedAt + policy.maxDegradedDuration,
        request.approvalNotAfter
    )

    if now >= deadline:
        return DENY

    recordDecisionWithoutSecret(request, entry.versionId, deadline)
    return ALLOW_EXISTING_SCOPE_ONLY
```

For static secrets lacking an issuer-published expiration, policy must still impose explicit cache usage caps. Never interpret "no expiry" as infinite usage permission. Non-applicable deadlines must be explicitly represented in design; a missing mandatory deadline is an error, never silently skipped.

## 6. Containing cascading failures during dependency outages

### 6.1. Budgeted timeouts and retries

Place connection and overall request timeouts inside business latency budgets. Retries apply only to transient errors and idempotent operations. Use exponential backoff with jitter, capping retry attempts and total retry duration.

Authorization denials do not magically turn into transient errors. Relentless retries cannot fix policies, yet increase load, obscure root causes, and trigger account lockouts or rate limits.

Be especially careful with new credential requests: a timeout may occur after the server issued a credential yet before the client received the response. Never blindly loop issuance calls. Use system-supported deduplication or reconcile by request ID; if the outcome is unknown, record uncertain state and handle per runbook.

### 6.2. Circuit breakers and preventing thundering herds

A circuit breaker pauses dependency calls after exceeding error thresholds, then permits a small probe volume when retry time arrives. It sheds load and helps applications respond deterministically, yet never authorizes bypassing security checks.

When thousands of processes simultaneously expire caches or restart, they can flood secret requests. Mitigate this by coalescing concurrent refreshes for the same identity/resource, refreshing early with jitter within valid windows, and bounding concurrency. Never coalesce requests across identities with different permissions.

After recovery, open traffic gradually by client cohorts. Avoid restarting all workloads simultaneously to "clear errors," because restarts both discard valid caches and trigger load spikes against the secret manager and identity provider.

### 6.3. Existing connections

An open database connection may keep working after the credential used to open it expires or changes, depending on target system mechanics. Manage connection age, session age, and session-closing capabilities separately from secret TTL.

If regulations require terminating access at a set time, blocking new secret fetches is not enough: there must be a way to end corresponding sessions or connections. When revocation cannot be executed, log the discrepancy, restrict access at controllable layers, and escalate as an appropriate security incident.

## 7. Break-glass for infrastructure recovery

Break-glass is a pre-managed emergency access path. It is not copying admin passwords from personal laptops or sharing passwords in chat when the secret manager is down.

This path needs sufficiently independent dependencies so the same failure does not disable it. For instance, if emergency credentials are needed to fix the secret manager itself, retrieving those credentials must not depend solely on the broken secret manager. Yet that independence must be bounded and audited so it does not create a standing administrative backdoor.

A typical workflow includes:

1. Incident commander confirms need, target system, and concrete recovery actions.
2. Authorized party approves or activates the defined emergency mechanism; authenticate the operator via still-functioning methods.
3. Grant least privilege for the shortest feasible duration, tied to an individual and incident ID. Use JEA-restricted commands or roles if the recovery mechanism supports them.
4. Monitor, log actions, and alert on emergency account usage. If central auditing is down, use an approved alternative evidence store with integrity protection.
5. End the session, revoke temporary access, rotate used credentials, and verify at the target system.

If mandatory break-glass control conditions cannot be satisfied, do not improvise alternative access paths mid-incident. Escalate to authorized leadership under existing contingency plans.

## 8. Incident response runbook

### Phase A — Confirm and scope

Confirm start time, affected region, failing operation types, and involved dependencies. Investigate using request IDs, error categories, and latencies; never ask users to paste full secrets or tokens into tickets.

List affected workloads, privileged sessions, and critical credentials. Identify credentials nearing expiry, jobs needing fresh credentials, jobs that can finish safely, and sessions requiring immediate revocation.

### Phase B — Activate degraded policy

Block new grants or renewals when conditions are unmet. Permit caching only per flow-specific policy, publish serving-window end times, and track remaining time. Avoid unnecessary changes to policies, topology, or rotations while system state remains unclear.

Never confuse pausing routine rotation with skipping an exposure-driven rotation. Suspected credential compromise requires a dedicated emergency handling and revocation path, even if business disruption must be accepted.

### Phase C — Recover dependencies

The secret manager owner resolves root causes per supported architecture: network, certificates, identity, service cluster, or storage. Switching endpoints or failing over uses only pre-tested configs, still verifying TLS, trust roots, policies, and required consistency.

Meanwhile, the PAM team monitors active sessions and permissions; application teams drain or perform controlled stops upon expiration. Never stretch client TTLs to dodge published stop deadlines.

### Phase D — Reconcile before returning to normal

Test functional flows using a least-privilege test identity: authenticate, read or issue a credential, use on target resource, handle lease, and observe corresponding audits. Tests must match the affected scope; never use top-tier admin credentials merely for health checks.

Reconcile uncertain-outcome requests, leases that should have expired, credentials generated during the outage window, and interrupted rotations. Only afterward reopen traffic incrementally and exit degraded mode.

### Phase E — Close and improve

Revoke emergency permissions, close unnecessary sessions, handle break-glass credentials, and finalize incident evidence. Document root cause, scope, outage duration, policy decisions, and follow-up improvements. Separate "service restored" from "all post-incident risks and drifts resolved."

## 9. Interrupted rotations and credential recovery

A difficult scenario is a secret manager outage striking mid-way through changing a service account password. At least three states must be checked: the value on the target system, the version stored in the secret manager, and the version cached by clients. They may be out of sync.

Never blindly loop rotations or try multiple passwords repeatedly. That can create undetermined versions or lock the account. Use journals, audits, and controlled connector checks to determine which step completed, via system-supported mechanisms.

Once the valid active version is verified, update clients via normal managed flows, refresh connections in waves, and confirm old version revocation at the target. If the target supports a credential overlap window, bound that window per policy; never assume every system supports two concurrent versions.

If restoring the secret manager from backup is required, verify whether the backup reflects credentials on the target. A storage snapshot may be technically valid yet hold old passwords or lack recent lease records. Restoring data does not automatically restore consistency across secret manager, clients, and target systems.

## 10. Observability and audit evidence

Monitor both serving availability and safety limits. A dashboard showing only HTTP successes may miss applications running on nearly expired caches or credentials no longer satisfying policy.

| Signal group | Examples to monitor | Operational meaning |
|---|---|---|
| Dependency | Timeouts, auth errors, grant errors, regional latency | Isolate root cause and blast path |
| Credential | Remaining lifetime, renewal errors, uncertain grant requests | Predict stop times and reconciliation needs |
| Cache | Cache age, degraded-mode usage counts, expiry-blocked requests | Verify cache policy enforcement |
| PAM sessions | Blocked new sessions, expiring sessions, unrevoked sessions | Govern lingering admin privileges |
| Emergency | Break-glass activations, operators, end deadlines | Ensure accountable ownership of exceptions |
| Recovery | Functional test outcomes, version drift, pending audit sync | Determine readiness to return to normal |

Evidence should include incident ID, timestamp, workload or individual, non-sensitive resource identifier, action, outcome, decision reason, and applied policy. Never log secret values, private keys, tokens, auth headers, or full responses containing credentials. Check version identifiers for sensitivity before logging as well.

If local audit buffering is required, bound disk capacity, protect read/write permissions, monitor write errors, and plan post-recovery synchronization. When logging capacity is exhausted and auditing is mandatory for an action, that action must be blocked per policy. Never silently drop logs to keep systems running.

## 11. Controlled drills

Drills prove actual behavior before real dependencies fail. Run them in authorized environments or scopes, using test credentials and clear drill termination plans.

| Test scenario | Expected behavior |
|---|---|
| Timeout reading secret | Bounded retries; use cache only if conditions met |
| Policy returns denial | Never enter network-error fallback branch |
| Dynamic credential nearing expiry | Stop ahead of safety margin if renewal fails |
| Restart during degraded mode | Never start a fresh cache or outage window to extend privilege |
| Mandatory audit loss | Block exact audit-dependent actions or use approved alternative |
| Interrupted rotation | Detect uncertain state; reconcile rather than brute-forcing credentials |
| Dependency just recovered | Reopen in waves, verify versions/leases, avoid thundering herds |
| Old session survives revocation | Detect and execute session termination per design |

Outcomes must record both when blocking began and why. A drill fails if the application merely "avoids crashing" while keeping expired credentials in use or losing access trails.

## 12. Practice scenario

At 09:15, the payment application loses connectivity to the secret manager. The current credential expires at 09:30; the cache expires at 09:22 per the earlier example. An administrator requests a new maintenance session at 09:17, while another admin session was already approved until 09:20.

The application may continue only within permitted cache scope until 09:22 and must have an appropriate drain/stop plan. If a revocation request or suspected exposure arises sooner, this limit ceases to justify continued operation.

The request to open a new maintenance session is denied if mandatory checks cannot complete. Activate break-glass only when work genuinely serves incident recovery and satisfies emergency procedures. The existing session must not auto-extend past 09:20; if mandatory controls are lost earlier, handle per session stop conditions.

The secret manager responds again at 09:19. Operations transitions to `RECOVERING`, tests credential issuance and usage flows under control, verifies auditing, reconciles uncertain-outcome requests, and refreshes clients in waves. Endpoint recovery time does not automatically lift limits governing existing sessions.

Self-check questions:

1. Why does the database still accepting a credential not prove the credential is permitted for continued use?
2. Which timestamps must be minimized across to calculate cache usage expiry?
3. Why should network errors, authorization errors, and post-grant timeouts not share identical retry logic?
4. If restored from backup where the target credential version is newer, what must be checked before reopening traffic?
5. What evidence shows break-glass has ended for both access sessions and credentials?

A sound outage-handling design clearly answers three questions at any moment: who still holds access to which resources, when does that privilege expire, and what evidence verifies those decisions?
