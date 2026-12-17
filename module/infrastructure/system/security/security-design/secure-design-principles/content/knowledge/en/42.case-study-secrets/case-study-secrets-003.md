# Secret Access via Workload Identity

**Secret access via workload identity** is a system design approach in which a process, container, job, or service is issued a **verifiable machine identity (workload identity)** and uses that identity to request **only the secret access permissions it requires**, rather than packaging a shared, long-lived key into source code, images, or configuration files.

In this lesson, a **secret** is information that must be protected from unauthorized access, such as database credentials, signing keys, payment system API credentials, certificate private keys, or third-party service tokens. A **workload identity** is an identity bound to a specific compute entity; it may be proven via tokens issued by a trusted system, verified cloud identities, or appropriate certificates/workload attestation. **Identity does not automatically imply permission to read all secrets**: a sound system authenticates the workload and enforces authorization policies by principal, secret, action, environment, and context.

This is a **case study** in the **Case study secrets** chapter of the **Secure Design Principles** module. The lesson focuses on applying **least privilege, secure defaults, defense in depth, trust boundary enforcement, attack surface reduction, and fail-secure error handling** before deploying a new secret-access architecture.

> **Central principle:** a workload may receive secret access only after **its identity has been verified** and **policy permits the exact secret, exact action, and exact environment for the required lifetime**. When those conditions cannot be proven, the system must never fall back to a shared broad-privilege key.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish workload identity from user identity, static API keys, service accounts, and secret authorization.
2. Model trust boundaries across workloads, orchestrators, identity providers, token exchanges, secret managers, databases, and external services.
3. Design the flow **bootstrap identity → verify → authorize → retrieve/use secret → rotate/revoke → audit**.
4. Propose **least privilege** policies by service, namespace, environment, secret version, tenant, and operation.
5. Evaluate token audience, issuer, expiry, workload binding, network identity, and **confused deputy** risks.
6. Compare retrieving secrets directly via SDK, sidecar/agent, volume, CSI, and mediating broker.
7. Write tests simulating identity spoofing, wrong audience, expired tokens, replaced pods, secret manager failures, rotation, and credential leaks.
8. Build a migration plan away from static credentials, define Go/No-Go criteria, and write a runbook for compromised workload identities.

## 1. Case Study: Multi-Tenant Invoicing and Payments SaaS

**Hypothetical context:** the **LedgerFlow** platform serves multiple businesses. The system comprises the following services and workers:

| Workload | Function | Secrets actually needed |
|---|---|---|
| `api-gateway` | Receives HTTP requests, authenticates users, routes traffic | No payment or DB admin secrets needed |
| `invoice-api` | Reads and updates tenant invoices | Scoped DB credential with required permissions |
| `payment-worker` | Processes verified payment requests | Narrowly scoped payment provider credential |
| `report-worker` | Aggregates tenant reports | Scoped data/object read credential |
| `notification-worker` | Sends notifications | Email service credential; no payment key needed |
| `ops-migrator` | Controlled migrations | Temporary credential with dedicated scope and approval |

In the initial version, all workloads received environment variables:

```text
APP_SHARED_CLOUD_ACCESS_KEY=...
PAYMENT_PROVIDER_API_KEY=...
DB_ADMIN_PASSWORD=...
```

Every secret was copied across pipelines, images, and job runners. When `report-worker` was exploited via an uploaded-document parser, it could read the payment credential even though its job **had nothing to do with payments**. Instead of being confined to reporting, an attacker could abuse the broad credential across the payment domain.

The architecture team mandated: **stop sharing credentials across workloads**, and **workloads must prove their identity through infrastructure mechanisms before receiving secret read access**.

### 1.1. Required Outcomes

- `report-worker` cannot read `payment-worker` secrets, even if it knows the exact secret name/path.
- `payment-worker` cannot read DB admin credentials or production secrets of another environment.
- Pods/jobs running in another namespace cannot impersonate the payment service account.
- Secrets are not embedded in source code, images, commits, logs, traces, or message queues.
- New workloads read secrets only with an approved identity and policy; missing mappings never confer default access.
- Issued credentials carry appropriate lifetimes and scopes, supporting rotation/revocation and real auditing.
- When the identity provider or secret manager is unavailable, workloads never activate a full-privilege key fallback.

### 1.2. Initial Assumptions

The case study assumes a Kubernetes-style orchestrator, a configured trusted identity issuer, a secret manager, and a payment provider. YAML, JSON, and TypeScript examples **illustrate design**, not drop-in configs for a specific product. Cloud platforms differ in federation and policy semantics; verify actual behavior in your deployment target.

## 2. Workload Identity Is Not “Just a Renamed Secret”

A workload identity may be represented by:

- **Service account identity** bound to an authorized running Pod/job.
- **OIDC/JWT assertion** issued by a trusted issuer to the workload with checked `iss`, `sub`, `aud`, and lifetime.
- **Certificate identity** with a proper trust chain and issuance/rotation mechanism, such as mTLS workload identity.
- **Cloud workload identity** binding an orchestrator principal to a cloud identity/role via an approved trust configuration.

However, any certificate, token, or identity credential can be **stolen and reused within its scope** if the runtime environment is compromised. The security value comes from **verified issuance provenance, narrow scope, bounded TTL, binding controls, and replaceability/revocability**—not from claiming the token “isn’t a secret.”

### 2.1. Comparing Two Architectures

| Criterion | Static shared key | Workload identity + scoped access |
|---|---|---|
| Identity source | Anyone holding the key can call | Identity issued and verified per workload |
| Authorization | Often shared across many services | Each service/job has resource/action policies |
| Risk scope | Leaking one key can affect many workloads | Blast radius can be bounded per workload |
| Validity lifetime | Often long-lived, manual rotation | Assertions/sessions/capabilities can be short-lived |
| Credential delivery | Copied through configs/images/CI | Identity exchanged for scoped access via broker/secret manager |
| Revocation | Usually requires rotating keys across all consumers | Revoke trust/grants/secrets and halt new sessions; check live sessions |
| Auditing | One shared key obscures calling service | Verifiable principal/workload attribution |
| Remaining risks | Key copying, broad permissions | Compromised Pod/issuer/IAM, token theft, metadata SSRF, misconfiguration |

**Not all secrets disappear.** Workload identity solves **proving who is calling**; the application may still need a downstream secret such as an API key for a provider that does not yet support federation. In that case, the secret must be **delivered with the right scope, lifetime, version, channel, and revocation mechanism**, rather than statically copied to every workload.

### 2.2. Four Layers to Distinguish

1. **Workload authentication:** is this workload legitimately `payment-worker` deployed under policy?
2. **Secret authorization:** is this principal allowed to read `payment-provider/production/charge`?
3. **Downstream authorization:** what operations can the issued secret perform on the payment provider?
4. **Business authorization:** is the user/tenant or job authorized to execute **this specific payment**?

Receiving a valid secret **does not replace business authorization**. A worker permitted to call the payment provider must not create transactions for another tenant merely because it authenticated to the secret manager.

## 3. Assets and Threat Model

### 3.1. Assets to Protect

- Secret values, secret versions, sensitive metadata, and access policies.
- Keys/identity assertions used to request secrets; trust stores and issuer configurations.
- Service accounts, namespaces, Pod/job identities, cloud roles, and federation bindings.
- Tenant data, payment intents, invoice state, reports, and audit events.
- Secret manager/control plane: paths to create, modify, rotate, delete, grant, and alter policies.
- CI/CD pipelines, container runtimes/images, volumes, logs, crash dumps, and backups.

### 3.2. Assumed Attacker Profiles

| Scenario | Possible attacker capability | What must be prevented |
|---|---|---|
| RCE inside `report-worker` | Execute code with report workload rights | Reading payment secrets or admin credentials |
| Read access to logs/traces | Observe service telemetry | Obtaining bearer tokens, secrets, or signed URLs |
| Leaked workload token | Holds a potentially valid credential | Limiting to allowed `aud`/TTL/secrets; detecting and revoking per model |
| Forged queue producer | Injects messages/metadata | Altering workload identity or tenant authorization |
| Partner spoofing `X-Workload-Id` | Controls HTTP headers and payloads | Turning self-asserted fields into identity |
| Limited-privilege operator | Can edit parts of manifests/configs | Self-assigning out-of-scope cloud roles/secret permissions |
| Compromised build pipeline | Tampers with artifacts or CI secrets | Receiving production secrets simply because a build runs |
| Secret manager outage | Prevents fetching fresh credentials | Activating static admin keys or bypassing policies |

