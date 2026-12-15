# Machine identity

## 1. Machine identities in identity management

A machine identity is the identity of a non-human entity used to interact with systems: services, workloads, automated processes, deployment pipelines, devices, or integrated applications. Systems rely on that identity to identify the caller requesting access, enforce permissions, and attribute actions.

For example, a payment service calls an invoice service; a scheduled job reads data to build reports; a release pipeline updates applications in production. These entities need dedicated identities rather than using developer accounts or sharing a single admin account.

In security requirements design, the critical question does not stop at "use certificates or tokens?". Determine:

- Which entities receive identities and what evidence permits issuance?
- What may that identity do, in which environment, and with which data?
- Who is accountable for maintaining, reviewing, and revoking it?
- When credentials leak, how quickly does the system block access?
- What evidence demonstrates those requirements are enforced?

The goal is turning spoofing, privilege abuse, and lifecycle drift risks into concrete, measurable, and verifiable requirements.

## 2. Distinguishing identity, principal, credential, and permissions

These concepts are related but not synonymous.

| Concept | Meaning | Example |
|---|---|---|
| Identity | Logical identity of an entity | Production payment reconciliation service |
| Principal | Identity representation authenticated and policy-enforced by the system | Subject mapped to an internal principal |
| Credential | Evidence presented by the entity to authenticate | Private key with certificate, token, API key |
| Permission | Allowed action on a resource under defined conditions | Read invoices within reconciliation scope |
| Owner | Team or individual accountable for managing the identity | Payment platform team |

A service account is typically a system-stored principal; a credential proves the right to use that principal. Rotating keys does not necessarily create a new identity. Conversely, keeping one key shared across two independent workloads destroys the ability to tell which side actually performed an action.

A certificate carries public-key and identity metadata per a certification scheme; authentication also depends on verifying trust chains, validity periods, key usage, and proof of private-key possession. Tokens hold value only when recipients validate them per protocol and policy. A JWT-looking string does not automatically become a trusted identity.

Service names in HTTP headers, IP addresses, pod labels, or hostnames can assist routing and observability. They do not self-prove origin if callers can declare or spoof them.

### Logical identity and instances

One service may run many instances under one logical identity to apply the same policy. This does not mean instances must share a single long-lived private key.

A design may use:

- A logical identity to determine service-level permissions.
- Distinct credentials per instance or execution to limit leak blast radius.
- Instance, deployment, or job run IDs to investigate specific actions.

Separation granularity must be risk-based. Two workloads with the same owner but different environments or privilege levels may still need separate identities.

## 3. Machine identity types to bring into scope

| Entity type | Scenario | Risks to reflect in requirements |
|---|---|---|
| Services and workloads | API calling API, worker consuming queues | Service spoofing, lateral movement, overly broad privileges |
| Jobs and scheduled tasks | Report exports, data synchronization | Accounts persisting after job retirement |
| CI/CD pipelines | Building, signing, deploying artifacts | Code from untrusted branches obtaining production credentials |
| Devices | Gateways, dedicated appliances | Key cloning, lost devices, intermittent connectivity |
| Integrated apps | Partners calling APIs | Credentials shared across partners, tenants, or environments |
| Automated admin tasks | Backups, maintenance, recovery | Special privileges lacking time or scope bounds |

Do not lump everything into one "automation" account. Each category has distinct bootstrap methods, trust boundaries, and operational conditions.

A machine identity can also act on behalf of a user. Distinguish the workload identity from the delegated user principal; authenticating the workload does not authorize it to touch all user data.

## 4. From threat model to requirements

Suppose a system has this flow:

~~~text
Release pipeline -> Deploys reconciliation workload
Reconciliation workload -> Invoice service -> Data store
~~~

Assets to protect include invoice data, deployment rights, credentials, and audit evidence. Trust boundaries lie between pipeline and runtime, workload and credential issuer, and workload and receiving service.

