# Contract Ownership and Cross-Team Change Coordination

> **Chapter:** Designing APIs at Multi-System Boundaries  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

A training platform provides a certificate issuance API to a Learning Management System (LMS), a learner portal, and a reconciliation partner. The Certificate team proposes renaming `certificateId` to `id`, switching synchronous issuance to an async job, and adding a `REVOKED` status. The Gateway team updates routing and the Identity team adjusts scopes, while the LMS partner still runs an older SDK. After deployment, every team sees its own work as complete, yet learners cannot retrieve certificates.

The core question is not just "Who modified the endpoint?" but:

- **Who bears ultimate accountability for the contract consumers rely on?**
- **Who has authority to decide data semantics and business behavior?**
- **Which teams must be consulted or notified prior to changes?**
- **Who verifies there are no breaking changes, authorizes rollouts, and resolves cross-system incidents?**
- **When providers and consumers ship on different schedules, how do they coordinate migrations?**

An API is a **long-lived communication contract between systems**, not the private property of an OpenAPI file or a gateway route. Designing API boundaries requires a model of **decision authority, operational accountability, compatibility evidence, and change communication**.

This lesson belongs to `INTEGRATION_API_FUNDAMENTALS`: building a foundation for API design as a communication contract covering request–response, exchange data, and HTTP through errors, versioning, security, reliability, performance, compatibility, and integration needs. Content focuses on **ownership and coordination**; examples of security, retries, caching, or events serve to clarify interface responsibilities rather than replace dedicated lessons.

**Convention:** domain names like `example.test`, units, role personas, IDs, timelines, and payloads are hypothetical examples. Do not assume any specific real organization uses this exact model.

After this lesson, you will be able to:

1. Distinguish **API contract owner**, **domain/data owner**, **provider runtime owner**, **consumer owner**, **platform/gateway owner**, and **security/on-call authority**.
2. Propose **one Directly Responsible Individual (DRI)** per contract/version and a RACI matrix for cross-team decisions.
3. Design a **contract inventory** linking endpoints, versions, sources of truth, consumers, owners, SLOs, data/privacy policies, and lifecycles.
4. Establish a process: **RFC/ADR → impact analysis → contract review → tests → rollout → communication → retirement**.
5. Assess request/response compatibility, semantic changes, security, idempotency, asynchrony, errors, and cross-system data.
6. Distinguish the **published contract** from implementations, OpenAPI, SDKs, gateways, and internal database schemas.
7. Organize **consumer-driven testing**, release gates, migrations, and deprecation when providers and consumers upgrade asynchronously.
8. Define ownership for incidents, request IDs/traces, version telemetry, rate limits, and cross-service errors.
9. Write a verifiable decision record/change proposal and Given–When–Then acceptance criteria.

## 1. What Is "Contract Ownership"?

In an integration ecosystem, the **contract owner** is the person/team ultimately accountable for ensuring the published interface keeps its commitments throughout its lifecycle:

- Defining URIs, methods, headers, request/response schemas, HTTP statuses, and error contracts;
- Clarifying data semantics, side effects, completion timing, and access permissions;
- Choosing versioning/compatibility strategies within governance frameworks;
- Maintaining OpenAPI/reference docs, examples, SDK guidance, and changelogs;
- Organizing reviews for consumer-impacting changes, recording decisions, and planning migrations;
- Coordinating operations, SLOs, support, and deprecation/sunset.

**The contract owner does not necessarily write every line of code.** A gateway team may deploy routes, a domain team owns underlying data, and an SDK team maintains client libraries. The contract owner is accountable for **ensuring every piece executes against one agreed contract**, without automatically owning all those teams.

### 1.1. Ownership Differs from "Permission to Edit a File"

Having write access to `openapi.yaml` in a repository does not grant authority to delete a public field unilaterally. Having permission to edit gateway routing does not grant authority to change partners' default API version. Distinguish:
- **Technical edit access**: who can modify code/specs/configs?
- **Decision authority**: who can approve contract changes?
- **Accountability**: who answers if valid consumers break?
- **Consultation**: who must supply domain evidence/review?
- **Operational execution**: who deploys, monitors, and remediates failed changes?

Never lump all five under an ambiguous "owner" label.

## 2. Four Boundaries Can Have Four Different Owners

Consider an API returning certificate details:

```http
GET /v1/certificates/cert_demo_8245 HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "cert-demo-repr-12"
X-Request-Id: req_demo_8245

{
  "certificateId": "cert_demo_8245",
  "status": "ISSUED",
  "issuedAt": "2026-11-27T08:00:00Z"
}
```

A call path might look like:

```mermaid
flowchart LR
    LMS[LMS Partner / Consumer] --> GW[Gateway / Edge]
    GW --> API[Certificate API / Contract Adapter]
    API --> DOMAIN[Certificate Domain Service]
    DOMAIN --> DB[(Certificate System of Record)]
    API --> AUTH[Identity / Authorization Policy]
    API --> OBS[Observability / Support]
```

- **Certificate Domain team** defines the meaning of `ISSUED`, `REVOKED`, issuance timing, revocation policies, and the authoritative data source.
- **Certificate API team** owns the v1/v2 public contracts and mappings to the domain model.
- **Identity team** defines/enforces authentication standards and authorization rules; certificate-level permissions must still be enforced at the data boundary.
- **Platform/Gateway team** owns TLS, routing, header forwarding, shared rate limits, proxy configs, and edge reliability per assigned duties.
- **LMS team** owns client workflows, token handling, 200/202/error handling, SDK upgrades, and integration tests.
- **SRE/on-call** owns runbooks, monitoring, and incident response per operational assignments.

**A business resource can serve multiple systems, yet data meaning should never vary depending on which team reads it.** When differences are required, express them via versioned contracts or distinct representations rather than creating conflicting hidden definitions.

## 3. Separate Data Ownership from API Contract Ownership

| Question | Usually Decided By | Certificate API Example |
| --- | --- | --- |
| When does a certificate hold status ISSUED? | **Domain owner** | After eligibility checks pass and issuance record commits. |
| Can a certificate be revoked? Under what rules? | **Domain/product authority** | Upon a valid revocation decision. |
| How does the endpoint render status in JSON? | **API contract owner**, consulting domain. | `status: ISSUED | REVOKED`, field semantics. |
| When does GET return 200/404/403? | **Contract owner** with security/domain. | Resource presence, permissions, existence-hiding policy. |
| How are quotas metered per client/tenant? | **API product/platform policy owner**. | Monthly call quotas and RPS. |
| Where does the gateway route v1 vs. v2? | **Gateway owner**, per contract decisions. | `/v1/*`, `/v2/*`. |
| Which clients still call v1? | **Registry/operations owner** with consumer owners. | Last-seen timestamps and migration status. |
| Who may read a certificate? | **Security/data policy owner** and resource authorization implementation. | Object/tenant permissions. |
| Who updates the LMS app when responses change? | **Consumer owner**. | Partner SDK and workflows. |

**The data source of truth** (system of record) and **published contract source of truth** (published contract artifact) are distinct. They must stay aligned, yet are neither one file nor one team.

### 3.1. Common Mistake: "The Database Has a New Column, So the API Changes"

Suppose the database renames `issued_time` to `issued_at_utc`. If API v1 promised `issuedAt` in ISO 8601, renaming the DB column **does not authorize** altering the public field or response type. Contract adapters can continue serving the v1 representation despite storage changes. Also evaluate reading newer data during rollbacks.

### 3.2. "Callers Own API Usage" Does Not Mean They Dictate Contracts

The LMS partner might ask to add `learnerEmail`, yet disclosing that PII requires evaluation by domain/data/privacy authorities. Consumers have no right to demand disabling server permission checks to simplify integration. Conversely, providers must never alter fields without accounting for dependent valid consumers.

## 4. Choosing Ownership Boundaries for an API Product

APIs can be divided by:
- **Bounded context/domain**: Certificate, Enrollment, Payment;
- **Public product/capability**: Certificates API for LMS/partners;
- **Consumer audience**: internal, B2B partners, public developers;
- **Version**: v1/v2 supported concurrently;
- **Channel**: REST, events/webhooks, batch exports;
- **Region/tenant policy**: data residency and licensing rights.

A sound recommendation is **one accountable contract owner per published contract surface**, tracking dependencies with related teams. If two APIs expose the same underlying data, align on a single **semantic authority** so `ISSUED` never means two different things.

### 4.1. Do Not Split Ownership Mechanically by URL Prefix

A gateway may route `/certificates/*` to one team, yet an operation like `POST /certificates/{id}/refund` (if it existed) belongs to a different business decision domain. Ownership should follow **capabilities and contracts**, with clear escalation/transfer paths rather than pathname prefixes alone.

### 4.2. Shared Libraries Are Not Shared Accountability

A team maintaining a shared HTTP/error library owns only the **framework and conventions**. The API-publishing team must still verify error codes, side effects, and permissions for its own operations. Never excuse consumer breakage with "the shared library generated that error, not my team."

## 5. RACI Clarifies Work Division Without Replacing Actual Decisions

RACI:
- **R — Responsible:** executes the work directly.
- **A — Accountable:** holds ultimate accountability for the decision/outcome; usually **one A per specific decision**.
- **C — Consulted:** must be consulted prior to decision.
- **I — Informed:** kept informed at the right time.

A **suggested** matrix for the Certificates API:

| Decision / Task | API Owner | Domain Owner | LMS Owner | Gateway/Platform | Security/Privacy | SRE |
| --- | --- | --- | --- | --- | --- | --- |
| Define public schema/HTTP contract | **A/R** | C | C | C | C | I |
| Decide `ISSUED/REVOKED` semantics | R | **A** | C | I | C | I |
| Object/tenant permission rules | R | C | I | C | **A** | I |
| Edge routing/version header config | C | I | I | **A/R** | C | C |
| Consumer SDK and migration in LMS | C | I | **A/R** | I | C | I |
| Compatibility release gate and contract docs | **A/R** | C | C | C | C | C |
| Operate edge infrastructure | C | I | I | **A/R** | C | C |
| Public API rollout, go/no-go | **A** | C | C | R | C | R |
| Service incident remediation | C | C | I | C | C | **A/R** |

