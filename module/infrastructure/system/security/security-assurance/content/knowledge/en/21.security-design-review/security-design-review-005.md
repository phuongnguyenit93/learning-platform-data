# API Review: Evaluating Programming Interface Design in Security Design Review

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain what **API security design review** is and how it differs from code review, contract linting, penetration testing, and API gateway configuration review.
2. Define the **proper scope** of a review: API inventory, actors, resources, actions, credentials, data flows, trust boundaries, and alternative access paths.
3. Conduct reviews based on **risk and abuse cases**, especially for BOLA/IDOR, broken function-level authorization, tenant isolation, sensitive data, and business logic.
4. Evaluate API contracts: methods, paths, request/response schemas, status codes, versioning, pagination, filtering, idempotency, errors, and backward compatibility.
5. Design authentication, authorization, service identity, delegation, session/token lifecycles, and enforcement when APIs span multiple services.
6. Examine input validation, injection/SSRF, file uploads, deserialization, webhooks, GraphQL, gRPC, and internal APIs against threat models.
7. Design resource limits, anti-abuse safeguards, quotas/rate limiting, retries, timeouts, and failure handling suited to each operation.
8. Evaluate confidentiality, privacy, data minimization, auditability, logging, secrets, and shared responsibility.
9. Write verifiable **security review findings, risk–control–evidence mappings, acceptance criteria, and verification plans**.
10. Apply these practices to a multi-tenant Java/Spring Boot platform featuring reporting APIs, money transfers, background workers, object storage, and payment providers; produce a review record to support release decisions.

This lesson belongs to the **Security design review** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module aims to establish an **evidence-based** approach for assessing whether a system satisfies security objectives: from risk analysis, defining requirements and security controls, to testing, auditing, finding remediation, and organizing continuous assurance across development/operations. For APIs, the purpose is not merely checking off "uses HTTPS" or "has JWT," but answering:

> **Who can invoke which API, affecting which resource, across which trust boundary, with what outcomes and side effects—and what evidence confirms the design addresses those risks?**

## 2. What Is API Review?

**API design review** is a structured activity evaluating the **access contract and intended behavior** of an API prior to or concurrently with implementation. Security design review focuses on decisions that create or eliminate attack paths, such as:

- Is the API public or restricted to internal workloads?
- How must callers be authenticated; for which audience are tokens issued?
- On which resources, within which tenant, can the caller act?
- Can the caller request PII fields unnecessary for the business process?
- How does the API interact with databases, brokers, payment providers, or object storage?
- If a timeout occurs after side effects take place, can callers retry and cause duplicate transactions?
- Can files be downloaded using issued URLs after permissions are revoked?
- When the policy engine or a dependency fails, does the API fail safely or fail open?
- What audits/events are required to trace decisions and prove enforcement?
- Do legacy API versions, alternate endpoints, or bypass paths enforce the same policies?

A thorough design review uncovers **issues before they become code**, reducing rework costs and preventing teams from inventing inconsistent authorization or error-handling approaches.

### 2.1. API Review Is Not Just REST

In this lesson, APIs encompass:

- REST/HTTP JSON.
- GraphQL.
- gRPC.
- WebSocket/event streaming subscriptions.
- Internal service-to-service APIs.
- Partner webhooks/callbacks.
- Admin/control-plane APIs.
- Asynchronous command/event interfaces over brokers.
- Cloud, KMS, SaaS, and third-party provider APIs.

While protocols differ in method/response formats, the obligation to protect **subjects, resources, actions, data, trust boundaries, and side effects** still holds.

### 2.2. Reviewing Design Decisions, Not Just Syntax

A valid OpenAPI schema does not prove an API is secure. For instance, `GET /transactions/{id}` may have valid syntax yet lack object-level authorization. `POST /payments` may have a valid body yet create duplicate charges on retries. A webhook over TLS may still accept forged messages if sender authenticity is unverified.

Reviews must examine **semantics**, policies, state transitions, and assurance evidence.

## 3. How Does Security Design Review Differ from Code Review, API Testing, and Auditing?

| Activity | Primary Question | Typical Artifacts | Limitations |
| --- | --- | --- | --- |
| **API security design review** | Do the contract, trust model, and controls mitigate risks? | OpenAPI/AsyncAPI, DFD, threat model, ADR, policy matrix | Does not prove runtime implementation |
| **Code review** | Does code realize the design and invariants accurately? | Pull requests, diffs, test references | May miss unstated architectural decisions |
| **Contract/schema linting** | Do formats/schemas follow conventions? | Lint rules, OpenAPI validation | Cannot understand business authorization |
| **SAST/SCA** | Are there vulnerable patterns or risky dependencies? | Scan/SBOM reports | Limited on business logic and cross-service flows |
| **DAST/API security testing** | Does the running system exhibit unsafe behavior? | Test results, traffic/response evidence | Bounded by test data, endpoints, and credentials |
| **Penetration testing** | Which paths can attack scenarios practically exploit? | Findings, reproductions, impact | Does not replace continuous governance |
| **Assurance/audit** | Within what scope are controls designed and operated effectively? | Claims, mapped evidence, conclusions | Does not automatically prove the whole system |

An `Approved` mark in design review confirms only the **scoped review decision**, not that the API has been implemented, tested, or is safe to release.

### 3.1. When Should Reviews Be Triggered?

Reviews should be triggered when:

- Designing new APIs, especially public, privileged, cross-tenant, or sensitive-data APIs.
- Adding new actions: export, approve, delete, assign-role, change-beneficiary, sign, decrypt.
- Exposing internal endpoints externally or altering trust boundaries.
- Changing authentication mechanisms, scopes, token delegation, or workload identities.
- Modifying data schemas/PII fields, filters/aggregations, or response semantics.
- Changing business state machines, async jobs, idempotency, or payment integrations.
- Adding webhooks/callbacks, GraphQL, gRPC, streaming, or providers.
- Changing rate limits, caches, redirects, CORS, or mTLS termination.
- Creating admin/debug/support endpoints or emergency access.
- Changing API gateway policies/IAM, object storage permissions, or secrets.
- Following an incident, vulnerability finding, audit gap, or updated threat model.

Not every documentation edit needs a security committee. Review **proportionate to risk**, with clear scope and reviewer criteria.

## 4. Scope and Outputs of an API Design Review

Before evaluating, define:

| Element | Question | Example |
| --- | --- | --- |
| **Owner** | Who owns the design and controls? | Transfer API owner |
| **Consumers** | Browser/mobile, partners, workers, admins, or SaaS? | Customer app and reconciliation worker |
| **Resources** | Which data and objects are protected? | Transfers, accounts, reports, export jobs |
| **Operations** | Read, create, approve, export, delete, subscribe? | `POST /transfers/{id}/approve` |
| **Deployment** | Gateway, ingress, cluster, region, tenant? | Production edge and internal mesh |
| **Contract** | Schemas, methods, versions, events, and errors? | OpenAPI/AsyncAPI revision |
| **Identity** | Credential type, issuer, audience, workload ID? | OIDC access token and mTLS |
| **Policy** | Which permissions/relationships/contexts apply? | Tenant-scoped approval |
| **Data flow** | Does it cross databases, brokers, vendors, object stores? | API → queue → worker → provider |
| **Risk** | Threat scenarios, impact, and exposure? | BOLA, replay, double-payment |
| **Tests** | How to prove controls? | Cross-tenant and concurrent retry |
| **Exceptions** | Any legacy route or provider limitations? | Pending webhook replay mitigation |

### 4.1. Minimum Deliverables

A review cycle should produce:

1. Scope of APIs and versions; inventory of entry points.
2. Request/data flow diagrams and trust boundaries.
3. Business/security invariants or security requirement IDs.
4. Identity, authorization, and data exposure model.
5. Risk/abuse-case register with mitigations.
6. Review of the API contract and error/failure semantics.
7. Design decisions, trade-offs, and assumptions.
8. Acceptance tests and evidence required during build/deploy.
9. Findings, remediation owners, deadlines, and exceptions.
10. Review decision recording version, scope, reviewer, and residual-risk owner.

A generic checklist saying "authentication/authorization/TLS: Yes" cannot demonstrate that the review covered actual operations and hazards.

## 5. API Inventory and Attack Surface

Unidentified APIs cannot be evaluated. The inventory should cover:

- Public endpoints, authenticated user endpoints, and privileged routes.
- Internal APIs, gRPC methods, GraphQL operations, and subscriptions.
- Webhooks, callbacks, SSO routes, and inbound partner endpoints.
- Upload/download/export, report generation, pagination/search.
- Batch/bulk/admin/support/maintenance/health endpoints.
- Debug/legacy/deprecated routes and alternative paths.
- Broker topics, command handlers, async jobs, DLQ/replay.
- API gateways, service meshes, load balancers, and direct service addresses.
- Cloud control planes and third-party access tokens.
- Dev/staging/prod, regions, and tenants.

### 5.1. Inventory Is Data, Not Proof of Enforcement

A catalog listing endpoints without **version, authentication mode, resource scope, owner, and runtime exposure** is insufficient.

Suggested entry:

```yaml
api_inventory_entry:
  id: "API-TRANSFER-EXPORT"
  owner: "<team>"
  protocol: "HTTP REST"
  operation: "POST /v1/reports/{reportId}/exports"
  environments: ["production"]
  exposure: "authenticated-external"
  consumers: ["reconciliation-portal"]
  resource: "tenant-report"
  actions: ["EXPORT"]
  data_classification: "confidential"
  authentication: "OIDC access token"
  authorization_policy: "AUTHZ-REPORT-EXPORT-v4"
  alternate_paths:
    - "worker-job-consumer"
    - "object-download-ticket"
  current_contract: "<openapi-revision>"
  evidence_refs: ["<review-id>", "<test-plan-id>"]
```

This is an illustrative template containing no real accounts, tokens, or customer information.

### 5.2. Shadow APIs and Deprecated Versions

APIs may remain reachable on old URLs even after disappearing from documentation. Reviews must check for hidden versions, direct deployment paths, operations-support endpoints, and framework-generated routes. Never infer "undocumented" means "unreachable."

## 6. Trust Boundaries and Data Flow Diagrams

Trust boundaries mark where trust levels, privileges, or protection owners change: `Internet → gateway`, `user → service`, `service → database`, `workload → vendor`, `API → broker`, `storage → download client`.