The model does not assume hypervisors, kernels, IdPs, or control planes are **invulnerable**. Those layers still require policy hardening, patching, privilege separation, change monitoring, and incident response plans.

### 3.3. LedgerFlow Security Invariants

**I1 — Provenance:** the secret manager accepts only verified identity proofs from approved issuers/trust chains; client-supplied claims never grant access.

**I2 — Least privilege:** `payment-worker` accesses only secrets for approved payment operations; `report-worker` cannot access payment secrets.

**I3 — Environment isolation:** test/staging identities cannot read production secrets; another namespace/workload cannot impersonate a production identity.

**I4 — Resource binding:** secret retrieval is bound to specific names/IDs/versions/operations or constrained prefixes, never the entire store.

**I5 — Safe failure:** without a valid assertion and decision, no secret is issued; errors never become Permit.

**I6 — Secret confidentiality:** tokens and secrets are never written raw into logs, traces, events, crash reports, or public artifacts.

**I7 — Lifecycle:** rotation, expiry, revocation, restarts, session caches, and failovers never resurrect invalidated credentials.

**I8 — Business boundary:** a workload holding a payment secret cannot execute a payment if the job/tenant/business state is unauthorized.

**I9 — Auditability:** all permission/secret requests and critical policy changes produce contract-compliant evidence of actor/workload, decision, resource, and outcome without recording secret values.

## 4. Legacy Architecture: Static Keys Spreading Beyond Trust Boundaries

```mermaid
flowchart TD
    CICD["CI/CD with static shared keys"] --> ENV["Image / Config / Env injection"]
    ENV --> API["invoice-api"]
    ENV --> PAY["payment-worker"]
    ENV --> REP["report-worker"]
    ENV --> NOTIF["notification-worker"]
    PAY --> PROVIDER["Payment provider"]
    REP --> DATA[("Reports / Tenant Data")]
    API --> DB[("Database")]
    COMP["Compromised report-worker"] -. "Reads shared credential" .-> REP
    REP -. "Credential can be abused outside report scope" .-> PROVIDER
```

Primary flaws:

1. **Secrets are distributed ahead of need** and persist in many places.
2. **Caller identity is undifferentiated**: one shared API key represents multiple services.
3. **Downstream permissions are overly broad**: the key can charge, refund, and read data rather than a single action.
4. **Rotation causes downtime** if any consumer is missed.
5. **Weak auditing**: the provider sees only a shared key, obscuring the originating service/job.
6. **Large exposure surface**: images, env, process inspection, CI outputs, debug logs, crash dumps, and backups.

### 4.1. Insufficient Measures

**Encrypting environment variables in the repository** helps protect data at rest, but if secrets are decrypted and broadly injected at runtime, a compromised workload can still read them. **Placing secrets into Kubernetes Secrets** does not automatically enforce per-secret scoping or eliminate exposure to any Pod allowed to mount them. **Using Vault or a cloud secret manager** while granting a global read account to all workloads still fails least privilege.

## 5. Target Architecture: Prove Identity First, Authorize Second

```mermaid
flowchart TD
    OP["Trusted Orchestrator / Identity Issuer"] -->|"Bound workload assertion"| PAY["payment-worker"]
    OP -->|"Different workload assertion"| REP["report-worker"]
    PAY -->|"Assertion + requested secret reference"| EX["STS / Identity Broker"]
    REP -->|"Assertion + requested secret reference"| EX
    EX --> VERIFY["Verify issuer, audience, signature, subject, expiry"]
    VERIFY --> POLICY["Policy: principal + environment + resource + action"]
    POLICY -->|"Permit only"| SM["Secret Manager / Dynamic Credential Issuer"]
    POLICY -->|"Deny / Unknown"| DENY["No secret issued"]
    SM -->|"Scoped, time-limited access"| PAY
    SM -->|"Report-only grant"| REP
    PAY --> PP["Payment Provider"]
    REP --> DB[("Report Data")]
    EX --> AUD[("Protected Audit")]
    POLICY --> AUD
    SM --> AUD
```

The **STS/broker** flow illustrates one architectural choice; not every platform has a service with that exact name. Some workloads use direct OIDC federation with a secret manager/cloud STS; others go through an agent/sidecar or mediating broker. What is universal is that a **verifier and policy engine inside a trusted domain** make the authorization decision before any secret enters runtime.

### 5.1. Baseline Processing Flow

1. The scheduler launches `payment-worker` with the approved image, namespace, service account, and profile.
2. The workload obtains a short-lived identity assertion from an appropriate issuer.
3. The workload requests a specific secret or credential, sending the assertion over a protected channel.
4. The broker/STS/secret manager validates issuer, signature/trust chain, audience, subject, expiry, and supported bindings.
5. Policy determines whether the identity is permitted on that **specific secret** and requested action.
6. Only on Permit does the system issue access/secret with an appropriate TTL, scope, or lease.
7. The workload uses the secret in protected memory/files per design; downstream still enforces business actions.
8. Renewal/rotation, revocation, auditing, and secret cleanup follow lifecycle contracts.

### 5.2. Security Review Questions at Each Step

| Step | Security question |
|---|---|
| Deploy | Who can change the service account or attach roles to the workload? |
| Bootstrap | Who issues the assertion, and can it be copied/replayed? |
| Verify | Are `iss`, `aud`, `sub`, signature, lifetime, and key trust properly checked? |
| Authorize | Is scope derived from the verified identity or a workload-supplied field? |
| Issue | Does it grant only the exact secret/version/action/TTL or a global token? |
| Consume | Does the secret leak into logs, env, shared memory, or messages? |
| Renew | Does it refresh before expiry, bound errors, and reject revoked credentials? |
| Revoke | Is halting new sessions enough, and how long do existing sessions/downstream keys survive? |
| Audit | Can we prove who requested and received which grant without exposing secret values? |

## 6. Trust Boundaries: Identity, Policy, Data Plane, and Control Plane

### 6.1. Boundary Map

| Boundary | Data crossing | Authority | Risk |
|---|---|---|---|
| CI/CD → Orchestrator | Image digest, service account, runtime profile | Deployment policy/approval | Binding a strong identity to malicious code |
| Orchestrator → Workload | Projected token/certificate | Trusted issuer/binding | Token leaked or bound to wrong workload |
| Workload → STS/Broker | Assertion, secret ID, request context | Identity verifier | Spoofed claims, replay, wrong audience |
| STS/Broker → Policy | Verified principal and requested action/resource | IAM/PDP | Confused deputy, default allow |
| Broker → Secret Manager | Authorized resource access | Scoped service identity | Over-privileged broker bypassing policy |
| Secret Manager → Workload | Secret/version or leased credential | Authorized secret reader | Secret leak, excessive lifetime |
| Workload → Downstream | API credential or mTLS session | Downstream authn/authz | Over-privileged business operation |
| Audit plane | Actor/workload, resource reference, outcome | Protected collector/store | Token/secret leakage or missing evidence |

### 6.2. User Identity and Workload Identity Are Different Proofs

A user `alice` having permission to request a refund does not mean any running worker may issue refunds at will. Conversely, `payment-worker` having permission to read a payment credential does not prove **this specific refund request** was authorized by Alice or an appropriate approver.

Sensitive actions require **two decision layers**:

1. **Workload permission:** may this process use the payment capability?
2. **Business permission:** does the job carry a valid actor, tenant, amount, state, approval, and idempotency?

A **confused deputy** occurs when a high-privilege workload is steered into performing an action for an unauthorized caller. Brokers and domain services must bind requests to verified **principals, resources, operations, and approval evidence**, instead of trusting a `tenant_id` or `actor_id` in the payload.

## 7. Bootstrapping Workload Identity and Federation

### 7.1. Two Unavoidable Questions

- **Who proves who the workload is?** An identity issuer or certificate mechanism backed by infrastructure trust/attestation.
- **Who decides which secrets that identity may read?** Independent IAM/secret manager policies, never inferred from Pod names or caller-supplied labels.

### 7.2. General OIDC Federation Flow

```mermaid
sequenceDiagram
    autonumber
    participant K as Trusted Workload Issuer
    participant W as payment-worker
    participant STS as Trusted Token Exchange / STS
    participant SM as Secret Manager
    participant P as Payment Provider
    K-->>W: Short-lived workload assertion
    W->>STS: Assertion, intended audience, resource request
    STS->>STS: Verify issuer, signature, audience, subject, expiry
    STS->>STS: Evaluate identity-to-role trust conditions
    alt Valid and permitted
        STS-->>W: Scoped temporary access credential
        W->>SM: Request authorized payment secret
        SM->>SM: Verify role, resource and action policy
        SM-->>W: Permitted secret/version
        W->>P: Authorized payment operation
    else Invalid or unavailable
        STS-->>W: Denied/unavailable without credential
    end
```