This sample table is not a mandatory org chart. For security policies, Security may hold **release-veto power** even though the API owner releases the API; capture veto rights explicitly in governance. During incidents confined to the gateway or one domain, the remediation A can differ from overall release governance.

### 5.1. Signs of a Useless RACI

- Three A's on every decision and nobody decides.
- "Every team is C" with zero review deadlines.
- Approvers get looped in at the end of deployment day.
- Dependent teams have no channel to flag incompatibilities.
- No escalation path when C and A disagree.
- The table goes stale as on-call rotations, repos, or org structures shift.

**Having RACI without review SLAs, evidence, and escalation still leaves coordination broken.**

## 6. Publish DRIs and Approval Checkpoints

A **Directly Responsible Individual (DRI)** is the single point of contact driving an outcome, guiding parties to decisions, clearing blockers, and accurately reporting status. It can be an individual or a well-rotated role/team.

For `Certificate API v1/v2`:
- Contract DRI: owns the API surface, maintains specs and compatibility policies.
- Migration DRI: tracks consumer cohorts, deadlines, SDKs, and communications.
- Runtime/on-call DRI: responds when the API fails or violates contracts.
- Domain policy authority: decides business semantics and data definitions.
- Security/privacy approver: signs off on scopes, PII, and tenant isolation changes.

One person may wear multiple hats in smaller orgs. What matters is **zero gaps in accountability and pre-established escalation paths**.

### 6.1. Personnel Changes Must Not Leave Contracts "Orphaned"

An ownership registry needs:
- Sustainable team/role identifiers, not just individual names;
- Current on-call or escalation paths;
- Active repos, specs, and versions;
- Consumer lists and support windows;
- On-call rotations/runbooks;
- Handoff owners during team reorganizations;
- Periodic ownership audits.

Never leave production endpoints ownerless when staff switch teams.

## 7. Contract Inventory Is the Ecosystem Map

Every contract should have a queryable record, for example:

```yaml
# Hypothetical metadata; contains zero real credentials.
api_contract:
  id: learning-certificates-public
  name: Certificates API
  audience: external-partners
  domain: certificate
  accountable_owner: api-certificate-team
  domain_authority: certificate-domain-team
  security_authority: platform-security
  operational_owner: api-sre
  current_versions:
    - version: v1
      lifecycle: deprecated
      spec_ref: registry/certificates-v1-released
    - version: v2
      lifecycle: supported
      spec_ref: registry/certificates-v2-released
  integration_modes:
    - rest
    - webhook
  business_success_signal: certificate-status-terminal
  compatibility_policy: major-version-for-breaking-changes
  documented_slo: per-contract
  escalation_route: incident-runbook
  consumer_registry: authorized-client-inventory
```

Not every field must live in a YAML file: a service catalog/registry may fit better. What matters is **clear pointers to evidence and accountability**, rather than a pretty spreadsheet nobody updates.

### 7.1. Contract Inventories Must Never Hold Secrets

Client registration IDs, app owners, or tenant scopes may be recorded under access control, yet **never store client secrets, access tokens, private keys, raw Authorization headers, or learner PII** in the catalog. Link to secret vaults with ACLs and audits rather than copying secrets into shared catalogs.

### 7.2. Link Consumer Registries to Actual Operations Used

An API might have 40 registered consumers, with 15 calling issuance and 10 only GETting the catalog. When proposing changes to `POST /certificate-requests`, identify **which consumers use that operation**, not just total registered clients.

## 8. Choosing the Contract's "Source of Truth"

A sustainable process clearly defines:
1. Where **proposed contract changes** live (OpenAPI/AsyncAPI/contract docs).
2. The **released, versioned, hashed artifact** referenced by consumers.
3. How specs stay synchronized with runtime implementations.
4. Pipelines generating SDKs/clients and examples.
5. How contract drift is detected.
6. Who holds review/approval authority.
7. Rules for updating docs/changelogs on release.
8. Where consumers locate exact contracts for their environments and versions.

### 8.1. Both Code-First and Design-First Need Verification Loops

- **Design-first:** update and review specs before writing code, then test runtime conformance.
- **Code-first:** generating specs from code cuts structural drift, yet never automatically explains semantics, compatibility, or consumer impact.

**No tool replaces human accountability for explaining business semantics and preserving backward compatibility.**

### 8.2. Contracts Are More Than OpenAPI

OpenAPI handles paths, methods, parameters, schemas, and security schemes well, yet contracts also encompass:
- Field semantics, units, timezones, invariants;
- Business states and completion milestones;
- Retry/idempotency schedules, consistency, read-after-write;
- Event/webhook ordering and delivery semantics;
- Quotas, rate limits, timeouts/SLOs;
- Deprecation/sunset timelines and support channels.

Where schemas cannot express these clearly, pair them with behavioral docs and tests.

## 9. Baselines Must Be Released Contracts

A governance mistake is diffing a new OpenAPI file against `main` while production serves a different build. Baselines must be **supported contract versions**, pinned by release tag/hash.

A change request should capture:
- `contract: Certificates API v1`;
- `baseline: registry/certificates-v1@release-1.18.0`;
- `candidate: build/feature-cert-async-2`;
- `API version selector: URL /v1`;
- `target environment: sandbox/staging/production`;
- `affected operations: GET certificate; POST certificate request`;
- `consumer cohorts: LMS partner, mobile client, audit export`.

Never alter the baseline to hide breaking diffs. If production runtime drifted from the spec, log and resolve drift before claiming safety.

## 10. Who Can Request Changes, and Who Can Release?

**Any supported consumer** can submit feature requests or incompatibility reports via published channels. Domain authorities, platform/security, or SRE may also request changes for data, infrastructure, or safety reasons.

Decision sequences usually flow:
- **Proposer** describes the need and evidence.
- **Contract DRI** leads impact analysis and consults stakeholders.
- **Domain authority** locks data-source semantics.
- **Security/privacy** locks protection constraints and exercises policy veto power.
- **Consumer representatives** confirm impact and upgrade feasibility.
- **Gateway/SRE** assesses rollout, readiness, and rollback.
- **Release accountable owner** makes the go/no-go decision after mandatory gates pass.

**This does not grant every consumer indefinite veto power.** Governance must define support windows, exception processes, and emergency security patch policies.

## 11. Every API Change Starts with a Problem Statement

Do not open an RFC saying "rename `certificateId` to `id` to look cleaner" without stating the problem:
- What new capability do customers need?
- Where does the current workflow fall short?
- Can it be solved **compatibly within the current version**?
- Are there legal or security mandates?
- Can representations improve while preserving old aliases?
- Which consumers are actually impacted?
- How will success be measured and accepted?

Example of a strong problem statement:

> Partners need to distinguish draft, issued, and revoked certificates so invalid certificates are never displayed. V1's boolean `issued` field cannot express revocation. Propose publishing `status` in v2 while maintaining v1 for the committed support window; verify existing consumer issuance and lookup journeys remain intact.

### 11.1. Never Turn a Storage Change into a Public API Breaking Change

If the goal is solely upgrading a database or splitting a service, there is no default justification for forcing consumers to change requests/responses. Contract adapters keep the public surface steady.

## 12. Change Proposals (RFCs) Must Give Other Teams Enough to Decide

Minimal template:

```yaml
# Sample RFC content; not an approved decision.
change_request:
  id: RFC-CERT-042
  contract: learning-certificates-public
  owner: api-certificate-team
  motivation: support-revoked-status
  baseline: certificates-v1-released
  candidate_contract: certificates-v2-proposal
  affected:
    operations:
      - GET /certificates/{certificateId}
      - POST /certificate-requests
    representations:
      - Certificate
      - CertificateRequestOperation
    security_scopes:
      - certificates:read
      - certificates:issue
  consumers:
    - lms-partner-cohort
    - portal-client-cohort
    - audit-export-cohort
  compatibility:
    request: requires-review
    response: breaking-for-v1
    behavior: async-lifecycle-review
  migration:
    strategy: parallel-v1-v2
    verification: consumer-contract-tests-and-business-reconciliation
  dependencies:
    - certificate-domain
    - gateway-platform
    - identity-security
    - api-sre
  approvals:
    contract_owner: pending
    domain_authority: pending
    security: pending
    operations: pending
  fallback: preserve-v1-routes-and-business-semantics
```

**This is synthetic data**; `pending` values remind readers it **is not approved yet**. Never treat merging an RFC as safe to release while open findings remain.

### 12.1. Questions an RFC Must Answer

- Until when is the current version guaranteed support?
- Do previously valid requests remain valid?
- Do existing responses retain fields, types, nullability, and semantics?
- Are SDKs, integration tests, webhooks, or batch exports impacted?
- Do scopes or tenant permissions change?
- Do `201` ↔ `202`, errors, idempotency, or consistency change?
- Do SLOs, quotas, rate limits, or caching change?
- What is the plan for offline or rarely active clients?
- Are contract tests, canaries, rollbacks, and owner sign-offs ready?

## 13. ADRs Record Decisions, Not Just Debates

An **Architecture Decision Record (ADR)** captures:
- **Context** and considered options;
- **Decision** and authoritative owner;
- **Rationale** and trade-offs;
- **Consequences** for compatibility, operations, and security;
- **Assumptions requiring verification**;
- **Date/version** and status (proposed/accepted/superseded);
- **Migration plan** and review triggers.

RFCs propose and evaluate changes; ADRs record governance-approved design decisions. Organizations may merge both formats, provided **who decided what** stays explicit.

### 13.1. Example ADR

```markdown
# ADR-017 — Major URL Versioning for Certificates API

Status: Accepted for v2 design; rollout separately gated.
Owners: Certificate API Team.
Consulted: LMS, Gateway, Security, SRE.

Decision:
- Keep /v1/certificates/{id} through the committed support window.
- Publish /v2/certificates/{id} for representations including REVOKED status.
- Modify v1 contracts only via proven compatible changes.

Consequences:
- Gateway must serve both route families concurrently.
- API adapters maintain v1/v2 schemas atop one canonical certificate.
- SDK/docs must provide version-specific examples.
- Usage telemetry must segment v1 vs. v2.

Open items:
- Verify REVOKED mapping for v1 clients.
- Test 202 operations and dedup across both versions.
- Security/privacy sign-off prior to rollout.
```

