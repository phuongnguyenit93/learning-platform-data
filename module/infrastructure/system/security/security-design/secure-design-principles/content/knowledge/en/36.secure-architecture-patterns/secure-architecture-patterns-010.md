# When a pattern is not suitable

## Learning objectives

After this lesson, you can:

1. Explain why a widely praised **secure architecture pattern** may still be unsuitable for the context, threat model, trust boundaries, or operational goals of a specific system.
2. Distinguish **pattern, security principle, control, implementation, and evidence of effectiveness**; avoid confusing deploying a component labeled "Zero Trust", "API Gateway", or "Service Mesh" with achieving security goals.
3. Analyze **prerequisites, assumptions, protective limits, failure modes, complexity costs, operability, and residual risks** before choosing a pattern.
4. Recognize when microservices, service meshes, mTLS, central policy decision points, API gateways, WAFs, CQRS/event sourcing, caching, bulkheads, circuit breakers, outboxes/sagas, or immutable backups **do not solve the right problem**—or even introduce new attack paths.
5. Design simpler alternatives grounded in **least privilege, secure defaults, defense in depth, complete mediation, trust boundaries, fail securely, isolation, and economy of mechanism**.
6. Author an **Architecture Decision Record (ADR)** explicitly capturing why a pattern was *not selected*, acceptance criteria, operational consequences, fallback options, and triggers to revisit the decision.
7. Build **negative/integration/fault-injection tests and architecture fitness functions** proving security invariants hold at side-effect boundaries even when a central pattern is bypassed or unavailable.
8. Evaluate trade-offs across **confidentiality, integrity, availability, privacy, performance, cost, resilience, operability, and velocity** without absolutizing architectural slogans.

## 1. Opening scenario: adding more layers while still leaking permissions

A SaaS company uses the following architecture:

```text
Mobile + Web + Partner API
            |
            v
        [WAF]
            |
       [API Gateway]
            |
      [Service Mesh mTLS]
            |
   +--------+---------+
   |        |         |
Users     Orders    Export Worker
   |        |         |
   +----- Shared Database
```

The architecture team explains: "The system has a WAF, API Gateway, Zero Trust, mTLS, and microservices, so we have defense in depth." Yet a tenant A user legitimately calls `GET /orders/{id-of-tenant-B}` through the Gateway. `Orders Service` checks only that the JWT is valid, failing to check `order.tenant_id` and permissions on the order itself. Result: **BOLA — broken object-level authorization**.

In another incident, the Gateway/PDP goes down, halting all critical APIs. To mitigate, operations turns on `AUTHZ_BYPASS=true` on a worker. A service holding broad database credentials reads every tenant's data without passing through the Gateway.

The system has many security components, yet:

- **Side-effect points do not verify resource permissions.**
- **Patterns overlap defensively at ingress**, while internal/worker paths lack controls.
- **Shared database credentials widen blast radius.**
- **Centralized controls become a single point of failure**, incentivizing fail-open workarounds.
- **Complexity obscures entry points**, increasing misconfigurations.

> **Principle:** Never choose a pattern because it is famous, appears in another company's blog diagram, or carries a tool label saying "secure." Choose **the right protective mechanism for the right trust boundary**, with verifiable prerequisites and safe failure semantics.

## 2. Pattern, principle, control, and implementation are not identical

### 2.1. Four layers to separate

| Concept | Question answered | Example |
| --- | --- | --- |
| **Secure design principle** | What property must hold true? | Least privilege, fail secure, complete mediation |
| **Architecture pattern** | How are components/responsibilities commonly organized? | API Gateway, service mesh, outbox, sidecar |
| **Security control** | Which mechanism prevents/detects risk? | Resource-level PEP, network policy, rate limit |
| **Implementation** | Which software/config realizes the control? | Middleware, DB RLS, Kubernetes NetworkPolicy, OPA rule |

One pattern can house multiple controls; one control can be realized through multiple patterns. For instance, **mTLS** authenticates workloads/channels and protects data in transit, yet does not verify whether **a user may modify order X**.

### 2.2. A pattern is a conditional solution

A complete pattern description documents:

```text
Context                 : Where it applies.
Problem                 : Concrete problem and threat.
Forces                  : Constraints and competing goals.
Assumptions             : Conditions that must hold.
Mechanism               : How the pattern alters trust/control flows.
Protected invariant     : What must never happen.
Failure semantics       : How the system behaves when the control fails.
Operational obligations : Who runs, observes, rotates, and tests it.
Tradeoffs               : Cost, latency, complexity, and residual risks.
Alternatives            : Skipping the pattern or choosing a simpler one.
```

If you cannot state the **protected invariant**, placing a pattern in a diagram is name-driven design rather than security engineering.

### 2.3. Sufficient condition is not necessary condition

For example: "Service meshes can deliver consistent workload mTLS and policy enforcement" **does not** mean "to be secure, every system must run a service mesh." A monolith with a few services can implement TLS, IAM, secrets management, and clear authorization that is easier to audit.

Conversely, skipping a service mesh never excuses leaving service-to-service channels unguarded when the threat model demands protection.

### 2.4. "Unsuitable" differs from "bad pattern"

A pattern may be:

1. **Unnecessary**: no matching threat or boundary exists to solve.
2. **Solving the wrong problem**: WAFs do not fix BOLA.
3. **Missing prerequisites**: lacking trustworthy workload identities required for accurate mTLS.
4. **Beyond operational capacity**: lacking owners for rotation, PDP outages, and certificate issuance.
5. **Undermining another goal**: caching `ALLOW` causes stale authz; blind retries cause double payments.
6. **Over-complex relative to risk**: adding four control planes to a small monolith.
7. **Redundant with a better existing control**: adding layers only duplicates policies.
8. **Premature**: reasonable later, yet workload/traffic/risk thresholds are not met today.

## 3. Decision order: from threat model to pattern

### 3.1. Do not start with a tool shopping list

Design meetings derail when opening with: "Should we adopt Zero Trust, a service mesh, and Kafka?" Start instead with:

1. **Assets** to protect: customer data, funds, keys, APIs, availability?
2. **Actors** capable of harm: anonymous callers, authenticated users, partners, admins, compromised workloads?
3. **Trust boundaries**: external -> ingress, service -> service, tenant -> tenant, worker -> storage, CI -> production.
4. **Threat/abuse cases**: BOLA, SSRF, request smuggling, replay, data exfiltration, privilege escalation, DoS?
5. **Security invariants**: user A cannot read tenant B; retries cannot double-charge; policy outages never grant permissions.
6. **Constraints**: SLOs, latency, RPO/RTO, service count, SRE staffing, compliance, budget, deployment cadence.
7. **Minimum viable approach** and verification points.
8. **Which pattern** makes invariants easier to achieve and sustain?

### 3.2. Map boundaries before picking products

```mermaid
flowchart TB
    U["User / external client<br/>untrusted"]
    EDGE["Authenticated ingress<br/>coarse PEP"]
    API["Order API<br/>function + resource PEP"]
    JOB["Queue worker<br/>execution-time grant"]
    DB[("Tenant-scoped data")]
    EXT["Third-party payment provider"]
    AUD[("Protected security audit")]

    U --> EDGE
    EDGE --> API
    API --> DB
    API --> JOB
    JOB --> DB
    JOB --> EXT
    API -. "decision + outcome" .-> AUD
    JOB -. "decision + outcome" .-> AUD
```

This is a **responsibility model**, dictating no specific technology. Regardless of gateway/mesh/monolith/queue choices, **resource PEPs at API/data boundaries and execution PEPs at workers** must still guard operations.

### 3.3. Testable invariants

Example:

```text
I1: Verified tenant A cannot read/modify tenant B resources.
I2: DENY must happen before protected side effect.
I3: A queued command cannot create effect after grant expiry,
    except where explicitly permitted by an approved grant policy.
I4: Repeated payment command cannot double-charge.
I5: PDP unavailable never grants new high-risk permissions.
I6: The same principal/resource/action must not receive
    inconsistent effective policy due to unreviewed entry paths.
I7: No single compromised low-privilege service can decrypt all
    backups or issue production signing keys.
```

Proving **I1–I7** matters far more than box count in an architecture slide.

### 3.4. Do not confuse coverage with stacked layers

Three ingress firewalls **do not protect** direct internal RPCs, background workers, backup restores, and database maintenance. Good coverage maps list **every entry point and side-effect point**.

| Entry point | Distinct risk | Mandatory enforcement |
| --- | --- | --- |
| Public REST | AuthN, injection, BOLA | Verified identity + function/resource PEP |
| GraphQL | Resolver bypasses, field-level leaks | Resolver/domain PEP + field/data scopes |
| Internal gRPC | Compromised workloads | Workload identity + action/resource policy |
| Queue worker | Forged/replayed jobs, stale grants | Producer verification + execution PEP |
| Admin CLI | Privilege escalation | JIT/SoD/approval/audit |
| Backup restore | Cross-tenant and secret exposure | Scoped restore authorization + isolation |
| CI deploy | Artifact substitution | Protected release identity + digest admission |

## 4. Costs and risks of adding a pattern

### 4.1. Complexity expands the attack surface

Every new component can introduce:

- Config/API secrets and trust anchors requiring protection.
- New identities or IAM permissions.
- Network ports, endpoints, and management planes.
- Policy version, rollout, and compatibility issues.
- Logs/metrics carrying sensitive data.
- Runtime dependencies and CVEs.
- Additional certificates/keys to rotate.
- Failure modes when control planes disconnect.
- Bypass paths when teams keep using legacy routes.

Thus **"adding another layer" does not always improve security**. Misoperated layers can add more risk than they mitigate.

### 4.2. Four costs to weigh

| Cost | Example | Warning sign |
| --- | --- | --- |
| **Cognitive complexity** | AuthZ rules scattered across Gateway/mesh/service/DB | Reviewers cannot locate final authority |
| **Operational complexity** | Certificate rotation, policy engines, sidecars | No owner/runbook for outages |
| **Failure coupling** | Central PDP outage halts all services | Teams repeatedly toggle fail-open |
| **Security surface** | Agents holding root/capabilities, management APIs | Broad control planes with sparse audits |

### 4.3. Simpler does not mean less secure

A **modular monolith** with resource-level authorization, strong test coverage, restricted DB roles, TLS, audits, and secure backups can carry lower risk than twenty microservices lacking mature ownership, identity, and observability.

Conversely, a monolith holding multi-tenant data under a shared admin credential and weak separation has a massive blast radius. Evaluate **actual boundaries and effective permissions**, not structural aesthetics.

### 4.4. What to prioritize?

Prefer controls that:

1. Protect high-risk invariants.
2. Sit at non-bypassable enforcement points.
3. Have clear owners, tests, and failure semantics.
4. Introduce the least shared authority.
5. Support evidence-backed rollouts and rollbacks.
6. Stay easy to fix as the system evolves.

## 5. Questions to answer before adopting a pattern

### 5.1. Selection questionnaire

| Question | If unanswered |
| --- | --- |
| Which threats are reduced and which are not? | Insufficient justification to adopt |
| Which trust boundary is governed? | High chance of placing pattern in the wrong spot |
| Who can configure or bypass the control? | Risk of creating a privileged backdoor |
| Do any entry points skip the pattern? | Incomplete mediation |
| Does the control fail closed / fail secure? | Availability or fail-open risk |
| Are SLOs/latency/RPO/RTO acceptable? | Pressure to disable control during incidents |
| Who rotates certs/keys and upgrades versions? | Pattern becomes unsustainable operationally |
| What data enters logs/telemetry? | Privacy risk |
| Do tests/monitors prove effectiveness? | Control theater |
| What is the simpler alternative? | Potential overengineering |
| What conditions trigger revisiting the choice? | Decision ossifies indefinitely |

### 5.2. A comparative evaluation framework

To compare **candidate options that already satisfy hard security invariants**, score across:

```text
Candidate architecture:
  Effectiveness against actual threats
  Boundary/entry-point coverage
  Strength of failure semantics
  Operational complexity and ownership
  Latency/performance/reliability impact
  Privacy/data minimization impact
  Migration risk and rollback feasibility
  Evidence quality (tests, telemetry, audit)
```

This is **not a numeric formula permitting you to trade away mandatory controls**. A "cheap and fast" design is unacceptable if it breaks hard security invariants. Weighted scoring helps only after pruning options that **fail minimum requirements**.

### 5.3. Distinguish hard constraints from trade-offs

**Hard constraints** include: tenant A must never view tenant B's data; production deploys require approved sources; secrets never leak to logs. **Trade-offs** include: a few milliseconds of latency to re-check ACLs, audit storage cost, or approval friction. Never trade away a hard constraint for throughput without formal risk authority and suitable alternative controls.

## 6. Unsuitable pattern: API Gateway as the sole authorization point

### 6.1. What do gateways solve well?

Gateways excel at:

- Routing, AuthN, token validation, and coarse functional policies.
- Ingress rate limits, payload caps, and quotas.
- Standardizing TLS, logging, tracing, and policy-driven retries.
- Hiding upstream internals and shielding public endpoints.

Yet gateways generally cannot know **which tenant owns an order**, whether a user holds an object ACL, or whether command state mutated post-enqueue.

### 6.2. When it is unsuitable

Never rely on a gateway as the **sole authorization authority** when:

- Direct internal gRPC/CLI/worker paths bypass the gateway.
- Resource permissions depend on service-owned DB state.
- Endpoints handle batches with mixed per-item ACLs.
- Permissions can be revoked between admission and execution.
- Gateways verify only coarse token roles while services own the resources.

### 6.3. Dangerous counter-example

```ts
// UNSAFE: Gateway validated JWT, yet handler skips ownership check.
app.get("/orders/:id", async (req, res) => {
  const order = await db.orders.findById(req.params.id);
  return res.json(order);
});
```

Adding a second gateway does not fix this; the missing piece is a **resource PEP at data access**.

### 6.4. Proper approach

