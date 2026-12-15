# Provider Credential Rotation in Account Recovery Systems

## 1. Why is rotation part of recovery security?

An account recovery flow commonly depends on external services: sending password-reset emails, sending SMS or verification codes, performing identity checks, obtaining API access tokens, or receiving delivery callbacks. The application needs credentials to call these services.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, provider credential rotation is the process of replacing the application's credential with a provider, bringing the new credential into service, and eliminating usability of the old credential. This is an operational activity that directly impacts users' ability to regain account control when they lose their password, MFA, passkey, or authentication device.

If rotated improperly, recovery emails may stop sending while the API still returns generic messages as usual. If the old credential is not revoked, anyone holding a copy can continue using the service even after every application replica has switched to the new credential. If operations responds to an outage by skipping verification steps, a deployment mistake can become an account takeover vulnerability.

A rotation cycle targets three distinct outcomes:

- The new credential has the exact required permission scope and can execute the operations recovery needs.
- Every relevant component has switched to the proper configuration, including workers, low-traffic replicas, and standby environments.
- The old credential is no longer accepted by the provider and is no longer a valid option for rollback or restart.

This lesson presents a provider-agnostic operational design, alongside specific differences to verify for AWS, Twilio, and SendGrid. The configurations and Java types shown are application contracts, not a universal rotation API built into every service.

## 2. Identifying exactly what is being rotated

### 2.1. Application credentials differ from user recovery evidence

An API key used to send SMS lets the application call the provider. A recovery code lets a user prove eligibility to continue a recovery transaction. These two data types differ in subject, scope, and lifecycle.

Replacing an email-sending API key does not automatically invalidate already-issued reset links. Conversely, invalidating a user's reset token does not revoke an exposed system API key. If an incident affects both, two corresponding response plans are required.

| Data type | Examples | Impact to assess upon change |
|---|---|---|
| Provider-calling credential | Email API key, SMTP username/password | Sending capability and permitted scope at provider |
| OAuth client credential | Client secret or client authentication key | Ability to mint new tokens; already-issued tokens need separate review |
| Callback verification secret | Shared secret or signature verification material | Ability to accept valid callbacks and reject forged ones |
| Recovery evidence | Reset token, recovery code, challenge | A user's authorization within a recovery transaction |
| Internal cryptographic key | Token signing key, encryption key, pepper | Validity and verifiability of internal data per design |
| Rotation admin credential | Privilege to create, delete, or replace keys at provider | Ability to control other credentials and blast radius |

A configuration name like `RECOVERY_SECRET` is too ambiguous for safe operations. Inventories should specify whether a secret is used for outbound requests, inbound callbacks, or internal recovery authorization decisions.

### 2.2. A single credential may serve multiple communication directions

Do not assume a secret used to call an API affects only outbound traffic. A provider may use the same secret to sign webhooks. Rotating that credential can leave outbound requests succeeding while callback verification fails.

