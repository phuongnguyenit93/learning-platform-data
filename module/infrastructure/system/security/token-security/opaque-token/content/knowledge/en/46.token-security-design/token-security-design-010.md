# Recording Architecture Decisions

A token security system does not only need the right configuration; the development team also needs to know **why that configuration and architecture were chosen, which alternatives were rejected, who accepted the consequences, and what conditions force a revisit**. If decisions exist only in a meeting, chat message, or one engineer's memory, months later another team may alter the introspection cache, token lifetime, audience policy, or token storage without understanding the original risk trade-offs.

An **Architecture Decision Record (ADR)** is a short, structured record describing an important architectural decision along with its context and consequences. ADRs help teams maintain decision history, review security trade-offs, onboard new members, investigate incidents, and assess impacts when changing the Authorization Server (AS), Resource Server (RS), clients, or infrastructure.

The lesson **“Recording Architecture Decisions”** belongs to the chapter **“Token Security Design”** of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The module covers the opaque access token mechanism in OAuth 2.0, distinguishing it from JWT and how the RS verifies validity via introspection; while managing scope, audience, lifetime, revocation, caching, and resilience. This lesson focuses on **decision records**: recording design choices so readers understand the problem, criteria, options, decision, consequences, owners, evidence, and review triggers.

Examples use OAuth 2.0, RFC 6749/6750/7009/7662, resource indicators, Spring Boot 3.x, and Spring Security 6.5+ where illustrative. Service names, endpoints, clients, tokens, and numbers are simulated; decisions in the examples are not defaults suited to every organization.

## 1. Why record decisions?

Architectural decisions often outlive the people who made them. For example, a team chooses opaque tokens to control revocation via introspection. That choice entails:

- The RS must authenticate to the AS when calling introspection.
- The AS and token store become dependencies on the request path.
- Caching cuts latency/QPS yet introduces revocation delay.
- AS outages require an explicit failure policy.
- Token metadata and caller credentials must be protected.
- Capacity planning must account for introspection traffic.
- When changing issuers or multi-region topology, consistency must be re-examined.

If they only write “use opaque tokens because they are more secure than JWTs”, the team cannot know which trade-offs were accepted or which conditions invalidate the choice.

ADRs help:

1. **Preserve rationale:** record the problem and drivers at the time of decision.
2. **Make trade-offs transparent:** show benefits, costs, and risks of each option.
3. **Create accountability:** identify owners, approvers, and implementers.
4. **Support reviews:** reviewers examine logic and evidence.
5. **Reduce repeated decisions:** later teams find previous evaluation outcomes.
6. **Support operations:** on-call knows expected behavior when AS/caches/keys fail.
7. **Manage change:** new ADRs supersede old decisions instead of silently rewriting history.

## 2. What is an ADR and what is it not?

An ADR is a record of **one architecturally significant decision**. It is usually short enough to read quickly, yet clear enough that someone absent from the meeting understands why the system works that way.

| Document | Purpose | Example |
|---|---|---|
| ADR | Records a decision and consequences | Choose opaque AT with introspection |
| Design/specification | Describes the full design or contract | API introspection contract |
| Runbook | Operational step-by-step instructions | Handle AS introspection outage |
| Security standard | Broadly mandatory rules | Never log bearer tokens |
| Threat model | Analyzes assets, threats, controls | Token theft and replay |
| Change record | Tracks a specific change execution | Rotate RS introspection credential |
| Incident report | Records a past event and response | Token cache held active verdict too long |

An ADR can link to these documents, yet should not copy their entire contents. For example, the ADR states “positive introspection cache max 20 seconds because revocation SLO is 30 seconds”; the runbook describes how to measure cache/invalidation; the test report proves behavior.

### 2.1. An ADR is not meeting minutes

Meeting minutes capture who said what and how discussion unfolded. An ADR captures:

- The problem to solve.
- The options genuinely considered.
- Criteria and constraints.
- The final decision.
- Consequences and residual risks.
- Owners, approvals, and status.

There is no need to transcribe every opinion or debate. Keep the reasoning needed to evaluate the decision later.

### 2.2. An ADR does not replace code/config

An ADR does not prove the implementation is currently accurate. It must link to source/config/test/monitoring evidence where available. If the ADR states cache TTL is 20 seconds while production config is 5 minutes, that is configuration drift requiring resolution.

### 2.3. An ADR is not a policy override

An approved ADR cannot legitimize violating laws, security standards, or protocol requirements. If an exception is needed, record the policy owner, scope, expiration, and risk acceptance per organizational process.

## 3. When is an ADR needed?

Not every change needs an ADR. Create one when a decision:

- Affects multiple services, teams, clients, or resources.
- Establishes a security boundary or alters a trust relationship.
- Is hard to reverse or carries high migration cost.
- Changes authentication/authorization semantics.
- Impacts revocation, privacy, availability, or incident response.
- Introduces a new dependency on the request path.
- Affects key/secret lifecycle or cryptographic trust.
- Establishes a risk acceptance/exception.
- Has multiple viable alternatives with differing trade-offs.

Examples warranting an ADR:

- Choosing opaque tokens vs. JWTs for access tokens.
- Using per-request introspection vs. bounded positive caching.
- Storing raw opaque tokens vs. keyed digests in the token store.
- Using per-RS credentials vs. shared introspection credentials.
- Choosing the audience/resource model across multiple APIs.
- Defining the revocation SLA and behavior when AS is unavailable.
- Using mTLS/DPoP vs. plain bearer tokens.
- Choosing a multi-region consistency strategy for token state.
- How to migrate clients/RSs currently using JWTs to opaque tokens.

Examples usually not needing a separate ADR:

- Renaming an internal variable without changing semantics.
- Fixing a typo in documentation.
- Bumping a patch version without changing behavior/trust boundaries.
- Updating a test fixture without affecting contracts.

If a small decision repeats in many places, document it as a standard or guideline instead of creating many identical ADRs.

## 4. One ADR should record one decision

ADRs are valuable when their scope is narrow enough that status and consequences are clear. Do not cram the entire “OAuth security architecture” into a single ADR.

For example, the following decisions may be related yet should be split:

1. Choosing opaque access tokens for Orders API.
2. Choosing the introspection cache policy.
3. Choosing HMAC digest lookup in the token store.
4. Choosing per-resource audience.
5. Choosing a sender-constrained token profile.
6. Choosing multi-region revocation consistency.

ADRs can link to each other by ID. If one decision depends on another, document the dependency explicitly.

### 4.1. Avoid splitting too finely

Do not create a separate ADR for every timeout, metric name, or field mapping when those are implementation details under the same decision. Record key parameters in the main ADR or a specification referenced by the ADR.

### 4.2. Signs the scope is too broad

- Multiple decisions can be approved/rejected independently.
- Multiple owners lack shared authority.
- One part is accepted while another remains unresolved.
- Consequences of different choices get tangled together.
- The ADR grows as long as a design document and becomes hard to update.