```ts
// Pseudocode; req.auth must come from trusted verification middleware.
app.get("/orders/:id", async (req, res) => {
  const principal = requireVerifiedPrincipal(req);
  const order = await db.orders.findScoped({
    orderId: req.params.id,
    tenantId: principal.tenantId
  });
  if (!order) return res.sendStatus(404);

  const decision = await orderPolicy.evaluate({
    principal,
    action: "order.read",
    order
  });
  if (decision.enforcement !== "ALLOW") return res.sendStatus(403);

  const safeDto = await orderViews.projectForPrincipal(order, principal);
  return res.json(safeDto);
});
```

**Pseudocode:** Tenant scoping alone may fall short if orders have per-resource ACLs; `orderPolicy.evaluate` must enforce real rules and fail securely. Choosing `403` vs `404` depends on API contracts without leaking unauthorized resource existence.

### 6.5. Adoption takeaway

**Gateways help fail fast at ingress**, yet resource owners must make final permission checks. For small systems with a single backend, a dedicated gateway may not justify its cost over controlled middleware/routers—provided invariants and path coverage still hold.

## 7. Service Mesh and mTLS: great for workload identity, not business authorization

### 7.1. What can a service mesh help with?

Depending on product and config, a service mesh can:

- Protect service-to-service traffic via authenticated/encrypted channels.
- Issue workload identities and automate certificate lifecycles.
- Provide network-level service policies, telemetry, and traffic routing.
- Assist rollouts, timeouts, retries, and circuit breaking.

However, **mesh inputs rarely include business resource ownership, tenant ACLs, or transaction states**. An authenticated workload still lacks permission to run every action on every resource.

### 7.2. Contexts where meshes are unsuitable or premature

| Context | Risk of forcing a mesh | Alternative / supplement |
| --- | --- | --- |
| Single monolith + single DB on a small network | Control plane, sidecars, and cert ops add heavy overhead | TLS, IAM, workload roles, service-side policy |
| Workloads lack trustworthy identity | mTLS merely certifies weak labels without attestation | Establish identity issuance and workload attestation first |
| Most traffic bypasses proxies | Mesh policies miss direct DB/egress paths | Inventory, egress controls, service PEPs |
| Team lacks cert-rotation/debugging maturity | Control-plane or cert-expiry outages | Runbooks, staging/canaries, simpler TLS |
| BOLA/cross-tenant vulnerabilities | Mesh lacks object-level ACL visibility | Resource PEPs at application/data layers |
| Ultra-low-latency hot paths | Sidecars/hops increase CPU and latency | Benchmark; pick transport controls backed by data |
| Mixed VMs/serverless lacking uniform support | Uneven enforcement coverage | Tailor enforcement and boundaries per runtime |

Skipping a mesh does not mean skipping mTLS. Direct mTLS, libraries, or gateway-managed identities can work when certificate/trust lifecycles are manageable.

### 7.3. Anti-pattern: mTLS identity = user authorization

```text
Service A (authenticated workload)
  -- mTLS -->
Service B
  [if certificate valid: allow read any customer]
```

mTLS proves peer identity (within trust-anchor and cert-validation bounds); it **never proves** end-user rights, delegated actions, resource ACLs, tenant context, or business approvals. Service B must verify both **workload principal** and **user/job grant** as required.

### 7.4. Failure modes requiring design

- Expired certificates or clock skew.
- Compromised identity issuers or CAs.
- Control-plane outages blocking cert renewals.
- Application accepting traffic before sidecar readiness.
- Direct-to-IP or host-networking traffic bypassing sidecars.
- Divergent mesh policies across clusters/versions.
- Compromised nodes abusing valid workload identities until expiry.
- TLS termination creating plaintext boundaries inside proxies/hosts.

A temporary "permissive mode" aids migrations, yet must never silently become production default when the threat model demands strict mTLS.

### 7.5. Adoption decision

Adopt a mesh when **workload count, distribution, identity requirements, and operational maturity** justify its complexity. Even with a mesh deployed, verify **real packet captures, mutual authentication, authorization ownership, and rollout drift**—an `"mTLS enabled"` dashboard badge proves neither complete mediation nor safety.

## 8. "Zero Trust" is neither a product nor a permission shortcut

### 8.1. Core principle

"Never trust solely because traffic is on the internal network" is sound guidance. Base access decisions on **verified identity, resource, action, context, and policy** proportional to risk rather than subnets alone.

### 8.2. Misusing the slogan

Examples:

- Funneling HTTP through a gateway while leaving database maintenance paths unguarded.
- Tagging a cluster `zeroTrust=true` while granting wildcard admin service accounts.
- Requiring continuous MFA for userless service-to-service calls while skipping job grants.
- Trusting client-supplied `X-Zero-Trust-User` headers.
- Deploying over-privileged vendor agents with zero auditing.

That is **security theater**: adopting terminology without enforcing privilege boundaries.

### 8.3. "Always verify" does not mean calling a central PDP per byte

Complete mediation requires checking permissions appropriately at every access/operation, yet not every streamed byte requires a synchronous remote PDP call when **scoped capabilities/grants, validity/expiry, caching rules, and revocation semantics** are properly engineered.

Calling a remote PDP on every message without resilience plans leads teams to turn on fail-open flags or infinite caches during outages—increasing risk. Match **authorization semantics and decision lifetimes** to operation risk.

### 8.4. Tailoring checks per action

| Action | Appropriate checks |
| --- | --- |
| Reading a document | AuthN + function/resource ACL + tenant scope |
| Internal service call | Workload identity + action/resource policy |
| Long-lived data stream | Scoped session/capability + revalidation per revocation contract |
| Async export | Admission permission + execution-time grant |
| Granting admin roles | Step-up/SoD/JIT + final PEP and audit |
| Decrypting backups | Scoped workload/KMS grant + protected approval |

**True Zero Trust is a set of provable decisions**, not an extra box pasted onto a diagram.

## 9. Central PDP/OPA/policy service: unification point or bottleneck?

### 9.1. Benefits when well-suited

A centralized Policy Decision Point (PDP) can:

- Standardize policy evaluation.
- Share identical rules across heterogeneous services.
- Version, review, and test policy-as-code centrally.
- Improve visibility into decisions, provenance, consistency, and audits.

Still, **PDPs evaluate policies while PEPs enforce them**. A PDP returning `DENY` while an API still commits transactions yields zero security.

### 9.2. When it is unsuitable

- Small applications with few actions and clear domain rules; remote PDP calls per query add gratuitous complexity.
- The PDP lacks authoritative owner/tenant attributes yet callers blindly obey `ALLOW`.
- Decisions hinge on rapidly changing DB state, leaving the PDP reading stale attributes.
- Strict low-latency paths running hundreds of checks per request exceed SLOs over network hops.
- Missing outage/error policies for PDP downtime or split-brain versions.
- Every service must trust a central PDP account granted unnecessary read access to sensitive data.
- Policies grow opaque so owners cannot debug or review changes.

### 9.3. Central evaluation rules with distributed enforcement

```mermaid
flowchart TD
    G["Gateway coarse PEP"]
    A["Orders service resource PEP"]
    W["Worker execution PEP"]
    P["Versioned policy evaluation<br/>central PDP or local bundle"]
    ATTR["Authoritative attributes<br/>tenant, owner, grant"]
    DB[("Protected data")]

    G --> P
    A --> P
    W --> P
    P --> ATTR
    A --> DB
    W --> DB
```

When designing this, protect:

1. **Policy identity/version:** know exactly which version ran.
2. **Input trust:** principal and resource attributes from authoritative sources.
3. **Decision semantics:** `PERMIT`/`DENY`/`NOT_APPLICABLE`/`INDETERMINATE`.
4. **Enforcement:** PEP blocks side effects and satisfies obligations.
5. **Failure handling:** explicit timeouts, network splits, and stale-cache behavior.
6. **Audits:** distinguish PDP evaluation, final PEP enforcement, and business outcome.

### 9.4. Local policy bundles when remote PDPs fall short

Systems can run signed, versioned local PDP/policy bundles to cut network latency and coupling. Still ensure:

- Bundle provenance and integrity verification.
- Explicit rollout, invalidation, expiry, and max-staleness bounds.
- Mechanisms to revoke sensitive rights promptly.
- Drift monitoring across nodes.
- Fail-secure behavior on invalid or expired bundles.

**Never allow `ALLOW` caches to stay valid forever** just because the remote PDP is down.

### 9.5. A dangerous fail-open example

```ts
// UNSAFE: PDP outage opens access to sensitive bulk exports.
async function canExport(actor: Actor, resource: Resource) {
  try {
    return await pdp.permit(actor, "document.export-bulk", resource);
  } catch {
    return true;
  }
}
```

Alternative:

```ts
// Pseudocode: policy failures never mint new permissions.
async function requireExportAllowed(input: VerifiedPolicyInput) {
  const decision = await evaluateWithBoundedTimeout(input)
    .catch(() => ({kind: "INDETERMINATE"} as const));

  if (decision.kind !== "PERMIT") {
    await audit.emitDecision(input, decision.kind, "DENY");
    throw new AuthorizationDeniedError();
  }
  await requirements.requireAllObligations(decision, input);
  return decision;
}
```

This is pseudocode. Production code requires **durable audit semantics, verified decision provenance, atomic/TOCTOU guards, and post-obligation final enforcement**. `PERMIT` means nothing if mandatory MFA or approval obligations fail.

## 10. RBAC, ABAC, and ReBAC: never pick a model because it sounds "stronger"

### 10.1. RBAC has distinct strengths and limits

**Role-Based Access Control** fits stable permission groups, clear ownership, and role-based access reviews. It struggles natively to express:

- Resources tied to specific tenants or owners.
- User relationships to individual documents or projects.
- Time bounds, purpose, data classification, and environmental context.
- Per-transaction SoD and approvals.

### 10.2. "RBAC isn't enough" does not mean jumping straight to complex ABAC

An app with a few roles needing tenant isolation can keep RBAC for functions and **add resource-level checks**. Deploying a 30-attribute ABAC engine without trustworthy attribute sources or debugging tools often produces erratic denials and accidental allows.

### 10.3. ABAC when attribute ownership is clear

**Attribute-Based Access Control** evaluates subject/resource/action/environment attributes. It shines for classification, ownership, and context rules, yet risks:

- **Attribute spoofing:** trusting `X-Tenant-ID` or unverified claims.
- **Attribute staleness:** cached attributes lagging behind role revocations.
- **Policy conflicts:** overlapping rules lacking clear precedence.
- **Performance:** multiplied PIP lookups.
- **Explainability:** opaque denials tempting teams to relax rules.

### 10.4. ReBAC when permissions genuinely form relationship graphs

**Relationship-Based Access Control** excels for "user is a member of a team granted access to the project containing the document." Watch out for:

- Huge graphs and eventually consistent updates.
- Confusing stale predicted membership with current authority.
- Inheritance chains, cycles, transitive grants, and revocation propagation.
- Graph checks missing classification, MFA, or SoD requirements.

### 10.5. Hybrid models often fit best

```text
Function permission:
  role grants order.read

Resource permission:
  order.tenant == verifiedPrincipal.tenant
  AND allowedRelation(principal, order)

Context:
  order.state supports operation
  AND step-up/approval if risk policy requires
```

What matters is **accurate policy results enforced at the right boundaries**, not adopting the newest acronym.

### 10.6. Avoid building an overly flexible custom engine

Small apps overengineer when building custom policy DSLs, interpreters, caches, and authoring UIs for three roles. Yet **scattered `if (isAdmin)` branches** resist auditing too. A **clean policy library, typed permissions, strong tests, and centralized decision modules** usually strike the right balance.

### 10.7. When to upgrade models

Consider dedicated ABAC/ReBAC or PDPs when:

- Permission relationships are genuinely complex.
- Multiple services require cross-boundary consistency.
- Policy ownership and authoritative attributes are mature.
- Dedicated audit, versioning, testing, and review workflows are needed.
- Performance and revocation semantics have been benchmarked and proven.

Never re-architect prematurely before real requirements demand it.

## 11. Microservices: deployment boundaries differ from security boundaries

### 11.1. Service separation can aid isolation

Microservices can establish:

- Per-domain ownership and deployment boundaries.
- Distinct IAM and data-store scopes.
- Fault isolation when one service crashes or misbehaves.
- Independent scaling for distinct workloads.

Yet **process separation creates zero least privilege** if services share database credentials, wildcard network rules, DB owners, or shared KMS keys.

### 11.2. When microservices are unsuitable

| Situation | Risk |
| --- | --- |
| Small team, fuzzy domain boundaries | Distributed debugging, migrations, and ops overload |
| Services share one DB credential | No blast-radius reduction; creates false isolation |
| Operations require strict atomic transactions | Complex sagas/compensations breed inconsistencies |
| Lacking tracing or auth context propagation | Hard to investigate or authorize internal hops |
| Splitting solely to say "zero trust architecture" | More endpoints, mTLS certs, and policies without addressing threats |
| Rapidly shifting API contracts | Version skew, compatibility issues, painful rollbacks |
| Tight latency SLOs | Extra network hops and partial failures |
| Security coverage cannot keep up with surface | Ungoverned PEPs and forgotten worker paths |

### 11.3. Modular monolith is a valid choice

A monolith can enforce:

```text
HTTP router
  -> verified identity middleware
  -> domain use-case boundary
       -> resource authorization
       -> state/transaction validation
       -> data access with scoped roles
  -> structured security audit
```

With disciplined code ownership, module boundaries, scoped DB roles, tests, and audits, this can be simpler and safer. When scale, org size, or domain needs grow, modules can extract along **already-proven contracts and controls**.

### 11.4. Shared databases underneath microservices

Three services all holding `SELECT *` and `UPDATE *` on a shared DB do not form three security domains. Compromising the export worker still exposes billing tables. Actually shrinking blast radius requires governing **database roles, schema isolation, network/service identities, KMS grants, and authorization**.

### 11.5. When splitting a service genuinely improves security

Isolating a high-sensitivity capability makes sense when:

- It requires dedicated key custody or IAM boundaries.
- Its data carries higher classification.
- Consumers can be confined to narrow typed APIs.
- Independent operations and incident containment exist.
- Business invariants hold cleanly across boundaries.