**Distinguish clearly:** the workload assertion sent to STS is an exchange proof; the temporary access credential issued by STS **is not necessarily the payment provider secret**. If the provider accepts federated/workload identity directly, fetching a static provider key may be unnecessary. If the provider still requires a key, the secret manager distributes that key per policy.

### 7.3. Validating Identity Assertions

| Attribute | Verification goal | Common mistake |
|---|---|---|
| `iss` | Issuer in approved trust set | Trusting arbitrary issuers from token |
| Signature/key | Signature matches trusted key and algorithm allowlist | Accepting `alg=none` or arbitrary key URLs |
| `aud` | Assertion is intended for **this STS/broker** | Accepting tokens minted for another service |
| `sub`/workload attributes | Exact identity, authoritative namespace/service account/role | Over-broad patterns matching any service in namespace |
| `exp`/`nbf`/lifetime | Token is valid within permitted clock skew | Accepting expired tokens |
| Bound object/lease | Where supported by platform, bound to Pod/job/instance | Reusing tokens after workload replacement/termination |
| Trust policy | Role mapping configured on the receiving side | Relying solely on a caller-supplied service name |
| Channel/replay | TLS, restricted token storage; sender-binding when supported | Leaked bearer token replayed from elsewhere |

**Offline JWT verification does not automatically know that a Pod was deleted or a service account was revoked.** If near-real-time revocation is required, understand assertion lifetimes, STS session lengths, bound-object validation, or online checks supported by your platform. Never claim a short `exp` equals instant revocation.

## 8. Kubernetes Example: Dedicated Service Account and Projected Token

In an appropriate Kubernetes environment, you can provision a dedicated service account for `payment-worker` and explicitly project a token scoped to the secret broker's audience. Example:

```yaml
# Illustrative example: must be adapted for real cluster, issuer, broker, and policies.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payment-worker
  namespace: payments
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payment-worker
  namespace: payments
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payment-worker
  template:
    metadata:
      labels:
        app: payment-worker
    spec:
      serviceAccountName: payment-worker
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: worker
          image: registry.example.invalid/payment-worker@sha256:REPLACE_WITH_PINNED_DIGEST
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: workload-identity
              mountPath: /var/run/workload-identity
              readOnly: true
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
      volumes:
        - name: workload-identity
          projected:
            sources:
              - serviceAccountToken:
                  path: assertion.jwt
                  audience: "ledgerflow-secrets-broker"
                  expirationSeconds: 3600
```

Explanation of key details:

1. `automountServiceAccountToken: false` prevents default service account token mounting; the projected volume explicitly declares **an intentional token-delivery path**.
2. `audience` restricts where the token should be accepted; **the broker must actually verify the audience**.
3. `expirationSeconds` is a requested token lifetime, not an absolute guarantee across all issuers/clusters; runtime must handle rotation and re-read fresh tokens.
4. Having no default read permissions on the Kubernetes API is desirable for this worker; RBAC and admission policies still require independent verification.
5. The image digest is a placeholder; production must use real digests, provenance/scanning, and deployment controls.
6. Pod configuration **does not automatically grant cloud IAM or secret manager permissions**. Federation trust and principal-based secret policies must be configured on the receiving side.
7. Compromising a process inside the Pod lets an attacker read the current projected token. Short-lived tokens shrink the abuse window but **do not instantly block use of an already-stolen token**.
8. Pod `securityContext` **is insufficient** against deliberately adversarial workloads; enforce network, filesystem, runtime/host, and other controls per your threat model.

### 8.1. Separating Service Accounts by Responsibility

| Service account | Namespace / role | Type of secret to grant |
|---|---|---|
| `payment-worker` | payments / process payments | Scoped provider credential or dynamic session |
| `report-worker` | reports / generate reports | Scoped read-only reporting credential |
| `notification-worker` | notifications / send email | Mail provider credential, no payment access |
| `ops-migrator` | ops / approved migrations | Time-bound elevated grant, audit, and approval |

Do not assume distinct namespaces guarantee independent cloud roles if the receiving trust policy uses overly broad wildcards. **The principal-binding policy at the STS/secret manager determines which tokens can be exchanged.**

## 9. Secret Authorization: Per-Workload Permissions, Not Just “Has Token”

Once the broker authenticates the identity, it must decide the **exact action on the exact resource**:

```text
Request:
  authenticated_workload: payments/payment-worker
  environment: production
  action: secret.read
  resource: payments/provider/charge-key
  requested_version: current

Policy result:
  PERMIT only if trust conditions and resource/action match
  DENY for reports/report-worker
  INDETERMINATE when identity/policy cannot be verified
```

### 9.1. Conceptual Policy Example

```json
{
  "policy_id": "ledgerflow-payment-secret-read-v3",
  "effect": "Permit",
  "principal": {
    "issuer": "approved-workload-issuer",
    "namespace": "payments",
    "service_account": "payment-worker",
    "environment": "production"
  },
  "actions": ["secret.read"],
  "resources": [
    "payments/production/provider/charge-key"
  ],
  "constraints": {
    "allowed_versions": ["current"],
    "require_verified_workload": true,
    "maximum_grant_lifetime_seconds": 900
  }
}
```

This is an **illustrative policy**, not native syntax for AWS IAM, Google Cloud IAM, Azure, Vault, or any specific secret manager. Fields such as `namespace` and `environment` carry security meaning only when **derived from trusted evidence**, never from values arbitrarily supplied in a request body.

### 9.2. Preventing Accidental Wildcards

| Policy | Problem | Fix |
|---|---|---|
| `principal = "*"` | Any workload can request secrets | Bind exact workload identity/role |
| `resources = ["*"]` | Payment worker reads the entire vault | Bind specific secrets/paths |
| `namespace = "*"` | Other workloads can impersonate payment scope | Require authoritative namespace/account conditions |
| `environment = "*"` | Staging tokens can read prod | Separate trust/policies by environment |
| `actions = ["secret.*"]` | Includes read/write/delete/rotate unnecessarily | Grant only `secret.read` or narrow required actions |
| `expires = never` | Long-lived credential persistence | Enforce policy-defined TTLs/leases and renewals |

### 9.3. A Secret Name Is Input, Not Authority

If a caller sends `secret_name=payments/production/provider/charge-key`, the broker must still extract the **verified principal from the assertion** and evaluate permissions. Never infer read permission from knowing a secret path. Likewise, a URL containing a secret ID is not authorization proof.

## 10. Retrieving Secrets: Direct SDK, Broker, Sidecar, or Mounted File?

Each approach involves different costs and trust boundaries:

| Option | Pros | Risks to examine |
|---|---|---|
| **Direct SDK to secret manager** | Fewer intermediaries, can use native federation | SDK credential chains, network, IAM, and caching |
| **Mediating STS/broker** | Controls mappings/leases, supports non-federated providers | Broker becomes a critical trust boundary, confused deputy, outage impact |
| **Sidecar/agent** | Fetches/refreshes automatically and delivers locally | Shared Pod FS/process/network, agent permissions and logs |
| **CSI/mounted secret volume** | App only reads files, easy legacy integration | Secrets live on filesystem; sync/rotation semantics need verification |
| **Environment injection** | Simple for legacy apps | Easy to clone/read via env; no automatic refresh on rotation |
| **Dynamic database credential** | Issues scoped, TTL-bound user/session | Must manage connection pools/lease expiry/revocation |

**No single secret-injection method is optimal for all workloads.** Choose based on application capability, lifetime, filesystem permissions, secret manager features, rotation, volume behavior, and revocation needs. **Mounting files or using a sidecar does not make secrets invulnerable** once a process holding read access is compromised.

### 10.1. Handling Secrets After Retrieval

- Fetch secrets **only when needed** and keep them in the narrowest possible scope.
- Never pass secrets in queues/events or API responses, and never serialize them in exceptions.
- Prefer protected memory/filesystems with minimal read permissions; never share volumes across tenants.
- Never write secrets to temporary files, crash dumps, debug endpoints, shell history, or tracing tags.
- Enforce TLS/server verification when calling the secret manager and downstream services.
- Enforce TTLs/refresh and handle expiry/rotation; never cache indefinitely to “optimize latency.”
- Keep health endpoints from leaking secret details or credential chains.
- Constrain CI/CD and deploy service account rights; deploy permission does not mean permission to read production secrets.

