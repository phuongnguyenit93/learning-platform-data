# Service Account Rotation

## 1. Rotation Replaces Credentials, Not Automatically Identity

A service account is an identity used by software to access resources. This identity may persist across many application versions, while the proof used to authenticate it must be replaced on an appropriate lifecycle.

**Service account rotation** in operations typically refers to replacing a service account's credential, migrating workloads to the new credential, and eliminating usability of the old credential. A credential may be a password, client secret, API key, private key paired with a certificate, or another authentication key.

For example, the Java service `invoice-worker` uses a secret to authenticate before obtaining an API access token. Successful rotation is not merely creating a new secret. Instances must actually use the new secret, the old secret must be disabled at the authenticator, and tokens already issued using the old secret must be handled according to the system's mechanics.

Normally, the principal, business purpose, and account permissions remain stable during rotation. Creating another service account and migrating permissions to it is **identity migration**. This is sometimes necessary, yet carries extra impact on role bindings, trust, auditing, and principal references; it should not be treated as identical to replacing a credential.

## 2. Distinguishing Rotation, Refresh, Expiration, and Revocation

| Concept | What happens | What is not automatically guaranteed |
|---|---|---|
| Rotation | Replaces the active credential with a new one | That the old credential is revoked or all consumers have finished switching |
| Refresh or short-lived re-issuance | Obtains a new token or short-lived credential to continue operating | That the underlying credential used to mint it was rotated |
| Expiration | Credential reaches the end of its validity period | That a leaked credential loses effectiveness before expiration |
| Revocation | An authorized party disables a credential or its usability | That all derived tokens and open sessions immediately terminate |
| Permission review | Evaluates and adjusts a principal's permissions | That credentials were rotated or old credential copies deleted |

If an application obtains a new access token whenever the old token nears expiration while using the exact same client secret for years, that is not rotation of the client secret. Conversely, rotating a secret does not automatically reduce excessive permissions of the service account.

A complete rotation must answer three questions:

1. Is the new credential accepted by the authenticator and actively used by the workloads?
2. Is the old credential still accepted anywhere by the authenticator?
3. What access capability remains for tokens, certificates, or sessions that existed prior to revocation?

## 3. Why Rotate?

Credentials can be copied into legacy configurations, support tools, backups, or environments no longer controlled as before. Rotation limits how long a given credential remains valid and provides an opportunity to re-verify how it is distributed, used, and revoked.

Rotation is also an incident response capability. If a team only knows how to create secrets without ever having executed cutover and revocation, when a secret leaks the operations team may have to choose between letting dangerous access continue or causing an abrupt application outage.

Rotation cadence should be based on credential type, sensitivity, automation capability, and practical requirements. There is no single schedule suited for all passwords, certificates, and tokens. A credential suspected of compromise must be handled as an incident rather than waiting for a scheduled rotation.

Rotation does not replace least privilege. A new credential with full admin rights still causes major damage if stolen. Nor does it eliminate risk if an attacker still controls the workload or secret-store read permissions: they can grab the new credential right after rotation.

## 4. Inventorying Before Rotation

The scope of inventory is every path using the credential, not just the visible production deployment.

| Component | What to know before rotation |
|---|---|
| Principal and environment | Which exact account, which environment, and which owner is accountable? |
| Authenticator | Which system validates the password, secret, key, or certificate? |
| Credential type | Does it have an expiration, and are multiple simultaneous credentials supported? |
| Consumers | Which replicas, batch jobs, pipelines, agents, and tools use the credential? |
| Distribution path | Which secret store, deployment config, volume, env var, or auto-issuance mechanism is used? |
| Config loading behavior | Does the app load at startup, on events, or periodically; is there caching? |
| Derived credentials | Is this secret used to obtain tokens, open sessions, or receive other credentials? |
| Revocation point | Where is it disabled, and how do propagation latency and caches affect it? |
| Automation | Could IaC, GitOps, deployment rollbacks, or restores reintroduce the old version? |

Month-end jobs, standby environments, and maintenance pipelines are easily overlooked because they do not generate steady traffic. You cannot conclude they have switched merely because no old-credential traffic appears during a brief observation window.