Even then, an internal "crypto service" exposing `decryptAny(ciphertext)` under a shared admin role is merely a **centralized exfiltration service**, adding zero real security.

## 12. Network segmentation, air gaps, and "internal trusted zones"

### 12.1. Segmentation should limit blast radius

Microsegmentation and firewall rules curb lateral movement and unauthorized egress. Verify:

- Which workloads may reach DBs, KMS, backups, or metadata endpoints?
- Does any traffic bypass network policies (host networking, node-local agents, direct peering)?
- Can DNS/service discovery steer callers to unapproved targets?
- Do network paths shift during failovers or migrations?

### 12.2. When network isolation falls short

If an internal API specifies `allowAllWhenPrivateSubnet`, any compromised pod in that subnet can pillage data. Network topology **never replaces identity and resource authorization**.

### 12.3. Air gaps do not stop every threat

Air-gapped or offline environments suit specialized threat models, yet face challenges:

- Hard patch delivery and incident response.
- USB/offline media and supply-chain vectors remain open.
- Operator/admin privileges can concentrate heavily.
- Key distribution, backups, and audit extraction grow complex.
- Real-time integrations become impossible.

Never invoke "air gap" to avoid designing TLS, AuthZ, and secret management in systems that actually require connectivity.

### 12.4. Egress controls must follow real data flows

"Deny all outbound" works cleanly for isolated compute workloads. Most services need KMS, artifact registries, or payment providers; opening `0.0.0.0/0` in panic during an outage defeats the entire control. Design **approved destinations, identities, DNS rules, emergency policies, and observability** upfront.

### 12.5. Isolation can harm availability

If a service must contact a control plane across an isolated link and that link partitions, the service stalls. Pre-define **stale credential/grant limits and fail-secure behavior** per sensitivity rather than ripping out isolation because "networking caused an outage."

## 13. WAF, RASP, and input filters: misplaced expectations

### 13.1. WAFs mitigate select attack classes

WAFs and edge filters help absorb noisy traffic, signature exploits, and basic payload anomalies. Yet they:

- Lack business context and resource ownership awareness.
- Suffer false positives and false negatives.
- Cannot inspect internal paths or encrypted payloads in many topologies.
- Never replace parameterized SQL, contextual output encoding, CSRF protection, authorization, or actor/resource rate limits.

### 13.2. Where WAFs fail as primary controls

- SQL injection inside a stored procedure called by an internal worker.
- BOLA using syntactically valid IDs.
- Over-privileged admin roles.
- SSRF originating inside a service hitting cloud metadata.
- Logic replay / double-payment bugs.
- Data leaks from backup restores.

WAFs lack the business semantics required to act as sole gatekeepers.

### 13.3. RASP and runtime agents carry operational risk

In-process runtime agents can detect/block select behaviors, yet:

- Hold deep visibility and privileges inside processes.
- Add latency, compatibility bugs, and crash surfaces.
- Can capture secrets/PII inside agent telemetry.
- Require trusted updates, pinning, and careful rollouts.

When teams lack operational capacity for runtime agents and threats do not require them, **secure coding patterns, vetted libraries, thorough tests, and least privilege** are often superior.

### 13.4. Stacking filters adds no assurance against identical blind spots

If a WAF, Gateway, and RASP all apply signature rules lacking business context, all three let syntactically valid unauthorized requests walk right through. **Defense in depth requires independent failure modes, not repeating the same check.**

## 14. Retries, backoff, and circuit breakers: boosting availability can amplify damage

### 14.1. Retries solve transient faults

Retries recover from brief timeouts or network blips. Yet **a client-observed failure does not mean the server skipped execution**. Retrying payments, user creation, deletions, or role grants can duplicate side effects.

```text
Client sends payment #1
  -> Provider commits payment
  -> ACK lost
Client sees timeout
  -> Retry payment #2 with new command ID
  -> Provider commits second payment
```

### 14.2. When retries are unsuitable

- Operations are **non-idempotent** and lack stable command identities.
- External providers return **unknown outcomes** without reconciliation paths.
- Blindly retrying `403 DENY` or malformed inputs.
- Retrying after permissions or credentials expired using stale approvals.
- Retry storms piling onto struggling dependencies.
- Costly or quota-bound actions multiplied by unbounded retries.

### 14.3. Idempotency is a required companion

```ts
// Pseudocode: key must be verified by use case and scoped to
// principal + action + canonical business intent, never raw strings.
async function chargeOnce(input: AuthorizedPaymentCommand) {
  const claim = await paymentCommands.atomicClaim({
    tenantId: input.tenantId,
    commandId: input.commandId,
    intentDigest: input.canonicalIntentDigest
  });
  if (claim.alreadyCommitted) return claim.recordedResult;
  if (claim.conflict) throw new IdempotencyConflict();

  const outcome = await paymentProvider.chargeWithStableKey({
    providerKey: claim.providerKey,
    amount: input.amount,
    currency: input.currency
  });
  return await paymentCommands.reconcileAndCommit(claim.id, outcome);
}
```

This is pseudocode: real protocols must enforce **authorization before side effects**, atomic claims, crash/timeout recovery, and provider semantics. Idempotency keys fail if clients mint fresh keys for identical intents.

### 14.4. Circuit breakers are not authorization controls

Circuit breakers stop hammering failing dependencies to contain overload. Yet returning permissive fallbacks when tripped:

```ts
// ANTI-PATTERN: policy service failure grants permissions.
return policyCircuitBreaker.isOpen()
  ? {decision: "ALLOW"}
  : await policyService.evaluate(input);
```

turns an availability pattern into a **fail-open authorization bypass**. High-sensitivity actions require fail-secure denials, scoped pre-approved capabilities, or safe queuing—never unverified permission grants.

### 14.5. Per-action timeout and retry budgets

| Action | Suggested retry/circuit strategy |
| --- | --- |
| Read-only idempotent request | Bounded retries with backoff/jitter and matching response guarantees |
| Payments / role grants | Stable command identity, outcome reconciliation, zero blind retries |
| PDP evaluation | Bounded timeouts; never default PERMIT; explicit policy cache rules |
| Background exports | Idempotent enqueue/execution, grant expiry, quotas, cancellation |
| Mandatory security audits | Outbox/durable receipt or halt operation per approved failure policy |
| Noncritical telemetry | Bounded queues with observable drops; never affects authorization |

Never apply one generic retry rule across an HTTP method; operation semantics matter more than verbs.

### 14.6. Hedged requests carry risk too

Sending identical requests to two replicas to trim tail latency helps **pure reads**, yet causes duplicate mutations if applied to stateful writes lacking atomic idempotency. Replicas may also hold **divergent policy/data versions**, giving users inconsistent outcomes.

## 15. Bulkheads, rate limiting, and load shedding: more is not automatically safer

### 15.1. Bulkheads contain fault propagation

Bulkheads partition resource pools and concurrency budgets so one workload cannot starve others. Valuable in shared multi-tenant services, provided you pick the right **isolation unit**.

For example, if all tenants share one export pool, tenant A flooding thousands of jobs stalls tenant B. Separate pools by risk or tenant tier preserve isolation.

### 15.2. When misconfiguration backfires

- Fixed per-tenant pools sized too small break normal SLOs.
- Spawning excessive threads/queues triggers memory exhaustion.
- Exempting "premium" tenants from all rate limits opens self-inflicted outages.
- Rate-limiting solely by IP lets attackers rotate IPs/tokens effortlessly.
- Long-lived queues holding plaintext PII expand retention and privacy exposure.
- Full queues silently drop mandatory audit events.

### 15.3. Rate limits never replace AuthZ

Allowing a tenant A caller to read tenant B's documents "only 10 times per minute" is still BOLA. Rate limits slow exploitation; they do not enforce resource permissions.

### 15.4. Choosing quota dimensions

```text
Potential budget dimensions:
  principal / tenant / API key / workload
  action / data classification / resource cost
  request rate / concurrency / bytes / CPU / DB queries
```

Scoped quota keys must be verified; never let clients self-assert `tenantTier=premium` to raise limits. Account for account/region sharding if distributed adversaries lie in scope.

### 15.5. "Fail open" when quota stores fail?

Low-risk endpoints can safely fall back to locally enforced bounded budgets; high-cost sensitive exports may need to **defer** when budget verification fails. No single rule fits all; document choices by risk tier and forbid unlimited fallbacks.

## 16. Transactional Outbox: essential for dual-writes, not a universal cure

### 16.1. The dual-write problem

```text
API updates database
  -> commit successful
API publishes event to queue
  -> publish fails

Result:
  business state changed but no event delivered
```

Transactional outbox records **business state and event intent inside the same DB transaction** for an asynchronous publisher to emit afterward.

### 16.2. When the pattern fits

- A local DB transaction must reliably trigger downstream events post-commit.
- Events synchronize workflows or capture audit intents.
- Consumers handle **at-least-once delivery** idempotently.
- Owners monitor outbox backlogs, retention, and retries.

### 16.3. When the pattern is unsuitable or insufficient

| Situation | Limitation |
| --- | --- |
| Single DB transaction with no external events | Outbox adds pointless complexity |
| External provider effects outside the DB | Outbox cannot make external payment/provider calls atomic with DB |
| Non-idempotent consumers | Redelivered events trigger duplicate side effects |
| Over-privileged outbox publisher | Compromise enables forged events |
| Business command skipped AuthZ before outbox | Outbox faithfully propagates an unauthorized mutation |
| Mandatory audit requires external receipt pre-side-effect | Local outbox alone does not prove evidence reached an independent sink |
| Cross-region restore drops recent outbox rows | Requires cutoff-based reconciliation and recovery |

### 16.4. Illustrative SQL example

```sql
BEGIN;

-- Authorization must pass before entering the transaction;
-- critical state invariants are re-checked at commit time.
UPDATE orders
SET status = 'APPROVED',
    version = version + 1
WHERE order_id = :verified_order_id
  AND tenant_id = :verified_tenant_id
  AND status = 'PENDING'
  AND version = :expected_version;

-- Insert event only when update modified the exact expected row.
INSERT INTO outbox_events (
  event_id, aggregate_id, event_type, payload_json
) VALUES (
  :stable_event_id,
  :verified_order_id,
  'OrderApproved',
  :minimal_event_payload
);

COMMIT;
```

**SQL pseudocode:** check updated row counts and roll back on mismatch, enforce unique constraints, ACLs, and isolation levels; do not deploy verbatim. Minimize PII inside event payloads.

### 16.5. Outbox is not end-to-end exactly-once

If the publisher sends an event and drops the ACK, it retries. Consumers must implement **stable event identities, dedup/inboxes**, and idempotent mutations. An outbox does not magically grant exactly-once business semantics.

### 16.6. When simpler wins

If a use case simply updates status in one DB without external subscribers, one transaction plus bounded auditing suffices. Adding queues, outboxes, and consumers purely "to follow microservices" introduces lag, extra permissions, and consistency pitfalls.

## 17. Sagas and distributed transactions: unsuitable for every invariant

### 17.1. Sagas coordinate multi-step local transactions

Sagas chain local steps and compensations when workflows cross multiple services lacking shared distributed transactions. They fit when **eventual consistency and meaningful compensating actions** are acceptable.

### 17.2. Compensation is not undo

Example:

```text
Reserve item -> Charge card -> Send confirmation
                          |
                       Failure
                          v
             Refund card, release item
```

A refund is a **brand-new transaction**, not erasing the original charge; sent emails cannot be "yanked back from inboxes." Sagas do not deliver atomic all-or-nothing guarantees across external effects.

### 17.3. When sagas are unsuitable

- Invariants demand strict atomicity and state fits inside one database.
- Compensating actions are unsafe or impossible (leaked secrets, sent emails, deleted keys).
- Steps lack clear identity, idempotency, and retry contracts.
- Steps are authorized only at enqueue without policy-compliant re-checks at execution.
- Compensations run under wildcard admin privileges.
- Partial outcomes lack visibility and reconciliation.

### 17.4. Authorizing compensations

Issuing a refund or revoking a grant often needs different permissions from charging or granting. Never give a generic `saga-worker-admin` blanket access across tenants. Use **scoped workflow grants** defining allowed compensations, expirations, requesters, and audits.

### 17.5. Orchestration vs. choreography

| Style | Strength | Risk |
| --- | --- | --- |
| Orchestrated saga | Centralized state machine/control, clear ownership | Orchestrator becomes a sensitive authority and failure domain |
| Choreographed events | Loose coupling between services | Event loops, hard tracing and permission governance |
| Single DB transaction | Strong consistency, minimal distributed state | Works only when data and operations share one transaction boundary |

Neither style is inherently more secure; compare **enforcement, consistency, failure recovery, and operational burden**.

### 17.6. Never split solely to "use a saga"

If Orders and Inventory live in one module/DB and require atomic invariants, splitting them into two services plus eight compensations balloons failure surface. Start from **domain boundaries and consistency requirements**, not pattern aspirations.

## 18. CQRS and Event Sourcing: rich history brings privacy risks

### 18.1. When helpful

**CQRS** separates command/write models from query/read models. **Event sourcing** stores state as an immutable sequence of events. Both help when deep auditability, domain history, diverse read projections, and replay workflows are needed.

They **need not be paired together** and do not automatically deliver secure authorization or immutability.

### 18.2. When unsuitable

- Plain CRUD lacking complex replay, audit, or read-projection demands.
- Teams lack maturity to manage schema evolution, replays, and snapshots.
- Read models diverge in access rules, creating inconsistent ACLs.
- Event payloads retain PII longer than lawful purposes allow.
- Inspecting event history leaks secrets, tokens, or deleted fields.
- Replaying events re-triggers external provider calls.
- Command/permission checks get skipped on projection or replay boundaries.

### 18.3. Event logs are not automatically tamper-proof security audits

An event store can record events emitted by compromised producers or altered by privileged DB admins. Security audits require verifying **producer identity, integrity, retention, access control, and completeness**—not marketing claims about "append-only."

### 18.4. Replays must never trigger unintended side effects

```text
Domain replay:
  reconstruct state by applying events
  -> should not re-send emails/payments/webhooks

Live command processing:
  may produce side effects
  -> requires verified identity, authorization, idempotency
```

