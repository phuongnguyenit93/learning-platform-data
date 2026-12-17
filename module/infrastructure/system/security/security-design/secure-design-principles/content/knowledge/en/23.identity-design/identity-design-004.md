# Workload Identity Instead of Shared Secrets: Designing Identities for Services and Tasks

A system runs `OrderService`, `PaymentService`, and a transaction worker. To let components call one another, the development team places the exact same `INTERNAL_API_KEY` string into every container's environment variables. This is fast early on, yet if the key leaks from logs, a CI job, or a single compromised service, an attacker can **impersonate any component sharing that key**. When revocation is required, the team must rotate the key everywhere simultaneously without even knowing for sure who is using it.

**Workload identity** is a verifiable identity issued to **a running program, service, job, container, or process**, instead of using **a single static shared secret** to represent multiple components. This identity can be proven via **tokens minted by a trusted issuer, short-lived certificates, or infrastructure identification mechanisms**; the receiver verifies the identity and **evaluates permissions per operation**. The goal is to uniquely identify each workload, issue credentials with reasonable scope/lifetime, minimize secret sharing, and limit impact if one workload is compromised.

Within the **Identity design** chapter of the **Secure Design Principles** module, **"Workload Identity Instead of Shared Secrets"** focuses on pre-implementation architectural decisions: *who issues identity to a workload, what evidence binds that identity to the running entity, who trusts the issuer, where the credential may be used, and whether permissions expand during failures?* It directly ties into **least privilege, secure defaults, fail secure, defense in depth, trust boundaries**, and **attack surface reduction**.

**Learning objectives:** learners will be able to distinguish workload identity from shared API keys; design workload trust chains and authorization; use short-lived tokens with clear issuer/audience/subject; evaluate Kubernetes ServiceAccounts, OIDC federation, IAM roles, and mTLS/SPIFFE; analyze bootstrap, rotation, revocation, side effects, and failure points; test impersonation, confused deputy, cross-tenant, and runtime permissions; and plan safe migrations away from shared secrets.

## 1. What Is a Shared Secret and Why Was It Used?

A **shared secret** is a secret value **known to two or more parties** to prove access rights or protect messages. It may be an API key, application password string, static token, HMAC signing key, or credential copied into multiple services' configurations.

Shared secrets are **not automatically a design flaw in every case**. An HMAC key shared strictly between two systems, properly managed and rotated, can fit a bounded integration. The primary problem is **a single static secret shared broadly**, failing to distinguish workloads, spanning many functions/targets, and lacking lifecycle control.

### Three Secret Patterns Often Confused

| Pattern | Example | Characteristics and Risks |
|---|---|---|
| **Shared application key** | Every microservice sends `X-Internal-Key: ...` | Receiver only knows "caller has the key"; hard to attribute source service or narrow permissions |
| **Per-service static secret** | Each service holds its own API key lasting months | Reduces cross-impersonation, yet still requires distributing, storing, rotating, and guarding long-lived values |
| **Short-lived workload credential** | Token/certificate issued for service A scoped to environment, target, and expiry | Shrinks exposure and supports distinct identification; still requires protecting tokens/keys and issuers |

**Do not equate encryption with authentication:** transmitting an API key over HTTPS limits eavesdropping in transit, yet **does not solve** keys sitting in images, logs, over-privileged secret stores, or copied across workloads. Likewise, encrypting a secret in configuration helps little if every service holds permission to decrypt it.

## 2. Threat Model of a Broadly Shared Secret

Assume a system has four services: `checkout`, `billing`, `shipping`, `reporting`. All send the same `SERVICE_API_KEY` when calling internal APIs.

### When One Workload Is Compromised

1. The attacker reads environment variables, config files, or mounted secrets inside `shipping`.
2. The shared key lets them invoke APIs pretending to be `billing` or `reporting`, because the receiver cannot distinguish specific identities.
3. Audit logs record only `internal-service`, unable to identify reliably which workload performed the operation.
4. Revoking the key cuts off legitimate services too, so operations teams tend to delay rotation.
5. If accepted across environments, a leaked staging key can impact production.

### Secret Leak Paths Outside Source Code

- Container/image layers or `.env` files accidentally packaged.
- Environment variables appearing in crash dumps, debug endpoints, or support tools.
- CI/CD printing connection details in job logs; tokens copied into test artifacts.
- Secret stores/config stores whose IAM grants access to too many workloads.
- Keys pasted in chat/tickets/onboarding to "quickly fix" an integration.
- Keys forwarded through HTTP proxies, tracing baggage, application metrics, or queue messages.
- Backups/snapshots retaining copies after the original key was rotated.
- Engineers inadvertently using the same key across development, staging, and production.

These are **exposure and blast-radius risks**, not a claim that every shared secret is already exploited. Determine whether an attacker can compromise **a container, a node, a pipeline, a cloud account**, or the entire control plane, as each tier establishes different assurance bounds.

### An Invariant Broken by Shared Keys

> "If `shipping` is compromised, its credentials must not be able to invoke `billing.refund` or read data of unrelated tenants."

If both services know a key unlocking `billing.refund`, that invariant **cannot be guaranteed merely by trying to keep the key secret inside shipping**. You must redesign **identities and effective permissions**, or split credentials by function and acceptance point.

## 3. How Workload Identity Changes the Trust Model

Instead of "whoever holds the secret is allowed," the system can follow this flow:

1. The platform identifies the **running workload** via an assurance-backed mechanism: ServiceAccount and token issuer, runtime-bound machine/VM/role identity, or attested certificates.
2. An **identity issuer/trust domain** issues a credential or identity assertion for the workload within a defined scope.
3. The workload presents this evidence when calling another service or requesting cloud access.
4. The receiver verifies the **signature/certificate, issuer/trust anchor, audience, expiry, and principal identity**, along with applicable constraints.
5. **Authorization policy** decides which actions this principal may perform on which resources, tenants, and in what context.
6. Auditing records the workload identity, policy decision, action, resource reference, and outcome—never raw bearer credentials.

```mermaid
flowchart TD
    ORCH["Orchestrator/Cloud runtime<br/>binds workload to principal"] --> ISS["Issuer/Trust domain"]
    ISS -->|"Short-lived token or certificate"| A["Workload A: shipping"]
    A -->|"Credential for exact audience"| B["Workload B: billing API"]
    B --> VERIFY["Verify issuer, audience, expiry, subject"]
    VERIFY --> AUTHZ["Authorize action/resource/tenant"]
    AUTHZ -->|"Permit"| OP["Execute authorized operation"]
    AUTHZ -->|"Deny/unverified"| STOP["No sensitive side effects"]
```

The crux is that **identities are issued by an authoritative party** and **policies attach distinct permissions per workload**, not merely swapping an API key string for a JWT. Issuing **the same full-privilege token to every pod** only changes credential syntax without achieving the goal.

## 4. Separating Authentication, Identity, Authorization, and Attestation

One of the biggest mistakes is treating an **authenticated workload** as **permitted to call every internal API**.

| Concept | Question | Does Not Prove by Itself |
|---|---|---|
| **Workload identity** | Which principal/service is this? | Principal has rights over every resource |
| **Authentication** | Does this evidence truly belong to the claimed principal? | Request is authorized to execute the action |
| **Attestation / admission** | Is the workload bound to a trusted environment/runtime/selector per policy? | Code is bug-free, node is uncompromised, or data is accurate |
| **Authorization** | May principal X perform action Y on resource Z in tenant/context C? | Input was parsed safely or business state remains valid |
| **Delegation** | On whose behalf may the workload act, and within what bounds? | Subject delegated all actions or indefinitely |
| **Audit** | Is there evidence of who, what, and outcome? | Evidence is tamper-proof if the same actor can delete logs |

For example, `shipping` holds a valid token from a trusted issuer. `billing` must still deny `POST /refunds` if policy only allows `shipping` to call `GET /shipment-payment-status`. **mTLS verifying the peer workload** does not grant refund authority either.

### Service Principal Differs from User Principal

A request typically involves **two distinct identities**:

- **Workload principal:** the calling program, e.g., `service:shipping`.
- **End-user principal:** the user the program serves, e.g., `user:alice` in tenant A.

When `shipping` calls `billing` on behalf of user A, the receiver needs **the workload's permission to call the API** and **the user/tenant/action context when the operation relies on end-user authority**. Never treat a service token as proof of user consent. Nor should raw user tokens be forwarded across every hop when scoped delegation exists.

## 5. Before and After: Shared Key vs. Independent Identities

### Initial Design: One Key Known by All Services

```mermaid
flowchart LR
    S["Shipping"] -->|"X-Internal-Key: SHARED"| API["Billing API"]
    R["Reporting"] -->|"X-Internal-Key: SHARED"| API
    C["Checkout"] -->|"X-Internal-Key: SHARED"| API
    API -->|"If key matches"| ALL["Reach APIs unlocked by the key"]
```

Once `shipping` is compromised and leaks `SHARED`, the receiver has no independent evidence telling whether a request truly came from `reporting` or `checkout`. Logging a caller-supplied `X-Caller: reporting` header does not prevent impersonation either.

### Target Design: Distinct Authentication and Narrow Permissions

```mermaid
flowchart TD
    S["Shipping workload identity"] --> ST["Credential with matching scope/audience"]
    R["Reporting workload identity"] --> RT["Separate credential with reporting principal"]
    ST --> B["Billing API verify + PEP"]
    RT --> B
    B --> POLICY{"Policy per principal/action/resource"}
    POLICY -->|"Shipping: read status"| READ["GET payment status"]
    POLICY -->|"Reporting: allowed aggregates"| REPORT["Read approved projection"]
    POLICY -->|"Out-of-scope refund"| DENY["Reject, create no refund"]
```

**No manual per-request token minting is needed.** The platform automatically provisions and refreshes runtime tokens/certificates. Applications must still handle **token expiry, refresh failures, policy unavailability, request retries, and issuer dependencies** safely.

### What Does Not Disappear

Workload identity still typically relies on **cryptographic secrets**: private keys at the issuer/CA, short-lived tokens, or certificate private keys on the workload. These still need protection. The benefits are **fewer shared long-lived secrets, distinguishable principals, and tighter bounds on credential lifetimes and permissions**. If an attacker compromises a node able to read every workload's tokens or compromises the trust issuer, the blast radius can still be large.

## 6. Trust Chain: From Running Workload to Accepted Authority

