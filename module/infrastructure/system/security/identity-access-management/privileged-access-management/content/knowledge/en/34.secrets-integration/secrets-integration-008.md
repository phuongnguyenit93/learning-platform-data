# Vault-to-application boundary

## 1. What does the boundary between the vault and the application protect?

A vault manages secrets such as service passwords, API keys, or session-issued credentials. Putting credentials into a vault controls storage and issuance workflows, yet does not solve the whole credential usage problem. An application still needs to receive an access capability to connect to a target database, service, or infrastructure. The exact point where that capability transfers from the vault to the application runtime environment forms the **vault-to-application boundary**.

This boundary encompasses the identity requesting the secret, the authorization decision, transport channel, delivery mechanism, application-side memory or files holding the secret, usage lifecycle, and audit evidence. If a proxy connects on the application's behalf, the boundary also includes permission to call the proxy and the access the proxy exercises on the workload's behalf.

In PAM, the objective is limiting and tracing special privileges that service accounts or automation components can use. Accordingly, integration design must answer two distinct questions:

- Which workload may be issued which credential by the vault, and under what circumstances?
- What does that credential allow on the target system, for how long, and how can it be terminated?

A very narrow secret-read permission can still grant massive impact if that secret belongs to a system-wide admin account. Conversely, a tightly scoped credential can still leak if the delivery path is overly broad. Both sides of the boundary must be designed together.

### End-to-end example

Suppose the `invoice-reader` workload in production needs to read invoices to generate reports. The application only needs to read a defined dataset—it does not need to create users, alter database schemas, or grant permissions to other accounts.

An appropriate design binds this workload to a dedicated identity, permission to request a read-only data credential, and matching database permissions. Vault admin accounts, application deployment identities, and application runtime database accounts are distinct roles. Never replace all three with one shared credential.

## 2. Map of trust boundaries

```mermaid
flowchart LR
    I[Workload identity provider] -->|Identity evidence| A[Application invoice-reader]
    A -->|Authenticate and request credential| V[Vault and issuance policy]
    V -->|Credential or lease| A
    A -->|Connect with granted permissions| D[Target database]
    V -->|Issuance and revocation events| E[Audit system]
    A -->|Sanitized usage outcomes| E
    D -->|Auth and operation events| E
```

The diagram illustrates an option where the application receives credentials directly. Real mechanisms may use agents, mounted files, or proxies; in those cases, draw the intermediary component and where it holds credentials.

| Boundary | Decision to control | Limitations to understand clearly |
|---|---|---|
| Identity platform → workload | Is the workload genuinely the claimed principal? | An application name in a self-asserted parameter is insufficient proof of identity. |
| Workload → vault | Which exact credential type may the principal request? | Successful authentication does not mean permission to read all secrets. |
| Vault → secret consumer | Which component receives the value and where is it stored? | Encryption in transit does not protect values after decryption at the endpoint. |
| Workload → target system | Which operations does the credential permit? | Vault policies do not replace target database or API authorization. |
| Business flow → audit | Can issuance events link to usage sessions? | Logging full credential values creates another leak point. |

The boundary also crosses often-overlooked operational channels: deployment configs, diagnostic tools, backups, crash dumps, temp directories, and operator access rights. Trace the secret's actual path rather than evaluating only the vault endpoint.

## 3. Threat model and protection limits

Before choosing an integration approach, identify which actors can access each segment of the data flow. For `invoice-reader`, scenarios worth considering include:

| Scenario | Potential consequence | Mitigation direction |
|---|---|---|
| Another workload spoofs the app identity | Obtains credentials using `invoice-reader`'s rights | Validate identity evidence, environment, and accepted scope. |
| Deployer alters config to point to stronger secret | Application receives an over-privileged account | Bind policy by workload and resource, not merely trusting caller-sent paths. |
| Application suffers unauthorized code execution | Attacker uses access rights currently held by app | Minimize target permissions, shorten lifetimes, detect anomalous usage, isolate workload. |
| Agent shared across multiple applications | One application retrieves another application's secret | Isolate identities, access scopes, and return channels per workload. |
| Secret appears in logs or dumps | Observability readers obtain credentials | Minimize logged data, restrict dumps, control evidence read permissions. |
| Credential revoked while old connections survive | Access persists longer than intended | Test session termination and enforce connection closing or target invalidation. |