When seeing these signs, split ADRs along decision boundaries and create an overview linking them.

## 5. Principles for writing good decision records

### 5.1. Record facts and context at decision time

Record versions, dates, constraints, traffic assumptions, SLOs, client capabilities, and known threat models. Never rewrite history to make an old decision look smarter after seeing the outcome.

### 5.2. State criteria before choosing an option

Criteria may include:

- Security properties.
- Protocol/interoperability.
- Revocation latency.
- Availability/latency.
- Throughput/cost.
- Privacy/data minimization.
- Operational complexity.
- Migration/rollback.
- Team capability and support model.

Avoid picking an option first and inventing criteria afterward to defend it.

### 5.3. Describe options fairly

Each option needs pros, cons, risks, and applicability conditions. Do not construct a strawman weak alternative just to make the preferred choice look obvious.

### 5.4. Record consequences clearly, including negative ones

If opaque introspection increases dependency on the AS, state it. If positive caching delays revocation visibility, state it. If offline JWTs remain accepted until exp, state it. Never hide trade-offs behind generic words like “secure”, “scalable”, or “best practice”.

### 5.5. Separate facts, assumptions, and decisions

- **Fact:** RFC 7662 defines a token introspection response containing an active field.
- **Assumption:** 90% of API traffic reuses the same access token within 20 seconds.
- **Decision:** RS caches positive verdicts for at most 15 seconds.
- **Consequence:** revocation may lag according to cache/invalidation design and processing delays.

Assumptions need owners and verification methods; if false, the ADR may need review.

### 5.6. Write for future readers

Readers may not know project history. Expand acronyms on first use, link needed documents, and state the decision owner and review date. Never write phrases like “as discussed in that chat thread”.

## 6. ADR statuses and lifecycle

A simple lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Accepted
    Proposed --> Rejected
    Accepted --> Superseded
    Accepted --> Deprecated
    Accepted --> Revisited
    Revisited --> Accepted
    Revisited --> Superseded
    Revisited --> Rejected
    Superseded --> [*]
    Deprecated --> [*]
    Rejected --> [*]
```

Meanings:

| Status | Meaning |
|---|---|
| Proposed | Under review, not yet an active decision |
| Accepted | Approved by the appropriate authority |
| Rejected | Considered but not chosen |
| Superseded | Replaced by another ADR |
| Deprecated | No longer applies; does not necessarily have a replacement |
| Revisited | Under re-evaluation; must state the current interim decision during review |

Status names can be customized per repository, yet semantics must be defined. Do not use Approved and Accepted interchangeably without a clear distinction.

### 6.1. Proposed must not be deployed as approved policy

Sandbox experiments may run within permitted scope, yet production rollout requires a separate approval gate. Proposed ADRs must explicitly state which parts are not yet authorized for production use.

### 6.2. Accepted does not mean implementation is finished

Decision status and implementation status are two separate statuses. An ADR may be Accepted while rollout is still pending. Track implementation tasks in an issue/project tracker; do not use ADR status to assume production is already compliant.

### 6.3. Supersede instead of editing history

When a decision changes, create a new ADR explaining:

- Which old ADR is replaced.
- Which trigger prompted the revisit.
- What changed in the context.
- Migration path and cutover time.
- Consequences of keeping/removing the old decision.

Retain old ADRs for auditing and historical understanding.

## 7. Minimum metadata of an ADR

Every ADR should include:

| Field | Purpose |
|---|---|
| ID | Stable identifier |
| Title | The recorded decision |
| Status | Proposed/Accepted/Rejected/Superseded/Deprecated |
| Date | Creation or acceptance date |
| Decision owner | Accountable person/team |
| Approvers/reviewers | Participating authorities |
| Scope | Services, clients, resources, environments |
| Related ADRs | Dependent/superseded decisions |
| Review trigger/date | When to revisit |
| Version/context | Baseline and assumptions |

Never put client secrets, raw tokens, private keys, passwords, token digests, or PII into metadata. Use approved aliases/references.

### 7.1. ID and filename

A convention might be:

```text
ADR-0042-use-opaque-access-tokens.md
ADR-0043-bound-introspection-cache.md
ADR-0044-per-resource-audience.md
```

IDs must be unique and never reused. Titles should describe the decision, not merely name a technology.

### 7.2. Metadata can use YAML front matter

```yaml
---
id: ADR-0042
title: Use opaque access tokens for Orders API
status: Proposed
date: 2026-12-05
owner: identity-architecture
scope:
  - orders-api
  - primary-authorization-server
review_trigger:
  - revocation-slo-change
  - introspection-capacity-breach
related:
  - ADR-0031
---
```

This is illustrative front matter. Repositories may use metadata files or ticket systems; what matters is consistent, searchable fields.

## 8. Structure of ADR content

A practical template:

1. **Context:** background and problem.
2. **Decision drivers:** criteria/priorities.
3. **Constraints and assumptions:** limits and uncertainties.
4. **Options considered:** evaluated alternatives.
5. **Decision:** choice and scope of application.
6. **Rationale:** why this option best meets the drivers.
7. **Consequences:** positive, negative, neutral.
8. **Security and privacy consequences:** threats, trust, data exposure, residual risks.
9. **Operational consequences:** monitoring, SLOs, capacity, incident handling.
10. **Implementation and migration:** rollout, compatibility, rollback.
11. **Verification:** tests, metrics, evidence, acceptance criteria.
12. **Ownership and review:** owner, approvers, trigger/date.
13. **References:** standards, specifications, and related ADRs.

Not every ADR needs equally long sections for every heading. A small decision can merge sections; a security-critical decision should retain full content for review.

## 9. Reusable ADR template

```markdown
# ADR-NNNN: <Decision title>

- Status: Proposed
- Date: YYYY-MM-DD
- Owner: <team/person>
- Scope: <services, clients, resources, environments>
- Review trigger/date: <condition or date>
- Related ADRs: <IDs or none>

## Context
<Problem, current state, affected flows and why a decision is needed.>

## Decision drivers
- <Security requirement>
- <Availability/performance requirement>
- <Interoperability/operational requirement>

## Constraints and assumptions
- <Known constraint>
- <Assumption + how it will be validated>

## Options considered
### Option A — <name>
- Benefits:
- Costs/risks:
- Conditions:

### Option B — <name>
- Benefits:
- Costs/risks:
- Conditions:

## Decision
<Chosen option, exact scope, policy boundary and exclusions.>

## Rationale
<Map the choice to the decision drivers.>

## Consequences
### Positive
- ...
### Negative
- ...
### Neutral / follow-up
- ...

## Security and privacy consequences
- Threats/controls:
- Residual risks:
- Data minimization:

## Operational consequences
- Dependencies/SLO:
- Metrics/alerts:
- Failure behavior:
- Runbooks/ownership:

## Implementation and migration
- Rollout:
- Compatibility:
- Rollback:

## Verification
- Tests:
- Evidence:
- Acceptance criteria:

## Review
- Owner:
- Approvers:
- Review trigger/date:

## References
- ...
```

Templates should be stored in a discoverable place with an owner. If the organization mandates an official security decision template, use it instead of creating a parallel version.

## 10. How to evaluate options

An ADR should show that options were evaluated against the same criteria. A decision matrix can help, yet do not pretend every factor reduces to an exact number.

### 10.1. Identify drivers and weights

Example for Orders API:

| Driver | Priority | How to verify |
|---|---|---|
| Revocation after grant revoke | Must | Revoke-to-denial integration test |
| Audience isolation | Must | Cross-resource negative test |
| Introspection availability | Must | Fault injection and SLO |
| P99 API latency | High | Load test with cache |
| AS capacity/cost | High | QPS/capacity model |
| Client compatibility | High | Contract tests |
| Privacy/data minimization | High | Response/log review |
| Operational simplicity | Medium | Runbook/on-call review |

Mark **must-haves** separately from tradeable criteria. An option violating a security must-have cannot win simply on a high total performance score.

### 10.2. Use a comparison table with explanations

Example:

| Option | Revocation | Request dependency | Latency | Operational cost |
|---|---|---|---|---|
| JWT offline | Usually until `exp` without a revocation check | JWKS/cache | Low after warm-up | Key rotation and revocation gap |
| Opaque introspection per request | AS state can be checked on every request | AS + token store | Depends on network/AS | High QPS and availability requirements |
| Opaque + bounded cache | Revocation bounded by cache/invalidation window | AS on cache miss | Can be lower | Cache consistency and TTL policy |

This table only describes general trade-offs. Concrete revocation semantics still depend on AS consistency, caches, event propagation, and RS validation.

### 10.3. Do not use total scores to hide security failures

If audience validation is wrong, that option must be eliminated or fixed before scoring performance. If the RS could fail open on introspection timeout, that is a security constraint to resolve, not a minor deduction in a weighted score.

### 10.4. Record reasons for rejecting options

Rejected options still need brief documentation:

- Which drivers did it fail to meet?
- Within what other scope might it still be usable?
- Which conditions would trigger re-evaluation?

This keeps future teams from repeating failed experiments or misunderstanding why a solution was previously rejected.

## 11. Common decision groups in opaque-token architecture

A decision map helps identify topics needing ADRs:

```mermaid
flowchart TD
    A[Token security architecture] --> B[Token profile]
    A --> C[Issuance policy]
    A --> D[Validation and introspection]
    A --> E[Authorization]
    A --> F[Lifecycle]
    A --> G[Storage and keys]
    A --> H[Operations]
    B --> B1[Opaque vs JWT / sender-constrained]
    C --> C1[Client, resource, scope, lifetime]
    D --> D1[Caller auth, cache, timeout, failure]
    E --> E1[Audience, tenant, object policy]
    F --> F1[Expiry, refresh, revocation]
    G --> G1[Token digest, encryption, key rotation]
    H --> H1[Metrics, incident, DR, migration]
```

You do not need an ADR for every node. Create ADRs for choices with independent impact; link ADRs that have dependencies.

### 11.1. Token profile

Record:

- Opaque vs. JWT access token.
- Bearer vs. sender-constrained.
- Issuer and token type/profile.
- Resource/audience semantics.
- Token lifetime and claims/metadata contract.
- Compatibility requirements.

### 11.2. Issuance policy

Record:

- Client registrations and permitted grant types.
- Scope request/consent/approved scope calculation.
- Resource indicators/audience.
- Token format selection.
- Access-token lifetime.
- Refresh token rotation/reuse behavior.
- Multi-tenant boundaries.

### 11.3. Validation and introspection

Record:

- Fixed introspection endpoint.
- RS caller authentication method.
- TLS/mTLS trust.
- `active` handling and metadata validation.
- Cache key, TTL, invalidation.
- Timeout/retry/circuit breaker.
- Fail-closed behavior.
- AS availability dependency.

### 11.4. Authorization

Record:

- Scope-to-authority mapping.
- Audience allowlist.
- Tenant/subject mapping.
- Object-level authorization.
- Client vs. user principal semantics.
- Default deny behavior.

### 11.5. Lifecycle

Record:

- Expiry and clock skew.
- Refresh token rotation.
- Token/grant revocation.
- Logout semantics.
- Key/secret rotation.
- Cache invalidation and legacy token drain.

### 11.6. Storage and keys

Record:

- Raw token vs. keyed digest.
- Encryption at rest.
- HMAC/KMS key lifecycle.
- Backup/restore.
- Access permissions.
- Audit and retention.

### 11.7. Operations

Record:

- Metrics/SLOs/alerts.
- Capacity planning.
- Runbooks.
- DR and region consistency.
- Migration/cutover/rollback.
- Ownership and support.

## 12. Recording decisions about token format

An ADR choosing opaque vs. JWT must state the **specific problem**. Never use statements like “opaque is more secure” or “JWT scales better” as complete conclusions.

### 12.1. Questions to answer

- How quickly must the RS know token state/revocation?
- Is an AS dependency in the request path acceptable?
- Does the RS have a reliable network path to the AS?
- Which token metadata must stay hidden from clients?
- Are there multiple RSs/audiences with separate policies?
- What are traffic volume and token cardinality?
- Can caching satisfy the revocation SLO?
- Do AS/token store have adequate HA/capacity?
- Do clients depend on decoding JWT claims?
- Is there a sender-constrained token requirement?

### 12.2. Example options

**Option A — JWT access token, offline validation**

- Benefits: RS verifies signature and claims locally; fewer remote calls.
- Costs: JWKS/key rotation, claim exposure, revocation gap without an extra mechanism.
- Fits when: short lifetime and revocation latency up to `exp` are acceptable.

**Option B — Opaque access token, per-request introspection**

- Benefits: RS gets verdicts from AS/token state; metadata need not be encoded in the token.
- Costs: AS/token store dependency, network latency, high QPS and availability design.
- Fits when: revocation/state checks are critical and AS capacity suffices.

**Option C — Opaque access token, bounded positive cache**

- Benefits: reduces remote calls while keeping revocation delay bounded.
- Costs: stale positive verdicts inside the cache window, invalidation complexity.
- Fits when: an explicit revocation SLO exists, cache TTL is bounded, and AS outage policies are defined.

### 12.3. Decision scope

Do not write “the whole company uses opaque” if the decision applies only to Orders API. Record:

- Client registrations in scope.
- Specific resource/audience.
- Environment/region.
- Grant types.
- Cutover date or rollout cohort.
- Exclusions and legacy compatibility.

## 13. Recording decisions about the introspection contract

Introspection is not just a URL. The ADR must define the contract between RS and AS.

### 13.1. Elements to finalize

| Concern | Decision question |
|---|---|
| Endpoint | From which trusted config does the URL come? |
| Caller authentication | Client secret, private_key_jwt, mTLS, or workload identity? |
| Authorization | Which RS may introspect which resources/tokens? |
| Request | How is the token passed in the body per contract? |
| Response | Which `active`, scope, aud, exp, and principal fields are required? |
| Error | How are HTTP 401/403/429/5xx/timeouts classified? |
| Privacy | What minimal metadata does the AS return? |
| Observability | Which correlation, metrics, and audits are recorded? |

### 13.2. Distinguishing inactive tokens from introspection failures

- HTTP 200 with `active:false`: AS returned an inactive verdict.
- HTTP 401/403: likely wrong RS caller authentication/authorization.
- HTTP 429: caller/rate limit.
- HTTP 5xx: AS or dependency error.
- Timeout/DNS/TLS: no trustworthy verdict received.
- HTTP 200 with malformed JSON or wrong field types: protocol/contract failure.

Do not record all cases as `invalid_token`. The ADR needs to define mappings to 401/403/5xx and alerts so on-call distinguishes invalid user tokens from AS integration failures.

### 13.3. Caller credentials are separate assets

RS introspection credentials are not end-user access tokens. The ADR must state:

- Each RS's identity.
- Credential method and storage reference.
- Permission scope at the AS.
- Rotation/overlap process.
- Audits and rate limits.
- Behavior when credentials are revoked/rotated.

Prefer a distinct identity per RS to bound blast radius; if using shared credentials, the ADR must explain why and list compensating controls.

## 14. Recording decisions about scope, audience, and principal

An ADR must clarify **who may call which API and perform which actions**. Never write only “use scope-based authorization”.

### 14.1. Scope

Record:

- Scope names and semantics.
- Who may request scopes.
- How AS computes granted scopes from request, consent, client, and resource policy.
- How RS maps scopes to authorities.
- Which scopes are sensitive or need step-up approval.
- Negative tests proving scopes are not broadened.

Example:

| Requested scope | Grant/policy | Effective scope |
|---|---|---|
| `orders:read` | Allowed | `orders:read` |
| `orders:read orders:write` | Client only allowed read | `orders:read` |
| `orders:admin` | Not registered | Not granted |

### 14.2. Audience/resource

Record:

- Official resource identifier.
- How clients request the resource.
- How AS verifies the client is permitted to request that resource.
- Which resource identifier the RS compares audience against.
- Whether a token can cover multiple resources and why.
- Gateway/downstream propagation rules.

Do not let clients self-declare `aud` and have the AS issue tokens for unauthorized resources.

### 14.3. Subject and client principal

Record:

- Whether tokens represent users or workloads.
- Subject namespace/issuer.
- Which client identity field is trusted.
- Where tenant context comes from.
- How service accounts and delegated users are handled.
- Where object-level authorization lives.

The same `sub` string from two different issuers is not automatically the same principal.

## 15. Recording decisions about expiration and revocation

Expiration and revocation are related yet distinct:

- **Expiration:** token naturally becomes invalid after a preset time.
- **Revocation:** authority actively invalidates a token/grant before expiry.

The ADR must state:

- AT TTL by resource/client/risk.
- RT lifetime and rotation.
- Clock skew/precision.
- Revocation granularity: token, grant, session, client.
- Revocation propagation and cache invalidation.
- Offline JWT behavior if still present.
- Logout/security incident semantics.

### 15.1. Write measurable revocation requirements

Never write “revoke immediately” if the architecture has caching. Write as an SLO:

```text
Requirement:
  A revoked opaque access token must stop being accepted
  by all production Orders RS instances within 30 seconds.

