# Zero trust service boundary

> **Chapter:** Secure architecture patterns  
> **Module:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Focus:** Apply least privilege, secure defaults, defense in depth, fail-secure error handling, analyze trust boundaries, and reduce attack surface in distributed service architectures.

## 1. What is a zero trust service boundary?

**Zero trust service boundary** is an approach to designing security boundaries around every service, API, operation, and resource: a call is executed only after the system verifies the required **identity**, **permissions**, **context**, and **access conditions**. Originating from a VPC, cluster, internal network, subnet, or service mesh does not prove a request is trustworthy.

Here, *zero trust* is a system design principle and operational model, not a library or toggleable switch. It centers on resources and individual access requests rather than implicitly granting privileges to every entity inside a "network perimeter."

A **service boundary** is the set of points where a service accepts requests, data, or authority from outside its control scope. Boundaries appear at HTTP endpoints, RPC methods, message consumers, event handlers, batch jobs, data read points, administrative interfaces, and data export gates.

### Opening example

An online learning platform has `course-api`, `enrollment`, and `payment` services. When a learner requests enrollment, `enrollment` checks payment status. Uncontrolled designs often reason:

> "The request came from a service inside Kubernetes, so allow unlocking the course."

Zero trust design asks specific questions:

- Which **workload** established this connection, and how was it authenticated?
- Which **operations** on `enrollment` is that workload permitted to call?
- **On whose behalf** and for which tenant is the operation performed?
- Did the payment status originate from an authoritative source?
- Could the request escalate privileges, substitute objects, or be replayed?
- When verification information is unavailable, will the service deny or grant access?

### After this lesson, learners can

1. Identify all paths crossing trust boundaries, including internal and asynchronous paths.
2. Distinguish **workload authentication**, **end-user authentication**, and **authorization**.
3. Design Policy Enforcement Points (*PEPs*) with least-privilege authorization decisions.
4. Evaluate mTLS, service meshes, tokens, network policies, and data controls in their proper roles.
5. Handle multi-hop authentication, prevent confused deputy attacks, and block cross-tenant access.
6. Test missing identities, wrong audiences, policy failures, bypasses, and concurrent state changes.

## 2. Five assumptions to eliminate

| Common assumption | Why it is unsafe | Better design |
|---|---|---|
| "Inside the internal network is safe" | A compromised workload can move laterally | Authenticate identity per connection or request as designed; check operation permissions |
| "mTLS means authorized" | mTLS proves peer identity, not resource permissions | Enforce policy by principal, action, resource, and context |
| "Gateway checked it, so backend doesn't need to" | Direct calls, jobs, queues, or misconfigured gateways can exist | Define PEP responsibilities at entry points and prevent backend trust in forged context |
| "A valid JWT is enough" | Tokens can have wrong audience, scope, tenant, issuer, or be revoked | Validate tokens accurately and evaluate permissions at the resource |
| "A trusted service can call all other services" | Compromise of one service yields a huge blast radius | Grant minimal privileges, separate functions, and restrict egress paths |

**Security does not aim to eliminate trust altogether.** Every system relies on trust roots such as CAs, identity providers, issuers, policy sources, and workload identity issuers. Zero trust makes those assumptions **explicit, scoped, evidence-backed, and revocable**.

## 3. Identifying assets and trust boundaries

### Assets to protect

- User profiles, course content, learning records, paid content access rights.
- Business execution capabilities: payments, refunds, class enrollments, grade edits, data exports.
- User and workload identities: access tokens, private keys, service accounts, certificates, API keys.
- Access control state: roles, ownership relations, tenants, policies, and authorization decisions.
- Event streams: message topics, dead-letter queues, webhooks, and background jobs.
- Administrative channels: control plane, CI/CD, secret stores, service discovery, gateways, and policy stores.

### Reference boundary map

```mermaid
flowchart LR
    U["User / browser"] -->|HTTPS| G["Public API gateway"]
    G -->|Verified caller context| B["Backend for frontend"]
    B -->|mTLS + scoped token| C["Course API"]
    B -->|mTLS + scoped token| E["Enrollment"]
    E -->|Scoped service call| P["Payment"]
    P -->|Signed event| Q["Message broker"]
    Q -->|Verified event + policy| E
    E --> D[("Enrollment DB")]
    C --> F[("Course DB")]
    I["Identity + policy services"] -.-> G
    I -.-> B
    I -.-> C
    I -.-> E
    I -.-> P
```

Every arrow is an **exploitable surface**. Also analyze paths omitted from the main diagram: direct pod access, cronjobs, debug services, admin consoles, partner webhooks, backup/restore, migration tools, and operator interventions.