An important limitation: once an application is authorized to fetch and use a secret, malicious code controlling the process can use the granted capability. The vault cannot automatically distinguish legitimate calls from business logic versus calls from malware running under the same identity. Boundary protection must pair with runtime isolation, target-side authorization, and incident detection.

Similarly, revoking a vault access token typically prevents only future secret reads or vault operations. Already-issued credentials, captured copies, and open sessions on target systems must be addressed via dedicated mechanisms.

## 4. Workload identity and the bootstrap secret problem

An application must prove its identity before receiving secrets. If the approach embeds a long-lived vault password into source code or images, the system has merely relocated the secret without eliminating initial secret distribution.

Prefer a workload identity mechanism provided by a trusted platform when supported by the environment. Conceptually, the application presents time-bound evidence, the vault verifies the issuer and binding constraints, and grants access per a defined role. Exact configuration depends on the chosen authentication mechanism.

Attributes to verify include:

- Is the evidence issuer a trusted source?
- Is the evidence intended for this receiving service, if the protocol supports audience binding?
- Do subject, environment, and workload scope match the configured role?
- Is the evidence still valid, and are there controls against replay or cross-environment misuse?
- Are permissions to alter workload identities as tightly controlled as the privileges they grant?

A validly signed token can still be inappropriate if issued for a test environment, another application, or a different audience. Never check signatures alone while skipping context binding.

If a bootstrap secret is unavoidable, treat it as a privileged credential: distribute over controlled channels, restrict exchange permissions, enforce appropriate lifetimes, monitor usage, and maintain replacement workflows. Avoid letting a bootstrap secret read itself back, issue new identities, or modify policies.

Deployment pipeline identities must also be separated from runtime identities. A pipeline may be authorized to deploy an approved version; that does not implicitly authorize it to read every credential the application uses at runtime.

## 5. Authorization at the vault and target system

### 5.1. Permission to request credentials

Policies should restrict access to the exact resources and actions required. Do not grant policy administration, auth-method administration, or full secret-tree read access simply because an application needs one credential.

The example below is an **illustrative contract**, not configuration syntax for a specific vault product:

```yaml
workload: invoice-reader
environment: production
identity_role: invoice-reader-runtime
allowed_request:
  credential_profile: invoice-report-readonly
  target: invoice-reporting-database
  operation: issue
forbidden_capabilities:
  - administer-vault-policy
  - create-workload-identity
  - request-database-admin-credential
  - read-unrelated-application-secret
```

What must be ensured is that the vault derives the permitted `credential_profile` from the verified identity. Never let a request field such as `requested_role: administrator` serve as the basis for authorization.

If an intermediary broker exists, the broker must cross-check requests against the caller's identity and permitted resource set. A broker holding broad read permissions that accepts arbitrary caller-supplied paths can become a confused deputy retrieving secrets for unauthorized callers.

### 5.2. Permission to use credentials

At the target database, `invoice-reader`'s credential should only have read access to tables or views needed for reporting per design. Never use the database owner account as an application account for deployment convenience.

For dynamic credentials, target-side roles or provisioning templates must create exact least-privilege permissions. For static secrets stored in the vault, target account permissions still require independent review; storing a secret in a vault does not reduce that account's permissions on its own.

### 5.3. Separating operational privileges

Platform administrators may need capabilities to adjust configuration or troubleshoot incidents. If they can swap images, attach debuggers, or read process memory, they may access secrets without direct read permission in the vault. This is a privileged path that belongs in PAM: appropriate approvals, time limits, session monitoring, and evidence retention for sensitive admin operations.