An **accepted** ADR does not make contract tests pass; it locks the design choice for implementation, testing, and release gates to enforce.

## 14. Cross-Team Contract Change Process with Decision Gates

A contract change pipeline separates **proposal, design decision, implementation, verification, and release**.

```mermaid
flowchart TD
    A[Consumer / Domain / Platform proposes change] --> B[Contract DRI intakes and assigns RFC]
    B --> C[Pin baseline and identify impacted consumers]
    C --> D[Assess schema, behavior, auth, ops, data]
    D --> E{Compatible change?}
    E -->|Yes| F[Review OpenAPI / domain / security]
    E -->|Breaking or Unknown| G[Design v2 / adapter / migration]
    G --> F
    F --> H[Accountable ADR / Approval]
    H --> I[Implement + provider & consumer contracts]
    I --> J[Gateway, E2E, security, reliability checks]
    J --> K{Release gates pass?}
    K -->|No| R[Block release, fix/investigate]
    R --> I
    K -->|Yes| L[Canary by consumer cohort]
    L --> M[Monitor KPIs, rollback if thresholds breached]
    M --> N[Announce release and update registry]
    N --> O[Track migration and sunset per policy]
```

Milestones requiring accountable owners:
- **Intake:** Contract DRI confirms scope, priority, and expected outcomes.
- **Impact analysis:** Domain/API/consumer/platform/security assess functional risks.
- **Decision:** Owner explicitly classifies compatible vs. breaking and selects version/migration.
- **Implementation:** Executing teams produce code, OpenAPI, tests, and docs.
- **Release approval:** Zero unresolved blocking findings, release window and contingencies ready.
- **Post-release:** Monitor, reconcile business outcomes, update consumer inventories and retirement schedules.

### 14.1. "Reviewed" Must Leave an Audit Trail

A chat thread saying "looks good to everyone" fails when changes span multiple partners. Record:
- Approved RFC/ADR revision;
- People/teams who reviewed;
- Open questions and resolutions;
- Cited tests/evidence;
- Target release date and support window;
- Owner of the next step.

Small changes do not require endless meetings: additive changes under clear policies can be **pre-approved via rules and automated checks**, while breaking, security, and privacy changes warrant explicit review.

## 15. Two-Way Compatibility Analysis

For existing endpoints, the first question is: **will existing consumers keep working with zero code/config changes?**

- **Request-side:** are previously valid inputs still accepted with identical semantics?
- **Response-side:** can existing clients still parse responses, check statuses, and handle valid values?
- **Behavior-side:** do side effects, business states, defaults, retries, polling, and consistency stay as promised?
- **Security-side:** do permissions and data isolation hold without opening bypasses via older versions?
- **Operational-side:** do quotas, latency/availability promises, or support/error contracts shift enough to break clients?

### 15.1. Quick Assessment Matrix

| Change | Risk | Who Must Participate |
| --- | --- | --- |
| Add independent new endpoint | Usually compatible with old clients. | API owner, domain, security per policy. |
| Add optional response field | Usually safe for tolerant clients; strict parsers may fail. | Provider + SDK/consumer owners. |
| Remove required response field | **Breaking** for dependent consumers. | API owner, affected consumers. |
| Add response enum `REVOKED` | **Potentially breaking** for exhaustive switches. | Domain semantics + consumer tests. |
| Add required request fields | **Breaking** for old requests omitting them. | Provider + consumer owners. |
| Tighten validation / change defaults | Can break subtly beyond schema visibility. | Domain + consumers. |
| Change `201` to `202` | Usually breaking on completion semantics. | API + consumers + job/ops owners. |
| Change `403`/`404` visibility | Can impact security and retry behavior. | Security/privacy + API + consumers. |
| Change `Accept`/`Content-Type` | Content negotiation may fail `406`/`415`. | API + gateway + SDK owners. |
| Change quotas or timeouts | Operational compatibility risk. | API product + SRE/platform + consumers. |
| Change resource IDs or URIs | Links, storage mappings, and configs break. | Domain + API + consumers. |
| Patch tenant isolation flaw | Over-privileged old clients may start getting `403`; must still fix. | Security authority and impacted owners. |

### 15.2. Do Not Treat "Still Valid JSON" as Proof of Compatibility

Suppose v1 returns:

```json
{
  "certificateId": "cert_demo_8245",
  "status": "ISSUED",
  "issuedAt": "2026-11-27T08:00:00Z"
}
```

And v2 returns:

```json
{
  "id": "cert_demo_8245",
  "status": "REVOKED",
  "issuedAt": 1795766400000
}
```

Even though both are valid JSON, changing field names, enums, and timestamp types breaks older SDKs. Changing units from seconds to milliseconds **while keeping integer type** is extra dangerous because clients parse it cleanly yet miscalculate values.

### 15.3. Classifying Findings

Use:
- **Compatible:** evidenced compliance with current commitments.
- **Potentially breaking:** depends on parsers/consumers/behavior; requires testing or agreement.
- **Breaking:** violates a currently supported contract.
- **Unknown:** insufficient evidence—**never auto-classified as compatible**.

Severity and compatibility are distinct concepts: breaking a few consumers is still breaking; blast radius merely informs migration and approval choices.

## 16. Dependency Graphs Help Identify the Right Teams to Consult

One public operation may traverse many systems:

```mermaid
flowchart LR
    LMS[LMS Consumer] --> API[Public Certificate API]
    MOBILE[Mobile Consumer] --> API
    API --> AUTH[Identity & Authorization]
    API --> CERT[Certificate Domain]
    CERT --> ENROLL[Enrollment Data]
    CERT --> SIGN[Signing Provider]
    CERT --> BUS[Outbox / Event Bus]
    BUS --> SEARCH[Search Projection]
    BUS --> WEBHOOK[Webhook Delivery]
    API --> GW[Gateway & Quota]
    API --> SRE[Traces / Alerts / SLO]
```

Changing **certificate status** requires checking:
- GET v1/v2 contracts and SDKs;
- Eventually consistent search lists;
- `certificate.revoked` or `certificate.issued` webhooks;
- Signature verification systems;
- Enrollment source-data correctness;
- Read-after-write timing and reconciliation;
- Per-tenant auth;
- Processing latency, retries, and idempotency.

### 16.1. Dependency Maps Need Both Runtime and Contract Edges

Runtime call graphs might show Certificate API calling only Identity and Database, **missing quarterly batch partners** or offline SDKs. Combine:
- Service catalogs/dependency graphs;
- API client registration inventories;
- Resolved API version usage telemetry;
- Webhook subscriptions and event consumers;
- Docs/SDK user lists;
- Business process owner confirmations.

**Seeing zero traffic for a few days does not mean zero remaining dependencies.**

## 17. Approving Business Changes Differs from Approving Technical Changes

A change like "support REVOKED certificates" spans at least three tiers:
1. **Domain authority:** When is revocation allowed, and is it reversible?
2. **Public contract owner:** What new statuses, errors, or transitions do clients observe?
3. **Consumer owners:** How will UIs/SDKs/reconciliation handle revoked certificates?

Similarly, adopting a queue to boost throughput does not authorize swapping `201 Created` for `202 Accepted` within the same contract. **Business completion timing is part of the contract**, even when implemented by another team.

### 17.1. Who Decides When Teams Disagree?

Example:
- Domain wants certificates marked `REVOKED` immediately.
- LMS wants to keep boolean `issued=true` unchanged.
- Security insists revoked certificates must never display as still valid.
- The API owner must choose a safe contract.

A well-grounded decision might be:
- Keep v1 within safe semantic bounds, or return documented error/behavior for unrepresentable states;
- Introduce v2 with an explicit enum;
- Publish SDK/migration guidance;
- Never force `REVOKED` into `issued=true` if that displays invalid certificates as valid.

When safety or legal obligations conflict with backward compatibility, **do not prolong unsafe behavior**. Trigger an expedited change process with support plans for legitimate users.

## 18. OpenAPI Describes the Surface, but Who Approves Semantics?

An abbreviated OpenAPI 3.1 spec for v2:

```yaml
openapi: 3.1.0
info:
  title: Learning Certificates API
  version: 2.0.0
servers:
  - url: https://sandbox.api.example.test
paths:
  /v2/certificates/{certificateId}:
    get:
      operationId: getCertificateV2
      summary: Read certificate under v2 contract
      security:
        - OAuth2:
            - certificates:read
      parameters:
        - name: certificateId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Certificate representation v2
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/CertificateV2"
        "401":
          description: Missing valid authentication
        "403":
          description: Insufficient permissions
        "404":
          description: Resource not found or not disclosed
components:
  securitySchemes:
    OAuth2:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://sandbox.auth.example.test/oauth2/token
          scopes:
            certificates:read: Read certificates within granted scope
  schemas:
    CertificateV2:
      type: object
      required:
        - id
        - status
      properties:
        id:
          type: string
        status:
          type: string
          enum:
            - DRAFT
            - ISSUED
            - REVOKED
        issuedAt:
          type:
            - string
            - "null"
          format: date-time
        revocationReason:
          type:
            - string
            - "null"
          description: Must follow data and authorization policies when returned.
```

This is an **illustrative spec**, incomplete for production. Further decisions needed:
- May partners view `revocationReason`? It could contain PII/internal notes.
- When is `issuedAt` null?
- Can `REVOKED` certificates be queried with old permissions?
- Does GET guarantee read-after-write or eventual consistency?
- Do 403/404 statuses leak certificate existence?
- What are the error codes, request IDs, caching/ETag rules, and SLOs?

**OpenAPI constrains schemas without deciding domain or security policies.** Reviews require owners of semantics and privacy.

### 18.1. `info.version` Does Not Create API Versioning by Itself

`info.version: 2.0.0` is the document version; major API version selection may live in the URL `/v2`, headers, or media types per published strategy. The API owner ensures SDKs, gateways, and docs **describe version selection consistently**.

## 19. Contract Tests: Who Writes, Who Runs, and Who Fixes Failures?

A cross-team testing program divides ownership:

| Test Type | Primary Owner | Evidence |
| --- | --- | --- |
| **OpenAPI validation/linting** | API owner/tooling platform | Spec is structurally valid and meets conventions. |
| **Static compatibility diff** | API owner / CI platform | Differences relative to deployed baseline. |
| **Provider contract tests** | API provider | Runtime matches schemas/statuses/headers/behavior. |
| **Consumer-driven contracts (CDC)** | Consumer publishes expectations; provider verifies | Registered interactions remain satisfied. |
| **SDK compatibility tests** | SDK/consumer owners | Older clients parse/call accurately. |
| **Security/tenant isolation** | API + security, runtime owners | Zero bypasses or PII leaks. |
| **Gateway/E2E integration** | API, platform, SRE, consumers | Routing/auth/caching/queues work together. |
| **Canary telemetry** | SRE + API owner + client owners | No spikes in errors or broken business outcomes. |

### 19.1. Provider Tests Do Not Replace Consumer Tests

A provider might validate against schema v2 and pass, while an older v1 SDK expects `certificateId` or switches strictly on DRAFT/ISSUED. Consumer CDCs catch **real assumptions relied upon in practice**.

### 19.2. CDC Does Not Represent Every Consumer

Partners who don't publish contracts, offline clients, or quarterly batches may lack CDC coverage. The Contract DRI should log **coverage gaps** and combine version telemetry, SDK inventories, and owner outreach. "CDC passed" is bounded evidence for declared tests, **not proof that every live client is safe**.

### 19.3. A Consumer Expectation

```gherkin
Feature: LMS reads certificate under v1
  Scenario: Issued certificate preserves published fields
    Given an ISSUED certificate belongs to an authorized tenant
    And LMS uses contract /v1
    When LMS GETs /v1/certificates/{certificateId}
    Then server returns 200
    And body.certificateId is a non-empty string
    And body.status is ISSUED
    And body.issuedAt is an ISO 8601 string
```

When the Certificate team tries removing `certificateId` from v1, this test flags the conflict. The API owner decides whether to **preserve v1 fields, shift to v2, or schedule an approved migration**—never silently breaking consumer parsers.

## 20. CI Release Gates Are Technical Coordination Contracts

A pipeline should evaluate independent gates:

```mermaid
flowchart LR
    CODE[Candidate Change] --> SPEC[Validate OpenAPI + Diff]
    SPEC --> PROVIDER[Provider Contract Tests]
    PROVIDER --> CDC[Consumer Contracts / SDK]
    CDC --> E2E[E2E Gateway & Auth & Data]
    E2E --> OPS[SLO, Retry, Async, Security Tests]
    OPS --> GATE{Go / No-Go}
    GATE -->|PASS| CANARY[Canary and monitoring]
    GATE -->|FAIL / UNKNOWN| BLOCK[Block, review, fix]
```

If provider tests PASS yet consumer tests FAIL, **do not declare "contract compatibility PASS."** If cache tests catch a cross-tenant data leak, never waive it simply because the schema diff shows no breaking field.

### 20.1. Illustrative Policy Pseudocode

```yaml
# Conceptual gate model, NOT a configured production pipeline.
contract_release_gate:
  baseline: pinned-published-contract
  candidate: pull-request-build
  required:
    - openapi_validation
    - backward_compatibility_review
    - provider_contract_tests
    - supported_consumer_contract_tests
    - security_and_tenant_isolation_tests
    - operational_semantics_tests
  blockers:
    - unapproved_breaking_change
    - unresolved_unknown_compatibility
    - security_or_privacy_regression
    - critical_consumer_failure
    - missing_release_or_rollback_owner
  waiver:
    requires_owner_and_expiry: true
    scope_to_operation_and_change: true
    cannot_waive_data_exposure: true
```

This is solely a governance model. Real CI requires configuring tools, permissions, test environments, secret handling, and org-specific approvals.

### 20.2. Evidence Must Be Reproducible

A release review stores at minimum:
- Baseline/candidate IDs and hashes;
- Diff tool/rule versions;
- Provider/consumer test results;
- Affected client versions and environments;
- Business scenarios/fixtures;
- Security test outcomes;
- Open findings and approved exceptions;
- Go/no-go decision owner;
- Rollback/contingency plans and monitoring windows.

Never conflate "green linter" with "consumers are safe" without verifying actual contracts in use.

## 21. Providers and Consumers Rarely Deploy Simultaneously

Providers often deploy daily. Mobile apps take weeks for user upgrades, B2B partners observe change freezes, and batch jobs run quarterly. Public APIs therefore need a **version-skew tolerance strategy**.

```mermaid
sequenceDiagram
    autonumber
    participant P as Provider API
    participant C as Consumer LMS
    participant G as Governance / Registry
    P->>G: Publish v2 proposal, change impact, timeline
    G-->>C: Notify + migration guide + sandbox
    C->>P: Run contract tests on v2 sandbox
    P-->>C: Evidence + issue fixes
    C->>G: Confirm readiness / blockers
    P->>P: Launch v2 alongside v1
    C->>P: Canary workflows on v2
    C->>G: Business completion verified
    G-->>P: Update cohort migration status
    P->>P: Evaluate v1 sunset per policy
```

### 21.1. Never Force Same-Day Client Upgrades Unless Unavoidable

A sound strategy:
- **Provider supports v1 + v2 concurrently** throughout the policy window;
- Consumers opt into v2 and test proactively;
- API owner tracks usage by resolved version and business completion;
- Governed exceptions cover lagging clients;
- Only after conditions pass and approvals clear is v1 sunset.

This fits multi-consumer ecosystems, though **no API must maintain v1 forever**. Security urgency, maintenance cost, and support contracts determine realistic timelines.

## 22. Expand–Migrate–Contract for Data and APIs

To survive staggered deployments safely:

1. **Expand storage/runtime:** support reading/writing new shapes while still understanding old states.
2. **Build compatibility adapters:** preserve v1 representations alongside new v2 representations.
3. **Backfill/migrate data:** migrate historical records idempotently with audits.
4. **Release v2:** migrate opted-in, tested consumers first.
5. **Monitor:** error rates, p95/p99, business success, failed operations, data accuracy.
6. **Retire v1:** once deprecation/sunset evidence suffices, remove allowed compatibility shims.

### 22.1. Code Rollback Does Not Roll Back Side Effects

If v2 already issued certificates, emitted webhooks, or recorded `REVOKED` states, reverting binaries does not undo those transactions. Maintain **forward/backward-compatible storage**, outboxes, and reconciliation; never duplicate business actions simply because v1 was redeployed.

### 22.2. Shared Databases Should Never Be Implicit Contracts

When the LMS queries Certificate tables directly, every schema migration breaks clients outside API review. Prefer **published API/event contracts** over coupling directly to internal tables, unless your organization actively governs a versioned, tested data contract.

## 23. Shifting from Synchronous to Asynchronous Needs a Journey Owner

Switching from:

```http
POST /v1/certificates HTTP/1.1
Content-Type: application/json

{"completionAttemptId":"cmp_demo_8245"}
```

```http
HTTP/1.1 201 Created
Location: /v1/certificates/cert_demo_8245
```

to:

```http
POST /v2/certificate-requests HTTP/1.1
Content-Type: application/json
Idempotency-Key: request-demo-8245

{"completionAttemptId":"cmp_demo_8245"}
```

```http
HTTP/1.1 202 Accepted
Location: /v2/certificate-requests/op_demo_8245
Content-Type: application/json

{
  "operationId": "op_demo_8245",
  "processingStatus": "PENDING"
}
```

alters the **completion milestone** and requires clients to track operations. Who owns what?
- **API contract owner:** `202` status, payload, status endpoint, and error semantics.
- **Certificate domain owner:** definitions of issued/failed/revoked and business transitions.
- **Queue/worker owner:** durable admission, processing, retries/dead-letter, and recovery.
- **Consumer owner:** polling/webhooks, deadlines, terminal statuses, UX, and reconciliation.
- **SRE:** admission-to-completion SLOs, backlog/oldest age, alerts, and incident runbooks.

**`202` only says the request was accepted**, not that the certificate was issued. If promising durable admission, persist durably before sending `202` per contract. Document retention/status windows, failure modes, and operation resource permissions clearly.

### 23.1. Idempotency Is a Cross-System Responsibility

When requests time out and clients retry:
- Clients reuse keys for the **same intent** within TTL/scope.
- APIs/gateways/workers prevent two side effects for one intent.
- Domain owners define business uniqueness and unit boundaries.
- Data stores enforce constraints or ledgers/reconciliation.
- Quota owners decide how retries count against usage limits.

Never assume two different version URLs represent **two certificates**. Enforce canonical identity and published idempotency policies.

## 24. Events and Webhooks Also Have Contract Owners

Systems may use REST to initiate, events to broadcast, and webhooks to notify.

```mermaid
flowchart LR
    API[Certificate API] --> DOMAIN[Certificate Domain]
    DOMAIN --> OUTBOX[Transactional Outbox]
    OUTBOX --> BUS[Event Bus]
    BUS --> PROJECTION[Search Projection]
    BUS --> DELIVERY[Webhook Delivery]
    DELIVERY --> LMS[LMS Webhook Receiver]
```

**Independent contracts:**
- REST `POST` and `GET`.
- Event `certificate.issued.v1` with event ID, timestamp, and schema.
- Webhook callback requests plus signature/retry rules.
- Projection/search queries with consistency expectations.

### 24.1. Webhook Responsibility Table

| Aspect | Primary Owner | Evidence |
| --- | --- | --- |
| `certificate.issued` event semantics | Domain authority + event contract owner | Consistent triggers and meanings. |
| Payload schema, version, ID | Event/API owner | Schema registry/contract tests. |
| Signing key lifecycle and verification guidance | Security + webhook provider | Signing/rotation tests. |
| Delivery policy, retries, dead-letter | Webhook delivery owner/SRE | Delivery logs, retry policies. |
| Receiver ACK, dedup, async handling | Consumer webhook owner | Event ID dedup tests. |
| Tenant isolation and privacy | Security/data authority + provider | Cross-tenant negative tests. |
| Replay/recovery/reconciliation | Provider + consumer owners per contract | Backfill/replay runbooks. |