An endpoint intended solely for operations staff is still a security entry point. Being "undocumented in API specs" or "listening only on localhost" does not guarantee unreachability in every deployment scenario.

## 4. Threat model: what if a component is compromised?

A pragmatic threat model assumes **any single boundary can fail**, then traces cascading impacts.

| Attacker capability | Attack example | Expected control |
|---|---|---|
| Compromised frontend pod | Calls internal APIs directly using frontend identity | Frontend holds only needed operation privileges; backend still checks resources |
| Stolen access token | Calls another API with a broad-audience token | Short-lived tokens, strict audience/scopes, revocation and detection |
| Forged headers | Sends `X-User-Id: admin` or `X-Tenant: school-b` | Strip/overwrite headers at boundary; trust only verified claims |
| Compromised producer | Emits forged `payment.succeeded` event | Topic ACLs, message proof, producer permission and business state verification |
| SSRF exploitation | Forces service to fetch internal URLs, metadata endpoints, or secret services | Egress controls, URL policies, separated service privileges |
| Misconfigured mTLS | Sidecar allows any peer to hit internal ports | Authorization policies at proxy and app; bypass testing |
| Stolen workload key | Impersonates an authorized workload | Short-lived keys, key protection, rotation/revocation, and narrow scopes |
| Compromised admin account | Alters policy to allow all | Control-plane authorization, change approvals, tamper-resistant audits |

### Three questions for design reviews

1. If workload `A` is compromised, what can it do on `B` using `A`'s own identity?
2. If the identity service or policy decision point is unavailable, do services continue granting unintended permissions?
3. If the caller changes a resource ID or tenant ID in the request, does the backend verify permissions against the **actual target object**?

This directly applies **assume breach**, attack-surface reduction, and defense in depth.

## 5. Distinguishing identities within a single request

A multi-service operation can carry **multiple simultaneous identities**.

| Identity | Meaning | Example |
|---|---|---|
| **Human principal** | Authenticated end user or administrator | `user:student-84` |
| **Workload principal** | Connecting process/service | `spiffe://prod.example/ns/commerce/sa/checkout` |
| **Client application** | Authorized calling app or integration | `client:school-connector` |
| **Delegated actor** | Service authorized to act on a user's behalf | `enrollment` reading enrollment rights on behalf of `student-84` |
| **Resource owner/tenant** | Organization or entity owning the data object | `tenant:school-42` |

**Workload authentication does not prove the user.** An mTLS connection identifies the calling workload, yet if that workload accepts Internet inputs, the backend still must evaluate user permissions or verify the authorized transaction it represents.

**User authentication does not prove the workload is trusted.** A client may present a valid token while calling from an unauthorized application for restricted operations; address this separately when the threat model demands it.

### Architectural rules

When `enrollment` calls `payment`:

- **Peer identity:** workload `enrollment`; authenticated at connection or message level.
- **Actor/user context:** optionally user `student-84`, depending on whether the operation acts on a user's behalf.
- **Audience:** token targeted at `payment`, never reusing a token meant for `course-api`.
- **Action:** `payments:read-status`, not `payments:refund`.
- **Resource:** the requested tenant's transaction and order, reconciled against an authoritative source.

If an identity required by policy is missing, never backfill it with a broadly privileged default.

## 6. Workload authentication: from issued identities to mTLS

Workload identities are typically issued based on attestation within a controlled environment: service accounts, node/workload attestation, certificate issuance conditions, and namespace/cluster scopes. Technologies such as **SPIFFE/SPIRE** represent workload identities via SPIFFE IDs and issue SVID identity documents; this is an illustration, not a mandatory requirement for every zero trust architecture.

### Trust lifecycle

1. **Bootstrap:** workload proves to the identity issuer that it belongs to an authorized deployment and principal.
2. **Issue:** trusted authority issues short-lived credentials with a specific identity, such as X.509 certificates for mTLS.
3. **Establish:** on connection setup, both sides verify certificate chains, trust domains, and peer identities per policy.
4. **Authorize:** receiver checks whether that identity may execute the operation; valid identity is not yet permission.
5. **Rotate:** workload receives refreshed certificates/keys automatically without baking long-lived secrets into images.
6. **Revoke/contain:** during incidents, revoke/quarantine workloads, restrict privileges, and rotate keys as platform capabilities allow.

### Notes on certificates and trust domains

