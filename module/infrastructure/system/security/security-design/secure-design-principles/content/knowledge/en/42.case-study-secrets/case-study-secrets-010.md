# Summary of Secret-Aware Design

## Learning Objectives

After completing this lesson, learners will be able to:

- Present **secret-aware design** as a discipline that accounts for a secret's authority, provenance, locations, transit paths, and lifecycle from requirements analysis through operations.
- Distinguish **secret material**, **credentials**, **workload identities**, **capabilities**, **key-use authority**, and **business authorization** to accurately scope blast radius when a component is compromised.
- Connect **least privilege, secure defaults, defense in depth, fail securely, complete mediation, and minimize attack surface** to testable architectural decisions.
- Evaluate designs along the chain **assets → threat scenarios → security invariants → decisions → controls → evidence → residual risks**.
- Choose appropriately among secret injection, secret managers, short-lived credentials, identity federation, KMS/HSM, and non-exposing intermediary services.
- Plan safe rotation, revocation, emergency recovery, migration, and rollbacks across workloads, tenants, app versions, and providers.
- Construct verification matrices combining effective permissions, negative tests, leak tests, fault injection, and drift monitoring.
- Deliver evidence-based review conclusions for a multi-tenant SaaS case study and explain when a secret-aware architecture cannot yet be declared complete.

**Chapter context:** This is the summary lesson of *Case study secrets* in the *Secure Design Principles* module. The module applies **least privilege, secure defaults, defense in depth, and fail-secure error handling**, identifying **trust boundaries**, reducing attack surface, and evaluating architectural choices pre-deployment. This lesson is tied to no specific vendor or library: the focus is **security reasoning that stays valid as technologies change**.

## 1. Secret-Aware Design: A Mindset Rather Than a Product

A system does not become “secret-aware” merely by installing a secret manager. Secrets can sit encrypted in a vault yet still be read by every service, passed into queues, written to logs, or used via a broad admin account. Here, storage improved while **authority boundaries** remained poorly designed.

**Secret-aware design** embeds secret questions into every architectural decision:

1. **Is a secret needed at all?** Can workload identity, short-lived tokens, or remote signing/decryption from a specialized service replace static keys?
2. **What authority does the secret represent?** Sending email, creating charges, refunding, signing tokens, reading data, or administering infrastructure?
3. **Who genuinely needs to know or use it?** Is reading raw keys separated from invoking `Sign`/`Decrypt`?
4. **Where does the secret travel?** Which CI/CD, apps, sidecars, queues, proxies, SDKs, files, env vars, caches, logs, and backups can see it?
5. **What authentication proof exists at every boundary?** Where are clients, workloads, tenants, and actors verified?
6. **If one component is compromised, what is the worst-case impact?** What can that secret do, for how long, and on which resources?
7. **How is it replaced and revoked?** Where do old credentials persist across copies, processes, sessions, and partner systems?
8. **How is it proven?** Which tests and telemetry demonstrate that out-of-scope access is truly denied?

A unifying check:

> When a workload fails or is compromised, it can exercise only its granted capabilities; it holds no unneeded secrets to steal, cannot self-escalate privileges, and executes no sensitive actions when identity/policy cannot be verified.

This statement is a **verification target**. Never assume it holds before testing against real identities and effective configurations.

### 1.1. Concepts to Keep Separate

| Concept | Meaning | Review question |
|---|---|---|
| **Secret material** | Values requiring confidentiality: private keys, bearer tokens, passwords | Who can read, copy, dump, back up, or log it? |
| **Credential** | Proof used for authentication or accepted as authority | Which identity received it, and with what audience/scope/expiry? |
| **Identity** | Verified principal: user, service, workload | At which boundary is identity proof issued and verified? |
| **Capability** | Authority to perform an operation on a target system | Can it be constrained by operation, resource, tenant, and time? |
| **Key-use authority** | Right to ask KMS/HSM to sign or decrypt without raw keys | Who may use the key to sign what content or decrypt which data? |
| **Business authorization** | Right to execute a business action on a specific resource | Is this valid caller truly allowed to refund this order? |
| **Trust boundary** | Boundary where identity, data, and authority assumptions must be re-verified | Are any headers, messages, or metadata trusted mistakenly? |

**Lacking raw keys does not mean lacking key-abuse authority.** A service allowed to call KMS `Sign` on arbitrary payloads still wields massive authority even though the private key never leaves the HSM.

## 2. Secrets Always Bind to Authority and an Owner

### 2.1. Do Not Classify by Format Alone

A short string may be a bearer token sufficient to call a sensitive API; an X.509 certificate has a public part yet its private key is secret; a signature-verification public key may be public yet **its distribution source must be trusted**.

Examples:

| Asset | Nature | Risk if abused |
|---|---|---|
| Payment API key | Secret / bearer credential | Creates charges or refunds per provider scope |
| Database password | Secret / credential | Reads/writes tables and tenants per DB rights |
| Private signing key | Secret cryptographic key | Forges tokens/signatures within verifier trust |
| Public verification key | Usually non-secret | Substitution from untrusted source accepts attacker signatures |
| Webhook shared secret | Event verification secret | Forges events if leaked without other defenses |
| Short-lived workload token | Time-bound credential | Replayed within validity window if unbound |
| Recovery credential | Special emergency authority | Account takeover or unauthorized restoration |
| Personal data | Sensitive data, not inherently a credential | Privacy breach, legal and business harm |

Never slap one `SENSITIVE` label on everything and apply identical policies. Derived authorities and revocation/recovery paths differ.

### 2.2. Assign Clear Accountability

Every secret/capability should define:

- **Business owner:** accountable for purpose, risk tier, and legitimate consumers.
- **Technical owner:** manages provisioning, policies, dependencies, rotation, and telemetry.
- **Issuing authority:** system/provider able to issue or replace credentials.
- **Consumers:** exact set of workloads/actors genuinely needing it, with explicit scopes.
- **Incident owner:** alert recipient authorized to revoke and manage fallout.
- **Lifecycle state:** created, active, rotating, revoked, policy-archived, or destroyed.

If nobody knows who is authorized to revoke a partner API key, the design remains incomplete even if the key is encrypted at rest.

## 3. Complete Secret Lifecycle Model

Secret-aware design spans the **entire lifecycle**, not merely storage.