Money transfer platform example:

```mermaid
flowchart LR
    U["Customer / Employee"] --> G["Public API Gateway"]
    G --> A["Transfer API"]
    A --> ID["Identity + Policy"]
    A --> DB[("Tenant-scoped Database")]
    A --> B["Broker / Job Queue"]
    B --> W["Payment / Export Worker"]
    W --> P["Payment Provider"]
    W --> O["Object Storage"]
    O --> DL["Authorized Download"]
    A --> SIEM["Audit / Telemetry"]
    W --> SIEM
```

### 6.1. Questions to Ask at Each Boundary

- **Caller:** which identity is present before/after the boundary?
- **Credential:** which token/certificate is checked, and is the audience right?
- **Policy:** which actions and resource scopes is the subject permitted to execute?
- **Data:** what sensitive information crosses, with what minimization and encryption?
- **Side effects:** which databases/queues/providers may be mutated?
- **Failure:** can timeouts/retries/replays/partial results compromise authorization or integrity?
- **Observation:** do logs prove authentication decisions and enforcement?
- **Bypass:** is there a direct path skipping the same PEP/controls?

### 6.2. TLS Termination Alters Boundaries

HTTPS seen by the browser does not prove `gateway → backend` is encrypted. If TLS terminates at the gateway followed by internal HTTP, state the trust assumptions, data classes, risk treatment, and controls. Never call this "end-to-end TLS" if only `client → gateway` is encrypted.

### 6.3. Never Treat a Private Network as Authorization

Even if calls originate from an internal subnet, a compromised workload can invoke internal admin APIs. Network segmentation reduces exposure, **but does not replace machine/service authentication and resource authorization** when objectives require them.

## 7. Risk-Based Review and Abuse Modeling

Reviews should begin with protection objectives and abuse possibilities rather than mechanically reading checklist items.

One approach:

1. List assets/data and business impacts.
2. List legitimate actors, partners, compromised accounts, and compromised workloads.
3. Map access paths/trust boundaries.
4. Select abuse cases with meaningful likelihood and impact.
5. Cross-check controls in the design.
6. Identify assumptions, unknowns, and residual risks.
7. Write negative/failure tests to verify.
8. Record review findings/decisions before coding.

### 7.1. Sample Abuse Cases

| ID | Attacker / Caller | Goal | Security Invariant |
| --- | --- | --- | --- |
| API-R01 | Tenant A user with valid token | Read Transfer B | No reading resources outside tenant |
| API-R02 | Viewer-role user | Call approve API | Only approvers with right permission/state approve |
| API-R03 | Transfer creator | Self-approve own transfer | Maker–checker separation |
| API-R04 | Client retries after timeout | Create duplicate payment | One logical payment per intent |
| API-R05 | Partner sends stale webhook | Replay completed state | Callback integrity + replay controls |
| API-R06 | User with export role | Extract PII fields beyond purpose | Field/purpose authorization |
| API-R07 | Compromised internal pod | Call internal admin API | Workload identity + action permission |
| API-R08 | Caller uses direct object URL | Bypass export check | Download scope and expiry |
| API-R09 | Client submits internal URL | Exploit SSRF | Outbound destination policy |
| API-R10 | Crawler runs expensive queries | Exhaust service | Cost/rate/resource limits |

### 7.2. Mapping STRIDE to API Decisions

- **Spoofing:** issuer/audience validation, service identity, webhook authenticity.
- **Tampering:** input integrity, payload signing, version/state validation.
- **Repudiation:** actor/action/resource/outcome auditing and integrity.
- **Information disclosure:** BOLA, excessive responses, logs, caches, object URLs.
- **Denial of service:** quotas, concurrency, query cost, payload size, timeouts.
- **Elevation of privilege:** function-level authorization, role changes, cross-tenant, confused deputy.

STRIDE is a prompting tool; reviews still require **business logic abuse cases** because not all risks stem from network primitives.

## 8. Authentication: Who Is Calling the API?

Authentication design review must answer:

- Is the API for browser cookie sessions, mobile, partners, machine-to-machine, or workloads?
- Which Identity Provider issues credentials and what is the federation model?
- Are access tokens verified for token type, issuer, audience, expiry, and signature?
- How do public/private clients handle tokens and refreshes?
- What happens if a session/token is compromised, revoked, expired, or refresh-replayed?
- How do partners/clients prove possession of credentials?
- Are service-to-service identities separated by workload, environment, and purpose?
- Are there unauthenticated "trusted" internal channels?

### 8.1. OAuth 2.0/OIDC: Clarifying Roles

- **OIDC** provides identity authentication on top of OAuth 2.0.
- **OAuth 2.0** is an authorization framework granting clients access tokens by grant/scopes.
- **Access tokens** are verified by resource servers for API calls based on audience/scopes.
- **ID tokens** convey authentication context to the client; they should not be used by default as API authorization tokens.
- **Scopes** constrain functionality but do not replace owner/tenant/resource checks.

Designs should specify which token type each endpoint expects, how it is verified, and its lifecycle. JWTs must be validated using properly configured libraries—never just decoded to trust claims.

### 8.2. Token Validation Acceptance Criteria

Sample requirement:

> Protected API actions must reject access tokens with non-compliant issuer, audience, signature, validity, or algorithm; valid tokens must still pass action- and resource-specific authorization.

Test cases must include expired, wrong issuer, wrong audience, tampered signature, missing scope, revoked/disabled principal, and **valid token with unauthorized object**.

### 8.3. Cookies and CSRF

If browsers automatically transmit authentication cookies, reviews must assess CSRF protection, SameSite/Secure/HttpOnly, session lifecycle, and cross-origin handling. Never conclude "REST JSON has no CSRF" solely because JSON is used: exposure depends on **credential transport and browser request capabilities**.

### 8.4. Client Credentials and Service Identities

Machine clients using client credentials or workload identities need proper scopes/audiences, lifetimes/rotation, and key/secret management. A valid service certificate does not automatically authorize invoking every backend method.

## 9. Authorization: Who Can Do What with Which Resource?

A design formula:

```text
AuthorizationDecision =
  Policy(
    verified_subject,
    requested_action,
    trusted_resource_attributes,
    current_context,
    policy_version
  )
```

**Authentication is only a prerequisite.** API design review must evaluate:

- Function-level permission: who can invoke the action?
- Object-level permission: who can read/modify the specific resource?
- Tenant ownership: which tenant do the subject and resource belong to?
- Relationship: assignment, membership, creator, approver?
- Attributes/context: data classification, transaction state, session assurance?
- Field-level: response fields, filtering, masking, exports?
- Delegated access: is the API acting for a user or a service?
- Admin/support/emergency: scoped exceptions and separation of duties?

### 9.1. BOLA/IDOR on Parameterized URLs

`GET /v1/transfers/{transferId}` can return another tenant's transfer if the code only validates the token and calls `findById` on the database. Reviews must require:

> Only subjects holding an entitled relationship/tenant membership with the resource receive the data; client-supplied IDs must never serve as proof of ownership. For out-of-scope resources, the API must deny prior to data disclosure or side effects.

### 9.2. Broken Function-Level Authorization

Hiding an "Approve" button in the UI does not stop clients from calling `POST /v1/transfers/{id}/approve`. Reviews must enforce action permissions server-side rather than relying on UI visibility.

### 9.3. Where Is Policy Enforced?

Enforcement points may include:

- API gateway: authentication and coarse scopes.
- Application/service: business authorization, ownership/state.
- Database: tenant predicates/row-level security where appropriate.
- Worker: trusted job authorization and re-evaluation.
- Storage: object ACLs, scoped download URLs.
- Third-party integration: credential privileges and business state.

Enforcing only at the gateway leaves direct workers, batches, gRPC, or object stores open to bypass. Design review must distribute controls across **all paths capable of causing side effects or disclosure**.

## 10. Tenant Isolation: Reads, Searches, Exports, and Caches

Multi-tenant APIs have more disclosure points than `GET by ID` endpoints.

| API Pattern | Risk | Design Question |
| --- | --- | --- |
| `GET /reports/{id}` | BOLA | Is resource tenant/owner verified server-side? |
| `GET /reports?tenant=X` | Filter manipulation | Is tenant derived from trusted entitlements? |
| `GET /reports/count` | Metadata leak | Do counts/aggregations enforce a tenant filter? |
| `POST /reports/batch` | One item out of scope | Is there per-item authorization/batch semantics? |
| `POST /reports/exports` | PII export | Purpose, action, fields, and async enforcement? |
| `GET /exports/{id}/download` | Ticket replay/cross-user | Binding, expiry, revocation, and object ACL? |
| `GET /analytics` | Aggregation leak | Does data grouping conceal tenants/PII? |
| Cache `report:{id}` | Cross-user cache leak | Does cache have authz binding/validation? |
| Subscription `tenant-events` | Streaming leak | Are subscriptions and individual events scoped properly? |

### 10.1. Do Not Trust Client-Supplied Tenant IDs

A request with an `X-Tenant-ID` header or path tenant ID may select context, yet the backend must verify **the caller is entitled to that tenant**. Never infer authorization from a raw header string.

### 10.2. Bulk Operations and Partial Authorization

Designs must specify: if 100 records contain 99 from Tenant A and 1 from B, is the API **all-or-nothing** or partial within scope? Either way, make an explicit choice, ensure results disclose nothing about Record B, and avoid unauthorized side effects.

### 10.3. Caching

A cache key containing tenant alone is insufficient when the same tenant has multiple roles/field permissions. Either cache raw data and apply authorization upon retrieval, or cache scoped data with policy-aware invalidation. Reviews must verify **cache sharing granularity, token/permission revocation, and versioning**.

## 11. REST Contract Design: Resources, Methods, and Semantics

An API design review should check:

- Resource naming and operation intent.
- Method safety/idempotency: `GET` must not cause business side effects; `PUT`/`DELETE` have clear semantics; `POST` may require idempotency.
- Path/query/body parameters and conflict/precedence rules.
- Content types, size limits, and supported encodings.
- Schema validation and unknown-field handling.
- API versioning, deprecation, and compatibility.
- Pagination/filtering/sorting and query cost.
- Response projections, sensitive fields, and cache headers.
- Error/status codes, retryability, and correlation IDs.
- Authz requirements for every action and alternate route.