For automated workloads, manual human approval need not precede every secret fetch. Organizations can approve provisioning policies and permission changes, allowing runtimes to obtain credentials within approved boundaries. Operator JIT and short-lived workload credentials serve related goals without replacing one another.

## 6. Choosing how to deliver secrets to the application

| Approach | Where credential appears | Controls required |
|---|---|---|
| Application calls directly | Inside application process | Authentication, secure connection verification, caching, refresh, and error handling handled by app. |
| Agent or sidecar | Inside agent and handoff to app | Agent identity, cross-workload isolation, internal channel access controls, and dual-side lifecycles. |
| Managed file | In file and memory when app reads | Read permissions, mount scope, atomic updates, old-version removal, avoiding unintended backups. |
| Environment variables | In process environment and spawned copies | Diagnostic exposure, child processes, version replacement mechanism, ability to pick up new values. |
| Proxy connecting on app's behalf | Inside proxy; app holds right to call proxy | Caller authentication, target authorization, preventing proxy bypass, auditing delegated actions. |

No approach eliminates all risk automatically. Sidecars reduce integration code inside apps yet introduce another privileged component. Files suit software lacking API integration, though the app must genuinely pick up changes. Proxies keep passwords outside the app process, yet a compromised workload can still abuse the proxy-calling permissions it holds.

### Transport and internal channels

Applications must verify the vault server's identity according to the chosen connection mechanism. Never disable certificate verification to work around configuration errors. Never forward credentials to another endpoint merely because unverified runtime config or untrusted responses request it.

The channel between an agent and application is also a boundary. When using local files or sockets, restrict who can read or invoke them. Running on the "same host" is not enough to conclude all processes on that host share the same trust boundary.

### Secrets in memory and auxiliary data

Keep secrets out of URLs, metric names, error messages, trace payloads, CLI arguments, or user responses. If a secret must remain in memory, keep scope and retention duration as small as designedly possible. Clearing a variable does not guarantee every copy created by runtimes, libraries, or dumps is gone.

For files, avoid partial overwrites causing applications to read half-written changes. Publish complete new versions and switch references atomically where the OS and deployment tooling allow. File permissions and deletion of old versions still require control.

## 7. Secret consumption contract

The contract between vault, integration components, and application must describe both success and failure. Agreeing only on a secret name or API path is insufficient.

For `invoice-reader`, the contract may define:

| Attribute | Meaning in contract |
|---|---|
| Principal | Verified production workload; test identities rejected. |
| Privilege scope | Report-reading credential, excluding admin or business-write rights. |
| Usage target | Database identified in trusted configuration. |
| Lifecycle | Distinguish durations of identity proof, vault token, lease, and target credential. |
| Refresh | Specify responsible party and how the app adopts new versions. |
| When secret unavailable | Block new connections or use still-valid version within defined limits. |
| When access denied | Never attempt a stronger account; emit sanitized operational event. |
| Revocation | Specify who revokes at vault and who terminates accounts or sessions at target. |
| Auditing | Include request ID, workload, access profile, outcome, and correlation to usage session. |

Do not assume these durations are identical. A valid vault auth token does not prove the database credential still works. Renewing a lease, if supported, also does not by itself prove a target account's password changed or an old session ended.

If an API returns a lease ID or version identifier, the application and audit system must align on usage. Do not treat all identifiers as safe to expose publicly; some operational identifiers can be sensitive or allow inferring internal structure.

## 8. Lifecycle: provisioning, usage, transition, and revocation

### 8.1. Provisioning and beginning usage

An integration flow may include:

1. Workload obtains identity evidence from trusted source.
2. Integration component authenticates to vault and requests the exact granted access profile.
3. Verify returned result contains complete data, right target, and required lifecycle metadata.
4. Create new connections or pool using the newly received credential.
5. Report ready-to-serve status only after required connection conditions pass.

There is no need to request a new vault credential before every SQL query if the chosen model uses a lease and a connection pool. Provisioning frequency must match isolation requirements, credential lifecycles, and operational capacity rather than mechanically inflating vault call volume.