- Validate certificates only against environment-specific **CA/trust bundles**; never trust all enterprise roots for every service.
- Verify exact identity according to the usage model (SPIFFE ID, SAN, certificate profile); never check only "TLS is present."
- Strictly isolate `prod` and `dev` trust domains; test workloads must never gain production access simply by holding a certificate valid under another CA.
- Short lifetimes shrink exposure windows for leaked keys, but require plans for CA/issuer outages, expired certs, or clock skew.
- If a proxy/sidecar terminates mTLS, the application must receive **authenticated peer context** via a channel clients cannot forge; never read raw Internet-exposed headers as peer identity.

### mTLS does not replace authorization

Two workloads can mutually authenticate via mTLS yet make unauthorized requests. For instance, `reporting` holds a valid identity, yet must not invoke `POST /admin/refund` on the payment service. The PEP must verify identity, method, route, action, and resource.

## 7. Authorization: service-to-service still means resource-level control

Policies should combine at least four input groups:

```text
Decision = authorize(
    verified_principal,  // workload + user/actor when applicable
    action,              // business method/operation
    resource,            // ID, owner, tenant, actual state
    context              // environment, time, assurance level, policy version
)
```

RBAC uses roles; ABAC uses attributes; ReBAC uses relationships between principals and resources. Real systems often combine them: roles for coarse classes, attributes/relationships for tenant and per-object checks.

### Concrete authorization examples

| Authenticated caller | Operation | Resource | Decision |
|---|---|---|---|
| `course-api` | `GET /courses/{id}` | Public course | May ALLOW after checking request |
| `enrollment` | `GET /payments/{id}/status` | Payment bound to verified tenant | ALLOW if both caller and resource are valid |
| `enrollment` | `POST /payments/{id}/refund` | Any | DENY, no refund privileges |
| `reporting` | `POST /enrollments/grant` | Any | DENY, reporting cannot grant course access |
| `enrollment` from `dev` | `GET /payments/{id}` | Production data | DENY due to wrong trust domain/environment |
| Valid `enrollment` | `GET /payments/{id}` | Another tenant's payment | DENY despite valid workload |

**Blocking IDOR/BOLA:** receivers must derive ownership and tenant from trusted data rather than merely checking whether a request's `tenantId` matches a client-supplied claim. Data queries should also bind tenant at the access layer:

```sql
SELECT id, payment_status, tenant_id
FROM payments
WHERE id = :payment_id
  AND tenant_id = :verified_tenant_id;
```

`verified_tenant_id` must come from an authenticated, policy-compliant context, never directly from unverified URLs/headers. Multi-tenant applications can supplement this with Row-Level Security or appropriate data-layer controls to prevent a missing predicate from leaking data.

## 8. Policy Enforcement Point and Policy Decision Point

A zero trust design may utilize these roles:

- **PEP (Policy Enforcement Point):** receives requests, verifies appropriate evidence, requests decisions, and **enforces** allow/deny.
- **PDP (Policy Decision Point):** evaluates policies against authenticated inputs and required resource/context attributes.
- **PAP (Policy Administration Point):** where policies are authored, reviewed, approved, and published.
- **Policy information source:** trusted attribute providers such as identity systems, ownership mappings, tenant rights, and resource state.

These roles can live in one process or separate services. What matters is that **decisions cannot be overridden by clients** and enforcement covers every access path needing protection.

```mermaid
sequenceDiagram
    participant C as Caller
    participant P as Service PEP
    participant I as Identity verifier
    participant D as PDP
    participant R as Resource store
    C->>P: Request + credential
    P->>I: Verify mTLS/token + issuer/audience
    I-->>P: Verified principal/context
    P->>R: Load resource attributes safely
    R-->>P: Actual owner/tenant/state
    P->>D: Principal + action + resource + context
    D-->>P: ALLOW or DENY + policy version
    alt ALLOW
        P->>R: Execute constrained operation
        R-->>P: Result
        P-->>C: Response
    else DENY or verification failure
        P-->>C: Reject without side effect
    end
```

### Review questions to answer

1. Can the PEP be bypassed via jobs, internal RPCs, message queues, or administrative gates?
2. Does the PDP read unverified attributes from the request?
3. When policies change, how quickly do PEPs update; how are caches and emergency revocation handled?
4. Do sensitive operations perform checks inside transactions to prevent **time-of-check/time-of-use** bugs?
5. Who can modify policies, trust roots, or authorization decisions; are those changes audited?

When deploying through gateways and sidecars, still identify which layer protects **business actions**. A gateway cannot independently know whether a user may edit grades in class A when ownership resides in the class management service's database.

## 9. Access tokens, audiences, and multi-hop delegation

In distributed APIs, an access token may contain issuer, audience, subject, scopes, expiration, and needed claims. Even a validly signed token must pass **full validation** before use.