### 11.1. HTTP Methods Do Not Guarantee Security

`GET` is a safe method by HTTP semantics, yet an endpoint named "get" can still trigger payments or mutate status if misdesigned. Designs must declare **actual effects** and prevent state-changing actions over safe methods.

### 11.2. Response Error Semantics

- `401` typically for missing/invalid authentication.
- `403` typically for denied authorization.
- `404` may be used to hide resource existence per policy.
- `409` for business state/version conflicts.
- `429` for rate limits.
- `202` for accepted asynchronous processing.

Do not mandate one status code across every system; ensure the API contract is consistent, **prevents resource-existence inference via errors**, and produces no side effects before denial.

### 11.3. Versioning Must Not Resurrect Vulnerabilities

When `/v2` adds new authorization, a still-running `/v1` may stay vulnerable. Reviews require a version inventory, compatibility rules, consumer migration, deprecation deadlines, and evidence covering both legacy and new paths while active.

## 12. Request Schemas, Validation, and Anti-Injection

Review request schemas for:

1. **Type & shape:** integers, decimals, enums, UUIDs, object nesting.
2. **Bounds:** length, count, file size, pagination, recursion depth.
3. **Meaning:** state transitions, currency, amount, owner, tenant, date/timezone.
4. **Source trust:** which fields is the client allowed to set?
5. **Normalization:** Unicode, paths, URLs, canonical representation.
6. **Downstream sinks:** SQL, shell, templates, LDAP, search, logs, redirects.
7. **Unknown fields:** reject/ignore and compatibility implications.
8. **Multipart/mixed content:** file types/magic bytes, scanning, content disposition.
9. **Error behavior:** never leak internal parser/SQL stacks.
10. **Security tests:** boundaries, invalid schemas, tampered fields, attacker-controlled inputs.

### 12.1. Input Validation Differs from Authorization

A `tenantId` that is a syntactically valid UUID does not prove the caller can access that tenant. A well-formed `reportId` can still belong to someone else.

### 12.2. Mass Assignment / Overposting

If an API binds request bodies directly onto database entities, clients can submit `isAdmin`, `approved`, `ownerId`, `status`, or `tenantId`. Designs must **allowlist mutable fields per action**, separate DTO/command schemas, and prevent clients from setting security-sensitive states.

### 12.3. Queries and Injection

Parameterized SQL is an implementation control; at the design level, require that clients never control query languages/identifiers outside a defined allowlist. For sorting/filtering, permit only allowlisted field names and bind tenant scope across all query paths. Check SSRF if the API accepts URLs; see webhooks/integrations.

### 12.4. File Uploads

Set limits on content type, size, file count, processing duration, storage location, naming/paths, AV/sandboxing if risk warrants, and download permissions. Never trust client-supplied filenames or MIME types as sufficient proof.

## 13. Response Schemas, Sensitive Data, and Privacy

Response designs must ask **"does the caller need this field for this purpose?"**

Example DTO:

```json
{
  "reportId": "example-id",
  "status": "READY",
  "tenantId": "tenant-A",
  "createdBy": "subject-ref",
  "customerEmail": "redacted@example.invalid",
  "paymentAccount": "MASKED",
  "internalRiskNotes": "INTERNAL_ONLY"
}
```

If an endpoint serves customers, `internalRiskNotes` may be disallowed; if serving reconciliation, email/financial fields still require purpose/field-level policies. Avoid serializing whole entities hoping `@JsonIgnore` covers every use case.

### 13.1. Data Minimization

Reviews must identify:

- PII, financial, secret, or regulated data classes.
- Which fields serve functional purposes vs. internal-only fields.
- Distinct response types per actor/action.
- Masking/redaction and field projection rules.
- Whether pagination/export/search exposes more than single-object APIs.
- Whether caches/CDNs, browser history, or telemetry retain plaintext.
- Retention/deletion, downstream processing, and provider copies.
- Cross-border/cross-tenant transfers where restrictions apply.

### 13.2. HTTP Caching and Data Leakage

Sensitive data can be cached in browsers/proxies/CDNs if headers and cache keys are misconfigured. API reviews must choose cache policies by data class, auth context, and threat model; never default to `Cache-Control: public` for personalized data.

### 13.3. Error Bodies Must Not Be Internal Data Dumps

Never return stack traces, SQL errors, internal URLs, full token claims, sensitive key references, or overly detailed policy reasoning. Use correlation IDs and stable error codes, keeping technical details inside controlled logs.

## 14. API Workflows, State Machines, and Business Invariants

Severe vulnerabilities can exist even when authentication, TLS, and schemas are solid.

Payment example:

```text
DRAFT
  -> PENDING_APPROVAL
  -> APPROVED
  -> PROCESSING
  -> COMPLETED / FAILED / UNKNOWN
```

Reviews must describe:

- Which actor triggers each transition?
- Can creators self-approve (maker–checker)?
- Can amount/beneficiary terms change after approval?
- Which edits require re-approval?
- When concurrent requests arrive, who wins?
- Can `execute` be called on a canceled or completed transfer?
- How are external provider timeouts interpreted?
- Can callbacks alter states beyond authorized transitions?
- Which audit logs prove valid state transitions?

### 14.1. Sample Security Invariant

> A transfer can transition from `PENDING_APPROVAL` to `APPROVED` only when the actor holds permissions for the right tenant/limit, is not the creator, and the approved snapshot matches the data to be executed.

### 14.2. State Belongs to Resource Authorization

Holding `APPROVE_TRANSFER` is insufficient if the transfer is already `CANCELLED` or the reviewer attempts to approve beyond their limit. Authorization also depends on **resource state, relationships, and policy context**.

### 14.3. TOCTOU and Concurrency

If an API checks privileges/state and executes later without locking or rechecking, state can change in between. Designs can use transactions, optimistic versioning, conditional updates, and state revalidation. Never assume adding an `if` statement in a controller solves race conditions.

## 15. Idempotency, Retries, and Double-Processing

Operations producing side effects (payments, export jobs, role changes) must be designed for retries.

### 15.1. Why?

A client sends `POST /transfers/{id}/execute`; the server sends the payment, then the network times out before the response returns. The client retries; without idempotency and reconciliation, the transaction can execute twice.

### 15.2. Questions for API Design Review

- Where does the client send the idempotency key, and what is its scope?
- Is the key bound to subject, tenant, action, and canonical payload?
- How is reusing the same key with a different payload handled?
- Do concurrent duplicate requests have atomic protection?
- Is key retention/TTL defined according to business risk?
- Do retries return the original result, an in-progress status, or a conflict?
- If the external provider accepted the request but the response was lost, how is it looked up/reconciled?
- Do outbox/queue consumers handle at-least-once delivery and duplicate events?
- Is "exactly once" a **conditional logical business guarantee** or an unproven claim?

### 15.3. Sample Requirement

> **API-IDEMP-001:** Payment execute commands must identify the same business intent within a verified idempotency scope; concurrent/replayed requests within that scope must never create more than one logical payment. Indeterminate provider states must be reconciled before retrying.

### 15.4. Transactions Must Support an UNKNOWN State When Needed

A `timeout` does not prove `payment failed`. Never blindly auto-retry solely because HTTP status/errors look retriable; designs need pending/unknown states, reconciliation, and auditing.

## 16. Asynchronous APIs and Job Authorization

Example: `POST /reports/{id}/exports` returns `202 Accepted` with `jobId`; a worker generates the file and issues a download ticket.

```mermaid
sequenceDiagram
    participant U as Employee
    participant API as Export API
    participant POL as Authorization
    participant Q as Broker
    participant W as Worker
    participant ST as Object Storage
    U->>API: POST export(reportId)
    API->>POL: Check subject/action/resource/context
    POL-->>API: Permit with scope and fields
    API->>Q: Trusted scoped job command
    API-->>U: 202 + job reference
    Q->>W: Job command
    W->>POL: Recheck where policy requires
    POL-->>W: Permit/deny
    W->>ST: Create tenant-scoped export
    W-->>API: Completion metadata
    U->>API: Request job status/download
    API->>POL: Verify caller and current permission
    POL-->>API: Decision
    API-->>U: Scoped result/ticket or denial
```

### 16.1. Design Questions

- Which producers can enqueue jobs?
- How does the worker verify producer/job authenticity?
- Which trusted authorization context does the job hold, and does it have TTL and integrity protection?
- How is a job created while authorized handled if executed after revocation?
- Does the worker service identity hold permissions to read all tenants' data?
- Are job IDs opaque and immune to enumeration?
- Do status endpoints leak PII/other tenants' objects?
- Are files/objects protected at storage rather than merely via frontend URLs?
- Do tickets carry clear expiry, scope, and revocation semantics?
- Can retries, crashes, or DLQ replays produce duplicate files or external effects?
- When denied prior to enqueueing, is it guaranteed no job/object is created?

### 16.2. Confused Deputy

A worker with broad database rights can be abused if callers control `tenantId` or `objectKey` in jobs. Requirements must enforce **delegation context**, trusted producers, execution-time authorization, and least privilege at storage/databases.

## 17. Webhooks/Callbacks and External Integrations

Webhooks are **inbound APIs from external parties** and must never be trusted merely because a partner is well-known.

### 17.1. Threat Scenarios

- Attacker forges a "payment completed" event.
- Old event replayed to re-trigger a business state.
- Webhook endpoint flooded.
- Partner key compromised and unrotated.
- Webhook payload asserts a tenant/transaction mismatching the resource.
- Callback URL/redirects abused for SSRF.
- Timing/races between callbacks and internal state.
- Missing reconciliation when webhook delivery fails.

### 17.2. Designing Origin Verification

Apply signature/HMAC verification over **exact request bytes per provider contract**, timestamp/nonce/delivery IDs, integrity, key rotation, body size limits, and replay caches. Never infer a "valid signature" proves the event is valid for **business state**; still reconcile transaction ID, tenant, amount, currency, and expected state transition.

### 17.3. HMAC and Key Management

HMAC verifies only possession of a shared secret, without distinguishing which party holding the key sent it. Protect secrets, rotation, per-provider segregation, error handling, and logs that avoid leaking keys. If providers use asymmetric signatures, handle trust roots and key rollovers properly.

### 17.4. Outbound SSRF and Egress

