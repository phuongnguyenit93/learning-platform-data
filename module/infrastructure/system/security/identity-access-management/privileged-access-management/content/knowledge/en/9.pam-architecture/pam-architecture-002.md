# Credential broker in PAM architecture

## 1. What problem does a credential broker solve?

In Privileged Access Management (PAM), a **credential broker** is an intermediary component that receives a request to use a credential, verifies the requester's identity, evaluates policy, and provides or uses the credential within an authorized scope.

A credential can be a password, key, certificate, or token used to prove identity to a target system. Not every credential carries administrative privilege; sensitivity also depends on the actual permissions of the identity the credential represents.

This lesson focuses on brokers serving administrative accounts, service accounts, and sensitive infrastructure access. The goal is to reduce distribution of long-lived credentials, narrow privileges to actual need, manage lifecycles, and produce evidence correlatable with target activity.

For example, a reconciliation job needs to read payment data at runtime. If the job keeps a database administrative password in configuration, every deployment carries broad, long-lived privilege. With a broker, the job can prove its workload identity and receive a credential scoped solely to a defined read role. Whether ephemeral credentials can be issued depends on mechanisms supported by the target system and connector.

A broker helps answer four questions:

1. Who or which workload is making the request?
2. Which resource and role is requested?
3. Under what conditions is issuing or using the credential allowed?
4. How long are the credential, associated permissions, and evidence managed?

An endpoint that returns a secret after checking a shared API key can technically act as an intermediary, yet it does not create a PAM model with clear identity, least privilege, and reliable revocation.

## 2. Distinguishing the broker from related components

| Component | Primary responsibility | What cannot be assumed automatically |
|---|---|---|
| Identity provider or workload identity source | Provides identity proof and attributes under a trust model | A valid identity does not imply access to every secret |
| Vault or secrets store | Protects, versions, and controls access to secrets | Having a vault does not prove a secret was never copied |
| Credential broker | Ties identity, policy, and credential issuance or usage | Having a broker does not guarantee short-lived credentials or narrow privileges |
| Credential issuer or target system | Generates tokens, certificates, accounts, or credentials as supported | A broker lease does not automatically become a target-side expiration |
| Session proxy or gateway | Mediates the connection path and can keep credentials from users | A broker returning secrets does not record sessions or control session content |
| Rotation engine | Changes credentials and coordinates consumer updates | Rotation does not automatically terminate all authenticated sessions |
| Audit and monitoring system | Stores events, correlates activity, detects anomalies | Having issuance logs does not prove all actions taken on the target |

A single product may combine multiple roles within one platform. When designing, you still need to define responsibility boundaries: which component decides, which enforces, and which is the authoritative source of state.

A credential broker is also not a secret scanner. Finding credentials embedded in source code, legacy configs, or logs is complementary work to eliminate paths bypassing the broker.

## 3. Three credential delivery models

### 3.1. Returning a stored credential

The broker reads a managed credential from the vault and passes it to an authorized caller.

~~~text
Workload → Broker → Vault
Workload ← authorized credential ← Broker
Workload → Target system
~~~

This model can suit legacy applications that do not yet support federated identities or dynamic credentials. It centralizes the distribution point and generates retrieval logs, yet the credential still enters the workload's execution space.

Design considerations:

- Which identity is allowed to read which credential.
- Whether the target account's permissions match actual need.
- Whether the credential is shared among multiple workloads.
- Whether credential changes can update all consumers.
- Which copies remain in memory, files, backups, or deployment systems.

One credential issuance does not equal one usage. With shared credentials, target logs often need additional correlation data to attribute actions to individual workloads.

### 3.2. Issuing dynamic or ephemeral credentials

After authorizing the request, the broker coordinates with an issuer or target to create a credential with an appropriate scope and lifetime.

~~~text
Workload → Broker: identity proof + target_id + role_id
Broker → Issuer/target: issue credential for authorized role
Broker ← credential + lifecycle metadata
Workload ← credential + announced lifetime
Workload → Target: authenticate and perform work
~~~

This can be a temporary token, a short-lived certificate, or a database account created for a lease. Mechanisms are not equivalent: some have expiration checked directly by the target, while others require the broker to run a revocation task.

Determine:

- Whether expiration lives inside the credential or only in a lease table.
- Who enforces expiration.
- How early revocation can be performed.
- Which target object permissions are mapped to.
- How already-opened sessions or connections are handled.

### 3.3. Using the credential on the requester's behalf

The broker or an associated gateway uses the credential to establish a connection, while the user or workload interacts through the intermediary path.

An advantage can be not revealing the secret to the requester in that flow. In return, the intermediary sits in the data path and must be designed for performance, availability, session protection, and monitoring.

Recording commands, queries, or session video depends on the protocol and gateway capabilities. Do not infer recording capabilities merely from the name credential broker.

| Model | Does credential reach requester? | Control focus |
|---|---|---|
| Return stored secret | Yes | Distribution, copy protection, rotation, and target permissions |
| Issue dynamic credential | Usually yes, depending on design | Per-issuance identification, scope, expiration, and revocation |
| Connection intermediary | Can be held at gateway | Access path, sessions, availability, and action evidence |

Models can be combined. For example, a broker issues a dynamic credential to a gateway, and the gateway uses that credential to open a session without handing the secret to the administrator.

## 4. Reference architecture and trust boundaries

~~~mermaid
flowchart LR
    W["User or workload"] -->|Identity proof and request| B["Credential broker"]
    I["Trusted identity source"] -.->|Identity verification info| B
    P["Policy and resource inventory"] -->|Role, scope, conditions| B
    B -->|Read authorized credential| V["Vault"]
    B -->|Issue or revoke request| T["Issuer or target system"]
    B -->|Credential or session reference| W
    W -->|Authorized access| T
    B -->|Decision and lifecycle events| A["Audit and monitoring"]
    T -->|Authentication and activity events| A
~~~

The diagram is a logical model and does not require each block to be a separate server. The broker can verify proofs using locally managed keys and trust data; not every issuance requires a live call to the identity provider.

Identify at least the following boundaries:

1. Between client and broker: clients may be spoofed or send out-of-scope requests.
2. Between broker and vault/issuer: the broker can reach credentials or create privileges on targets.
3. Between development and production environments: identities in one environment must not automatically translate to privileges in another.
4. Between broker administration and broker usage: someone who modifies policies can affect the set of issued credentials.
5. Between audit data and operators: evidence should not be easily modifiable by the monitored principals themselves.

The broker is a point of concentrated power. If a connector uses a broad administrative account to create credentials for many systems, compromising that connector can impact far beyond a single workload. Segmenting by sensitivity, environment, and resource group helps limit blast radius.

## 5. Inventory preparation before onboarding workloads to a broker

You cannot build narrow policies without knowing the subjects and actual permissions.

| Required data | Purpose |
|---|---|
| Workload or user identifier | Identify the principal requesting credentials |
| Owner and accountable unit | Approve need, handle incidents and changes |
| Target ID and environment | Prevent mapping to the wrong resource |
| Target account, roles, and permissions | Verify effective least privilege |
| Credential type and target capabilities | Choose stored secret return, ephemeral issuance, or gateway mediation |
| Consumers and connection lifecycle | Design refresh, rotation, and revocation |
| Access paths outside the broker | Identify controls that could be bypassed |
| Evidence requirements | Select events to retain and correlation method |

A display name like "payment-db" may be insufficient if it exists across multiple environments. Use identifiers with a clear authoritative source and verified mappings.

A workload might call the broker properly yet keep an old credential in a fallback configuration. If the fallback path continues working uncontrolled, the broker's protection covers only part of the access path.

## 6. Requester authentication and the bootstrap problem

### 6.1. What does a workload use to prove its identity?

If an application must hold a long-lived secret authorized to read all other secrets just to call the broker, the risk is merely relocated.

Depending on infrastructure, identity proof may rely on:

- Workload identity provided by the application runtime platform.
- Federated tokens from a trusted issuer.
- Lifecycle-managed client certificates in an mTLS model.
- A local agent representing the workload under a designed binding mechanism.
- A scoped, lifecycle-managed bootstrap credential when no better option exists.

No mechanism is inherently secure by name alone. Understand who can obtain the proof, to whom it is presented, and whether another party can replay it.

### 6.2. Complete proof verification