Each credential should have an ID or version to track without exposing the secret value. However, the version in a secret store and the credential ID at the authenticator may be two distinct identifiers. The rotation record must capture the mapping between them rather than assuming both systems share the same version number.

## 5. Choosing a Strategy Based on System Capabilities

### 5.1. Allowing two credentials active during transition

If the authenticator supports multiple credentials for the same principal, you can create the new credential before disabling the old one. An overlap window where both are accepted enables gradual rollout and verification without forcing every instance to switch simultaneously.

```mermaid
flowchart LR
    A[Credential A in use] --> B[Create B and distribute under control]
    B --> C[Consumers switch to B]
    C --> D[Confirm no remaining dependency on A]
    D --> E[Disable A at authenticator]
    E --> F[Verify and clean up copies of A]
```

The overlap window must have a deadline and an owner. If you create B and keep A forever, the number of valid credentials grows and the goal of rotation is missed.

Two credentials for the same principal typically share the same permission set of that principal, unless the platform has separate constraint mechanisms. Do not grant broader permissions to B just to bypass errors during cutover.

### 5.2. Only one active credential supported

Some systems immediately invalidate the old password for subsequent authentications upon password change. In that case, updating the authenticator and updating consumers must be coordinated, possibly requiring a maintenance window or a platform-supported transition mechanism.

Simply rolling out application pods does not automatically provide zero-downtime rotation. Instances still holding A may fail once the password switches to B; instances loading B before the authenticator accepts B may also fail.

If an alternate principal must be used to gain an overlap window, manage it as an identity migration: check required equivalent permissions, audit mapping, consumers, and retirement of the old principal.

### 5.3. Automatically issued short-lived credentials

With short-lived tokens or credentials, applications typically need a credential provider capable of renewing before the current credential expires. Rotation responsibility is shared between the platform and the application per the deployment model.

Operators still need to know who manages bootstrap credentials, trust, and credential-issuance permissions. Automatic token renewal does not prove an underlying long-lived secret was rotated, nor does it prove a workload lost its path to obtain credentials after revocation.

## 6. Controlled Rotation Workflow

### Step 1: Define entry and completion criteria

Specify the principal, environment, credential A, consumer scope, accountable party, cutover strategy, and deadline for disabling A. Define rollback/stop conditions beforehand upon error, and distinguish routine rotation from suspected-compromise rotation.

Completion criteria should require that B works, A is no longer accepted within the defined scope, consumers have switched, and the impact of old tokens or sessions has been addressed. "Secret store has a new version" is insufficient.

### Step 2: Create credential B at the authoritative party

The new credential must be issued or registered through the mechanism the target system actually authenticates against. Generating a random string and writing it to a secret store does not make the authenticator accept that string.

Only components with appropriate credential-management permissions should create, activate, or revoke B. Permission to rotate credentials of a sensitive service account may allow the holder to act under that service identity; hence it is an administrative privilege requiring protection and auditing.

Do not alter the principal, roles, and unrelated configuration in the same change just to perform rotation. A clean change scope helps pinpoint root cause if the application fails.

### Step 3: Distribute B without exposing its value

Store B via the chosen secret mechanism and grant read access only to legitimate consumers. Use IDs or versions for deployment, tracking, and reconciliation. Never place B's value into logs, tickets, screenshots, or arguments that could be inadvertently recorded.

Updating a secret alias like `current` does not guarantee all applications have loaded the new version. Verify actual delivery mechanisms: updated files may not be re-read by running processes, environment variables generally do not change inside running processes, and SDK caches have their own lifecycles.

### Step 4: Migrate a representative consumer group to B

Test on one instance or an appropriate execution per the rollout plan. Verify obtaining tokens or opening new connections, then verify business operations with the minimum required permissions.

Verification must prove B is actually being used. If an SDK silently falls back to A, a successful request does not prove cutover succeeded. Prefer evidence from credential IDs, authenticator audits, or a test path isolated from the old credential.

