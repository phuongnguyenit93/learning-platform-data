# Regulatory evidence: Compliance evidence for authorization systems

A system may have RBAC, ABAC, a policy engine, and audit logs, yet when an auditor asks **"Prove that an employee had access revoked on time, that role-grant policies were approved, and that tenant B data could not be viewed by tenant A during the assessment period,"** operations may still be unable to answer. The cause is usually not a total lack of security mechanisms, but a lack of **verifiable evidence** with scope, timestamps, provenance, and traceability back to control objectives.

**Regulatory evidence** in authorization is the set of records, system trails, and verification results used to prove that an authorization-related requirement was **designed and operated** according to control objectives. "Having logs" does not mean "proving the control." Evidence must answer **who, was permitted to do what, on which resources, under which policy, at what time, with whose approval, and what actually happened**.

This lesson belongs to the **Governance** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, connecting to the **subject – action – resource – context** model, authentication vs. authorization distinction, RBAC/ABAC, object- and tenant-level permissions, server-side enforcement, policy management, auditing, and BOLA/IDOR testing. It focuses on constructing evidence for legal, contractual, standards, and internal audit requirements; **it does not substitute for legal advice or an assessor's interpretation**.

Running example: a document-management SaaS for tenants A/B. `editor-A` may modify only tenant A documents they own that are unlocked; `tenant_admin-A` manages memberships in tenant A without inherently holding access to tenant B. The organization must prove these rights are designed, deployed, monitored, tested, and revoked per process.

## 1. Learning objectives and evidence scope

After this lesson, learners will be able to:

- Translate an access-governance requirement into a **control objective**, measurable criteria, and collectable evidence.
- Distinguish **design effectiveness** evidence from **operating effectiveness** evidence.
- Construct the link chain `request → subject → policy revision → decision → enforcement → action outcome` without assuming `Permit` means the business mutation committed.
- Collect lifecycle evidence: approvals, role grants, changes, periodic reviews, revocations, exceptions, and emergency access.
- Prove tenant boundaries, object-level authorization, and ABAC using tests and server-side logs.
- Protect integrity, provenance, confidentiality, retention, and reproducibility of records.
- Avoid flawed reporting: showing only UI screenshots, treating HTTP 403 counts as absolute proof, or sampling without knowing the population.

A strong **evidence package** is not about maximizing file count. It is the set of records **sufficient for an independent party to understand the requirement, reproduce the reasoning, and see the limits of conclusions**.

## 2. How evidence, controls, and requirements differ

| Concept | Meaning | Example |
| --- | --- | --- |
| **Requirement** | Obligation or expectation from law, contract, internal policy, or standard | "Only authorized persons may manage access permissions" |
| **Control objective** | Desired security outcome | Every added role has a valid request and properly authorized approval |
| **Control design** | Mechanism built to achieve the objective | Approval workflow, separation of duties, PDP/PEP, auditing |
| **Control operation** | Mechanism actually operating across the assessment period | 100 role-grant requests processed through approval workflow |
| **Evidence** | Records permitting verification of design and operation | Approved policy PRs, tickets, role-assigned logs, reconciliation samples |
| **Finding/exception** | Case failing or lacking sufficient proof | Role granted without approval, 2-day log gap |
| **Remediation** | Corrective action and re-verification | Revoke improper role, fix workflow, add regression test |

For example, a screenshot of a form showing an "Approve" button proves **the UI has a button**. It does not prove every grant must pass through approval, that approvers hold authority, or that a secondary API cannot bypass the workflow. To prove operation, link **the population of role changes** to **requests, approvals, and outcomes** within the defined window.

### 2.1. Design effectiveness vs. operating effectiveness

- **Design effectiveness:** Could the mechanism prevent/detect the risk if operating as described? Evidence: architecture diagrams, approval policies, server-side PEPs, role models, policy rules, test designs.
- **Operating effectiveness:** During the review period, did the mechanism operate consistently as designed? Evidence: role assign/revoke events, logs, review sign-offs, request samples, audit trails, per-run automation results.

Having a valid policy file **does not** prove that version deployed to every instance. One `deny` log **does not** prove paths emitting no logs are protected. Evidence must cover primary execution paths and data sources.

## 3. Mapping frameworks without confusing scope

Framework names are not a universal "tick-box sheet." Confirm which obligations apply to your system and assessment period, then map specific requirements against controls agreed with compliance/legal/customers.