For signed tokens, the broker must verify elements appropriate to the token type and trust model: signature, issuer, audience, validity window, and attributes used to map the subject.

Do not accept a token string merely because a workload name field can be parsed. Do not use a key store URL arbitrarily specified by the client as the trust source to verify that same client.

For mTLS, verify the certificate chain and bind the identity inside the certificate to an authorized workload. Successfully completing a TLS handshake alone does not prove the client is the intended workload.

Attributes such as IP address, namespace, or environment labels can support decisions, but you must know their source and susceptibility to spoofing. A self-reported client field does not carry the same value as a verified attribute.

### 6.3. User identities and workload identities carry different responsibilities

For administrators, policy may require strong authentication, approvals, business justification, and change-request linkage.

For non-interactive workloads, controls typically rely on machine identity, deployment environment, application role, and runtime conditions. Do not replace that accountability with a shared account named after an operations team.

If a user delegates a task to a workload, preserve both the initiating principal and the executing principal. Recording only the service name loses context needed during investigations.

## 7. Credential issuance policy and least privilege

Authentication answers "who is this?"; authorization answers "what is this principal allowed to do?" Both steps must be performed separately.

An explicit policy should describe:

~~~text
Verified principal
  → permitted environment and conditions
  → managed target_id
  → managed role_id
  → credential issuance method
  → time bounds
  → approval conditions or additional controls
  → required audit events.
~~~

### 7.1. Do not let clients dictate target permissions

A client may request a role ID, but the broker must map that role ID to a managed definition. Do not accept a user-creation command string or an arbitrary policy from the client and execute it with connector privileges.

Control target addresses as well. If clients can supply arbitrary endpoints, the broker can be abused to connect to out-of-scope services or leak credentials to an attacker-controlled destination.

### 7.2. Narrow permissions must exist on the target system

A "read-only" label in the broker is insufficient if the target account still has administrative rights.

For example, a reconciliation role might be permitted to read designated tables or views. Check inherited permissions, group memberships, object ownership, and ability to invoke functions leading to broader actions.

The broker should issue against organization-managed roles; verifying effective permissions at the target is an indispensable part of PAM implementation.

### 7.3. JIT and JEA must be backed by enforcement mechanisms

**Just-in-Time (JIT)** bounds when and for how long privileges or credentials are provided on demand. Simply handing out a password for a permanently administrative account does not prove the underlying privilege has become JIT.

**Just Enough Administration (JEA)** narrows the capability to perform administrative actions. A short-lived yet fully privileged credential can still cause severe damage within a short window.

A broker can support JIT/JEA when combined with target roles, time-bound grants, or task-restricting gateways. Specify which layer enforces each constraint.

## 8. Policy and credential issuance request examples

The structures below are illustrative pseudocode, not syntax for a specific product. Identifiers, lifetimes, and resources are hypothetical scenario data.

~~~yaml
policy_id: reconciliation-read-prod
subject:
  trusted_issuer: platform-identity
  workload_id: settlement-reconciler
  environment: production
target:
  target_id: payment-ledger-prod
  role_id: ledger-reconciliation-reader
issuance:
  mode: dynamic
  requested_ttl_upper_bound: 10m
  absolute_lifetime_upper_bound: 30m
conditions:
  deployment_identity_must_match: true
  role_mapping_must_be_current: true
audit:
  record_decision: true
  record_credential_lifecycle: true
~~~

The 10-minute and 30-minute limits are illustrative only. Actual lifetimes must be based on job duration, target revocation capability, connection behavior, and impact level.

Logical request:

~~~json
{
  "request_id": "req-reconcile-042",
  "target_id": "payment-ledger-prod",
  "role_id": "ledger-reconciliation-reader",
  "requested_ttl_seconds": 600,
  "purpose": "scheduled-reconciliation"
}
~~~

Identity proof is transmitted using the authentication mechanism designed for the API; do not place real credentials in examples, logs, or error messages.

The broker determines the issued lifetime from policy limits, identity proof, issuer capability, and current conditions. The value requested by the client is not a guarantee the broker must fulfill.

A response may include the credential along with metadata such as lease ID, expiration timestamp, and renewal instructions. Metadata only helps the client manage lifecycle; actual credential validity still depends on target mechanisms.

## 9. Processing flow for an issuance

A reference sequence:

1. Client establishes a secure channel and verifies the broker.
2. Broker verifies identity proof against configured trust sources.
3. Broker normalizes the request and resolves target/role from the managed catalog.
4. Broker evaluates permissions, conditions, lifetimes, and approvals if applicable.
5. Broker reads the credential or requests the issuer to create one.
6. Broker persists lifecycle state sufficient to manage the issuance.
7. Broker logs the decision event and outcome without recording the secret value.
8. Broker returns the result over the protected channel.
9. Client uses the credential to connect to the right target.
10. Relevant components track renewal, expiration, revocation, and target activity.

Pseudocode:

~~~text
issue(request, identity_proof):
    identity = verify_against_configured_trust(identity_proof)
    target, role = resolve_managed_target_and_role(request)
    decision = authorize(identity, target, role, current_conditions)

    if decision is not PERMIT:
        record_denied_request_without_secrets()
        return DENIED

    issuance_plan = constrain_by_policy_and_target_capabilities(decision)
    result = obtain_or_create_credential(issuance_plan)

    if result is ambiguous:
        record_pending_reconciliation()
        return RETRY_WITH_TRACKING_REFERENCE

    persist_lifecycle_and_audit_metadata(result)
    return confidential_response(result)
~~~

This pseudocode does not depict an atomic transaction across the broker, vault, and target. Specifically, failures can occur after an account has been created yet before the broker returns the result.

### 9.1. A timeout does not prove no credential was issued

If the issuer created a credential and the connection dropped, client retries can create multiple orphaned accounts.

There should be idempotency/duplicate detection and reconciliation suited to issuer capabilities. The request ID must be bound to identity and request content; do not treat a client-supplied ID as authorization to read back someone else's result.

Not every system supports returning the same credential on retry. A design may need to revoke an undelivered issuance and issue a new one. What matters is not treating an indeterminate outcome as definitely not having happened.

### 9.2. When evidence cannot be stored

Policy must define how audit requirements condition issuance. It may require durable local persistence before proceeding, or deny new issuances when required evidence cannot be guaranteed.

If a credential was already created before the audit failure occurred, track and revoke or reconcile it. Simply returning an error to the client does not resolve the object already existing on the target.

## 10. Protecting credentials after issuance

When returning credentials to workloads is used, the workload becomes part of the secret protection boundary.

Practical principles:

- Minimize credential storage duration and locations.
- Do not log credentials in logs, traces, crash reports, or observable command-line arguments.
- Do not use credentials as metric labels or exportable cache keys.
- Restrict access permissions on files, sockets, or temporary storage if needed.
- Account for backups, memory dumps, and diagnostic tools.
- Send credentials only to intended targets and verify server identity.

Environment variables, mounted files, agents, and in-memory passing have different characteristics; no single option inherently eliminates risk. For example, files can be backed up inadvertently; environment variables can leak into diagnostic data; memory can be read if the process or host is compromised.

Clearing a reference in an application does not guarantee all secret copies have been physically erased, especially in managed-memory runtimes. Designs should rely on minimizing exposure, narrow permissions, short lifetimes, and revocability rather than an unverified memory-wiping promise.

## 11. Lease, TTL, renewal, and target-side validity

### 11.1. Separate the time boundaries

| Boundary | Meaning |
|---|---|
| Identity proof lifetime | Window during which proof is accepted to verify the requester |
| Credential lifetime | Window during which the credential is accepted by the target per its mechanism |
| Broker lease | Lifecycle record used by the broker to track or schedule handling |
| Grant or role assignment lifetime | Window during which permissions are assigned to the principal on the target |
| Session duration | Window during which an active session or connection continues |
| Cache lifetime | Window during which a cached copy is retained and used per policy |

These boundaries may relate, yet they are not automatically equal. A broker lease expiring does not prove a password is invalidated in the database.

A time-bound token verified by a target also does not necessarily terminate an already-established session at the moment the token expires. Verify the behavior of the protocol and target system.

### 11.2. Renewal must re-evaluate appropriate conditions

Renewal should not become a way to retain privileges indefinitely after one initial authentication.

The design must specify:

- When the client must obtain fresh identity proof.
- Whether policy and subject status are re-checked.
- Absolute maximum lifetime limits.
- Conditions for denying renewal.
- How the workload handles renewal failure.