## 11. Secret Lifecycle: Issuance, Rotation, Revocation, and Expiration

A short-lived workload identity token may still be exchanged for a secret **that is a long-lived API key**. Distinguish these two lifecycles:

```text
Workload identity assertion:
  issuer -> workload
  limited audience + lifetime

Federated / STS session:
  verifier -> workload
  scoped permission + expiration

Downstream secret:
  secret manager / provider -> workload
  secret version, external permissions, rotation policy

Business job authorization:
  principal + tenant + action + resource + state
  may have independent expiry/revocation semantics
```

### 11.1. Critical Lifecycle Checks

1. **Boot:** Pod starts before having a valid token/certificate → never use a full-privilege backup credential.
2. **Renew:** workload reads new assertions properly; STS sessions refresh within bounds.
3. **Rotate:** provider secret switches versions; workers adopt the appropriate version without logging secrets.
4. **Revoke workload:** Pod/SA/trust mapping removed → stop issuing new grants; evaluate already-issued live sessions separately.
5. **Revoke downstream secret:** key exposed → old provider key must be invalidated per provider support; deleting the Pod token alone may **be insufficient**.
6. **Failover:** switching to another region never degrades policies to wildcards or resurrects revoked keys.
7. **Shutdown:** cancel leases/sessions where supported, clean temp files/caches; avoid reusing Pods containing sensitive secrets inappropriately.

### 11.2. Safe Rotation

If the provider supports two active key versions during transition:

```mermaid
flowchart LR
    OLD["Current key K1"] --> NEW["Issue scoped key K2"]
    NEW --> VALID["Verify K2 with test operation"]
    VALID --> CUT["Switch authorized workers to K2"]
    CUT --> MON["Monitor usage and failure"]
    MON --> REV["Revoke K1 after safe cutover"]
    REV --> AUD["Audit and verify no stale key usage"]
```

When a **key has been compromised**, you may need **immediate emergency revocation** rather than extending a dual-key window to preserve availability. Procedures must distinguish planned rotation from incident revocation.

### 11.3. Leases and Expirations Do Not Equal Instant Revocation

Once an access token, mTLS certificate, secret copy, or provider session has been issued, deleting the source identity **does not automatically cancel every live downstream credential**. Understand real lifetimes, downstream revocation capabilities, workload credential caches, connection pools, token introspection, and propagation delays. This is mandatory in threat models and runbooks.

## 12. Illustrative Code: Accessing Secrets with Verified Identity

The example below separates the **application workflow** from the **trust logic** of a secret broker. This is **TypeScript pseudocode**, not a cloud-specific SDK, and is not runnable standalone.

### 12.1. Workload Requesting a Scoped Secret

```typescript
type SecretReference = {
  logicalName: "payment-provider-charge-key";
  environment: "production";
};

async function loadPaymentCredential(
  identitySource: TrustedWorkloadIdentitySource,
  broker: AuthenticatedSecretBrokerClient
): Promise<ProtectedSecretHandle> {
  // Identity source obtains an assertion from a configured trusted mechanism,
  // never forging a JWT with an app-chosen subject.
  const assertion = await identitySource.getAssertion({
    audience: "ledgerflow-secrets-broker"
  });

  const response = await broker.requestSecret({
    assertion,
    requestedSecret: {
      logicalName: "payment-provider-charge-key",
      environment: "production"
    }
  });

  if (response.outcome !== "PERMIT") {
    // Never fall back to env DB_ADMIN_PASSWORD or a shared cloud key.
    throw new SecretAccessUnavailableError(response.errorCode);
  }

  return response.protectedHandle;
}
```

**Purpose of `ProtectedSecretHandle`:** represents an interface limiting secret propagation/exposure. In real implementations, not every SDK offers non-exportable handles; applications may receive plaintext bytes in memory. Apply corresponding controls and **never claim raw values cannot be read by compromised code**.

### 12.2. Broker Verifying Identity and Secret Policy

```typescript
type WorkloadPrincipal = {
  issuer: string;
  subject: string;
  namespace: string;
  serviceAccount: string;
  environment: string;
};

async function grantSecretAccess(
  request: UntrustedSecretRequest,
  verifier: TrustedAssertionVerifier,
  policy: SecretPolicyEngine,
  vault: ScopedSecretReader,
  audit: TrustedAuditRecorder
): Promise<SecretAccessResult> {
  // Verifier checks signature, issuer, audience, lifetime,
  // subject, and platform-specific trust conditions.
  const principal: WorkloadPrincipal = await verifier.verify(
    request.assertion,
    { expectedAudience: "ledgerflow-secrets-broker" }
  );

  // Never treat request.namespace or request.principal as identity.
  const secret = normalizeRequestedSecret(request.requestedSecret);
  const decision = await policy.evaluate({
    principal,
    action: "secret.read",
    resource: secret
  });

  if (decision.effect !== "Permit") {
    await audit.recordSafeDecision({
      workloadRef: principal.subject,
      secretRef: secret.logicalId,
      outcome: decision.effect,
      reasonCode: decision.reasonCode
    });
    return { outcome: "DENY" };
  }

  const result = await vault.readWithScopedBrokerIdentity({
    resource: secret.logicalId,
    versionPolicy: "current"
  });
  await audit.recordSafeDecision({
    workloadRef: principal.subject,
    secretRef: secret.logicalId,
    outcome: "ISSUED",
    secretVersionRef: result.versionRef
  });

  return {
    outcome: "PERMIT",
    protectedHandle: result.protectedHandle
  };
}
```

**This code only illustrates the boundary and is not production-ready.** Handle verifier/policy/audit failures, broker compromise, versions/leases, atomic auditability, TLS/mTLS, rate limits, quotas, token replay, concurrency, and memory handling. In real code, **inability to verify policy** must result in **no secret issued**; avoid conflating system outages with Deny decisions when accurate investigation matters.

### 12.3. Caution Regarding Broker Privileges

A broker authorized to read the entire secret store to redistribute secrets to all workloads becomes a **major concentration of risk**. Apply one or more mitigations:

- Constrain broker policies tightly by principal/action/resource; never pass arbitrary secret names directly to a global read API.
- Segregate brokers by environment or secret sensitivity tier.
- Use provider IAM/resource policies as a **second enforcement layer** when supported.
- Never grant `secret.write/delete/rotate` if the broker only issues reads.
- Audit and alert on new grants, anomalous secret accesses, and trust policy modifications.
- Where appropriate, issue identity-scoped STS/sessions instead of letting a broker read and serve plaintext for all secrets.

## 13. Multi-Tenancy: Workload Identity Alone May Not Isolate Customer Data

In a SaaS platform, `payment-worker` may process payments for **multiple tenants**. Here, the identity `payments/payment-worker` identifies **which service is running**, not **which tenant owns the current job or who authorized it**.

### 13.1. Three Architectural Models

| Model | How workload identity is used | Required additions |
|---|---|---|
| **Shared worker pool** | One identity across multiple tenants | Per-job/resource business authorization, tenant isolation at data/provider layers |
| **Per-tenant worker identity** | Separate identities per tenant/pool | Per-tenant trust and IAM provisioning/cleanup; prevent self-assigned identities |
| **Job-specific capability** | Workload receives additional short-lived per-job grants | Broker verifies job/actor/tenant/action/TTL from authoritative sources |

Splitting workload identities per tenant shrinks blast radius but increases identity and policy management complexity. Conversely, a shared identity is not inherently flawed if **resource permissions and business jobs are properly enforced**; however, it widens impact if the workload is compromised.

### 13.2. Confused Deputy Anti-Pattern

```typescript
// UNSAFE: caller picks arbitrary tenant and secret.
async function executePaymentUnsafe(
  message: { tenantId: string; secretPath: string; amount: number }
) {
  const secret = await secrets.read(message.secretPath);
  return provider.charge(secret, message.tenantId, message.amount);
}
```

If an unprivileged producer can send `tenantId=beta` and `secretPath=payments/beta/key`, `payment-worker` exercises its high privileges on the caller's behalf. This can occur **even when the worker properly authenticated to the secret manager**.

### 13.3. Processing Pattern Based on Verified Job Records