| Threat | Consequence | Requirement direction |
|---|---|---|
| Credential committed to repository | Repo readers impersonate workload | Never embed static credentials; detect and handle leaked credentials |
| Workload self-declares service name for token | Privileges granted to spoofing entity | Issue identity based on verified runtime provenance |
| Staging token works in production | Cross-environment boundary breach | Separate issuance and acceptance policies per environment |
| Token intended for another API accepted | Misuse across recipients | Verify audience or matching recipient constraints |
| Shared account across multiple workloads | Cannot attribute source of actions | Separate principals along governance and risk boundaries |
| Account revoked yet old tokens stay valid | Continued access after incident | Specify stopping new issuance and blocking issued credentials separately |
| Untrusted pipeline gets deploy privileges | Production compromise | Bind federation to permitted repository, workflow, and release context |

This table is a starting point. Complete requirements also need applicable subjects, conditions, mandatory behaviors, timing thresholds, verification methods, and owners.

## 5. Lifecycle of a machine identity

### 5.1. Registration and owner assignment

Before granting permissions, know what the entity is, what purpose it serves, and who is accountable. An inventory record should include:

- Stable ID; entity type and identity-issuing system.
- Operational owner, privilege approval owner, and incident contact channel.
- Environment, tenant scope if applicable, and accessed resources.
- Credential issuance mechanism and storage location for private keys or secrets.
- Granted permissions, business justification, and next review date.
- Active status, approved exceptions, and exception expirations.

Display names can change; audit trails should not rely solely on them. When transferring ownership, update accountability and review permissions rather than treating the identity as permanently approved.

### 5.2. Bootstrap: who may request an identity?

Bootstrapping establishes initial trust. If anyone can request credentials for the name "payment-service," downstream authentication cannot stop spoofing.

Evidence sources include runtime platform identity, signed assertions from trusted providers, device enrollment workflows, or hardware attestation. Requirements must define acceptable evidence and how it maps to principals.

Example:

> The credential issuer grants a production workload identity only when runtime provenance evidence is valid and verified attributes match the workload's registration policy; self-declared requests under the same name without valid proof must be rejected.

Workload labels are only as trustworthy as the mechanism protecting them. If any developer can attach a production label or run under a privileged service account, add requirements controlling deployment rights and identity-assignment rights.

Attestation can raise confidence in runtime origin or verified state. It neither proves a workload will always behave safely nor replaces authorization.

### 5.3. Credential issuance

Credentials should be issued to the right target, with lifetimes and scopes fitting the task. For short-lived workloads, dynamic credential issuance reduces the need to distribute long-lived secrets.

Clearly specify:

- Which issuers are trusted.
- Conditions to receive credentials.
- Maximum lifetime and renewal conditions.
- Which resource or audience the credential targets.
- Whether binding credentials to keys or communication channels is required.
- Behavior when the issuer is unavailable.

Avoid using one high-privilege shared credential across all workloads merely for convenience when calling a secondary credential issuer. That bootstrap secret can become a concentrated single point of failure.

### 5.4. Usage and renewal

Workloads must obtain credentials over protected channels, keep them outside source code, and avoid leaking them through logs, traces, error messages, or build artifacts.

"Never write to disk" is an option but not an absolute guarantee: in-memory credentials can still be stolen if the runtime is compromised. Requirements must state the threat model and matching controls, such as restricting process access, isolating workloads, or using non-exportable keys where appropriate.

Automatic renewal requires failure observability, retry bounds, and safe behavior upon expiration. Never extend credentials indefinitely when the fresh issuer fails.

### 5.5. Rotation and revocation

Rotation replaces credentials on schedule or during incidents. Revocation removes the ability to use credentials or identities per policy. Both require separate specifications.

A rotation mechanism may require an overlap period to maintain service. Overlap windows must have an end time; old credentials must not live forever because a consumer failed to update.

Disabling a principal stops new token issuance but does not automatically block issued tokens if APIs verify only signature and expiry locally. Similarly, already-authenticated connections may persist after certificate rotation unless re-evaluation or connection closure exists.

Revocation requirements must define:

1. When new credential issuance or renewal stops.
2. How long until already-issued credentials are rejected.
3. How active connections or sessions are handled.
4. How decision caches and clock skew affect enforcement.
5. Whether identities or credentials must be reissued post-incident.