### Minimum token checks

- Validate structure and algorithms via an allowlist using maintained libraries; reject disallowed algorithms.
- Verify signatures against configured trusted keys/issuers; never fetch keys from arbitrary URLs supplied in the token.
- Match `iss` strictly against allowed issuers, `aud` against the receiving service, and check `exp` and `nbf` with bounded clock skew.
- Validate `sub`, tenant, client identity, scopes, and token type per contract.
- Accept only **API access tokens**; never accept login ID tokens as resource-access proof.
- Handle revocation/token versions or introspection per policy; self-contained unexpired tokens can be hard to revoke immediately.
- Restrict tokens in transit and logs; never place bearer tokens in query strings, dashboards, or external URLs.

### The token forwarding problem

A user token issued for `course-api` generally should not be forwarded verbatim to `payment`. If `payment` accepts tokens targeted at `course-api`, attackers can misuse tokens outside their intended purpose (*audience confusion*).

For **on-behalf-of** flows, use token exchange or appropriate delegation mechanisms: the first service authenticates and receives a new token targeted at the destination service with narrower scope, short lifetime, and actor/context bindings as needed.

```mermaid
flowchart LR
    U["Student token: aud=course-api"] --> C["course-api"]
    C --> X["Token exchange / STS"]
    X --> T["Delegated token: aud=enrollment, scoped"]
    T --> E["enrollment PEP"]
    E --> A["Resource-level authorization"]
```

If a service calls downstream for a background task unattached to a user, use a **workload principal** with operation-specific privileges. Never fabricate default user IDs or use a "service admin" token to stand in for everyone.

### Avoiding confused deputy

**Confused deputy** happens when a broadly privileged service performs an action on a caller's behalf that the caller is unauthorized to perform. Example: `report-export` can read all tenants yet accepts an arbitrary `tenantId` from users. Its workload identity is valid; the flaw is failing to verify the **requester's** permissions on the target tenant.

Mitigation: attach verified caller/user context, check delegation and resource ownership, constrain audience/scope, and avoid issuing tokens broader than the actual task.

## 10. Designing a PEP at an endpoint: illustrative example

An internal API should accept only an **authenticated context** constructed by trusted middleware. Never trust `X-User`, `X-Role`, or `X-Workload` headers originating from public requests.

```typescript
type VerifiedContext = {
  workloadId: string;         // from trusted mTLS/peer authentication
  actorUserId: string | null; // verified via access token if present
  tenantId: string;
  audience: string;           // verified by token verifier
  scopes: ReadonlySet<string>;
  environment: "prod" | "staging";
};

type Enrollment = {
  id: string;
  tenantId: string;
  userId: string;
  status: "pending" | "active" | "cancelled";
};

// Illustration: verifyAndBuildContext runs in middleware/PEP.
// This code does not itself prove how mTLS or tokens are verified.
async function activateEnrollment(
  context: VerifiedContext,
  enrollmentId: string,
): Promise<void> {
  if (context.environment !== "prod" ||
      context.audience !== "enrollment-api" ||
      context.workloadId !== "spiffe://prod.example/ns/commerce/sa/payment" ||
      !context.scopes.has("enrollment:activate")) {
    throw new AccessDenied();
  }

  await db.transaction(async (tx) => {
    const enrollment: Enrollment | null =
      await tx.getEnrollmentForUpdate(enrollmentId);
    if (!enrollment ||
        enrollment.tenantId !== context.tenantId ||
        enrollment.status !== "pending") {
      throw new AccessDenied();
    }

    // Verify settled payment evidence recorded from an authoritative source.
    const paid = await tx.hasSettledPayment(
      enrollment.id, enrollment.tenantId,
    );
    if (!paid) throw new AccessDenied();

    await tx.activateEnrollment(enrollment.id);
    await tx.appendOutboxEvent("enrollment.activated", enrollment.id);
  });
}
```

This is **architectural pseudocode**, omitting input validation, idempotency, rate limits, trust-domain mapping, transaction isolation, and full auditing. Production implementations must externalize policies into versioned rules/configs, standardize principal verification, and ensure `payment` can only invoke this operation using proper credentials.

**Key takeaway:** permission to act stems from combining **workload identity + scope + tenant + actual enrollment state + valid payment**, never from an `"internal"` header or a signed token alone.

### Data-layer controls

For financial or authorization-sensitive actions, checking `status` and updating in two separate transactions risks race conditions. Use transactions or atomic conditional updates; every mutation requires idempotency and appropriate business invariants.

## 11. Network policies and microsegmentation