### 8.2. Refreshing and switching versions

Obtaining a new secret does not mean the application is already using it. The application may retain old pools, old configs, or long-lived connections. Design must specify transition conditions and how old usage terminates.

The following pseudocode describes transition principles, not a specific vault or connection library API:

```text
on_refresh_due:
    candidate = request_authorized_credential()
    verify_candidate_metadata(candidate)
    replacement = build_connection_pool(candidate)

    if replacement_is_ready(replacement):
        previous = publish_new_pool_atomically(replacement)
        stop_new_borrows(previous)
        drain_with_bounded_deadline(previous)
        close_remaining_connections(previous)
        release_old_credential_when_supported()
    else:
        close_replacement_resources()
        apply_existing_credential_policy()

on_credential_invalid_or_revoked:
    stop_new_borrows(current_pool)
    close_connections_as_required_by_incident_policy()
    reject_work_that_requires_unavailable_access()
    emit_redacted_operational_event()
```

Overlap between two credentials should be used only when target mechanisms support it and policy permits. A system rotating a password on one account behaves differently from one issuing two independent short-lived accounts. Verify the behavior of the integrated system rather than inferring from the word "rotation."

### 8.3. Expiration and revocation

TTL helps limit granted duration, while effective validity depends on the target system's authentication and enforcement mechanisms. An open database session can have its own lifecycle distinct from the login credential. Deleting a secret from the vault also does not mean target accounts or credential copies are disabled.

A revocation workflow must address appropriate layers:

- Prevent the workload from continuing to fetch credentials from the vault.
- Revoke the lease or request invalidation of issued credentials, if supported.
- Verify account status or access rights at the target system.
- Terminate related sessions and connections when necessary.
- Handle copies in caches, distribution files, and operational tools.

Target-side outcome evidence is required, especially when the goal is emergency access termination.

## 9. Errors, caching, and availability

When the vault stops responding, continued serving must follow the defined contract. An already-received credential may remain valid, yet may also have been revoked or be nearing expiration. Never extend usability deadlines on the application side simply because the issuing system is failing.

| Observed error | Designed handling |
|---|---|
| Transient network error before expiry | Bounded retries with backoff and jitter; use old credential only if policy permits. |
| Denied due to improper permissions | Log event and notify ops; do not try an admin profile or stronger fallback identity. |
| Credential expired or invalidated | Block access requiring that credential; handle old connections per target mechanics and incident requirements. |
| Response missing required fields | Do not mark new credential ready; follow current-version handling rules. |
| New pool fails to connect | Release partially built resources and apply defined cutover or stop policy. |
| Audit system fails to receive events | Use approved queuing or degraded state; avoid silently losing evidence. |

Caches must bind to workload identity, access profile, environment, and usage target. Using only a secret name as a cache key lets a shared component hand the wrong credential across principals. Never use a broad-permission shared cache like a second vault lacking matching controls.

Retry logic must also distinguish static secret reads from new credential issuance. When an issuance request times out, the vault or target may have created a credential even though the caller never received the response. Use anti-duplication or reconciliation mechanisms if supported; otherwise, detect and clean up unused credentials or leases.

For `invoice-reader`, a business decision might be pausing new report generation when valid access is lost while still serving already-generated reports if data and user permissions permit. This is a pre-designed degraded state, not a reason to embed a backup admin password in the application.

## 10. Observability and audit evidence

A log stating "secret read succeeded" does not prove the application used proper permissions, nor that privileges were revoked. Lifecycle events must link without storing secret values.

Useful observational data, when provided by integration mechanisms and permitted by policy, includes:

- Verified workload identity and environment.
- Request ID or internal correlation ID.
- Access profile and target resource identifier at an appropriate detail level.
- Provisioning, refresh, version-switch, and revocation outcomes.
- Start time, expiration deadline, and actual end time.
- Authentication or session-termination outcomes confirmed by the target system.