**Never alter event fields or delivery semantics just because REST OpenAPI still passes.** Webhook consumers can break without making a single GET call.

### 24.2. Never Assume Exactly-Once Delivery

Many delivery pipelines redeliver messages; consumers must deduplicate by event ID and process idempotently. Contracts must state real delivery guarantees (at-most-once, at-least-once, ordering if any) and both sides' duties.

## 25. Security/Privacy Reviews Cannot Be a Final Checkbox

The following changes require cross-team review:
- New API returning `learnerEmail` or `revocationReason` containing PII;
- Broadening the `certificates:read` scope;
- Gateway trusting a caller-supplied tenant header;
- V1 adapter skipping object-level authorization;
- Shared cache missing tenant or identity partitioning;
- Webhooks sending sensitive data without verifying receivers;
- Logs writing raw Authorization headers/tokens/payloads;
- Arbitrary callback URLs enabling SSRF;
- Clients asking to disable TLS certificate validation to bypass connection errors.

### 25.1. Review Principles

1. **What data is returned and to whom?** Domain/data/privacy authorities define classification and access rules.
2. **Where is identity verified?** Check token issuer, audience, scopes, and client registration per policy.
3. **Where is object-level authorization enforced?** Not just gateway routes; resource servers verify tenant/resource access.
4. **Can caches/logs leak?** Enforce proper keys/ACLs/retention/redaction.
5. **Do older versions retain flaws?** V1 must also satisfy mandatory protections.
6. **What if credentials leak?** Rotation/revocation/audits and incident response plans.

**Supporting backward compatibility never justifies keeping a severe vulnerability open.** Emergency breaking changes with notices and mitigations may be necessary, with clear authority and rationale recorded.

## 26. Change Notices Must Target the Right Consumers at the Right Time

An effective announcement covers:
- **What:** which endpoints/fields/behaviors change?
- **Why:** business, security, or reliability drivers?
- **Who:** which client/SDK/tenant cohorts are affected?
- **When:** sandbox, rollout, deprecation, and sunset dates.
- **How:** code migration steps, OpenAPI diffs, SDK versions, sample requests.
- **Proof:** contract tests and success verification checklists.
- **Support:** owners, contacts, request IDs/error codes, runbooks.
- **Rollback/exceptions:** how lagging partners are handled.

### 26.1. Avoid Vague Notices

Insufficient:

> "API upgrading to v2, please update soon."

Better:

> "For `GET /v2/certificates/{id}`, `certificateId` is replaced by `id` and `status` adds `REVOKED`. `POST /v2/certificate-requests` returns `202` with an operation ID instead of v1's synchronous issuance. V1 remains supported through the published window. Update your SDK, run sandbox contract tests, and verify at least one end-to-end flow from operation creation through terminal success."

Never cite arbitrary dates as firm commitments. Dates need API owner approval factoring in monthly/quarterly batches, offline clients, and support agreements.

### 26.2. Deprecation/Sunset Headers Alone Are Not Enough

Monthly batch clients miss HTTP headers for weeks; offline mobile apps make no requests at all. Combine **consumer registries and owner outreach**, changelogs, developer portals, SDK warnings, and usage dashboards. Lifecycle headers must follow standard syntax and never replace support contracts.

## 27. Deprecation and Sunset Are Coordinated Projects, Not Deleting a Route

**Deprecation** signals a contract/version is no longer recommended and enters a retirement timeline. **Sunset** is when that version ceases to be served per published policy. Neither means "delete immediately after shipping v2."

A solid plan:
1. Publish v2 and runnable migration guides against permitted sandboxes.
2. Inventory registered consumers, SDKs, operations, and business workflows on v1.
3. Track **resolved API versions** alongside business success, not just requested versions.
4. Map consumer owners, expected activity cadences, and criticality.
5. Notify via appropriate channels and collect migration confirmations where needed.
6. Run in parallel, support tests/canaries, and fix discovered incompatibilities.
7. Assess exceptions: offline clients, monthly/quarterly batches, DR setups, special support contracts.
8. Make evidence-based go/no-go decisions; prepare rollback/contingency plans.
9. Monitor sunset execution and watch for attempts hitting retired versions afterward.
10. Revoke credentials/permissions and clean up old adapters per policy once no supported dependencies remain.

### 27.1. "Zero Traffic" Does Not Prove Zero Consumers

A month-end batch disappears from seven-day dashboards. A DR client sits quiet for months. An older mobile app stays offline. Therefore:
- **Usage telemetry** shows who called within a window;
- **Contract/registration inventories** show who could still call;
- **Business owners** confirm whether ongoing support obligations exist;
- **Migration verification** confirms consumers completed critical workflows on v2.

Never confuse "unknown" with "retired" just because RPS hit zero.

### 27.2. Who Signs Off on Sunset?

An approval model:
- **API product/contract owner** holds decision accountability per policy;
- **Migration DRI** proves consumer cohorts transitioned;
- **Domain owner** confirms zero lost business logic/data;
- **Security/privacy authority** verifies current policies;
- **SRE/platform** verifies runbooks and observability;
- **Consumer owners** confirm readiness or hold approved exceptions.

Nobody holds infinite veto power; clearly define **support timelines, exceptions, escalations, and acceptable risk**.

## 28. SLOs and Quotas: Who Owns Commitments at the Integration Boundary?

Consumers care about **end-to-end outcomes**; service teams often measure only their slice. For example, an issuance POST traverses:
- Gateway 20 ms;
- API 60 ms;
- Queue admission 30 ms;
- Worker issuance 20 seconds;
- Webhook delivery 2 seconds.

A dashboard showing **HTTP 202 latency 110 ms** does not prove certificates are issued fast.

### 28.1. SLO/SLI Map by Commitment

| Commitment | Metrics to Measure | Operational/Approval Owner |
| --- | --- | --- |
| Valid GET requests answered | Eligible success rate, p95/p99 latency. | API + SRE per contract. |
| POST accepts jobs durably | Admission success/latency, queryable accepted operations. | API + queue owner. |
| Accepted to terminal success/failure | End-to-end completion latency and terminal outcomes. | Domain/worker + API contract owner. |
| Webhook delivery | Delivery attempts/acks, retry age, dead-letters. | Webhook platform + consumer receiver. |
| Search data freshness | Commit-to-visible lag and projection backlog. | Search/projection owner + API owner. |
| API quotas/rate limits | Allowed/denied/used/remaining/reset counts. | API product + platform quota owner. |
| Multi-service availability | End-to-end user-journey goodput per use case. | Cross-system service owner/incident commander. |

SLOs are measurable commitments tied to **eligibility definitions and time windows**, not an isolated "99.9%" number on a chart. Teams must align on **start/stop boundaries** and separate `202` from business success.

### 28.2. Who Decides Quota Changes?

- API product owner weighs integration rights and capabilities.
- Platform SRE safeguards shared capacity and fairness.
- Consumer owners share expected workloads and batch spikes.
- Security watches abuse controls.
- Release owner approves policy shifts impacting contracts.

Cutting rate limits from 100 RPS down to 10 RPS can be an **operational breaking change** even when schemas don't change. Run impact analysis, notify early, and prepare client throttling.

## 29. Tracing Cross-System Incidents via IDs and Ownership Maps

Requests traverse multiple hops:

```mermaid
sequenceDiagram
    autonumber
    participant C as LMS
    participant G as Gateway
    participant A as Certificate API
    participant S as Domain Service
    participant Q as Queue / Worker
    C->>G: POST + trace context + idempotency key
    G->>A: route, auth, quota decision
    A->>S: check permissions / execute business rules
    S->>Q: persist operation + outbox per contract
    Q-->>S: durable admission confirmation
    S-->>A: operationId
    A-->>C: 202 + operationId + requestId
    Note over Q,C: Worker may complete seconds/minutes later
```

To troubleshoot:
- **Request ID** ties to one HTTP attempt; may change across retries.
- **Trace ID/span ID** connects execution within one trace context; async continuations may need trace links or explicit mappings.
- **Operation ID** ties to one long-running task across multiple HTTP attempts.
- **Idempotency key** ties to one business intent within scope/TTL.
- **Business resource ID** identifies the issued certificate, never a credential.
- **Event ID** identifies an event delivery/deduplication unit.
- **Verified client/integration ID** identifies owner and tenant.

Never overload one ID for everything; never treat knowing an `operationId` as permission to view a job.

### 29.1. Which Logs Serve Which Incidents?

| Incident Type | Data to Inspect | Starting Team |
| --- | --- | --- |
| 401 wrong token audience | Auth result, safe issuer/audience metadata, request ID. | Identity/API owner. |
| 403 object access | Resource policy decision, verified tenant/role. | API/domain/security. |
| 429 quota | Quota policy, window, allowed/rejected, reset. | Gateway/quota owner. |
| 502/504 gateway | Route, upstream health, request trace. | Platform/SRE + API service. |
| 202 yet missing job | Durable admission, queue/job ledger, operation ID. | API/worker/SRE. |
| Fresh GET misses data | Primary commit, replica/index lag, cache keys. | Domain/search/API. |
| Missing webhook | Event ID, delivery attempts, retry backlog. | Webhook platform + receiver owner. |
| V1 response schema mismatch | Resolved version, adapter, OpenAPI diff, SDK tests. | Contract owner. |

Publish a **consumer-facing support contact** that routes tickets to the right internal team. Never force partners to memorize internal service charts to get help.

## 30. Cross-Team Incidents: Clear Command and Handoffs

When multi-service APIs break, teams must never independently conclude "my service returned 200 so it's not my problem." An incident process includes:
1. **Incident commander** coordinating status, severity, and decisions.
2. **Technical leads** across gateway, API, domain, identity, queue/search/webhooks.
3. **Communications owner** updating consumers from one source of truth.
4. **Security lead** when data exposure or credential incidents arise.
5. **Business owner** gauging certificate/reconciliation impact and affected cohorts.
6. **Scribe/timeline** logging releases, flags, configs, symptoms, mitigations, and recovery.
7. **Resolution criteria** requiring end-to-end business recovery, not just "green" infrastructure.
8. **Post-incident review** with owned, time-bound action items.

### 30.1. Incident Assignment Practice