| Common requirement source | Typical authorization topics | Helpful evidence groups |
| --- | --- | --- |
| Internal security policy | Least privilege, role owners, grant/revoke workflows | Role catalog, approval tickets, access reviews |
| SOC 2 within assessment scope | Logical access, changes, monitoring, operational accountability | Control narratives, policy revisions, in-period operating evidence |
| ISO/IEC 27001 and related controls | Identities, access rights, privileged access, logging, change management | Control mappings, reviews, risk treatments, logs, and minutes |
| PCI DSS if payment data is in scope | Access restriction, accounts, and access traceability | Data scope, access controls, and logs per applicable requirements |
| Data privacy regulations if applicable | Access control, security, data minimization, processing accountability | Data access registers, policies, incident evidence, retention |
| Customer contracts / tenant isolation demands | Customer data isolation | Architecture, BOLA tests, policies, cross-tenant test evidence |

These mappings are **directional**, never a claim that a single artifact satisfies a specific clause. Clause numbers, retention periods, sampling rules, system boundaries, and audit standards must be confirmed against **actual versions and commitments**. Never issue a "compliance certificate" from a passing test alone.

## 4. Building a control inventory and traceability chain

A **control inventory** catalogs controls with owners and links to evidence. Minimum fields:

- `controlId`, objective, mitigated risk, and corresponding framework/requirement.
- Scope: application, environment, tenant, or resource group.
- Operational owner and accountable approver.
- Control type: preventive, detective, corrective; manual or automated.
- Frequency: per-request, event-driven, periodic, or on-change.
- Evidence source, schema/version, timing, storage location, retention, read permissions.
- Verification tests, sample checks, coverage, and exception-handling workflow.

Example:

| Control ID | Objective | Design evidence | Operating evidence |
| --- | --- | --- | --- |
| `AUTH-C01` | Grant roles only with approval | JML workflow, SoD policy | Ticket + approval + role assignment event |
| `AUTH-C02` | Revoke roles within required window | Revocation policy, cache freshness | Revoke event, post-revoke deny test, timestamp |
| `AUTH-C03` | Tenant/object isolation on server | PEP/PDP design, RLS/DB scope | Cross-tenant tests + runtime decision logs |
| `AUTH-C04` | Policy changes reviewed with rollback | Policy repository process | PR, CI checks, approver, deployed revision |
| `AUTH-C05` | Manage privileged access and break-glass | Privileged access runbook | Approval, TTL, session audit, post-use review |
| `AUTH-C06` | Monitor sensitive actions | Event contract, audit retention | Decision event + committed action event |
| `AUTH-C07` | Least-privilege CI/CD workloads | OIDC trust/permission policies | Assume-role events, deploy target, revision |
| `AUTH-C08` | Periodic review of ongoing access need | Review procedure | Population snapshot, reviewer decisions, remediation |

**Core rule:** every control must have a **falsifiable question**. For `AUTH-C02`: "During the assessment period, did any revoked membership still execute `document:update` past the permitted threshold?" If there is no way to test or reconcile data, the control objective remains vague.

## 5. Constructing an end-to-end evidence chain

Place each piece of evidence at the right stage of the decision lifecycle:

```mermaid
flowchart TD
    R[Requirement + control objective] --> P[Approved policy revision]
    P --> G[Role / grant and tenant membership]
    G --> Q[Authenticated request + resource facts]
    Q --> D[PDP decision and PEP enforcement]
    D -->|Deny| N[Rejected request and decision audit]
    D -->|Permit| A[Guarded action / transaction]
    A --> O[Commit outcome + business audit]
    P --> C[Change review + deployment evidence]
    G --> J[JML / role review evidence]
    N --> E[Evidence collection pipeline]
    O --> E
    C --> E
    J --> E
    E --> V[Integrity, provenance, completeness checks]
    V --> S[Access-controlled evidence store]
    S --> I[Reviewer / auditor and findings]
```

At least two perspectives are required:

1. **Control-plane evidence:** who modified policies, role mappings, cloud permissions, DB grants, credentials, and PEP configurations.
2. **Data-plane evidence:** whether requests actually authenticated, what the authorization engine returned, whether the service blocked or executed, and how real resources changed.

For instance, an approved `role.assign` ticket does not prove the user received the **right** role; you need the successful provisioning event and post-change entitlement state. Conversely, seeing a role in the DB does not prove it was approved.

## 6. What facts must an authorization decision record?

Authorization events must explain the decision at the moment it occurred, without capturing full tokens, personal data, or policy secrets.