The **trust chain** starts not at the token, but at the **process binding an identity to an actual workload**. A sound design must answer:

1. **Workload provenance:** Who can deploy code and choose the ServiceAccount, namespace, role, image, or metadata?
2. **Runtime identity binding:** Which attributes does the platform use to confirm this is `shipping` rather than an impersonating pod?
3. **Issuer/trust anchor:** Who can sign tokens/certificates, and how are root keys/CAs managed and rotated?
4. **Credential delivery:** Are tokens/keys delivered to the right process/container, kept out of images/logs, and refreshed appropriately?
5. **Verifier:** Does the target service validate required properties—including **issuer, audience, expiry, subject**, allowed algorithms, and trust domain?
6. **Policy enforcement:** Does the verified identity receive only permissions **needed for the specific action on the specific resource**?
7. **Revocation and audit:** When a workload/role is removed or a token leaks, are rights restricted within acceptable bounds with forensic evidence?

### Where "Trust" Is Easily Misplaced

| Point | Flawed Assumption | Audit Question |
|---|---|---|
| Token issuer | Any validly signed JWT is accepted | Is the issuer on the trusted allowlist for **this exact API**? |
| Audience | A token valid on API A also works on API B | Does `aud` match the receiving resource server? |
| Subject | Caller self-declares `X-Service-Name=shipping` | Did the subject come from verified evidence? |
| K8s ServiceAccount | Having its own namespace prevents spoofing | Who can create Pods or assign ServiceAccounts in the namespace? |
| mTLS | Having a cert authorizes refunds | Is there an explicit policy per action/resource? |
| Cloud IAM | Naming a role after the service is enough | Does the role contain wildcard actions/resources or overly broad trust mappings? |
| Audit | Logs contain `service=shipping` sent by client | Was identity extracted from authentication results or arbitrary input? |

**A valid signature does not equal trust:** a token valid under issuer X presented to API Y must be rejected if the trust policy or audience mismatches. Likewise, a matching `aud` with a wrong issuer, expired window, or unauthorized subject must be rejected.

## 7. Short-Lived Tokens: Full Verification, Not Just Decoding JWTs

In many architectures, the runtime issues or provides an **OIDC/JWT token** proving the workload principal. A **decoded** payload might look like:

```json
{
  "iss": "https://issuer.example.invalid/cluster-a",
  "sub": "system:serviceaccount:commerce:shipping",
  "aud": ["billing-api"],
  "iat": 1900000000,
  "exp": 1900003600,
  "jti": "example-token-id"
}
```

These are **illustrative claims only, not a real token**. Base64 decoding is not verification. The receiver must verify against its own trust configuration, including **allowed signing algorithms, trusted issuer keys, exact issuer, matching audience, `exp`/`nbf` where present, system clock, subject mapping, and permission policy**.

### Issuer and Verification Keys

For asymmetrically signed JWTs, the API can fetch public keys from trusted metadata/JWKS endpoints, cache safely, and handle key rotation. Never accept a JWKS URL provided by the caller; never accept algorithm `none`, downgrade from asymmetric to HMAC, or trust arbitrary header-driven key selection outside verification policy.

### Audience Is the Boundary Against Credential Reuse

A token with `aud=payment-status-api` must not be accepted at `refund-admin-api`. If audiences are set broadly like `all-internal` and APIs share identical policies, a leaked token can be replayed across services.

### Subject Is Not the Entire Policy

Subject `system:serviceaccount:commerce:shipping` is **a principal identifier**, not permission for any Pod in the namespace to read all data. The target must:

- Map the principal to an approved service identity.
- Grant only task-required actions/resources.
- Verify tenant/user delegated context when business logic requires it.
- Check quotas, state, and target object at execution time.

### Lifetime and Theft Exposure

Short-lived tokens shrink the abuse window **compared to multi-month static keys**, yet **a stolen bearer token remains usable until expiry** unless constrained to the sender. Keep tokens out of logs/traces; restrict where tokens can be read, network paths, and API permissions. Depending on risk, use sender-constrained credentials, mTLS, token binding, or narrow credential exchanges—never assume JWTs are immune to replay.

## 8. Kubernetes ServiceAccounts: Workload Identity Is Not Omni-RBAC

In Kubernetes, a **ServiceAccount** gives Pods an identity. The platform can issue **projected service account tokens** via TokenRequest/bound-token mechanisms, with explicit audience and expiry, for workloads to present to verifiers or exchange for downstream access.

Crucially, **Kubernetes RBAC** controls Kubernetes API access, whereas calling **Billing API, KMS, object storage, or cloud IAM** must be governed separately. Existing as a ServiceAccount grants no inherent authority over external services.

### 8.1. Manifest Example Binding a Token to One Purpose

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: shipping
  namespace: commerce
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: shipping-example
  namespace: commerce
spec:
  serviceAccountName: shipping
  automountServiceAccountToken: false
  containers:
    - name: app
      image: registry.example.invalid/shipping:training
      volumeMounts:
        - name: billing-identity
          mountPath: /var/run/workload-identity
          readOnly: true
  volumes:
    - name: billing-identity
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: billing-api
              expirationSeconds: 3600
```

This manifest is strictly a **didactic example of a single-audience projected token**. Image URLs are placeholders; production deployments also need cluster policies, Pod security restrictions, RBAC, network controls, admission rules, and isolation measures. `automountServiceAccountToken: false` prevents mounting unnecessary default API tokens; the explicit projected token is still requested for a specific purpose.

### 8.2. Credential Lifecycle Inside a Pod

With supported projected tokens, kubelet refreshes the token per runtime mechanics. The application must **read fresh credentials from the managed mount**, not read once at startup and hold an expired token in a global variable forever. When a Pod is deleted or a service account changes, understand revocation bounds, still-valid tokens, and behavior when APIs are offline.

### 8.3. Kubernetes Attack Vectors

- An actor allowed to create Pods or set `serviceAccountName` to a high-privilege workload can **borrow that identity** if RBAC/admission fails to block it.
- One container can read another container's token if shared volumes/host permissions are misconfigured; review Pod/node boundaries and mounts.
- Tokens written to logs, crash dumps, or forwarded via webhooks become replayable bearer credentials.
- Broad RBAC such as `secrets get/list` or Pod/RoleBinding creation enables **escalation even when initial tokens are narrowly scoped**.
- Pods on privileged nodes or with unrestricted metadata endpoint access can harvest unintended credentials.
- Using the **`default` ServiceAccount** across multiple apps undermines differentiation and least privilege.

**Design recommendation:** One ServiceAccount per workload role/threat model, avoiding broad `default` accounts; restrict Kubernetes API permissions, workload creation/mounts, and network egress; test impersonation with unauthorized identities. Never rely solely on namespaces as complete isolation.

## 9. OIDC Federation: Exchanging Runtime Identity for Scoped Cloud Access

**Workload identity federation** lets cloud IAM or resource providers **trust an identity issued by an external issuer** based on trust policies, then mint **scoped, time-bounded credentials**. This can replace storing **static cloud access keys** inside Pods or CI.

```mermaid
sequenceDiagram
    participant W as Workload / CI job
    participant I as Trusted runtime issuer
    participant C as Cloud token/STS endpoint
    participant R as Cloud resource
    W->>I: Obtain short-lived identity assertion
    I-->>W: Token with issuer, subject, audience, expiry
    W->>C: Request exchange / assume role
    C->>C: Verify issuer, audience, subject + trust policy
    alt Matches mapping and conditions
        C-->>W: Temporary credential, bounded role/policy
        W->>R: Access under temporary credential
        R-->>W: Result per IAM/resource policy
    else Fails conditions
        C-->>W: Reject, issue no credential
    end