Distinguish authentication errors, authorization errors, and network errors. Never expand the service account's permissions to work around an undiagnosed error.

### Step 5: Migrate all remaining consumers and handle caches

Extend rollout to remaining replicas, regions, scheduled jobs, and standby environments in scope. Check both startup configuration and deployment templates that could be rolled back.

For connection pools, determine whether credential updates apply only to new connections or also existing ones. An already-authenticated database connection may persist after a password change depending on the system. Testing a query on an existing connection does not prove the application can open a new connection using B.

If pools or sessions must be recycled to verify, execute according to a plan suited to application load and fault tolerance. Do not flush all connections simultaneously just for observability convenience if that risks outage.

### Step 6: Disable A at the authenticator

After confirming legitimate consumers have migrated as planned, disable or revoke A at the authoritative system. Deleting version A from the secret store only removes one copy location; it does not disable copies exported elsewhere.

Verify post-change state and whether A remains accepted at any relevant endpoint. Account for propagation latency, caches, and other inventoried authentication paths. Do not wait for natural expiration if handling a compromised credential and the system supports early blocking.

### Step 7: Verify, clean up copies, and close

Confirm B continues operating and attempts using A are rejected with the expected authentication or policy error. Negative testing must stay within approved scope and cause no business impact.

Clean up copies of A in configurations, secret versions, and operational docs per retention policy. If A ever appeared in logs, artifacts, or repositories, handle those locations per corresponding procedures; revocation at the source remains the decisive step to stop copies from working.

Retain evidence using principal ID, credential ID, version, timestamps, deployment IDs, and verification results. There is no need to retain the old secret value in reports to prove it was replaced.

## 7. When the Old Credential Is Revoked, Do Old Tokens Lose Validity?

The answer depends on the authentication mechanism. Consider a client secret used to fetch an access token:

```text
Client secret A -> Token issuer -> Access token T -> Resource API
```

Revoking A may block new token requests using A. However, an already-issued token T may remain valid until expiration if the API only verifies signatures, expiration, and embedded constraints without checking related revocation state.

Therefore, distinguish two timestamps:

- The time when A can no longer authenticate or obtain new credentials.
- The time when all derived access from A is verifiably blocked or expired.

Do not assume these two times coincide. You may need to revoke sessions, use system-supported token invalidation mechanisms, or apply blocks at the target resource. Actual token lifetime, allowed clock skew, caches, and policy propagation delay can all affect verification.

For certificates, rotation may include issuing a new certificate with a new private key as required. Distinguish rotating a workload's credential from rotating the signing key of a certificate authority or a shared identity provider. Rotating a shared signing key has a much broader blast radius and should not be done casually to address one service account.

Having a certificate revocation mechanism also does not prove every receiver enforces revocation checks. You must verify how the target system accepts identities, including existing mTLS connections.

## 8. Rotation Example for a Multi-Instance Java Application

Suppose `invoice-worker-prod` has three always-on instances, one month-end batch job, and one DR configuration. The authenticator supports two active client secrets simultaneously. The application uses the secret to acquire tokens for the invoice API.

A plan can be represented as follows. This is an illustrative operational model, not a provider schema or API:

```yaml
principal: invoice-worker-prod
old_credential_id: credential-A
new_credential_id: credential-B
consumers:
  - runtime-instances
  - month-end-job
  - disaster-recovery-deployment
completion:
  new_credential_verified: required
  consumers_migrated: required
  old_credential_disabled_at_issuer: required
  derived_access_handled: required
```

The operations team creates B, stores it in the secret store, and switches one instance to test. Audits at the token issuer confirm requests use B. The team then deploys to the remaining two instances, updates the batch job template, and updates the DR config.

Observing three healthy always-on instances is not enough. The team must check the batch job's credential path and the configuration used when DR starts. Controlled verification can be run without needing to execute full month-end business logic just to validate a secret.

Once all consumers have switched, the team disables A. B continues obtaining tokens successfully; new requests with A are denied. Old access tokens are evaluated separately per the system's token policy and revocation mechanisms.