Measurement:
  time(revoke committed) -> time(last RS denial)

Included delays:
  AS state propagation
  positive cache TTL
  invalidation delivery
  RS clock/processing

Exclusions:
  explicitly documented disaster mode only
```

30 seconds is an example. The actual SLO must be approved by security/business owners and verified in multi-region tests.

### 15.2. JWT and opaque may have different revocation semantics

If JWTs are verified offline, RS may keep accepting tokens until `exp` after AS revokes the grant. Opaque tokens via introspection can receive `active:false`, yet caches may still delay the fresh verdict. The ADR must document both acceptance windows.

## 16. Recording decisions about caching and resilience

This group of decisions must state explicit trade-offs among availability, latency, QPS, and revocation freshness.

### 16.1. Cache policy

The ADR must record:

- Whether positive, negative, or both are cached.
- Key composition: issuer, token fingerprint, resource/caller context.
- Positive TTL and negative TTL.
- Whether TTL is capped by token `exp`.
- Whether invalidation events are supported.
- Single-flight/request coalescing.
- Cache eviction, memory limits, and multi-node behavior.
- Data encryption/access control if distributed cache.

### 16.2. Failure policy

Distinguish:

- Token verdict inactive.
- AS caller unauthorized.
- AS rate limited.
- AS unavailable.
- Network/TLS/DNS failure.
- Malformed/ambiguous response.
- Local cache hit/miss.

The ADR must state how each failure class is handled, whether retries apply, timeout budgets, and when requests fail closed.

### 16.3. Do not write “fail closed” and ignore UX/operations

Fail closed is the principle protecting authorization when no trustworthy verdict exists. Yet the ADR still needs to describe:

- HTTP responses to clients.
- Alerts and dashboards.
- Retry/backoff/circuit breakers.
- Whether a degraded mode is allowed.
- Support/on-call actions.
- Traffic recovery conditions.

Never create an “emergency allow” lacking an owner/expiry just to cut 401s.

## 17. Recording decisions about token storage and cryptographic keys

Storage ADRs must describe both how token records are looked up and the key lifecycle.

### 17.1. Raw token or keyed digest?

Options may include:

- Storing encrypted raw tokens.
- Storing unkeyed hashes/digests.
- Storing HMAC digests with separately managed keys.

Evaluate:

- Ability to look up by token received from RS.
- Consequences if the database is read.
- Consequences if the HMAC key is exposed or lost.
- Key rotation and dual-read migration.
- Backup/restore.
- Performance/indexing.
- Ability to support incidents/revocation.

Never write “hashing is secure” without stating hash type, key management, and threat model. Opaque tokens need high entropy; digest design does not replace secure token generation.

### 17.2. Key separation

Document each purpose separately:

- HMAC lookup key.
- Encryption/wrapping key.
- JWT signing key if JWTs exist.
- mTLS client private key.
- DPoP key.
- Database TLS key/certificate.

Never reuse one key across multiple purposes just for configuration convenience. The ADR should state owners, KMS/HSM references, versioning, rotation, revocation, and recovery.

### 17.3. Backup and restore

Storage decisions must state:

- Which snapshots/replicas contain token/grant data.
- Which key versions are needed to decrypt.
- How revocation events after the snapshot are replayed.
- Whether a restore could return revoked tokens to active.
- Who is permitted to restore and who reviews.
- RTO/RPO.

## 18. Recording decisions about multi-tenant and multi-region

These decisions directly impact blast radius.

### 18.1. Multi-tenant

The ADR must record:

- Tenant context source of truth.
- Tenant binding in grant/token metadata.
- Client/resource/tenant authorization matrix.
- Whether cache keys include tenant context.
- Whether introspection callers may query cross-tenant.
- Data isolation across DB, caches, logs, and backups.
- Support/admin access.

Do not trust a tenant ID merely because it appears in a request header or unverified custom claim not authenticated by the AS.

### 18.2. Multi-region

The ADR must record:

- Token issuance region and introspection region.
- Token/grant state replication mode.
- Revocation consistency guarantees.
- Cache invalidation propagation.
- Behavior during region partitions.
- KMS/secret availability and key replication.
- Failover/DR restore and revocation reconciliation.

If immediate revocation cannot be guaranteed during partitions, document the bounded window and risk acceptance. Never call eventual consistency “real-time”.

### 18.3. Region failover

Record triggers for switching regions, authorities allowed to invoke failover, DNS/service discovery behavior, credential availability, cache invalidation, and test drills. Avoid failovers inadvertently altering issuer/audience semantics.

## 19. Decision owner, reviewers, and approval

ADRs must identify **who is accountable for the decision** and who provides domain expertise. “The team agreed” is not clear enough during an incident or when revisiting risk acceptance.

### 19.1. Suggested roles

| Role | Responsibility |
|---|---|
| Decision owner | Ensures ADR completeness, drives proposal, maintains reviews |
| Architecture reviewer | Evaluates architectural fit and dependencies |
| Security reviewer | Evaluates threats, trust boundaries, residual risks |
| AS owner | Confirms issuance, introspection, revocation, and key behavior |
| RS/API owner | Confirms validation, authorization, and failure behavior |
| Platform/SRE | Confirms capacity, availability, monitoring, and DR |
| Privacy/data owner | Confirms data minimization, retention, and access |
| Approver/risk authority | Accepts the decision or risk exception per mandate |
| Implementer | Executes and supplies evidence |

One person may wear multiple hats on small teams, yet roles should be recorded explicitly. The ADR author is not automatically the approver.

### 19.2. Choosing approvers by impact

- Scope/audience policy change: AS owner and RS/resource owner.
- Introspection credential model change: AS security owner and platform identity owner.
- Revocation SLA change: security/business owner, AS/RS/SRE.
- Token storage/key lifecycle change: crypto/key custodian, database/platform, and security.
- Privacy metadata change: data/privacy owner.
- Accepting fail-open/degraded access: designated risk authority, not merely on-call engineers.

### 19.3. Approvals must be scoped

State explicitly that approval applies to:

- Which environments.
- Which clients/resources/tenants.
- Which timeframe.
- Which assumptions.
- Which accepted risks.
- Which conditions expire the approval.

Approval for staging does not automatically grant approval for production. Approval for Orders API does not automatically apply to Payments API.

## 20. Evidence: how do we know the decision is grounded?

A good ADR does not state opinions alone. It links to appropriate evidence:

- RFCs/specifications or security standards.
- Threat models and asset inventories.
- Load tests, latency histograms, QPS forecasts.
- Integration/contract tests.
- Revocation-to-denial measurements.
- Fault injection and chaos tests.
- IAM/secret manager/KMS policy reviews.
- Privacy/data flow assessments.
- Pilot/canary results.
- Sanitized incident/operational evidence.

### 20.1. Evidence must match the claim

| Claim in ADR | Appropriate evidence |
|---|---|
| Cache reduces introspection load | Load test with token reuse distribution |
| Revocation meets 30 seconds | Revoke-to-denial test across all RS regions |
| RS caller only introspects Orders tokens | Negative authorization test using Payments identity |
| No raw tokens logged | Sentinel token scan across logs/traces |
| Key rotation without downtime | Rotation drill with overlap/rollback |
| Fails closed on AS outage | Fault injection, asserting controller does not execute |
| Tenant isolation preserved | Cross-tenant integration tests |

Do not use a dashboard screenshot as sole evidence without the query, time window, environment, and metric definitions.

### 20.2. Record versioned evidence links

If evidence changes over time, record:

- Test suite/build identifier.
- Commit/release version.
- Environment.
- Execution date.
- Sample size/time window.
- Owner.
- Link to an appropriately access-controlled report.

Never embed raw tokens, secrets, or PII in test reports.

### 20.3. Assumptions must have validation owners

Example assumption: “90% of token requests have cache reuse within 20 seconds”. Record:

- Source of assumption: which telemetry.
- Owner: which team confirms.
- Validation deadline.
- Threshold triggering decision review.

If an assumption goes unverified, flag it clearly as an open risk.

## 21. Recording residual risk and risk acceptance

No ADR eliminates all risk. The residual risk section must answer:

- Which risks remain?
- Why are they not addressed within current scope?
- What are impact/likelihood/exposure?
- Which compensating controls are in place?
- Who accepts them?
- Until when are they accepted?
- Which triggers mandate escalation or review?

### 21.1. Residual risk examples

| Residual risk | Compensating control | Owner/trigger |
|---|---|---|
| Revocation delayed up to positive cache TTL | Bounded TTL, invalidation events | Security owner; review if SLA changes |
| AS outage causes opaque cache misses to be rejected | Multi-AZ AS, alerts, runbooks | SRE; review on availability SLO breach |
| Legacy JWTs remain alive until exp | Short TTL, cutoff, and drain | Identity owner; review on compromise |
| Shared KMS control plane is a dependency | Dual control, audits, DR | Platform security; review if key scope changes |

### 21.2. Risk acceptances have expirations

Risk acceptances should not be indefinite. Record an expiration date or condition-based expiry, approver, and remediation plan. If unresolved upon expiry, re-approve per process.

### 21.3. ADRs do not replace risk registers

ADRs explain decisions. Risk registers track risks, owners, due dates, and remediation status. Link the two documents so a residual risk is never forgotten after the ADR is accepted.

## 22. Consequences: record positive, negative, and neutral

Consequences should be grouped so readers evaluate fairly:

### 22.1. Positive consequences

- Can reduce how long tokens are accepted after revocation.
- Sensitive metadata need not reside inside bearer tokens.
- AS can alter authorization state without reissuing JWT claims.
- Can centralize policy and introspection audits.

These benefits materialize only if AS/RS/caches/authorization are implemented properly.

### 22.2. Negative consequences

- RS gains a network dependency.
- AS/token store receives additional QPS.
- Introspection caller credentials require protection and rotation.
- Caching introduces consistency/revocation trade-offs.
- AS outages can cause requests lacking verdicts to be rejected.
- Debugging involves additional protocol/error classes.

### 22.3. Neutral/follow-up consequences

- Need client caches per resource and scope.
- Need dedicated introspection dashboards.
- Need updated runbooks and capacity models.
- Need endpoint, secret, and token store inventories.
- Need contract tests when upgrading AS/RS versions.

Never write vague consequences like “improves security” without specifying which security property changes.

## 23. Sample ADR: using opaque tokens for Orders API

Below is an **illustrative ADR**. Figures, SLOs, service names, and approvals are simulated. When applying, replace with real evidence and authorities.

```markdown
# ADR-0042: Use opaque access tokens for Orders API