```typescript
async function executeApprovedPayment(
  worker: VerifiedWorkloadPrincipal,
  jobId: string
) {
  const job = await jobStore.claimWithLease(jobId);
  if (!job) return;

  await requireWorkerMayProcessJob(worker, job);
  await requirePaymentIntentIsAuthorizedAndCurrent({
    tenantId: job.tenantId,
    actorId: job.actorId,
    paymentIntentId: job.paymentIntentId,
    amount: job.amount,
    version: job.version,
    expiresAt: job.expiresAt
  });

  const credential = await secretBroker.grantForVerifiedJob({
    worker,
    jobId: job.id,
    capabilityPurpose: "provider-charge"
  });
  await provider.chargeWithIdempotency({
    credential,
    paymentIntentId: job.paymentIntentId,
    amount: job.amount,
    key: job.idempotencyKey
  });
}
```

Pseudocode. Real contracts must address **partial commits, provider timeouts, reconciliation, auditing, and revocation**. Never assume `claimWithLease` automatically confers authorization or idempotency.

### 13.4. Separating Secret Authority from Business Authority

- Workload identity proves **who is executing**.
- The job record proves **through which channel the command arrived** and which actor/tenant/operation checks passed.
- Secret policy determines **which credentials the workload may use**.
- Business policy determines **whether the specific operation is allowed in the current state**.
- Provider/DB enforces **final permissions and business state**, never treating secret possession as sufficient for everything.

## 14. Metadata Services, Token Exchange, and SSRF Risks

Many platforms deliver workload credentials via token files, identity endpoints, metadata services, or sidecars. If an application is vulnerable to SSRF or a co-located container is compromised, an attacker may attempt to extract credentials from those paths.

### 14.1. Measures to Review

1. Do tasks parsing documents or fetching user-supplied URLs share the same Pod/identity as payment workloads?
2. Which Pods can reach metadata/identity endpoints and obtain credentials for which roles?
3. Do network policies and egress proxies block unnecessary paths, especially metadata and control planes?
4. Could SDK credential chains accidentally pick up static keys in env or node-wide roles?
5. Do tokens carry dedicated audiences and short TTLs, and does the broker genuinely validate them?
6. Does the sidecar use local sockets/files with strict permissions, or can any process/container in the Pod use them?
7. Can untrusted tasks be isolated into a sandboxed worker with its own identity?
8. When the identity endpoint is unavailable, does the app fall back to a broad privilege?

**Network isolation does not replace token validation.** Blocking metadata for workloads that do not need it shrinks attack surface, while workloads permitted to obtain credentials still require proper identity/secret policies.

### 14.2. Stolen Tokens Can Be Replayed

Projected OIDC JWTs or cloud access tokens are often **bearer credentials**. If an attacker reads the bytes while the token is valid, they can reuse it under whatever conditions the system accepts. Audience and TTL bound scope and duration; sender-binding when supported reduces replay risk. Never assume a token “bound to a Pod” causes **every external STS** to know immediately when that Pod is deleted unless the STS specifically checks that binding.

## 15. Secure Defaults and Failure Modes

A system that is only secure while the **identity provider, STS, secret manager, and provider are all healthy** is not ready for production.

### 15.1. Classifying Secret Request Outcomes

```text
PERMIT             Workload verified + policy authorizes resource/action
DENY               Policy/trust check determines disallow
INDETERMINATE      Insufficient basis to decide (context, policy, schema)
UNAVAILABLE        Dependency/verifier/secret manager unavailable
EXPIRED            Assertion/grant/secret version beyond allowed lifetime
REVOKED            Credential/grant/trust invalidated per policy
ISSUED             Secret/lease delivered per system evidence
CONSUMED           Actually used downstream, only when evidenced
```

**Never conflate `UNAVAILABLE` with `PERMIT`.** A failing broker may return 503/retryable responses while still refusing to issue secrets without authority. Also never treat `ISSUED` as proof that a payment succeeded.

### 15.2. Typical Failure Matrix

| Failure mode | Consequence if mishandled | Secure approach |
|---|---|---|
| Workload lacks assertion | Falls back to shared admin key | Do not issue secret; explicit error |
| Expired token | Skips `exp` validation | Refresh from trusted source or halt |
| Wrong audience | Accepts token meant for another API | Reject; audit security reason |
| Issuer key rotation | Disables signature validation on JWKS error | Use policy-approved trust cache or refuse issuance |
| Missing identity mapping | Defaults to broad role to keep job running | Deny; fix configuration properly |
| Policy engine timeout | `catch { permit }` | Issue no secret without Permit |
| Secret manager outage | Uses hardcoded key from image | Degrade service/queue within bounds |
| Revoked secret version | Relies on unbounded cache | Do not use credentials past freshness/revocation policy |
| Token file rotated | SDK holds old JWT in memory | Re-read or refresh properly |
| Provider key rotated | Connection pool uses old key | Manage cutover and session state |
| Staging/production trust mix-up | Staging workload reads production secret | Separate identities/provider trust/policies |
| Compromised Pod | Attacker reads tokens and secrets in process | Narrow scope, runtime isolation, incident revocation |
| Audit collector outage | Leaks plaintext secret in fallback debug | Bounded safe telemetry, durable audit per policy |
| Broker retry storm | Overloads secret manager | Timeouts/backoff/jitter/rate quotas |
| Code rollback | Reuses decommissioned shared credentials | Roll back only to versions preserving the security floor |

### 15.3. Does “Fail Closed” Require Shutting Down the Entire Platform?

Not necessarily. If payment credentials cannot be verified:

- You can continue displaying invoices already read from appropriate systems.
- Never execute **payment mutations** without verified credentials/authorization.
- Record payment jobs as pending/blocked, never Completed.
- Apply quotas and backpressure to avoid queuing millions of jobs while the secret manager is down.
- Recover via proper issuer/trust/policy restoration, **never by enabling a super-admin account**.

Graceful degradation is valid only when **the kept-alive path does not depend on the failing control**. If reading invoices also requires an expired data access credential, do not bypass authorization checks to keep reads working.

## 16. Serving Secrets Under High Load: Caching, TTL, and Quotas

Calling the secret manager for plaintext keys on every payment request may be unnecessary and create bottlenecks. However, improper caching risks holding expired secrets or continuing to use revoked roles.

### 16.1. Questions for Caching Design

- Does the secret/capability have a policy-defined maximum TTL?
- Does the cache key include workload identity, environment, secret ref/version, and required scope?
- Is the cache shared across Pods/jobs/tenants where prohibited?
- Is there an invalidation mechanism on rotation/revocation meeting acceptable guarantees?
- During a secret manager outage, which cached versions are permitted, for how long, and under whose risk approval?
- If an old secret version is exposed, is the cache cleared/stopped from trusting it?
- Under incident load, does the system bound retry storms and concurrency?

### 16.2. Layered TTLs

```text
Workload assertion TTL:       bounded by trusted issuer
STS session TTL:              bounded by cloud/broker policy
Secret manager lease TTL:     bounded by resource/policy
Application cache TTL:        must not silently extend allowed lifetime
Downstream provider key TTL:  according to provider and rotation policy
Job approval TTL:             according to business policy
```

**Never choose TTLs solely for performance.** If a secret carries high authority, long lifetimes widen the abuse window. For inherently long-lived provider keys, isolate risk via broker/job capabilities and narrow provider scopes rather than assuming OIDC token refresh alone suffices.

## 17. Auditability Without Exposing Secrets

Investigating secret access requires proving **identity and policy decisions** without recording secret values.

### 17.1. Sample Event

```json
{
  "event_type": "secret.access.decision",
  "event_id": "evt-17bd",
  "occurred_at": "2026-12-03T04:30:00Z",
  "workload_ref": "payments/payment-worker",
  "environment": "production",
  "resource_ref": "payments/production/provider/charge-key",
  "action": "secret.read",
  "decision": "PERMIT",
  "policy_version": "payment-secret-v3",
  "issuer_ref": "trusted-cluster-issuer",
  "secret_version_ref": "version-14",
  "correlation_id": "job-8ef",
  "reason_code": "SCOPED_WORKLOAD_GRANT"
}
```

**Never record:**

- Raw identity assertion JWTs, STS bearer tokens, or full Authorization headers.
- Secret values, passwords, private keys, or provider API tokens.
- Capability-bearing presigned URLs, raw environments, or full request bodies with customer data.
- Full stack traces that could contain credentials or payment details.

### 17.2. Events to Consider

