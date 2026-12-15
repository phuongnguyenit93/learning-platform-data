# Identity rotation in workload identity

A service can run continuously for weeks, yet the evidence it uses to prove its identity should not implicitly share the same lifespan. If a credential is stolen, how long the credential remains accepted directly affects the window an attacker can impersonate the workload.

In the context of workload identity, **identity rotation** generally refers to rotating credentials, keys, and identity-proving documents while keeping the workload's logical identity stable. Changing the service's principal or identifier is a different change that must be handled as an identity and access migration.

This lesson helps learners distinguish objects requiring rotation, design automated credential lifecycles, maintain connections during transitions, and handle renewal failures or suspected key compromise.

## 1. Distinguishing identity from identity evidence

Suppose the `invoice-worker` service is allowed to read a queue and write invoice-processing results. Authorization policies should attach to the service identity in the corresponding environment, rather than to a token string that changes frequently.

| Object | Role | When does it change? |
| --- | --- | --- |
| Logical identity, such as `invoice-worker` in production | Indicates which workload is accessing | When service boundaries, environment, owner, or permission model change |
| Credential, such as access token or certificate | Provides evidence for receivers to authenticate identity | By lifetime, issuance policy, or security event |
| Workload private key | Proves key possession in asymmetric mechanisms | By key rotation policy; replacing a certificate does not guarantee replacing the key |
| Issuer or CA signing key | Basis for verifying credentials issued by the issuer | By trust infrastructure lifecycle or incident handling |
| Trust bundle or verification key set | Tells receivers which issuing keys are trusted | When adding, replacing, or removing trusted keys |

For example, two credentials `C1` and `C2` can both represent `invoice-worker`. They have different issuance times, expiration times, and credential identifiers. The receiving party still enforces the same least-privilege policy for this service.

Creating a new principal on every renewal fragments policies and audit records. Conversely, having every replica share one long-lived private key means losing one replica can compromise credentials for the whole group. Clearly choose identity granularity and credential scope: service, instance, run session, or task.

## 2. What risks does rotation reduce?

### 2.1. Limiting usage time of stolen credentials

Short-lived credentials limit how long a stolen copy can pass expiration checks. However, this is only useful when receivers actually check validity and the workload can obtain new credentials without storing an equivalent long-lived secret.

For instance, a bearer token valid for 15 minutes can continue to be used for the remaining duration if no additional blocking mechanism exists. Issuing a new token to the legitimate workload does not by itself invalidate the old token.

### 2.2. Reducing reliance on manual operations

An automated lifecycle prevents services from waiting for humans to swap tokens in environment variables or redeploy merely to renew. Automation also enables early detection of errors such as agents unable to reach the issuer, applications failing to reload new credentials, or receivers lacking updated verification keys.

### 2.3. Rotation does not replace other controls

Short-lived credentials cannot fix overly permissive policies. Nor do they fix an actively compromised host: an attacker can keep requesting new credentials if issuance conditions are still met or the renewal path is hijacked.

Furthermore, credential lifetime is not always the lifetime of an application session or authenticated connection. A TLS channel established before a certificate expires is not implicitly closed at the exact moment the certificate expires. Connection lifetimes, re-authentication mechanisms, and how permission changes are enforced must be considered separately.

## 3. Automated rotation lifecycle

A typical design has three roles: the workload, a credential-managing component, and the issuer. The managing component can be an in-app library, agent, proxy, or platform-provided mechanism.

```mermaid
sequenceDiagram
    participant W as Workload
    participant M as Credential manager
    participant I as Issuer
    participant R as Receiving service
    M->>I: Request credential using workload evidence
    I->>I: Check current issuance conditions
    I-->>M: Credential C1 and lifetime
    M-->>W: Provide C1
    W->>R: Request authenticated with C1
    M->>I: Request new credential before expiration
    I-->>M: Credential C2
    M->>M: Validate and prepare C2
    M-->>W: Switch to C2
    W->>R: New request uses C2
    M->>M: Retire copy of C1 per policy
```

This process must ensure the following conditions:

1. The issuer determines the workload is eligible to receive credentials for the right identity. Depending on the platform, this relies on attestation, platform identity, or a controlled credential exchange chain.
2. The new credential has the exact subject, issuer, intended audience, and lifetime per contract. Never accept credentials for another environment or workload solely because the signature is valid.
3. The application can use the new credential before the current credential loses validity.
4. Reissuance decisions must respect current workload state and policy. A disabled workload should not continue renewing indefinitely.
5. Expired credentials must not continue being used to open new access; never bypass authentication just to preserve availability.