- Status: Accepted (illustrative)
- Date: 2026-12-05
- Owner: Identity Architecture
- Approvers: Orders API Owner, Identity Security Owner, SRE
- Scope: orders-web-v2, Orders API, production and staging
- Related: ADR-0043 (Introspection cache), ADR-0044 (Resource audience)
- Review trigger: revocation SLO change, AS topology change, capacity breach

## Context

Orders API currently accepts JWT access tokens and validates them offline.
The business requires a bounded time for a revoked user grant to stop being
accepted. The current offline path may accept an already-issued JWT until
its expiry unless an additional revocation mechanism is added.

## Decision drivers

- Enforce the Orders resource audience.
- Make grant revocation observable by the RS within the approved SLO.
- Avoid exposing authorization metadata in a client-readable token.
- Keep P99 API latency and AS load within service budgets.
- Preserve least-privilege RS-to-AS introspection access.

## Constraints and assumptions

- The AS can provide a highly available RFC 7662 introspection endpoint.
- Orders API has a stable workload identity.
- The initial cohort uses one Orders resource identifier.
- The illustrative revocation target is 30 seconds.
- Capacity assumptions must be verified in a production-like load test.

## Options considered

### A. Keep JWT offline validation
- Low request latency and no per-request AS call.
- Revocation gap remains until exp unless an additional mechanism is added.
- Does not meet the stated revocation requirement by itself.