The rotation record logs IDs A and B, corresponding distribution versions, migrated consumers, A's disable timestamp, and verification outcomes. The record contains neither secret value.

### Avoiding holding a credential snapshot in the application

Applications using self-refreshing credentials must distinguish the provider from a point-in-time credential value:

```text
Design error when credentials expire:
    at startup: token = provider.getToken()
    all subsequent requests: always reuse initial token variable

Better design:
    configure client to use a refresh-capable credential provider
    provider returns a valid credential per its mechanism
    monitor refresh errors and expiration rather than logging token values
```

This is pseudocode about responsibilities, not an instruction to call the token issuer on every request. An SDK or provider can safely cache and refresh. Understand the actual client contract to avoid implementing refresh in a way that causes request storms or inconsistent concurrent credential updates across threads.

## 9. Rollback and Compromise-Driven Rotation

### Routine rotation with no signs of compromise

During transition, if B fails and A remains permitted per plan, you may pause rollout or revert to the prior configuration within defined bounds. Clearly record status, migrated consumers, and resolution deadlines to avoid leaving both credentials active indefinitely.

Once A is revoked, an old deployment containing A is no longer a viable rollback target. Rollback configuration must be updated to use a valid credential or issue a replacement credential per process. Application version rollback and credential recovery are separate concerns.

### Credential suspected of compromise

Do not keep A active just for zero-downtime transition if doing so permits continued dangerous access. Prioritize containment per risk level: block A, address remaining tokens or sessions, and restore service with credentials distributed through a trusted environment.

If an attacker still holds secret-store read access or workload modification rights, simply swapping A for B may immediately expose B. Address the intrusion vector and related permissions rather than treating rotation as the entire incident response.

Never re-enable a credential confirmed as compromised in order to roll back. If recovery is needed, issue a different credential and inspect consumers, deployment environments, and credential-issuance permissions.

## 10. Automating Rotation Requires State Coordination

An automated rotation job should track which stage it is in: B created, distributed, consumers confirmed, A disabled, or verification complete. If the job aborts mid-way, a rerun must determine actual state before continuing.

In particular, prevent two rotation jobs from operating on the same principal concurrently. For instance, job one migrates consumers from A to B while job two creates C and disables B thinking B is old. The result is consumers that just finished migrating immediately fail.

Locking or equivalent coordination mechanisms, run identifiers, bounded retries, and idempotent operations mitigate this risk. Permissions of the rotation system should also be scoped to the principals it manages, not granted full IAM admin by default.

Useful monitoring signals include authentication errors by credential ID where available, failed new-credential fetches, unmigrated consumers, expiring credentials, and old credentials still in use. Do not collect raw credential values for dashboards.

## 11. Mistakes That Commonly Leave Rotation Incomplete

| Mistake | Consequence | How to detect or fix |
|---|---|---|
| Creating B and closing the ticket | A remains a valid access path | Require evidence of disabling A at the authenticator |
| Only changing secret version in store | Consumers have not loaded B or auth source does not accept B | Reconcile both authenticator and each config-loading mechanism |
| Test succeeds while SDK falls back | False belief cutover worked while still relying on A | Verify credential ID or isolate the path using B |
| Only testing old connections in a pool | Unknown whether new connections can authenticate | Test a controlled new authentication or connection |
| Forgetting infrequent jobs and DR | Outages surface long after rotation | Inventory consumers and update configs for next run |
| Keeping A indefinitely for rollback | Valid credentials accumulate | Set overlap deadlines and clear revocation criteria |
| Assuming revoking secret kills all tokens | Derived access continues | Evaluate issued tokens, certificates, and sessions separately |
| Increasing permissions to make B work | Rotation becomes privilege creep | Classify errors and preserve defined permission scope |
| Running uncoordinated rotations | Active credential gets revoked by another job | Manage state and run ownership |

A rotation can be closed when the new credential operates stably, the old credential is disabled within scope, derived access has been addressed, and deployment configs no longer depend on the old version. Evidence must substantiate those conditions without exposing secrets. That is how credentials are managed across their full lifecycle, rather than merely adding yet another key to a service account.