Suppose LMS reports "POST returned 202 yet no certificate appeared":
- Gateway owner checks request routing/auth/quotas and responses;
- API owner checks operation persistence/Location/status endpoint;
- Worker/domain owner checks queue admission, backlogs, terminal statuses, side effects;
- Search owner checks projection visibility if the job already `SUCCEEDED`;
- Consumer owner checks polling/webhooks and deadlines;
- Incident commander synthesizes evidence without bouncing tickets around.

If issuance succeeded yet the search index lags, **do not resend POST with a new key** creating a duplicate certificate. Reconcile and communicate eventual consistency.

### 30.2. Postmortems Must Fix Coordination Failures

Ask beyond "who wrote the bug?":
- Did contract review omit the consumer owner?
- Did provider tests skip `202 → terminal`?
- Did gateway retries alter headers?
- Did queue admission lack an owner?
- Were release gates bypassed as "just an internal refactor"?
- Did docs omit expected consistency?
- Did incident support lack request/operation IDs?
- Did SLOs ignore end-to-end outcomes?

Produce **concrete fixes with owners**, not individual blame.

## 31. Cross-System Data Contracts and Preventing Internal Model Leakage

A domain system may store multiple tables or events:
- `certificate_record`;
- `certificate_status_history`;
- `completion_attempt`;
- `revocation_event`.

The Public API must never expose database schemas as stable contracts. When storage changes:
- Domain owner preserves business states and migrates data.
- API owner keeps canonical response semantics per version.
- Data platform can own separate projections/reporting.
- Consumer owners avoid binding straight to internal tables.

### 31.1. One Canonical ID Across API Versions

```text
Business resource:
  certificate = cert_demo_8245

Contract v1:
  /v1/certificates/cert_demo_8245
  { "certificateId": "cert_demo_8245" }

Contract v2:
  /v2/certificates/cert_demo_8245
  { "id": "cert_demo_8245" }
```

Both URIs refer to the **same logical certificate** without creating duplicate records. If migrating IDs to new UUIDs, define mapping/redirect/link policies and assess consumers using IDs as reconciliation keys.

### 31.2. Never Force One Internal Canonical Model on Every Consumer

A single schema "shared across every service" can force Certificate and LMS to upgrade whenever Enrollment shifts. Often it is cleaner when:
- Domains own canonical state inside their bounded contexts;
- API adapters/anti-corruption layers convert representations;
- Event schemas and public APIs version separately;
- Only genuinely shared concepts and semantics are shared.

The goal is controlled **deployment autonomy**, not forbidding shared schemas dogmatically.

## 32. Coordinating with Unmanaged Third-Party Services

A public API may depend on a signing provider, cloud storage, or email service. External vendors do not take orders from your API owner, requiring:
- Vendor contracts and SLAs;
- Rate/quota limits and error mappings;
- Circuit breakers, retries, and timeout budgets;
- Monitoring vendor API/version changes;
- Published fallbacks or degraded modes;
- Data privacy/retention and legal compliance;
- Vendor incident escalation paths;
- Clear distinction between vendor outages and client errors.

**Never pass raw vendor HTTP 5xx codes or internal error payloads straight out through the Public API** if doing so leaks info or couples consumers to unstable vendor schemas.

### 32.1. Vendor Behavior Changes Do Not Absolve Provider Accountability

If a contract promises `POST /certificate-requests` with defined status and retry semantics, a signing vendor changing its API does not authorize Certificate API to break clients. The API owner evaluates adapters, circuit breakers, queue recovery, and outreach—updating contracts through governance if needed rather than blaming "a third-party failure."

## 33. Cross-Boundary Change Test Matrix

| Scenario | Provider API | Domain/Storage | Gateway/Identity | Consumer/SDK | Ops/Evidence |
| --- | --- | --- | --- | --- | --- |
| GET v1 issued | v1 schema/status | Valid ISSUED state | Accurate auth/routing | Parses v1 cleanly | Request ID/traces. |
| GET v2 revoked | v2 enum/fields | Revocation semantics | Tenant permission | Appropriate fallback/UI | Business logs redacted. |
| POST v2 async | 202 + operation URL | Durable admission | Idempotency header forwarded | Polls/webhooks to terminal | Accepted vs. completed metrics. |
| Retry POST timeout | Same-intent behavior | Unique business side effects | Timeout/routing | Reuses key within TTL | Operation ledger. |
| Wrong tenant | 403/404 policy | Blocks unauthorized reads | Validated identity | Cannot enumerate IDs | Security negative tests. |
| Cache across versions | Accurate `Vary`/path rules | Old vs. new representation | Partitioned cache keys | Correct parser | Zero cross-version/tenant leaks. |
| Token expiry | 401 challenge | Zero side effects | Issuer/audience checks | Proper token refresh flow | Error metrics. |
| Rate-limit burst | 429 + guidance | No partial bad commits | Policy throttling | Backoff/jitter | Quota audits. |
| Worker restarts after 202 | Operation stays queryable | Durable job state | Route/read auth | Avoids infinite retries | Recovery test. |
| Search index lag | Freshness contract | Data committed | Cache consistency | Doesn't treat temp 404 as post fail | Commit-to-visible SLI. |
| Duplicate webhook | Event ID/signature contract | One certificate intent | HTTPS/signing policy | Dedup/ACK | Delivery attempts vs. events. |
| Rollback v2 | V1 still works | Old code reads new data | Gateway rollback | Version pinning | Zero data loss or duplicate effects. |

**A row passes only when the end-to-end journey across boundaries satisfies expected outcomes**, not when each team runs isolated unit tests and assumes E2E passes.

## 34. What Risks Arise When Decisions Lack Clear Ownership?

| Symptom | Consequence | Mitigation |
| --- | --- | --- |
| "Gateway API" with no product owner | Nobody maintains semantics or migrations. | Assign a public contract DRI. |
| Domain mutates JSON alongside DB columns | Unexpected breaking fields/types. | Contract adapters and baseline tests. |
| Consumers never consulted | Older SDKs fail on deploy. | Consumer registry + CDC + review windows. |
| API team adds PII fields unilaterally | Data exposure. | Security/privacy sign-off before release. |
| Queue team alters 202 semantics | Accepted jobs vanish. | End-to-end durability contract. |
| Platform lowers quotas unannounced | Batches fail with 429. | Quota governance and advance notices. |
| Uncoordinated v1/v2 owners | Divergent auth/error behaviors. | Unified API product owner and version lifecycle. |
| No on-call for jobs/webhooks | Tickets bounce endlessly. | Ownership map + incident commander. |
| RFC approved yet no rollout gate | Deploys still break consumers. | CI gates + canaries + business metrics. |
| No owner for quarterly batches | Premature sunsets. | Expected-cadence inventory and outreach. |
| Changelog says only "bug fixes" | Consumers miss semantic shifts. | Change classification and migration notes. |
| "Each team tests its own slice" | Failures slip between boundaries. | Shared E2E journeys with clear owners. |

## 35. Case Study: Three Teams Modifying the Certificate API Together

**Hypothetical context:** A training platform has Certificate Domain, Public API, Identity/Security, Gateway, and SRE teams. Consumers include a monthly partner batch LMS, an internal portal, and deployed mobile apps. Currently published v1:

```http
GET /v1/certificates/cert_demo_8245 HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "certificateId": "cert_demo_8245",
  "issued": true,
  "issuedTime": "27/11/2026 15:00"
}
```

**Three simultaneous proposals:**
1. **Domain Team:** add `DRAFT`, `ISSUED`, `REVOKED` statuses and move timestamps to ISO 8601 with offsets.
2. **Platform Team:** introduce a worker queue because issuance is slow and overloads servers, intending to switch synchronous `POST` to `202 Accepted`.
3. **Security Team:** tighten tenant isolation and protect sensitive `revocationReason` fields.

If each team executes independently, failures emerge:
- New domain DTO accidentally flips v1's `issued` to `status`.
- API returns 202 while v1 clients still assume issuance finished.
- Queue ACKs jobs before durable persistence, losing operations on worker restart.
- Mobile crashes on `REVOKED` or displays revoked certificates as valid.
- Unconsulted monthly LMS batch fails at month-end.
- V1 adapter misses the tenant check patched into v2.
- Gateway shares caches across tenants or versions.
- Every team reports "deploy green" while nobody checks **end-to-end issuance completion**.

### 35.1. Contract DRI Splits Decisions with Clear Owners

| ID | Decision | Accountable | Mandatory Consulted |
| --- | --- | --- | --- |
| D-01 | Meaning/transitions of REVOKED | Domain Owner | API, Security, LMS |
| D-02 | Schema, status/errors, v1/v2 compatibility | API Contract Owner | Domain, SDK owners, Security |
| D-03 | Async operation semantics, durability | API Owner (public contract); Worker Owner (durability) | SRE, LMS |
| D-04 | Object/tenant permissions | Security Policy Authority | API, Domain |
| D-05 | LMS SDK and batch migration | LMS Consumer Owner | API, Domain |
| D-06 | Gateway routes, cache keys, limits | Gateway Owner | API, SRE, Security |
| D-07 | Canary and incident runbooks | API Release Owner | SRE, Consumers, Security |
| D-08 | Sunset v1 | API Product Owner | Migration DRI, Consumer Owners, SRE |

One row may split into **sub-decisions** with distinct A's—such as public response semantics owned by the API owner vs. worker durability owned by the worker owner. Never dump accountability onto "the shared platform."

### 35.2. Chosen Solution Path

- Keep v1 through its support window; never silently break promised responses or behavior.
- Launch `/v2/certificates/{id}` with `status` and timezone-explicit timestamps.
- Launch `POST /v2/certificate-requests` returning `202` with `operationId` and a status endpoint.
- Share one canonical certificate ID across v1/v2 without duplicating business records by URL.
- Domain Owner defines how REVOKED maps to v1 if **safe and semantically valid**; otherwise enforce explicit errors/migration.
- Apply security policies uniformly across all API versions; never retain v1 vulnerabilities for compatibility.
- Persist jobs durably per contract before returning 202 accepted.
- Clients send idempotency keys within published scopes/TTLs; retries never mint extra certificates.
- Gateway routes/caches by version with auth and tenant scoping; never share private data in caches.
- Run SDK, provider/consumer contract, and business workflow tests prior to canary.