### B. Opaque token with introspection on every request
- AS can provide a current active verdict for each request.
- Adds network latency and AS/token-store QPS.
- Requires strong AS availability and bounded timeout behavior.

### C. Opaque token with bounded positive cache
- Reduces introspection calls for repeated token use.
- Introduces a bounded stale-positive window.
- Requires cache TTL, invalidation and expiry enforcement.

## Decision

Issue opaque access tokens for the Orders API cohort. Orders API validates
them through the fixed AS introspection endpoint. Positive introspection
verdicts may be cached for at most 15 seconds and never beyond token exp.
The RS validates active state, Orders audience, required scopes and tenant
context before authorizing the operation. Introspection failures without a
trusted cached verdict fail closed.

## Rationale

Option C meets the revocation target while reducing repeated remote calls.
The cache window is shorter than the illustrative 30-second target, leaving
budget for state propagation and request processing. The AS remains the
authority for token state; the RS remains responsible for API authorization.

## Consequences

### Positive
- Token metadata need not be encoded in the bearer value.
- Grant revocation can be reflected through introspection.
- Orders audience and scope are checked at the resource boundary.

### Negative
- AS availability and token-store performance affect cache misses.
- Positive cache can delay observation of revocation.
- RS introspection credentials and cache metadata require protection.

### Follow-up
- Capacity test the AS at expected peak QPS.
- Add revoke-to-denial synthetic test across production regions.
- Add separate metrics for inactive verdicts and introspection failures.

## Security and privacy consequences

- Use a distinct workload credential for Orders API.
- Do not log Authorization headers, raw access tokens or full introspection
  responses.
- Return only metadata needed by Orders API.
- Enforce tenant/object authorization after token authentication.
- Residual risk: an already-cached positive verdict may remain usable until
  TTL expiry or reliable invalidation.

## Operational consequences

- Fixed endpoint and TLS trust are deployed from trusted configuration.
- Timeout/retry budgets and circuit breaker are bounded.
- No fail-open on introspection timeout or malformed response.
- Alert on latency, caller authentication errors, AS 5xx and cache age.
- Runbook covers AS outage, credential rotation and stale cache.

## Implementation and migration

- Start with an internal canary client.
- Verify response parsing and audience/scope mapping.
- Expand by approved client cohort.
- Freeze legacy JWT issuance after client compatibility is confirmed.
- Drain/revoke legacy JWTs before disabling their validator.

## Verification

- Active opaque token with correct audience/scope is accepted.
- Inactive, expired, wrong-audience and wrong-scope tokens are rejected.
- Orders RS identity cannot introspect an unrelated resource.
- AS timeout with cache miss does not create an authenticated principal.
- Revoked token is denied within the approved SLO.
- Raw test token does not appear in logs or traces.

## Review

- Owner: Identity Architecture
- Approvers: Orders API Owner, Identity Security Owner, SRE
- Review on: AS topology change, revocation SLO change or capacity breach
```

### 23.1. Why is this sample ADR useful?

It states a concrete decision scoped to Orders API, lists options, explains the cache TTL from the revocation requirement, and clearly states negative consequences. It also does not equate `active:true` with authorization: the RS still checks audience, scope, tenant, and object-level access.

### 23.2. Parts that must be replaced before real use

- Status/approvers.
- Traffic, P99, cache reuse, and AS capacity measurements.
- Business/security-approved revocation SLO.
- Token audience/scope contract.
- Timeout/retry/circuit breaker values.
- Credential method and secret reference.
- Test/build/evidence links.
- Rollout dates, owners, and rollback conditions.

Never copy simulated Accepted status or fake approvals into production ADRs.

## 24. Sample ADR: storing keyed digests for opaque tokens

Another storage decision could record:

```text
Context:
  AS must look up opaque tokens during introspection.
  Database read exposure should not reveal reusable raw tokens.

Options:
  A. Store raw token encrypted.
  B. Store unkeyed digest.
  C. Store HMAC digest with versioned key.

Decision:
  Store HMAC digest using a dedicated key version.
  Keep raw token only during issuance/response and request processing.

Consequences:
  + A database-only read does not directly reveal raw bearer tokens.
  + Lookup remains deterministic for a given key version.
  - HMAC key availability and rotation become critical dependencies.
  - Dual-read/version migration and recovery tests are required.

Verification:
  - Raw token is not stored in database columns.
  - Wrong key version cannot silently map to another token.
  - Rotation preserves lookup for valid existing tokens.
  - Backup restore does not reactivate revoked grants.