Strictly separate replay contexts from live execution. If restoring state invokes live providers, every restore risks charging cards or leaking data again.

### 18.5. Privacy constraints

An event `UserAddressChanged(oldAddress, newAddress)` captures historical personal data; retention, erasure, and correction must be designed from day one. Never assert "event sourcing is immutable, so we never have to delete data."

Depending on legal and data needs, mitigations include minimal event payloads, cryptographic erasure/key scoping, segmented retention, redaction/correction projections, or keeping PII outside immutable domain logs—each carrying replay-integrity trade-offs.

## 19. Caching: boosts speed without replacing authoritative permissions

### 19.1. Caches widen the gap between decisions and reality

Caching authorization results or resource payloads trims latency. Yet when a user's access is revoked, stale cached `ALLOW`s create **stale privilege windows**.

```text
T0: User U has document.read permission; cache ALLOW
T1: Owner revokes U
T2: Cache still returns ALLOW for U
T3: U reads document after revoke
```

### 19.2. When caching is unsuitable

- Permissions shift rapidly requiring near-instant revocation.
- Sensitive operations like admin role grants or bulk exports tolerate zero stale `ALLOW`s.
- Cache keys omit principal, tenant, action, or resource scope.
- Regions hold divergent policy/data versions.
- Cache invalidation is untested and TTLs are unbounded.
- Shared caches or CDNs risk serving cross-tenant data.
- Caches silently fail open during PDP outages.

### 19.3. Cache keys must bind full context

```ts
// Pseudocode: illustrates context identity, not a hashing contract.
const authorizationCacheKey = {
  principalId: verifiedPrincipal.id,
  tenantId: verifiedPrincipal.tenantId,
  action: "document.read",
  resourceId: verifiedResource.id,
  resourceVersion: verifiedResource.aclVersion,
  policyVersion: currentPolicy.version,
  grantVersion: verifiedPrincipal.grantVersion
};
```

Where rules depend on IP, device, classification, or approvals, keys or validity checks must capture them too. Never trust client-supplied `tenantId` or `policyVersion`.

### 19.4. Data caches vs. decision caches carry distinct risks

| Cache type | Risk |
| --- | --- |
| Public/static asset | Low privilege, yet requires integrity and metadata privacy |
| Per-user response cache | Wrong keys serve someone else's responses |
| Authorization decision cache | Stale `ALLOW` past revocation or policy updates |
| Shared tenant query cache | Cross-tenant data leaks |
| CDN signed URL cache | Shared links or access surviving revocation |
| Session/token claims cache | Stale roles or assurance levels remain trusted |

### 19.5. Never mis-cache errors

A PDP timeout is not `DENY due to missing role`; caching `INDETERMINATE` indefinitely triggers outages, while flipping it to `ALLOW` fails open. Define explicit error-caching policies and metrics per risk tier.

### 19.6. Alternatives

- Optimize local queries/policy evaluation instead of caching `ALLOW` long-term.
- Bind caches to resource ACL versions or active invalidation.
- Issue scoped short-lived capabilities with clear revocation rules.
- Cache lower-sensitivity attributes while re-evaluating final decisions.
- Partition caches by tenant/user and sanitize `Vary` keys.

Simple systems rarely need distributed decision caches when authorization lookups are already fast and reliable.

## 20. Encryption, field-level encryption, and E2EE: match the threat, not the buzzword

### 20.1. Encryption is not authorization

Encryption shields data from adversaries **lacking decryption keys**, yet a service holding keys to decrypt everything still leaks data when resource authorization breaks. Databases with encryption-at-rest still hand tenant B's rows to tenant A through BOLA bugs.

### 20.2. When field-level encryption falls short

| Context | Risk / trade-off |
| --- | --- |
| Non-sensitive data already protected by proper controls | Adds key-lifecycle, latency, and complexity overhead needlessly |
| Need search/sort/aggregation on ciphertexts | Risks leaking access patterns or over-broad decryption |
| One shared KMS key across the whole system | Huge blast radius; misses intended isolation |
| App decrypts every field on every request | Fails to shrink exposure if the app itself is compromised |
| Missing key rotation/recovery plans | High availability risk if keys corrupt or vanish |
| Logs/backups still hold plaintext | "Encrypted fields" fail to protect the full lifecycle |

### 20.3. When end-to-end encryption clashes with product needs

**E2EE** hides content from servers only when servers genuinely hold zero keys. Features like server-side search, malware scanning, mandatory moderation, or account recovery often break. Verify:

- Must servers read plaintext for business or legal obligations?
- How are key provisioning and lost devices handled?
- Do multi-device syncing and delegated access work?
- Does metadata (sender, timing, sizes, relationships) still leak?
- Is it genuine E2EE, or merely TLS plus server-side decryption?

**Never market E2EE** if servers, proxies, or KMS admins can decrypt content.

### 20.4. "Encrypt everywhere" can mask real flaws

If encryption and decryption occur inside the same app using identical credentials, compromising the app still yields plaintext. Inspect:

- Where does **key authority** reside, and who can decrypt?
- Are keys separated by tenant/data class or shared globally?
- Do logs, caches, backups, and exports retain plaintext?
- Can keys be revoked/rotated, and how does recovery interact?
- When KMS fails, does the app fail securely instead of dumping plaintext to disk?

### 20.5. Selecting mechanisms by trust boundary

```text
External channel confidentiality:
  -> TLS with certificate/hostname validation

Internal service-to-service confidentiality:
  -> authenticated transport + workload identity (mTLS if appropriate)

Storage theft threat:
  -> encryption at rest + key custody separation

Compromised DB operator threat:
  -> application/field encryption with keys outside DB boundary

Server must not read message content:
  -> correctly designed E2EE with device key lifecycle

Unauthorized user reading another tenant:
  -> resource AuthZ/tenant isolation (encryption alone not sufficient)
```

### 20.6. Never invent custom cryptography

No architecture pattern justifies writing custom ciphers, "encrypting with password hashes," or hardcoding nonces. Use vetted cryptographic libraries and primitives, explicit algorithm/key lifecycles, and test failures, rotations, and compromises.

## 21. Secrets Manager and centralized KMS: centralizing authority can widen blast radius

### 21.1. Real benefits of central vaults

Secrets managers and KMS can:

- Remove secrets from repositories and container images.
- Gate secret reads and decryption with IAM.
- Support rotation, versioning, and audits.
- Eliminate manual plaintext secret sharing.

Yet **one shared vault does not guarantee secret isolation** if every service holds `GetSecret(*)` or admins freely mint decrypt grants.

### 21.2. When the pattern backfires

- Creating a shared super-privileged identity "to fetch all secrets fast."
- Calling remote KMS synchronously on every request without latency/availability planning.
- Fetching secrets only to print them into logs, CLI flags, or diagnostics.
- Granting backup-restore roles unrestricted decryption across production keys.
- Letting vault admins manage keys, secrets, and audits lacking SoD.
- Requiring broad filesystem permissions for secret-injection sidecars.

### 21.3. Least-privilege alternative

```text
orders-service-prod:
  can read orders DB credential only
  can use appropriate KMS operation for orders data

export-worker-prod:
  can request scoped job secret/short-lived credential
  cannot list all secrets or decrypt backups

backup-restore-role:
  JIT access to approved backup key and isolated target
  requires case/approval and audit
```

Scope IAM by workload, action, secret, and environment; verify **effective IAM**, not just role names.

### 21.4. Secret injection patterns

Injecting secrets at runtime keeps them out of images, yet still risks exposure via **process environments, filesystem mounts, memory dumps, logs, and debuggers**. Match injection mechanics to your deployment threat model, TTLs/rotation, and auditing. No injection technique is invulnerable.

### 21.5. Vault outages must never justify root credentials

Pre-approved short-lived cached credentials or formal emergency recovery workflows may handle select operations, never hardcoded superuser passwords in configs. **Fail secure** rather than opening unlimited privileges when key management fails.

## 22. Immutable backups/WORM and append-only audits: strengths are not absolute guarantees

### 22.1. Immutability mitigates specific threats

Write-once retention prevents ransomware, operator mistakes, or compromised privileged accounts from deleting or tampering with backups during retention windows. Append-only audits strengthen evidence integrity.

### 22.2. When unsuitable or conditional

- "Forever" retention lacking justification creates privacy and storage liabilities.
- Lacking workflows to honor lawful erasure or correction requests.
- Key admins can still delete encryption keys, rendering WORM ciphertexts unreadable.
- Backups live in the same IAM account where attackers can alter retention policies.
- Overlooking secondary replicas, object versions, or auxiliary snapshots.
- Restoring old snapshots resurrects revoked users or roles.
- Append-only audits capture raw PII/secrets without scoped reader permissions.

### 22.3. Pair immutability with lifecycle governance

```text
Data classification + backup purpose
  -> scoped backup and encryption/key policy
  -> bounded retention/immutability window
  -> independent storage/control-plane audit
  -> tested restore into isolation
  -> privacy/security state reconciliation
  -> expiry/hold review and verified deletion
```

### 22.4. "Immutable" does not automatically mean "tamper-evident"

Depending on storage modes, admins might adjust retention settings or inject forged records. Hash chains, checkpoints, signatures, and independent verifiers strengthen proof when signers, completeness, and rollback prevention are verified. Never treat an application-emitted `hashValid=true` flag as proof.

### 22.5. Never enable WORM just to collect security points

For short-lived data or rapid recovery needs, a **bounded immutability window**, isolated backup accounts, and restore drills often beat indefinite locks. Balance ransomware detection windows, RPO/RTO, privacy obligations, and cost.

## 23. Shared security libraries vs. central services: distribution vs. centralization trade-offs

### 23.1. Strengths of shared security libraries

Standard libraries for token validation, input canonicalization, audit formatting, and typed permission checks curb duplicated bugs. Yet if services pin diverging versions without upgrade ownership, stale vulnerabilities and policy drift linger.

### 23.2. When library-only fails

- Policies depend on rapidly shifting attributes requiring complex syncing.
- Polyglot runtimes cannot share a single language library.
- Urgent security fixes require fleet-wide rollout faster than app redeploys allow.
- Teams bypass library APIs to hit internal tables directly.
- Libraries return `ALLOW` without compelling callers to enforce outcomes.

### 23.3. Trade-offs of central services

A centralized policy service simplifies rule updates while adding:

- Network latency and availability coupling.
- Credentials, ingress protection, and tenant data minimization overhead.
- Cache/revocation lag and policy version drift.
- Split PEP/PDP responsibilities.
- A high-value privileged service target.

### 23.4. Hybrid approach

Pair **shared policy interfaces, types, and validation libraries** with **distributed policy bundles or remote PDPs** where warranted. Security-critical decisions still require:

```text
verified identity
  + authoritative resource attributes
  + versioned policy evaluation
  + local PEP at side effect
  + bounded failures/cache semantics
  + decision/outcome evidence
```

### 23.5. Prevent libraries from fostering false confidence

A helper `requirePermission()` achieves little if developers can invoke data repositories directly. Enforce architectural guardrails: module boundaries, test coverage, database IAM, code reviews, and negative tests hitting direct internal paths.

## 24. BFFs, backend aggregation, and "one layer all clients trust"

### 24.1. How Backends for Frontends (BFFs) help

BFFs tailor APIs for web/mobile clients, shield internal service topology, and centralize UI session/token handling—shrinking client-side attack surface.

### 24.2. When a BFF must not be the sole control

- Direct mobile, partner, or CLI APIs remain exposed.
- BFF trusts client-sent `tenantId` without checking ownership.
- One shared BFF credential can invoke every internal API.
- BFF caches responses without varying by actor/tenant.
- Resource owners omit PEPs, letting a compromised BFF read all data.

### 24.3. When BFFs become redundant

Small apps with straightforward backend handlers rarely need a separate BFF service; extra hops and identity translations add bugs and ops overhead. Even when diverse clients justify BFFs, **backend domains retain final authorization responsibility**.

### 24.4. Token exchange requires tight scoping

A BFF exchanging user tokens for broad downstream service tokens risks losing user context. Scope token exchanges/delegations with explicit **audience, subject, action scope, expiration, and audits**—never downgrade to unsigned `X-User-Id` headers.

## 25. Shared databases and data isolation patterns

### 25.1. Choose data layouts by threat and cost

| Data pattern | Benefit | Risk if misused |
| --- | --- | --- |
| Shared schema + `tenant_id` | Simple, economical | Every query must scope accurately; one BOLA leaks across tenants |
| Schema-per-tenant | Partial structural/permission separation | Complex migrations/routing; DB admins still see everything |
| Database-per-tenant | Shrinks blast radius; independent backups/retention | Higher cost/ops; shared control plane remains a single target |
| Per-tenant keys | Limits certain decryption blast radiuses | Metadata, WALs, and shared backups still interleave data |
| Dedicated instances | Stronger workload isolation when configured well | High cost/management; admins/IAM may still overlap |

No storage layout ensures **resource-level ACLs or least privilege** if services connect as superusers.

### 25.2. When database-per-tenant is unsuitable

- Hundreds of thousands of tiny tenants overwhelm provisioning and ops.
- Legitimate cross-tenant analytics with consent require complex aggregation governance.
- Provisioning, schema migrations, and backup/restore automation are immature.
- Shared KMS, CI, or admin accounts retain full access anyway, negating isolation goals.

### 25.3. When shared-schema is unsuitable

- Tenants demand strict isolation, data residency, independent keys/retention, or compliance boundaries.
- Cross-tenant exposure impact makes shared blast radius unacceptable.
- Divergent workload/resource profiles require physical separation.

### 25.4. Defense in depth at data boundaries

```sql
-- Illustrative query scoping; never replaces authorization policy.
SELECT order_id, amount, currency
FROM orders
WHERE order_id = :verified_order_id
  AND tenant_id = :verified_tenant_id
  AND status <> 'DELETED';
```

Pair query scoping with function permissions, owner/resource ACLs, and tight DB roles/IAM. When using RLS, verify **table owner/bypass privileges, session context trust, and real runtime enforcement**.

### 25.5. Data architecture shifts create new risks