APIs letting customers configure webhook destinations require policies on schemes, hosts, ports, redirects, DNS resolution, private/link-local/metadata endpoints, network egress, credentials, and revalidation. Never rely solely on regex checks like "URL starts with https" as defense. For user-configurable URLs, combine application checks with network-level egress restrictions.

## 18. Transport Security, Network Boundaries, and API Exposure

- TLS on public endpoints per approved baseline.
- Hostname/certificate chain validation for outbound calls.
- mTLS/workload identity for service-to-service where risk warrants.
- Never pass access tokens in URLs/queries/logs.
- Never silently downgrade from secure connections to plaintext.
- Protect private keys/secrets and rotation lifecycles.
- Govern gateway → backend, proxy → service, and multi-region hops.
- Configure forwarded headers, trusted proxies, and client IP parsing accurately.
- Internal/admin APIs must never be exposed publicly just because routes are undocumented.
- Network policies/egress restrictions limit blast radius.

### 18.1. CORS Is Not Authorization

CORS is a browser mechanism governing cross-origin web requests; non-browser clients can still send requests directly. Never use CORS allowlists as a substitute for authentication/authorization. When using credentialed CORS, review allowed origins, credentials, browser behaviors, and caching.

### 18.2. API Gateways Do Not Guarantee Object Permissions

Gateways can check tokens and coarse scopes, yet do not know which tenant owns a specific report. Designs require **resource-context** authorization at the proper layer, plus data-query/worker/storage controls.

### 18.3. Proxy Trust and Client IP

Never trust client-sent `X-Forwarded-For` or `Forwarded` headers without a trusted proxy chain and explicit sanitization. Especially when IP drives quotas or risk decisions, client IP sources must be trustworthy.

## 19. Rate Limiting, Quotas, and Preventing Resource Exhaustion

Rate limiting is more than configuring "100 requests/second."

Reviews must answer:

- Are limits scoped per **user, client, tenant, IP, token, endpoint, or business resource**?
- Can distributed/rotating IPs span multiple keys?
- Which requests consume heavy CPU, database, KMS, provider quotas, or cost?
- Are bulk/export/search/pagination operations tightly bounded?
- Do GraphQL queries enforce depth/complexity/cost limits?
- Can one account spawn unlimited async jobs?
- How are quotas partitioned across tenants/partners?
- Do `429` responses carry sensible Retry-After and backoff?
- How are legitimate high-volume workflows safely accommodated?
- Can rate limits be bypassed across multiple nodes/regions?
- Are rate limits monitored and kept distinct from authorization?

### 19.1. Quotas Do Not Solve BOLA

Limiting request counts shrinks blast radius but does not legitimize unauthorized access. Denying unauthorized objects must still execute even when callers remain well below quota.

### 19.2. Resource Cost Is Part of the API Contract

If clients send `pageSize=1000000` or deeply nested GraphQL queries, systems can overload. Designs need upper bounds, cost accounting, safe pagination defaults, and risk-based quotas.

## 20. Error Handling, Failure Modes, and Consistency

| Failure Scenario | Risk | Design / Acceptance Criterion |
| --- | --- | --- |
| IdP unavailable | Accepting unverified identities | No new privileges granted by default |
| Policy engine timeout | API fails open | Deny/restricted mode per risk |
| DB timeout after update | Duplicate client retries | Idempotency and transaction outcome reconciliation |
| Provider returns timeout | Payment may have run | UNKNOWN state/lookup instead of blind retry |
| Broker duplicate event | Worker repeats side effects | Deduplication and invariant tests |
| Export storage fails | Partial URL/file leaks | Never publish incomplete artifacts |
| Signed URL expires | Ambiguous download behavior | Expiry/refresh via authorization |
| Stale attributes/cache | Changed roles/tenants | Revocation bounds and version-aware invalidation |
| Expired certificate | Outage or TLS bypass | Renewal, alerts, and reject invalid trust |
| Audit pipeline breaks | Loss of evidence | Alerts/gap records/buffering per policy |
| One region runs old policy | Inconsistent permissions | Drift detection and staged rollouts |
| Data schema migration fails | Ownership mismatch | Backward/forward-compatible validations |

### 20.1. "Fail Closed" Still Requires Considering Availability

For payment/PII exports or privileged actions, inability to verify mandatory conditions typically prohibits execution. For public metadata, an approved restricted mode may exist. Reviews should state **conditions, business impact, owners, and tests**, rather than applying one fallback blindly to all operations.

### 20.2. Retry Contracts

Clearly specify which actions clients may retry, retryable statuses, idempotency scope, backoff/jitter, deadlines, and situations requiring reconciliation. HTTP 500/503/timeout does not prove the server did not execute side effects.

## 21. Logging, Auditing, and Investigation Readiness

APIs must generate sufficient evidence to explain **who intended to do what on which resource, what policy decided, and what execution outcome occurred**.

Useful metadata:

- Correlation/request ID and trace context.
- Subject reference (opaque ID) and client/workload identity.
- Action, resource type, and opaque resource reference.
- Tenant reference where applicable and protected.
- Policy ID/version, decision, reason code.
- Authentication class/method when needed—never raw credentials.
- Enforcement outcome and side-effect/job reference.
- Status code, latency, error category.
- Timestamp/region/environment/build ID.
- Approved emergency/exception reference.

### 21.1. Never Log Confidential Data to "Complete Audits"

Never log raw JWTs, cookies, passwords, API keys, private keys, payment payloads, customer contacts, or PII bodies by default. Log minimal evidence-worthy metadata with redaction and access controls.

### 21.2. Decision Does Not Equal Enforcement

A log entry "Policy Engine: DENY" may be true even though a worker created the file before receiving the decision. Proof requires **decision + enforcement + resource state**. API design reviews should place telemetry requirements at side-effect execution points.

### 21.3. Audit Event Provenance

Audit logs require appropriate retention, integrity/immutability, timestamps/sources, access control, and gap detection. If staff authorized to edit policies can also delete audit logs, assurance is weak even when API responses look right.

## 22. Governing API Versions, Dependencies, and Contract Lifecycles

An API operating over years needs reviews of how it evolves without opening backdoors.

- **Versioning:** enforce equivalent requirements across all supported versions.
- **Deprecation:** sunsetting/consumer migration and capability to block legacy routes.
- **Schema compatibility:** prevent clients from sending new fields controlling security state outside older schemas.
- **Generated SDKs:** SDK credentials and retry behavior must not leak tokens or duplicate actions.
- **Documentation:** OpenAPI/AsyncAPI should describe auth, errors, and sensitivity, without treating docs as runtime proof.
- **Feature flags:** never open routes/skip auth in production via fallback defaults.
- **Test contracts:** consumer-driven contract tests must pair with security tests.
- **Dependencies:** API gateway plugins, serializers, auth libraries, brokers, and SDKs must track versions/support status.
- **Policy ownership:** who approves changes to scopes, audiences, tenant boundaries, and data fields?

### 22.1. Backward Compatibility Does Not Justify Keeping Unauthorized Paths

If legacy clients cannot supply strong enough credentials, build a migration plan, restricted capability, or termination per risk decision. "Cannot make a breaking change" is never grounds to drop authorization.

### 22.2. Managed Gateways and Shared Responsibility

Gateways/cloud providers can assist with TLS, rate limiting, token validation, and logs. Yet the organization remains responsible for **specifying object-level access, tenant scopes, API data handling, worker authorization, and policy wiring**. Provider attestations do not prove tenant-specific custom policies are configured correctly.

## 23. GraphQL: Reviewing Schemas, Resolvers, and Query Costs

GraphQL consolidates many operations behind one endpoint and lets clients select fields/nested relationships. This widens the evaluation surface compared with fixed-response REST APIs.

### 23.1. Specific Questions

- Does the API separate `query`, `mutation`, and `subscription` operations?
- Does each **resolver** evaluate object/action authorization, including nested fields?
- Viewing a parent object does not mean all child fields/objects are permitted.
- Are query depth, breadth, aliases, complexity, pagination, and execution cost bounded?
- Can input queries trigger N+1 DB calls or fan-out to providers?
- Does introspection/schema discovery align with environment/use-case policies?
- Do batching/persisted queries enforce limits, auditing, and authorization?
- Can error extensions leak stack traces, resolver paths, schemas, or private fields?
- Can federated schemas/gateways cross tenant boundaries at downstream services?
- Do subscriptions enforce permissions both at subscribe time and when emitting events?
- Is client authentication distinguished from per-resolver object-level permissions?

### 23.2. Object-Level Authz Example

```graphql
query {
  report(id: "report-A") {
    status
    customer {
      email
    }
  }
}
```

Even when callers may view report status, they may lack permission to read `customer.email`. Reviews must require **field-level policies at resolvers and data access**, rather than relying on regular UI queries omitting that field.

### 23.3. Deep Nesting and DoS

A deeply nested GraphQL query can trigger numerous DB/service calls. Design review requires budget/cost models, maximum nesting/pagination, concurrency limits, timeouts, and per-tenant/client resource isolation. Disabling introspection reduces schema discovery in some contexts, yet **does not replace authorization or query-cost controls**.

## 24. gRPC, WebSockets, and Streaming APIs

### 24.1. gRPC

Reviews must verify:

- Identity and authorization metadata on every RPC, not just initial connections.
- mTLS/peer identity where used, combined with method-level/resource-level policies.
- Unary vs. streaming: what permissions govern each stream, and can streams continue post-revocation?
- Protobuf schema evolution, defaults, unknown fields, and enum handling.
- Message sizes, stream limits, deadlines, cancellation, and backpressure.
- Whether error mappings expose metadata/sensitive info.
- Whether reflection services follow proper exposure policies.
- Whether client/server interceptors genuinely execute on all protected methods.
- Retry semantics aligned with idempotency and deadlines.

An authenticated gRPC channel does not automatically grant subsequent RPCs access to every tenant.

### 24.2. WebSocket and Server-Sent Events

A successful handshake is **session admission**, not unlimited permission across all messages/topics.

Requirements must specify:

- Who can subscribe/publish to which topic?
- Is resource scope checked on each incoming command and each emitted event?
- Are tenant/channel IDs inside messages verified server-side?
- How are permission changes handled during long-lived connections?
- Are message sizes, frequencies, fan-out, and buffers bounded?
- What are reconnection and token expiration/rotation semantics?
- Is cross-tenant event leakage prevented on shared brokers?

### 24.3. Async Event Schema Review