```

### Trust Policy Decisions to Distinguish

| Condition | Desired Example | Anti-pattern |
|---|---|---|
| **Issuer** | Trust exact approved cluster/CI OIDC issuer | Trust any issuer carrying a `shipping` claim |
| **Audience** | Token issued strictly for the target cloud federation/STS | Token reused from arbitrary internal services |
| **Subject** | Bound to approved ServiceAccount or repo/ref/workflow | Wildcards allowing any Pod/branch/repo |
| **Environment** | Production accepts only production identities and allowed deploy steps | Staging and dev share production roles |
| **IAM role** | Strictly required actions/resources | `AdministratorAccess` or wildcard actions |
| **Session** | Explicit TTL, additional conditions, audit, and renewal limits | Long-lived credentials or unbounded auto-refresh |

### Platform Examples

- **AWS:** A workload can assume an IAM role via supported mechanisms such as OIDC federation/role assumption; on EKS, workload–role integration varies by configuration. Inspect the role's trust relationship, subject/audience, and permissions instead of relying on static IAM user access keys.
- **Google Cloud:** Workloads can use **Workload Identity Federation** or runtime-integrated identity options, pairing principal mapping conditions with target resource permissions.
- **Microsoft Azure:** **Managed identities** or **federated identity credentials** allow workloads to obtain tokens bound to runtime/mapping; role/resource permissions still require explicit scoping.
- **CI/CD:** Federated OIDC from a trusted workflow to a deployment cloud role avoids storing long-lived cloud keys in repository secrets; however, trust policies must validate **exact repository, branch/tag, environment, and issuance constraints**.

These product names are **conceptual illustrations**, not substitutes for current documentation in your target environment. Never write a trust rule accepting "any token from this cluster" when only one ServiceAccount should deploy to production.

## 10. mTLS and SPIFFE/SPIRE: Identity via Workload Certificates

For service-to-service communication, **mutual TLS (mTLS)** lets both client and server authenticate peers via certificates. A framework like **SPIFFE** defines workload identifiers and credential formats (SVIDs); **SPIRE** is an example implementation of issuance infrastructure backed by workload attestation.

### Two Common Credential Formats

| Credential | Mechanism | Notes |
|---|---|---|
| **X.509-SVID** | X.509 certificate carrying a SPIFFE ID, used with mTLS | Validate CA/trust bundle, SPIFFE ID, expiry, private key; enforce separate action policy |
| **JWT-SVID** | JWT carrying workload identity, often used where token interfaces fit | Acts as a bearer credential unless further bound; verify issuer/audience/expiry and restrict spread |

Example trust-domain identifiers:

```text
spiffe://production.example.invalid/ns/commerce/sa/shipping
spiffe://production.example.invalid/ns/finance/sa/billing
```

These are **example URIs**, not a universal format enforced everywhere. The URI suffix is a selector defined by **the issuing platform and attestation policy**; callers must never send an `X-SPIFFE-ID` header and expect to be trusted.

### Benefits and Limits of mTLS

**Benefits:** each workload holds a distinct identity, credentials rotate automatically, peer identity is verified on the connection, and reliance on shared API keys drops. **Limits:** mTLS does not specify which documents a service may read, does not authenticate end-users, and a compromised process can **abuse its own valid connection/credential to perform unauthorized business actions** if authorization is overly broad.

### Service Meshes/Sidecars Are Trust Boundaries to Inspect

If an mTLS proxy authenticates a peer and injects `X-Authenticated-Workload`, the application may trust that header only when:

1. External clients **cannot inject forged headers** toward the app or the proxy strips/overwrites them.
2. There is no direct path to the app port bypassing the proxy/PEP.
3. The proxy-to-app channel and sidecar config permissions are protected per the threat model.
4. Service-to-service policy **goes beyond network allow**, constraining principal, action, and business resource.

**Trust domain federation** across clusters or organizations also requires explicit approval: accepting another domain's trust bundle must never grant admin access to every workload from that domain.

## 11. Workload Authorization: Distinct Names Still Need Least Privilege

**Independent identities yield security value only when permissions differ**. Both `reporting` and `billing` may authenticate through the same issuer, yet their policies must diverge.

### Example Action and Resource Permission Matrix

| Workload Principal | Allowed Actions | Resource/Scope | Forbidden |
|---|---|---|---|
| `shipping` | `payment.status.read` | Payment linked to verified shipment | `payment.refund.create`, reading payment tokens |
| `checkout` | `payment.intent.create` | Active merchant/tenant | Issuing refunds or listing all payments |
| `refund-worker` | `payment.refund.execute` | Approved job, bound merchant and amount | Self-approving refunds, reading unrelated KMS keys |
| `reporting` | `invoice.summary.read` | Approved tenant projections | Reading PII/raw payments, writing transactions |
| `notifier` | `recipient.contact.read` | Specific notification purpose | Reading full customer DB, changing roles |
| `deploy-production` | `deployment.apply` | Designated environment and approved artifact | Creating admin roles or editing audits out-of-band |

### Separating API Permissions from Underlying Infrastructure Permissions

If `shipping`'s role cannot call `refund` on the API, yet the container still has DB permission `UPDATE payments` or can assume `refund-worker`'s role, API checks can be bypassed. Restrict **effective permissions** across databases, object storage, KMS, brokers, networks, and runtime controls.

### Locking Permissions at the Right Layers

1. **Network:** Allow only required workloads to reach target services; network policies assist, never replace identity.
2. **Peer authentication:** Receiver knows the real workload, not from IPs or unverified headers.
3. **Action authorization:** Principal is permitted to invoke the specific operation.
4. **Resource/tenant authorization:** Valid operation, yet on which object/tenant?
5. **Data-plane permissions:** DB/storage/KMS roles limit damage if higher logic fails or the workload is compromised.
6. **Audit/alerting:** Trails tied to verified principals for critical operations.

**Defense in depth** works only when layers do not blindly trust the same unverified input. If both API and DB take `tenantId` directly from the request, you do not truly have two independent layers preventing tenant leaks.

## 12. User Authorization: Workload Identity Does Not Replace End-User Context

Workloads often act because a user or upstream system asked them to. Distinguish **who is running the code** from **who has authority to make the business request**.

Suppose user A in tenant A asks `checkout` to refund an order belonging to tenant B. Even if `checkout` holds a valid workload token, `billing` must never treat every request from `checkout` as authorized.

### Two Separate Decisions

```mermaid
flowchart TD
    U["End-user U in tenant A"] --> API["Checkout API: verify end-user"]
    API --> CONTEXT["Verified user + tenant + order context"]
    CONTEXT --> W["Checkout workload identity"]
    W --> TOKEN["Delegated grant/token scoped to action + audience"]
    TOKEN --> BILLING["Billing API: verify workload and delegation"]
    BILLING --> AUTHZ{"Authorized on this order?"}
    AUTHZ -->|"Yes"| OP["Create permitted payment action"]
    AUTHZ -->|"No / error"| REJECT["Do not execute"]
```

A **delegation/token exchange** mechanism lets service A obtain a token targeted at service B carrying subject/actor, audience, action, resource, tenant, and expiry per policy. **Not every system needs the exact same delegation standard**, yet every system needs a clear contract for permissions and attribute provenance.

### Three Common Mistakes

- **Uncontrolled token forwarding:** Passing a user's raw access token across ten services; audience/scope mismatch and leaks into queues/logs.
- **Over-privileged service accounts:** Downstream trusts `checkout` unconditionally and executes any refund regardless of user/resource.
- **Trusting arbitrary `X-User-ID`:** Services accept caller-supplied `X-User-Role: admin` without verifying delegation or an authenticated channel.

**Especially for async tasks:** a user creates a job at 10:00 and a worker runs at 11:00. If the user's access was revoked, business rules must specify **execution-time rechecks** or use issued grants with explicit scope, expiry, and target—never an unverified `approved=true` flag or expired user access token sitting in a message.

## 13. Token Exchange: Downscoping Across Service Boundaries

A workload identity assertion can be **exchanged for an access token targeted strictly at a specific destination API**. This bounds where the credential is accepted and what it can do, instead of sharing one broad token everywhere.

### Architectural Contract Example

```json
{
  "requesterWorkload": "spiffe://production.example.invalid/ns/commerce/sa/checkout",
  "requestedAudience": "billing-api",
  "requestedAction": "payment.status.read",
  "resourceRef": "payment-731",
  "tenantRef": "tenant-A",
  "purpose": "complete-order-checkout"
}
```

This is an **input describing a permission request**, not evidence that the caller already holds authority. The token service/STS must verify the real workload identity, mappings, resource, and policy; **callers cannot elevate rights simply by editing JSON**.

### Resource Server Pseudocode Example

```ts
type WorkloadPrincipal = Readonly<{
  id: string;
  trustDomain: string;
}>;

type VerifiedDelegation = Readonly<{
  subjectId: string;
  tenantId: string;
  audience: string;
  actions: readonly string[];
  resourceId: string;
  expiresAt: number;
}>;

async function readPaymentStatus(request: Request, paymentId: string) {
  // Must verify signature/trust anchor, iss/aud/exp/subject.
  const workload: WorkloadPrincipal | null =
    await identity.verifyWorkloadPeer(request, "billing-api");
  if (!workload) return response(401, { code: "UNAUTHENTICATED" });

  // Delegation verified independently; plaintext headers are insufficient.
  const grant: VerifiedDelegation | null =
    await delegation.verifyFor(request, workload, "billing-api");
  if (!grant) return response(403, { code: "DELEGATION_REQUIRED" });

  const payment = await payments.findWithinTenant(grant.tenantId, paymentId);
  if (!payment || grant.resourceId !== payment.id) {
    return response(404, { code: "NOT_FOUND" });
  }
  if (!grant.actions.includes("payment.status.read")) {
    return response(403, { code: "FORBIDDEN" });
  }
  if (grant.expiresAt <= clock.nowSeconds()) {
    return response(403, { code: "GRANT_EXPIRED" });
  }

  const decision = await policy.evaluate({
    callerWorkload: workload.id,
    endUser: grant.subjectId,
    tenant: grant.tenantId,
    action: "payment.status.read",
    paymentId: payment.id
  });
  if (decision.kind !== "PERMIT") {
    return response(403, { code: "FORBIDDEN" });
  }
  return response(200, { paymentId: payment.id, status: payment.status });
}
```

**This is pseudocode, not a runnable library.** Critical checks remain abstracted inside `verifyWorkloadPeer` and `verifyFor`: tokens must not self-declare audiences, signatures/verification methods must be allowlisted, `grant` must truly bind to the calling workload, and authorization must remain valid. Never derive `VerifiedDelegation` from plaintext headers. Services also need **fail-secure** exception and timeout handling.

### Cases Without User Delegation

A system-scheduled settlement batch may have no end-user. In that case, the accountable principal is the **batch workload**, governed by task and approved-state policies. Never invent a dummy `admin` user to bypass authz. Explicitly document which **machine-to-machine actions** are authorized independently of users.

## 14. Credential Lifecycle: Bootstrap, Delivery, Renewal, and Revocation

Migrating to workload identity fails if you simply replace a shared API key with **a long-lived token baked into an image**. Inspect the whole lifecycle:

| Stage | Question | Desired Design |
|---|---|---|
| **Bootstrap** | How does a workload initially prove "who I am"? | Controlled runtime/orchestrator attestation or identity binding |
| **Provisioning** | Who can attach a service identity/role to a workload? | RBAC/admission/IAM restricted to authorized principals |
| **Issuance** | Which credential, audience, and TTL does the issuer mint? | Credential with exact scope, lifetime, and trust policy |
| **Delivery** | How does the credential reach the container/process? | Mount/metadata/agent with tight access permissions and logging |
| **Use** | Under what conditions do APIs accept the credential? | Verify issuer/subject/aud/exp, plus action/resource policy |
| **Renewal** | Who refreshes expiring tokens? | Runtime or SDK auto-renews; app safely reads updated token |
| **Revocation** | What gets blocked when a workload is removed or suspected leaked? | Remove trust/role, revoke if supported, short TTL, block principal |
| **Rotation** | How do issuer keys/CAs/bundles rotate? | Reasonable overlap support and tested safe rollback |
| **Decommission** | What happens when a service/tenant/env is deleted? | Remove policies, federation mappings, runtime identities, audit |

### Bootstrap Is the Root of Trust

If any developer can spin up a Pod carrying the `billing-production` ServiceAccount, token issuance may **accurately authenticate that newly created Pod** yet still yield privilege takeover. Audit **permissions to create Pods, assign service accounts, edit annotations/trust mappings, swap images, use host mounts, or run privileged workloads**.

Likewise, if CI from any branch can request a production deployment identity, removing static access keys will not stop unapproved PR actors from acquiring cloud permissions.

### Short-Lived Credentials Do Not Mean Instant Revocation

Self-contained signed tokens can remain accepted by services until `exp` unless online state checks exist. Deleting a workload, deleting a ServiceAccount, or editing a policy **does not immediately invalidate every issued token at offline verifiers**. Designs must specify:

- Acceptable TTLs and exposure windows.
- Where revocations/denylists or policy updates can be enforced.
- Whether highly sensitive actions require online checks.
- Token/decision cache lifetimes and behavior during key rotation.
- Containment playbooks if an identity issuer or node is compromised.

### Renewal and System Clocks

Workloads need logic to renew **before expiry**, with appropriate jitter/backoff to prevent thundering herds, yet must never enable `expiredTokenAllowed=true` during transient issuer errors. Monitor token lifetimes, clock skew, and certificate errors; keep clock-skew tolerances policy-bounded, never infinite.

## 15. When Shared Secrets May Still Be Necessary

The principle "workload identity instead of shared secrets" is not an absolute ban **forbidding all shared keys**. Legacy systems, external vendors, or devices may not support identity federation, mTLS, or short-lived credentials. In those cases, **well-governed secrets** can serve as a transitional measure.

### Risk-Reduction Measures When API Keys Remain

1. **Never share one key across multiple services, tenants, or environments** when separation is possible.
2. **One key, one purpose, one receiver:** API key A calls only required endpoints, never acts as "internal admin."
3. Store in a secret manager with tight read permissions; never commit to source, bake into images, or log.
4. Scope by environment, enforce HTTPS, and apply network restrictions per threat model.
5. Maintain rotation with a **short dual-key overlap** to avoid downtime, then revoke the old key.
6. Monitor key usage per consumer identity; restrict replay/rate/TTL where providers support it.
7. Assign an owner and retirement plan; migrate sensitive or multi-consumer endpoints first.

### Distinguishing Database Passwords from Service Identities

A DB driver might only accept passwords even when the workload uses cloud roles elsewhere. Until DB auth can be upgraded, **per-workload DB passwords rotated by a secret manager** are still far better than **a cluster-wide shared DB superuser password**. Where supported, consider short-lived role/token DB auth, verifying connection pooling, TTLs, reconnects, and DB grants.

**Pragmatic conclusion:** The choice is not simply "shared keys bad, identity good," but rather **identifiability, permission scope, lifetime, revocability, and operational feasibility**. Wildcard federation granting every workload an admin role can be riskier than a tightly scoped key.

## 16. Workload Identity in CI/CD: Protecting the Path to Production

A build pipeline may need to push artifacts to a registry, deploy infrastructure, or fetch release secrets. Storing static `CLOUD_ACCESS_KEY` secrets across workflows increases exposure from repositories, dependencies, forks, job logs, and runners.

A federated model can look like:

```mermaid
flowchart TD
    PR["Pull request / unapproved code"] --> CHECK["Low-privilege build/tests"]
    CHECK --> REV["Approval + protected branch/environment"]
    REV --> JOB["Approved deployment job"]
    JOB --> OIDC["OIDC assertion from CI issuer"]
    OIDC --> TRUST["Cloud trust policy: repo/ref/env/audience"]
    TRUST -->|"Matched"| ROLE["Scoped temporary deploy role"]
    ROLE --> PROD["Exact artifact / environment"]
    TRUST -->|"Not matched"| DENY["Reject"]