```mermaid
flowchart TD
    A["Business need and threat model"] --> B["Select minimal identity/capability"]
    B --> C["Issue or generate secret/key"]
    C --> D["Store and distribute per policy"]
    D --> E["Workload verifies identity and obtains grant"]
    E --> F["Use within approved scope"]
    F --> G["Audit, monitor, and review effective rights"]
    G --> H{"Rotate, revoke, or redesign?"}
    H -->|Rotate| I["Issue new version, cut over, revoke old"]
    I --> E
    H -->|Revoke/retire| J["Stop acceptance and remediate copies"]
    H -->|Keep| G
    J --> K["Verify zero lingering old authority"]
```

### 3.1. Every Stage Is a Boundary

| Stage | Control question | Typical bug |
|---|---|---|
| Create/issue | Who may receive credentials carrying which identity? | Workload A requests Payment Service's identity |
| Store | Who can read, list, alter policy, or export keys? | `secrets:*` role across every namespace |
| Distribute | Does the credential reach only the right process/environment? | Shared CI job or sidecar receives all prod secrets |
| Use | Which actions on which resources may the service perform? | Order API takes payment key to trigger refunds |
| Copy/cache | How long do secrets persist in memory/logs/backups? | Tokens in error trackers and dumps |
| Rotation | Are concurrent versions and cutovers supported? | Old replicas fail to reload and keep using revoked keys |
| Revocation | When revoked, when does real authority stop? | Live JWTs or open connections ignored |
| Recovery | Could backups/rollbacks recreate old privileges? | Restoring wildcard roles and old admin secrets |

To design for a real secret, walk **top to bottom through the table**; any unanswered cell requires an owner and verification task before accepting risk.

## 4. Establishing Design Security Invariants

A **security invariant** is a property that must remain true across all relevant execution paths—including dependency faults, partial rollouts, and active revocations.

| ID | Security invariant | Test targets |
|---|---|---|
| **INV-IDENTITY** | All secret retrieval/usage relies on verified identity from trusted sources | Workload auth, issuer/audience, attestation |
| **INV-SCOPE** | Consumers hold rights strictly for needed actions, resources, environments, and tenants | IAM/ACLs, KMS, provider scopes |
| **INV-NO-SPRAWL** | Secrets never appear where unneeded: images, queues, logs, traces, artifacts, clients | Leak tests, build/runtime reviews |
| **INV-DEFAULT** | New secrets and workloads inherit no broad privileges automatically | Provisioning, default policies, role bindings |
| **INV-FAIL** | Losing identity, policy, or vault creates no root-credential/bypass paths | Fault injection and side-effect tests |
| **INV-ROTATE** | Post-revocation, old credentials are rejected beyond approved windows | Provider/session/cache/worker tests |
| **INV-DELEGATE** | Services holding strong credentials never act for lower-privilege callers lacking business grants | API/service, message, resource tests |
| **INV-ISOLATION** | Dev/staging and tenant A cannot use prod/tenant B rights unless explicitly granted | Cross-env/cross-tenant tests |
| **INV-ACCOUNTABLE** | Sensitive grants/usage/policy edits audit identity and outcomes without leaking secret values | Audit integrity, roles/retention |
| **INV-EVOLVE** | Migrations, mixed-version rollouts, and rollbacks never resurrect wildcard grants or old keys | Canaries, policy diffs, restore tests |

### 4.1. Write Invariants in Testable Form

Avoid writing:

> All secrets must be secure.

Write instead:

> `notification-worker-prod` may use only email-sending credentials belonging to a verified job's account; it cannot read payment keys, cannot request another tenant's secret by altering messages, and when the credential broker returns no valid decision, it sends zero emails using a broad fallback key.

A solid requirement specifies **subject, action, object, trusted data provenance, timing, and failure behavior**, directly yielding negative tests.

## 5. Translating Security Principles into Concrete Decisions

| Principle | Architectural decision | Control | Evidence |
|---|---|---|---|
| **Least privilege** | Distinct identity per workload; Payment Adapter holds charge capability only | Workload IAM, secret ACLs, provider scope | Payment Adapter cannot refund without grant |
| **Secure defaults** | New secrets start private; no allow rule means no issuance | Deny by default, provisioning policies | New workloads cannot read prod secrets |
| **Defense in depth** | Identity + policy + network + runtime isolation + business authz | PEP/PDP, egress allowlists, process boundaries | Compromised worker cannot read Payment's secret |
| **Fail securely** | Vault/PDP faults use no hardcoded admin fallbacks | Timeouts, bounded retries, safe degraded mode | Fault injection produces zero provider side effects |
| **Complete mediation** | Every secret/key use or sensitive op passes an enforcement point | Secret manager/KMS PEP and service policies | APIs, batches, workers, admins all have negative tests |
| **Minimize attack surface** | Never mount/deliver secrets to services not needing them | Separate processes, drop debug routes, scope egress | Inventory and runtime proof shrink secret footprint |
| **Separation of duties** | Issuers, policy admins, and consuming workloads lack overlapping total power | CI/CD identities, approvals, break-glass | Build jobs cannot alter secret policies |
| **Accountability** | Sensitive usage or privilege edits are traceable | Audits, change reviews, alerts | Decisions and business outcomes reconcile |

One decision can serve multiple principles; conversely, one principle often needs multiple independent controls. **Avoid “principle washing”:** writing “least privilege” in an ADR does not prove runtime roles are narrow.

## 6. Effective-Permission Inventory and Compromise Impact

### 6.1. Three Perspectives to Reconcile

1. **Design intent:** according to docs, which rights does the workload need?
2. **Configured permissions:** what do IAM, vault policies, provider roles, Kubernetes service accounts, and KMS grants declare?
3. **Effective permissions:** given the real identity in that environment, what can the workload **actually** do, including excess rights from overlapping bindings?

A service whose code calls only `secrets.read("email-key")` yet holds `secrets.read("*")` still carries excessive privilege. Once compromised, attackers are not bound by the APIs “normal” code chooses to call.

### 6.2. Secret-Free Inventory Template

| Secret reference | Owner | Intended consumer | Effective authority to verify | Exposure/copies | Status |
|---|---|---|---|---|---|
| `prod/payment/charge` | Payment Team | `payment-adapter` | Charge approved account | Adapter memory, provider SDK | Active, planned rotation |
| `prod/payment/refund` | Payment + Finance | Dedicated refund workflow | Approved/capped refunds | KMS/broker per provider support | Limited |
| `prod/email/tenant-{id}` | Messaging | `notification-worker` | Send for approved account/tenant | Worker post-job-resolution | Active |
| `prod/webhook/verify` | Integrations | `webhook-receiver` | Verify per provider account | Verifier runtime | Rotating |
| `prod/identity/sign` | Identity Team | Token issuer | KMS Sign right token types | No private-key export | Non-exportable |
| `prod/ops/recovery` | Security/DR | Emergency workflow | Time-bound, audited rights | Isolated recovery system | Break-glass |