Network controls remain valuable in zero trust: they shrink paths reachable by compromised workloads, clarify topology, and slow lateral movement. However, **network allow rules do not replace service-level authentication and authorization**.

### Kubernetes NetworkPolicy example

Suppose `payment` and `enrollment` share namespace `commerce`; only pods labeled `app: enrollment` may connect to port `8443` of `payment`.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payment-allow-enrollment
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app: payment
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: enrollment
      ports:
        - protocol: TCP
          port: 8443
```

Meaning and limitations:

- The policy selects `app: payment` pods as targets. Under isolated ingress, described connections are allowed; other `NetworkPolicy` objects are **additive** and may open extra paths.
- Pod labels are **not** cryptographic identities. Workloads allowed to create or edit pod labels can manipulate network segmentation unless constrained by admission/RBAC.
- Kubernetes `NetworkPolicy` requires a supporting CNI plugin for enforcement. Source egress policies may also be needed; DNS, monitoring, and dependencies must be explicitly planned.
- This example restricts only **connections** to a port, making no distinction between `GET /payments` and `POST /refund`.
- For node traffic, `hostNetwork`, proxies, or special cases, verify actual environment behavior instead of assuming every path is covered.

### Controlled default deny

Start with **default-deny ingress/egress** for sensitive workloads, then open only exact needed paths: service discovery, identity service, policy service, dependencies, and telemetry. Before rolling out to production, verify certificate issuance, key rotation, and operations under restricted networking. Never open wildcard egress just to silence an uninvestigated DNS failure.

## 12. Service mesh, gateway, and bypass risks

A service mesh can provide mTLS, peer identification, route policies, observability, and inter-service connection controls. A gateway can authenticate Internet requests, rate limit, or normalize headers. Both have clear limits:

| Layer | Excels at | Should not be assumed to replace |
|---|---|---|
| Public gateway | Client/token authn, throttling, basic schemas, IP filtering | Resource ownership, business state, actual tenant rights |
| Service mesh / sidecar | Workload mTLS, peer identity, configured L4/L7 policies | DB-dependent financial action checks, fraud prevention, idempotency |
| Application PEP | Operation rights, tenant, resource, business invariants | Protecting raw network connections that completely bypass the app |
| Data layer | Data constraints, transactions, RLS, audits | Authenticating network sources/issuers without upper layers |
| CI/CD and control plane | Ensuring policies are reviewed, distributed, tracked | Proving every live instance is enforcing the right version |

### Paths that must be tested

- Access via normal service DNS as well as direct pod IP/port.
- Debug, health, metrics, and admin endpoints on dedicated ports.
- Internal jobs, batch workers, webhook adapters, and event consumers.
- Traffic traversing ingress, mesh proxies, egress gateways, and NAT.
- Environments where proxies are disabled or workloads lack sidecar injection.
- Access from nodes, `hostNetwork`, or highly privileged components.

Health endpoints may report general status without leaking configuration details or allowing admin actions. When a mesh or proxy enforces permissions, configure routing so requests **cannot route around** that enforcement point, while keeping business checks inside the application.

## 13. Ingress, egress, and SSRF risks

**Ingress** covers every path bringing data into a service boundary. **Egress** covers every path by which a service calls outward. Zero trust requires governing both, because a compromised service can become a bridge to confidential resources.

### Ingress

- Authenticate transport and caller identity.
- Validate tokens/signatures, audience, expiration, issuer, and resource permissions.
- Bound request size, schema, attempt counts, rates, and dangerous payloads per API.
- Prevent clients from injecting forged system headers; gateways must strip/overwrite privileged metadata before forwarding.

### Egress

- Allow services to reach only required destinations: approved APIs, DNS, identity/policy endpoints, storage, and dependencies.
- Separate environments, cloud accounts, and network segments so lower-trust services cannot easily reach sensitive targets.
- Use egress proxies/allowlists, verify TLS server identities, and require mTLS when warranted.
- For fetching user-supplied URLs, defend against **SSRF**: restrict schemes, hostnames, redirects, DNS resolution, and internal IP ranges; re-verify destinations after redirects and before connecting as supported.
- Restrict access to cloud metadata services/credential endpoints; avoid placing long-lived secrets in containers.

Example: `file-preview` accepts URLs to fetch documents. If the service can reach `http://169.254.169.254` or internal admin endpoints, attackers can steal metadata or tokens. Checking "URL starts with https" is insufficient; verify resolution, redirects, final targets, and egress network policies.

## 14. Message brokers and zero trust beyond HTTP

Events delivered by a broker are not automatically trustworthy. The broker may authenticate producers/consumers on a topic, yet consumers must still verify **producer identity**, event type, tenant, resource, and business validity.