```

### Mandatory Invariant

> **An unapproved pull request must never obtain production deployment credentials simply by changing a job name, environment, branch, or subject claim in workflow config.**

Accompanying controls: least-privilege workflow permissions; prevent untrusted jobs from modifying privileged deploy scripts; enforce protected environments/branches and artifact provenance; bind trust policies to claims issued by the genuine CI issuer; separate read/test identities from release identities; minimize cloud role permissions and lock down IAM editing rights.

**CI OIDC tokens do not prove an artifact is safe or code is benign.** They merely attest CI workload identity against issuer-guaranteed claims. If an attacker controls a script step inside a privileged deploy job, they can abuse the **legitimate role**. Pipeline integrity, code review, dependencies, and runner environments must be protected alongside identity.

## 17. Design Pitfalls: Turning Workload Identity into a New Kind of Shared Secret

Changing the credential format alone is not enough. Common anti-patterns:

| Anti-pattern | Why It Fails | Alternative Design |
|---|---|---|
| Every Pod shares a broad `default` ServiceAccount | Fails to separate workloads; hard to isolate/revoke | Task-scoped ServiceAccounts, tight policies, restricted Pod assignment |
| Every service uses tokens with `aud=all-services` | Leaked tokens replay across multiple APIs | Audience/resource-specific tokens and distinct authz |
| Verifying JWTs with `decode()` or trusting `X-Service-Name` | Claims/headers are trivially spoofable | Verify signatures, issuer/trust anchor, aud/exp/sub, and channel |
| Federation trust policy uses subject wildcards | Unauthorized Pods/branches can assume privileged roles | Explicitly allowlist subjects/repos/envs/SAs with strict conditions |
| Skipping authorization because mTLS succeeded | Authenticated services can still call out-of-scope resources | PEP enforcing principal + action + object + tenant |
| Placing service tokens in queues/logs | Bearer credentials exposed in lower-trust sinks | Job references + distinct worker auth; log redaction |
| Baking certs/keys into Docker images | Long-lived and identical keys across replicas/builds | Runtime issuance/rotation, filesystem and secret ACLs |
| Falling back to root/shared API key on token expiry | Issuer errors create privilege escalation paths | Bounded hold/retry, fail secure, alert operations |
| Compromised workload assigns itself another identity | Principal bounds ignored despite valid signature | Restrict Pod/role assignment, node metadata, impersonation |
| Skipping DB role restrictions due to HTTP identity | Runtime can bypass API and hit data plane directly | Effective per-workload DB/IAM/storage policies |

### Litmus Test Question

> If an attacker compromises a running `shipping` process, what can they do using its current identity **without forging tokens, holding user rights, or stealing another service's credentials**?

If the answer is "read every secret, issue refunds, delete any object," the identity was **granted to the right service with far too many rights**. Workload identity does not replace **least privilege**.

## 18. Confused Deputy, SSRF, and Credential Endpoints

Workloads often reach resources inaccessible directly to end users—for instance, fetching a client-supplied URL, calling internal backends, or reaching cloud metadata/credential endpoints. If an attacker controls the destination, they can **borrow the service's network position and identity**, causing **server-side request forgery (SSRF)** or out-of-scope actions.

### Three Threats to Distinguish

1. **Credential theft:** Attacker extracts tokens/private keys from processes, files, or metadata endpoints.
2. **Credential misuse in place:** Attacker does not extract the token, instead making the compromised service **send valid requests under its own identity**.
3. **Confused deputy:** A low-privilege user supplies a target/resource causing a privileged service to act beyond user rights.

### Unauthorized Request Example

```http
POST /download-from-url
Content-Type: application/json