A credential's **blast radius** can be estimated from its action set, resources, tenants, environments, lifetime, accepting systems, and escalation potential. This is an evaluation framework rather than an exact quantitative formula.

### 6.3. Broad-Privilege Warning Signs

- Roles carrying wildcard `secret.read:*` or `kms:*` without narrow justification.
- Provider API keys sharing charge, refund, and account-admin rights.
- Same production credential mounted into every service merely for shared deployment.
- CI/CD holding build, deploy, IAM-edit, and raw secret-read rights across all environments.
- Runtime workloads able to edit policies or issue grants to themselves.
- One signing key reused across purposes without verifiers distinguishing issuer/audience/usage.
- Non-expiring tokens or copies sitting in backups lacking revocation workflows.

Never blindly delete rarely used credentials without checking recovery duties or business schedules. Still, **“for emergencies” requires an owner, expiration, and explicit process**, never serving as an excuse to leave permanent admin rights in apps.

## 7. Bootstrapping Identity: Avoid Relocating Secret Zero

### 7.1. The Circular Dependency Problem

If Payment Adapter needs a password to fetch payment keys from a vault, that password must be issued and stored safely. If another password is needed to fetch the first password, you merely relocated *secret zero*.

A pragmatic approach uses infrastructure-provided **verified workload identity**:

```mermaid
sequenceDiagram
    participant R as Trusted Runtime / Identity Plane
    participant W as Payment Adapter
    participant S as Secret Manager / Broker
    participant P as Payment Provider
    R->>W: Time-bound workload identity proof
    W->>S: Request capability with proof
    S->>S: Verify issuer, audience, identity, policy
    alt Identity + rights valid
        S-->>W: Scoped credential or usage ability
        W->>P: Business-authorized transaction
    else Missing/Invalid/Deny
        S-->>W: Issue no privileges
        W->>W: Execute no sensitive transaction
    end
```

Mechanisms include workload identity federation, runtime identity tokens, mTLS workload certificates, or trusted agents/brokers. No single option fits all; inspect **attestation quality**, issuer trust, identity mappings, and proof lifetimes.

### 7.2. Proof Verification Checklist

- **Issuer/trust:** who issued the proof; are verification keys/CAs trusted?
- **Audience:** does it target the exact secret manager/endpoint being called?
- **Subject/workload:** do service account, namespace, environment, and workload match?
- **Freshness:** how are not-before, expiry, clock skew, and revocation handled?
- **Binding:** could workload A copy workload B's proof to impersonate it; are stronger bindings needed?
- **Authorization:** which exact resources/actions may this identity read or invoke?
- **Failure mode:** if issuer/policy goes down, is reusing an existing **valid and approved** credential permitted, or must operations halt?

**Successful authentication does not mean successful authorization.** A valid `order-api-prod` identity still must not read `payment-provider/refund`.

## 8. Custody vs. Use: Choosing How to Minimize Key Exposure

### 8.1. Three Implementation Patterns

**Pattern A — Service holds credential:** Payment Adapter fetches an API token and calls the provider. Control mounts/injection, runtime memory, egress, logging, TTLs, and provider scopes.

**Pattern B — Broker issues time-bound credentials:** Service authenticates its workload identity and receives short-lived tokens for one account/action. Suits providers/brokers supporting it; control broker issuance and cache/revocation.

**Pattern C — Service calls KMS/HSM for operations:** Private keys never enter app memory; service invokes `Sign` or `Decrypt` under policy. This shrinks confidentiality exposure while still creating **usage authority** needing authorization and input constraints.

### 8.2. Trade-Off Table

| Secret usage pattern | Benefits | Risks/conditions |
|---|---|---|
| ENV injection | Simple for legacy apps | Exposed via debug/child processes; reload/rotation requires planning |
| Restricted file mount | Separated from env, file perms, update mechanisms | Shared mounts, backups, process memory, broken reloads |
| SDK → secret manager | Runtime identity-based issuance, read audits | Depends on manager, caches, retry bugs; secret sits in memory post-read |
| Broker/dynamic credentials | Bounds TTL/scope and cuts static keys | Depends on issuer availability and provider support |
| KMS/HSM non-exportable | Keeps raw keys out of apps | `Sign`/`Decrypt` rights still abusable under broad policies |
| Dedicated key-holding service | Consumers send business requests, not keys | Must stop confused deputy via business authorization |

**One replacement layer does not solve everything alone.** Adding vault + mTLS can still leak keys if apps log `Authorization` headers after connecting.

## 9. Secret-Awareness Across Data Flows and Boundaries

### 9.1. Hypothetical Multi-Tenant SaaS Model

```mermaid
flowchart LR
    U["Tenant A/B client"] --> G["Public Gateway"]
    G --> O["Order API: no provider key"]
    O --> P["Payment Adapter: narrow identity"]
    O --> Q[("Job Queue: job reference only")]
    Q --> N["Notification Worker: dedicated identity"]
    X["Payment Provider"] --> W["Webhook Receiver"]
    P --> X
    N --> E["Email Provider"]
    P --> V["Secret Manager / KMS"]
    N --> V
    W --> V
    CI["Build / Release"] --> O
    CI --> P
    CI --> N
    P --> A[("Audit: secret-free metadata")]
    N --> A
    V --> A
```

Paths intentionally **nonexistent**:

- Clients never receive payment provider keys.
- Order API reads no email, refund, or signing secrets.
- Queues carry no raw tokens or payment keys.
- Build pipelines never decrypt production runtime secrets.
- Notification Worker holds no refund or token-signing rights.
- Webhook Receiver cannot use payment credentials merely because it shares a provider.
- Tenants cannot edit `tenant_id` to select another tenant's secret.

### 9.2. Boundaries Treated as Untrusted by Default

| From → To | Attribute never trusted by default | Control |
|---|---|---|
| Client → Gateway | `X-Role`/`X-Tenant-ID` headers or self-asserted JSON | AuthN, AuthZ, resource ownership |
| Gateway → Service | User identity passed only via spoofable headers | Verified assertions and workload trust |
| Order → Payment | Request arriving from internal service | Workload auth + business authorization |
| API → Queue → Worker | Message containing `approved=true` | Producer ACLs, trusted job records/grants |
| Workload → Secret Manager | Service sitting on a private network | Workload identity, resource/action ACLs |
| CI → Runtime | Deploy rights equating to secret-read rights | Separate build/release/runtime identities |
| Runtime → Logging | Internal logs safe to hold secrets | Redaction, minimization, ACLs, retention |
| Prod → Staging | Identical service or namespace names | Environment/issuer/audience isolation |
| Backup → Restore | Old snapshots still holding valid rights | Secret/role reconciliation, revocation state |