Clients can prepare refresh ahead of expiry with jitter and stampede-reduction mechanisms. Do not extend an expired credential locally using a cached value.

### 11.3. Long-lived connections require dedicated handling

A connection pool may hold sessions longer than the credential issuance lifetime. When a credential changes, new connections may use the new version while old connections continue running.

Decide how to re-authenticate, recycle connections, and bound session age. If sessions must be terminated due to an incident, an enforcement mechanism must exist on the target or gateway.

## 12. Rotation and consumer synchronization

### 12.1. Rotation of stored secrets

A flow may include:

~~~text
Identify consumers
  → prepare change
  → change credential on target
  → update version in store
  → update or refresh consumers
  → verify new authentication
  → handle old credentials and configs.
~~~

The exact sequence depends on the target. Some systems support two concurrent credentials for transition; others have only one password and require a coordinated window. Do not assume a safe overlap window always exists.

The broker must know which source is authoritative and how to handle version skew among the vault, target, and consumers.

### 12.2. Dynamic credentials do not eliminate all rotation

Short-lived credentials can be replaced by issuing new ones instead of updating the same password. However, connector administrative credentials, signing keys, or underlying trust anchors still have their own lifecycles.

If the broker uses a long-lived administrative account to create temporary accounts, that account must still be inventoried, least-privileged, and protected.

### 12.3. Do not handle incidents via unassessed rollback

If a change fails due to coordination errors, recovery must follow actual state. If the old credential is suspected compromised, restoring it merely to restore service can re-open an intrusion path.

Recovery plans should specify replacement credentials, usage scope, and accountable owners. Evidence must show which credential the target and consumers use after remediation.

## 13. Revocation and incident response

When a workload is compromised, merely blocking it from requesting new credentials is usually insufficient.

| Layer to address | Example action | Limitation to verify |
|---|---|---|
| Source identity | Disable principal, certificate, or token issuance rights | Previously issued proofs may remain valid |
| Broker policy | Block new issuance and renewal | Already-returned credentials may remain usable |
| Target credential | Disable account, change secret, or revoke tokens where supported | Some mechanisms expire only at scheduled end |
| Grants and permissions | Remove temporary grants or role assignments | Indirect rights and copied assignments must be checked |
| Active sessions | Terminate related sessions or connections | Requires enforcement capability at target/gateway |
| Persistence trails | Check for new keys, new users, jobs, or modified policies | Revoking the initial credential does not undo changes made |

Token revocation capability depends on design. For credentials validated independently at the target without checking revocation state, marking them revoked in the broker may not immediately invalidate them.

Response procedures should indicate expected latency, confirmation evidence, and mitigations during the waiting window.

Correlatable events must include requester principal, issuance, target account, resource, timestamps, and related sessions. Without this mapping, responders may not know which objects to revoke.

## 14. Availability and failure behavior

The broker may sit on the workload startup and credential refresh path. Consequently, failure design directly affects services.

### 14.1. Dependencies must be visible

Beyond the broker, consider the vault, issuer, identity source, policy data, lease store, system time, name resolution, and network paths.

Multiple broker instances are insufficient if they all depend on a single component lacking recovery. Lease state must also be managed so revocation tasks are not lost if one instance stops.

### 14.2. Distinguish new issuance from continued usage

When the broker is unavailable:

- Workloads holding still-valid credentials can continue within target-permitted bounds.
- Workloads needing new credentials may fail to start or fail to open new connections.
- Broker-dependent revocation tasks may be delayed if no other enforcement component exists.
- A gateway on the session path may affect active connections as well.

Do not generalize that "if the broker is down, all access stops" or "nothing is affected." Outcomes depend on the delivery model and credential lifecycle.

### 14.3. Caching requires explicit bounds

If caching is used, state what data is cached, who can read it, its lifetime, and invalidation conditions.

Caching credentials increases places holding secrets. Caching policies can delay permission revocation. Caching verification keys carries trust-source and key-lifecycle requirements.

Do not use broker unavailability as a reason to automatically hand out fallback administrative credentials for every request. Emergency paths must be designed, scoped, and audited separately.

### 14.4. Unverifiable conditions must not default to pass