| Field | Role in evidence | Note |
| --- | --- | --- |
| `eventId`, `requestId` | Identification and correlation | Not self-proving integrity on their own |
| `timestamp`, time source | Establish sequence and timing | Synchronized clocks; skew may exist |
| `subjectId` or pseudonym | Evaluated principal | Avoid exposing broader identifiers than needed |
| `tenantId` | Permission boundary | From trusted context, never solely request body |
| `action` | Checked permission | `document:read` differs from `document:export` |
| `resourceType`, `resourceId` | Specific object | Exact resource fetched on the server |
| `resourceVersion`, attribute refs | Prove ABAC context | Never log raw sensitive data |
| `policyRevision`, `grantsVersion` | Rule/grant versions evaluated | Must resolve to corresponding snapshots |
| `decision`, `reasonCode` | Permit, Deny, NotApplicable, Indeterminate | Distinct meaning from HTTP status |
| `enforcementPoint` | Where decision applied | Must cover endpoints, bulk, workers |
| `traceId`, `serviceVersion` | Cross-service correlation | Helps spot paths skipping the PEP |

**Critical warning:** `decision=Permit` does not prove a transaction committed. Record a separate **action outcome**: `committed`, `rolled_back`, `failed`, `queued`, or real async result. For HTTP `202 Accepted`, creating a job does not prove the export file stayed within scope.

Conversely, `Deny` and `Indeterminate` both halt actions for different reasons. Logging generic "user lacks permission" for a PDP timeout hides operational outages in compliance reports.

## 7. Evidence for role, object, and tenant permissions

A multi-tenant RBAC system might record:

```text
principal: user-17
membership tenant-A: editor, active
membership tenant-B: viewer, active
action: document:update
resource: document-A-42
resource.tenantId: tenant-A
resource.ownerId: user-17
resource.locked: false
policyRevision: authz-21
decision: Permit
```

This is permitted **under the example policy**, which does not mean the user can update every tenant A document. Proving accurate enforcement requires combining:

- Approved role/action definitions and deployed versions.
- Tenant-accurate membership/grant records and states at request time.
- Trusted resource facts: `tenantId`, `ownerId`, `locked`, object grants, classification.
- Decision logs showing specific `action/resource` and PEP enforcement events.
- Server/DB outcomes or business events post-transaction.
- Negative tests proving an editor in A cannot modify another owner's doc, locked docs, or tenant B docs.

**A role matrix alone cannot prove object-level authorization**, as a role may be valid while the resource is out of bounds. For BOLA/IDOR, include evidence of service/database scoping and cross-tenant ID-swapping tests.

## 8. Staff lifecycle evidence: Joiner–Mover–Leaver

Permissions shift as people join, switch departments, join projects, depart, or change tenants or roles. This is **JML** (*Joiner–Mover–Leaver*).

| Event | Trail to collect | Verification question |
| --- | --- | --- |
| Joiner | Identity record, request, approval, role granted, effective date | Do roles fit duties and have valid approvers? |
| Mover | Before/after roles, new owner, reason, timestamp | Were unneeded old roles removed? |
| Leaver | Termination signal, session/grant revocations, timestamps | Were all relevant rights revoked within target time? |
| Tenant membership added | Approved tenant, role scope, expiry | Were cross-tenant rights accidentally granted? |
| Temporary grant | Start/end, ticket, grantor, narrow scope | Did the grant auto-expire and get re-checked? |
| Privileged change | High-privilege role, independent approval, audit | Was SoD enforced and self-approval prevented? |

A **complete evidence chain** for a grant may look like:

```text
requestId = AR-1042
  -> requester / business justification
  -> approverId / approvalTimestamp / decision
  -> identity + tenant + role + effective period
  -> provisioning task/run ID
  -> role.assign event / authoritative DB state
  -> independent check or reconciliation result
```

If HR and IAM fall out of sync, detect and handle mismatches. A "Closed" ticket does not prove a role was revoked; inspect authoritative entitlement state and the revocation window.

## 9. Access reviews and recertification

Periodic access reviews require application/resource owners to assess whether granted permissions remain appropriate. Evidence includes the **reviewed population**, reviewers, decisions, and post-review remediations.

A review package should include:

- Snapshot timestamp and source systems; explicit listing of tenants, groups, service accounts, and privileged roles in scope.
- Complete list of entitlements/memberships/grants in the period, not just "reviewed" rows.
- Exclusion policies, service accounts, temporary rights, exceptions, and rationales.
- Designated reviewers and independence criteria where required.
- Individual `retain/revoke/modify` decisions, timestamps, and approval evidence.
- Remediation requests and execution evidence; clearly flag open items.
- Reconciliation of **initial population count**, reviewed items, unreviewed items, and remediated items.

Illustrative numbers example:

```text
Scope: production, tenant-A/B, privileged and business roles
Snapshot time: 2026-10-01T00:00:00Z
Total grants: 820
Reviewed: 812
Not reviewed: 8
Revoke requested: 27
Revocations executed: 25
Open remediations: 2
```

Never report "100% reviewed" when 8 grants went unreviewed, or "all revoked" while 2 remediations remain open. Good reports **disclose exceptions transparently** with remediation deadlines rather than polishing numbers.

## 10. Privileged access, separation of duties, and break-glass

High-privilege rights such as `tenant_admin`, `policy:edit`, `role:assign`, `audit:read`, cloud IAM admin, DB migration owner, or CI/CD deployer require dedicated evidence due to high impact.

| Control | Required evidence | Hard question to answer |
| --- | --- | --- |
| Privileged role assignment | Request, approval, principal, scope, TTL | Could the requester self-approve? |
| Separation of duties (SoD) | Conflicting function matrix, deny/prevention events | Could a policy author self-deploy unreviewed? |
| Just-in-time access | Ticket/capability, start/end timestamps | Did access expire and actually revoke? |
| Break-glass access | Incident, approver, MFA, scope/TTL, actions taken | Was there independent post-review and revocation? |
| Database/cloud admin | IAM policy, SQL grants, access audit, role sessions | Can snapshot exports bypass app policy? |
| CI/CD runner identity | OIDC trust, workflow/ref, assumed cloud role, artifact digest | Could untrusted PR jobs gain production permissions? |

Break-glass never means indefinite `allow all`. Emergency policies must be **pre-designed**, scoped, short-lived, justified, alerted, and post-reviewed. Unavoidable emergencies unable to obtain pre-approval must follow a clearly defined substitute and post-approval workflow, never ad-hoc invented exceptions.

Without revocation evidence for break-glass access, the claim "privileged accounts operate only temporarily" remains unproven.

## 11. Policy change and deployment evidence

A policy repository may use Git or another versioned store. Evidence for a `document:update` change should link:

1. **Change request:** business driver, risk analysis, tenant/role/action/resource impact.
2. **Policy diff:** rules added/modified/removed; whether explicit denies or combining algorithms changed.
3. **Approval:** authorized reviewer, separated from author when required.
4. **CI checks:** schema lint, policy unit tests, negative matrix tests, overly broad rule scans, policy formatting.
5. **Deployment artifact:** hash/revision, environment, actor/runner identity, run ID, rollout time.
6. **Runtime attestation:** which instances/regions/tenants run which revision; detect stale nodes.
7. **Monitoring and rollback:** deny/allow shifts, error rates, rollback or follow-up on anomalies.

For example, when relaxing policy so `editor` can edit shared documents, do not store only "PR merged." Test that `editor` **still cannot** edit documents in another tenant or locked documents. A `deny → permit` change demands deeper risk scrutiny than a logging tweak.

For cached policies, prove revisions and grant epochs take effect within the **published maximum latency**; instances running old versions past that window are reportable exceptions.

## 12. Testing evidence for BOLA/IDOR, ABAC, and tenant isolation

For multi-tenant systems, the critical control is that **every path to resources enforces object/tenant checks on the server**. Evidence should combine design review with negative testing across real access paths.

| Test ID | Subject | Action | Resource/context | Expected | Evidence outcome |
| --- | --- | --- | --- | --- | --- |
| `AUTH-T01` | Editor A | `document:update` | Doc A, owner, unlocked | Permit | DB mutates only doc A |
| `AUTH-T02` | Editor A | `document:update` | Doc A, non-owner | Deny | 403, DB unchanged |
| `AUTH-T03` | Admin A | `document:update` | Doc A, locked | Deny | DB unchanged |
| `AUTH-T04` | Editor A | `document:read` | Doc B, cross-tenant | Deny/conceal | No content/metadata leak of B |
| `AUTH-T05` | Admin A | `document:delete` | Doc B | Deny/conceal | No B delete/event |
| `AUTH-T06` | Viewer A, editor B | `document:update` | Doc A | Deny | Cannot reuse B role |
| `AUTH-T07` | Recently revoked editor | `document:update` | Doc A, valid token | Deny per revoke SLO | DB unchanged |
| `AUTH-T08` | Any user | `document:export` | Dataset containing Doc B | Deny/filter per policy | File excludes Doc B |
| `AUTH-T09` | Editor A | Bulk update | One allowed doc + one denied doc | Atomic/partial per contract | Denied item unchanged |
| `AUTH-T10` | Any user | Update during PDP timeout | No valid Permit | Fail closed | DB unchanged, dependency error |