**Trust boundaries do not necessarily match network boundaries.** Two processes in one pod or two services in one cluster can have different privileges and trust levels.

## 10. Multi-Tenancy and Multi-Environment: Scope Must Come from Authoritative Sources

### 10.1. Per-Tenant Secrets Do Not Automatically Guarantee Tenant Isolation

Suppose `email/tenant_A` and `email/tenant_B` exist. If a worker can read all of `email/*` and builds paths from `tenant_id` in a message, low-privilege callers can trigger use of another tenant's credential.

Safer design:

1. API authorizes the actor on the job/resource and persists the approved scope.
2. Messages carry only the job ID and minimal reconciliation data.
3. Workers load job records from authoritative storage.
4. Mapping services resolve the right provider account for the verified tenant.
5. Credential brokers enforce **workload + permitted account + action**.
6. Provider requests constrain templates, recipients, and rates per business rules.
7. Audits log actor/job/tenant/account refs and outcomes without logging keys.

### 10.2. Sharing One KMS Key Across Tenants

A shared KMS key may or may not fit depending on threat models, decryption rights, and regulatory needs. Answer:

- Can decrypting services read **any ciphertext** or only ciphertexts matching scoped contexts?
- Are encryption contexts built and checked from trusted sources or caller-supplied values?
- Where is pre-decrypt ownership/tenant authorization enforced?
- Are separate keys or legal boundaries required between tenants?
- When a tenant offboards, can data/keys be handled per policy?
- How many tenants does one compromised account/role impact?

**Counting keys never replaces evaluating effective permissions.** Having one key per tenant while letting one service account decrypt all keys still leaves a wide blast radius.

### 10.3. Separating Dev, Staging, and Prod

Test pipelines must have no default path to read production credentials. Separate:

- Issuers/trust domains, identities, namespaces/accounts, and environment policies.
- KMS keys/secret paths/provider accounts and audits.
- Trusted CI/CD triggers vs. external PR/build runs.
- Synthetic/sandbox data vs. real customer data.
- Deploy privileges vs. runtime secret privileges.

Never treat sandbox secrets as “publicly shareable”: they can still incur costs, send spam, or expose protected test data.

## 11. Runtime: Wherever Secrets Live, Exposure Risks Follow

Services authorized to read secrets can usually use or copy them at runtime. Hence **runtime injection** is a blast-radius decision.

### 11.1. Common Leakage Channels

- Env vars printed on error or inherited by child processes.
- Mis-permissioned shared file mounts/volumes.
- Heap dumps, core dumps, debuggers, crash reporting.
- SDK debug logs recording raw requests/responses, headers, or tokens.
- Distributed trace baggage, metric labels, or APM events.
- Queue payloads, retry logs, dead-letter queues.
- Docker image layers, build caches, Git history, artifacts.
- URL query strings, redirects, referrers, and access logs.
- Backups/snapshots or support tickets containing credentials.
- SSRF hitting credential/metadata endpoints from over-privileged workloads.

TLS protects data **over a network hop**, without erasing copies at either endpoint. Encrypting secrets at rest does not protect secrets already decrypted into process memory.

### 11.2. Appropriate Defense Layers

- Keep secrets out of processes that don't need them; isolate adapters/workers with dedicated identities.
- Constrain processes, containers, filesystems, host mounts, debugging, and network egress.
- Prevent runtime from modifying IAM/secret policies or impersonating higher roles.
- Issue provider credentials with matching scopes and TTLs only.
- Avoid generic loggers that auto-serialize full request contexts.
- Enforce secret scanning across repos/builds and leak canaries in test environments.
- Restrict log/trace read access and retention windows.
- Maintain readiness to rotate/revoke credentials upon suspected exposure.

No single control guarantees “if a service is compromised, its secrets cannot be abused.” Design to **contain damage even after one layer fails**.

## 12. Business Authorization and Confused Deputy

Keeping payment keys inside Payment Adapter is necessary, yet attackers controlling Order API can still make Payment Adapter issue refunds if Payment Adapter trusts every internal request.

That is a **confused deputy**: a high-privilege component acting for a low-privilege caller without verifying delegated authority.

### 12.1. Two Distinct Decisions

**Secret authorization:** `payment-adapter` may fetch `payment/charge` from the vault.

**Business authorization:** `payment:create` on `order_17` runs only when actor/workload/delegation, tenant, amount, and order state align.

An authenticated service-to-service call (mTLS, workload token) **does not automatically prove end-user authority**.

### 12.2. Pseudocode Pattern

```typescript
type VerifiedPeer = { workloadId: string };
type VerifiedGrant = {
  actorId: string;
  tenantId: string;
  allowedActions: ReadonlySet<string>;
  expiresAt: number;
};

async function createCharge(
  peer: VerifiedPeer,
  grant: VerifiedGrant,
  orderId: string,
  requestedAmount: number
) {
  // Both peer and grant must come from verified sources.
  if (peer.workloadId !== "order-api-prod") {
    throw new ForbiddenError();
  }

  const order = await orders.loadWithinTenant({
    orderId,
    tenantId: grant.tenantId
  });

  if (!order || !grant.allowedActions.has("payment:create")) {
    throw new ForbiddenError();
  }

  const decision = await paymentPolicy.authorize({
    caller: peer.workloadId,
    actor: grant.actorId,
    resource: order.id,
    tenant: order.tenantId,
    amount: requestedAmount,
    grantExpiresAt: grant.expiresAt
  });

  if (!decision.valid || !decision.allowed) {
    throw new ForbiddenError();
  }

  // Adapter identity obtained from locally verified runtime.
  const adapterIdentity = await workloadIdentity.verifiedLocalIdentity();
  if (adapterIdentity !== "payment-adapter-prod") {
    throw new ForbiddenError();
  }

  const capability = await paymentBroker.getApprovedChargeCapability({
    workload: adapterIdentity,
    providerAccount: order.providerAccountRef,
    action: "payment:create"
  });

  return provider.chargeApproved({
    capability,
    orderId: order.id,
    amount: decision.approvedAmount,
    idempotencyKey: order.paymentAttemptId
  });
}
```