If the broker cannot verify identity or permissions for a new issuance, do not turn an unknown outcome into permit.

For running jobs, plan options based on risk and operational capability, such as halting new work intake, failing over in a controlled manner, or invoking a governed emergency procedure.

Options must be decided beforehand and tested in drills, rather than improvised via a standing bypass flag.

## 15. Protecting the broker itself and administrative permissions

Because the broker can access many sensitive systems, it must be protected as a privileged component.

Design points:

1. Separate permissions for editing policies, managing connectors, reading secrets, and operating infrastructure where appropriate.
2. Restrict connector credentials strictly to needed resources and actions.
3. Restrict outbound network paths to the vault, issuers, and managed targets.
4. Protect trust configuration, keys, and state data.
5. Control policy changes, recording versions and approvers.
6. Rate-limit, detect anomalous requests, and isolate overloaded workloads.
7. Govern the lifecycle of accounts used to administer the broker.

Changing an identity or role mapping can grant indirect privileges even if no one reads a secret. Therefore, auditing only credential-retrieval calls misses a critical class of administrative actions.

Permission to create temporary accounts on targets must also be treated as privileged. Do not label them "internal technical accounts" and exclude them from PAM scope.

## 16. Audit, monitoring, and audit evidence

### 16.1. Log events sufficient for correlation

An issuance event may contain:

~~~json
{
  "event_type": "credential_issued",
  "request_id": "req-reconcile-042",
  "subject_id": "settlement-reconciler",
  "target_id": "payment-ledger-prod",
  "role_id": "ledger-reconciliation-reader",
  "policy_version": "policy-v17",
  "issuance_id": "issue-081",
  "lease_id": "lease-081",
  "target_principal_id": "principal-081",
  "outcome": "success",
  "credential_expires_at": "2026-11-26T03:10:00Z"
}
~~~

This is hypothetical metadata. Actual events need an ingestion timestamp and model-appropriate fields. Do not include passwords, private keys, access tokens, or full authentication headers.

Do not use secret values as correlation keys. Use system-managed issuance IDs, versions, or references.

### 16.2. Evidence chains require multiple sources

~~~text
Verified identity
  → effective policy
  → issuance decision
  → created or retrieved credential/account
  → target authentication
  → target action or session
  → renewal, expiration, or revocation
  → final state confirmation.
~~~

Broker logs prove broker decisions and actions within its visibility. Target or gateway logs supply usage evidence. Both sources must be correlated by time and identifiers, with well-understood precision limits.

Do not call a credential broker a full session-monitoring tool if it only participates during secret issuance.

### 16.3. Operationally valuable metrics

| Metric | Question supported |
|---|---|
| Issuance success rate and latency by target type | Is the broker or a dependency causing bottlenecks? |
| Denied requests by reason | Is there misconfiguration, over-privilege, or anomalous behavior? |
| Overdue leases without confirmed revocation | Is target lifecycle diverging from the management ledger? |
| Dynamic accounts lacking a matching issuance record | Are there orphaned objects or out-of-band creation paths? |
| Latency from revocation to target effect | How fast is incident response? |
| Refresh and auth failures after rotation | Are consumers still using old credentials? |
| Policy or trust configuration changes | Were there changes expanding access? |

Limit sensitive data in metric labels and exported telemetry. A useful dashboard does not need to display credential values.

## 17. End-to-end scenario: payment reconciliation job

### 17.1. Current state

A reconciliation job runs in production, using an account shared with operational tooling that holds write permissions. The password is placed in deployment configuration; changing it affects multiple consumers.

Goals of the new design:

- Assign a dedicated identity to the reconciliation workload.
- Grant only necessary data read permissions.
- Reduce the window during which credentials can be used.
- Maintain mapping between runs, issuances, and target accounts.
- Establish a revocation plan if the workload is compromised.

### 17.2. Proposed design

In the hypothetical scenario, the database supports ephemeral account creation and role-based permissions. The broker uses a connector authorized to create accounts, assign only allowed roles, and manage the lifecycle of accounts within its managed scope.

The workload presents proof from the production identity source. The broker maps it to the reconciliation reader role and issues credentials within policy time limits.

The credential is held in the runtime environment per the chosen mechanism; it is not placed back into deployment configuration files. Longer runs must follow the designed renewal or re-issuance mechanism.