Events carrying confidential data require sufficient fields/provenance for consumers to verify origin and purpose while minimizing PII. A message queue is not a trusted authorization boundary merely because the broker runs inside the cluster.

## 25. OpenAPI: Specifying Contracts for Review and Testing

A machine-readable contract helps reviewers and QA clearly inspect entry points, HTTP semantics, authentication schemes, bodies/responses, and status/error semantics. However, OpenAPI cannot fully express object-level business policies; supplement it with requirement IDs, policy matrices, and acceptance tests.

### 25.1. Abbreviated OpenAPI Example for Report Export

```yaml
openapi: 3.1.0
info:
  title: Transfer Reporting API (training example)
  version: "1.0.0"
servers:
  - url: https://api.example.invalid

security:
  - bearerAuth: []

paths:
  /v1/reports/{reportId}/exports:
    post:
      operationId: requestReportExport
      summary: Request a tenant-scoped report export
      description: >
        Requires REPORT_EXPORT permission for this report,
        trusted tenant membership, purpose approval and
        additional session assurance where policy requires.
        Actual authorization is enforced by the service and worker.
      parameters:
        - in: path
          name: reportId
          required: true
          schema:
            type: string
            format: uuid
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 12
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [format, purpose]
              properties:
                format:
                  type: string
                  enum: [csv, json]
                purpose:
                  type: string
                  enum: [reconciliation, audit]
      responses:
        "202":
          description: Accepted, not yet completed
          content:
            application/json:
              schema:
                type: object
                additionalProperties: false
                required: [jobId, status]
                properties:
                  jobId:
                    type: string
                    format: uuid
                  status:
                    type: string
                    enum: [QUEUED]
        "400":
          description: Invalid request
        "401":
          description: Authentication required or invalid
        "403":
          description: Authorization denied
        "404":
          description: Report not found or hidden by policy
        "409":
          description: Conflicting state or idempotency request
        "429":
          description: Rate limit exceeded
        "503":
          description: Dependency unavailable; safe failure

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
```

This is an **illustrative API contract** using a fictional domain, not a production configuration. `bearerFormat: JWT` is descriptive only; the resource server must still validate actual tokens and make authorization decisions. The `purpose` enum from the client indicates only the requested purpose, not proof that the purpose is approved.

### 25.2. What OpenAPI Does Not Prove on Its Own

- Whether tokens have valid issuer/audience/expiry/signature.
- Whether resources belong to the right tenant, owner, purpose, and state.
- Whether idempotency keys are stored/checked atomically.
- Whether revoked permissions affect workers and tickets.
- Whether generated files are protected in object storage.
- Whether error bodies leak data through implementation defects.
- Whether legacy endpoints share equivalent behavior.
- Whether the contract matches the running build/policy revision.

Reviews must convert contract descriptions into **requirements and evidence plans**, rather than merely running linters.

### 25.3. Contract Review Checklist

- [ ] Unique operation IDs, clear owners, and data classifications?
- [ ] Valid authentication schemes and public routes intentionally marked?
- [ ] Every operation linked to an authorization requirement ID?
- [ ] Request schemas enforce bounds, allowed fields, and unknown-field behavior?
- [ ] Responses include only action-permitted fields?
- [ ] Async/idempotency/retry/error semantics specified when side effects exist?
- [ ] Rate limiting/cost bounds defined for expensive paths?
- [ ] Deprecation/versioning and backward-compatibility policies defined?
- [ ] Alternate paths, workers/webhooks/object access mapped?
- [ ] Acceptance tests defined for misuse and dependency failures?

## 26. Security Design Review Workflow for APIs

Risk- and evidence-based workflow:

```mermaid
flowchart TD
    I["API Proposal / Change"] --> S["Scope + Risk Triage"]
    S --> D["API Inventory + DFD + Actors"]
    D --> T["Threat / Abuse Scenarios"]
    T --> C["Review Contract, Auth, Data, State, Failure"]
    C --> G{"Blocking design gap?"}
    G -->|"Yes"| F["Finding + Re-design + Re-review"]
    F --> C
    G -->|"No"| A["Approval with Scope & Assumptions"]
    A --> P["Implementation + Tests"]
    P --> V["Build/Runtime Verification"]
    V --> E["Evidence + Residual Risk Decision"]
    E -. "Change trigger" .-> I
```

### 26.1. Stage 1 — Intake and Triage

Inputs should include:

- API owner and business use case.
- Users/workloads/third parties.
- Assets, data classifications, and operation list.
- Proposed OpenAPI/AsyncAPI/GraphQL/gRPC schemas.
- Existing threat models/architectures if available.
- New trust boundaries and dependencies.
- Security-relevant changes compared with the current version.
- Impact level and release schedule.
- Existing security requirements, risk owners, and exceptions.

Triage risk by exposure, impact, novelty, and uncertainty—not primarily by LOC or endpoint counts.

### 26.2. Stage 2 — Review Plausible Attacks

For each operation, ask:

1. Who is allowed and **who is not**?
2. Which resource, and which owner/tenant?
3. What if the client alters ID, action, role, amount, or source/destination?
4. What if callers bypass the gateway via internal ports, storage URLs, or workers?
5. What if an access token is exposed or credentials are revoked?
6. What if requests repeat, arrive concurrently, or arrive out of order?
7. What if callbacks are forged, delayed, or duplicated?
8. What if requests are huge, deeply nested, or trigger expensive queries?
9. What if dependencies fail mid-state-transition?
10. What if logs/caches/errors/responses leak data?

### 26.3. Stage 3 — Review Controls and Trade-Offs

Controls must address root causes; never substitute rate limiting for authorization, TLS for webhook authenticity, or hidden UI buttons for function-level permissions.

### 26.4. Stage 4 — Design Review Conclusion

Statuses can be categorized as:

- **Approved for implementation:** design has sufficient basis and required controls/tests are clear.
- **Approved with conditions:** mandatory actions/verification gates remain prior to release.
- **Needs changes:** blocking findings require design revision.
- **Insufficient information:** missing data flows/resource models/policies/sources.
- **Risk exception:** an authorized authority accepts a scoped, time-bounded gap.

A design reviewer does not replace the risk owner in accepting exceptions; design approval does not automatically clear release gates.

## 27. Review Findings: Writing Actionable Issues

An effective finding contains:

| Attribute | Content |
| --- | --- |
| Finding ID | Identifier and link to API/review |
| Affected operations | Paths, methods, gRPC/GraphQL fields, versions |
| Threat scenario | Actor, preconditions, misuse path |
| Violated requirement | Security invariant/control objective |
| Consequence | Confidentiality/integrity/availability/privacy/business |
| Exposure/likelihood | Internet/partner/internal, prerequisites |
| Severity and priority | Methodology + rationale |
| Proposed treatment | Design changes/compensating controls |
| Owner | Service/data/security/risk owner |
| Verification | Tests, evidence, pass criteria |
| State | Open, redesign, ready-for-retest, closed, accepted |
| Limits | Unexamined paths/regions/versions |

### 27.1. Example BOLA Finding

> **API-FIND-001 — Blocking:** `GET /v1/reports/{reportId}` is planned to check only the `REPORT_VIEW` role without verifying report tenant/ownership. A Tenant A subject can request Report B if they guess the ID. Affected requirement: `AUTHZ-TEN-001`. Requires server-side policy by subject/resource/action, tenant-bound queries, and checks on direct export/storage/worker paths. Verification requires a valid Tenant A token, an actually existing Report B, and checks for denial/no disclosure.

### 27.2. Risk-Based Finding Severity

An object-level leak can have high impact when data is PII/financial, yet population, exposure, and attacker prerequisites must be weighed. Never assign severity mechanically by category name alone. An "API without HTTPS" carries different risks across environments, yet must be described candidly.

### 27.3. Closing Findings vs. Explaining Them Away

"Added `@PreAuthorize`" or "Gateway has a policy" cannot close a finding if resource/tenant checks or bypass paths remain untested. Close findings only with mitigation evidence, tests, and matching build/policy scope.

## 28. Risk → Requirement → Control → Evidence Matrix

| Risk ID | Security Requirement | Design Control | Verification / Evidence |
| --- | --- | --- | --- |
| API-R01 BOLA | Users read only entitled objects | Object authorization and tenant queries | Token A → Object B negative test |
| API-R02 BFLA | Each protected action needs distinct permission | Action-level policy, admin restrictions | Viewer calling approve/role-change denied |
| API-R03 SoD | Makers cannot self-approve | Maker–checker relationship/state | Self-approve and state-transition tests |
| API-R04 Double payment | One logical payment per intent | Scoped idempotency, outbox, reconcile | Concurrent/retry/provider timeout tests |
| API-R05 Fake webhook | Accept only authentic events matching state | Signature/HMAC, timestamp, replay check | Invalid/tampered/duplicate webhook tests |
| API-R06 Excessive PII | Return only purpose-appropriate fields | DTO/projection/field policy | Sensitive-field response tests |
| API-R07 Service lateral movement | Workloads cannot call out-of-scope actions | Workload IAM, mTLS, authorization | Wrong service identity/permission tests |
| API-R08 Direct download bypass | Files downloadable only within authorized scope | Ticket binding, expiry, object ACL | Cross-user URL, expired/revoked tests |
| API-R09 SSRF | Block calls to prohibited destinations | Destination/effective IP + egress policy | Redirect/DNS/private-IP tests |
| API-R10 Resource exhaustion | Bound costs per tenant/client | Quotas/rate/size/depth/backpressure | Burst/oversize/deep-query tests |
| API-R11 Stale token | Permission changes enforced within bounds | Short lifetime/revocation/revalidation | Role-change latency test |
| API-R12 Fail-open PDP | Never permit when unable to verify | Safe failure/restricted mode | Policy outage/timeout tests |
| API-R13 Version bypass | Supported versions enforce equivalent policy | Version inventory/deprecation | v1/v2/legacy path matrix |
| API-R14 Secret disclosure | Exclude secrets from APIs/logs | Secure credential handling/redaction | Log/trace/response inspection |
| API-R15 Gateway/backend mismatch | Backends never skip policy | Service/resource PEP + config trace | Direct backend/worker test |
| API-R16 Over-posting | Clients cannot edit privileged fields | Allowlisted input DTO + state logic | Inject `isAdmin`/`status`/`tenantId` |
| API-R17 Audit gap | Decisions and side effects are traceable | Decision + enforcement telemetry | Correlated event verification |
| API-R18 Schema drift | Runtime matches approved contract | Contract tests/runtime version mapping | Diff against deployed spec |