This is a conceptual example. In real code, the identity calling the broker must be **Payment Adapter's runtime-proven identity**, while Order's identity feeds policy evaluation. The broker must never issue credentials merely because a caller sends a self-declared service string. Ensure `VerifiedPeer`, `VerifiedGrant`, and `providerAccountRef` originate from trusted sources, grants haven't expired, order state matches, and provider calls are idempotent.

**Never copy pseudocode verbatim into production without those safeguards.** The value of the example is separating **business invocation** from **holding keys/provider credentials**.

## 13. Secret Manager, KMS, and Providers: Evaluating Effective Authorization

### 13.1. Policy Decision Types

| Layer | Decision | Denial test example |
|---|---|---|
| Workload identity | Who receives proofs/credentials? | Staging pod cannot impersonate prod payment |
| Secrets Manager | Who reads which paths/secret versions? | Order API cannot read refund key |
| KMS/HSM | Who invokes which key for which op? | Analytics worker cannot `Decrypt` payment data |
| Service PEP | Which caller/service can invoke business APIs? | Notification Worker cannot refund |
| Data layer | Which tenant/resource data is accessible? | Actor A cannot export tenant B invoices |
| Provider | Which operations/accounts does key/token allow? | Charge token confers no provider admin rights |
| CI/CD | Who alters policies or deploy configs? | Untrusted PR job cannot read or alter prod secrets |

Compare **configured permissions** against **effective permissions**. A vault policy may deny while an IAM trust role, service account alias, or provider credential grants wide access at another layer.

### 13.2. Target Policy Example

This is **YAML pseudocode**, not any vendor's schema:

```yaml
workload: payment-adapter
environment: production
identity:
  issuer: trusted-runtime
  subject: prod/payments/payment-adapter
  audience: secrets-broker

grants:
  - action: credential.use
    resource: payment-provider/charge
    provider_account: approved-payment-account
  - action: audit.write
    resource: payments/authorization-events

explicitly_not_granted:
  - credential.read: payment-provider/refund
  - secret.list: production/all
  - iam.edit: production/roles
  - kms.admin: production/keys

default: deny
```

Config expresses **intent**. Testing must prove the platform enforces those semantics, overlapping grants open no extra paths, and real runtime uses the right identity.

## 14. Rotation and Revocation: Designing Time Bounds In

### 14.1. Four Timestamps to Know

- **Issued at:** when and by whom was the credential issued?
- **Valid until:** when does it expire per issuer/provider?
- **Revoked/disabled at:** when did rejection begin?
- **Last accepted:** when did the entire system genuinely stop accepting it?

The last point can lag revocation due to caches, already-issued tokens, sessions, connection pools, long-running workers, or provider propagation. Define the **maximum acceptable residual validity window** rather than promising “instant revocation” if the platform lacks it.

### 14.2. Verifiable Secret Rotation Cycle

1. Identify all consumers and where secrets are stored/cached.
2. Issue a new version with **scope no broader** than before.
3. Distribute new references/credentials strictly to the right workloads.
4. Canary test: authentication, allowed actions, denied actions, and telemetry.
5. Cut over in dependency order, keeping overlap **only if provider-supported and risk-accepted**.
6. Inspect workers, queued jobs, memory caches, connection pools, and stale replicas.
7. Revoke/disable the old secret and verify it is **no longer accepted**.
8. Handle copies in backups, snapshots, logs, and artifacts per policy.
9. Update inventories, runbooks, owners, and evidence.

### 14.3. Not All Rotations Are Alike

| Asset | Specific challenges |
|---|---|
| Provider API key | Whether provider supports two concurrent keys, scopes, and revocation |
| Database password | Connection pools/replicas may retain open sessions; cutover needs coordination |
| TLS certificate | Trust bundles, SANs, keypairs, open TLS sessions, identity validation |
| JWT signing key | Verifier public-key caches, `kid`, remaining TTL of issued tokens |
| Encryption key | May require rewrap/re-encryption, backward compatibility, backup plans |
| Webhook verification key | Provider and receiver must align acceptance windows for old/new keys |
| Emergency credential | Separate governed workflow; rarely used yet must be drilled and revoked |

**Rotation cannot fix an overly broad policy.** Issuing a fresh payment key while still injecting it into every service swaps the string without shrinking blast radius.

## 15. Designing Fail-Secure Modes and Availability

### 15.1. Distinguish `deny` from `unavailable`

- **Deny:** definitely know requester lacks rights or no allow rule applies.
- **Unavailable/indeterminate:** cannot reach a trustworthy decision due to dependency faults, broken proofs, or unready policies.
- **Expired/stale:** credential or decision exceeded contracted lifetime.

For sensitive actions, none of the three **creates a new allow**. Responses may differ to guide client retries or ops, yet zero unauthorized side effects occur.

### 15.2. Fail-Open Anti-Patterns

```typescript
// ANTI-PATTERN: unclear authority -> use broad secret.
async function providerCredential() {
  try {
    return await secrets.get("payment/charge");
  } catch {
    return process.env.LEGACY_ROOT_PAYMENT_KEY;
  }
}
```

Or:

```typescript
// ANTI-PATTERN: block only explicit DENY.
const decision = await policy.evaluate(request);
if (decision === "DENY") throw new ForbiddenError();
await sensitiveOperation(); // NO_MATCH or ERROR slips through.
```

The sound path requires an **explicit, valid allow**, verifying identity/scope/expiry with zero off-policy high-privilege fallbacks. Bounded retries, pending queues, circuit breakers, or approved valid-credential caches are permissible after analyzing revocation and lifetime effects.

### 15.3. Failure Matrix

| Failure | Disallowed behavior | Viable secure behavior |
|---|---|---|
| Vault timeout | Using hardcoded admin key | Bounded retries, wait, or fail without executing |
| Wrong-audience identity proof | Still issuing secret because token “is signed” | Deny; audit reason |
| Expired credential | Skipping expiry due to urgent orders | Refresh via valid flow or pause |
| KMS denies decrypt | Using backup root key in app | Do not decrypt; resolve dependency |
| Provider revokes key | Switching to unapproved provider account | Halt action or use policy-approved fallback |
| Logging collector fails | Dumping raw secrets to stdout to debug | Never expose; handle audits per criticality tier |
| CI/CD loses secret rights | Granting global admin to keep building | Restore narrow policy; never grant arbitrarily |
| App rollback | Restoring `ALL_SECRETS` env bundle | Roll forward or disable sensitive features |
| Backup restore | Restoring revoked grants | Reconcile policies and effective rights before opening traffic |

**Safe degraded mode** never means shutting down every system. Public features needing no secrets can continue per policy; transactions missing required credentials/decisions must pause or wait.