### 17.3. Items still requiring verification

- Does the reader role include write capability via inherited functions or objects?
- Can the connector create accounts outside the intended scope?
- By what mechanism do temporary accounts expire on the target?
- If the broker stops, who continues executing revocation tasks?
- How long do sessions stay alive in connection pools?
- Have access paths using the old shared account been addressed?
- Can a single run be mapped to query events on the target?

If the database does not support suitable dynamic issuance, you may choose to have the broker return a managed secret with coordinated rotation. In that case, clearly document the limitations: credentials may be longer-lived, and attribution and revocation follow a different model.

### 17.4. Incident progression

Suppose the reconciliation workload is discovered to be compromised after an issuance.

Responders must isolate the workload, halt new issuance/renewal, trace related issuances, disable credentials or principals on the target as supported, handle open sessions, and inspect actions already taken.

Merely disabling broker calling rights may leave issued credentials active. Merely changing a password may leave changes made by the attacker on the target intact.

Incident closure evidence must reflect the actual state of credentials, permissions, and sessions within scope, along with any unresolved limitations.

## 18. Common design mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| All workloads share one API key reading many secrets | Weak attribution, large blast radius | Dedicated identities and per-workload policies |
| Any parseable token is trusted | Can accept forged proofs or wrong audiences | Verify against configured trust settings |
| Client-supplied roles executed verbatim | Clients can escalate privileges | Map to pre-governed roles |
| Target account remains full admin | Short-lived credentials still carry huge impact | Reduce effective target permissions |
| Lease expiration assumed to mean disabled account | Divergence between ledger and reality | Reconcile and verify revocation |
| Credential change assumed to close all sessions | Old sessions continue operating | Design dedicated session management |
| Secret cache lacking clear TTL | Increases copies and extends exposure | Bound cache and handle invalidation |
| Retries after timeout always create new objects | Orphaned accounts, hard to inventory | Detect duplicate requests and reconcile |
| Returning fallback admin secrets when broker fails | Failure path becomes a control bypass | Scoped emergency procedures |
| Logging full request/response for easy debugging | Credentials exposed via operational observability | Filter data and log metadata |
| Dropping target logs because a broker exists | No visibility into post-auth actions | Correlate broker and target audits |
| Ignoring connector credentials | Forms unmanaged background privilege | Inventory and manage connector lifecycles |

## 19. Design exercise

A team has three workloads reading the same database. All three use a single secret in the vault, fetched through a broker using a shared API key. The broker sets a 15-minute lease, but the database has no corresponding expiration. Connection pools can hold connections for many hours.

Answer the following:

1. Which parts have improved compared to embedding passwords directly?
2. Which parts fail to achieve per-workload identity and least privilege?
3. After 15 minutes, what actually expires?
4. When one workload is compromised, which layers must be revoked?
5. What additional evidence is needed to know which workload ran a query?
6. Which designs can be chosen depending on whether the target supports dynamic credentials?

Analysis hints:

- The broker centralizes secret retrieval and can emit retrieval events, but a shared API key undermines subject attribution.
- If the shared account holds broad permissions, a role label in the broker has not reduced privileges in the database.
- The 15-minute lease is valid only per the implemented mechanism; it does not automatically rotate the password or close connections.
- Consider broker-calling identities, target secrets, permissions, sessions, and access paths bypassing the broker.
- Dedicated identities with issuance IDs aid correlation; target logs and shared-account behavior determine attribution limits.
- If dynamic issuance is unsupported, you can still separate accounts, narrow privileges, manage rotation, and evaluate a gateway option. Clearly document the limitations of that choice.

## 20. Key points to remember

A credential broker connects verified identities with credential issuance and usage policies. Its value lies in privilege scoping, lifecycle management, and evidence, not merely passing secrets through an endpoint.

A PAM architecture with a broker must clarify where credentials reside, who can use them, which component enforces expiration and revocation, and how target activity is correlated. Short-lived credentials, leases, temporary grants, and sessions are related objects, yet each must be managed by concrete mechanisms.

When evaluating a design, trace a request from initial identity through to the final state of accounts, credentials, grants, and sessions. Every step must have an accountable owner and evidence matching what the system actually observes.