### Example event unlocking course access

```json
{
  "eventId": "evt-8d94f0",
  "eventType": "payment.settled",
  "tenantId": "school-42",
  "orderId": "ord-901",
  "paymentId": "pay-202",
  "occurredAt": "2026-12-03T08:00:00Z",
  "schemaVersion": "1"
}
```

This is an illustrative payload; **fields above are producer-asserted and not authentication proof**. A secure consumer must:

1. Verify producer identity via broker ACLs and/or message-level proof (signatures/MAC) per threat model.
2. Check that the producer is authorized to emit `payment.settled`, not merely allowed to write to a shared topic.
3. Reconcile tenant, order, and payment against an authoritative data source; never grant access merely because the event name sounds right.
4. Enforce replay protection/deduplication and idempotency using event ID, origin, payload digest, or business keys.
5. Handle retries, redelivery, dead-letter queues, and out-of-order events consistently.
6. Restrict the privileges of the executed operation; record audit events, outcomes, and policy versions.

### Prevent consumers from becoming confused deputies

If a low-privilege producer can emit `payment.settled` to a topic trusted by the consumer, that producer can trick the consumer into using high privileges to unlock courses. Separate publisher permissions by event type, verify provenance at consumers, and tie every mutation to payment proof confirmed by an authoritative component.

If events traverse multiple brokers/forwarders, distinguish the **originator** from mere **transporters**. A forwarder's signature only proves the forwarder emitted a copy, not the transaction's true origin.

## 15. Managing policies, keys, tokens, and credential lifetimes

Zero trust must keep working while certificates, keys, policies, and workloads continuously rotate.

### Credential lifecycle

| Component | Lifecycle management | Risk if neglected |
|---|---|---|
| Workload certificate | Identity-bound issuance, automated rotation, short lifetime, controlled trust roots | Service impersonation, expired certs causing outages |
| Access token | Specific issuer/audience/scope, short lifetime, revocation controls | Leaked tokens misused beyond original intent |
| Signing key/JWKS | Key rotation, issuer pinning, algorithm restrictions, cache sync | Accepting compromised old keys or rejecting new ones |
| Authorization policy | Versioning, review, approval, controlled rollout and rollback | Single faulty rule grants overly broad permissions |
| Resource attributes | Consistent updates to ownership, tenant, and state | PDP decides based on stale state |
| Service account/IAM | Least privilege, periodic reviews, revocation when service retires | Orphaned workloads retain access rights |

### Avoid overly broad service identities

A service holding `*:*` across many resources turns a minor compromise into a major incident. Consider splitting workloads by sensitive function, issuing purpose-specific tokens/credentials, and restricting egress.

For example, separate `payment-readonly` for status checks from `payment-refund-executor` with refund authority. Refunds demand stricter condition checks, approvals, and auditing; both tasks should not share the same credential by default.

### Revocation and caching

Self-contained tokens and short-lived certs are not necessarily revoked instantaneously across every instance. Define TTLs, revocation/policy propagation mechanisms, session invalidation, and acceptable staleness bounds. For financial or high-privilege operations, near-real-time introspection or entitlement/policy checks may be required.

**No single TTL policy fits every system.** Risk, permission-change frequency, network latency, and outage tolerance determine acceptable cache bounds.

## 16. Fail securely and availability

A system may deny too many legitimate requests when identity/policy services go down. The fix is not "disable checks until recovered," but pre-defining failure states and mitigations.

| Condition | Safe behavior | Service-continuity measure |
|---|---|---|
| Peer identity unverifiable | Reject connections/requests needing authentication | Monitor certificate issuance, standby rotation |
| Expired/wrong-audience token | DENY | Guide valid token exchange/refresh |
| PDP unreachable | Never auto-ALLOW unverified operations | Use pre-approved cached decisions within TTL, operation, and policy bounds |
| Policy cache expired | Deny sensitive operations | Tier operations by risk; prioritize PDP recovery |
| Wrong tenant/resource | DENY and audit | Guide callers to fix permission bugs; never switch to wildcards |
| Identity service stops issuing certs | Never accept forged identities or anonymous fallbacks | Let valid existing certs run per policy; approved issuer failover |
| Database cannot fetch owner | Never guess ownership from headers | Return safe transient error with bounded retries |
| Queue delivers duplicate events | Never repeat side effects | Inbox/dedup and idempotent transactions |
| Service compromise detected | Revoke/quarantine workload, block risky operations | Shift traffic to verified versions; controlled recovery |

### Distinguish fail-closed from self-inflicted outages