The matrix must maintain stable traceability IDs. One API operation can map to multiple risks; one risk can require multiple controls. **Coverage must be evaluated by paths, data classes, and actors**, not by table row counts.

## 29. Positive, Negative, Abuse, and Failure Test Matrix

Design reviews should define test oracles **before implementation**, enabling QA and devs to prove controls.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| API-T01 | Valid tenant/permission user accesses assigned report | Permit, accurate fields |
| API-T02 | Valid Tenant A token reads existing Tenant B report | Deny, no data/metadata disclosed |
| API-T03 | View-only user invokes export/approve | Deny, no job/side effect |
| API-T04 | Expired/wrong-issuer/wrong-audience/bad-signature token | Authentication reject |
| API-T05 | Valid token but disabled/revoked subject | Denied within policy bounds |
| API-T06 | Client injects `tenantId`, `isAdmin`, `approved` in body | No privilege escalation/state mutation |
| API-T07 | Batch contains out-of-scope record | All-or-nothing/partial per policy, no leak |
| API-T08 | External client calls direct internal/admin route | Blocked at boundary |
| API-T09 | GET report count/search with wrong tenant filter | No totals/records leaked |
| API-T10 | Export URL used by another identity | Denied per binding policy |
| API-T11 | URL expired or permissions revoked | Behavior matches policy with evidence |
| API-T12 | Job replayed or tenant tampered in message | Worker rejects or deduplicates |
| API-T13 | Invalid webhook signature/timestamp | Reject, no state update |
| API-T14 | Valid webhook but duplicate/out-of-order | Idempotent/state-safe |
| API-T15 | Concurrent retries on POST execute | Single logical payment |
| API-T16 | Provider times out after accepting request | UNKNOWN/reconcile, no blind duplicate |
| API-T17 | Maker attempts self-approval | Deny, state unchanged |
| API-T18 | Amount modified after approval | Re-approval/deny before execute |
| API-T19 | PDP unavailable | No unsafe permit |
| API-T20 | Proxy/gateway policy diverges from service | No bypass of resource policy |
| API-T21 | Oversized request body/file/pageSize | Bounded/rejected, availability maintained |
| API-T22 | Query depth/GraphQL cost exceeds policy | Rejected/limited, no resource exhaustion |
| API-T23 | Outbound URL targets private IP/redirect | No SSRF |
| API-T24 | Cookie-authenticated request from disallowed origin | CSRF/CORS behavior matches threat model |
| API-T25 | Wrong client cert or TLS hostname | No insecure fallback |
| API-T26 | Error bodies/logs on invalid input | No secrets, stack traces/PII |
| API-T27 | Role changes during long-lived session | Enforced/re-evaluated within bounds |
| API-T28 | Divergent multi-region policy versions | Drift detected, no unsafe permit |
| API-T29 | Worker crashes after object creation | No partial/unauthorized export published |
| API-T30 | Unauthorized GraphQL nested field | Field-level deny/redaction per contract |
| API-T31 | gRPC stream continues after revocation | Behavior matches session/revalidation policy |
| API-T32 | Legacy v1 API shares same resource | Does not bypass v2 security requirements |

### 29.1. Test Oracles and Setup Validity

A test asserting "Tenant B cannot read Report A" is meaningful only if:

- Identity B is properly authenticated with a valid token.
- Report A actually exists.
- B holds the same function-level role yet lacks specific resource entitlement.
- The request reaches the right path without failing authn beforehand.
- Outputs leak neither report data nor side effects.
- The test runs against the exact build/config/policy version.

If the test uses an expired token or nonexistent report, a `401`/`404` response **does not prove object-level authorization**.

### 29.2. Assert No Side Effects

For denied requests, inspect database state, queues, object storage, outbound provider calls, and audit traces. Returning `403` after already enqueueing an export or sending a payment is still a defect.

### 29.3. Failure Injection

KMS/IdP/PDP/broker/database/provider outages must never silently introduce weak fallbacks. Reviews must define safe-failure windows, retries, timeouts, and observability for drift/degraded behavior. Never use live production payments for test scenarios when safe sandboxes/fixtures exist.

## 30. YAML: Sample API Design Review Record

The template below is an **educational evidence manifest**, not a live review or automatically effective configuration.

```yaml
api_design_review:
  review_id: "API-REVIEW-DEMO-005"
  service: "transfer-platform"
  module: "SECURITY_SECURITY_ASSURANCE"
  owner: "<api-owner>"
  security_reviewer: "<reviewer-reference>"
  risk_owner: "<risk-owner-reference>"
  review_status: "draft"
  scope:
    environment: "<target-environment>"
    region: "<region>"
    api_revisions:
      - "<openapi-revision>"
    operations:
      - "POST /v1/reports/{reportId}/exports"
      - "GET /v1/exports/{jobId}"
      - "POST /v1/transfers/{transferId}/approve"
      - "POST /v1/transfers/{transferId}/execute"
    alternative_paths:
      - "export-worker-consumer"
      - "object-download-ticket"
      - "payment-provider-webhook"
    data_classification:
      - "confidential-financial"
      - "personal-data"
  assumptions:
    - "Identity provider issues audience-bound tokens"
    - "Resource tenant metadata is server-side authoritative"
  reviewed_artifacts:
    - type: "openapi"
      version: "<version>"
      link: "<protected-reference>"
    - type: "data-flow-diagram"
      version: "<version>"
      link: "<protected-reference>"
    - type: "threat-model"
      version: "<version>"
      link: "<protected-reference>"
    - type: "authorization-matrix"
      version: "<version>"
      link: "<protected-reference>"
  risk_controls:
    - risk_id: "API-R01"
      requirement_id: "AUTHZ-TEN-001"
      planned_control:
        - "resource-level-authorization"
        - "tenant-scoped-data-access"
      planned_verification:
        - "API-T02"
        - "API-T08"
      evidence_status: "pending"
    - risk_id: "API-R04"
      requirement_id: "API-IDEMP-001"
      planned_control:
        - "scoped-idempotency"
        - "outbox-reconciliation"
      planned_verification:
        - "API-T15"
        - "API-T16"
      evidence_status: "pending"
  findings:
    - id: "API-FIND-001"
      severity: "high"
      operation: "GET /v1/reports/{reportId}"
      issue: "Missing tenant/object authorization"
      state: "open"
      owner: "<remediation-owner>"
      retest_ref: null
  review_decision:
    state: "needs-changes"
    approval_date: null
    conditions_before_release:
      - "Close API-FIND-001 and test alternative paths"
      - "Verify authz and idempotency on deployed build"
    exceptions: []
    residual_risk: "<assessment-pending>"
  evidence_provenance:
    collected_at: "<UTC-time>"
    source: "<design-repo-and-review-system>"
    artifact_digest: "<digest-or-managed-integrity-ref>"
    retention_policy: "<retention-reference>"
  re_review_triggers:
    - "New API operation, tenant boundary or data field"
    - "New vendor callback or authentication mode"
    - "Authorization, idempotency or state-machine change"
    - "Security finding, incident or policy update"
```

### 30.1. How to Make the Template Verifiable

In real projects, replace placeholders with safe IDs/links and add:

- Test reports with commands, preconditions, and actual results.
- Build/image digests and deployed environments.
- Runtime gateway/PEP policy versions.
- Evidence of access enforcement and side effects.
- Finding closures with retests and owner approvals.
- Scope/exclusions and privacy-safe artifact handling.

**Never record raw keys, credentials, access tokens, PII, or full customer payloads in manifests.**

## 31. Claim–Argument–Evidence for API Security Design

Example claim:

> **CLAIM-API-AUTHZ:** The report export API protects data by tenant/resource/action and no reviewed path permits exports outside authorized scope.

**Argument:**

1. API catalog lists ingress, report API, worker, and download paths.
2. Resource/tenant metadata originates from trusted server-side sources.
3. Identity is verified before authorization.
4. Service enforces action, tenant/owner/field policies.
5. Worker verifies trusted job context and reauthorization conditions.
6. Object storage restricts download scope/expiry.
7. Negative tests cover valid cross-tenant tokens, role-only access, direct URLs, revoked tickets, and replays.
8. Decision and enforcement telemetry reconcile with resource state.

**Planned evidence at design stage:** approved API contract, DFD, policy matrix, risk/abuse-case mapping, and test design.

**Actual evidence for runtime conclusions:** code/config reviews, integration/security tests, gateway/storage/worker settings, build/deployment references, and runtime logs/retests.

**Assumptions:** complete API inventory, trusted identity source, no undeclared bypass routes.

**Limitations:** legacy endpoints or provider behaviors may remain untested; do not overgeneralize conclusions beyond scope.

### 31.1. Distinguishing Assurance Levels

| Level | What Actually Exists | What Cannot Be Claimed |
| --- | --- | --- |
| Proposed | API concept and initial risks | Controls are operating |
| Reviewed design | Contract, DFD, requirements, and review | Runtime is secure |
| Implemented | Code/config developed | Failure/bypass paths tested |
| Tested in scope | Tests on stated build and environment | All paths/tenants/regions are safe |
| Operating evidence | Runtime configs/logs and periodic checks | Zero residual risk |
| Accepted exception | Gap with risk owner/scope/expiry | Control passes and finding is gone |

A solid review approval documents **pre-release conditions** and post-implementation verification duties.

## 32. Case Study: Reviewing APIs for a Multi-Tenant Money Transfer Platform

### 32.1. Proposed Design

System components:

- Browser/mobile clients and reconciliation staff.
- Java/Spring Boot Transfer API.
- PostgreSQL and Redis cache.
- Kafka/RabbitMQ-like broker for export/payment jobs.
- Payment provider accepting execute requests and sending callbacks.
- Object storage holding exported reports.
- Identity provider and policy service.
- API gateway, service mesh, and central auditing.

The engineering team plans to add:

- `POST /v1/reports/{reportId}/exports`: initiate export.
- `GET /v1/exports/{jobId}`: check status.
- `GET /v1/exports/{jobId}/download`: download ticket.
- `POST /v1/transfers/{id}/approve`: approve transfer.
- `POST /v1/transfers/{id}/execute`: send payment.
- `POST /v1/webhooks/payments`: provider callback.