For example, Twilio documentation describes verifying request signatures using the primary Auth Token. When a secondary Auth Token is newly created, webhook verification still relies on the current primary until the corresponding promotion step. See [Twilio: Security](https://www.twilio.com/docs/usage/security).

Therefore, before rotating, build a dependency map: which components send, which receive, which SDKs hold secrets in memory, and which provider operations alter each secret's validity.

### 2.3. Changing storage does not change provider authorization

Writing a new value into a secret manager changes data only in that store. The new value must be issued by the provider or updated in the provider's authentication mechanism. Generating a random string yourself and storing it as an API key will not make the provider accept it.

Conversely, creating a key at the provider and forgetting to store and distribute it leaves rotation incomplete. State at the provider, the secret store, and consuming processes must all be tracked together.

## 3. Preparing an inventory and bounding blast radius

### 3.1. Inventory by provider, environment, and purpose

For each credential, know the owner, provider account or subaccount, region, endpoint, environment, scope, permitted sender or service, expiration date if any, and where the secret value is stored.

The consumer list must include API servers, notification workers, scheduled jobs, retry workers, support tools, canaries, standby deployments, and processes that may autoscale later. A replica receiving zero traffic during an observation window can still spin up right after the old key is revoked.

The sample inventory below contains only references and metadata, no credentials:

```yaml
purpose: account-recovery-email
environment: production
providerAccountRef: mail-account-main
region: region-a
senderProfileRef: recovery-sender
activeGeneration: 42
activeSecretVersionRef: /production/recovery/email/versions/42
candidateSecretVersionRef: /production/recovery/email/versions/43
consumers:
  - recovery-api
  - notification-worker
  - notification-retry-worker
  - recovery-dr-worker
owner: identity-platform
```

This is an illustrative schema. Secret paths must not be treated as freely public information, yet they remain distinct from the authenticating secret values themselves.

### 3.2. Separating runtime from credential administration privileges

A worker sending recovery emails normally needs only to read its authorized credential and perform sending operations. It should not hold permissions to mint new keys, read every secret across the organization, or delete credentials belonging to other provider accounts.

The rotation component holds elevated privileges, so constrain its managed targets and validate bindings among secret, provider account, region, and purpose. If it accepts an arbitrary secret reference from a request and uses admin rights to overwrite credentials, it can become an out-of-scope resource-modification gadget.

AWS Secrets Manager documentation covers measures such as restricting access, protecting secrets, and avoiding exposure via CLI tools. These are storage foundations, while application privileges toward providers still require dedicated design. See [AWS Secrets Manager best practices](https://docs.aws.amazon.com/secretsmanager/latest/userguide/best-practices.html).

### 3.3. New scopes must not be broader just for easier testing

A new credential should carry only the privileges required for the defined recovery operation. A full-access key might pass an email-sending canary while simultaneously opening unnecessary administrative privileges.

For example, SendGrid lets you specify scopes when creating an API key; current documentation notes that omitting the scopes field can create a Full Access key by that endpoint's default. Therefore, creating a new credential requires explicit scope verification rather than relying on a display name like “recovery-mail”. See [SendGrid: Create API keys](https://www.twilio.com/docs/sendgrid/api-reference/api-keys/create-api-keys).

## 4. Choosing a rotation strategy matching provider capabilities

### 4.1. Two credentials with overlapping validity

If the provider supports two concurrent active credentials, you can create K2 while K1 remains valid, test K2, migrate consumers to K2, and then revoke K1. Overlap eases transition but also creates a window with two active access paths, so it must have bounds and termination conditions.

AWS IAM is an example with a per-user limit on access keys. AWS also recommends preferring temporary credentials where appropriate rather than creating long-term access keys. See [Manage access keys for IAM users](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_access-keys.html).

Do not apply a two-key pattern to a provider that allows only a single active password. Nor should you delete an existing key to make room for a candidate without first confirming which consumers depend on it.

### 4.2. Only one active credential

If changing a secret immediately invalidates the old secret, you must coordinate the provider change timing with delivering the new configuration to processes. Without atomic distribution to all consumers, zero downtime cannot be promised from ordinary rolling deployments alone.

You may need to pause dispatch, hold jobs in queues within deadlines, rotate the credential, update consumers, and resume. Failing over to another provider may be used only if that provider is pre-staged and recovery policy permits it.

Never bridge an outage window by accepting an unverified challenge. Temporarily degraded sending capacity and identity-proofing conditions are two separate problems.

### 4.3. Short-lived credentials or workload identity

Where providers and protocols support them, workload identity or short-lived credentials can reduce the need to distribute long-lived secrets. Even so, you must manage permissions, refreshes, lifetimes, credential-fetch failures, and identity-source revocation.

Protocol specifics are real constraints. For instance, SES SMTP credentials differ from AWS secret access keys and are region-dependent; SES documentation does not support deriving SMTP credentials from temporary security credentials. Do not take an AWS SDK workflow and assume it applies to SMTP. See [Obtaining Amazon SES SMTP credentials](https://docs.aws.amazon.com/ses/latest/dg/smtp-credentials.html).

### 4.4. Planned rotation vs. suspected compromise rotation

Planned rotation can use generous overlap and canary windows. When credential exposure is suspected, keeping K1 alive so consumers can transition conveniently may sustain attacker access.

Emergency flows must define revocation priority, controlled sending halts, and how permitted recovery channels are maintained. A credential deemed unsafe is no longer a normal rollback option.

## 5. State model for a rotation with overlap

```mermaid
stateDiagram-v2
    [*] --> Inventoried
    Inventoried --> CandidateCreated
    CandidateCreated --> CandidateValidated
    CandidateValidated --> Canary
    Canary --> Promoted
    Promoted --> ConsumersConverged
    ConsumersConverged --> OldCredentialRevoked
    OldCredentialRevoked --> VerifiedClosed
    VerifiedClosed --> [*]
    CandidateValidated --> CandidateRejected: Validation failed
    Canary --> CandidateRejected: Canary failed
    CandidateRejected --> Inventoried: Clean up candidate and replan
```

The states in the diagram illustrate application orchestration. Every state transition must tie to observable evidence, not merely the dispatch of a command.

| State | Minimum evidence | Common mistake |
|---|---|---|
| Inventoried | Correct provider account, purpose, and consumers | Knowing only the secret name |
| Candidate created | Provider issued K2 and value saved to target | Updating only the secret store |
| Candidate validated | Correct account, scope, endpoint, and required operation | Calling only a profile-read API |
| Canary passed | Scoped consumer uses K2 with verified outcome | All requests still silently use K1 |
| Promoted | New generation config becomes choice for new dispatches | Changing only a dashboard label |
| Consumers converged | Consumers and restart paths use proper generation | Checking only active-traffic pods |
| K1 revoked | Provider confirms and appropriate check rejects K1 | Deleting only the copy in the secret store |
| Cycle closed | Restarts, DR, and retries do not restore K1 | Leaving rollback config pointing to K1 |

If a step must be retried, the run must recognize a previously created candidate or version. A timeout during key creation can happen after the provider has already succeeded. Blindly retrying creation can spawn multiple keys or hit key-count quotas.

## 6. Creating and verifying the candidate

### 6.1. Creating K2 at the authoritative source

A rotation run should carry an ID, target provider account, old credential ID, candidate version reference, expected privilege scope, and per-step state. Runs must not store credential values in reports, tickets, or logs.

If the provider returns the secret only at creation time, the creation and persistence steps must handle persistence failures. You may need to delete the unused candidate and recreate it via a verified procedure; never leave a privileged unmanaged credential lying around because persistence failed.

Automation also requires idempotency or outcome reconciliation. If the key-creation API lacks suitable idempotency, use inventory and provider-side state to resolve ambiguous outcomes rather than assuming a timeout means no key was created.

### 6.2. Testing K2's actual privileges

The candidate must be tested against real recovery operations using controlled test accounts and recipients. A successful administrative API call does not prove the key can send from the required sender or create challenges at a verification service.

Distinguish these milestones:

```text
Secret readable
    -> Client initialized
    -> Provider authenticates request
    -> Provider accepts operation
    -> Outcome reaches test destination or verified final state
```

An accepted-for-delivery response does not prove an email reached an inbox or an SMS reached a device. Depending on the provider and system requirements, observe callbacks, delivery statuses, or controlled end-to-end tests.

Canaries must never send real users' recovery links to a test address. Use synthetic accounts, test data, and proper challenge cleanup. Rate-limit canaries so they do not drive excessive cost or quota consumption.

### 6.3. Preserving full-configuration binding

A valid key paired with the wrong endpoint, account, region, or sender can still break recovery. Treat them as one consistent configuration bundle rather than updating individual fields across threads.

```text
Provider route generation 43
  providerAccountRef = mail-account-main
  region = region-a
  endpoint = approved endpoint
  senderProfileRef = recovery-sender
  secretVersionRef = version of K2
```

Provider target destinations must come from trusted configuration and corresponding allowlists. Do not let an arbitrary candidate configuration alter an endpoint and cause a rotation worker to send secrets to another server.

## 7. Distributing credentials and updating Java clients

### 7.1. Secret stores do not automatically swap already-created clients

A Java bean may read a secret at startup and retain an SDK client or a fixed HTTP header. Having K2 in the secret manager does not mean that client automatically switches off K1.

Similarly, secret caches have their own refresh policies. For example, the AWS Secrets Manager Java caching library has a configurable refresh interval; fetching a secret via cache should not be assumed to reflect new versions on every read. See [Java client-side caching for Secrets Manager](https://docs.aws.amazon.com/secretsmanager/latest/userguide/retrieving-secrets_cache-java.html).

Separately model when the secret cache updates, when clients are rebuilt, and when the new client serves dispatches. If any step lacks a time bound, you cannot compute a reliable K1 revocation timestamp from cache TTL alone.

### 7.2. Selecting the full route per dispatch

The following example stores only metadata in the route. Secret values are fetched by the client factory through a controlled channel when building a client. This record omits the API key so default `toString()` cannot leak secrets.

```java
import java.net.URI;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

record ProviderRoute(
        long generation,
        String providerAccountRef,
        URI endpoint,
        String region,
        String senderProfileRef,
        String secretVersionRef) {
}

final class ProviderRouteRegistry {

    private final AtomicReference<ProviderRoute> current;

    ProviderRouteRegistry(ProviderRoute initial) {
        this.current = new AtomicReference<>(
                Objects.requireNonNull(initial));
    }

    ProviderRoute select() {
        return current.get();
    }

    boolean promote(ProviderRoute expected, ProviderRoute candidate) {
        Objects.requireNonNull(candidate);
        if (candidate.generation() <= expected.generation()) {
            throw new IllegalArgumentException(
                    "Route generation must increase");
        }
        return current.compareAndSet(expected, candidate);
    }
}
```

A single send selects the route once and uses the matching client:

```java
ProviderRoute selected = routeRegistry.select();
ProviderClient client = clientFactory.forRoute(selected);
ProviderSendResult result = client.send(deliveryCommand);
```

`ProviderClient`, the factory, command, and result are application interfaces to implement. The factory must key its bindings by all required route fields; do not cache clients solely by provider name while ignoring account or secret version.

`AtomicReference` only provides atomic switching within a single JVM. It does not guarantee replicas have converged, the candidate has proper scope, or K1 has been revoked. Checking endpoints, banned versions, and canary outcomes belongs at configuration loading and orchestration boundaries.

### 7.3. In-flight requests and old client lifecycles

A request that selected route K1 prior to promotion may still be sending. Do not tear down connection pools or purge material used by an active client simply because the current reference just switched to K2.

If the SDK requires resource management, use draining or reference counting so old clients complete permitted tasks within a defined deadline. If safe dynamic client replacement is unsupported, controlled rolling restarts may be easier to verify.

Suspected K1 compromise may require immediate cutoff instead of graceful draining. Interrupted tasks must return to reconciliation and retry policies rather than being treated as sent successfully.

### 7.4. Restartability matters as much as hot reload

A process may use K2 in memory while deployment manifests or startup config still point to K1. When autoscaling or restarting occurs, failures return even though the earlier canary passed.

Convergence verification must include startup configuration sources, fresh instances, and standby environment boot paths—not just reading versions from a few live processes.

## 8. Containers, Kubernetes, and rarely observed replicas

Kubernetes updates Secret data in mounted volumes via eventual consistency; mounts using `subPath` do not receive automatic Secret updates. Whether the application re-reads files remains an integration responsibility. For secrets injected as environment variables, a running process does not receive new values merely because the Secret object changed. See [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

Therefore, plans must state explicitly whether the application uses environment variables, projected volumes, CSI integration, agents, or direct secret-store calls. Each has distinct refresh and restart conditions.

Commonly overlooked consumers include workers scaled to zero, weekly jobs, delayed retry jobs, standby-region deployments, and old images or manifests used during rollback. They may generate zero K1 calls during a short observation window.

A successful Secret update in the cluster does not prove every consuming workload changed. Require generation evidence from every consumer group alongside invalidating old configs along restart paths.

Do not use readiness probes to send real SMS messages or recovery emails continuously. Readiness checks must have bounded cost and impact. If a provider fails, continuously restarting processes usually fixes nothing and can cripple processing of queued work.

## 9. Queues, retries, and challenge lifetimes

### 9.1. Do not embed API keys inside every job

A recovery delivery job should carry job identifiers and required state references rather than a copy of a provider credential:

```java
import java.time.Instant;
import java.util.UUID;

record RecoveryDeliveryJob(
        UUID dispatchId,
        UUID challengeId,
        String channel,
        Instant dispatchDeadline) {
}
```

When a worker processes it, it verifies the challenge is still eligible to send, retrieves contents under data-protection policy, and selects a currently permitted route. Storing credentials inside jobs extends K1 dependency across the entire queue backlog and leaks secrets into backups, dead-letter queues, or support tools.

Some systems must pin a provider for state correlation or compliance constraints. If so, pin route references and transition rules, not raw secrets. Revoked credential versions must not stay in use merely because a job was queued earlier.

### 9.2. Rotation does not extend proofs

If queues pause during rotation, a challenge may expire before its message is sent. Workers must check expiration and state at dispatch time. Never send an expired link and silently extend its TTL to smooth over UX.

Issuing a new challenge must pass through challenge-issuance policy, rate limits, and user bindings. Provider rotation does not increase proof attempt budgets, alter token purposes, or make consumed proofs reusable.

### 9.3. Authentication failures differ from ambiguous delivery outcomes

A response documented by the provider as authentication rejection indicates the credential in use is invalid. A timeout after sending a request may happen after the provider already accepted the operation. These two situations require different retry strategies.

```text
Confirmed not accepted
    -> May schedule retry per policy and deadline.

Unclear whether accepted
    -> Reconcile or use provider-supported idempotency.

Confirmed accepted
    -> Track delivery; do not resend merely because callbacks arrive slowly.
```

An internal dispatch ID aids tracking but does not automatically make a provider's API idempotent. Rely on headers like `Idempotency-Key` only if that exact provider endpoint contracts to support it.

### 9.4. Do not try every credential on arbitrary errors

Automatic fallback from K2 to K1 on any error can mask mis-scoped K2 credentials, prolong K1 usage, or cause duplicate sends when the first request's outcome was ambiguous. It also makes proving that a canary genuinely used the new key difficult.

If retries after credential refresh are allowed, bound retry counts, check permitted versions, classify provider errors, and respect dispatch state. Revoked or suspected-compromised K1 must be excluded from candidate choices, even if still cached.

## 10. Webhooks and multi-role credentials

### 10.1. Outbound success is not enough to close rotation

Callbacks can report delivery status, verification results, or abuse alerts. If validators still hold the wrong key after rotation, the system can lose visibility into delivered messages or reject valid identity-provider outcomes.

In protocols supporting multiple verification keys during a transition, you can deploy a bounded allowed key set containing current and previous keys for a controlled window. Scope key sets by provider account, tenant, or endpoint; never test every tenant's secret against an unauthenticated callback.

Never disable signature verification to fix failing callbacks during rotation. Nor should a delivery callback be treated as proof that the user owns the address or entered the right code; it means only what the provider documents for that event type.

### 10.2. Example differences with Twilio Auth Tokens

Twilio provides an endpoint to create a secondary Auth Token and an endpoint to promote it. According to documentation, promoting deletes the current primary token and elevates the secondary to primary. Thus, promotion is more than flipping an internal application label. See [Twilio: Secondary Auth Token](https://www.twilio.com/docs/iam/api/secondary_authtoken) and [Twilio: Auth Token promotion](https://www.twilio.com/docs/iam/api/authtoken).

Plans for this case must cover both outbound API clients and webhook validators using the primary token. Do not assume that because secondary can call APIs, all validators must immediately drop the old primary before promotion.

This illustrates a specific Auth Token lifecycle, not a claim that all Twilio API keys or products behave identically. Inspect the exact credential, account/subaccount, and integrated product.

### 10.3. Old-key acceptance windows must be purposeful and bounded

If signatures created prior to a change must be accepted, understand when the provider signs, whether it retries, which key retries use, and whether the protocol includes replay-preventing timestamps or IDs.

Do not assume every webhook carries a signed timestamp. If the protocol does not guarantee message freshness that way, event ID deduplication and state-transition checks remain vital, though they must not be mischaracterized as cryptographic proof of recency.

When an old key is suspected compromised, continuing to accept signatures under it continues accepting forgery exposure. You may need to reject, quarantine results, and reconcile through trusted APIs instead of extending a normal grace period.

## 11. Conditions for revoking the old credential

### 11.1. Rely on convergence, not just the clock

A transition window must account for config distribution time, cache refreshes, client swaps, in-flight requests, delayed workers, and provider-side state propagation.

A conservative planning model can be used:

```text
Expected wait time
    = consumer convergence bound
    + old-task drain bound
    + state propagation and observation margin
```

This is a planning model, not sufficient proof to revoke. Bounds must be defined and measurable. If consumers can serve stale caches indefinitely during refresh failures, the convergence bound is no longer finite, and waiting a few extra minutes solves nothing.

Systems selecting new routes at dispatch time need not keep K1 alive for queued jobs. Systems pinning credential versions inside jobs must drain or safely transition those dependencies before closing the rotation.

### 11.2. Pre-revocation evidence checklist

- K2 has been verified with the right account, region, scope, and required operations.
- Intended consumer groups confirm the new generation or are cleanly stopped.
- New-instance, autoscale, restart, and DR paths no longer point to K1.
- No permitted work requires K1 beyond the designed deadline.
- Canary results and error metrics are not masked by fallbacks to K1.
- Callbacks and status-check sources match the proper verification config.
- Post-revocation remediation plans do not depend on bringing K1 back.

Provider “last used” logs may lag or cover only certain operations. Observing zero K1 activity for a few minutes is a signal, not proof that an infrequently run job has updated.

### 11.3. Revoking at the provider and verifying rejection

If the provider supports deactivation prior to deletion, use that phase according to a verified plan. AWS IAM documentation describes creating a second key, migrating applications, deactivating the old key, and deleting it only after verification. See [AWS: Update access keys](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_access-keys-update.html).

After revocation, confirm the old credential ID shows the expected state at the provider and run a safe negative test where the provider contract permits. Never send a real recovery message just to prove an old key fails.

Negative tests must distinguish authentication failure from network, endpoint, or unrelated permission errors. A request timeout using K1 does not prove K1 was revoked. Simultaneously verify K2 still executes required operations to catch accidental revocation of the wrong account or credential.

## 12. Rollback and incident handling

### 12.1. Configuration rollback differs from credential restoration

Before K1 is revoked and while K1 remains safe, consumers can switch back to the old route per policy. Perform this by publishing a new configuration generation pointing to the permitted version rather than decrementing generations and breaking anti-downgrade guards.

Once K1 is deleted or deemed compromised, rolling back an application image does not make K1 valid again. Roll forward to a permitted credential or configuration. Reverting a secret-store label to a previous version also does not automatically alter provider state.

| Situation | Appropriate handling |
|---|---|
| Candidate unpromoted and tests fail | Keep active route, remediate candidate, and investigate |
| K2 fails while K1 is still valid and safe | Promote a new configuration back to route K1 per plan |
| K1 already revoked | Fix K2 or issue a new credential; do not rely on image rollback |
| K1 suspected compromised | Revoke and remove K1 from selection; manage controlled disruption |
| Secret store fails while current cache is still allowed | Apply bounded cache policy as designed |
| Cannot determine if credential is still allowed | Halt operations needing it or switch to an approved path |

### 12.2. Emergency flow upon credential exposure

First identify the affected credential and permission scope, then stop unauthorized use via appropriate revocation mechanisms. Simultaneously inspect exposure vectors such as logs, CI artifacts, support bundles, manifests, or operator hosts.

Issuing K2 is insufficient if the same leak vector immediately exposes K2. Fix access controls, secret outputs, and potentially affected sessions or admin credentials.

If the provider credential allows sending messages on the system's behalf, assess whether spoofed emails or SMS messages may have been sent. If the provider also holds challenges or verification outcomes an attacker could alter, incident scope goes beyond spam. Do not blindly assume every account needs resetting, yet do not confine investigation to delivery uptime either.

### 12.3. Degrading availability while preserving verification conditions

When a channel is unavailable, pause new challenge issuance, hold queues within deadlines, or switch to another user-enrolled, policy-approved channel.

Never send codes to an unverified, freshly submitted email or phone number just because the primary channel failed. Never bypass MFA or identity verification to maintain recovery completion rates. Give users appropriate guidance without disclosing whether an account exists.

## 13. Automating rotation with a secret manager

A secret management platform can orchestrate version creation, target updates, testing, and promotion. For instance, AWS Secrets Manager models rotation lifecycles across `createSecret`, `setSecret`, `testSecret`, and `finishSecret`; when using provider-issued API keys, provider-calling logic must match the secret type. See [Lambda rotation functions](https://docs.aws.amazon.com/secretsmanager/latest/userguide/rotate-secrets_lambda-functions.html).

Never use a script that just generates random bytes as a universal rotation function for every provider. Credential issuers may need dedicated APIs, admin-scoped accounts, and specific revocation workflows. A database password template does not implement an email API key's lifecycle.

Every automation step must be retry-safe. Before promoting, verify the candidate maps to the right resource and passed testing. Before revoking, verify the exact old credential ID and current run state; a stale run must never delete a credential actively used by a newer run.

If labels like current, pending, and previous are used, the application must recognize them as secret-store version selectors. A `previous` label does not prove the provider-side credential is active, safe, or permitted as a fallback.

Locking or compare-and-set on rotation state prevents concurrent runs from mutating the same credential. Across multiple environments or tenants, scope locks to the exact resource; do not lump all rotations under overly broad privileges just to simplify deployment.

## 14. Observability and completion criteria

### 14.1. Observing by version, not secret values

Useful signals include consumer-reported generation, display-permitted credential IDs, provider auth outcomes, permission errors, quota errors, dispatch latency, pending job age, callback outcomes, and canary delivery.

Never log Authorization headers, API keys, SMTP passwords, request bodies containing OTPs, or reset URLs. Credential IDs and secret references also require appropriate access policies; log only metadata needed for operations.

Never use secret values or secret substrings as metric labels. Non-secret system-generated version identifiers are far clearer than truncating secret strings for recognition.

### 14.2. Distinguishing failure classes

Elevated authentication failures after promotion may stem from unloaded credentials, wrong accounts, or K2 not yet taking effect. Permission errors may mean missing scopes. Rate limits, exhausted budgets, unapproved senders, and delivery delays are other causes.

Interpret HTTP status codes against the provider contract rather than applying a blanket rule like “every 403 means bad key”. Tracking by route and generation pinpoints issues, but must never justify infinitely retrying across multiple keys.

### 14.3. Rotation closure gate

A run can be marked complete once K2 operates within required scope, consumers and restart paths have converged, K1 is revoked at the provider, K1 calls are rejected per appropriate negative checks, and rollback/DR state cannot reintroduce K1.

Operational records should capture status, timestamps, human or service actor, credential IDs, generations, and verification evidence. Reports need not contain secrets to be auditable.

## 15. Testing before production adoption

The scenarios below are test criteria for a rotation implementation. They do not imply those mechanisms already exist solely from the illustrative code in this lesson.

| Scenario | Result to prove |
|---|---|
| Candidate has wrong scope | Not promoted merely because secret read succeeded |
| Candidate valid key, wrong region or account | Binding check catches target mismatch |
| One replica fails to reload | Convergence gate detects it before closing run |
| Worker scales from 0 after revoke | Starts with permitted version, not K1 from stale manifest |
| SDK retains old client | Replaced or restarted within defined deadline |
| Request in flight during promotion | Never marked successful if actually interrupted |
| Retry job queued before rotation | Carries no raw credential and respects deadline |
| Timeout after provider accepts request | Reconciled or idempotent, no blind duplicate sending |
| Secret store temporarily unreachable | Cache and halt behavior match bounded policy |
| Callback uses transition-time key | Validator accepts or quarantines per policy, never disables signatures |
| Old credential revoked | Negative test fails for the exact expected reason |
| Application rollback after revoke | Does not restore selection of K1 |
| Two overlapping rotation runs | Neither revokes a credential actively used by the other |
| Standby environment restore | Restored config respects banned versions and allowed generations |
| Credential marked compromised | No unconditional fallback or grace period to that credential |

End-to-end tests must observe both outbound and inbound flows when callbacks exist. One successful API call with K2 proves only one link in the chain.

In test environments mocking providers, simulate dual-key validity, revoked keys, ambiguous delivery outcomes, delayed callbacks, and permission checks. Follow with bounded canaries against real providers to verify contract behavior mocks cannot prove.

## 16. End-to-end example: rotating a recovery email credential

Suppose notification workers use K1 via route generation 42. The provider allows creating K2 without revoking K1. The system selects routes at dispatch time, and jobs contain no API keys.

1. Inventory APIs, workers, retry workers, and DR environments using route 42. Determine whether the credential is outbound-only or also involved in callbacks.
2. Create K2 with the required sending scope in the right provider account. Save its value in a new secret version via a secure channel and record run metadata.
3. Create candidate route generation 43 with matching account, endpoint, region, and sender. Use synthetic accounts to verify request acceptance and required end-to-end outcomes.
4. Assign a subset of workers to route 43. Monitor errors and ensure this group does not fall back to K1 and mask K2 failures.
5. Promote route 43 for new dispatches. Requests that already selected route 42 finish or drain within plan bounds.
6. Confirm all consumer groups have converged. Boot a fresh instance and inspect DR, autoscale, retry, and rollback configurations.
7. Revoke K1 at the provider. Verify K1 is rejected by appropriate negative tests while K2 continues sending via controlled canaries.
8. Remove routes using K1 from allowed selections. Retain required audit metadata, purge temporary secret copies per policy, and close the run after state readbacks pass.

Already-issued recovery links remain bound by their own lifetimes, purposes, and usage states. Rotating sending credentials never extends links, consumes links on users' behalf, or alters account MFA requirements.

If at step 4 K2 fails to send due to missing scopes, halt promotion and remediate the candidate. If at step 7 a rarely run worker turns up still using K1, that is a convergence gap to fix via permitted configuration; never restore a compromised key just to turn a dashboard green.

## 17. Questions every runbook must answer

- Who is the authority for issuing and revoking credentials, and which component holds those admin privileges?
- Does the provider support overlap; what are the key limits and the side effects of promotion?
- Which account, tenant, region, endpoint, sender, and scope must travel with the credential?
- When do consumers load secrets; what mechanism refreshes caches, clients, and processes?
- Where might rarely run workers, autoscale events, restarts, and DR pull old configurations?
- Do queued jobs pin credentials; how are ambiguous send outcomes reconciled?
- Which secret do callbacks use, and does validator switchover timing match the provider?
- What evidence authorizes revocation, and what evidence proves the old credential is rejected?
- Which rollback paths remain genuinely valid before and after revocation?
- If a credential is exposed, how is it rapidly revoked while preserving account verification requirements?

Provider credential rotation is complete only when both access at the provider and active configuration across the system have moved to a verified state. Storing a new secret is one step; governing consumers, retries, callbacks, revocation, and restartability is what makes the process a reliable part of account recovery.