**Fail securely** means granting no extra privileges when required evidence is missing. It does not force blocking requests already validly authenticated and authorized within a pre-defined cache boundary. For example, a public catalog read service can serve from an approved cache; issuing refunds or granting admin roles requires fresher verification.

Cached decisions must bind to **principal, action, resource, context, policy version, and expiration**—never reuse an `ALLOW` from object A for object B. Deployment shifts or trust-root rotations require explicit cache invalidation.

## 17. Operating and observing boundaries

Teams need visibility into where denials happen, why, and whether any path is bypassing PEPs.

### Recommended telemetry

- Verified workload/actor identities at necessary granularity, without storing raw credentials.
- Source/destination services, action, resource class, and pseudonymized/aggregated tenant where appropriate.
- `ALLOW`/`DENY` decisions, policy ID/version, standardized reason codes.
- Issuer/trust domain and authentication proof type; certificate, token, and clock-skew errors.
- Latency, cache hit/miss rates, PDP latency, and retry counts.
- Indicators of wrong-resource access, cross-tenant probes, or unexpected workloads calling admin endpoints.
- Changes to policies, trust roots, roles, service accounts, and break-glass usage.

Never log private keys, bearer tokens, cookies, full JWTs, passwords, MFA codes, or unnecessary sensitive payloads. Avoid putting user IDs or tenant IDs in high-cardinality metric labels; restrict log read access under least privilege.

### Useful metrics

| Metric | Meaning |
|---|---|
| % requests with verified workload identity | Peer authentication coverage |
| % operations traversing defined PEPs | Bypass detection |
| DENY count by wrong audience/scope/tenant | Integration bugs or privilege escalation attempts |
| Count of wildcard privileges and orphaned service accounts | Privilege sprawl measurement |
| Unreviewed policy changes | Governance drift detection |
| PDP latency and decision cache age | Security vs. availability trade-off visibility |
| Duplicate delivered events with zero duplicate side effects | Idempotency effectiveness |
| Time to isolate a compromised workload | Containment speed post-compromise |

**High DENY counts do not automatically indicate success.** A faulty policy can block legitimate users; track false denials, remediation time, and user experience impacts too.

## 18. Testing boundaries like an attacker

Zero trust testing must cover both valid and invalid cases; a system that rejects everything fails product goals.

### Authentication tests

1. Workloads with valid certificates, matching trust domains, and service identities are recognized.
2. Certificates with wrong trust roots, expired validity, or spoofed identities are rejected.
3. Validly signed tokens with wrong `aud`, `iss`, `scope`, or `exp` are rejected.
4. `X-User-Id` / `X-Role` headers injected by Internet clients confer no privileges.
5. A `staging` service cannot reach production endpoints using its credentials.
6. Disabling or bypassing a sidecar/gateway opens no direct access path to sensitive APIs.

### Authorization tests

1. A service authorized to read payment status cannot call refund operations.
2. User A substituting user B's enrollment ID is denied, even within the same tenant lacking permission relationships.
3. Valid identities in tenant A cannot read/write tenant B resources.
4. Tokens issued for service A are rejected by service B on direct calls.
5. A service with background privileges cannot use a self-declared user ID to escalate user permissions.
6. Revoked roles/permissions take effect within policy bounds; caches do not preserve expired privileges.

### Resilience and bypass tests

1. PDP/KMS/issuer disconnects, expired caches, and clock skew all follow fail-secure policies.
2. Concurrent requests modifying permissions on one resource preserve transactional invariants.
3. Re-delivering identical events via queues, DLQs, or alternate consumers causes no duplicate side effects.
4. A compromised service attempting to call every peer in the mesh is constrained by both network policies and app authorization.
5. SSRF targeting internal IPs/metadata endpoints, redirects, and DNS rebinding are blocked per egress design.
6. Updating to a new policy version and rolling back never unexpectedly widens permissions.
7. Kubernetes `NetworkPolicy` configs create no leaks via labels, namespaces, or additive policies.
8. Admin/debug/metrics paths do not bypass identity and authorization.
9. Heavy load spikes never cause verifiers to flip into "allow all" mode.

### End-to-end testing

Trace a request from `student-84` enrolling in `course-12` across gateway, course API, enrollment, payment, broker, and database. At each hop record:

- Verified principal and proof origin.
- Checked audience, scope, resource, and tenant.
- Which policy makes the decision and which PEP enforces it.
- Which operations remain possible if a single component is compromised.
- What happens if identity, policy, queue, or DB becomes unavailable.

Repeat for unpaid users, cross-tenant attempts, stolen tokens, replayed events, and misrouted service calls.