### 35.3. NO-GO Release Gates

Block release if:
1. V1 loses `certificateId`/`issued` or changes semantics outside contract.
2. Tenant A can read Tenant B's certificate.
3. POST 202 lacks a queryable operation or loses jobs on worker restart.
4. Retrying the same business intent duplicates side effects.
5. V1 SDK or critical CDC tests fail without an approved migration.
6. Incident, migration, or rollback lacks an owner.
7. Rollback risks losing new data without a contingency plan.
8. Version telemetry cannot isolate critical consumer cohorts.
9. V2 canary raises business errors despite clean HTTP 2xx metrics.

**Design approval does not equal production release approval.** An accepted RFC/ADR still halts if security, compatibility, or operational gates fail.

### 35.4. Illustrative Decision Record

```yaml
decision:
  subject: Certificates API v2 rollout
  status: DESIGN_ACCEPTED_RELEASE_PENDING
  accountable_contract_owner: api-certificate-team
  domain_authority: certificate-domain-team
  security_authority: platform-security
  affected_cohorts:
    - lms-monthly-batch
    - mobile-legacy
    - portal-current
  required_evidence:
    - v1-provider-contract-pass
    - v1-consumer-contract-pass
    - v2-openapi-and-sdk-examples-approved
    - tenant-isolation-e2e-pass
    - durable-202-restart-recovery-pass
    - idempotent-retry-pass
    - webhook-event-contract-pass
    - canary-runbook-and-telemetry-ready
  release_gate: NOT_YET_RUN
  sunset_v1_approved: false
  notes:
    - Synthetic example. No real deployment is authorized.
```

## 36. Practice Workshop: Coordinating a Multi-Team Change Request

**Scenario:** You are the Contract DRI for Certificates API. Providers want v2 within one quarter. The LMS partner runs month-end batches, mobile apps have offline users, and the worker queue occasionally builds large backlogs.

### 36.1. Team Tasks

1. Draw a dependency map from LMS/mobile through gateway, API, Identity, Domain, Database, Queue, and Webhooks.
2. Assign contract owner, domain authority, API runtime owner, consumer owner, SRE, and security approver.
3. Draft a RACI with **one A per specific decision** and an escalation path.
4. Create a contract registry listing baselines, versions, specs, consumers, owners, SLOs, and lifecycles.
5. Write a problem statement for REVOKED without starting with arbitrary field renames.
6. Draft an RFC comparing preserving v1, additive fields, adapters, and launching v2.
7. Analyze breaking changes across request/response/behavior/security/operational dimensions.
8. Detail impacts of changing 201→202, enums, timestamps, defaults, quotas, or caching.
9. Define data sources of truth and canonical certificate ID mapping.
10. Write provider contract tests for v1 and v2, including negative cases.
11. Write a CDC test from legacy LMS covering `certificateId`, `issued`, and HTTP statuses.
12. Define an event/webhook contract with `eventId`, version, signature, and dedup.
13. Diagram the flow: `POST → durable job → GET status → terminal business outcome`.
14. Design retries/idempotency and reconciliation when POST times out.
15. Design Tenant A/B tests verifying auth, caches, and event delivery.
16. Define separate SLIs for HTTP admission vs. async business completion.
17. Design a release gate covering OpenAPI diff, provider/CDC/SDK/E2E/security tests.
18. Draft migration guides for the LMS batch and offline mobile clients.
19. Draft canary/rollback plans addressing business states written prior to rollback.
20. Write an incident runbook when LMS receives 202 yet no certificate appears after an hour.
21. Define v1 sunset criteria grounded in consumer inventories and business evidence.
22. Write an ADR documenting decision, alternatives, trade-offs, owners, and assumptions.

### 36.2. Required Deliverables

| Deliverable | Accountable Owner | Verifiable Evidence |
| --- | --- | --- |
| Contract/consumer inventory | API Contract Owner | Versions, baselines, owners, expected cadences. |
| RFC + impact matrix | Contract DRI | Reviewers, deltas, alternatives, decisions. |
| ADR | Decision Authority | Decision, rationale, consequences, open items. |
| OpenAPI v1/v2 | API Team | Schema validation, spec diffs, examples. |
| Provider/CDC tests | API + Consumer Owners | Test runs pinned to baseline. |
| Security assessment | Security + API/Domain | Object/tenant negative test results. |
| Release and incident runbook | SRE + API Owner | Canary, rollback, correlation, SLOs. |
| Migration communications | Migration DRI + SDK Owners | Guides, timelines, impacted cohorts. |
| Sunset readiness report | API Product Owner | Resolved versions and verified business completions. |

### 36.3. Final Decision Question

"Is there evidence that **the month-end batch partner completed the v2 workflow** with proper permissions, zero duplicate side effects, across a representative cycle—or holds an approved exception?"

Never accept "sent an email," "client pinged v2 once," or "every service is green" as proof a migration finished.

## 37. Given–When–Then Acceptance Criteria

### AC-01 — Public Contracts Have an Accountable Owner

```gherkin
Given a public API is used by multiple consumers
When teams establish a contract registry
Then the contract has an accountable owner and DRI per policy
And an escalation path exists when the owner is unavailable
```

### AC-02 — Data Semantics and API Schemas Have Distinct Owners

```gherkin
Given Certificate Domain owns ISSUED/REVOKED states
When the API team proposes a new response representation
Then the Domain Owner consults/approves business semantics
And the API Contract Owner owns schema and compatibility
```

### AC-03 — Gateways Do Not Alter API Versions Unilaterally

```gherkin
Given a gateway routes v1/v2 traffic
When platform wants to change default versions or header forwarding
Then changes are verified against the published API contract
And legacy consumers are never silently shifted to another schema
```

### AC-04 — RACI Assigns Final Decision Accountability

```gherkin
Given multiple teams review an RFC
When building RACI for schema, security, SDK, rollout, and sunset
Then each decision has a single accountable authority
And consulted/informed participants plus escalation paths are clear
```

### AC-05 — Staff Changes Never Orphan Contracts

```gherkin
Given the current maintainer changes teams
When updating the service/contract registry
Then a successor owner and active on-call route remain in place
And consumers retain published support channels
```

### AC-06 — Baselines Are Released Contracts

```gherkin
Given v1 is supported in production
When candidates alter OpenAPI or response behavior
Then compatibility checks run against the pinned published v1 baseline
And undeployed main branches never serve as the sole baseline
```

### AC-07 — Change Requests Capture Need and Impact

```gherkin
Given LMS requests a REVOKED status
When the Contract DRI intakes the request
Then the RFC records business need, alternatives, affected consumers, and risks
And never begins by editing public DTOs without review
```

### AC-08 — ADRs Separate Design from Release

```gherkin
Given review chooses preserving v1 and creating v2
When the ADR is accepted
Then the ADR records rationale, trade-offs, and decision owner
And release still requires passing security, compatibility, and operational gates
```

### AC-09 — Previously Valid Requests Still Succeed

```gherkin
Given v1 POST permits omitting templateId
When provider adds v2 with stricter request validation
Then v1 continues accepting previously valid requests per contract
And never forces unannounced required fields onto v1 clients
```

### AC-10 — V1 Preserves Required Response Fields

```gherkin
Given SDK v1 reads certificateId as a string
When provider deploys v2 responses using field id
Then v1 responses continue returning certificateId per contract
And v2 is documented separately with migration examples
```

### AC-11 — New Output Enums Have Consumer Tests

```gherkin
Given mobile v1 handles only DRAFT and ISSUED
When business adds REVOKED
Then consumer tests catch unhandled status branches
And provider never assumes adding enums is always backward-compatible
```

### AC-12 — POST 202 Does Not Equal Business Completion

```gherkin
Given v2 accepts certificate issuance asynchronously
When API returns 202 with an operationId
Then consumers know the request was accepted per contract
And never show the certificate as ISSUED prior to terminal success
```

### AC-13 — Accepted Operations Meet Durability Commitments

```gherkin
Given POST returns 202 with operation O
When worker or API processes restart
Then O remains queryable/recoverable per operation contract
And accepted jobs never vanish inside volatile queues
```

### AC-14 — Idempotency Protects One Business Intent

```gherkin
Given caller POSTs with idempotency key K and loses the response
When caller retries the same intent within supported scope/TTL
Then API reconciles or replays the initial intent's outcome
And never creates duplicate certificates from HTTP retries
```

### AC-15 — Resource IDs Stay Consistent Across Versions

```gherkin
Given canonical certificate cert_demo_8245
When clients GET via v1 and v2
Then both representations refer to the same logical certificate
And the system never creates duplicate records solely due to URL differences
```

### AC-16 — All Versions Enforce Tenant Permissions

```gherkin
Given caller in tenant A lacks access to tenant B
When caller attempts GET on the same resource via v1 or v2
Then every API adapter enforces tenant/object permissions
And no legacy version permits authorization bypass
```

### AC-17 — Adding PII Fields Triggers Privacy Review

```gherkin
Given v2 proposes returning sensitive revocationReason data
When OpenAPI review occurs
Then security/privacy and domain authorities approve data visibility
And fields are never published merely because JSON Schema validates
```

### AC-18 — Caches Partition Safely

```gherkin
Given responses depend on API version and caller/tenant scope
When gateways or applications cache data
Then policies isolate selected representations and authorization contexts
And never serve cross-version or cross-tenant responses
```

### AC-19 — Provider Tests and CDC Complement Each Other

```gherkin
Given v2 provider tests pass
When releases still support v1 SDKs
Then both v1 provider and consumer tests execute
And passing v2 provider tests never implies all consumers remain safe
```

### AC-20 — Consumer Test Coverage Gaps Are Visible

```gherkin
Given an offline partner publishes no CDC
When generating compatibility reports
Then untested consumers and risk owners are explicitly listed
And CDC pass is never interpreted as covering every client
```

### AC-21 — Security Regressions Block Release

```gherkin
Given schema diffs and unit tests are green
When E2E tests detect cross-tenant data exposure
Then release is blocked per security policy
And performance gains never waive data leaks
```

### AC-22 — Breaking Changes Never Ship Silently