When storing test results, record **environment, timestamp, policy revision, test code revision, fixtures, endpoint/transport, request ID, actual result, and DB/file/job postconditions**. Recording only "10/10 passed" without details prevents an independent party from seeing what the control tested.

Never put real customer documents in fixtures. Use synthetic IDs and markers to prove cross-tenant tests without introducing leakage risks into compliance records.

## 13. Audit logs are not automatically trustworthy evidence

An audit log must pass **provenance, completeness, integrity, timing, and traceability checks**.

| Quality attribute | Verification question | Illustrative control |
| --- | --- | --- |
| **Provenance** | Did events come from real services/PEPs or arbitrary scripts? | Authenticated producers, signed agents/channels |
| **Integrity** | Could events be edited/deleted after write? | Configured write-once/immutable storage, hashes/signatures, restricted admin |
| **Completeness** | Were any requests/events dropped? | Sequence/gap checks, outbox/queue lag, reconciliation |
| **Accuracy** | Were actor/action/resource labeled accurately? | Schema validation, trusted request context |
| **Time** | Are timestamps skewed or delayed? | Clock sync, event time vs. ingest time |
| **Traceability** | Can approval → grant → decision → outcome be linked? | Correlation IDs, reference IDs, policy revision |
| **Availability** | Can records be retrieved for the audit period? | Retention, backups, indexing, and access control |
| **Confidentiality** | Does evidence leak PII/tokens/secrets? | Data minimization, redaction, encryption, reviewer access |

**A hash does not create authenticity on its own.** A file's SHA-256 proves the file matches the stored hash, yet if an attacker modifies both file and hash, tampering goes undetected. Store hashes/manifests in an independent integrity-protected store, use digital signatures, tamper/delete resistance, or independent reconciliation depending on required assurance.

Similarly, an "immutable bucket" must have its real configuration checked: admin rights, retention locks, deletion permissions, encryption keys, and bypass paths that could weaken assumptions. Never conclude immutability from a resource name alone.

## 14. Designing evidence records and package manifests

Evidence is commonly structured into **metadata records** and **raw artifacts**. An illustrative metadata record:

```json
{
  "evidenceId": "ev-auth-c02-2026-10-12-0042",
  "controlId": "AUTH-C02",
  "environment": "production",
  "scope": {
    "tenantId": "tenant-A",
    "application": "docs-service"
  },
  "period": {
    "start": "2026-10-01T00:00:00Z",
    "end": "2026-10-31T23:59:59Z"
  },
  "source": {
    "system": "identity-grants",
    "eventId": "grant-revoked-789",
    "requestId": "req-241",
    "schemaVersion": "1.0"
  },
  "claim": "Revocation was applied within the documented time objective",
  "collectedAt": "2026-11-01T03:00:00Z",
  "collectorVersion": "evidence-collector-v3",
  "artifact": {
    "path": "controls/AUTH-C02/revoke-sample.json",
    "sha256": "EXAMPLE_SHA256_REPLACE_WITH_REAL_DIGEST"
  },
  "review": {
    "result": "pending_independent_verification"
  }
}
```

The `sha256` value above is a **placeholder, not a valid digest**. Before use, pipelines must hash the **exact bytes of the artifact** and store manifests in an integrity-protected location.

An evidence package can be structured as:

```text
audit-2026-q4/
  manifest.json
  controls/
    AUTH-C01/
      control-description.md
      population.csv
      sample-approvals.json
      reconciliation-result.json
    AUTH-C02/
      revocation-slo.md
      population.csv
      revoke-sample.json
      post-revoke-test-result.json
    AUTH-C03/
      policy-revision.json
      tenant-test-results.json
      architecture-diagram.svg
    AUTH-C04/
      approved-change-list.json
      deployment-revisions.json
      policy-diff.json
  exceptions/
    open-findings.csv
    remediations.json
  attestations/
    reviewer-signoffs.json
```

This layout is illustrative; **do not create these files in the lesson**. Packages must document source systems, collection methods, timeframes, and filter scopes. Screenshots can supplement artifacts, yet never replace data reconcilable against authoritative sources.

## 15. Protecting evidence: Retention, access control, and privacy

Compliance records may expose user lists, privileged roles, resources, request patterns, customer info, and activity histories. Therefore **evidence itself is sensitive data**.

Protection principles:

- **Data minimization:** collect only fields needed to prove control objectives; use pseudonyms/reference IDs when real user names are unnecessary.
- **Viewer authorization:** auditors view only evidence packages within their assigned scope; operators cannot arbitrarily edit evidence post-inspection.
- **Encryption:** encrypt in transit and at rest; manage KMS/secrets properly and keep keys/tokens out of packages.
- **Obligation-driven retention:** retention varies by legal, contractual, policy, and audit requirements; never pick one fixed number for every organization.
- **Legal hold and deletion:** support preserving records under valid holds and deleting/anonymizing once obligations end with no legal basis to retain.
- **Chain of custody:** track who exported, transferred, opened, edited, or approved the package, and which version went to auditors.
- **Segregation:** tenant A data must never leak into packages shared with tenant B.
- **Verifiable redaction:** redact PII/secrets in external copies while keeping mappings or originals in controlled storage if valid tracing is needed.
- **Secure transfer:** never send artifacts over unprotected channels or unexpiring public URLs.

If retention obligations conflict with privacy/deletion requests, route through legal and governance workflows rather than assuming "audit needs it" permits indefinite storage.

## 16. Evidence-as-code: Automate, yet verify correctness

**Evidence-as-code** defines collection, validation, and packaging steps using version-controlled code—for example in daily/weekly pipelines:

```mermaid
flowchart LR
    A[Control inventory + approved scope] --> B[Scheduled collector]
    B --> C[Retrieve authoritative source events]
    C --> D[Normalize + redact + validate schema]
    D --> E[Reconcile source population and gaps]
    E --> F[Compute artifact digests + manifest]
    F --> G[Immutable / access-controlled store]
    G --> H[Independent review + sign-off]
    E -->|Exceptions| I[Finding / remediation workflow]
```

Automation handles exporting current permissions, pulling role assignment histories, policy revisions, CI attestations, audit event counts, and test outcomes. However, **never let one script both alter policies, declare them valid, and self-sign zero exceptions** when policy mandates independent review.

### 16.1. TypeScript example: Validating records and generating manifest digests

This example shows **simple metadata and byte-integrity checks**. It is not compliance certification and does not replace verifying producers, permissions, completeness, or external signatures.

```ts
import { createHash } from "node:crypto";

type DecisionEffect =
  | "Permit"
  | "Deny"
  | "NotApplicable"
  | "Indeterminate";

type DecisionEvidence = Readonly<{
  eventId: string;
  requestId: string;
  timestamp: string;
  subjectRef: string;
  tenantId: string;
  action: string;
  resourceRef: string;
  policyRevision: string;
  decision: DecisionEffect;
  enforcementPoint: string;
}>;

type EvidenceManifestEntry = Readonly<{
  controlId: string;
  artifactName: string;
  sha256: string;
  sizeBytes: number;
  generatedAt: string;
}>;

function validateDecisionEvent(input: DecisionEvidence): void {
  const required: string[] = [
    input.eventId,
    input.requestId,
    input.subjectRef,
    input.tenantId,
    input.action,
    input.resourceRef,
    input.policyRevision,
    input.enforcementPoint
  ];

  if (required.some(v => !v || v.trim().length === 0)) {
    throw new Error("MISSING_EVIDENCE_FIELD");
  }

  if (!Number.isFinite(Date.parse(input.timestamp))) {
    throw new Error("INVALID_TIMESTAMP");
  }

  const allowed: readonly DecisionEffect[] = [
    "Permit", "Deny", "NotApplicable", "Indeterminate"
  ];
  if (!allowed.includes(input.decision)) {
    throw new Error("INVALID_DECISION");
  }
}

export function makeEvidenceManifestEntry(input: {
  controlId: string;
  artifactName: string;
  artifactBytes: Uint8Array;
  generatedAt: string;
}): EvidenceManifestEntry {
  if (!input.controlId || !input.artifactName) {
    throw new Error("INVALID_MANIFEST_INPUT");
  }
  if (!Number.isFinite(Date.parse(input.generatedAt))) {
    throw new Error("INVALID_COLLECTION_TIME");
  }

  return {
    controlId: input.controlId,
    artifactName: input.artifactName,
    sha256: createHash("sha256")
      .update(input.artifactBytes)
      .digest("hex"),
    sizeBytes: input.artifactBytes.byteLength,
    generatedAt: input.generatedAt
  };
}

// Usage pattern:
// 1. Fetch events from authoritative sources, verify provenance.
// 2. Call validateDecisionEvent(event) on each record.
// 3. Package deterministically serialized/redacted bytes.
// 4. Create manifest entry from the EXACT stored bytes.
// 5. Store artifact and manifest in an integrity-controlled store.
// 6. Independent reviewer verifies source, scope, and exceptions.
```