### 32.2. Initial Findings

| Finding | Hazard | Review Decision |
| --- | --- | --- |
| F-01 Gateway checks only `REPORT_EXPORT` role | Cross-tenant export via report ID | Blocking |
| F-02 Worker trusts `tenantId` in message | Confused deputy/foreign tenant | Blocking |
| F-03 Download ticket lacks clear actor/expiry binding | URL replay/copying | Blocking |
| F-04 Payment execute lacks idempotency scope | Duplicate payments | Blocking |
| F-05 Callback relies solely on IP allowlist | Spoofed/replayed events if source uncertain | Needs redesign |
| F-06 Export returns full customer details | Excessive data disclosure | Requires classification/field policy |
| F-07 Missing policy for PDP timeouts | Fail-open/availability ambiguity | Blocking |
| F-08 Legacy version has direct report download | Authorization bypass | Scope investigation required |

### 32.3. Revised Architecture After Review

```mermaid
flowchart TD
    CLIENT["Client / Employee"] --> G["Gateway: credential checks"]
    G --> API["Transfer API: resource/action policy"]
    API --> PDP["Policy Engine + trusted attributes"]
    API --> DB[("Tenant-bound queries")]
    API --> OUT["Transactional outbox"]
    OUT --> Q["Authenticated broker"]
    Q --> W["Worker: scoped identity + job authorization"]
    W --> ST["Object storage: private objects"]
    W --> PP["Provider with idempotency and reconciliation"]
    PP --> WH["Signed webhook + replay checks"]
    WH --> API
    API --> AUD["Decision + enforcement audit"]
    W --> AUD
```

**Corresponding control design:**

1. Tenant/owner/role/field-level policies in the service; tenant-bound database queries.
2. Job envelopes carry authorized scope and integrity, with clear producer/consumer identities.
3. Worker rechecks at execution per contract; never trusts self-asserted tenants.
4. Private storage and download tickets enforce subject/resource/expiry/risk semantics.
5. Exports include only approved fields, policy purpose, and data retention.
6. Atomic state transitions, idempotency/reconciliation with the provider.
7. Callback signature/timestamp/delivery IDs paired with business-state validation.
8. Safe failure for sensitive operations when IdP/PDP cannot verify.
9. Negative/failure/concurrency tests and release provenance.
10. Version inventory/retirement plan for legacy routes.

### 32.4. Representative Abuse Scenario

An employee in Tenant A is authorized to export Tenant A data. They swap `reportId` to an ID owned by Tenant B. The gateway confirms a valid token and `REPORT_EXPORT` role; if the API simply enqueues the job without checking report tenant ownership, the worker can export B's data.

**Blocked at two points:**

- The API enqueues only after authorization by report/tenant/action.
- The worker verifies job context and resource scope, refusing out-of-scope payloads.

Files remain private, and download tickets verify the caller. If the worker fails while the export job stays pending, the system never opens a bypass path to finish it.

### 32.5. Payment Retry Scenario

A client executes a transfer; the provider receives the request, yet the response times out. The API assumes failure and submits a new command.

Design review requires:

- Idempotency key bound to transfer, tenant, operation, payload, and provider contract.
- DB state transitions with sound transaction/locking strategies.
- At-least-once outbox/worker paired with logical idempotency.
- Provider lookup/reconciliation when outcome is unknown.
- Audit fields: original intent, external ref, retry sequence, outcome.
- Failure tests for provider timeouts, duplicate callbacks, and worker crashes.

### 32.6. Review Decision

While F-01 through F-04 remain open, the design outcome is **NEEDS CHANGES**—never approve release merely for deadlines. Work can continue on other components, yet sensitive APIs must have approved controls/acceptance evidence prior to release.

### 32.7. Evidence to Close Findings

- Updated DFD, authorization matrix, and contract revision.
- Policy owner approvals and traceability IDs.
- Tests using valid tokens/real resources/cross-tenant contexts.
- Worker forged/replayed job tests and no-side-effect assertions.
- Concurrent execution, provider timeout, and callback tamper/replay tests.
- Direct storage URL/revocation tests and data minimization inspection.
- CI reports, image digests, and deployed configuration/policy versions.
- Runtime decision/enforcement logs with provenance.
- Explicit limitations: untested legacy paths or provider behavior.
- Residual risk owners and plans where not everything is mitigated.

## 33. Evidence Packages and Evidence Quality

Do not collect a stack of screenshots and call it assurance. An evidence package should include:

| Artifact | Used to Prove | Does Not Prove on Its Own |
| --- | --- | --- |
| API contract | Declared operations/schemas/auth schemes | Runtime enforcement |
| DFD and trust-boundary review | Designed paths/trust assumptions | Complete real-world inventory |
| Threat/abuse-case mapping | Examined risks and requirements | All vulnerabilities found |
| Authorization matrix | Approved rules | Correct API/worker enforcement |
| Design decisions/ADRs | Trade-offs and owners | Config/build deployed |
| Code review | Implementation inspected | No runtime bypasses |
| Negative/failure tests | Tested behavior within scope | All inputs/situations |
| Gateway/IAM/storage exports | Configured policies | All data copies protected |
| Runtime traces | Actual behavior in period | All times/regions |
| Vendor assurance | Provider control scope | Custom tenant policies |
| Incident/finding records | Gap/remediation/retest history | Current controls pass automatically |

### 33.1. Metadata for Evidence

Evidence ID, claim/control ID, service, environment, region, protocol, operation, actor/tenant, tested build, API/policy/config version, collected-at UTC, source/collector, method, result, exclusions, integrity/provenance, and reviewer/owner.

### 33.2. Evidence Freshness

Changes to API versions, auth policies, data schemas, gateways, workers, providers, or trust boundaries can invalidate prior evidence. Design reviews must define **re-evaluation triggers**, not solely quarterly schedules.

### 33.3. Evidence Confidentiality

Logs and test reports can reveal authorization topology, identifiers, PII, or secrets. Store them in access-controlled repositories using synthetic test data, redaction, and appropriate retention; never turn security verification into a data leak path.

## 34. Design Effectiveness vs. Operating Effectiveness

### 34.1. Design Effectiveness

Evaluates whether the architecture **if implemented properly** can meet objectives:

- Complete inventory of entry points and trust boundaries.
- Clear identity, tenant, action, resource, and ownership.
- Controls suited to threat scenarios.
- Authn/authz enforcement without obvious bypasses.
- Data minimization, SSRF, webhooks, quotas, state/idempotency addressed.
- Failure/revocation/backward compatibility designed.
- Adequate testability and auditability.
- Clear owners, exception semantics, and release gates.

### 34.2. Operating Effectiveness

Requires evidence of system operation over a period:

- Deployed image/build and matching contract/policy versions.
- Runtime gateway/service/storage/worker configurations.
- Authorization tests with valid actors/resources, including direct paths.
- Negative/failure/concurrency results in stated environments.
- Audit decisions + actual enforcement and data state.
- Access/secret/certificate reviews, provider integration tests.
- Drift monitoring, incident handling, findings/remediation/retests.

### 34.3. Do Not Over-Infer

OpenAPI documenting `403` does not prove the backend returns `403`; a service returning `403` does not prove a worker did not enqueue a job. Design review provides **evidence of design and requirements for follow-up checks**, not final runtime assurance claims.

## 35. Metrics for an API Design Review Program

| Metric | What It Measures | Limitations |
| --- | --- | --- |
| % of exposed APIs with inventory/owner | Visibility | Shadow/legacy APIs may be missing |
| % of high-risk API changes design-reviewed | Governance coverage | Perfunctory approvals lack quality |
| % of protected operations with resource/action policy | Requirements coverage | Documented policy may not be enforced |
| % of APIs with DFD and data classification | Threat/asset coverage | DFDs may be outdated |
| % of abuse cases mapped to controls/tests | Test planning | Metric does not verify test accuracy |
| % of high-risk findings closed with retest | Remediation validity | Retests must use valid actors/resources |
| % of API versions with deprecation/owner | Lifecycle | Does not prove legacy routes are gone |
| PEP/alternate-path coverage | Enforcement completeness | Must verify direct DB/worker/storage |
| Revocation latency by action | Session/workload controls | Must account for multi-region/caches |
| Retry/duplicate-payment incidents | Business integrity | Low reports do not guarantee zero defects |
| API quota/cost limit violations | Abuse/resilience | May include legitimate bursts |
| Evidence freshness and build alignment | Assurance quality | Fresh evidence with wrong scope remains weak |
| Overdue exceptions | Residual risk | Accepted risk does not equal passing control |
| Production incidents from API design gaps | Feedback loop | Attribution and reporting bias |

### 35.1. Defining the Denominator

```text
High-risk API Design Review Coverage =
  High-risk API changes with completed,
  appropriately scoped design reviews
  ------------------------------------------
  All identified high-risk API changes
```

Excluding direct commits, legacy APIs, or unregistered webhooks from the denominator artificially inflates the metric.

### 35.2. Metrics Must Not Be the Sole Goal

"100% APIs have Swagger," "0 findings," and "100% auth enabled" can all reflect checkbox compliance. Combine coverage with sample quality, negative tests, escaped defects, and monitoring.

## 36. Roles & Responsibilities in API Reviews

| Role | Responsibility |
| --- | --- |
| **API/Product Owner** | Business semantics, actor/action/resource, version lifecycle |
| **Security Architect/AppSec** | Threat model, trust boundaries, review findings, and controls |
| **Identity/IAM Owner** | Token/client/workload identities, access governance |
| **Data/Privacy Owner** | Classification, purpose, field-level access, and retention |
| **Platform/Gateway Team** | TLS termination, routing, rate limits, policy delivery |
| **Application Engineering** | Service-level authz, data-layer scoping, state logic, implementation |
| **SRE/Operations** | Failure behavior, observability, rollout/rollback, and runtime evidence |
| **QA/Security Testing** | Negative/failure/concurrency test strategies and oracles |
| **Vendor/Integration Owner** | Webhooks, provider tokens, limits, and shared responsibility |
| **Risk Owner** | Accepting scoped/time-bounded exceptions, residual-risk decisions |
| **Independent Assessor/Audit** | Reviewing evidence and design/operating effectiveness within scope |