### 5.6. Decommissioning

When a job, service, or integration is retired, revoke permissions, halt credential issuance, and handle remaining valid credentials per policy. Audit evidence follows retention policies; never erase history simply because the identity was disabled.

"No observed traffic" signals a review trigger, not conclusive proof an identity is unused. Quarterly jobs or recovery accounts need separate confirmation workflows.

## 6. Authentication does not replace authorization

### 6.1. Verification at the recipient

Recipients must validate credentials and map them to trusted principals. Depending on the mechanism, this covers checking signatures or trust chains, issuer, validity period, audience, intended usage, and required bindings.

Never use caller-supplied subject or client IDs in place of verified identities. Internal principals must derive from authentication results and trusted context.

In multi-tenant systems, identical subject strings from two issuers do not inherently represent the same entity. Identifier namespaces must avoid collisions, typically incorporating trust domains or issuers.

### 6.2. Least privilege by resource and action

A workload reading invoices for reconciliation needs no privilege to modify customer accounts or grant permissions to other services.

Access decisions should evaluate the required factors:

~~~text
Authenticated identity
+ requested action
+ specific resource
+ environment and tenant
+ valid delegation context
-> allow or deny
~~~

Default access should deny when no matching allow policy exists. However, "default deny" is insufficient if allow policies are overly broad; verify the scope of granted permissions as well.

Do not take a tenant ID from the request as proof the workload has access to that tenant. Services must validate it against verified permissions or context.

### 6.3. mTLS and its boundaries

Correctly configured mTLS authenticates both endpoints and protects data in transit. It does not by itself decide which invoices a principal may read, whether it may write data, or which user it may act on behalf of.

If a proxy terminates mTLS and forwards identity to an application, the proxy–application leg becomes a trust boundary to design. Applications must accept forwarded identities only across protected paths and mechanisms, never trusting similarly named headers from arbitrary clients.

### 6.4. Bearer credentials and proof of possession

Bearer tokens or API keys can usually be used by whoever possesses them unless additional bindings apply. Short lifetimes shrink exploitation windows but do not prevent immediate use after theft.

For sensitive operations, require proof-of-possession or sender-constrained tokens if architecture supports them. Requirements must specify recipient verification of those bindings; adding a field inside a token is insufficient.

Not every system needs the exact same mechanism. Select controls based on risk, operational capability, and agreed acceptance criteria.

## 7. Multi-hop identities and delegation

Suppose service A receives a user request and calls service B. Two independent questions arise:

- Which workload is calling B?
- Is that workload allowed to perform this action for the user or tenant in question?

If B sees only A's identity holding system-wide rights, a flaw in A becomes an access path to all tenants. This is why an explicit delegation model is needed rather than treating "internal services" as unconditionally trusted.

Never forward raw tokens across every hop if tokens were not issued for those downstream recipients. Use token exchange or narrower scoped credential issuance for subsequent hops where protocols and architecture support it.

Requirements must specify preserving or mapping actor, delegated subject, scope, and purpose. Audits must distinguish the executing workload from the originating user.

For queues and asynchronous jobs, initial credentials may expire before execution. Specify:

- Does the job run under service privileges or user-delegated privileges?
- Are permissions rechecked at execution time?
- How does user disablement affect queued jobs?
- How is job-attached metadata protected from tampering and replay?

Never embed long-lived bearer tokens in payloads merely to dodge designing execution authorization.

## 8. Illustrative verifiable requirements set

Thresholds below are hypothetical for a reconciliation system, not mandatory values for every organization. Owners must confirm them against risk and availability needs.