```

This is only an outline. A real ADR needs HMAC algorithm/key handling, digest schema, key version, dual-read duration, performance evidence, and recovery authority. Never record key material in an ADR.

## 25. Writing a decision matrix for opaque-token choices

A summary matrix can help quick reviews:

| Decision area | Questions to record | Evidence |
|---|---|---|
| Token format | Opaque/JWT, bearer/PoP, resource profile? | Threat model, client compatibility |
| Issuance | Client, grant, scope, audience, lifetime? | AS policy tests |
| Introspection | Caller auth, endpoint, response fields? | Contract tests, AS audit |
| Cache | Positive/negative TTL, key, invalidation? | QPS and revocation tests |
| Failure | Timeout, 401/403, 429, 5xx, malformed response? | Fault injection |
| Authorization | Scope, audience, tenant, object rules? | Negative authorization tests |
| Storage | Raw token/digest/encryption/backup? | DB and key review |
| Key lifecycle | Purpose, rotation, retirement, recovery? | Rotation/recovery drill |
| Multi-region | Consistency, failover, RPO/RTO? | Region partition/DR test |
| Operations | SLO, metrics, alerts, runbook? | Dashboard and game day |
| Migration | Cohort, cutoff, drain, rollback? | Canary and acceptance report |

The matrix does not replace ADR content. It helps reviewers quickly check whether related decisions have been recorded.

## 26. ADR storage, discoverability, and access control

ADRs are only useful if people who need them can find them and tell which version is active.

### 26.1. Store near source or in a decision repository

Can be stored:

- In the service repository under `docs/decisions/`.
- In a shared architecture repository.
- In an internal knowledge base with version history.
- In a ticket system if it supports immutable history and search.

Pick one source of truth. If copying ADRs to multiple places, include the canonical link and avoid editing copies.

### 26.2. Discoverability rules

- Consistent IDs/titles.
- Searchable by service, resource, client, decision topic.
- Indexed by status and related ADRs.
- Linked from design docs/runbooks to the active ADR.
- Has owner and review triggers.
- Has changelog/superseded links.

### 26.3. Access control and confidentiality

ADRs can contain topology, issuer aliases, security gaps, and risk acceptances. Classify documents by sensitivity; do not publish internally more broadly than needed. Yet never turn an ADR into a secret vault: never store credentials, raw tokens, or private keys.

### 26.4. ADRs must preserve history

Do not rewrite an Accepted file to alter the choice without history. Use version control or an append-only decision log. Typos can be fixed editorially per repository rules; changing semantics requires a new ADR or audited revision.

## 27. Review triggers and how to revisit decisions

ADRs are not “write once and forget” documents. Every decision needs triggers causing it to be reviewed.

### 27.1. Technical change triggers

- AS changes token store, introspection endpoint, or deployment topology.
- Adding an RS/client/resource or grant type.
- Changing audience/scope/tenant model.
- Changing cache TTL, invalidation mechanism, or cache backend.
- Rotating/revoking HMAC/KMS/mTLS/DPoP/signing keys.
- Changing multi-region replication/failover.
- Upgrading Spring Security or OAuth client/resource server libraries in behavior-affecting ways.
- Changing issuer metadata or token response contracts.

### 27.2. Operational/risk triggers

- Revocation SLO is breached.
- Introspection latency/QPS exceeds capacity budget.
- AS outage impacts exceed availability SLO.
- An incident of token theft, replay, cross-audience, or stale cache occurs.
- Audits find shared credentials or overly broad IAM.
- Privacy reviews alter metadata/retention requirements.
- Risk acceptance nears expiration.
- Threat landscape or regulatory requirements shift.

### 27.3. Periodic reviews

Alongside event triggers, owners can schedule reviews by risk tier:

| Decision criticality | Illustrative review cadence |
|---|---|
| Critical trust/key/revocation decision | Every 6–12 months or upon trigger |
| High-impact API/security decision | Annually |
| Local implementation choice | Upon major change |

Cadence is a suggestion; organizational policy and risk appetite set formal schedules.

### 27.4. Review outcomes

A review may:

- Retain the decision and record new dates/evidence.
- Move the ADR to Revisited during evaluation.
- Create a new ADR to supersede.
- Deprecate when the capability is retired.
- Reject if a proposed change is turned down.

Do not change statuses just to make a dashboard look clean. Record reasons and link the new decision.

## 28. Superseding and managing change

A new ADR replacing an old ADR must explain **what changed that made the old choice no longer suitable**.

### 28.1. Supersession record

```yaml
id: ADR-0058
title: Reduce Orders introspection positive cache TTL
status: Proposed
supersedes:
  - ADR-0043
trigger:
  - revocation-slo-tightened
  - cache-invalidation-latency-increased
effective_scope:
  - orders-api
  - production
migration:
  - deploy-new-cache-policy
  - invalidate-existing-cache-entries
  - verify-revoke-to-denial-slo
```

This is illustrative metadata. Once ADR-0058 is accepted, ADR-0043 moves to Superseded and links to the new ADR. Do not delete old content.

### 28.2. Backward compatibility

When changing token/introspection contracts:

- Old RSs may still be running during rolling deployments.
- AS may need to support response fields during overlap windows.
- Old cache entries may still exist.
- Clients may hold old ATs until `exp`.
- Multi-region rollouts may update asynchronously.

The new ADR must state versioning, overlap, cutoffs, rollback, and mixed-version testing.

### 28.3. Do not alter semantics via editorial updates

Fixing a typo or broken link can be an editorial change. Changing revocation SLAs, audience rules, cache TTLs, allowed clients, token formats, or failure behaviors is a substantive change requiring policy review/approval.

## 29. Linking ADRs to implementation

A decision has operational value only when implementation matches it.

### 29.1. Link to enforcement points

An ADR can reference:

- AS policy/config source.
- RS security configuration.
- Secret manager/KMS reference (alias, never secret value).
- Database schema/migrations.
- Tests and CI reports.
- Dashboards/alerts.
- Runbooks.
- Rollout tickets and change records.

### 29.2. Checking for drift

Example accepted ADR specifies:

```yaml
orders:
  introspection:
    positive-cache-ttl: 15s
    fail-open: false
    audience: https://api.example.test/orders
```

Implementation drift might be:

- Production cache TTL becomes 5 minutes.
- One RS replica uses a different endpoint.
- Audience validator is skipped on one route.
- Retry policy exceeds timeout budget.
- Fail-open is enabled in one environment.

ADR reviews or config compliance checks must catch these discrepancies. Do not assume every config difference is automatically a bug: it could be environment-specific, yet it must be documented and approved.

### 29.3. Traceability

From an ADR it should be possible to trace:

```text
ADR -> implementation PR/change
    -> configuration version
    -> tests/evidence
    -> rollout/canary
    -> dashboard/alerts
    -> runbook
```

Conversely, a major production change should link back to an ADR or create a new ADR if it alters architectural decisions.

## 30. Writing decisions when uncertainty remains

Data is not always sufficient to decide immediately. ADRs should expose uncertainty rather than pretending certainty.

### 30.1. Decision pending evidence

Record:

- Open questions.
- Options under consideration.
- Evidence to collect.
- Owner and deadline.
- Pass/fail criteria.
- Scope of experimentation.
- Risks during the interim.

### 30.2. Time-boxed experiment

Example:

```text
Hypothesis:
  A 10-second positive cache reduces introspection QPS
  without breaching the 30-second revocation objective.