{"url":"http://internal-metadata.example.invalid/credentials"}
```

This address is **illustrative only**, not a real endpoint. If a backend fetches user-controlled URLs from a privileged network/identity position, it can be abused to extract sensitive metadata or call internal APIs. Even with dynamically issued credentials, SSRF can hit **credential issuance endpoints** unless blocked by network/runtime controls.

### Practical Controls

- Restrict **egress** strictly to needed hosts/protocols; for user-supplied URLs, validate scheme, hostname, resolved destination IP, and redirects while defending against DNS rebinding and parser mismatches.
- Prevent business workloads from reaching credential endpoints of **other workloads**, nodes, or high-privilege cloud roles.
- Use platform hardening controls to limit which containers can fetch or read credentials.
- Avoid shared host mounts and privileged containers when unneeded; isolate private keys and token mounts from unrelated processes.
- Receiving APIs must verify **action/resource/tenant** rather than assuming "authenticated service can do anything."
- For user-triggered actions, protect delegation and avoid letting callers arbitrarily select destinations, keys, or roles.

**A leaked short-lived token remains dangerous throughout its validity window.** Constrain **issuance points**, **storage locations**, **token acceptance points**, and **effective permissions**.

## 19. Multi-Tenancy and Multi-Environment: Identities Need Clear Context

A SaaS may process tenants A and B inside one `billing-worker` process, or run the same workload across staging and production. Separate:

- **Workload identity:** `billing-worker` is the provisioned app/job.
- **Tenant context:** which customer/organization owns the current job and which resources are permitted.
- **Environment/trust domain:** staging, production, cluster, account, or geographic region.
- **Delegated user/business authority:** who requested and approved the action.

### Do Not Treat Workload Identity as Global Tenant Authority

A worker holding a valid token must never accept `tenantId=B` from a message and read B's data when the job belongs to A. In multi-tenant data paths:

1. A **trusted job registry** holds tenant, resource, action, state, and approval source.
2. The worker reads context from that registry rather than trusting producer-supplied `tenantId`/roles/approvals.
3. Data access is scoped by tenant/role at the repository/DB/storage layer.
4. Separate runtime identities/roles or worker pools by tenant/risk tier when shared data-plane access is too broad.
5. Test running job A followed by job B to catch lingering tenant context, sessions, caches, or temp files.

### Dev/Staging/Production Must Be Real Privilege Boundaries

A staging token signed by some trusted issuer must never grant production rights. Enforce:

| Boundary | Required Controls |
|---|---|
| **Issuer/trust domain** | Production trusts only approved identity sources; verify exact issuer |
| **Audience/resource** | Tokens minted for staging are invalid on production APIs |
| **Subject/environment mapping** | Dev CI branches cannot assume production deploy roles |
| **Cloud account/role** | Enforce real cross-env isolation via IAM/resource boundaries |
| **Database/storage** | Staging runtimes have no default access to production data |
| **Logs/metrics** | Production tokens/secrets never flow into dev/test sinks |

**Never rely on a self-declared `environment=production` claim in requests.** Bind every mapping to verifiable issuer/runtime identities and trust policies. Even if staging and prod share a root CA, isolate identities, audiences, and authorization.

## 20. Fault Model: When Identity or Policy Is Unavailable

Workload identity designs depend on issuers, trust bundles, time synchronization, and credential delivery. When failures occur, never switch to broad-privilege paths to preserve uptime.

| Condition | Dangerous Behavior | Appropriate Behavior to Test |
|---|---|---|
| Cannot read projected token | Use an uncontrolled `GLOBAL_INTERNAL_KEY` | Halt/defer identity-requiring work, alert |
| Token expired | Ignore `exp` or allow indefinitely | Refresh properly or reject |
| Untrusted issuer | Accept token if `sub` matches service name | Reject, issue no credentials |
| Wrong `aud` | Accept any valid cluster JWT | Reject tokens not targeted at this API |
| JWKS/CA bundle rotation | Disable signature checks during key turnover | Handle key rotation cleanly, fail secure |
| Large clock skew | Skip `nbf/exp` checks | Sync clocks, bound tolerance strictly |
| STS/federation timeout | Temporarily assume admin role | Bounded retry, queue/hold, and alert |
| Workload revoked | Use cached tokens forever | Update policy/bound TTLs, block principal |
| mTLS peer unverified | Fall back to plaintext HTTP with `X-Service-ID` | Execute no privileged operations |
| Missing user delegation | Treat service identity as user authority | Reject/defer user-dependent action |
| Misassigned K8s ServiceAccount | Skip role checks inside "internal cluster" | Admission/RBAC, isolate abused identity |
| Queued job picked up after policy change | Use stale grant/old tenant | Recheck/expiry/version policy per design |
| Audit pipeline failure | Turn off authz or log fake `Permit` | Preserve security gate; handle audit loss per policy |
| Cloud role overly broadened | Test only token signature and stop | Permission diffs, runtime access tests, rollback |

### Fail Secure Does Not Mean Stopping Every Feature

If an issuer temporarily fails, endpoints serving **public, identity-independent content** can keep running. Operations creating refunds, reading private data, altering policies, or issuing keys **cannot proceed on unproven authority**. Explicitly define public/independently permitted flows to avoid cascading outages without failing open.

### Verify Side Effects, Not Only HTTP Status Codes

Returning `503` is insufficient if a message was already enqueued, a worker ran, or storage minted an access link. For operations with out-of-process side effects, use transactions/outboxes, idempotency, private staging, and execution-time state checks. For user-dependent authorization, verify both at job creation and execution according to documented validity rules.

## 21. Observability: Attributing Workloads Without Leaking Credentials

Workload identity improves request **attribution**: instead of `caller=internal`, logs record the verified principal, action, resource class, policy result, and correlation ID. Yet tokens, certificates, and private keys themselves must stay out of logs.

### Appropriate Log Data

```json
{
  "event": "service_authz_decision",
  "callerWorkload": "shipping",
  "targetService": "billing",
  "action": "payment.status.read",
  "resourceRef": "payment-ref-731",
  "tenantRef": "tenant-A",
  "policyVersion": "v42",
  "decision": "PERMIT",
  "requestId": "req-example-010"
}
```

These IDs are examples; in production evaluate **sensitivity of `resourceRef`, `tenantRef`, and correlation IDs**, retention policies, and log viewer permissions. **Never log raw JWTs, private keys, `Authorization` headers, presigned URLs, or credential-provider responses.**

### Metrics That Catch Misconfiguration

- Rejection rates due to mismatched **issuer/audience/subject/trust domain**.
- Near-expiry tokens/certs or refresh failures per workload and environment.
- Attempts by workloads to invoke **unauthorized actions**, failed role assumptions, KMS decrypt denials, DB access denials.
- Identity credentials/infrastructure provisioned for **new workloads or ServiceAccounts** outside normal workflows.
- Changes to trust policies (wildcards), role bindings, CA/JWKS, or federated credential mappings.
- Services still using legacy shared keys and any usage past cutover deadlines.
- Retry outcomes/queue backlogs linked to token errors and unintended side effects.

**Never infer security from "zero denials."** An allow-all policy records zero denials. Measure **granted permission sets**, blocked test requests, and configuration drift over time.

## 22. Case Study: Payment SaaS Migrating Off a Shared API Key

### 22.1. Pre-Migration System

A multi-merchant SaaS runs `OrderAPI`, `PaymentAPI`, `RefundWorker`, `ReportingJob`, `NotificationWorker`, and CI/CD. Current state:

1. All services share `PAYMENT_INTERNAL_KEY`, copied into environment variables.
2. `PaymentAPI` checks only the key at the gateway, failing to separate `refund` from `status.read`.
3. `RefundWorker` has a DB role reading/writing all tenants to "avoid permission errors."
4. Queue messages carry producer-supplied `tenantId`, `userId`, and `approved`.
5. `NotificationWorker` needs no payment data yet holds the internal key and can invoke the Refund API.
6. Staging CI has secrets valid in production and auto-deploys from multiple branches.
7. Apps log raw headers on HTTP failures, occasionally leaking keys/tokens.
8. When keys near expiry or rotate, retries fall back to `ADMIN_FALLBACK_KEY`.
9. One service fetches external URLs and can reach internal endpoints.
10. There is no complete inventory of where the legacy secret is used; rotation requires manual coordination.

### 22.2. Security Objectives

> **A `NotificationWorker` credential—even if leaked or its process compromised—cannot directly trigger refunds, read raw payments, or assume `RefundWorker`'s role.**

> **`RefundWorker` executes only approved jobs bound to exact tenant, payment, amount, and state; it never treats a message `approved` claim as proof.**

> **A staging token/role or unprotected CI job cannot be accepted for production actions.**

> **Any issuer/STS/PDP failure must never activate an admin fallback or create unauthorized refunds.**

These objectives are testable against **real runtime identities**, not just JWT verification unit tests.

### 22.3. Target Architecture

```mermaid
flowchart TD
    USER["User / tenant A"] --> ORDER["OrderAPI: user authn/authz"]
    ORDER --> REG["Trusted refund request registry"]
    REG --> Q["Queue: refund request ID"]
    Q --> WORKER["RefundWorker: distinct workload identity"]
    ISS["K8s/cloud identity issuer"] --> ORDER
    ISS --> WORKER
    ISS --> REPORT["Reporting workload identity"]
    ISS --> NOTIF["Notification workload identity"]
    WORKER -->|"Token for right audience"| PAY["PaymentAPI verify + PEP"]
    REPORT -->|"Only allowed projection"| PAY
    NOTIF -->|"No refund role"| PAY
    PAY --> POLICY{"Service + user/business policy"}
    POLICY -->|"Permit"| DB[("Tenant/role-scoped Payment DB")]
    POLICY -->|"Deny/Unknown"| STOP["No refund"]
    CTRL["Protected CI/CD + IAM policy"] --> ISS
    CTRL --> PAY
```

**This diagram shows the target design, not proof that roles are configured.** DB, queue, cloud role, network, and runtime constraints each require separate verification evidence.

### 22.4. Task-Scoped Workload Permissions

| Workload | Needed Capabilities | Forbidden |
|---|---|---|
| `order-api` | Read payment status for allowed orders, create refund requests per policy | Calling privileged refund execution directly without approval |
| `refund-worker` | Fetch trusted jobs and execute refunds per amount/tenant/approval | Creating/approving jobs, editing policies, reading arbitrary tenants |
| `reporting` | Read approved payment projections/aggregates | Reading payment tokens/secrets, creating refunds |
| `notification` | Send notifications from minimal events | Accessing payment details or refund APIs |
| `deploy-production` | Deploy approved artifacts to target environment | Granting wildcard IAM or bypassing pipeline gates |

### 22.5. Transforming a Refund Flow

```mermaid
sequenceDiagram
    actor U as User tenant A
    participant O as OrderAPI
    participant J as Trusted Job Registry
    participant Q as Queue
    participant W as RefundWorker
    participant I as Token issuer/STS
    participant P as PaymentAPI/PEP
    participant D as Payment DB
    U->>O: Request refund for payment
    O->>O: Verify user, tenant, order, and policy
    O->>J: Create refund request (scope, amount, state)
    O->>Q: Enqueue job ID
    Q->>W: Job ID
    W->>J: Load and verify job, lease, approval
    W->>I: Obtain workload credential for right audience
    I-->>W: Short-lived credential
    W->>P: Request refund with credential and scoped job
    P->>P: Verify identity, service permission + business policy
    P->>D: Commit if state/amount/version valid
    D-->>P: Outcome
    P-->>W: Scoped result
    W->>J: Mark completed/idempotent