Do not log passwords, tokens, private keys, full auth headers, or raw vault responses. Avoid logging connection strings containing embedded credentials. Log filters should be tested for both success and error paths because library exceptions can carry more context than expected.

With a workload-dedicated dynamic account or single-grant session, event correlation is typically clearer than with shared static accounts. If shared accounts are used, document attribution limitations and compensate with evidence at other layers; do not claim database logs automatically distinguish every application sharing the account.

Metrics to track include provisioning failure rate, permission denials, remaining time before refresh, pool-switch failures, and latency from revocation request to actual access termination. Do not put secret values or overly granular identifiers into metric labels.

## 11. Operational division of responsibility

| Party | Primary responsibility |
|---|---|
| Vault management team | Issuance policies, authentication methods, resilience, and vault admin events. |
| Application development team | Scoped secret consumption, lifecycle handling, connection cutover, preventing leakage via app data. |
| Runtime platform team | Workload identities, process isolation, delivery channels, runtime diagnostic permissions. |
| Target system owner | Least privilege, ability to rotate or revoke credentials, behavior of open sessions. |
| Security and incident response team | Alert criteria, coordinating isolation, verifying access termination evidence. |

When potential credential exposure is discovered, changing the secret in the vault alone is insufficient. Procedures must identify affected versions, workloads that received them, target accounts, and still-active sessions. After isolation and revocation, re-test connectivity using the old credential in an authorized test environment or verification mechanism, while monitoring anomalous access at the target.

Emergency administrative access needs a separate flow with durations, approvals, and appropriate evidence. Never let applications automatically fall back to break-glass credentials when normal permissions are denied, as a misconfigured permission could otherwise become a self-escalation path.

## 12. Design practice and boundary verification

### Exercise: protecting the invoice report reading flow

Design the integration for `invoice-reader` under these conditions: production workload only reads reporting data, shares no credentials with test environments, can replace credentials without leaving old connections open indefinitely, and provides revocation evidence.

First, draw the credential's path from the vault to where connections open. Mark which processes hold real values, who can read relevant files or memory, and which component owns refresh. Then document vault issuance policies and database permissions in two separate sections.

The scenarios below should be tested in a controlled test environment. They are design verification criteria, not already-executed test results:

| Test scenario | Outcome to observe |
|---|---|
| Test workload uses its own proof to request production profile | Denied; no production credential returned. |
| `invoice-reader` requests an admin profile | Denied even though identity authentication succeeds. |
| Reporting credential attempts writes or grants in database | Denied at the target system. |
| Replace credential during active queries | New connections use new version; old connections end within design bounds. |
| Vault temporarily unresponsive | Retries and degraded state follow contract; no escalation to higher privileges. |
| Revocation while pool retains open connections | Actual behavior observed; method exists to terminate remaining access if required. |
| Induce connection and response errors in test env | Logs, traces, and messages contain no credential values. |
| Another workload accesses agent channel or distribution file | Cannot read or request `invoice-reader`'s credentials. |

An appropriate evidence package might include approved policy configs, target permission test outputs, sanitized issuance events, pool cutover timestamps, and session termination confirmations. Never include real secrets in lab writeups or test screenshots.

### Reasoning self-check

If an application only has permission to read one secret yet that secret is the database owner account, the privilege scope remains improper: reduce target account privileges or change the issuance profile. If the vault issued a new secret yet the application keeps using its old pool, cutover is incomplete. If the vault token was revoked yet an old database session can still query, address target-side session lifecycles instead of concluding revocation succeeded.

## 13. Key points to remember

The vault-to-application boundary is the boundary where access capabilities are transferred and exercised. Sound design must link workload identity, vault issuance permissions, target system permissions, delivery paths, usage durations, and access termination evidence.

In PAM, assess both humans who can intervene in this flow and the credentials workloads actually use. An application should receive only the minimal capability for its task; administrative, deployment, and emergency privileges must be governed under their respective flows. When evaluating integration success, verify the application switched to the right credential and old access terminated as required—do not stop at a vault returning success.