SPIFFE illustrates separating stable identifiers from short-lived evidence: SPIFFE ID identifies the workload, while SVID carries verifiable evidence. The Workload API supplies credentials and trust data; SPIFFE documentation describes automatically rotating short-lived keys and certificates. [Source: SPIFFE Concepts](https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/).

## 4. Choosing renewal timing and overlap windows

### 4.1. Do not wait until near expiration

Renewal timing must allow enough margin for issuance requests, retries, credential loading, connection checks, and clock skew. These factors depend on the system; no single fixed renewal percentage fits every platform.

A design condition can be expressed as:

```text
Remaining time when starting renewal
    > renewal request budget
    + retry budget
    + loading and switchover time
    + clock and operational safety margin
```

These components are budgets to measure and select, not a guarantee that the issuer will always recover within that time. When the system provides an official SDK or renewal schedule, understand and use that mechanism rather than adding a conflicting custom loop.

Jitter slightly staggers renewal times across replicas. If thousands of replicas start at 10:00 and all renew at 10:40, the issuer can experience a sudden load spike even when average load is low.

### 4.2. Example overlap of two credentials

This is a hypothetical schedule for illustration, not a mandatory configuration:

| Time | Event |
| --- | --- |
| 10:00 | Issue `C1`, expires at 11:00 |
| 10:40 | Begin renewal, receive `C2`, expires at 11:40 |
| 10:42 | Application loads `C2`; new requests begin using `C2` |
| 10:42–11:00 | `C1` may still be accepted by receivers if not revoked or blocked |
| 11:00 | `C1` expires; receivers checking expiration must reject `C1` for new authentication |

The overlap window aids smooth transition, yet is also the period when both credentials can be accepted. Do not keep old credentials indefinitely as a fallback. If `C1` leaks, normal rotation schedules may need to yield to incident response procedures.

### 4.3. Balancing lifetime and operability

Short lifetimes increase issuance frequency and dependency on the renewal path. Long lifetimes increase how long a stolen credential remains usable. When choosing, weigh permission sensitivity, workload characteristics, issuer reliability, and the ability to block credentials early.

A batch job running for a few minutes has different needs from a continuously processing service. A system in an intermittently connected environment also has different constraints from a stable internal cluster. Do not resolve these differences by issuing all workloads a shared long-lived credential.

## 5. Successful reissuance does not guarantee successful switchover

Rotation has at least three distinct outcomes to separate: the issuer minted a new credential, the workload loaded the new credential, and the receiving service successfully authenticated the new credential.

### 5.1. Tokens and in-application caching

If an application reads a token only at startup and caches it indefinitely, the platform updating the token on disk has no effect on subsequent requests. The request-sending component must fetch tokens from an updatable source or use a library-appropriate refresh mechanism.

Do not put tokens into logs to verify versions. Observe expiration timestamps, system-managed versions, or suitable credential identifiers, with access controls on observability data.

### 5.2. Certificates, private keys, and TLS context

New certificates and their corresponding private keys must be loaded consistently. If an application reads a new certificate paired with an old key, TLS handshakes can fail. Replacing files independently can create a window where mismatched pairs are observed.

One design pattern is preparing a complete credential bundle, validating it, then atomically switching the active reference to the new bundle. Exact mechanisms depend on the library and platform; swapping files does not automatically guarantee an existing `SSLContext` or connection pool has been updated.