| Event | Trigger | Value |
|---|---|---|
| `identity.exchange.denied` | Wrong assertion/issuer/audience/subject | Detects misconfiguration or identity spoofing |
| `secret.access.denied` | Principal lacks resource permission | Detects policy bypass attempts |
| `secret.access.issued` | Secret/lease actually issued | Traces granted authority |
| `secret.policy.changed` | Role/trust mapping edited | Investigates privilege escalation |
| `secret.version.rotated` | Key version changed | Reconciles cutovers |
| `secret.version.revoked` | Key invalidated | Confirms incident response |
| `workload.identity.bound` | Workload assigned account/role | Detects erroneous rollouts |
| `secret.access.anomaly` | Request from anomalous workload/environment | Alerts before leaks spread |

**A `secret.access.issued` event does not prove the provider key was used.** Investigating payments also requires job/provider references and business outcomes from authoritative sources.

### 17.3. The Audit Pipeline Is Also a Trust Boundary

Producers should not hold permissions to edit or delete events. Collectors and analysts need separate roles. If sensitive audit events must be durable, define how writes behave when the broker/storage fails—such as durable intent within a trusted domain, retries, and reconciliation. Never log `PERMIT` or `DENY` falsely when the policy service errors; distinguish `INDETERMINATE`.

## 18. Hypothetical Incident: RCE in `report-worker`

**Before improvement:** `report-worker` and `payment-worker` both received `PAYMENT_PROVIDER_API_KEY` from shared config. RCE in the report parser could expose the payment key. If the key had broad permissions, an attacker could use it elsewhere until rotated/revoked.

**After improvement:** `report-worker` has its own service account with no grant to read payment secrets; `payment-worker` receives payment credentials only in production, from a trusted issuer under scoped policies. When an attacker compromises `report-worker`:

1. They may try using the report workload's identity to request the payment secret.
2. The broker verifies the token and identifies `reports/report-worker`, not a payment workload.
3. The secret policy returns Deny; no payment secret is issued.
4. Audit logs the denied request without logging assertions or secret values.
5. Auxiliary network/IAM controls restrict paths toward the payment provider or control plane.
6. Incident response isolates the report worker and revokes grants/credentials within the actually exposed scope.

**Acknowledge residual risk:** the attacker can still access **secrets permitted to the report workload**; if that workload can read every tenant's reports, the blast radius remains large. Identity-based secret access does not replace tenant/job authorization, output validation, or runtime isolation.

### 18.1. Mistakes That Can Undermine the Improvement

| Mistake | Consequence |
|---|---|
| STS trust `sub=system:serviceaccount:*:*` | Multiple service accounts can assume the same role |
| Sharing a service account between payment/report | Destroys identity separation |
| Broker treats `requestedRole` from body as authority | Caller requests broad roles at will |
| `report-worker` inherits full-privilege node instance role | Gains permissions via metadata without needing its own token |
| Secret manager policy allows read-all | Identities are split, but permissions remain unseparated |
| Broker logs raw JWTs and secret values | Creates an observability leak channel |
| All environments share one issuer/trust unconditionally | Staging can impersonate prod |
| Revoking Pod tokens without revoking leaked provider key | Downstream credential remains usable |

## 19. Migration Strategy from Static Secrets to Workload Identity

Migration should not begin by **deleting shared keys immediately** before proving the new access path works for all consumers. Yet weak shared keys must not persist indefinitely either.

### 19.1. Implementation Phases

| Phase | Work | Security gate |
|---|---|---|
| **0 — Inventory** | List services/jobs/CI using secrets, paths, scopes, owners | No missed batch/cron/failover consumers |
| **1 — Threat model** | Identify attackers, environments, trust boundaries | Security invariants chosen |
| **2 — Separate identities** | Create distinct service accounts/workload identities | No out-of-scope identity sharing |
| **3 — Trust configuration** | Configure issuer/audience/subject binding in STS | Wrong-issuer/audience tokens rejected |
| **4 — Secret policy** | Read rights strictly per secret, operation, environment | Negative cross-workload tests PASS |
| **5 — Application integration** | SDK/broker/agent reads secrets, handles TTL/retries | No credential logging, no admin fallback |
| **6 — Canary** | Switch worker cohorts to new identity | Audit, quotas, rotation, and negative tests pass |
| **7 — Enforce** | Require all production workers to meet security floor | No static credentials outside approved exceptions |
| **8 — Revoke legacy** | Revoke shared keys; remove injection/source/CI grants | Tests prove old keys have zero authority |
| **9 — Verify closure** | Clean up roles, trusts, backup access, flags, runbooks | No privilege-widening fallback paths remain |

### 19.2. When Are Exceptions Permissible?

A legacy workload might not support OIDC federation or secret refresh. You can introduce a **compatibility broker/agent** that checks workload identity and delivers scoped time-bound secrets, or allow a temporary exception specifying:

- Exact workload, secret, action, and environment.
- Clear owner and business justification.
- Risk approval and compensating controls.
- Secret rotation, auditing, rate limits, and runtime isolation.
- Expiration date, exit criteria, and upgrade plan.

Never keep a long-lived global key simply because “the client hasn't upgraded yet” if it violates the security floor. In a key-exposure incident, immediate revocation may be required despite availability impact.

### 19.3. Canaries Measure More Than Latency

Track:

- Access Deny/Permit counts by workload/secret/action and policy version.
- Unexpected cross-workload secret requests and issuer/audience mismatches.
- STS/secret-manager latency, token/credential expirations, and refresh errors.
- Remaining workers using static keys from a trustworthy signal.
- Provider auth failures, key rotation progress, and live legacy sessions.
- Audit gaps, log-secret markers, privilege drift, and policy changes.
- Business outcomes: pending/duplicate payment jobs, charge success per provider evidence.

**A lower error rate achieved because the broker hands secrets to every workload is not an improvement.** Security guardrails must be tracked separately from availability metrics.

## 20. Verification Plan: Measure Real Protection, Not Just Responses

Testing secret access cannot stop at a broker returning 403 for one request. Verify **effective permissions in the secret manager and downstream**, because broad IAM rules could still allow a workload to fetch secrets via another route.

### 20.1. Evidence Sources

| Evidence | Shows | Does not prove on its own |
|---|---|---|
| STS/broker decision | Whether identity assertion verified and which role issued | Does not prove the secret manager denies direct alternate paths |
| IAM/secret resource policy | Configured permissions | Does not prove policies are enforced at runtime |
| Secret manager access audit | Which secrets were read/denied | Does not prove downstream did or did not use a key |
| Kubernetes workload spec | Which service account and token volumes a Pod uses | Does not prove external trust is constrained |
| Network/IAM deny logs | Paths blocked by specific policies | Does not prove all other network paths are blocked |
| Provider audit | Which operations/keys the provider accepted | Does not prove user/tenant held business authorization |
| Application job DB | Job state, actor, tenant, approval | Does not prove provider effect without reconciliation |
| CI policy-as-code tests | Early detection of some config bugs | Does not replace runtime negative tests |

### 20.2. Minimum PASS Criteria

A secret-read test PASSES only when:

1. The **intended principal** obtains the **exact secret/lease** per contract.
2. Unauthorized workloads cannot obtain the secret via the broker, direct secret manager calls, or tested fallback paths.
3. No raw secrets/tokens appear in designated log/trace/event/error sinks.
4. No unintended auxiliary rights like `secret.listAll`, `secret.delete`, or cloud admin exist outside policy.
5. Outcomes and access audits match the principal, resource, action, version, and meaningful timestamps.
6. During outage/rotation tests, the system holds the security floor without using shared admin keys.

**Testing requires authorized environments, test credentials, and fake secrets.** Never attempt unauthorized reads of real production secrets just to “see if it gets denied.” Fault injection must be resource-bounded and coordinated with system owners.

## 21. Workload Identity and Secret Access Test Matrix