Splitting data stores can force replication, backup, and analytics pipelines to demand broad cross-tenant access. Extend threat models across **batch exports, migrations, CDC connectors, restore jobs, and test environments**, not just HTTP handlers.

## 26. Misused defense in depth: stacking layers with the same blind spot

### 26.1. "Multiple layers" must fail and block independently

Good layering:

```text
WAF           -> blocks some malicious ingress patterns
API Gateway   -> validates external token + coarse limits
Domain PEP    -> validates action + resource + tenant
DB IAM/RLS    -> reduces data access blast radius
Audit         -> detects missing/abnormal decisions
Backup policy -> contains recovery/compromise impact
```

Bad layering:

```text
Gateway check header role=admin
Sidecar check header role=admin
Application check header role=admin

All three trust the same client-controlled header.
```

Three layers **trusting the exact same untrusted input** provide almost zero extra assurance.

### 26.2. Common-mode failures

Multiple layers often share:

- One compromised IdP, CA, or signer.
- One buggy policy bundle.
- One poisoned artifact registry.
- One overly broad DB root role.
- One config service holding an allow-all switch.
- One silenced logging backend.

Layer count rises while **a single point of failure remains**. Audit shared trust roots and global override mechanisms.

### 26.3. Trade-offs to measure

- Latency and CPU overhead per layer.
- False positives driving users toward bypasses.
- Effort to debug `403`s and timeouts.
- Policy/revocation propagation delay.
- Certificate/key/secret rotation windows.
- Team ownership and incident runbooks.
- Number of places logs replicate PII.
- Failure cascades during dependency outages.

### 26.4. Economy of mechanism principle

Favor **a comprehensible system with fewer, well-placed, verified controls at true boundaries** over sprawling proxies, agents, and policies lacking owners. Never oversimplify away independent controls needed to break common-mode failures.

## 27. Architecture decision framework: when to reject a pattern

### 27.1. Ordered decision flow

```mermaid
flowchart TD
    START["Propose pattern X"]
    THREAT["Identify threats / assets / actors / boundaries"]
    INV["Define invariants and hard constraints"]
    MATCH{"Does X directly address<br/>the threat/invariant?"}
    PRE{"Are prerequisites, identity,<br/>owner, fail modes met?"}
    ALT["Compare smaller option<br/>or omitting X"]
    EVAL["Threat coverage + tradeoffs<br/>+ operational complexity"]
    TEST{"Can it be proven via<br/>tests/telemetry/review?"}
    RECORD["ADR + rollout + rollback<br/>+ revisit criteria"]
    REJECT["Do not adopt X now;<br/>keep alternative controls"]

    START --> THREAT
    THREAT --> INV
    INV --> MATCH
    MATCH -->|"No"| REJECT
    MATCH -->|"Yes"| PRE
    PRE -->|"Not yet"| REJECT
    PRE -->|"Met"| ALT
    ALT --> EVAL
    EVAL --> TEST
    TEST -->|"Not yet"| REJECT
    TEST -->|"Yes"| RECORD
```

**"Do not adopt now" does not mean ignoring the threat.** Unaddressed threats still require alternative controls or formal risk decisions. Never reject a pattern simply as "too complex" while leaving invariants broken.

### 27.2. Pattern suitability matrix by objective

| Objective | Potentially useful pattern | Unsuitable / insufficient choice |
| --- | --- | --- |
| Stop cross-tenant reads | Resource PEP, DB scoping, RLS | WAF/Gateway/mTLS alone |
| Service-to-service identity | mTLS/workload identity, IAM | IP allowlist as sole AuthZ |
| Contain RCE blast radius | Least privilege, segmentation, distinct DB roles | Microservices sharing root DB credentials |
| Reliable DB commit + event | Transactional outbox | Expecting strict atomicity across external systems |
| Prevent duplicate payments | Idempotency, reconciliation | Blind HTTP retries / circuit breakers |
| Ransomware-resilient backups | Immutable storage, isolated copies, restore tests | Forever retention lacking key/privacy policies |
| Cross-service policy governance | Versioned PDP/policy library + PEPs | Single remote PDP lacking failure/latency plans |
| Shield content from servers | E2EE with key lifecycle | TLS termination followed by server decryption |
| Mitigate traffic abuse | Rate budgets, per-tenant quotas, WAF | WAF acting as authorization |
| Dev/test data access | Synthetic/masked fixtures + isolation | Restoring production snapshots unguarded |
| Accurate audit of privileged acts | Protected decision/outcome events | Unauthenticated event-sourcing logs |
| Controlled runtime behavior shifts | Versioned policy rollouts, canaries | Unaudited allow-all feature flags |

### 27.3. Define "kill criteria" before "build criteria"

Proposals should specify when **not to adopt a pattern**:

```text
Kill criteria for remote PDP:
  - No authoritative resource attributes
  - No fail-secure outage behavior
  - Latency budget cannot tolerate network hop
  - No service owners for policy bundle rotation
  - No negative tests for direct/internal bypass

Revisit trigger:
  - Multiple services need consistent complex policies
  - Workload identity and policy versions mature
  - Availability/caching/revocation contract validated
```

Rejection criteria require **qualitative/quantitative evidence**, not personal preference. Unmet prerequisites identify work to finish first rather than permanently banning a pattern.

### 27.4. "Smallest secure design" rule

Seek the **simplest design satisfying every hard constraint**:

1. Use module boundaries instead of network boundaries unless trust/cost requires separate processes.
2. Use TLS and direct workload IAM if a service mesh adds insufficient value.
3. Use a single DB transaction instead of a saga whenever business state fits atomically.
4. Use direct domain PEPs instead of a remote PDP for small policies while keeping logic centralized for review.
5. Use short or zero caching for sensitive authorization decisions.
6. Use targeted rate limits instead of unowned stacked throttling layers.

**Never** invoke "simplicity" to omit independent verification, audits, or necessary data-layer guards.

### 27.5. Cost-of-change questions

A pattern easy to deploy today may prove expensive to maintain tomorrow. Ask:

- In 12 months, who upgrades versions and rotates certificates?
- During a config rollback, how are data and permissions verified?
- Does every new feature require editing three repositories and policy planes?
- Is there an exit path if a vendor or stack loses support?
- If one dependency is compromised, how wide is the blast radius?
- Can boundaries be verified automatically, or do they require endless manual reviews?

## 28. Failure semantics: patterns safe on sunny days can fail dangerously under incidents

### 28.1. Five states to keep distinct

```text
HEALTHY        : control operates properly.
DENIED         : policy evaluated and refused access.
INDETERMINATE  : insufficient conditions to evaluate.
UNAVAILABLE    : dependency/control failed to respond.
UNKNOWN_EFFECT : uncertain whether external side effect committed.
```

Never collapse these into a boolean `allowed` or retry blindly. Countless security bugs stem from reducing five states to `true`/`false`.

### 28.2. Per-action failure-policy matrix

| Action | Control failing | Behavior that must be defined |
| --- | --- | --- |
| Public read | WAF/edge unavailable | Bounded fallback matching exposure; never forge user identity |
| Tenant document read | Resource PDP unavailable | DENY/defer or valid scoped cache per approved policy |
| Role assignment | Approval/step-up unavailable | Never auto-grant roles; pending/retry later |
| Payment | Provider timeout post-send | `UNKNOWN_OUTCOME` + reconciliation; never blind duplicates |
| Backup decrypt | KMS denied/unavailable | Never dump plaintext elsewhere |
| Mandatory audit | Collector unavailable | Durable receipt/outbox or block per policy |
| Async export | Grant expires pre-execution | DENY/re-approve/cancel per documented semantics |
| Policy rollout | New bundle invalid | Keep known-good bundle within bounded window; never allow-all |
| Canary | Metrics unavailable | Insufficient evidence to promote |
| Restore | Privacy ledger unavailable | Keep restored snapshot isolated; never serve stale PII |

### 28.3. Availability never justifies default fail-open

Teams with strict SLOs may design **pre-authorized, scoped, time-limited** emergency fallbacks upfront. That is deliberate engineering. By contrast, `catch { return allowAll() }` invents unverified privileges on the fly.

### 28.4. Choosing safe failure modes

Options include:

- Blocking operations prior to side effects.
- Holding requests/jobs safely in `PENDING`.
- Serving read-only degraded modes solely with verified public data.
- Serving pre-approved safe snapshots free of revoked sensitive data per contract.
- Using JIT emergency paths with owners, TTLs, scopes, and independent audits.

Choices depend on data sensitivity and operations; fallbacks valid for public catalogs fail completely for tenant exports or private keys.

### 28.5. Test recovery objectives upfront

A "fail-secure" system that locks out KMS/PDP recovery with zero designed break-glass invites ad-hoc backdoors during outages. Maintain **runbooks, policy/key backups, DR dependency graphs, restore drills, and game days**.

### 28.6. Chaos/fault injection is part of verification

Happy-path tests are insufficient. Deliberately inject:

```text
PDP timeout
KMS read denied
Certificate expired
Mesh control plane partition
Queue duplicate/reorder
Storage conflict
Audit collector lost ACK
Cache version stale
Canary telemetry missing
Restore ledger unavailable
```

inside sandboxes and verify **security invariants**, not just "service still returns HTTP 200."

## 29. Case analysis: "applying every modern pattern" to a multi-tenant SaaS

### 29.1. Current system state

A contract management product has three modules: Users, Documents, and Exports, serving thousands of active tenants with these operations:

- Read/edit contracts under project ACLs.
- Share contracts with approved colleagues or partners.
- Export by project and tenant.
- Workers run batch generation and send notification emails.
- Backups/restores satisfy recovery targets.

Team proposal:

```text
Browser / Partner App
       |
      WAF
       |
  Global API Gateway
       |
  Service Mesh + central PDP
       |
  +----+------+----------+
  |           |          |
User MS    Doc MS    Export MS
  |           |          |
  +-----------+----------+
       Shared DB
          |
      Kafka cluster
          |
    Saga orchestrator
          |
     Export worker
          |
   Object storage + CDN

Additional:
  - Event sourcing for every record
  - Cached ALLOW decisions for 24 hours
  - WAF-based access rules
  - Shared DB superuser for all services
  - Retry every failed step automatically
  - Immutable backups forever
```

What the team lacks:

1. A stable domain authorization API.
2. Workload identities and certificate-rotation runbooks.
3. Service owners for mesh, PDP, and Kafka.
4. Audit correlation between policy decisions and data/export side effects.
5. Clear definition of an "approved export."
6. Idempotency, grant expiry, or in-flight revocation semantics.
7. Data retention/privacy policies for event logs and backups.
8. Ability to canary and roll back the entire distributed workflow.

### 29.2. Mandatory questions to answer

1. **Business invariant:** Can user A fetch tenant B's document via direct APIs or queues?
2. **Control ownership:** Do Gateway, mesh, PDP, or Documents Service own final AuthZ?
3. **Trust boundary:** Can a compromised export worker read the entire shared DB?
4. **Availability:** If the central PDP goes down for 30 minutes, how does the system behave?
5. **Data integrity:** Could saga retries send duplicate emails or double exports?
6. **Privacy:** How are deleted PII records handled inside event logs and backups?
7. **Operational complexity:** Who rotates keys, monitors the mesh, replays outboxes, and migrates event schemas?
8. **Alternative:** Could a modular monolith + domain PEP + outbox meet the exact same invariants?

### 29.3. Comparing two candidate architectures

**Option A: modular monolith + controlled worker.**

```text
HTTP API
  -> authenticated router
  -> domain modules (Users, Documents, Exports)
  -> resource-level policy
  -> bounded DB transactions + scoped data roles
  -> durable job/outbox only for real async processing
  -> worker with action-bound grant
  -> isolated object storage
```

**Option B: microservices + mesh + central PDP + event platform.**

```text
Gateway -> verified workload identities and mTLS
  -> independent domain services and scopes
  -> policy evaluation with local PEP at each side effect
  -> event platform + idempotent handlers
  -> separate DB credentials/storage by domain
  -> protected audit and observability
```

### 29.4. When Option A may be better

- Small domain and ops team unable to sustain multiple control planes safely.
- Operations fit primarily within single DB transactions.
- Async needs center around a single background export worker.
- Authorization rules are manageable and testable inside one domain boundary.
- RPO/RTO/scale fit a simpler architecture.

Option A **is not automatically secure**: it still requires least privilege, role separation, JWT verification, resource PEPs, tenant scoping, safe outputs, bounded queues, and audits.

### 29.5. When Option B may pay off

- Multiple teams own genuinely independent domains.
- Distinct scaling and failure-isolation needs exist.
- Sensitive data/key boundaries warrant separated workloads/accounts.
- Workload identities, runtime policies, and service-to-service auth are mature.
- SRE/security teams operate mesh/PDP/messaging with proven SLOs/DR.
- Teams can test cross-service invariants, observability, and incident response.

Option B still requires **resource PEPs, scoped DB IAM, job grants, and safe error semantics**—never offloading those to the mesh.

### 29.6. Case conclusion

Decisions cannot follow tenant counts or diagram boxes alone. A pragmatic sequence:

1. Define domain invariants and ACL tests.
2. Eliminate the shared DB superuser; enforce tenant-scoped access.
3. Standardize AuthN/PEPs and job grants.
4. Add an outbox only where genuine dual-writes exist, paired with idempotent workers.
5. Isolate export workloads where isolation/cost payoffs justify it.
6. Evaluate mesh/PDP/microservices once metrics, teams, and boundaries mature.

Never adopt Option B to dodge fixing **resource authorization** bugs in Option A; those flaws migrate straight into Option B.

## 30. Practical exercise: spotting unsuitable patterns in a design proposal

### 30.1. Problem statement

Evaluate this proposal:

```text
Business requirements:
  Multi-tenant SaaS, contracts with ACLs
  2,000 exports/day
  Sensitive admin role changes
  Critical document availability
  Two deploys/day

Proposed controls:
  A. Global Gateway with header role=admin check
  B. Service mesh mTLS "replaces all AuthZ"
  C. Synchronous central PDP call per DB row read
  D. 24-hour ALLOW cache so PDP timeouts have zero impact
  E. Kafka + saga for every command, including local DB updates
  F. Retry every 5xx using a fresh key
  G. CQRS/event sourcing storing raw contract bodies forever
  H. WAF blocking IDOR/BOLA
  I. Shared superuser DB credential for every service
  J. WORM backups that never expire
  K. Signed export URLs with multi-month TTLs
  L. Admin emergency "skip policy" switch with no TTL
```

### 30.2. Tasks

1. Classify each proposal A–L as **useful-if-configured, wrong-boundary, missing-prerequisites, unsafe-by-default, overengineered**, or **unacceptable** under the threat model (multiple labels allowed).
2. Define protected invariants for `contract.read`, `contract.export`, `tenant.role.assign`, and `backup.restore`.
3. Sketch a minimal flow spanning AuthN -> resource PEP -> DB/storage boundary -> audit.
4. Show how BOLA persists even if WAF/Gateway/mesh operate flawlessly.
5. Explain why mTLS identity never equals end-user ACLs.
6. Pick between remote PDP, local bundles, or shared policy libraries; specify **failure behavior** for each option.
7. Design revocation/expiry rules if retaining an authorization cache.
8. Analyze whether Kafka/sagas make sense for single-row DB updates.
9. Design idempotent export commands and execution-time worker authorization.
10. Propose PII handling across event logs and backup retention.
11. Design admin break-glass access with scope/TTL/SoD/audit.
12. Author an ADR picking the lowest-complexity architecture meeting hard invariants.
13. List 12 negative tests and 6 positive tests.
14. Design canary rollouts and rollbacks for policy/PDP edits.
15. Specify **triggers to revisit** decisions (traffic growth, more domains, regulatory isolation, security incidents).

### 30.3. Guidance

| Proposal | Assessment | Remediation |
| --- | --- | --- |
| A Gateway trusts role header | Untrustworthy; spoofable by clients | Verified principal + service PEP |
| B Mesh replaces AuthZ | Wrong boundary | mTLS for workloads, domain PEP for resources |
| C Sync PDP per row | Likely slow/fragile | Benchmark, refine policy semantics, local checks/bundles |
| D 24h ALLOW cache | Stale privileges / slow revocation | Risk-bounded TTL/invalidation or skip cache |
| E Sagas everywhere | Overengineered | Single DB transaction when sufficient; outbox for dual-writes only |
| F Retries with new keys | Duplicate effects | Stable command IDs + reconciliation |
| G Raw events forever | Privacy/retention risk | Minimize events, lifecycle rules, replay-safe design |
| H WAF stops BOLA | Lacks business resource context | Resource ACLs and tenant scoping |
| I Shared DB superuser | Huge blast radius | Scoped workload roles and data isolation |
| J Forever WORM | Privacy/cost/DR conflicts | Bounded retention, approved legal holds, restore privacy replay |
| K Multi-month signed URLs | Capability leak/revocation risk | Short-lived scoped download grants |
| L Unbounded skip-policy | Fail-open privileged backdoor | JIT emergency approval, TTL, audit, non-overridable bounds |

### 30.4. Verifiable target model

```mermaid
flowchart LR
    CLIENT["Client / partner"]
    INGRESS["Verified ingress<br/>rate/size controls"]
    DOMAIN["Domain use case<br/>function + resource PEP"]
    DATA[("Tenant-scoped data")]
    OUTBOX[("Durable outbox when needed")]
    JOB["Export worker<br/>JIT workload/job grant"]
    AUDIT[("Security decisions + business outcomes")]

    CLIENT --> INGRESS
    INGRESS --> DOMAIN
    DOMAIN --> DATA
    DOMAIN --> OUTBOX
    OUTBOX --> JOB
    JOB --> DATA
    DOMAIN -. "decision/outcome" .-> AUDIT
    JOB -. "execution/outcome" .-> AUDIT
```

This is **one illustrative approach**. Whether deployed as a monolith or microservices, **trust ownership and side-effect checks** remain identical across topologies.

### 30.5. Deliverables

- Threat model and trust-boundary diagram.
- Decision matrix covering alternatives, trade-offs, and kill criteria.
- ADR specifying PEP/PDP duties, authority, and failure semantics.
- Security invariants paired with negative integration tests.
- Rollout/rollback plans, SLOs, and operational owners.
- Explicitly documented residual risks (never masked by "we enabled Zero Trust").

## 31. Negative testing: proving patterns do not create false security

Tests asserting `new Gateway() != null`, `meshSidecarReady=true`, or `PDP health=200` **prove nothing about business resource protection**. Test directly on **execution and side-effect paths**.

### 31.1. Authorization, Gateway, and service mesh

| # | Scenario | Outcome to prove |
| --- | --- | --- |
| 1 | Tenant A user reads tenant B order ID via public Gateway | DENY/hidden existence; zero B data leaked |
| 2 | Identical request hits GraphQL bypassing REST route | Domain/resource PEP still blocks |
| 3 | Internal mTLS-authenticated service calls out-of-scope resource | Workload identity insufficient; resource AuthZ DENY |
| 4 | Queue event forges `isAdmin=true` | Worker checks verified grant; refuses execution |
| 5 | Caller injects `X-User-Id: admin` through mesh | Client headers ignored |
| 6 | UI hides button/checks role; direct API invoked | Server PEP blocks |
| 7 | Gateway token valid, yet resource ACL changed | Re-checks/conditional mutation; token never substitutes for owner |
| 8 | PDP returns `PERMIT` with unmet MFA obligation | Final enforcement DENY |
| 9 | PDP returns `NOT_APPLICABLE` | Sensitive actions never fall back to ALLOW |
| 10 | PDP timeout | Fails secure with availability alert |
| 11 | PDP returns malformed/untrusted response | Zero execution; safe reason audited |
| 12 | Stale policy bundle persists post-revocation | Caught by staleness/TTL/invalidation tests |
| 13 | Mesh permissive mode allows direct plaintext paths | Caught by network-policy/identity gates |
| 14 | Service mesh control plane disconnects | Never drops mTLS/AuthZ policies |
| 15 | Certificate expires | Connection rejected; rotation runbook works |
| 16 | Peer mTLS valid yet user grant has wrong audience | Data service DENYs |
| 17 | Direct DB query using export-worker credentials | Lacks global table-admin access |
| 18 | Policy protects many routes yet misses one new route | Bypass caught by integration/mutation tests |
| 19 | Different tenants share identical cached ALLOW key | Zero leaks; cache keys properly scoped |
| 20 | Public 404 masks resource existence | Audits distinguish DENY from absence without leaking internals |

### 31.2. Reliability patterns and event-driven architecture

| # | Scenario | Outcome to prove |
| --- | --- | --- |
| 21 | Provider commits payment, ACK drops, client retries | Zero double charges |
| 22 | Two workers race to retry single-use approval | Atomic claim permits only one logical effect |
| 23 | Repeatedly retrying `403` | Neither overloads system nor grants access |
| 24 | PDP circuit breaker opens using allow-all fallback | Test flags fail-open defect |
| 25 | Rate-limiter store fails during bulk exports | Bounded/default-deny policy holds |
| 26 | Tenant A floods queue attempting to starve tenant B | Bulkheads/quotas protect tenant B SLOs |
| 27 | Queue publisher resends event after lost ACK | Consumer dedups for idempotent effect |
| 28 | Outbox event unsent post-commit | Backlog/reconciliation alert fires |
| 29 | Event emitted despite DB rollback | Zero false business outcomes |
| 30 | Saga compensation worker holds shared superuser | Scoped grants and AuthZ enforced |
| 31 | Saga replay calls payment/email providers again | Replay-safe isolation and dedup hold |
| 32 | Orchestrator crashes mid-external-effects | Enters UNKNOWN state + reconciles; never assumes FAIL |
| 33 | Out-of-order or stale saga event arrives | Rejected by version/transition validation |
| 34 | Event sourcing retains raw PII past limits | Caught by lifecycle/privacy tests |
| 35 | CQRS projection serves data under stale ACLs | Enforces current policy or safe version checks |
| 36 | Bulkhead queue retains expired PII | Retention and cleanup controls verified |
| 37 | Hedged mutation fires two payment calls | Idempotency/guardrails block duplicates |
| 38 | Local DB operation split into saga fails mid-way | Invariants hold or design rejected |
| 39 | Job grant expires between enqueue and execution | Denied/cancelled per policy |
| 40 | Retry storm hits slow dependency | Budgets/backoff/queues preserve availability |

### 31.3. Data, cryptography, and operations

| # | Scenario | Outcome to prove |
| --- | --- | --- |
| 41 | Encryption-at-rest enabled alongside API BOLA | Business AuthZ test fails; encryption does not compensate |
| 42 | E2EE claimed while server decrypts with shared key | Threat-model/doc test flags false claim |
| 43 | KMS outage; app writes plaintext to shared disk | Fallback policy blocks |
| 44 | Shared Secrets Manager role reads all tenant secrets | Least-privilege IAM test FAILS |
| 45 | "Immutable" backup yet admin shortens retention | Effective provider/SoD tests flag flaw |
| 46 | Restoring old snapshot resurrects deleted users | Blocked by privacy reconciliation gates |
| 47 | Append-only event log holds raw tokens/PII | Schema/redaction/retention gate FAILS |
| 48 | Audit logs `DENY` while business row mutated | Caught by side-effect integration tests |
| 49 | Microservice A's shared DB credential reads B's tables | Blocked by database permissions |
| 50 | CDN caches shared responses across tenants A/B | Blocked by cache keys/data scoping |
| 51 | Expired signed URL still downloads data | TTL/revocation enforcement verified |
| 52 | Client swaps `tenantId` to pick another DB schema | Authoritative routing/scope validation stops it |
| 53 | Firewall blocks public yet compromised internal pod hits KMS | Blocked by identity/grant policies |
| 54 | WAF blocks injections while user guesses cross-tenant order ID | Resource PEP still DENYs |
| 55 | RASP agent crashes causing unmitigated outage | Caught by availability/runbook tests |
| 56 | Policy cache outage leaves stale ALLOW active indefinitely | Fail-secure/expiry rules enforced |
| 57 | Secret injection leaks value into process logs | Secret scanning/runtime controls FAIL |
| 58 | Emergency `skipPolicy` persists post-incident | TTL/revocation/independent audit enforce closure |
| 59 | CI deploy tries bypassing review/attestation | Blocked by protected admission policies |
| 60 | Restored test environment sends real emails/webhooks | Blocked by network egress controls |

### 31.4. Architecture mismatch and common-mode failures

| # | Scenario | Outcome to prove |
| --- | --- | --- |
| 61 | Gateway/mesh/service all trust one spoofed header | Caught by trust-root reviews |
| 62 | Mesh/PDP logs sit in the same mutable app DB | Audit independence/completeness evaluated |
| 63 | Central CA/PDP compromise impacts many services | Blast-radius/incident plans and revocations exist |
| 64 | Canary and production drift to different policy versions | Caught by drift metrics and versioned tests |
| 65 | Sidecar bypassed via host-network or direct pod IP | Caught by network/PEP coverage checks |
| 66 | Reviewer relies solely on "Zero Trust enabled" badge | Rejected by evidence checklist |
| 67 | 5-layer proxy proposed without SLOs or runbooks | Blocked by precondition gate |
| 68 | Metrics collector dies leaving error counts at zero | Heartbeat/freshness alert fires |
| 69 | Critical pattern removed without invariant tests | Architecture fitness gate FAILS |
| 70 | New feature adds GraphQL/CLI path missing from threat model | Caught by coverage inventories and tests |
| 71 | Extracted service retains shared DB superuser | Effective permission review FAILS |
| 72 | Pattern loses owner post-reorg | Governance review enforces owner/escalation |
| 73 | Rollback re-enables "allow from private subnet" default | Blocked by fail-safe regression tests |
| 74 | Test asserts HTTP 403 while object already exported | Caught by side-effect assertions |
| 75 | Untrusted deploy YAML claims `securityVerified=true` | Independent policy verifier distrusts claim |

### 31.5. Positive tests: keep legitimate workflows running

1. Users with matching tenant and ACLs read documents across REST, GraphQL, and mobile under consistent policies.
2. Workloads holding valid action/resource grants call internal APIs with verified identities.
3. PDP/mesh certificate rotations complete without unintended policy gaps.
4. Policy shifts `v42 -> v43` via canary, drift is observed, and controlled rollbacks succeed.
5. Payments execute once even when HTTP responses time out and clients retry identical intents.
6. Valid export jobs enforce approvals, grants, quotas, and TTL-bounded outputs.
7. Duplicate outbox deliveries trigger only one logical consumer side effect.
8. Business updates fitting one DB transaction complete cleanly without distributed sagas.
9. Caches match principal/tenant/action/version strictly within approved TTLs.
10. Roles revoked prior to sensitive actions deny cleanly per policy.
11. WORM/backup DR restores cleanly without resurrecting erased active data.
12. Error paths inform valid users how to request access or retry safely without failing open.
13. Monoliths with strict module boundaries and scoped IAM satisfy invariants without meshes.
14. Microservices when chosen maintain distinct workload credentials and DB boundaries.
15. Audits correlate policy decisions with business outcomes during incidents.
16. Control-plane outages transition cleanly to `PENDING`/`DEGRADED` with SLO visibility and alerts.

### 31.6. Integration test example: Gateway does not replace resource PEP

```ts
describe("resource authorization across entry points", () => {
  it("rejects cross-tenant order read through public API", async () => {
    const actor = await fixtureUser("tenant-A", ["order.read"]);
    const before = await auditFixture.businessReadCounter("order-B-91");

    const response = await api.as(actor).get("/orders/order-B-91");

    expect([403, 404]).toContain(response.status);
    expect(await auditFixture.businessReadCounter("order-B-91"))
      .toBe(before);
    expect(await leakFixture.containsOrderBData(response)).toBe(false);
  });

  it("rejects same action from internal worker without job grant", async () => {
    const worker = await fixtureWorkload("export-worker-prod");
    const before = await storageFixture.exportedObjectsCount();

    const result = await internalApi.as(worker).requestExport({
      tenantId: "tenant-B",
      projectId: "project-B",
      approval: true,
      jobGrant: "self-declared"
    });

    expect(result.enforcement).toBe("DENY");
    expect(await storageFixture.exportedObjectsCount()).toBe(before);
  });
});
```