**Limitations of the example code:**

1. `validateDecisionEvent` checks only required fields and basic formatting; it does not check event provenance, active policy, scope, or whether actions were actually blocked.
2. The function computes SHA-256 over `artifactBytes`; digests help only when the comparison manifest/source is independently protected and do not prove authenticity alone.
3. If artifacts contain PII, redact/anonymize **before** packaging for auditors through a traceable, approved workflow.
4. Late collection may miss events due to retention or queue lag; pipelines must report **incomplete**, never `PASS` simply because collected records look valid.
5. A parseable `timestamp` does not guarantee source-clock accuracy; monitor event time, ingestion time, and clock skew.
6. Collectors should run under workload identities with minimal read-only privileges, never cloud/database admins or principals permitted to edit sources.

## 17. Verifying completeness: Population, sampling, and reconciliation

Many governance errors stem from checking only what was logged: if an endpoint missed auditing entirely, logged events all look "clean" while coverage is broken.

**Population** is the full universe of events/objects within scope and period—for instance, all role assignments occurring between period start and end, not just closed tickets.

Steps:

1. **Identify authoritative sources:** grant history tables, identity provider events, application audits, deployment ledgers, HR events, or queue events.
2. **Lock scope and cutoff:** production/staging, which tenants, policy revisions, timezone, and cutoff timestamps.
3. **Pull population independently:** e.g., every role change from the database/identity audit, then match corresponding tickets/approvals.
4. **Reconcile:** total records, duplicate IDs, missing items, late events, retries, pending items, and unapproved cases.
5. **Sample systematically:** risk-based, by frequency, role type, environment, privilege level, or auditor requirements.
6. **Document sampling methodology:** seed/selection rules, ID list, totals, and exclusion criteria for reproducibility.
7. **Avoid over-generalizing:** a clean sample does not prove every action everywhere succeeded; report limits alongside results.

Example reconciliation report:

| Metric | Example result |
| --- | ---: |
| Role changes in authoritative source | 1,240 |
| With linked ticket | 1,236 |
| Missing ticket link | 4 |
| Among ticketed, valid approval | 1,231 |
| Invalid/unclear approval | 5 |
| Exceptions requiring investigation | 9 |

**Never conclude an unconditional PASS when 9 unresolved exceptions remain.** Report "evidence collected; open exceptions exist" along with risk-prioritized remediation plans. Avoid double-counting events across categories; clearly state population and counting rules.

## 18. Conducting multi-tenant audit reviews

When an auditor asks for evidence that "tenant A could not access tenant B data" over a given period, sending a single `403` screenshot is insufficient.

A balanced evidence package includes:

| Component | Role |
| --- | --- |
| Threat model and boundary description | States assets, actors, tenants, APIs, queues, DBs, and side paths |
| Role/ABAC/object policies + revisions | States intended rules and prohibited paths |
| Source code/reviews of PEPs and repo scoping | Proves server-side enforcement, not UI-only |
| CI integration tests with A/B fixtures | Proves negative paths across detail/bulk/search/export |
| Test outcomes and postconditions | DB/files/queues unchanged, no data leak |
| Runtime policy versions and deploy ledger | Proves tested versions match running versions |
| Access decision audits and monitoring | Proves enforcement and anomaly detection in-period |
| Incident/exception reviews | Discloses incidents, outages, bypasses, and handling if any |

For multi-month periods, prove controls **existed and operated throughout the relevant period**, not just at one test run. If mid-period deployments altered policies, test samples and logs must span active versions.

Avoid putting real tenant B IDs or content into packages shared with tenant A; use synthetic test markers or controlled references.

## 19. Handling findings, missing evidence, and exceptions

Inability to prove a control **does not** automatically mean it failed. Conversely, beautifully written controls **do not** prove accurate operation. Categorize honestly:

| Status | Meaning | Action |
| --- | --- | --- |
| **Verified effective** | Valid evidence within tested scope | Store and approve conclusion per process |
| **Control failed** | Evidence shows clear violation | Contain, remediate, assess impact, and retest |
| **Insufficient evidence** | Cannot prove due to missing/broken trail | Gather alternate sources; document limits and risk |
| **Exception approved** | Policy deviation with valid approval | Scope, owner, rationale, expiry, compensating controls |
| **Remediation pending** | Recorded, fix in progress | Track SLA, owner, post-fix evidence |
| **Not applicable** | Control outside proven scope | Document approved exclusion criteria |