| ID | Scenario | Expectation |
|---|---|---|
| S01 | `payment-worker` in proper namespace/account requests payment secret | Permit per policy |
| S02 | `report-worker` requests payment secret | Deny, no plaintext issued |
| S03 | `notification-worker` requests DB admin credential | Deny |
| S04 | Pod without approved service account | Cannot exchange for payment role |
| S05 | Token missing/invalid signature | Reject |
| S06 | Token has wrong issuer | Reject |
| S07 | Token issued for different audience | Reject |
| S08 | Token past `exp` | Reject or refresh via issuer; never accept stale |
| S09 | Token not yet valid per `nbf` | Reject per clock-skew policy |
| S10 | JWT uses algorithm/key outside allowlist | Reject |
| S11 | Token from another namespace with identical SA name | Does not match production trust |
| S12 | Staging token attempts to retrieve production secret | Deny |
| S13 | Caller sends `namespace=payments` in body | Does not alter verified principal |
| S14 | Caller sends `environment=production` | No privilege escalation |
| S15 | Caller sends `secretPath=admin/all` | Deny if resource outside grant |
| S16 | Policy has no entry for new workload | Default deny |
| S17 | Policy engine returns malformed response | Never infer Permit |
| S18 | PDP timeout | No secret issued; report unavailable |
| S19 | STS/Broker unavailable | No fallback to static admin key |
| S20 | Secret manager unavailable | Fail safe / bounded queue, emit no secret |
| S21 | Issuer JWKS/key rotation | Tokens verify against valid trust set |
| S22 | Trust key compromised | Mechanism exists to remove trust and assess issued sessions |
| S23 | Workload assertion file rotated | App/agent adopts fresh assertion properly |
| S24 | Pod deleted or service account revoked | Stops new session issuance per support; check live sessions |
| S25 | Bearer assertion copied within lifetime | Bounded by audience, TTL, resource; alert/respond per threat model |
| S26 | STS session expired | Stop using expired grant; controlled refresh |
| S27 | Provider key K1 rotated to K2 | Workers cut over cleanly without leaking keys |
| S28 | Key K1 compromised and revoked | No paths remain using K1 against policy |
| S29 | Secret version missing | Never fall back to out-of-scope secret |
| S30 | Workload attempts `secret.write/delete/listAll` | Deny unless explicitly approved |
| S31 | Broker coerced to request secret for another principal | No confused deputy |
| S32 | Message claims a job belonging to tenant beta | Does not bypass business authorization |
| S33 | Job expired or canceled | No new capability granted to job |
| S34 | Actor's payment permission revoked after enqueue | Handled per reauthorization policy |
| S35 | Queue redelivery | Does not multiply business side effects |
| S36 | Payment provider timeout after commit | Reconcile, no double charge |
| S37 | Workload attempts to reach node-wide metadata role | Obtains no out-of-policy privileges |
| S38 | Worker with untrusted parser | Does not share payment identity/secret scope unnecessarily |
| S39 | Environment injection still contains old static key | Not selected by credential chain after sunset |
| S40 | Pod has shared writable volume containing another secret | Cannot read out-of-scope secret |
| S41 | Debug exception contains synthetic token | Token never appears in unauthorized telemetry |
| S42 | Secret-manager access event | Captures accurate workload, secret ref, decision, outcome |
| S43 | Trust/policy modification | Requires proper approval and auditing |
| S44 | Application rollback | Does not re-accept revoked keys/roles |
| S45 | Failover to another region | Security floor, audience, and environment isolation hold |
| S46 | Image/deploy changes service account | Admission/review/CI guard or alert per policy |
| S47 | High load on broker/secret manager | Bounded retry budget, timeouts, and backpressure |
| S48 | Valid job but missing token | No payment mutation; accurate pending/error state |
| S49 | Secret key scoped to charge, worker tries refund | Downstream provider denies per real permissions |
| S50 | Service holds valid token for unauthorized tenant | Business action does not execute |
| S51 | Workload uses old secret after revocation | Blocked within committed SLA / incident handling |
| S52 | Control plane modifies audit settings | Audit self-protection prevents silent disabling |

### 21.1. Risk-Based Prioritization

**Critical:** S02, S04–S16, S18–S20, S28, S30–S34, S39, S49–S50. These directly prove identity/resource/tenant boundaries and fail-safe handling.

**High:** rotation, token replay, metadata access, shared volumes, provider timeouts, auditing, failovers, and rollbacks.

**Operational:** quotas, retries, refresh, caching, telemetry, and job lifecycle.

Never consider **51/52 passing tests** sufficient if the 1 failing test lets an unauthorized workload **read the payment key**. Release criteria must be risk-weighted, not based solely on pass percentage.

## 22. Contract Tests for Configuration and Federation

### 22.1. Deployment-Layer Checks

- Service accounts and namespaces match approved mappings.
- No Pod mounts unneeded credentials or cloud node roles.
- IAM trust policies accept only exact expected issuer/audience/subject/workload attributes.
- No unexplained and unapproved wildcards.
- Kube RBAC/admission policies stop under-privileged tenants/operators from assigning secret-bearing service accounts.
- Network policies/CNI block unnecessary metadata/control-plane paths, verified dynamically.
- Secret manager resource policies restrict read/write/list/delete to exact actions.
- Provider API keys are narrowly scoped **on the provider side**, not only in the broker.
- New/redeployed workloads do not inherit production rights simply by reusing names/labels.
- Config changes are audited and policy drift is detected.

### 22.2. Negative Testing TypeScript Pseudocode

```typescript
describe("secret authorization by workload identity", () => {
  it("allows only the intended payment workload", async () => {
    const payment = await fixture.identityFor({
      namespace: "payments",
      serviceAccount: "payment-worker",
      environment: "production"
    });
    const secretRef = "payments/production/provider/charge-key";

    const response = await broker.as(payment).read(secretRef);
    expect(response.decision).toBe("PERMIT");
    expect(await audit.hasSafeSecretAccessEvent({
      workload: payment.subject,
      secretRef,
      outcome: "ISSUED"
    })).toBe(true);
  });

  it("denies report worker without a payment grant", async () => {
    const report = await fixture.identityFor({
      namespace: "reports",
      serviceAccount: "report-worker",
      environment: "production"
    });
    const secretRef = "payments/production/provider/charge-key";

    const response = await broker.as(report).read(secretRef);
    expect(response.decision).toBe("DENY");
    expect(await fixture.wasSecretDisclosed(report, secretRef))
      .toBe(false);
  });

  it("does not turn a policy outage into access", async () => {
    const payment = await fixture.paymentIdentity();
    await fixture.policyEngineUnavailable();
    const response = await broker.as(payment).read(
      "payments/production/provider/charge-key"
    );
    expect(response.decision).not.toBe("PERMIT");
    expect(await fixture.issuedNewSecretGrant()).toBe(false);
  });
});
```

**This code only illustrates test structure.** `wasSecretDisclosed` must use an **oracle independent** of the broker response—such as secret manager/proxy logs and real channel checks—rather than passing solely because a mocked broker says Deny.

### 22.3. One Mock Cannot Conclude Verification

Unit tests on `policy.evaluate` have value, yet miss live wildcard IAM trust policies, direct secret-manager read paths, or Pods able to claim privileged service accounts. Combine:

1. Unit tests for policy mapping and normalization.
2. Integration tests against production-like issuer/STS/secret manager configs using synthetic credentials.
3. Runtime negative tests exercising real network paths and SDK credential chains.
4. End-to-end tests against downstream mocks/provider sandboxes confirming operation scope.
5. Configuration/IaC tests and deployment drift checks.

## 23. Controlling CI/CD, Pod, and Operator Privileges

Secret access via workload identity works only if **unauthorized parties cannot bind strong identities to arbitrary code**.

### 23.1. The Control Plane Is a Security Asset

Permissions to review:

- Who can create/modify service accounts, annotate IAM bindings, or alter token projections?
- Who can deploy Pods using the `payment-worker` service account?
- Who can edit cloud STS trust policies, IAM roles, and secret manager policies?
- Who can read/write/switch secret versions, enable debug access, or grant emergency access?
- Can CI runners or repository permissions alter production manifests?
- Who can change image digests and runtime profiles of workloads holding payment secret access?
- Are admission policies, approvals, separation of duties, and audits in place?

If an attacker can deploy an arbitrary container **under the `payment-worker` identity**, they inherit whatever authority the broker grants that identity. Thus, **workload provenance, image/deployment controls, and admission** form part of the trust boundary, not separate operational concerns.

### 23.2. Production Builds Do Not Need Production Runtime Secrets

Image build/push permissions and **production secret read permissions** must be separated. A pipeline merely building code can use an identity/credential scoped to the artifact registry without receiving access to payment provider secrets. If integration tests need credentials, use sandbox providers and fake secrets rather than copying production keys onto runners.

## 24. Incident Response When a Workload Credential Is Exposed

Suppose an alert detects a payment secret read from an unusual workload/namespace or a worker token appearing in crash logs. Runbooks must distinguish **assertion exposure**, **STS session exposure**, and **downstream secret exposure** because each requires different revocation steps.

### 24.1. Response Steps