| ID | Requirement | Acceptance criteria |
|---|---|---|
| MI-01 | Every machine identity granted production privileges must have a valid owner and approved purpose | New requests missing owner or approval are denied; ownerless identities enter a defined handling workflow |
| MI-02 | Staging workloads must not obtain or use production identities | Using staging evidence to request production credentials or call production APIs is denied |
| MI-03 | Reconciliation workload credentials are issued only after runtime provenance verification | Invalid signatures, wrong sources, or disallowed attributes yield no credentials |
| MI-04 | Reconciliation access tokens have at most 10-minute lifetime; APIs accept only tokens targeting them from approved issuers | Expired, wrong-issuer, or wrong-audience tokens denied; test both issuance and consumption paths |
| MI-05 | Reconciliation principal may read invoices only within granted scope | Out-of-scope reads, editing invoices, and granting permissions to other principals are denied |
| MI-06 | After an identity disable command, the system stops issuing or renewing credentials within 60 seconds | All credential requests past that bound fail; measure across relevant issuance points |
| MI-07 | After an identity disable command, all new requests to APIs in scope are denied within at most 120 seconds, including already-issued credentials | Unexpired credentials denied across all instances past threshold; test cache cases too |
| MI-08 | Raw credentials must not appear in application logs, traces, error messages, and build artifacts in scope | Exercise success and failure paths with test credentials; none found in collected outputs |
| MI-09 | Retired identities must stop receiving new credentials and have privileges revoked per approved decommission workflow | After integration closure, no new credentials issued; access attempts denied within committed revocation window |
| MI-10 | Sensitive access decisions must produce audits correlated to principal and policy version | From sample access events, trace back to principal, resource, action, result, and applied policy |

MI-04 and MI-07 must be designed together. A 10-minute token checked solely offline cannot meet a 120-second blocking commitment. Systems may need status lookups, deny lists, revocation policy distribution, or another bounded-latency mechanism.

If relying purely on token expiration, specify realistic blocking times including clock skew tolerances and established sessions; never commit to revocation faster than the design supports.

For long-lived connections, add separate requirements such as closing or re-authenticating connections within an approved window. Commitments on "new requests" do not inherently cover entire data streams on existing connections.

### Example of a detailed specification

~~~yaml
requirement_id: MI-07
subject: Production reconciliation workload identity
trigger: Disable command confirmed by governance system
scope: All production invoice API instances
required_behavior: Reject new requests from the disabled identity
maximum_propagation_seconds: 120
includes:
  - Previously issued unexpired credentials
  - Authentication or authorization decision caches
verification:
  - Record command confirmation timestamp and test identity ID
  - Continuously send requests to each instance using unexpired credentials
  - Cross-check denial timestamps and audits across all enforcement points
owner: Identity operations team and invoice API team
~~~

This is an example requirement specification, not deployment config or mandatory schema. What matters is that scope and measurement are clear enough that two implementation teams will not interpret them differently.

## 9. Risk-driven test criteria design

Only having a "valid credential calls API" case does not prove security requirements are met. Invalid, boundary, and operational cases are necessary.

### 9.1. Authentication and identity mapping

- Valid credentials map to the right principal.
- Tampered, expired, or untrusted-issuer credentials are rejected.
- Same-workload credentials from the wrong environment cannot cross boundaries.
- Two trust domains sharing a subject string do not accidentally merge principals.
- Client-injected identity headers do not bypass authentication paths.
- When sender constraints apply, tokens fail without matching proof of possession.

Tests must pass through actual authentication mechanisms. A unit test mocking an authenticated principal verifies only downstream logic, not signatures, trust chains, or bootstrapping.

### 9.2. Authorization and blast-radius limits

For an authenticated principal, test both permitted and adjacent prohibited actions: reading vs. writing, granted tenant vs. another tenant, staging vs. production.

If credentials are separated per instance, test whether revoking one credential hits the exact scope. When disabling an entire identity, verify all credentials under it rather than only one sample token.

### 9.3. Rotation, revocation, and failures

Test rotation under appropriate load, overlap window closure, renewal failures, cache update lag, and unexpired old credentials.

Revocation measurements must define start and end markers. For example, take governance confirmation timestamp as start, and when all enforcement points in scope begin rejecting as end. Never measure only a database flag update in the admin store.

For privileged access, also evaluate disconnection from policy decision systems. If cached outcomes are used, bound duration and scope; never silently allow indefinitely.

### 9.4. Auditing and credential protection

A useful audit event might include:

~~~json
{
  "event": "machine_access_decision",
  "principal_id": "reconciliation-prod",
  "credential_reference": "credential-ref-042",
  "instance_id": "worker-instance-17",
  "action": "invoice.read",
  "resource_id": "invoice-2048",
  "environment": "production",
  "decision": "DENY",
  "reason": "identity_disabled",
  "policy_version": "policy-revision-28",
  "correlation_id": "request-991"
}
~~~

`credential_reference` is an investigative reference ID, not a token, API key, or private key. Real systems also need reliable timestamps and trustworthy origin metadata.

Logs need access controls and integrity protection matching risk. Abundant logs still fail investigations if principal links, policy versions, or accurate timestamps are missing.

## 10. Availability and operational trade-offs

### Short-lived credentials

Short-lived credentials reduce leaked-credential exposure windows while increasing reliance on issuance and renewal availability. Provision capacity, observe failures, and bound blast radius when issuers fail.

Never handle issuance outages by automatically failing over to a shared admin secret. Emergency mechanisms, if needed, require separate privileges, expirations, approvals, and audits.

### Intermittently connected devices

Offline devices cannot check revocations immediately. Explicitly state risk windows, credential lifetimes, key storage capabilities, and reconnect behavior.

Do not apply identical real-time revocation commitments to offline devices without matching enforcement mechanisms. High-risk data or actions may require connectivity to evaluate permissions beforehand.

### Legacy systems and exceptions

Legacy integrations may support only static API keys. Requirements should define owner, narrow scope, storage, rotation capability, access controls, and replacement plans.

Exceptions need expiration dates and review criteria. Not having migrated to dynamic credentials does not excuse skipping inventory, authorization, and revocation.

### Too many or too few identities

Splitting every operation into its own identity adds operational overhead. Consolidating too many workloads expands blast radius and weakens accountability.

Reasonable split boundaries typically follow environment, privileges, owner, tenant or trust domain, and lifecycle. Inventory and automation must keep pace with the chosen granularity.

## 11. Common requirement phrasings prone to misunderstanding

| Vague phrasing | Problem | How to make concrete |
|---|---|---|
| Every service must be secure | No verifiable behavior or criteria | Specify entities, resources, auth mechanisms, and denial cases |
| Having a cert allows calling | Equates authentication with authorization | Evaluate permissions on action and resource post-authentication |
| Rotate secrets periodically | Lacks scope, timeframe, and old-credential handling | Specify cadence, incident triggers, overlap windows, and end criteria |
| Revoke immediately | Ignores caches, unexpired tokens, and old connections | State propagation limits and blocked session/request scope |
| One account per machine | May misalign workload and instance boundaries | Define logical identities, instance credentials, and separation purpose |
| Allow internal IPs only | Proves neither principal nor permissions | Use network controls to supplement verified identities |
| Do not log secrets | Unclear which outputs must be inspected | Include logs, traces, errors, pipelines, and artifacts in scope |

Good requirements also define accountability across executing components: the identity platform issuing credentials, runtime protecting workload context, receiving services authenticating and authorizing, and operations managing lifecycles.

## 12. Applying to a concrete problem

A scheduled reconciliation job must read invoices for a customer group, write outputs to a separate storage location, and never update invoices.

Requirements design can start with these decisions:

1. Create a dedicated logical identity for the production job with an owner and reconciliation purpose.
2. Issue credentials only to verified job execution runs.
3. Separate invoice-read and result-write permissions; scope each strictly to exact resources.
4. Issue credentials with fitting lifetimes and clear renewal rules if jobs run long.
5. Prohibit staging credentials from calling production resources.
6. Specify separate bounds for blocking new issuance, blocking issued credentials, and handling running sessions during incidents.
7. Audit by principal, job run, and data scope; never log credential values.
8. When retiring the job, stop credential issuance, revoke permissions, and retain necessary history.

If the job needs to process additional tenants, changing input parameters must not automatically expand permissions. Permissions must change through an approved workflow and be verified with both allowed and out-of-scope test cases.

The design output is a requirement set traceable to risks, enforcement points, owners, and test evidence. Machine identities are thereby governed across their full lifecycle rather than created once and left uncontrolled.