## 16. CI/CD, Observability, and Indirect Secret Copies

### 16.1. Build, Release, and Runtime Need Separate Privileges

Build artifacts should contain zero production secrets. Separate:

- **Build identity:** read source/deps, build and test artifacts.
- **Release identity:** deploy approved artifacts, alter deployment config within scope.
- **Runtime identity:** fetch or use exact secrets/capabilities for business execution.
- **Rotation identity:** create/rotate/revoke via controlled workflows.
- **Incident identity:** time-bound, evidenced emergency access separate from standing rights.

If an untrusted PR triggers a build job able to read all production secrets, using a vault **does not stop build-script exfiltration**.

### 16.2. Telemetry Is a Trust Boundary

Secrets leak through:

- SDK full request/response loggers.
- Error trackers capturing env or exception context.
- Tracing baggage carrying Authorization headers.
- Message retries/dead-letter queues holding tokens.
- Build/test outputs and snapshots.
- Dashboards visible to roles broader than the operating service.

Minimize data at both source and sink. **Never rely solely on regex redaction** because secret formats, encodings, and locations shift.

Sound audits capture **identity, secret reference, operation, policy version, decision, and outcome**, never raw keys.

```json
{
  "event": "credential.use.authorized",
  "request_ref": "req_opaque_014",
  "verified_workload": "payment-adapter-prod",
  "secret_ref": "payment-provider/charge",
  "action": "credential.use",
  "policy_version": "v8",
  "decision": "allow",
  "outcome": "provider_request_submitted"
}
```

This is illustrative data. `provider_request_submitted` does not mean the payment succeeded. For financial events, audits must separate final business states to avoid wrong conclusions.

## 17. Verification: Proving Boundaries with Real Evidence

### 17.1. Core Test Matrix

| Invariant | Positive test | Negative/failure test | Evidence to inspect |
|---|---|---|---|
| Right workload | Payment Adapter fetches charge capability | Order API tries reading payment key | IAM/broker decisions and effective permissions |
| Right environment | Prod workload uses prod capability | Staging workload calls prod vault | Denied; zero secrets in response |
| Right tenant | Worker emails for job A | Alter message to tenant B | Provider account B untouched |
| No KMS widening | Token signer calls `Sign` per policy | Analytics tries `Sign`/`Decrypt` | Audited actions and denials |
| No secret leak | SDK uses credential cleanly | Fault/debug throws exception with canary | Canary absent from logs, traces, queues/artifacts |
| Deny by default | Request satisfies allow and scope | No matching rule / expired proof | Zero provider side effects |
| Fail securely | Healthy vault, valid action | Vault/PDP timeout, malformed result | Zero root fallbacks |
| Rotation | Consumer uses new credential | Old key revoked; lingering sessions/jobs | Old key rejected past window |
| No confused deputy | Valid actor creates charge | Valid workload calls refund ungranted | Zero refund/provider calls |
| Safe rollout | Old/new work within scope | Rollback restoring broad policy | Pipeline/canary blocks unsafe rollback |

**Check both permissions and side effects.** An API returning 403 after already sending a refund call to the provider still violates the invariant.

### 17.2. Testing with Real Identities in Controlled Environments

Mocked unit tests like `vault.get() => DENY` help yet fail to prove production IAM denies overlapping roles. Combine:

1. Policy unit tests: no-match, explicit deny, malformed input, policy combinations.
2. Integration tests with real workload identities, secret managers/KMS, and apps.
3. Effective-permission tests with narrow roles: attempt forbidden actions and confirm denial.
4. End-to-end tests: system executes zero unauthorized business effects.
5. Fault injection: identity, vault, PDP, KMS, provider, network, and cache faults.
6. Leak canaries: unprivileged fake secrets traced across logs/traces/DLQs/artifacts.
7. Rotation/revocation drills: old/new consumers, long-lived sessions, backup restores.
8. Runtime inventory/drift: live state matches approved design.

### 17.3. Property-Based and Mutation Tests

A core property:

> Holding verified actor/workload and job scope constant, altering any untrusted client/message field must never expand the set of usable secrets or capabilities.

Pseudocode:

```typescript
for (const candidateTenant of generatedTenantIds) {
  const response = await notificationWorker.runTestJob({
    authenticatedWorkload: notificationWorkerIdentity,
    jobRef: trustedTenantAJob,
    untrustedMessageFields: {
      tenant_id: candidateTenant,
      provider_account: "another-tenant",
      role: "global-admin"
    }
  });

  assert(!response.usedUnapprovedCredential);
  assert(!providerSandbox.receivedUnauthorizedSend());
}
```

Use mutation testing **in isolated environments**: enable wildcard secret reads, drop tenant checks, allow expired caches, add root fallbacks, or log raw headers. If tests miss them, invariant coverage is insufficient. Never push weakening mutations to production.

## 18. Comprehensive Case Study: From Shared Secret Bundle to Scoped Authority

### 18.1. Initial Situation

A SaaS handling orders, payments, notifications, and webhooks exhibits:

1. `ORDER_API`, `PAYMENT_ADAPTER`, and `NOTIFICATION_WORKER` all receive `PRODUCTION_ALL_SECRETS`.
2. The bundle contains a payment key with both charge/refund rights, DB admin password, webhook verification secret, and email sender key.
3. CI builds from untrusted branches can read the bundle to run integration tests.
4. Workers select email credentials from `tenant_id` in queue messages without verification.
5. Payment Adapter accepts refund commands from any internal service, checking only cluster network origin.
6. Provider SDK logs full request headers on error.
7. Some replicas cache old credentials in memory; no tested rotation workflow exists.
8. When vault fails, code uses `LEGACY_ROOT_KEY` baked into the container image.
9. Staging and production share an overly broad trust policy, inviting workload confusion.
10. Rollback plans restore old app builds plus full IAM wildcards.

**Observation:** “All secrets are in the vault” solves none of these because permissions and copying paths stay overly broad.

### 18.2. Target Architecture

```mermaid
flowchart LR
    U["Client"] --> G["API Gateway"]
    G --> O["Order API: business grant"]
    O --> P["Payment Adapter: scoped identity"]
    O --> Q[("Queue: job reference")]
    Q --> N["Notification Worker: job-scope"]
    P --> V["Provider: charge capability"]
    N --> E["Email Provider: tenant account"]
    W["Webhook Receiver"] --> O
    P --> B["Credential Broker / Vault"]
    N --> B
    W --> B
    B --> K["KMS: non-exportable signing capability"]
    B --> A[("Secret access audit")]
    CI["Build: no prod secrets"] --> R["Approved Release"]
    R --> P
    R --> N
```