SPIFFE integration docs describe how SPIFFE Helper can fetch and write credentials, monitor expiration, proactively retrieve new versions, and signal child processes. This illustrates two separate responsibilities: distributing credentials and making the application use the rotated credentials. [Source: Working with SVIDs](https://spiffe.io/docs/latest/deploying/svids/).

### 5.3. In-flight connections and tasks

Already-sent requests or long-lived streams may remain bound to an older authentication state. Define how open connections are handled: drain within limits, cap connection pool lifetime, reconnect, or close per incident policy.

Do not tear down all connections simultaneously just upon receiving a new credential if doing so causes unnecessary disruption. Conversely, do not assume a connection staying open for days still satisfies authorization requirements solely because it authenticated at initial handshake.

## 6. Rotating issuer keys and trust data

Workload credential rotation and issuer signing-key rotation are related processes with different scopes. If a workload already received a new token signed with `K2`, while the receiving service only knows `K1`, authentication still fails.

For a planned JWT signing-key rotation, an illustrative sequence is:

1. Distribute public key `K2` via trusted channels to verifiers before signing with it.
2. Confirm key-update paths work, including caches and low-traffic instances.
3. Begin issuing tokens signed with `K2`.
4. Retain `K1` verification capability for old still-valid tokens within defined policy bounds.
5. After the last old token expires, plus an approved time margin, remove `K1` from accepted keys.

If `K1` signed its last token at 10:00 and the maximum lifetime of those tokens is one hour, removing `K1` at 10:05 breaks tokens valid until 11:00. If tokens have multiple lifetime tiers, consider every tier covered by that key.

For PKI, also account for certificate chains, intermediate CAs, trust anchors, and receiver chain-building paths. Do not mechanically copy a JWT key-rotation schedule to a root CA rotation. The general rule is to ensure the new trust path is ready before issuing credentials that depend on it.

During a signing-key or CA compromise incident, it may be necessary to remove old trust early and accept availability impact. That is an emergency response decision distinct from routine maintenance overlap.

## 7. Logical model for managing rotation

The pseudocode below describes desired behavior, not an SDK or production code to deploy directly. Issuance and verification functions must be implemented using the platform's trusted mechanisms.

```text
activeCredential = NONE

onCredentialReceived(candidate):
    verifyCandidateMatchesExpectedWorkload(candidate)
    verifyIssuerAudienceAndLifetimeWhereApplicable(candidate)
    verifyCredentialAndPrivateKeyMatchWhereApplicable(candidate)
    preparedClient = prepareClientUsing(candidate)
    probeAuthenticationWithoutBusinessSideEffects(preparedClient)

    previous = atomicSwapActiveCredentialAndClient(
        candidate, preparedClient
    )
    retirePreviousWithinConnectionAndRetentionPolicy(previous)
    emitRotationSuccessWithoutSecretMaterial()

onRefreshFailure(error):
    recordFailureWithoutSecretMaterial(error)
    if activeCredential exists and isStillValid(activeCredential):
        retryWithBackoffAndJitterWithinRemainingBudget()
    else:
        stopCreatingRequestsRequiringThisCredential()
        exposeCredentialUnavailableState()

beforeNewAuthenticatedRequest():
    snapshot = readActiveCredentialAndClientAtomically()
    requireUsableCredential(snapshot)
    sendRequestUsing(snapshot)
```

Several points warrant clarification:

- The probe step checks authentication only through an appropriate check path; do not create invoices, transfer funds, or invoke side-effecting operations to test a credential.
- If the probe fails, do not switch to an unusable candidate. Continue tracking remaining lifetime of the current credential and alert on the cause.
- “Retiring” the old copy on the workload does not prove stolen copies were revoked at the receiver.
- If multiple threads detect approaching expiration simultaneously, single-flight or centralized management avoids unnecessary concurrent reissuance.
- Continuing to retry for recovery is valid; continuing to send requests with an expired credential or relaxing authentication is invalid.

Applications should use credential components with built-in rotation support when appropriate. Writing custom renewal loops should only be considered when issuance contracts, clocks, caching, retries, and how libraries consume credentials are thoroughly understood.

## 8. Example: invoice-worker calling a storage service

Suppose there are 20 replicas of `invoice-worker`. Each replica receives short-lived credentials per platform conditions. The storage service allows this identity to write to the invoice-results area, but denies reading HR data.

The desired operational flow includes:

1. Replicas start up and prove eligibility to receive the production workload's identity.
2. The managing component retrieves credentials, sets up clients, and reports readiness only after required access paths work.
3. Replicas renew before expiration on a jittered schedule.
4. Each replica switches clients for new requests to the newly received credential.
5. Old connections are handled per lifetime limits and service policy.
6. When a replica terminates, issuing credentials for that run session must be prevented per platform mechanics; handling of still-living credentials is defined separately.

Suppose the issuer already minted a new version, yet five replicas report errors after the old version expires. Check whether they actually reloaded the credential and updated their clients. Merely increasing TTL can mask a reload bug without fixing the cause.

If errors occur across all replicas only when the issuer rotates signing keys, inspect verification-key distribution and caching at the storage service. Reissuing tokens repeatedly with the new key will not help a receiver that still trusts only the old key.

Permissions must not be widened during switchover to “try getting it working.” New credentials for the same workload must remain subject to the defined least-privilege policy.

## 9. Handling suspected credential compromise

Periodic rotation is a preventive activity. When evidence shows a credential was stolen, simply requesting a new credential is insufficient.

Determine at least three questions: which credential leaked, whether the attacker can still request new credentials, and which receivers might still accept the old credential.

A response procedure may include:

1. Isolate the compromised workload or environment and block unauthorized reissuance paths.
2. Disable relevant registrations, attestation conditions, or issuance permissions where mechanisms support it.
3. Block old credentials via revocation, deny policies, or trust changes appropriate to the credential type.
4. Assess and handle sessions, streams, or connections established using that credential.
5. Issue new credentials to clean workloads and confirm required access.
6. Cross-check audit logs for actions occurring while the credential could have been abused.

For self-contained tokens verified offline, stopping new token issuance does not automatically notify every receiver that the old token is revoked. Stopping access before expiration requires an additional enforcement mechanism at the verifier or authorization layer. Exact capability depends on design.

For compromised certificates and private keys, likewise do not assume every system checks revocation in real time. Know the deployed mechanism, propagation latency, and effect on open connections.

## 10. Monitoring rotation with operational signals

Counting how many times the issuer minted credentials is insufficient. Good signals reflect issuance, loading, usage, and rejection.

| Signal | Meaning when abnormal | Investigation path |
| --- | --- | --- |
| Remaining lifetime of credential currently used by app | Risk of expiration even though issuer may still be healthy | Renewal schedule, issuer call path, cache, and reload |
| Most recent successful rotation at workload | No evidence of switchover within expected interval | Agent, SDK, update-handling flow |
| Renewal errors by cause | Separates overload, network, issuance denial, identity error | Issuer, policy, and workload evidence |
| Latency from issuance to active use of new copy | Detects new copy stuck in distribution or loading | File watcher, TLS context, client cache |
| Authentication errors after rotation | Possible wrong audience, issuer, trusted key, or clock | Filtered rejection-reason logs without sensitive data |
| Receivers still using old trust data | Risk of failure during signing-key transition | Key cache and trust-bundle distribution path |

Alert thresholds should align with recovery budgets. If fixing a common failure takes ten minutes while alerts fire only when two minutes remain on a credential, the alert arrives too late for that scenario.

Do not log bearer tokens, private keys, or full authorization headers. Logs should correlate workload identity, timestamp, issuer, outcome, and event identifier; instance-identifying data must also be managed appropriately to avoid unbounded metric cardinality.

## 11. Scenarios to verify during design

The scenarios below are verification exercises for deployed systems, not QA runs or tests performed within this article.

### Scenario A: Temporary issuer outage

A workload holds a valid credential while a renewal attempt fails. Desired behavior is to keep using the valid credential within policy limits, retry with backoff and jitter, and monitor remaining lifetime. If the credential expires before recovery, operations needing that identity must stop or return clear errors.

### Scenario B: New credential appears but application does not reload

The system must distinguish “issued” from “in use.” Verify via new requests or appropriate client and receiver telemetry. Do not conclude success solely from the modification timestamp of a credential file.

### Scenario C: New verification key has not reached receiver

Use canary rollout or a controlled check to detect drift between issuance and verification. For planned key rotation, finish distributing new trust data before expanding issuance with the new key.

### Scenario D: One replica is compromised

Verify whether that replica can be blocked from receiving new credentials, to what extent already-issued credentials can be blocked, and whether blast radius is one instance or the entire service. Outcomes depend on key separation, attestation, and issuance policies—not TTL alone.

### Scenario E: Changing principal

If migrating from `invoice-worker-v1` to a new principal, migrate policies and reconcile audits as an identity migration. Overlap while both principals hold permissions must be time-bounded and monitored. Routine credential rotation does not require this principal-change workflow.

## 12. Self-check questions

**Why can an old credential still call APIs after a new credential was issued?**

Because reissuance and revocation are two separate actions. The old credential may still be unexpired and unblocked at the receiver. A previously authenticated connection can also have its own lifecycle.

**Does replacing a certificate guarantee the private key was replaced?**

No. A new certificate can be issued for the same key. If the goal is reducing key lifetime or handling key compromise, verify the process actually generates and switches to a new key.

**Should TTL be extended whenever expiration errors appear?**

Identify the cause first. Errors may lie in the renewal path, issuance permissions, issuer load, clocks, or credential reload mechanisms. A longer TTL is a risk and availability trade-off, not a default fix for rotation bugs.

**What must a complete rotation design demonstrate?**

Eligible workloads receive scoped credentials, switch to new versions before expiration, retire old copies per policy, and behave clearly when reissuance fails. The system must also govern trust data, open sessions, and access blocking during incidents. Logical identity and least privilege must remain consistent throughout.