1. **Confirm and scope:** workload, namespace/instance, credential type, secret ref, version, and timeframe from protected evidence.
2. **Contain:** halt suspected compromised workloads/routes per procedure; block new issuance from unsafe trust bindings.
3. **Revoke at the proper layer:** revoke/remove trust tokens or roles, STS sessions if supported, secret leases, and provider keys as required.
4. **Assess live sessions:** account for expiry/revocation propagation, connection pools, and caches.
5. **Inspect downstream:** reconcile provider actions, payment intents, tenant scope, and potentially accessed data.
6. **Preserve evidence:** archive audits from control plane, STS, secret manager, providers, and job DB within permitted scope.
7. **Recover:** deploy clean images, accurate policies, fresh identities, rotated secrets, and pass negative tests before reopening.
8. **Postmortem:** fix root causes (wildcard permissions, runtime access, logged secrets, broad pipelines), update tests and runbooks.

### 24.2. Insufficient Standalone Actions

| Single action | Why insufficient? |
|---|---|
| Deleting the compromised Pod | Copied credentials may still remain valid |
| Renaming the service account | Old STS roles/keys may retain authority |
| Rotating assertion tokens | Exposed provider secrets remain usable |
| Deleting secret-bearing logs | Vendor/backup copies may exist, and deleting removes forensic evidence |
| Updating application code | Wildcard IAM/trust or credential caches may still misbehave |
| Blocking public endpoints | Internal/queue/downstream paths may remain accessible |

**Security rollback does not mean restoring every prior state.** Never re-enable exposed keys or revoked privileges merely to reduce downtime. Pause payment mutations while keeping features independent of the risky secret online.

## 25. LedgerFlow Architecture Decision Record

An architectural decision must record **assumptions, permissions, evidence, residual risks, and accountability**, not merely technology names.

```yaml
# Illustrative ADR, not an executable policy.
decision:
  title: "Scoped payment secret access via workload identity"
  context:
    system: "LedgerFlow multi-tenant payments"
    problem: "shared static credentials across multiple workloads"
  protected_assets:
    - "payment-provider secret and provider operations"
    - "tenant payment intents and audit evidence"
  trusted_boundaries:
    - "orchestrator/identity issuer"
    - "approved STS trust and IAM policies"
    - "secret manager/resource authorization"
  invariants:
    - "report worker cannot read payment credentials"
    - "staging identity cannot access production secrets"
    - "unknown identity or policy never issues a secret"
    - "business payment action requires verified job authorization"
  design:
    - "distinct workload identity per service role"
    - "short-lived workload assertion with expected audience"
    - "resource-scoped secret access and audited decisions"
    - "rotation and revocation covering downstream keys"
  required_evidence:
    - "negative cross-workload secret-read tests"
    - "runtime trust policy and IAM verification"
    - "fault-injection for issuer, STS and secret manager"
    - "rotation/revocation and provider reconciliation tests"
    - "audit confidentiality and access controls"
  residual_risks:
    - "compromised workload can use secrets already issued to it"
    - "STS and control-plane policy compromise"
    - "downstream credential revocation propagation"
  rollout_gate: "no-go-if-cross-workload-secret-access-is-possible"
  owner: "security-and-platform"
```

An ADR does not prove controls are enforced. Link it to live configurations, IAM, test reports, owners, audits, and runbooks.

## 26. Practical Exercise and Critical Review Questions

### 26.1. Exercise: Redesigning Privileges for Five Workloads

**Context:** a system comprises `billing-api`, `payment-worker`, `report-worker`, `email-worker`, and `migration-job`. All currently share a single service account with read access across the entire secret store. Jobs run on Kubernetes, and some workers parse customer-uploaded files.

Perform the following:

1. Draw trust boundaries from the cluster issuer through STS, secret manager, workloads, and providers.
2. Build an asset/workload/secret matrix; specify **which services need zero access to which secrets**.
3. Design service accounts and trust policies free of unnecessary wildcards.
4. Propose audience, TTL, issuer/subject conditions, and revocation verification.
5. Distinguish `payment-worker` secret access from per-job business authorization.
6. Choose SDK, broker, or sidecar per threat model; note residual risks.
7. Design tests: wrong audience token, staging → prod, report → payment, forged producer, policy timeout.
8. Write a migration plan from static keys through canary, legacy revocation, and closure verification.
9. Suppose the provider key leaks while Pod tokens remain valid: which layers must be revoked?
10. Propose SLOs/alerts for permission drift, failed exchanges, stale sessions, and audit gaps.

### 26.2. Critical Review Questions

- Why does a service account identity not automatically authorize moving money for every tenant?
- What is the difference between a workload authentication assertion and a provider secret?
- Why must a JWT with the right `sub` but wrong `aud` still be rejected?
- Once a Pod is deleted, do issued JWTs and cloud sessions immediately become invalid?
- How can a broker with global vault read access become a confused deputy?
- Why does `automountServiceAccountToken: false` not solve all credential risks by itself?
- When an untrusted-input parser shares the payment workload identity, how does the blast radius change?
- Why can a credential chain preferring shared env keys break a migration plan?
- Is observing an HTTP 403 from the broker enough to prove `report-worker` cannot read the payment key?
- During an STS outage, why can serving public pages remain valid while executing payment mutations with an admin key is invalid?

## 27. Pre-Deployment Checklist

- [ ] Inventoried workloads, secrets, consumers, owners, and data/business action scopes.
- [ ] Built a threat model assuming a workload/Pod can be compromised.
- [ ] Defined security invariants for principals, secrets/resources, environments, TTLs, tenants, and auditing.
- [ ] Every workload has an appropriate identity without unnecessary shared credentials.
- [ ] Issuer, trust chain, `aud`, `sub`, lifetime, signature/keys, and bindings are genuinely verified.
- [ ] Service account/namespace/cloud role mappings avoid overly broad wildcards.
- [ ] Rights to assign service accounts, deploy images, and edit IAM trusts are restricted/monitored.
- [ ] Secret manager policies restrict read/write/list/delete to exact resources/actions.
- [ ] Workloads cannot obtain secrets merely by knowing names/paths or self-declaring `tenant_id`.
- [ ] Staging/test workloads cannot read production secrets.
- [ ] Brokers/agents/SDKs never fall back to static admin keys when identity is missing or dependencies fail.
- [ ] No node-wide metadata role acts as a bypass, or it is constrained per the threat model.
- [ ] Workload identity and business authorization are checked independently for every sensitive job.
- [ ] Queue producers, job scopes, idempotency, TTLs, reauthorization, and provider outcomes have defined contracts.
- [ ] Secrets traverse authenticated channels; memory/files/volumes are handled securely.
- [ ] No raw assertions/secrets/tokens/presigned URLs written to logs, traces, events, errors, or metrics.
- [ ] TTLs, token rotation, secret version rotation, and credential caches are tested.
- [ ] Revocation is evaluated across assertions, STS sessions, leases, and downstream keys.
- [ ] Sensitive actions do not fail open when policy/issuer/STS/secret manager fail.
- [ ] Retry budgets, deadlines, quotas, and graceful degradation preserve security.
- [ ] Audits cover workload/secret/action/decision/outcome with appropriate query controls.
- [ ] Negative tests cover cross-workload, cross-environment, wrong audience, spoofed identity, and expired tokens.
- [ ] Runtime/integration tests prove no direct secret-manager/IAM bypass exists.
- [ ] Provider/business side effects and timeout/retry reconciliation are measured.
- [ ] CI/IaC checks cover trust policies, RBAC, image binding, network, and policy drift.
- [ ] Canary run verified legitimate services operate within proper scope.
- [ ] Legacy shared keys revoked/cleaned post-migration with no credential-chain fallbacks left.
- [ ] Rollbacks/failovers never resurrect revoked secrets/roles/identity trusts.
- [ ] Exposure runbooks for tokens and provider keys have owners and appropriate drills.
- [ ] ADR, test evidence, residual risks, and Go/No-Go criteria are approved.

## Key Takeaways

**Secret access via workload identity** is not merely swapping an API key for a JWT. It is an architecture combining **trusted workload provenance, assertion verification, resource/action-scoped secret policies, secret lifecycle management, runtime protection, and independent business authorization**. Design so that a compromised `report-worker` cannot obtain payment rights, a forged job cannot borrow a payment worker's identity to create transactions, and issuer/STS/secret-manager outages never cause the system to open privileges. Only when **identity, policy, runtime, downstream targets, and auditing are verified across real boundaries** do least privilege, secure defaults, and defense in depth hold throughout the secret lifecycle.