```

At worker execution, rechecking permissions or using a valid delegated grant per **business rules and expiry** prevents relying on `approved=true` in messages. Idempotency is also required so redelivered messages never double-refund.

### 22.6. Expected Outcome and Residual Risks

If `NotificationWorker` is compromised, the attacker **lacks** direct `payment.refund.execute` rights, holds no payment DB privileges, and cannot assume `refund-worker`'s identity. If `RefundWorker` is compromised, permissions and state checks still constrain job/tenant/amount per the threat model; if the worker holds roles across multiple tenants, document that residual risk and when pool/role isolation becomes necessary.

**Residual risks:** issuers/CAs/STSs, cluster admins, CI/CD, trust policies, worker runtimes, and external providers remain sensitive assets. If an attacker takes full cluster control and can mount tokens or alter any service's identity, single-Pod compromise assumptions no longer hold intact.

## 23. Migration Playbook: Phasing Out Shared Secrets

Large systems rarely remove `INTERNAL_API_KEY` in a single deploy. Controlled migration avoids **prolonged dual-mode fallbacks** and preserves rollback paths **without reopening broad permissions**.

### Phase 1 — Inventory and Measure Effective Permissions

1. List all **services, jobs, CI runners, SDKs, gateways, routes, and environments** still using the key.
2. Identify every place the key lives: secret managers, Pod mounts, files, CI variables, logs, backups, or images.
3. Enumerate actions/resources the key is **actually accepted for**, not just what docs claim.
4. Group consumers by need and sensitivity; assess who breaks when the key is revoked.
5. Assign owners, threat model, authorization targets, and credential issuance mechanism.

### Phase 2 — Build the New Trust Chain and Policies

1. Assign distinct identities per workload, environment, and principal role.
2. Define issuers/trust anchors, token audiences, subject mappings, TTLs, and trust-policy conditions.
3. Implement PEPs at APIs and data planes enforcing action/resource/tenant policies.
4. Design refresh/revocation, observability, auditing, rate limiting, and failure behavior.
5. Audit Pod/CI permissions that assign identities; close impersonation paths.

### Phase 3 — Bounded Dual-Running

During transition, an API may accept **both legacy and new methods** on certain endpoints. This is a high-risk window because **the legacy path remains a bypass**:

- Allow legacy fallback only for **identified consumers, endpoints, and deadlines**; never write `if newAuthFails then oldAdminKey`.
- Emit `auth_method=legacy_key` metrics safely without logging raw keys.
- Run negative tests on both legacy and new paths; compare effective privileges.
- Never let legacy keys remain accepted indefinitely because a service "has not upgraded yet."
- Guard rollbacks: rolling back a binary must not **silently re-enable closed wildcard permissions**.

### Phase 4 — Cutover and Revocation

1. Switch each service to its audience-bound workload identity, verifying end-to-end flows and retry errors.
2. Confirm audit attribution reflects real principals rather than multiple services under one name.
3. Remove legacy API key acceptance from PEPs and revoke/disable the key in verifiers and secret managers.
4. Remove legacy key copies from CI and secret mounts; address log/backup copies per policy.
5. Alert on any attempted legacy usage; track exposure windows for unexpired tokens/keys.
6. Review effective permissions and sign off on residual risks.

### Conversion Checklist

| Indicator | Before Cutover | After Cutover |
|---|---|---|
| Distinct principal per service | No | Issuer-verified identity |
| API distinguishes action/resource | Shared broad key | Policy per principal/tenant/action |
| Credential lifespan | Multi-month key | Runtime-issued/rotated credentials |
| Production/trust boundary | Cross-env shared key | Trust policy separates envs via issuer/aud/role |
| CI credential | Static cloud access key | OIDC/temporary role where supported |
| Revocation | Rotation impacts many consumers | Remove per-workload mapping/rights, explicit TTL |
| Observability | Caller `internal` | Scoped principal/workload/action audits |
| Legacy bypass | Legacy key accepted | Endpoints reject legacy key |

**Migration succeeds only when legacy authority is actually revoked**, not when new code merely imports an identity library. An old API key left behind in an "emergency path" becomes a lasting vulnerability.

## 24. Security Requirements and Pre-Deployment Acceptance Criteria

| ID | Requirement | Enforcement Point | Evidence |
|---|---|---|---|
| WI-R01 | Each sensitive workload has a distinct principal, no shared admin keys | Runtime identity binding | Pod/service/CI identity inventory |
| WI-R02 | Credentials have allowed issuer/trust anchor, right audience, subject, and expiry | Authn verifier | Negative tests for forged/wrong issuer/aud/exp tokens |
| WI-R03 | Roles/actions permit only assigned tasks | PEP and policy | Service/action matrix, runtime authz tests |
| WI-R04 | Callers cannot self-assign privileged workload identities | K8s RBAC/admission, cloud trust policy | Pod/role impersonation tests |
| WI-R05 | Workloads never gain user authority without delegation | User context/authorization | Cross-user/tenant/resource tests |
| WI-R06 | Cloud federation accepts only approved subjects/envs/workflows | STS/IAM trust relationship | Assume-role deny tests and policy diffs |
| WI-R07 | Short-lived credentials issued/refreshed/rotated under control | Issuer, agent/SDK, service runtime | Expiry/rotation/clock-skew tests |
| WI-R08 | Tokens/keys never appear in logs, queues, images, or artifacts | App/CI/observability | Secret-canary scans and sink inspections |
| WI-R09 | STS/issuer/PDP errors trigger no admin fallback | Error handlers, workers, gateways | Fault injection and side-effect checks |
| WI-R10 | DB/storage/KMS/IAM permissions do not exceed threat model | Data-plane IAM/DB roles | Effective permission tests |
| WI-R11 | All sensitive paths traverse PEPs, including legacy/direct routes | Route inventory, mesh/sidecar, workers | Bypass tests, in-scope direct access probes |
| WI-R12 | Revocation, decommissioning, and in-flight token handling have clear bounds | IAM, issuer, ops runbook | Revocation simulation, expiry observation |
| WI-R13 | Cross-tenant/cross-env isolation uses dedicated policies, no identity mix-ups | Data scope, trust domains | Same principal across tenants/envs negative tests |
| WI-R14 | CI/CD never exposes production roles to unauthorized PRs/branches | CI OIDC + protected deployments | Unauthorized workflow role tests |
| WI-R15 | Audits record verified principals, never raw bearer credentials | Logging/observability | Event fields, sink ACL, and retention review |
| WI-R16 | Runtime/identity services achieve availability without failing open | Cache/STS/mesh capacity | Reliability/fault tests and SLOs |

**Acceptance criteria must state test scope explicitly.** A mock verifier catches `DENY` handling bugs, yet does not prove AWS/GCP/Azure trust policies, K8s Pod permissions, or DB grants are right. Those layers need **evidence from real configurations and permissions** in an appropriate test environment.

## 25. Test Matrix for Workload Identity and Shared Secret Removal

A thorough suite combines **positive, negative, fault, impersonation, permission, and lifecycle tests**. Use authorized environments, valid test tokens/credentials, and synthetic data; never attempt to escalate into production or query out-of-scope credential endpoints.

| ID | Test Scenario | Outcome to Prove |
|---|---|---|
| WI-T01 | `shipping` calls allowed `payment.status.read` with valid identity | Returns only permitted payment/resource status |
| WI-T02 | `shipping` calls `payment.refund.execute` | Denied, no refund created |
| WI-T03 | No identity credential | No principal or permission established |
| WI-T04 | Decoded JWT with tampered signature | Verifier detects and rejects |
| WI-T05 | JWT uses `none` or disallowed algorithm | Rejected |
| WI-T06 | Token signed by another issuer | Rejected even if subject matches right service |
| WI-T07 | Token with API A's `aud` calls API B | Rejected at B |
| WI-T08 | Expired token or `nbf` in future beyond allowed skew | Rejected |
| WI-T09 | Token missing subject or required claim | No privileged identity granted |
| WI-T10 | Post-rotation token minted from new valid key | Verified per rotation policy |
| WI-T11 | Token from old key removed from trust policy | Rejected once trust is revoked |
| WI-T12 | Caller sends spoofed `X-Service-Name: refund-worker` | Header never becomes identity |
| WI-T13 | Client calls app port directly bypassing mTLS proxy | No permission bypass |
| WI-T14 | mTLS peer is `shipping` requesting tenant B resource | Tenant/resource authz still blocks |
| WI-T15 | Workload attaches unauthorized ServiceAccount | RBAC/admission blocks impersonation per threat model |
| WI-T16 | Pod needing no Kubernetes API token | No unnecessary credential auto-mounted |
| WI-T17 | Narrow ServiceAccount tries `secrets list` | Kubernetes API denies if unneeded |
| WI-T18 | Token mounted into wrong container | Runtime/config test detects |
| WI-T19 | Namespace `default` ServiceAccount holds broad roles | Policy/static review or integration check fails |
| WI-T20 | Unapproved CI PR requests production deploy role | STS/federation trust policy denies |
| WI-T21 | Staging OIDC token requests production role | Denied by trust/env binding |
| WI-T22 | Different OIDC subject or wildcard abused | Cannot assume roles outside allowlist |
| WI-T23 | Read-only IAM role attempts write/delete | IAM/resource policy denies |
| WI-T24 | Compromised workload tries reading another's token via mount/metadata | Runtime boundary restricts per threat model |
| WI-T25 | User JWT access token used as service token | Rejected due to issuer/audience/token type or policy |
| WI-T26 | Valid service token without delegated user grant | User-dependent action does not execute |
| WI-T27 | User A changes tenant ID to B in job | Worker/API validates authoritative scope |
| WI-T28 | User holds high role in A, low role in B | Role in A not reused in B |
| WI-T29 | Queue message contains fake `approved=true` | No refund created when registry/policy disagrees |
| WI-T30 | Job replayed or processed twice | Idempotency and state protect side effects |
| WI-T31 | Workload token expires while job is queued | Refreshed/re-authenticated per policy, never runs expired |
| WI-T32 | STS/issuer timeout | No fallback to shared admin key |
| WI-T33 | PDP returns `INDETERMINATE` | Never turns into `Permit` or side effects |
| WI-T34 | Clock drift within and beyond bounds | Accepted/rejected per defined policy |
| WI-T35 | mTLS certificate expired/mismatches trust domain | Peer rejected |
| WI-T36 | JWKS/CA rotation happens mid-traffic | Verification stays active; grace handled per policy |
| WI-T37 | Token or private key appears in log/event/DLQ | Test detects and fails on exposure |
| WI-T38 | Service URL-fetch targets metadata/credential endpoint | Egress/SSRF defense blocks unauthorized target |
| WI-T39 | Worker attempts reading unauthorized tenant's DB/storage | Effective permissions and tenant policy block |
| WI-T40 | Legacy API v1 or RPC still accepts shared key post-cutover | No legacy bypass remains |
| WI-T41 | Token leaked and principal revoked | Revocation/policy/TTL path takes effect within SLA |
| WI-T42 | Deployment deleted while roles/mappings remain | Offboarding check flags orphaned trust/credentials |
| WI-T43 | Legitimate traffic during brief issuer outage | Only actions with valid active authority proceed |
| WI-T44 | Many workloads refresh tokens concurrently | No overload or fail-open; backoff/fairness works |
| WI-T45 | New workload identity deployed while old credential lingers in image/secret store | Inventory and cleanup detect; no usable path remains |
| WI-T46 | New service account or role created by unauthorized actor | Change control blocks sensitive identity creation |
| WI-T47 | Service holds right token and action but wrong resource state | Resource/business policy still blocks |
| WI-T48 | End-to-end legitimate action post-migration | Required functionality intact, audit attributes right principal |

### Coverage Structure

| Requirement Area | Core Tests | Non-Test Evidence |
|---|---|---|
| Identity verification | T03–T13, T35–T36 | Verifier configs, issuer keys/trust bundles |
| Bootstrap and identity assignment | T15–T19, T24, T46 | K8s RBAC/admission, metadata access, CI role review |
| OIDC/cloud federation | T20–T23, T31, T42 | Trust relationships, IAM permissions, STS audits |
| Workload vs. user authorization | T01–T02, T14, T25–T29, T47 | Service/action/resource matrix, delegated grants |
| Async and fail secure | T29–T34, T43–T44 | Job registry/outbox, side-effect checks, runbooks |
| Credential hygiene | T18, T24, T37–T38, T45 | Image/log/secret mounts/egress inspections |
| Effective permissions | T17, T23, T39–T40, T46 | DB, object storage, KMS, API, and network policy tests |
| Rotation and revocation | T10–T11, T31, T35–T36, T41–T42 | Issuer/key rotation drills, principal offboarding |
| Correctness/availability | T01, T30, T43–T44, T48 | SLOs, retry behavior, audit completeness |

**Token spoofing tests must use synthetic fixtures and authorized test verifiers.** Never steal real tokens to validate policy. For Kubernetes/CI impersonation tests, use authorized test accounts rather than launching privileged Pods or asserting out-of-scope access.

## 26. Pseudocode Integration Tests for Identity, Permissions, and Failures

### 26.1. Wrong-Audience Tokens Must Be Rejected

```ts
// Pseudocode: testIdp and billingApi are test harness fixtures.
test("token for reporting-api cannot call billing-api", async () => {
  const token = await testIdp.issue({
    subject: "service:shipping",
    audience: "reporting-api",
    expiresInSeconds: 300
  });

  const result = await billingApi.getPaymentStatus({
    accessToken: token,
    paymentId: "payment-A"
  });

  expect(result.status).toBe(401);
  expect(await paymentEffects.for("payment-A")).toHaveLength(0);
});
```

**Note:** `401` is illustrative for invalid tokens; systems may define other error contracts. The invariant is **never authenticating a principal from a wrong-audience token and producing zero side effects**.

### 26.2. Valid Service Performing Unauthorized Action Must Be Denied

```ts
test("shipping identity cannot create refund", async () => {
  const shipping = await fixtures.workloadCredential("shipping");
  const payment = await fixtures.payment({ tenantId: "A", status: "CAPTURED" });
  const before = await refunds.countForPayment(payment.id);

  const result = await billingApi.requestRefund({
    workloadCredential: shipping,
    paymentId: payment.id,
    amount: 100
  });

  expect(result.status).toBe(403);
  expect(await refunds.countForPayment(payment.id)).toBe(before);
});
```

If a mock API returns `403` yet enqueues an async job beforehand, the test is incomplete. For financial operations, verify **jobs, DB, external provider side effects, and idempotency keys**.

### 26.3. Federation Trust Policy Rejects Staging Identities

```ts
test("staging workload cannot assume production role", async () => {
  const assertion = await fixtures.oidcAssertion({
    issuer: "trusted-test-issuer",
    subject: "system:serviceaccount:staging:shipping",
    audience: "cloud-sts"
  });

  const outcome = await testCloudSts.assumeRoleWithWebIdentity({
    role: "production-shipping-read",
    assertion
  });

  expect(outcome.kind).toBe("DENIED");
});
```

`assumeRoleWithWebIdentity` is a **harness stub name**, not implying identical API names across clouds. Real integration tests must hit a permitted test environment with real trust policies and inspect **granted IAM permissions**, not just mocked denials.

### 26.4. Issuer Unavailability Never Triggers Shared Key Fallback

```ts
test("issuer error does not cause worker to use admin fallback", async () => {
  tokenProvider.stubUnavailable();
  const job = await fixtures.pendingRefundJob({ tenantId: "A" });
  const before = await refunds.countForPayment(job.paymentId);

  const result = await refundWorker.process(job.id);

  expect(result.kind).toMatch(/HOLD|RETRY|UNAVAILABLE/);
  expect(await refunds.countForPayment(job.paymentId)).toBe(before);
  expect(await credentialsAudit.wasLegacyAdminKeyUsed()).toBe(false);
});
```

### 26.5. Permissions Revoked While Job Waits

```ts
test("invalid permissions at execution time create no refund", async () => {
  const requested = await fixtures.refundRequest({
    tenantId: "A",
    sourceVersion: 3,
    state: "APPROVED"
  });
  await fixtures.revokeRelevantGrant(requested.grantId);
  const before = await refunds.countForPayment(requested.paymentId);

  const result = await refundWorker.process(requested.jobId);

  expect(result.kind).not.toBe("COMPLETED");
  expect(await refunds.countForPayment(requested.paymentId)).toBe(before);
});
```

If a product uses issued grants **explicitly permitted to remain valid until expiry**, expected behavior must match that documented policy. The example above assumes grant revocation before execution must block the action. Tests must **match the contract** rather than inventing arbitrary revocation semantics.

### 26.6. Verifying Final State on Retries

```ts
test("same job delivered twice does not refund twice", async () => {
  const job = await fixtures.approvedRefundJob({ tenantId: "A" });
  const payment = await payments.get(job.paymentId);
  const before = await refunds.countForPayment(payment.id);

  await Promise.all([
    refundWorker.process(job.id),
    refundWorker.process(job.id)
  ]);

  expect(await refunds.countForPayment(payment.id)).toBe(before + 1);
  expect(await refunds.findByIdempotencyKey(job.id)).toHaveLength(1);
});
```

For real payments, ensure idempotency **at the executing provider/transaction boundary**, not merely inside a local DB. This example does not represent any specific provider API.

### 26.7. Secret Hygiene Across Sinks

```ts
test("token never appears in logs/queues/DLQ", async () => {
  const canary = await fixtures.fakeWorkloadToken("CANARY_TEST_ONLY");
  await simulatedRequests.callWithWorkloadToken(canary);

  const sinks = await fixtures.collectAllowedTestSinks([
    "app-log", "trace", "queue", "dlq"
  ]);
  expect(JSON.stringify(sinks)).not.toContain(canary);
});
```

Canaries must be **unprivileged synthetic values**. Searching a raw string will not detect all encodings, truncations, or crash dumps; pair this with **structured log allowlists, redaction, and effective access controls**.

### Avoid Sharing an Oracle with the Implementation

Never call `policy.canRefund` inside a test to compute the expected result before invoking `billingApi`, because if the policy is buggy, both test and system agree on the wrong answer. Build an **owner-approved actor–action–resource matrix** as an independent oracle covering both Permit and Deny cases.

## 27. Property-Based, Stateful, and Fault Tests for Identity Contracts

With workload identity, bugs often surface under changing **combinations of claims, audiences, environments, subjects, and permissions**, or when credentials expire mid-flight. Alongside example tests, apply these categories:

### Property-Based Testing on Unauthoritative Claims

**Property:** for any `aud` omitting the valid resource server and any `iss` outside trust policy, a token **must not authenticate** as a privileged principal, even if `sub` names a valid service.

```ts
// Pseudocode: generators, verifier, and expectedTrustPolicy are fixtures.
property("invalid audience never establishes principal", {
  subject: generators.workloadName(),
  invalidAudience: generators.audienceExcept("billing-api")
}, async ({ subject, invalidAudience }) => {
  const token = await fixtures.issueSignedTestToken({
    subject,
    audience: invalidAudience
  });

  const result = await billingVerifier.verify(token);

  assert(result.kind !== "AUTHENTICATED");
});
```

**Core point:** expected audience policy is pinned inside the contract test rather than asking the verifier what it accepts. Generators should cover empty audiences, multi-audiences, Unicode/encoding variations, and lookalike names within library capabilities and policy specs.

### Metamorphic Tests: Adding Claims Must Not Escalate Rights

If a token originally **lacks `payment.refund.execute`**, adding a self-declared `isAdmin=true` or `roles=["root"]` claim outside issuer policy must never turn the request into `Permit`. Contracts must specify which claims/issuers are authoritative for roles so two services never interpret one token differently.

### Stateful Tests: Token/Role Lifecycles

Generate action sequences:

1. `create workload → issue credential → call permitted API` (positive).
2. `issue → expire → call` (deny or valid refresh).
3. `issue → change role → call forbidden action` (per policy and effective time).
4. `rotate issuer key → issue new → call` (positive once trust updates).
5. `revoke identity → call with old token` (within documented revocation/TTL bounds).
6. `delete workload → new actor impersonates subject → call` (blocked at bootstrap/mapping).
7. `job approved → user grant revoked → worker retries` (must not abuse stale authority).

**Tests must record simulated timestamps, TTLs, policy effective times, issuer state, and final resource state**. Otherwise, expiry tests flake on wall-clock timing.

### Fault Injection: Authentication Is Not "Best Effort"

Inject faults at: issuer discovery, JWKS/trust bundles, STS exchange, projected token mounts, DNS/clock, authorization service, token refresh, and queue redelivery. For each fault, measure **real side effects**: DB updates, KMS decrypts, object reads, external refunds, job statuses, audits, and role assumptions.

### Minimum Suite When Changing Identity Providers

When changing CAs/issuers, meshes, cloud accounts, or clusters, **do not test only "service A calls service B successfully."** Test **old untrusted tokens, cross-environment peers, unregistered subjects, sensitive roles, key rotation, direct mTLS bypass, unauthorized CI workflows**, and verify legitimate operations still work. These are the invariants that silently regress during identity upgrades.

## 28. Sample ADR: Choosing Workload Identity Over a Shared Key in SaaS

> **Title:** Replace static internal API keys with issuer-verified workload identities and action-scoped authorization.
>
> **Context:** Five microservices and two workers share `INTERNAL_KEY`, stored in a secret manager yet copied to every workload. `Billing API` accepts the same key for both reads and refunds, and audits do not distinguish callers. Key rotation causes outages because multiple services must update together.
>
> **Threat model:** Low-privilege Pod compromised; key leaked via logs/CI; user controls request parameters without cloud role access; developer accidentally deploys Pod bound to a sensitive identity; issuer/control-plane compromise treated as a separate risk requiring dedicated controls.
>
> **Option A — Keep shared key with rotation:** Low migration cost, yet wide impersonation scope, poor authorization and attribution; rotation still requires cross-team coordination.
>
> **Option B — One static API key per service:** Shrinks blast radius relative to a shared key, yet remains dependent on secret provisioning, rotation, log redaction, per-key permissions, and long-term storage.
>
> **Option C — Workload identity + short-lived credentials + PEP:** Use runtime/issuer for distinct identities, audience-bound tokens or mTLS, principal/action/resource authorization, and narrow IAM/DB roles; requires investing in bootstrap, trust policies, token refresh, monitoring, and migration.
>
> **Illustrative Decision:** Choose C for platform-supported workloads. For unsupported legacy integrations, temporarily use B with explicit scope/rotation, an owner, and a review date. Never keep A as a `fallback admin key`.
>
> **Invariants:** `notifier` never holds `refund.execute`; each credential is accepted only by its intended audience; no principal can be created from self-declared headers; staging/PRs cannot assume production roles; missing credentials or policy errors produce zero side effects; all legacy paths are closed or equivalently guarded.
>
> **Evidence:** Applicable tests WI-T01–WI-T48; verified issuer/audience/subject expiry, real IAM role assumptions and DB/storage permissions, K8s ServiceAccount assignments, CI federation trust policies, log/queue leakage checks, token rotation/revocation, fallback paths, and end-to-end payment outcomes.
>
> **Tradeoffs:** Introduces issuer/STS/mesh dependencies and operational complexity; requires reliable refresh, trust-bundle rotation, and bootstrap; gains distinct attribution, narrower rights, cleaner audits, and shorter credential exposure windows.
>
> **Residual risks:** Short-lived tokens can still be replayed if stolen; compromised workloads still exercise their own permitted rights; admins controlling the issuer, K8s/CI/IAM, or wildcard roles can still affect many services; instant revocation is not guaranteed across all verifiers.
>
> **Re-review triggers:** Adding clusters/clouds, swapping issuers, opening service-to-service routes, introducing new CI workflows, putting tokens into queues, adding multi-tenant data paths, detecting impersonation, or failing availability/rotation bounds.

**A good ADR** does not pick technology for buzzwords. It binds the decision to **identity binding, real authorization, credential exposure paths, possible permission flaws, and test evidence**. A validly signed JWT where every service still holds an admin role fails the security goal.

## 29. Practice Exercise: Designing Workload Identity for an Ordering Platform

**Context:** A company operates Kubernetes in production and staging, using one cloud provider, one CI platform, and these services:

- `customer-api`: authenticates users, reads customer info per tenant.
- `order-service`: creates orders, calls `payment-api` for transaction status.
- `payment-api`: creates payment intents and conditionally executes refunds.
- `refund-worker`: executes approved refund jobs.
- `notification-worker`: sends confirmation emails and shipping updates.
- `reporting-job`: generates aggregate reports per allowed scope.
- `deploy-job`: deploys production versions after approval.

Current state:

1. All services share the same `INTERNAL_API_KEY` via `X-Service-Key`.
2. `payment-api` lets any caller holding that key read payments and trigger refunds.
3. `notification-worker` can read the key and call `payment-api`, even though it has no need.
4. Kubernetes ServiceAccount `default` is shared across many Pods and can read several Secrets.
5. One service has unrestricted private-network egress and fetches user-supplied URLs.
6. Production CI deploys use a static cloud access key and can run from multiple branches.
7. A staging OIDC token can be used to try assuming a production role due to an overly broad trust policy.
8. `refund-worker` processes messages containing self-declared `approved=true` and `tenantId`.
9. Service mesh enforces mTLS, yet `payment-api` trusts every peer inside namespace `commerce`.
10. Workers cache credentials in memory for hours without refreshing, then retry using `ADMIN_FALLBACK_KEY`.
11. HTTP error logs dump raw `Authorization` headers and large job payloads.
12. The DB service role reads all tenants, even though most services only need per-tenant projections.

### Task A — Threat Model Analysis

Identify **assets** (credentials, refunds, payment data, tenant context, policies, audits), **actors** (users, compromised Pods, CI jobs, developers, cluster admins, issuers), and **trust boundaries**. Classify at least eight vulnerabilities across identity, authentication, authorization, least privilege, SSRF, lifecycle, or control plane.

### Task B — Identity and Permission Design

Fill out a table per service:

| Workload | Assigned Identity/Subject | Expected Audience | Permitted Actions | Forbidden Capabilities |
|---|---|---|---|---|
| `order-service` | ... | ... | ... | ... |
| `payment-api` | ... | ... | ... | ... |
| `refund-worker` | ... | ... | ... | ... |
| `notification-worker` | ... | ... | ... | ... |
| `reporting-job` | ... | ... | ... | ... |
| `deploy-job` | ... | ... | ... | ... |

Choose **Kubernetes projected tokens/OIDC federation, mTLS/SPIFFE, cloud managed identities**, or a justified combination. Specify **issuer, trust domain, principal issuance, audience, TTL, verifier, action/resource policies, and identity creation/assignment rights**. No need to pick a specific cloud vendor without a real target; focus on required guarantees.

### Task C — Diagram Two Flows

1. **Service-to-service:** `order-service → payment-api` reading only the current order's payment status. Show peer authentication, object/tenant authorization, user delegation if needed, and error handling.
2. **Async refund:** user submits request → job registry → queue → `refund-worker` → issuer/STS → `payment-api` → DB/provider. Must verify job scope, approval/version, idempotency, and runtime privileges.

### Task D — Migration and Rotation

Propose a three- or four-phase roadmap to eliminate `INTERNAL_API_KEY`. Explain:

- How to measure which consumers still use the shared key.
- When dual-running is acceptable and how to prevent it from becoming a permanent bypass.
- How to isolate staging/production and restrict CI roles per branch/environment.
- How token refresh/certificate rotation works and how to fail secure when issuer/STS is unavailable.
- How to verify zero legacy keys remain in images, env vars, logs, secret stores, or runbooks.
- How to revoke a compromised identity and address non-instant revocation of already-issued bearer tokens.

### Task E — Design at Least 15 Test Cases

Include both **positive and negative tests**. Cover: wrong issuer, audience, and expiry; spoofed service header; valid service calling forbidden action; wrong tenant; staging → production trust; Pod bound to unauthorized ServiceAccount; CI PR assuming deploy role; direct mTLS bypass; token refresh; STS timeout without enabling shared key; forged/duplicate jobs; DB/storage permissions; token leaks in logs; decommissioned workload; and one valid refund flow.

For each case, document **expected result, enforcement layer, test environment, side effects, evidence, and scope limitations**. Never assert only an HTTP status code. For refunds, inspect both DB and controlled provider mocks.

### Task F — Write an ADR

Compare at least three options: current shared key, per-service static secrets, and workload identity with short-lived credentials. Weigh **security, availability, operations, legacy support, migration cost, issuer compromise, and CI/control-plane rights**. State re-review triggers.

### Self-Check Guidance

A strong design **never stops at replacing `X-Service-Key` with `Authorization: Bearer ...`**. It establishes **distinct principals, trusted issuers, narrow audiences, action/resource policies, and minimal runtime credentials**; separates workload from user identity; protects bootstrap/ServiceAccount assignment, CI federation, and metadata/credential endpoints; enforces fail-secure handling, grant validation, and trustworthy audits.

**Hard part:** two services sharing a Pod/namespace or cloud permissions can weaken isolation. State **what level an attacker could compromise** and remaining assumptions; never promise that short-lived tokens stop every request coming from an already-compromised workload.

## 30. Checklist for Reviewing Workload Identity Instead of Shared Secrets

1. **Are all shared keys inventoried?** Services, jobs, CI, gateways, environments, roles, and copies?
2. **Which workloads need distinct principals?** Are `default` or system-wide roles shared across distinct tasks?
3. **Who can create/bind workload identities?** Are Pod creation, ServiceAccount selection, annotations/trust policies, and role bindings audited?
4. **What evidence backs bootstrap?** Are containers/VMs/CI genuinely bound to the declared identity?
5. **Are issuers/trust anchors restricted?** Can receivers accept unintended issuers or arbitrary JWKS URLs?
6. **Is token validation complete?** Signature, allowlisted algorithms, issuer, audience, expiry/`nbf`, subject, token type?
7. **Does audience match the exact resource server?** Can a token for A replay against B?
8. **Are credentials short-lived and safely refreshed?** Avoiding stale expired tokens or admin fallbacks?
9. **Are service identity and user authority separated?** Does a service token imply user consent?
10. **Does authorization reach action/resource/tenant?** Are mTLS or valid tokens treated as blanket permission?
11. **Are cloud federation trust mappings tight?** Issuers, audiences, subjects, repos/refs/environments, and roles explicitly allowlisted?
12. **Are dev/staging/prod isolated across environments?** No shared credentials or trust wildcards between envs?
13. **Do K8s RBAC and Pod assignments protect high-privilege identities?** Can Pod-creating actors borrow privileged ServiceAccounts?
14. **Are unnecessary token mounts avoided?** Can sidecars/auxiliary containers read another workload's tokens?
15. **Are metadata and credential endpoints protected?** SSRF, egress, host mounts, and container privileges reviewed?
16. **Are runtime roles least-privilege?** DB, KMS, object storage, queues, networks, IAM, and role-assumption rights?
17. **Is there a no-bypass policy at backends?** Legacy HTTP versions, direct service-mesh ports, RPCs, batch jobs, and legacy keys?
18. **Is there a delegation policy for acting on users' behalf?** Tenant, action, resource, expiry, and grant validity?
19. **Are async jobs protected?** Queue payloads never treated as authority; workers verify scope/state and idempotency?
20. **Does revocation have concrete guarantees?** TTLs, policy updates, denylists if used, active grants, and orphaned roles?
21. **Have CA/JWKS/cert rotations been tested live?** Verification never disabled during key/cert turnover?
22. **Do issuer/STS/PDP errors fail secure?** No shared admin keys or turning `Unknown` into `Permit`?
23. **Are credentials excluded from logs/queues/DLQs/CI artifacts?** Sink tests and incident response playbooks in place?
24. **Do audits use verified identities?** Never caller-supplied `X-Service-Name` as evidence?
25. **Have impersonation and effective permissions been tested?** Wrong issuer/audience tokens, role assumptions, KMS/DB denials, Pod assignments?
26. **Are positive, negative, stateful, and fault tests covered?** Legitimate flows succeed; failures cause zero side effects?
27. **Is issuer/STS resource exhaustion managed?** Capacity, refresh jitter, timeouts, backpressure, and SLOs?
28. **Do remaining shared secrets have justification and owners?** Per-service, scoped/rotated, sunset plan, and audit trail?
29. **Does migration actually revoke old keys?** No fallback or v1 bypass left active post-cutover?
30. **Is there an ADR with re-review triggers?** Adding clouds/clusters/services/tenants/CI workflows or new permissions?

## Key Takeaways

**Workload identity instead of shared secrets** shifts from "anyone holding a shared key can call" to **distinct workload identities, conditionally issued time-bounded credentials, and task-scoped permissions**. What matters is not the JWT or certificate format itself, but the **trust chain from runtime to issuer, issuer/audience/subject validation, action/resource/tenant authorization, data-plane least privilege, and an operable credential lifecycle**. Kubernetes ServiceAccounts, OIDC federation, IAM roles, mTLS, and SPIFFE/SPIRE can support this model, yet each carries limits and trust dependencies that must be protected. **An authenticated identity does not grant blanket permission**, and **short-lived tokens do not stop a compromised workload from exercising its own legitimate rights**. Plan migrations that revoke legacy keys, test impersonation, scope, revocation, issuer failures, effective permissions, and side effects, and record residual risks prior to deployment.