```gherkin
Given a candidate removes a required v1 response field
When compatibility gates catch the regression
Then v1 restoration or an approved migration/exception is required
And builds never auto-release merely for compiling cleanly
```

### AC-23 — Unknown Never Auto-Becomes Compatible

```gherkin
Given a new behavior lacks consumer/business evidence
When review flags unknown risk
Then tests, reviews, or policy-bound exceptions are required
And unknown is never treated as PASS
```

### AC-24 — Legacy APIs Are Not Sunset Over Short Windows

```gherkin
Given LMS runs monthly batches and mobile has offline users
When evaluating retiring v1 after one quiet week
Then registries, expected cadences, and owners are checked
And one week of metrics never suffices as retirement proof
```

### AC-25 — Migrations Require Business Completion Proof

```gherkin
Given LMS sent one test GET to v2
When updating the migration registry
Then workflows are marked migrated only upon published criteria proof
And a smoke GET never proves async issuance completed
```

### AC-26 — Webhook Ownership and Dedup Contracts Are Explicit

```gherkin
Given provider emits certificate.issued events with eventId
When network retries duplicate deliveries
Then receivers deduplicate and ACK per contract
And producer, delivery, and receiver owners are all identified
```

### AC-27 — Event Changes Are Tested Independently of REST Schemas

```gherkin
Given REST GET responses remain unchanged
When certificate.issued events change fields or versions
Then webhook/event contract tests check active consumers
And reviews are never skipped just because REST OpenAPI stayed unchanged
```

### AC-28 — SLOs Include Terminal Business Outcomes

```gherkin
Given POST 202 has fast admission latency
When measuring end-to-end issuance SLOs
Then completion latency and terminal outcomes are measured separately
And fast 202s never imply certificates issued on time
```

### AC-29 — Multi-Service Incidents Have Shared Coordination

```gherkin
Given LMS reports jobs stuck PENDING past deadline
When an incident opens
Then the incident commander assigns API, queue, domain, and consumer owners
And one communications owner updates partners using verified evidence
```

### AC-30 — Correlation IDs Keep Distinct Roles

```gherkin
Given a workflow tracks requestId, operationId, eventId, and idempotency keys
When debugging timeouts or duplicate deliveries
Then attempts, jobs, events, and business intents remain distinct
And operationId is never treated as proof of authorization
```

### AC-31 — Rollbacks Account for Newly Written Data States

```gherkin
Given v2 wrote REVOKED business states
When planning rollbacks
Then verify older code handles new data alongside contingencies
And never assume binary reverts undo state or side effects
```

### AC-32 — Quota Changes Are Compatibility Risks

```gherkin
Given partners hold contracted rate limits
When platform proposes lowering quotas or concurrency
Then API/product owners assess batch and client-retry impacts
And notices/migrations follow policy
```

### AC-33 — Change Notices Are Actionable

```gherkin
Given v1 is scheduled for deprecation/sunset
When owners notify impacted consumers
Then notices detail API fields/behavior, timelines, sandboxes, SDKs, and support
And never send vague "upgrade soon" emails
```

### AC-34 — Exceptions Are Scoped and Time-Bound

```gherkin
Given a partner cannot migrate on time
When the migration DRI proposes a v1 exception
Then the exception records consumer, operation, owner, expiry, and mitigation
And never waives security controls or accepts data exposure
```

### AC-35 — Decisions Are Traceable and Reproducible

```gherkin
Given a v2 candidate finishes review for release
When auditors inspect status
Then baselines, RFCs/ADRs, approvals, diffs, tests, rollouts, and runbooks exist
And design-approved is clearly separated from production-release-approved
```

## 38. Common Misconceptions

| Misconception | Risk | Reality |
| --- | --- | --- |
| "Whoever codes the endpoint decides the contract." | Schema changes without consulting domain/consumers. | One DRI coordinates per-team decision authority. |
| "Gateway owns the API since URLs sit there." | Business semantics left unowned. | Gateway owns the edge; contract owner owns the published interface. |
| "Domain changed a DB column so the API changes too." | Public contracts shatter. | Adapters stabilize versioned representations. |
| "Everyone being Accountable is fair." | No one makes final calls. | One A per decision, multiple C/R as needed. |
| "OpenAPI merge permission equals release right." | Zero compatibility gates. | Design authority differs from release approval. |
| "OpenAPI captures the entire contract." | Omits side effects, timing, and data rights. | Schema + semantic docs + SLOs + tests. |
| "Green v2 provider tests cover v1 too." | Legacy SDKs crash. | Test every supported version. |
| "Adding output enums is always compatible." | Exhaustive switches break. | CDC/SDK tests and unknown-state handling. |
| "201 to 202 is just a performance optimization." | Accepted confused with completed. | New async contract and status resources. |
| "202 guarantees job durability automatically." | Worker restarts drop jobs. | Explicit durable admission per commitments. |
| "Two version URIs mean two business resources." | Duplicate certificates. | Canonical identity and adapters. |
| "Clients hold perpetual veto rights." | Systems stagnate forever. | Support policies, risk reviews, escalation. |
| "Keep flaws for backward compatibility." | Data breaches. | Security takes priority with controlled migrations. |
| "Code rollbacks undo business state." | Lost data/side effects. | Expand–migrate–contract and contingencies. |
| "Webhooks are just implementation details." | Event consumers break. | Event contract owners, schemas, and dedup. |
| "No GETs means no remaining consumers." | Webhooks/batches/DR setups forgotten. | Registries, expected cadences, business proof. |
| "Quotas are just infra, tweak freely." | 429s break batches. | Operational compatibility reviews. |
| "SRE 200 means business work succeeded." | 202 jobs still pending. | Terminal success metrics. |
| "Each team testing its slice suffices." | Bugs hide at boundaries. | Shared E2E journeys with clear owners. |
| "Deprecation headers alone notify enough." | Offline/batch clients miss them. | Owner outreach, docs, portals, SDKs. |
| "ADR accepted means ready to deploy." | Confuses design review with release gate. | Separate sign-offs and evidence. |
| "One v2 GET means migration finished." | Critical POSTs remain on v1. | Verify full workflows. |
| "Paste tokens into tickets to debug faster." | Credential leaks. | Redaction and correlation IDs. |

## 39. Pre-Approval Checklist for Cross-Team Contract Changes

- [ ] Clear **contract owner, DRI, domain authority, platform owner, consumer owner, and on-call**.
- [ ] RACI assigns A/R/C/I across key decisions with zero gaps.
- [ ] Owner handoff/escalation plans handle team reorganizations.
- [ ] Contract registry logs versions, published specs, environments, SLOs, support, and consumers.
- [ ] Zero raw tokens, secrets, or PII stored in registries/RFCs/ADRs/telemetry.
- [ ] Genuine problem statements and business requirements justify changes beyond cosmetic renames.
- [ ] RFCs record alternatives, impacted endpoints, stakeholders, risks, and migration timelines.
- [ ] Published/deployed baseline is pinned to an exact version.
- [ ] Analyzed **request, response, behavior, security, and operational compatibility**.
- [ ] Verified required/optional fields, nullability, enums, types, timezones, units, and defaults.
- [ ] Evaluated HTTP statuses, error codes, headers, content negotiation, links, and caching.
- [ ] Evaluated idempotency, timeouts, retries, 201/202, operation status, and events/webhooks.
- [ ] Domain authority signed off on state transitions and data sources of truth.
- [ ] Security/privacy authority signed off on tenant/object permissions and data classification.
- [ ] Zero authorization bypasses via legacy API versions or mis-partitioned shared caches.
- [ ] OpenAPI/schema docs, examples, and SDK guides align with exact contract versions.
- [ ] ADRs record decisions, rationale, trade-offs, open questions, and final owners.
- [ ] Consumer/SDK owners had clear review channels, deadlines, and escalations.
- [ ] Provider contract tests and compatibility diffs run against published baselines.
- [ ] CDC/SDK compatibility tests cover key consumers; coverage gaps are logged.
- [ ] E2E and negative tests cover auth, wrong tenants, caches, rate limits, and 5xx/timeouts.
- [ ] Async 202 flows test durable job admission and terminal outcomes.
- [ ] Tests verify idempotent retries produce zero duplicate business side effects.
- [ ] Tests verify event/webhook schemas, signatures, duplicate deliveries, and receiver handling.
- [ ] Release gates block unapproved breaking changes, security regressions, and unknown risks.
- [ ] Waivers/exceptions specify operation, impacted consumers, owner, expiry, and mitigation.
- [ ] Expand–migrate–contract plans handle storage/event schemas and staggered deployments.
- [ ] Routing, data adapters, and rollbacks/contingencies cover already-committed data.
- [ ] Migration guides, sandboxes, and fixtures exist for affected consumers.
- [ ] Inventories track offline clients, monthly/quarterly batches, and DR-only setups.
- [ ] Approved deprecation/sunset policies use multi-channel notifications.
- [ ] Criteria require **migrated business workflows**, not a single v2 ping.
- [ ] Rollouts/canaries include quotas, SLOs/error budgets, and stop/rollback criteria.
- [ ] Request IDs, trace IDs, operation IDs, and event IDs correlate safely.
- [ ] Incident commanders, communications owners, and cross-service runbooks exist.
- [ ] Consumer-facing support contacts hide internal org charts from partners.
- [ ] Plans cover third-party dependency reconciliation and vendor error mappings.
- [ ] Telemetry tracks resolved versions, p95/p99, error ratios, 429s, job completions, and quotas.
- [ ] Go/no-go records, release evidence, and final accountable sign-offs exist.
- [ ] Technical test passes are not confused with domain QA or final publish approvals.

**Remember:** At multi-system boundaries, **an API contract needs one ultimate accountable owner yet cannot be changed arbitrarily by one isolated team**. Domains decide business truth; API owners own schemas, HTTP, versions, and compatibility; gateways, security, SRE, and consumers own their assigned execution pieces. Effective coordination combines **contract inventories, DRIs/RACI, RFCs/ADRs, published baselines, provider–consumer tests, release gates, migrations, outreach, and incident ownership**. The goal is enabling teams to evolve independently **without breaking supported consumers or trading away security, data integrity, reliability, and compatibility**.