## 19. Design exercise: multi-tenant online learning platform

### Context

An application serves multiple schools. `school-42` and `school-99` store separate data. Users log in via an identity provider, the frontend calls the gateway, and the gateway calls `course-api` and `enrollment`. A `billing-report` worker reads payment status to export reports; `payment` emits events to unlock access once transactions settle.

Current design flaws:

- All services share one cluster and allow all internal traffic.
- Gateway adds `X-User-Id` without stripping client-sent headers.
- All services share one token with scope `*`.
- `enrollment` checks only `tenantId` in the request body without reconciling against records.
- `billing-report` can call the refund endpoint.
- Consumers unlock access upon seeing `payment.succeeded` regardless of producer.
- When the PDP disconnects, the gateway switches to allow-all mode for 10 minutes.

### Tasks

1. Draw trust boundaries and identify at least six attack paths.
2. Define workload identities and user identities to protect at each hop.
3. Design minimal policies for `course-api`, `enrollment`, `payment`, and `billing-report`.
4. Separate identity and privileges of the reporting workload from the refund-executing workload.
5. Explain how to pass tokens to target services without causing audience confusion.
6. Select PEPs and resource-level authorization points; identify trusted tenant sources.
7. Design default-deny network and egress policies while keeping identity/policy services operational.
8. Propose rules for PDP outages and duplicate worker events.
9. Provide a negative test suite proving `school-42` data cannot leak to `school-99`.

### Reference solution approach

- Gateway verifies tokens, strips spoofable client metadata, and passes context through protected mechanisms. Backends still verify actor/resource compatibility per operation.
- Each workload holds a distinct, rotated identity and credential; target services validate peer, audience, and scope.
- `billing-report` holds read permissions solely on allowed data and no access to refund endpoints; `payment-refund` is a separate capability with proper approvals.
- `enrollment` fetches tenant/resource ownership from the DB and evaluates policy rather than trusting request body values alone.
- Only authoritative producers may emit payment events; consumers verify provenance, transaction state, and execute idempotently.
- Segment the network along required connection paths, enforce business authorization via application PEPs, and monitor for bypasses.
- During PDP outages, honor only pre-approved cached decisions within explicit expiry and context bounds; high-risk actions must deny or pause.
- Accounts/users from tenant A cannot reach tenant B across unit tests, integration tests, multi-hop tests, and real queries.

## 20. Architecture review checklist

- [ ] Every service boundary, API, job, queue, ingress, egress, and admin path is explicitly documented.
- [ ] Assets, threat actors, trust roots, and single-workload compromise scenarios are defined.
- [ ] Strong workload identities exist with issuance/rotation/revocation lifecycles and environment isolation.
- [ ] IPs, subnets, namespaces, pod labels, and network locations are never treated as permission proof.
- [ ] mTLS or transport authentication is properly configured; TLS termination points are explicit.
- [ ] Every operation has a PEP and resource-level authorization where needed.
- [ ] Verified workload principal, end-user actor, delegation, tenant, and resource owner are distinguished.
- [ ] Access tokens are verified for issuer, audience, expiration, algorithm, and appropriate scopes.
- [ ] Caller-supplied identity/tenant headers are never trusted; confused deputy risks are mitigated.
- [ ] Default-deny network/egress policies match infrastructure capabilities; wildcard privileges are minimized.
- [ ] Broker consumers authenticate message provenance and enforce business permissions.
- [ ] State-changing operations handle race conditions, idempotency, and replays.
- [ ] Policies are versioned, reviewed, and audited; no service can arbitrarily self-grant policy overrides.
- [ ] PDP/issuer/KMS/DB failures never trigger allow-all fallbacks; caches respect approved conditions.
- [ ] Sidecar/gateway bypass, cross-tenant access, wrong scope, and dependency-loss tests exist.
- [ ] Telemetry aids investigation without logging tokens, private keys, or unnecessary sensitive data.

## 21. Key takeaways

**Zero trust service boundary** requires each distributed component to accept an action only after verifying appropriate proof of **who is calling**, **on whose behalf**, **what they want to do**, **on which resource**, and **in what context**. Workload identities, mTLS, tokens, network policies, and service meshes support different protective layers; they yield a secure design only when combined with resource-level authorization, least privilege, verifiable policies, and fail-safe error handling.

The greatest benefit of this pattern is containing damage when a single link is compromised: attackers cannot move freely between services or hijack a component's privileges to alter out-of-scope resources. Good designs prove both **permitted** and **denied** paths, including disconnects, key rotations, bad policies, duplicate events, and bypass routes.