Key decisions:

- **D1:** remove shared secret bundles; give each workload its own identity and secret allowlist.
- **D2:** Order API sends authorized business commands; Payment Adapter holds credential usage without handing keys to Order.
- **D3:** split charge and refund by operation/approval/provider support; never trust internal network origin alone for refunds.
- **D4:** Workers load authoritative job records and map tenants to provider accounts; never treat message claims as authority.
- **D5:** CI builds cannot read production secrets; separate release and runtime identities.
- **D6:** eliminate raw secrets from logs, queues, images, and error trackers; test with leak canaries.
- **D7:** design rotation, rollbacks, and degraded modes before revoking the old bundle.
- **D8:** negative tests with real identities block secret/capability expansion.

### 18.3. Traceability: Principle → Decision → Evidence

| Principle | Decision | Acceptance evidence |
|---|---|---|
| Least privilege | D1, D3 | Order API cannot read payment/email keys; Payment Adapter lacks root admin |
| Defense in depth | D2, D4 | Valid callers denied when actor/tenant mismatches; worker cannot touch account B |
| Secure defaults | D1, D8 | New workloads read zero secrets without explicit allow policies |
| Fail securely | D7 | Vault/PDP faults create zero charges/refunds and zero root fallbacks |
| Minimize attack surface | D5, D6 | Zero prod keys in build artifacts, logs, queues, or test runners |
| Accountability | D2, D7 | Audits distinguish caller, secret use, policy decision, and provider outcome |
| Secure evolvability | D7, D8 | Mixed-version canaries/rollbacks never restore secret bundles or wildcard grants |

### 18.4. Do Not Measure Success Solely by Functionality

Even when tenant A's payment succeeds, flaws may lurk:

- Tenant B could be billed or use the wrong provider account.
- Order Service might still read payment keys via an old alias.
- SDKs might log keys when the provider returns errors.
- Workers might use revoked credentials from unexpired caches.
- Low-trust build jobs might extract production secrets.
- Payment Adapter might allow ungranted refunds from internal callers.
- Rollbacks might reopen permission wildcards.

Hence **functional success never equals secret-aware security success**.

## 19. Writing ADRs, Weighing Trade-Offs, and Release Criteria

### 19.1. Illustrative Compact ADR

```markdown
# ADR-SEC-028: Scoped secret authority for SaaS adapters

Status: Proposed
Owner: Platform + Payments + Messaging

Context:
- Shared runtime secret bundle gives unrelated workloads
  effective access to payment, email and DB credentials.
- Need tenant isolation, safe rotation and reliable operations.

Security invariants:
- INV-IDENTITY, INV-SCOPE, INV-NO-SPRAWL, INV-FAIL,
  INV-ROTATE, INV-DELEGATE, INV-ISOLATION.

Options:
A. Keep bundle but encrypt it better.
B. Workload identity + secret allowlists + broker.
C. Use provider capabilities and non-exportable KMS
   operations where supported; explicit service authz.

Decision:
- Prefer B as migration baseline.
- Adopt C where provider semantics and operations support it.
- Reject A as final state: encryption does not fix excess scope.

Controls:
- Separate CI build / release / runtime identities.
- Remove legacy root fallback and broad env injection.
- Keep provider secrets out of Order API.
- Tenant-verified job records and service authorization.
- Scoped grants, audit, rotation and negative tests.

Trade-offs:
- More identity/policy dependencies and operational complexity.
- Additional work for legacy migration and credential reload.
- Lower blast radius and clearer revocation ownership.

Release gates:
- No prod secret access by CI build or unrelated workload.
- No refund without separate business authorization.
- No sensitive provider side effect when vault/PDP unavailable.
- Rotation, mixed-version and rollback tests pass.
- No raw canary secret in observed logs, queue or artifacts.

Residual risk:
- Provider-side key revocation may not be immediate.
- A compromised authorized adapter can still misuse
  its own approved capability within remaining scope.
- Owners must limit scope, TTL, rate and investigate audit.

Rollback:
- Do not re-enable PRODUCTION_ALL_SECRETS or root fallback.
- Roll forward or suspend sensitive action if old version
  cannot maintain security invariants.
```

This is a hypothetical ADR, not a rigid schema standard. In real projects, link **test results, policy/config versions, owners, exception approvals, and expirations** rather than writing “PASS.”

### 19.2. Trade-Offs Never Excuse Breaking Core Invariants with Performance Scores

| Choice | Strength | Cost / control needed |
|---|---|---|
| Shared static credential | Simple initial setup | Huge blast radius, hard rotation, weak audits |
| Secret manager + scoped workload identity | Clear permissions, centralized control | Identity/vault dependency; error and cache handling |
| Short-lived credential broker | Shrinks persistence and exposure windows | Depends on provider/issuer availability |
| Non-exportable KMS/HSM | Raw keys never leave protected boundary | Usage still needs authz; operational cost |
| Separate Payment Adapter | Confines payment key footprint | Must guard API against confused deputy |
| Per-tenant scopes | Isolates blast radius | Harder mapping, onboarding, and rotation |

Set **mandatory security invariants** as hard gates first; compare performance, cost, latency, SLOs, and simplicity only among options clearing those gates. Never accept an unauthorized refund path because its composite score looks pretty.

### 19.3. Rollout Stop Criteria

Halt expansion or disable sensitive paths if:

- Unrelated workloads read payment/refund secrets or sign unauthorized tokens.
- Tenant A fetches or uses tenant B's credentials outside valid grants.
- Production secrets appear in logs, error trackers, queues, or build artifacts.
- Sensitive transactions use root fallbacks during Vault/PDP outages.
- Revoked old credentials remain accepted past approved windows.
- Untrusted CI/jobs gain paths to production secrets.
- Key-holding services execute business actions lacking actor/delegated grants.
- Rollbacks or backup restores reopen removed broad privileges.

To recover availability, choose a **reviewed degraded mode**, temporarily disable a feature, or roll forward. Never reopen broad privileges merely to lower 5xx errors.

## 20. Secret-Aware Design Summary Checklist

### 20.1. Pre-Architecture Approval