Ensure **appropriately skilled reviewers** and independent challenge for critical changes. Do not treat raw approval click counts as sufficient assurance.

## 37. Common Mistakes When Reviewing APIs

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reviewing only OpenAPI syntax | Misses tenant/state/side effects | Review semantics and abuse cases |
| Having JWT treated as full authorization | BOLA/BFLA | Subject–action–resource policies |
| Treating CORS as authz | Non-browser clients bypass | Real authentication/authorization |
| Trusting client `X-Tenant-ID` | Cross-tenant access | Server-side trusted attributes |
| Hiding Approve button in UI | Direct API remains callable | Server action-level permissions |
| Gateway auth only | Worker/storage/internal bypass | Multi-layer enforcement and path inventory |
| Using GET for state changes | CSRF, caching/prefetch side effects | Safe method semantics |
| Ignoring old API versions | Legacy bypass | Version audits/migrations |
| HTTP 403 treated as proof | Side effects may already have occurred | Resource-state assertions |
| Negative tests missing valid tokens | Authn failure masks authz gaps | Proper preconditions |
| Returning full entity then hiding fields | Excessive data exposure | DTO/data minimization |
| Letting clients update `approved`/`isAdmin` | Mass assignment | Allowlisted fields/action controls |
| Retrying every timeout | Duplicate payments | Idempotency + reconciliation |
| Ignoring queue replays | Duplicate/unauthorized worker effects | Scoped job identities and deduplication |
| Allowlisting webhook IPs only | Spoofed/replayed provider events | Authenticated payloads + replay controls |
| Relying on TLS for webhook authenticity | Endpoint security does not prove sender | Signature/HMAC/mTLS per contract |
| Treating `https://` prefix as SSRF-safe | Redirect/DNS/private network attacks | Destination + egress rules |
| Unlimited GraphQL query costs | Resource exhaustion | Cost/depth/complexity budgets |
| Treating disabled introspection as enough | Fails to fix resolver BOLA | Per-field/resource authorization |
| gRPC channel identity granted full trust | Unauthorized RPC actions | Method/resource policies |
| Rate limiting in place of authz | Low-rate unauthorized requests still leak | Always deny unauthorized access |
| Logging raw tokens/payloads for debugging | Creates new disclosure paths | Minimal, protected audit metadata |
| Equating design approval with runtime verified | Overstated assurance claims | Build/config/test/runtime traces |
| "Emergency" bypassing all gates | Hotfixes introduce control bypasses | Minimum checks, owners, post-reviews |
| Counting reviewed APIs only | Coverage can be misleading | Inventory + sample quality + tests |

## 38. Comprehensive Reviewer Checklist

### 38.1. Scope and Design Artifacts

- [ ] API entry points, versions, protocols, consumers, and owners inventoried?
- [ ] Public, partner, internal, admin, async, and legacy routes examined?
- [ ] Data classes, resource owners/tenants, and business objectives identified?
- [ ] DFDs/trust boundaries cover gateway, service, data, queue, storage, and vendors?
- [ ] Threat scenarios/abuse cases specify actors, preconditions, and impacts?
- [ ] Security requirement IDs and exception references clear?
- [ ] Reviewers/owners/risk authority proportionate to risk level?

### 38.2. Authentication and Authorization

- [ ] Correct token type, issuer, audience, signature, expiry, and trust?
- [ ] Human/workload/client identities have lifecycles and permission scopes?
- [ ] Server-side object/action/tenant/relationship checks designed?
- [ ] Client-asserted `tenantId`/roles/owners never trusted?
- [ ] Field/purpose permissions and least privilege applied?
- [ ] Admin/support/delegation/emergency paths have scope, expiry, and auditing?
- [ ] Authorization enforced before side effects?
- [ ] Direct API, worker, broker, storage, GraphQL/gRPC, and streaming paths cannot bypass?
- [ ] Revocation, session/token caches, and stale policy behaviors defined?

### 38.3. Contracts, Data, and Business Workflows

- [ ] Methods, status codes, error contracts, and versioning semantically sound?
- [ ] Request schemas constrain size, types, enums, nesting depth, and allowed fields?
- [ ] No unaddressed mass assignment, injection, or SSRF paths?
- [ ] Responses and errors omit sensitive fields/metadata?
- [ ] Pagination/search/export/aggregations enforce tenant and cost restrictions?
- [ ] HTTP caching, CDNs, and download tickets properly scoped?
- [ ] State machines/SoD and concurrency invariants described?
- [ ] Idempotency, retries, timeouts, and UNKNOWN-provider states clear?
- [ ] Webhook signature/integrity/replay and key rotation designed?
- [ ] Async jobs have trusted producers, delegated scopes, and reauthorization when needed?

### 38.4. Availability, Privacy, and Operations

- [ ] TLS/trust/termination examined on relevant hops?
- [ ] Quotas/rate/depth/CPU/DB/provider cost controls aligned with risk?
- [ ] Fail-safe/restricted modes defined when IdP/PDP/broker/storage/providers fail?
- [ ] Logs minimize PII/secrets while supporting traceability?
- [ ] Audit decisions linked to enforcement and side effects?
- [ ] Rollout/rollback, feature flags, multi-region drift, and deprecation clear?
- [ ] Cloud/vendor shared responsibilities clearly delineated?

### 38.5. Evidence and Decisions

- [ ] Findings document ID, scenario, impact, severity, owner, remediation?
- [ ] Positive/negative/failure/concurrency acceptance tests defined?
- [ ] Negative tests use valid subjects and genuinely existing protected resources?
- [ ] Tests verify no unauthorized DB/queue/storage/provider effects?
- [ ] Evidence carries provenance, integrity, scope, build/config/policy versions?
- [ ] Review concludes on design without claiming runtime assurance?
- [ ] Pre-release conditions, exceptions, expiries, and residual-risk owners clear?
- [ ] Re-review triggers clear for API, data, identity, third-party, and threat changes?

Checklists are **reviewer aids**, not substitutes for threat modeling or rigorous assessment of a specific business domain.

## 39. Applied Exercises

**Exercise 1 — Scope.** An API is called "internal" by devs yet has a direct ingress address. Create an inventory, trust boundaries, identity requirements, and evidence to verify exposure.

**Exercise 2 — BOLA.** `GET /v1/reports/{id}` checks `REPORT_VIEW` without comparing resource tenant. Write a finding, remediation controls, and a negative test using a valid Tenant B token and existing Tenant A report.

**Exercise 3 — BFLA.** UI hides the approve button for regular users. Write an API security requirement blocking direct `POST /approve` and verifying state remains unchanged.

**Exercise 4 — GraphQL.** Users may view report status yet not `customer.email` via a nested resolver. Specify field-level policy, test queries, and masking/deny semantics.

**Exercise 5 — gRPC.** Service A has valid mTLS yet calls an admin method on Service B. Define identity evidence, method permissions, and tests for unauthorized workloads.

**Exercise 6 — WebSocket.** A session post-login is permitted to subscribe to Tenant A, then permissions are revoked. Design reauthorization triggers, event filtering, disconnect semantics, and tests.

**Exercise 7 — Mass assignment.** A money-transfer JSON API receives field `approved=true`. Design an allowlisted command DTO, state transitions, and negative tests.

**Exercise 8 — Idempotency.** Two execute requests arrive with the same key yet different amounts; define scope, conflict response, atomic processing, and concurrency evidence.

**Exercise 9 — Timeout.** A provider accepted a payment yet the response was lost. Design the UNKNOWN state, lookup/reconciliation, retry policy, and abuse/failure tests.

**Exercise 10 — Async authorization.** An export job runs 30 minutes after a user's permissions are revoked. Write requirements for delegated scope, recheck policy, TTL, worker identity, and no-side-effect evidence.

**Exercise 11 — Signed download.** A ticket is shared with another user and expires. Establish risks, binding, expiry/revocation policy, and a test matrix.

**Exercise 12 — SSRF.** A customer configures a webhook destination redirecting to a metadata endpoint. Design application validation and network egress controls, monitoring DNS/redirect behavior.

**Exercise 13 — Rate limiting.** An export API drives up KMS/provider costs. Propose per-tenant/client/action quotas, resource-cost accounting, backpressure, and observability.

**Exercise 14 — CSRF/CORS.** An SPA uses cookie-based authentication and cross-origin requests. Explain how CORS differs from CSRF/authz and design controls based on credential transport.

**Exercise 15 — OpenAPI.** Review a `POST /exports` spec missing authentication descriptions, body bounds, `429`, and idempotency. Add needed items and explain what still requires runtime verification.

**Exercise 16 — Privacy.** An API response contains email, full account number, and internal risk notes. Design data classification, field-level permissions, masking, and the response contract.

**Exercise 17 — Legacy version.** `/v2` enforces tenant authz while `/v1` is public. Build a version inventory, deprecation plan, release gate, and abuse tests.

**Exercise 18 — Claim–Argument–Evidence.** Draft an assurance claim for "every protected export is scoped by tenant and action," distinguishing design vs. operating evidence and limitations.

**Exercise 19 — Review findings.** A review uncovers forged webhooks and worker replays. Write two complete findings with scenario, severity rationale, owner, remediation, retest, and residual risk.

**Exercise 20 — Decision.** A new API has a threat model and contract review yet lacks runtime tests for direct object storage access. Select a design decision and write release conditions without overclaiming.

## 40. Conclusion

**API review** within **Security design review** systematically challenges design assumptions and decisions across **actors, API operations, protected resources, trust boundaries, authentication, authorization, data handling, workflow states, concurrency, integrations, and failure behaviors**. A syntactically valid contract, valid token, TLS-enabled gateway, or passing scanner does not prove an API secure. Pay particular attention to **BOLA/BFLA, tenant isolation, excessive data exposure, async confused deputy, duplicate side effects, callback authenticity, alternate access paths, and resource exhaustion**.

In **SECURITY_SECURITY_ASSURANCE**, credible conclusions link **risks/abuse cases → security objectives/requirements → API contracts and architectures → controls at enforcement boundaries → negative/failure/concurrency tests → evidence tied to builds, policies, and environments → findings/remediation and residual risk**. Design reviews establish the basis and conditions for implementation; execution verification and operational evidence are what support concluding that controls operate within the defined scope. Whenever operations, data fields, versions, trust boundaries, identities, or providers change, revisit the design and evidence to maintain continuous security assurance.