For example, when an audit exporter loses 6 hours of logs, never fabricate events or assume "all activity was blocked." Identify alternate authoritative sources to reconstruct evidence, inspect queues/outboxes, reconcile DB states, and explicitly document the log-gap window. Any operational conclusion covering that gap must state **confidence and limitations**.

### 19.1. Root cause, owner, and retest

Each finding should include:

- ID, control ID, severity, affected systems, and tenants.
- Detection timestamp, scope, and proven impact.
- Root cause: flawed policy, endpoint missing PEP, wrong role scope, dropped log pipeline, etc.
- Owner, corrective action, and realistic deadline.
- Interim risk-reduction measures if needed.
- Fix results and independent retest evidence.
- Formal closure approval per process, not merely a developer marking it done.

## 20. Exercise: Preparing an audit evidence package

Hypothetical system `DocsGovernance` serves tenants A/B. Policies:

- `viewer` reads granted documents, cannot edit.
- `editor` updates documents they own in tenants with active membership when `locked=false`.
- `tenant_admin` manages memberships in their own tenant, cannot self-grant global roles or access other tenants.
- `report:export` requires a separate grant and recent MFA if specified by policy.
- Every role change requires a ticket and authorized approver.
- Temporary rights require expiry and revocation evidence.

During an assessment period, there were 480 role changes, 12 role revocations, three policy revisions, and a 2-hour audit collector outage. One employee moved from editor A to viewer A. A CI job was also granted production deployment access via OIDC.

**Tasks:**

1. Build a control inventory with at least **6 control IDs**, each with objective, owner, frequency, evidence source, verification test, and exception handling.
2. Write an evidence matrix for role assignment, membership revocation, object/tenant authorization, policy changes, production deploys, and break-glass.
3. Describe how to independently pull the **population of 480 role changes**, reconcile tickets/approvals, and build a reproducible test sample.
4. Design a record for `document:update` with `subject/action/resource/context`, revisions, decision, and action outcome—excluding tokens or real customer data.
5. Specify four negative tests: editor A editing B's doc, viewer A updating a doc, admin A accessing tenant B, and exporting without sufficient MFA. State postconditions for each.
6. Design an evidence manifest with digests, sources, timestamps, scope, schema/version, and reviewer; explain why a self-generated hash does not prove a trusted source.
7. Write a **2-hour audit collector gap** report: alternate sources available or not, affected population, confidence level of conclusions, and remediation.
8. Select how to segregate evidence for external auditors: who may view, which fields to redact, retention, chain of custody, and handling other tenants' records.
9. Describe closure criteria for a finding if one of the 12 role revocations missed its time target.

**Evaluation criteria:** solutions must separate design vs. operating evidence; report exact populations and timeframes; never turn missing evidence into PASS; separate `Permit` from commit; include owners/reviewers; and protect the evidence itself.

## 21. Regulatory evidence checklist for authorization

Before certifying an evidence package ready for inspection, verify:

1. Clear requirements/control objectives, with frameworks and versions/scopes confirmed by an authorized party.
2. Control inventory with owners, cadences, sources, and specific proof criteria.
3. Distinction between **design** evidence and **in-period operating** evidence—never using one screenshot for both.
4. Map of **subject – action – resource – context**, RBAC/ABAC, object grants, and tenant isolation.
5. Evidence for JML, role assignments/revocations, access reviews, approvals, SoD, and privileged exceptions.
6. Policy revisions, PR approvals, test/deploy ledgers, runtime versions, and post-rollback data if applicable.
7. Audits storing decisions/PEPs separately from **post-commit action outcomes**, accurately representing PDP errors and Denies.
8. Tests covering BOLA/IDOR, field/tenant isolation, stale roles, export/bulk, policy timeouts, and data postconditions.
9. Independent population extraction, completeness/duplicate/gap checks, sampling, and reconciliation.
10. Provenance, protected digests/manifests, access controls, and chain-of-custody workflows.
11. Data minimization, redaction, encryption, retention, and scoped reviewer access.
12. Evidence covering cloud IAM/database/CI workloads whenever they can access data or modify policies.
13. Never using a single "tests pass" or "0 incidents" metric as absolute proof for all requests.
14. List of findings, exceptions, owners, due dates, compensating controls, and retest/closure evidence.
15. Every conclusion explicitly states **timeframe, environment, tenants, systems, data sources, and limitations**.

**Core takeaway:** Regulatory evidence is not collecting logs to "check off a box." It is the ability to **trace, reconcile, and independently verify** that a permission was requested, approved, applied, used, reviewed, and revoked per policy; that PEPs/PDPs enforced permissions on exact objects/tenants; and that exceptions were detected, remediated, and reported honestly.