Experiment:
  7-day staging replay with production-like token reuse.

Measure:
  cache hit ratio, AS QPS, p99 latency, revoke-to-denial.

Decision date:
  after evidence review by AS, RS and security owners.

Stop condition:
  any cross-audience acceptance or revocation SLO breach.
```

Experiments must never use production data/credentials arbitrarily. Use test tokens, synthetic loads, and privacy-approved telemetry.

### 30.3. Reversible and irreversible decisions

- **Reversible:** easy to change via config or code, small migration.
- **Costly-to-reverse:** requires client releases, token draining, or data migration.
- **Hard-to-reverse:** changing issuer/subject namespaces, key architecture, persisted token formats.

The harder a decision is to reverse, the more evidence, stakeholder review, and migration/rollback planning it needs before acceptance.

## 31. Anti-patterns in writing ADRs

### 31.1. “We chose X because it is more secure”

Fails to specify security properties, threat models, and evidence. Rewrite: which exposure X reduces, which threats it counters, and which residual risks remain.

### 31.2. Omitting considered options

Readers cannot tell if alternatives existed or why they were rejected. Record at least realistic options and reasons for choosing/rejecting.

### 31.3. Recording only positive consequences

Opaque introspection is not automatically cheap, fast, or always available. Record network dependencies, QPS, cache freshness, and operational burdens.

### 31.4. Recording assumptions as facts

“AS is always available” or “90% token reuse” needs evidence/owners. If unverified, mark explicitly as an assumption.

### 31.5. Omitting scope

An ADR can get misapplied to all clients/resources. State exact scope and exclusions.

### 31.6. Omitting owners/approvers

Unclear who maintains it or accepted the risk. Record accountable owners and authorities.

### 31.7. Proposed ADR treated as production policy

Status and approval gates are unclear. Mark Proposed, sandbox-only scope if needed, and production approval requirements.

### 31.8. Recording approvals without exception expiration

Risks linger indefinitely. Record expiration/review triggers and remediation owners.

### 31.9. Rewriting history instead of superseding

Loses prior rationale and audit trails. Create a new ADR linked to the old ADR.

### 31.10. Storing secrets in ADRs

Documents get widely searched/indexed/copied, increasing exposure. Record only secret aliases/references.

### 31.11. Using an ADR as a runbook

On-call does not know operational steps. ADRs record decisions; runbooks record concrete operational procedures.

### 31.12. Not linking evidence

Choices cannot be verified. Link tests, reports, metric queries, security reviews, and config versions.

### 31.13. Failing to revisit after incidents

Incidents may prove assumptions wrong. Add review triggers and update decision records with a new ADR if semantics change.

## 32. Checklist for reviewing an opaque-token ADR

### Context and scope

1. Problem and current state are clearly described.
2. AS, RS, clients, resources, and environments in scope are defined.
3. Relevant trust boundaries and data flows are shown.
4. Drivers and must-have security constraints are separated from nice-to-haves.
5. Facts, assumptions, and unknowns are distinguished.

### Options and decision

6. Realistic alternatives were considered.
7. Pros/cons of each option are fairly described.
8. Reasons for rejecting options are documented.
9. Final choice and exclusions are explicit.
10. Rationale maps directly to drivers.

### Token security

11. Token format/profile is stated.
12. Issuer, client, resource, and audience are defined.
13. Scope calculation and authorization mapping are clear.
14. Subject/user/workload semantics are clear.
15. Expiration/clock skew are stated.
16. Revocation granularity and latency/SLO are stated.
17. Introspection endpoint/caller authentication are stated.
18. Active state and response metadata validation are clear.
19. Cache key/TTL/invalidation are documented.
20. AS outage/timeout/malformed response behavior is documented.
21. Token store/digest/key/backup design is linked.
22. Tenant/object-level authorization is preserved.
23. Sender-constrained binding is addressed if applicable.

### Consequences and governance

24. Positive, negative, and neutral consequences are all present.
25. Residual risks and compensating controls are stated.
26. Risk acceptance has owner and expiration.
27. Decision owner, reviewers, and approvers are recorded.
28. Scope of approval is unambiguous.
29. Related/superseded ADRs are linked.
30. Review triggers/date are defined.

### Evidence and implementation

31. Key claims have appropriate evidence.
32. Tests cover positive and negative cases.
33. Revocation/failure behaviors are fault-tested.
34. Capacity/latency assumptions are measured.
35. Implementation/config sources are linked.
36. Rollout/cutover/rollback are described.
37. Runbooks/metrics/alerts have owners.
38. No raw tokens, secrets, private keys, or unnecessary PII.
39. ADR status accurately reflects approval state.
40. Someone absent from meetings can understand the decision without asking the author.

## 33. Conclusion

**Recording architecture decisions is how architectural choices become verifiable, maintainable knowledge.** A strong ADR explains the problem, criteria, assumptions, options, decision, consequences, residual risks, owners, approvals, and evidence. It clarifies why a decision was made in a specific context and what conditions require the team to revisit it.

In opaque-token architecture, decisions requiring documentation typically revolve around token profiles, issuance policies, introspection contracts, scopes/audiences, principal mappings, expiration/revocation, caching/resilience, token storage/key lifecycles, multi-tenant isolation, multi-region consistency, and operational ownership. Each decision must state trade-offs explicitly: opaque tokens support revocation via the AS yet create a dependency; caching cuts QPS yet makes verdicts stale; failing closed protects authorization yet affects availability; key separation narrows blast radius yet increases lifecycle management.

ADRs do not replace specifications, threat models, runbooks, risk registers, or implementation tests. They link those artifacts so readers can follow **rationale → choice → consequences → implementation → evidence**. When context changes, create a new ADR to supersede the old decision, preserve history, and update owners/review triggers. This practice allows token security systems to evolve without losing the reasoning behind critical decisions.

## 34. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): OAuth roles, grants, token endpoint, and refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bearer token presentation and security considerations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token revocation endpoint and semantics.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): introspection request/response, active state, and caller authorization.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource-specific access token requests.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth security best practices.
- [Michael Nygard — Documenting Architecture Decisions](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions): ADR format and rationale.
- [ADR GitHub organization — ADR templates and examples](https://adr.github.io/): lightweight architecture decision records and conventions.
- [MADR — Markdown Architectural Decision Records](https://adr.github.io/madr/): structured ADR template and status conventions.
- [OWASP — Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html): assets, threats, trust boundaries, and risk.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle and access control.
- [NIST SP 800-30 Rev. 1 — Guide for Conducting Risk Assessments](https://csrc.nist.gov/pubs/sp/800/30/r1/final): impact, likelihood, and risk assessment.