This is **test pseudocode**, not an executable suite; `fixtureUser` and `internalApi` are fictional interfaces. HTTP 403 alone is insufficient if data already leaked to logs, caches, or providers before `DENY`; instrument DB/storage/providers cleanly.

### 31.7. Integration test example: PDP outage never opens permissions

```ts
it("fails securely if policy evaluation is unavailable", async () => {
  await policyServiceSandbox.injectTimeout();
  const actor = await fixtureUser("tenant-A", ["document.export-bulk"]);
  const beforeJobs = await jobs.countForTenant("tenant-A");
  const beforeObjects = await objectStore.countForTenant("tenant-A");

  const response = await api.as(actor)
    .post("/exports", { projectId: "project-39" });

  expect([403, 503]).toContain(response.status);
  expect(await jobs.countForTenant("tenant-A")).toBe(beforeJobs);
  expect(await objectStore.countForTenant("tenant-A")).toBe(beforeObjects);

  const event = await auditFixture.findByTrustedRequestId(
    response.trustedRequestId
  );
  expect(event.evaluation).toBe("INDETERMINATE");
  expect(event.enforcement).toBe("DENY");
});
```

**Note:** `403` vs `503` depends on contracts, yet "no policy decision" must never be mistaken for "permitted." When mandatory audits fail, tests must verify the separate audit-failure policy as well.

### 31.8. Mutation tests to expose control theater

Inside authorized sandboxes, intentionally mutate:

- Strip the resource PEP from `Orders Service`.
- Switch principal lookup from verified JWT context to raw `X-User-Id`.
- Disable execution-time grant verification in workers.
- Flip `INDETERMINATE` to `ALLOW` on PDP timeout.
- Strip actor+tenant from cache keys, leaving resource ID only.
- Grant saga compensations wildcard admin privileges.
- Remove deduplication from outbox consumers.
- Make Gateway deny after DB commits already succeeded.
- Swap scoped DB role for superuser.
- Let callback replays re-charge cards or re-send emails.
- Skip privacy replays prior to restore promotion.
- Add a feature flag disabling resource authorization.
- Kill verifier heartbeats while dashboards remain "healthy."
- Swap canary image digests for mutable production tags.

Tests must fail whenever mutations break invariants. Checking status codes without side effects lets dangerous mutations pass unnoticed.

## 32. Fault injection: testing patterns under partial failure and permission shifts

### 32.1. Failure injection checkpoints

```text
T1: Client sends request, Gateway authenticates successfully
T2: Gateway forwards, service principal/resource context missing
T3: Service PEP calls PDP, PDP times out or returns malformed decision
T4: PDP PERMIT, obligation/step-up incomplete
T5: Resource permission revoked between check and DB update
T6: Stale cache ALLOW while policy bundles v42/v43 coexist
T7: DB update commits, outbox publisher has not emitted event
T8: Queue delivers duplicate/reordered jobs
T9: Worker grant expires as execution starts
T10: External provider commits effect, ACK drops
T11: Circuit breaker opens during control-service fault
T12: Rate-limit store stops responding
T13: Mesh certificate expires, sidecar/control plane partitioned
T14: Network policy bypassed via host network/direct internal route
T15: Audit collector accepts event before durable persistence finishes
T16: Backup restore receives stale snapshot lacking privacy ledger
T17: Canaries run different config/policy version from production
T18: Production rollout half-done, one zone lost
T19: Signer/deployer identity rotated or suspected compromised
T20: Emergency access TTL expires mid-long-running operation
```

### 32.2. Verify four dimensions at every checkpoint

| Dimension | What to observe |
| --- | --- |
| **Security** | Zero policy-violating ALLOWs, zero leaked data, zero self-escalated rights |
| **Correctness** | Zero duplicate effects; business invariants hold or UNKNOWN states reconcile |
| **Availability** | Approved degraded behavior; no unescalated SLO breaches |
| **Evidence** | Decisions, policy versions, side effects, and fault traces correlate cleanly |

Never stop at "the service recovered." Verify **what it did while broken**.

### 32.3. Race example between cache and revocation

```mermaid
sequenceDiagram
    participant U as User
    participant A as API
    participant C as AuthZ cache
    participant P as Policy authority
    participant D as Data store
    U->>A: Read doc-91
    A->>C: Get cached decision
    C-->>A: ALLOW (old policy version)
    P-->>C: Revoke/update invalidation delayed
    A->>D: Read doc-91
    Note over A,D: If policy requires immediate revoke, this is a vulnerability
```

Tests must reproduce true interleavings rather than exercising caches solely when healthy. Mitigations include short-lived grants, version-bound decisions, or data-boundary re-checks aligned with revocation SLAs.

### 32.4. Data mutation post-policy check example

```sql
-- Illustrative conditional update partially mitigating TOCTOU.
UPDATE documents
SET sharing_state = 'PUBLIC',
    version = version + 1
WHERE id = :verified_document_id
  AND tenant_id = :verified_tenant_id
  AND version = :expected_version
  AND owner_id = :verified_actor_id
  AND classification <> 'RESTRICTED';
```

SQL **cannot replace all business rules, Approvals, SoD, or MFA**, and demands checking updated row counts plus commit/rollback logic. It demonstrates why enforcement must **reach state at side-effect time**, not stop at the Gateway.

### 32.5. Testing traffic bypasses

If mesh policy guards port A while workers hit port B directly, mTLS dashboards stay green. Test **network reachability + caller identity + resource authorization** on every path. Never run production-disrupting tests outside authorized scopes.

### 32.6. Controlled resilience drills

DR/game-day drills can simulate PDP outages or mesh cert failures. Prepare:

1. Synthetic tenants and records.
2. Isolated sandboxes or authorized canaries.
3. Budgets/timeouts preventing cascading outages.
4. Predefined invariants and abort conditions.
5. Audit and reconciliation evidence.
6. Post-drill runbook reviews and updates.

## 33. Migration: removing or replacing an unsuitable pattern

### 33.1. Never strip a pattern before inventorying what it actually guards

A team decides to drop a Gateway, mesh, or PDP to cut latency. Yet if that component was **the sole place checking mTLS/authn/rate limits**, ripping it out opens immediate holes.

Before replacing:

- List active controls and the trust boundaries they cover.
- Audit live traffic and privileged entry points.
- Capture invariants/tests those controls must uphold.
- Build replacement controls at proper enforcement points.
- Review failure semantics and operational ownership.

### 33.2. Controlled strangler migration

```text
Old control path
  -> instrument/measure real coverage
  -> establish domain PEP/resource checks
  -> run negative tests against old and new paths
  -> canary new enforcement path
  -> reduce old dependency while monitoring
  -> retire old control only when replacement proven
```

Never leave two coexisting paths with uneven policies where attackers pick the weaker route. While old and new coexist, sensitive operations must satisfy **identical security contracts** even across differing implementations.

### 33.3. Bounded shadow evaluation

A new policy engine can run in shadow mode:

```text
Effective policy v42 -> PERMIT (enforced)
Shadow policy v43    -> DENY (not enforced)
Comparison           -> DIVERGENCE
```

Explicitly log `enforced=false` on shadow results so nobody mistakes them for active blocks. Shadow runs must never trigger side effects, leak PII, or exceed latency/risk bounds.

### 33.4. Pattern removal requires full cleanup

Removing a service mesh can leave behind:

- Stale service accounts and certificate grants.
- Orphaned network policies and proxy ports.
- Old secrets and CA trust roots.
- Unowned monitoring rules.
- Legacy routing aliases and endpoints.

Removing an event platform leaves queues, DLQs, PII-laden event payloads, replica logs, and replay commands. **Security surface cleanup** is mandatory migration work, not just deleting manifests.

### 33.5. Rollbacks must never re-open bypasses

If policy v43 causes false denials, rolling back to approved v42 within defined risk bounds is valid; never toggle `ALLOW_ALL=true`. When rolling back a microservices split toward a monolith, keep data formats, permissions, and event states compatible without restoring stale ACLs or credentials.

### 33.6. Definition of Done for removing a pattern

1. Threat/asset coverage does not regress outside approved risk acceptances.
2. All entry points pass proper final enforcement.
3. DENY/no-side-effect and valid ALLOW tests PASS.
4. Effective IAM/DB/KMS/network permissions remain least privilege.
5. Observability/alerts retain owners with zero blind spots.
6. Outage/failure behaviors are rehearsed.
7. Old control planes, credentials, and roles are retired or scoped down.
8. ADR records why the pattern was removed and triggers to revisit.

## 34. Sample Architecture Decision Record (ADR)

```text
ADR-151: Do not adopt service mesh + central PDP + sagas
         platform-wide at the current stage

Context:
- Multi-tenant SaaS with Documents, Users, and Export jobs.
- Core needs: object-level authorization, bounded exports,
  tenant-scoped data access, and grant-bound async workers.
- Small ops team lacking proven workload identity/cert rotation SLOs
  or PDP distribution/outage runbooks.
- Proposal suggested Gateway, mesh, remote PDP, CQRS, and Kafka/sagas
  to boost "Zero Trust," yet several new controls did not enforce
  resource ownership or side effects.
- Shared DB superuser credentials and un-granted legacy workers exist
  today and represent the highest-priority risk.

Goals:
- Authenticated principal A cannot read/edit tenant B resources.
- DENY/unknown policy never produces sensitive business effects.
- Async exports enforce scoped approvals/grants/quotas and idempotency.
- Runtime/build credentials obey least privilege and auditing.
- Meet availability/SLOs with current staffing and practical runbooks.
- Preserve future ability to scale/refactor with clear evidence.

Decision:
- Use modular monolith/domain modules with verified identities and
  function + resource PEPs at use-case/data boundaries.
- Gateway enforces external AuthN, coarse quotas, and routing only;
  never acts as sole authority for resource permissions.
- Retain TLS/authenticated service comms per threat model without
  mandating a service mesh given current traffic/ops constraints.
- Version and test authorization logic inside a domain library;
  revisit local/remote PDPs only when policy graph complexity and
  consistency demands warrant, backed by availability/revocation SLAs.
- Use single DB transactions rather than Kafka/sagas for local state;
  for async exports, use durable outbox/job queues, stable command IDs,
  idempotent consumers, and execution-time grants.
- Forbid long-lived ALLOW caches on privileged actions; low-risk reads
  may cache strictly keyed by principal/tenant/action/version/TTL.
- Isolate DB/IAM roles, secret grants, and network egress per service/
  worker; eliminate shared superuser credentials.
- Maintain encrypted backups/storage with bounded retention, scoped
  restore access, and security/privacy reconciliation on recovery.
- Audit policy evaluation, final enforcement, and business outcomes;
  never rely solely on WAF/Gateway/HTTP statuses.
- Implement negative/integration/fault tests covering cross-tenant,
  stale grants, provider timeouts, duplicate queues, PDP outages,
  authz caches, and side effects.
- Enforce canary/rollout gates, protected IAM/policy edits, alerts,
  JIT/break-glass emergency paths, and incident runbooks.

Not chosen at this stage:
- Mandatory sidecar service mesh across every component.
- Synchronous remote central PDP calls on every read/row.
- Microservices per domain module purely for deploy isolation.
- Sagas and CQRS/event sourcing for local CRUD transactions.
- WAF as BOLA defense or TLS as AuthZ proof.
- 24-hour ALLOW caching to mask PDP outages.
- Forever WORM backups ignoring retention/privacy policies.
- Blanket encryption layers lacking key boundaries/use cases.

Rationale:
- Chosen design satisfies hard invariants with fewer states and control
  planes, simplifying testing, auditing, and clear ownership.
- Resources/tenants live in domain services; edges/meshes lack enough
  business context for object-level ACLs.
- Async exports represent genuine dual-writes needing an outbox, while
  sagas everywhere add needless partial-failure surface.
- Current identity, observability, and SRE maturity do not support safe
  operation of a distributed policy/control platform yet.
- Avoids common-mode failures and outage fail-open pressure.

Trade-offs:
- Modular monolith requires strict module boundaries and DB roles, or
  process compromise widens blast radius.
- Less flexible per-service independent scaling and deployment.
- Growing policy complexity demands disciplined domain library updates
  and consistent rollout across entry points.
- Re-checking ACLs on reads adds latency requiring benchmarks.
- Lacks central mesh telemetry; must invest in logging, TLS identities,
  service tracing, and network controls directly.
- Extracting modules later requires migrating data/permissions,
  contracts, tracing, queues, and runbooks.

Acceptance criteria:
- Cross-tenant/unauthorized reads and writes DENY across REST, GraphQL,
  internal RPC, and worker/CLI paths with zero side effects.
- Resource PEPs evaluate verified actor, tenant, resource, and policy
  versions, ignoring raw client headers.
- Workers hold zero shared admin DB roles; grants bind action,
  tenant/resource, expiry, and executor identity.
- Duplicate/retried async requests produce zero duplicate effects;
  unknown provider outcomes reconcile cleanly.
- Unavailable PDP/policy store grants zero privileged ALLOWs;
  fail-secure behavior verified by tests.
- Security audits/monitors catch policy drift, direct PEP bypasses,
  stale caches, and decision-to-outcome mismatches.
- DR, cert/secret rotations, and IAM changes have owners and runbooks.
- Pattern edits preserve coverage/availability within approved risks.

Revisit triggers:
- Domain teams need independent deploys/scaling as services multiply.
- Stronger security isolation mandates (KMS, sensitive data tiers).
- Mature service-to-service identity, cert, and policy operations.
- Authorization graphs outgrow domain libraries so remote/local PDPs
  improve consistency with proven SLOs.
- Real distributed queues/external effects require sagas.
- Telemetry proves current complexity exceeds alternatives.
- Compliance, availability, or data residency mandates shift.

Residual risks:
- Monolith compromise can span modules; mitigate via scoped DB/KMS IAM
  and segmentation.
- Signed, tested policy code can still contain logic bugs; mitigate via
  negative tests, policy reviews, and audits.
- Compromised service accounts, CI, or control planes can bypass layers;
  mitigate via SoD, short-lived grants, and independent evidence.
- Domain growth shifts trade-offs; never treat ADRs as permanent decrees.
```