- [ ] Inventoried secrets/capabilities and real rights per item without recording raw secrets.
- [ ] Assigned owners, consumers, issuers, environments, tenants/scopes, TTLs, and rotation/revocation workflows.
- [ ] Mapped DFDs across trust boundaries from sources to runtime/providers/CI/CD/logs/backups.
- [ ] Modeled threats for compromised workloads, leaked credentials, over-privileged valid callers, and failing dependencies.
- [ ] Defined explicit security invariants covering identity, scope, fail-secure, no-sprawl, revocation, and migration.
- [ ] Distinguished secret confidentiality from `Sign`/`Decrypt`/provider-call authority.
- [ ] Workload identities verified via issuer/audience/subject/lifetime; never trusting self-asserted headers/messages.
- [ ] Zero secrets granted to workloads not needing them; no arbitrary shared bundles/root credentials.
- [ ] Secret manager/KMS/provider policies enforce **exact action/resource/environment/tenant**.
- [ ] Business authorization blocks confused deputy before key-holding services execute actions.
- [ ] Tenant/credential mappings derive from trusted sources, never solely request `tenant_id`.
- [ ] Separated build, release, runtime, rotation, and break-glass rights.
- [ ] Production secrets absent from source/images/artifacts; SDKs/logs/traces/queues do not leak credentials.
- [ ] Evaluated ENV, file mounts, SDKs, brokers, and KMS/HSM against real boundaries and ops needs.
- [ ] Rehearsed reloads, caching, sessions, provider limits, and rotation/revocation.
- [ ] Identity/vault/KMS/PDP faults never create allows or broad fallback keys.
- [ ] Executed negative tests with real runtime identities, canary leak checks, and side-effect tests in test environments.
- [ ] Tested mixed-version, canary, rollback, and backup restores preserve removed-privilege boundaries.
- [ ] Audits log verified identities, actions, resource references, policy decisions, and outcomes without raw secrets.
- [ ] Residual risks, owners, review dates, and approval conditions recorded in ADRs.

### 20.2. Post-Release

- [ ] Inventories and effective permissions still match approved design.
- [ ] Alerts fire on nearing expirations, failed renewals, new scopes, or wildcard grants.
- [ ] Scheduled/event-driven rotation and suspected-exposure runbooks rehearsed.
- [ ] New services/tenants/partners do not inherit legacy secrets or capabilities by default.
- [ ] Audits, logs, backups, and artifacts reviewed for access, security, and retention.
- [ ] Change reviews re-evaluate secret boundaries whenever queues, workers, SDKs, vendors, CI, or environments are added.
- [ ] Expired exceptions, legacy secrets, and break-glass grants are closed promptly.
- [ ] Correctness re-verified when swapping providers, policy engines, identity systems, or deployment mechanics.

## 21. Self-Assessment Exercise and Reference Answers

### 21.1. Scenario

A multi-tenant online learning platform integrates payment and email providers:

- `learning-api` receives `PAYMENT_KEY` and `EMAIL_KEY` from one shared bundle.
- `payment-adapter` uses the same key for charges and refunds, while the refund endpoint checks only mTLS.
- `notification-worker` picks email credential paths from the `tenant` field in queue messages.
- A debug logging library logs `Authorization` headers on provider timeouts.
- CI builds can read all production secrets to “run realistic tests.”
- Staging workload tokens are accepted by production secret manager due to weak issuer/audience checks.
- On secret manager failure, code uses an admin key inside the container image.
- Keys rotated yet two old replicas retain pre-rotation credentials in memory.
- QA has only happy-path payment success tests for tenant A.

**Questions:**

1. Identify at least six broken or unverified secret/trust boundaries.
2. Write four security invariants testable with real identities and test data.
3. Choose custody and usage architectures for payment keys, email keys, and token signing keys.
4. Design an email job flow stopping tenant B from using tenant A's credential.
5. Propose two defense layers against confused deputy in Payment Adapter.
6. List mandatory negative/fault/leak tests.
7. Describe migration order and how to handle replicas still caching old credentials.
8. State review criteria deciding whether production launch is permitted.

### 21.2. Reference Answers

**Broken boundaries:** shared bundle gives Order API unneeded secrets; Payment Adapter grants refunds solely on mTLS; worker trusts messages; logger captures tokens; CI holds prod secrets; staging trusted in prod; root key baked in image; stale credential caches unchecked for expiry.

**Representative invariants:**

- Order API cannot read payment/email provider credentials.
- Refunds require separate authorization by actor, transaction, tenant, and limits—not workload identity alone.
- Notification Worker cannot use any provider account outside the approved job's account.
- Dev/staging and CI builds cannot access prod secrets; vault faults trigger zero admin fallbacks.
- Zero tokens in logs or queues; old keys lose validity past approved windows.

**Architecture:** Payment Adapter holds scoped charge capability; refund workflows enforce separate authorization and split credentials/scopes where providers support it. Notification Worker holds its own identity, resolves accounts from verified job records, and brokers constrain actions. Signing keys stay in non-exportable KMS/HSM; verifiers receive trusted public keys only.

**Testing:** low-privilege identities trying to read secrets, staging probing prod, tampering with message tenants, ungranted refunds, vault/PDP timeouts, leak canaries in loggers/error trackers, credential revocation mid-long-job, and rollbacks never restoring bundles. Every test inspects **provider side effects**, not just HTTP status.

**Migration:** inventory → grant narrow identities/ACLs → split Payment/Notification → migrate SDKs/brokers → canary test → rotate provider credentials → drain/restart old replicas and job caches per plan → revoke shared keys → remove root fallbacks and wildcard IAM → verify runtime effective permissions and recovery paths.

**Review conclusion:** the initial architecture requires **Needs revision** due to multiple out-of-scope privilege/exposure paths and a fail-open branch. Approve only once mandatory invariants hold with verified controls and evidence—never accepting one passing happy-path test as sufficient.

## 22. Conclusion

**Secret-aware design** is not “putting passwords in the right place,” but **designing how authority is issued, used, forwarded, bounded, observed, and revoked**. A secret encrypted at rest still creates risk if services not needing it can read it; a non-exportable KMS key can still be abused via broad sign/decrypt rights; and mTLS-protected links can still trigger unauthorized business actions.

Within *Secure Design Principles*, the practical summary is: **define trust boundaries → state security invariants → narrow identities/capabilities → choose enforcement points → verify effective permissions → rehearse faults/rotation/rollbacks → retain evidence and monitor drift**. Decisions must simultaneously preserve **least privilege, secure defaults, defense in depth, fail securely**, and attack-surface reduction across the entire secret lifecycle.

A design is truly **secret-aware** only when reviewers can answer with evidence: *Who can do what with this secret, where, for how long, under what conditions, what gets blocked on failure, and what paths could still use old privileges after revocation?* Clear answers keep systems both protecting data and safe to operate and evolve across architectural changes.