### 34.1. ADRs are revisable decisions, never technology bans

ADRs should record **date, owners, status, context, alternatives, decision, consequences, and revisit triggers** per organizational standards. The sample above illustrates academic structure rather than claiming every multi-tenant SaaS should pick a monolith.

A strong ADR answers: "If next year we run many services with rapidly changing policies, what data and telemetry will prove a new choice outperforms today's?"

## 35. Checklist to evaluate whether a pattern truly fits

### 35.1. Before choosing

- [ ] Assets, actors, trust boundaries, and threat/abuse cases are explicitly identified.
- [ ] Security invariants are written as verifiable conditions rather than slogans.
- [ ] Hard constraints are separated from optional trade-offs.
- [ ] The proposed pattern genuinely solves a problem at the relevant boundary.
- [ ] Threats the pattern does **not** solve are documented.
- [ ] Prerequisites are verified: workload identity, policy data, owners, SLOs, tooling.
- [ ] **Not using the pattern** and simpler alternatives were evaluated.
- [ ] Configuration, operational, version-upgrade, and cert/key rotation costs are estimated.
- [ ] Risks from management planes, telemetry, shared secrets, and added endpoints are assessed.
- [ ] Common-mode failures and shared trust roots are controlled.
- [ ] Real benchmark/traffic/workload data informs the choice rather than vendor marketing.
- [ ] Pattern is not picked merely for labels like "Zero Trust," "microservice," "mesh," or "immutable."

### 35.2. Identity, AuthZ, and boundary coverage

- [ ] Verified principal/workload identity comes from trusted sources, never raw client headers.
- [ ] Function permissions are distinct from resource/tenant permissions and both are enforced.
- [ ] Gateways/WAFs are never treated as the sole authority for resource ownership.
- [ ] mTLS workload identity never automatically replaces delegated user/job grants.
- [ ] Entry-point inventory covers REST, GraphQL, gRPC, queues, CLIs, crons, admin, and migrations.
- [ ] PEPs sit at or prior to actual business/data side effects.
- [ ] Races and revocations between authorization decision and execution are handled.
- [ ] Distributed policies enforce versioning, integrity, attribute freshness, and drift handling.
- [ ] Sensitive ALLOW decisions are never cached beyond allowed expiration/revocation rules.
- [ ] PDP `NOT_APPLICABLE`/`INDETERMINATE`/timeouts never yield privileged ALLOWs.
- [ ] Obligations/step-ups/approvals are enforced, not merely PDP PERMIT.
- [ ] DB/Storage/KMS IAM are scoped without shared admin accounts "for simplicity."
- [ ] Direct-to-service/worker and resource BOLA bypass tests run even when ingress filters work.

### 35.3. Data, cryptography, and privacy

- [ ] Encryption at rest, in transit, and E2EE are distinguished; TLS is never called E2EE.
- [ ] Encryption/KMS designs match threat boundaries and key authority.
- [ ] Keys have owners, rotation, revocation, recovery, and audits.
- [ ] A compromised application cannot decrypt all datasets/tenants unnecessarily.
- [ ] Data layout (shared schema / per-tenant / per-DB) matches isolation and blast-radius needs.
- [ ] RLS and query scoping are tested using effective DB roles and multi-tenant fixtures.
- [ ] Shared data caches and CDN responses isolate principals, tenants, resources, and versions.
- [ ] Event payloads, backups, audits, and metrics avoid excessive PII/secrets.
- [ ] Retention/WORM aligns with recovery and privacy, supporting legal holds, corrections, and erasures.
- [ ] Restores from old snapshots reconcile security/privacy state before serving.
- [ ] Signed URLs and capabilities specify clear scope, TTL, and revocation rules.
- [ ] Logging, tracing, and security agents open zero new data-classification leaks.

### 35.4. Reliability and distributed consistency

- [ ] Bounded retries apply solely to operations with proper idempotency/reconciliation semantics.
- [ ] Retries never convert provider timeouts post-commit into duplicate side effects.
- [ ] Circuit breaker fallbacks never return privileged ALLOWs when policies are unavailable.
- [ ] Rate limits and quotas enforce actor/tenant/action/resource budgets.
- [ ] Bulkheads avoid unbounded queues or dropping mandatory audits.
- [ ] Transactional outbox is used solely when dual-writes truly exist.
- [ ] Outbox consumers implement idempotency/dedup and replay protection.
- [ ] Outboxes are never mistaken for exactly-once business effects or external provider atomicity.
- [ ] Sagas are chosen solely when multiple local transactions and compensations are genuinely required.
- [ ] Compensations also enforce authorization, scope, identity, audits, and failure handling.
- [ ] Event replays never trigger live external provider/payment/email calls.
- [ ] CQRS projections never rely on stale ACLs permitting unauthorized reads.
- [ ] Event sourcing defines PII retention, schema evolution, and integrity policies.
- [ ] Rollbacks and promotions are tested across mixed-version and partial rollouts.

### 35.5. Operational prerequisites and failure semantics

- [ ] Owners exist for control planes, policies, certificates, secrets, and incident response.
- [ ] Timeouts, network partitions, stale caches, and invalid configs have explicit behaviors.
- [ ] `DENIED`, `INDETERMINATE`, `UNAVAILABLE`, and `UNKNOWN_EFFECT` are cleanly distinguished.
- [ ] PDP/IdP/KMS/audit failures never open unverified permissions.
- [ ] Security-critical gates are never skipped merely to hit short-term SLOs.
- [ ] Emergency/break-glass mechanisms enforce JIT, TTL, scope, approvers/audits, and post-reviews.
- [ ] Certificate/identity/secret rotations have tested runbooks and drills.
- [ ] Canaries have full metrics/health; promotions halt if telemetry drops.
- [ ] Rollbacks revert to known-good policies/artifacts rather than stripping AuthZ/TLS.
- [ ] Pattern removal cleans up orphaned credentials, routes, roles, and control-plane APIs.
- [ ] Editing policies, signing/deployments, KMS, and audits enforces SoD per risk.
- [ ] Capacity/resource budgets, costs, and availability impacts are accepted.

### 35.6. Evidence and testing

- [ ] Negative tests verify unauthorized business **side effects**, not merely HTTP 403.
- [ ] Tests cover cross-tenant access, direct internal access, token spoofing, stale policies, and grant expiry.
- [ ] Concurrency tests cover approval consumption, idempotency, and TOCTOU.
- [ ] Fault injection covers PDP outages, control-plane splits, duplicate queues, and KMS failures.
- [ ] Tests prove policy replacements preserve full coverage.
- [ ] Positive tests prove legitimate users and workloads continue succeeding.
- [ ] Runtime evidence verifies effective IAM/DB permissions and network reachability.
- [ ] Architecture fitness functions/CI gates catch bypasses when new routes or workers land.
- [ ] Policy decisions correlate directly to final enforcement and business outcomes.
- [ ] Monitoring tracks policy drift, missing PEP decisions, anomalous privileged ALLOWs, and common-mode faults.
- [ ] Heartbeats/freshness monitor verifiers, scanners, and telemetry; zero alerts never equals PASS.
- [ ] ADRs document context, options, decisions, trade-offs, and revisit criteria.
- [ ] When patterns are declined, alternate controls have owners and verification so threats never stay unmitigated.
- [ ] Academic/Security QA reviews completeness and accuracy in a dedicated pass, never replacing technical verification.

## 36. Self-assessment questions

1. Why can a well-known secure architecture pattern still be unsuitable for a small system?
2. How do pattern, principle, security control, and implementation differ?
3. Can an API Gateway prevent BOLA if the backend service skips resource ownership checks?
4. Which threat classes does a WAF handle well, and which can it never solve?
5. What does mTLS authenticate, and why does it not prove a user may read document X?
6. Is `"Zero Trust enabled"` sufficient proof of object-level authorization?
7. Why do multiple layers all trusting a client-sent `X-Role` header fail to provide real defense in depth?
8. Through which components can adding a new pattern increase attack surface?
9. When can a modular monolith be more secure than microservices?
10. When do microservices genuinely reduce blast radius?
11. Why does splitting processes while sharing a DB superuser fail to isolate security domains?
12. Which SLOs, rotation capabilities, and ownership details must be checked before adopting a service mesh?
13. When a service mesh control plane fails, how should apps respond without opening permissions?
14. How do workload identity, end-user identity, and delegated job grants differ?
15. What benefits and single-point-of-failure risks does a central PDP introduce?
16. How does a PDP `PERMIT` differ from final PEP enforcement `ALLOW`?
17. Should `NOT_APPLICABLE` and `INDETERMINATE` ever default to `PERMIT`? Why?
18. When excessive remote PDP calls hurt latency, what alternatives exist?
19. How must local policy bundles verify integrity/versions and manage staleness/revocation?
20. When does RBAC fit, and where does it fall short for tenant/document permissions?
21. What trust-source and attribute-freshness challenges does ABAC create?
22. When should ReBAC be chosen over simple roles?
23. Why should small systems usually avoid writing custom full-featured policy DSLs?
24. Does complete mediation require calling a remote PDP for every byte?
25. Name entry points outside web REST commonly overlooked in authorization architectures.
26. Why does network segmentation curb lateral movement without replacing resource AuthZ?
27. Which supply-chain, physical, and operator risks remain in air-gapped systems?
28. Why is "deny outbound" paired with opening `*` during outages dangerous?
29. When are HTTP retries safe, and when do they cause double payments or double role grants?
30. Why does a provider timeout fail to prove an operation did not commit?
31. Can idempotency keys protect against actors inventing fresh keys for the same intent?
32. How can an open circuit breaker during PDP downtime trigger fail-open?
33. By what criteria should bulkheads/rate limits key on principal, tenant, resource, or IP?
34. Why can rate limiting never patch a BOLA vulnerability?
35. When does a transactional outbox genuinely fix a dual-write bug?
36. Does an outbox guarantee exactly-once external business effects? Why?
37. What must consumers receiving duplicate events implement to prevent duplicate side effects?
38. Why is adding an outbox to a DB transaction with zero event subscribers overengineering?
39. What problem do sagas solve, and why is compensation not equivalent to undo?
40. When is a single DB transaction preferable to an orchestrated saga?
41. Why do compensation workers still require AuthZ and scoped grants?
42. Must CQRS and Event Sourcing always be deployed together?
43. What risks arise from keeping raw PII indefinitely in event logs?
44. How should event-sourcing replays handle external provider side effects?
45. How does caching `ALLOW` produce stale authorization after permission revocation?
46. Which attributes belong in an authorization cache key, and why?
47. How can CDN response caches lacking tenant/principal variation leak data?
48. What does encryption-at-rest protect, and why does it not replace resource authorization?
49. What constraints does E2EE impose on server-side search, recovery, and moderation?
50. How can a shared KMS widen blast radius if IAM grants `Decrypt(*)`?
51. When does field-level encryption add complexity without mitigating real threats?
52. Why do WORM backups defend against ransomware while conflicting with privacy/deletion?
53. What security guarantee distinguishes "immutable" from "tamper-evident"?
54. When do shared security libraries fit better than a central policy service?
55. How can a BFF reduce attack surface yet fail to replace downstream AuthZ?
56. Does database-per-tenant guarantee tenant isolation when cloud root accounts are shared?
57. When can shared-schema paired with proper RLS/PEPs outperform database-per-tenant?
58. How does a PDP deny/error differ from a provider `UNKNOWN_OUTCOME`?
59. When a policy engine goes offline, what types of fallbacks may be valid?
60. Why can security agents/RASP add privacy, latency, and compatibility risks?
61. If mesh, Gateway, and apps all trust one compromised identity issuer, where does the common-mode failure lie?
62. When can "zero security alerts" be a deceptive signal?
63. How do you distinguish hard constraints from optimizable trade-offs?
64. In the decision framework, why establish **kill criteria** before adopting a pattern?
65. What revisit conditions belong in an ADR deciding "no service mesh at this time"?
66. When retiring an obsolete pattern, why clean up orphaned roles/secrets/ports and re-check coverage?
67. During migrations running old and new policies concurrently, how do you stop attackers from choosing the weaker path?
68. What must shadow policy evaluation logs record to prevent mistaking them for active enforcement?
69. Which side effects beyond HTTP 403 should negative integration tests inspect?
70. Why does testing actual DB/IAM/network permissions matter more than reading diagrams?
71. When sagas/queues retry after revocation, which invariants must hold?
72. During a canary rollout, what happens if telemetry stops arriving?
73. How can an extra control layer degrade SLOs enough to pressure operators into fail-open?
74. If system recovery depends on a downed primary KMS/PDP, what must be prepared?
75. Why can rejecting a pattern without proposing alternate controls leave threats exposed?
76. Name three scenarios where misapplying a pattern makes a system **less secure**.
77. Compare Gateway-only AuthZ vs. resource PEPs in a multi-tenant SaaS.
78. When is a local policy library likely better than a remote PDP, and vice versa?
79. List at least five acceptance criteria and five residual risks for `ADR-151`.
80. Finally, frame architectural decisions as: "We adopt/decline X because of threat Y, boundary Z, invariant I, and evidence E," rather than "because it is a best practice."

**Key takeaway:** A **secure architecture pattern is only suitable when it mitigates the right threat at the right boundary** with matching authority, prerequisites, owners, failure semantics, and empirical execution evidence. Never confuse **WAFs/Gateways/mTLS/meshes** with resource authorization; never adopt **retries, caches, sagas, outboxes, or CQRS** solely to seem "modern" if they inject needless consistency, privacy, or availability risks. Pick **the simplest approach satisfying all invariants**, enforce least privilege, complete mediation, secure defaults, and defense in depth right where side effects occur; verify with negative integration tests and fault injection, and document trade-offs in ADRs. **Declining a pattern is a valid architectural decision—provided the underlying risk remains mitigated by verifiable controls.**
