# Enrollment Data Validation in Identity Lifecycle Management

## 1. Why must enrollment data be validated?

**Identity enrollment** is the process of registering, ingesting, and establishing an identity record so a principal can be managed in an IAM system. Inputs may arrive from an HRIS, partner management system, onboarding forms, identity proofing workflows, service registries, or account management systems. **Enrollment data validation** is the set of conditions determining whether input is sufficiently **well-formed, semantically valid, properly authorized, consistent, and secure** to create or link an identity.

Suppose HRIS emits a new-hire event with email `mai.nguyen@example.org`, department `Finance`, and a start date. If IAM checks only that the email field is non-empty and immediately creates the account and `finance-admin` group, a bad source or duplicate event can **grant permissions to the wrong person or at the wrong time**. Even when data originates from HRIS, IAM must validate identity keys, employment status, effective dates, event versions, duplicates, and access approval rules.

In module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**, this topic is an essential input control for the **Joiner–Mover–Leaver (JML)** model: verifying principals, creating or linking accounts, granting permissions, reviewing role transitions, and revoking access. Validation outcomes downstream affect **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and limiting residual access**.

Keep three principles in mind:

1. **"Valid data" does not mean "verified identity."** Schema-valid JSON does not prove the registrant is a real identity.
2. **"Verified identity" does not mean "authorized access."** Access rights must be evaluated and approved separately.
3. **"Provisioning succeeded" does not mean "actual state is correct."** IAM must inspect target systems and remediate drift post-provisioning.

After this lesson, learners can define enrollment data contracts; design validation layers; handle duplicates, conflicts, and out-of-order events; decide when to reject, hold for manual review, or accept; and connect outcomes to JML and practical account governance.

## 2. What data does enrollment receive and from where?

An enrollment flow is not always a user filling out a form. Inputs may be system events or manager-approved records.

| Principal / scenario | Typical source | Core data | Special checks required |
| --- | --- | --- | --- |
| New employee | HRIS | Staff key, status, start timestamp, unit, manager | HRIS authority, effective date, duplicate records, valid department |
| Contractor | Vendor/contract management, sponsor | Partner key, contract, term, sponsor | Active contract, authorized sponsor, access within term |
| B2B guest | Invitation portal, partner directory, external IdP | Guest key, partner org, issuer/subject, invitation | Trust relationship, principal correlation, partner scope limits |
| B2C customer | CIAM / account registration | Registration ID, needed contact info, policy-based proofing result | Avoid false merges, data minimization, anti-bulk creation |
| Service account | Service registry, IAM request system | Service ID, owner, purpose, environment, review date | Active owner, existing service, credential type and permission scope |
| Workload identity | Cloud/workload platform, CI/CD | Workload ID, issuer, audience, environment, service owner | Trust boundary, exact workload binding, permission limits, reject self-declared claims |
| Migrated identity | Legacy IAM, data migration adapter | Legacy key, target mapping, state history | Stable mapping, prevent stale data overwriting newer state, duplicate reconciliation |

For each source, organizations need a **data contract**: supplied fields, authoritative source per field, requiredness, data types, effective timestamps, missing-record handling, and acceptance criteria. A self-service form may supply a display name, yet must never become the authoritative source for `employmentStatus` or privileged roles.

### How does enrollment differ from identity proofing and provisioning?

- **Identity proofing** evaluates evidence and binds a principal to a claimed identity. Proofing outcomes may be a prerequisite for enrollment acceptance.
- **Enrollment** creates or updates the identity profile and required links after checking source, data, and policies.
- **Provisioning** creates/updates/disables accounts in the IdP or applications, potentially via SCIM/APIs or controlled jobs.
- **Authentication/SSO** authenticates the principal during subsequent usage sessions.
- **Authorization** decides permissions per RBAC/ABAC and resource policies.

Separating these stages clarifies root-cause analysis. For example, enrollment may be **valid** while provisioning to the CRM **fails**; never misclassify that as a document-proofing failure.

## 3. Enrollment data contract: fields, types, and sources

Data contracts must be explicit before writing validation logic. Fictional business example for a new-hire event:

```json
{
  "eventId": "hr-event-7023",
  "eventType": "WORKFORCE_JOINER",
  "sourceSystem": "HRIS",
  "sourceVersion": 48,
  "subject": {
    "sourceSubjectId": "EMP-1042",
    "type": "EMPLOYEE",
    "employmentStatus": "PRE_HIRE",
    "startAt": "2026-12-01T00:00:00+07:00",
    "departmentCode": "FIN",
    "managerRef": "EMP-0651",
    "displayName": "Mai Nguyen",
    "workEmail": "mai.nguyen@example.org"
  },
  "emittedAt": "2026-11-23T08:30:00+07:00"
}
```

This is **not a standard SCIM schema or mandatory API contract**; field names illustrate an internal contract only. Real models must distinguish source, event type, principal key, timestamps, and accepted attributes.

| Field / group | Syntax validation | Semantic / authority validation |
| --- | --- | --- |
| `eventId` | Non-empty, within length and format rules | Unique within source scope; prevents duplicate processing |
| `sourceSystem` | In supported source identifier list | Source must be authenticated and authorized for this event/attribute type |
| `sourceVersion` | Valid integer or revision per contract | Cannot overwrite newer version; defines source ordering scope |
| `sourceSubjectId` | Valid value, no unauthorized control characters | Stable key within source namespace; do not merge by email/name |
| `type` | Value in allowed list | Principal type matches source and workflow; humans, guests, and workloads follow distinct rules |
| `employmentStatus` | Accepted enum value | Only authoritative HR sources may assert; status compatible with event |
| `startAt` | Parseable timestamp with timezone or UTC definition | Do not grant access prior to effective date unless policy allows |
| `departmentCode`, `managerRef` | Correct types and field limits | References exist and are valid at application time |
| `workEmail` | Valid email structure within length bounds | Never use as unique key or infer permissions from domain |
| `emittedAt` | Parseable timestamp | Helps measure latency; does not replace `effectiveAt/startAt` |
| Proofing result | Valid status/scope/reference ID | Matches right principal, policy, and remains eligible for use |

**Mandatory vs. optional depends on context.** `managerRef` may be mandatory for employees in a unit yet inapplicable to service accounts. Never enforce one shared `required` field list across all `identityType` values.

## 4. Validation layers from basic checks to business decisions

A strong system goes well beyond regex checks on emails. Validation typically traverses these layers.

### Layer 1 — Channel trust and submission authority

Before inspecting attributes for decisions, confirm data arrived from a **configured trusted source** over an appropriate connection/credential—such as mTLS/OAuth APIs, authenticated event producers, or publish-restricted queues. Check sender scopes/roles and which principal types they are allowed to enroll.

Never treat a client-supplied `sourceSystem: "HRIS"` field as proof of HRIS origin. **Source identity must be verified outside the payload**, then compared against claims inside the message.

### Layer 2 — Schema, lengths, data types, formats

Verify object structure, exact field types, allowed enums, size limits, and parseable timestamps and identifiers. Distinguish `null`, missing fields, empty strings, and valid values. If the contract defines `employeeNumber` as a string due to leading zeros, never coerce it to an integer.

Handle Unicode intentionally. Stripping Vietnamese diacritics, trimming whitespace, or auto-capitalizing can alter display identity; apply explicit normalization rules while preserving raw values where traceability requires.

### Layer 3 — Business rules and consistency

A properly typed field can still be business-invalid:

- `startAt` after `contractEndAt`: conflicting chronological order.
- `employmentStatus=TERMINATED` inside a `WORKFORCE_JOINER` event: reconcile event rules and versions.
- `managerRef` pointing to a non-existent or unauthorized record.
- Contractor requesting permissions extending past contract expiration.
- Service account lacking an owning service or accountable owner.
- Partner B assigned `partnerId` of partner C due to payload mis-mapping.

Separate **blocking errors** from **trackable warnings**. For example, a display name missing accents need not block an account linked via a strong key, whereas a missing mandatory sponsor for a guest reading sensitive data should block enrollment.

### Layer 4 — Per-attribute authoritative source

No single source owns every attribute. HRIS typically governs employment status, while contract systems govern partner terms. IdP manages credentials and sessions; IGA manages access requests/approvals; target apps reflect actual entitlements.

An **attribute authority matrix** specifies per attribute: who can create/edit it, trust level, conflict handling, and audit location. If two sources submit conflicting `department` values, choose based on **authority and approved version**, not merely whichever arrived last.

### Layer 5 — Right principal and proofing outcome

When workflows mandate proofing, enrollment must link the exact `proofingResultId` to the principal, policy, and result validity window. Attributes like name, birth date, or file ID may be compared per policy rules, yet never draw conclusions from one shared attribute alone.

For B2B users authenticating via OIDC, the `issuer` + `subject` pair is a key correlation signal within the issuer domain; email is not a default correlation key. For service accounts, verifying the service owner and workload/platform is central—do not try to "proof" a machine with passport photos.

### Layer 6 — Duplicates and identity correlation

Check whether the principal already exists in the identity registry. Someone who changed emails or was rehired may still tie to an earlier `identityId`. If multiple records appear to match, route to **manual review** rather than auto-creating a new record or merging two people.

### Layer 7 — Governance and authorization prerequisites

Before moving to provisioning, confirm the identity has a valid purpose, policy-compliant owner/sponsor, effective date, approval conditions, and role policies. Enrollment **must never auto-convert a user-submitted `requestedRole` field into privileged group membership**.

### Layer 8 — Safe replay and execution state

Once validation passes, update records and emit provisioning requests resiliently against retries, duplicate events, network drops, and concurrency. Post-provisioning, verify actual state and reconcile rather than equating `ACCEPTED` with an operational account.

## 5. Data validation state model

Invalid or incomplete inputs need not always result in permanent rejection. A state model clarifies operations:

| Illustrative state | Meaning | Next action |
| --- | --- | --- |
| `RECEIVED` | Request ingested; quality not yet decided | Authenticate source and validate schema |
| `VALIDATING` | Checking business rules, authority, correlation | Do not grant access while pending |
| `PENDING_EVIDENCE` | Missing required source data or evidence | Request supplement via trusted channel |
| `PENDING_REVIEW` | Ambiguity/duplicate/conflict needing authorized review | Log assignee, SLA, and reason |
| `REJECTED` | Failed criteria; current request must terminate | Return safe error, save evidence and remediation path |
| `ACCEPTED` | Passed validation and ready for next stage | Persist/read back identity, trigger provisioning workflow |
| `PROVISIONING` | Executing account create/update commands | Track per-target-system outcomes |
| `ACTIVE` | Business and execution states permit use per policy | Periodic review, monitor JML |
| `NEEDS_RECONCILIATION` | Processed yet actual drift detected | Remediate, alert, and audit |

These are **example state names** illustrating the workflow, not a mandatory IAM enum. Separate at least **enrollment processing state**, **identity lifecycle state**, and **target-application account state**. For example, an `ACCEPTED` enrollment request can correspond to a `PRE_HIRE` identity and a `DISABLED` application account until the start date.

### Error handling by severity

- **Hard fail:** untrusted source, severely malformed payload, unacceptable `identityType`, unauthorized privilege requests.
- **Pending data:** missing sponsor or proofing outcome, missing contract record, unsynced manager reference likely to arrive.
- **Pending review:** identity collision, conflicting authoritative sources, intentional exception requiring approval.
- **Warning:** non-standard display formatting, missing optional attribute, delayed event not violating policy.

Policy must specify **which error classes block which access types**. Never grant broad permissions simply because a check is temporarily failing: for sensitive paths, design fail-safe defaults and controlled emergency workflows.

## 6. Overall validation and enrollment workflow

```mermaid
flowchart TD
    A["Receive enrollment request/event"] --> B["Authenticate source, sender rights, schema"]
    B --> C{"Passed input checks?"}
    C -->|No| X["Reject / record controlled error code"]
    C -->|Yes| D["Validate semantics, timing, attribute sources"]
    D --> E{"Conflict or missing evidence?"}
    E -->|Yes| R["PENDING_REVIEW or PENDING_EVIDENCE"]
    E -->|No| F["Correlate identity, check duplicates and version"]
    F --> G{"Existing matching identity?"}
    G -->|Ambiguous| R
    G -->|Yes| H["Link/update identity by version"]
    G -->|No| I["Generate stable identityId"]
    I --> J["Check governance conditions and access approvals"]
    H --> J
    J --> K{"Policy-eligible?"}
    K -->|No| R
    K -->|Yes| L["ACCEPTED + record decision"]
    L --> M["Emit provisioning/IGA request"]
    M --> N["IdP, SCIM/API, applications"]
    N --> O["Reconcile actual state"]
    O --> P{"Matches policy?"}
    P -->|Yes| Q["Monitor JML and recertify"]
    P -->|No| S["Alert and remediate"]
```

In practice, steps may run asynchronously with dedicated transactions and queues. What matters is that **every decision has explicit acceptance criteria**, traceability, and safeguards against granting access from unverified data.

## 7. Duplicates, identity keys, and preventing false merges

### 7.1 Source keys and canonical identity keys

Suppose `EMP-1042` is an HRIS staff key. Across two HRIS systems in two subsidiaries, `EMP-1042` may not be globally unique. A sound source key must incorporate the **source namespace**:

```text
sourceIdentityKey = (sourceSystemId, sourceSubjectId)
internalIdentityId = "id-58291"   # canonical ID issued by IAM
```

The identity registry maintains `sourceIdentityKey -> internalIdentityId` alongside provenance and change history. If email or name changes, the link endures as long as evidence confirms the same individual.

### 7.2 Three types of duplication to handle

1. **Duplicate events:** identical `eventId` replayed on retry; subsequent runs must return the matching outcome without creating extra identities.
2. **Duplicate source keys:** two requests use the same HR key yet carry inconsistent principal data; verify source and version rather than silently switching records.
3. **Duplicate real-world identities:** one person holds different keys across two sources—such as a returning hire or contractor converting to employee. Deciding whether to merge or create a new relationship requires policy and evidence.

**Never treat `workEmail` as an organization-wide unique key.** Emails change or get recycled. In OIDC, evaluate `sub` within `iss` scope; some IdPs also issue client- or sector-specific subject identifiers, so understand the integration contract before correlating across apps.

### 7.3 Database constraints and concurrency handling

Checking "does not exist" in application code before `INSERT` cannot stop two concurrent requests. Enforce uniqueness constraints on source keys, canonical identity keys, and idempotency keys at the storage layer, paired with **transactions or appropriate synchronization**. On unique-constraint violations, reload the authoritative record and link or route to review; never generate a fresh ID to bypass the error.

Example: two workers pick up two joiner messages for the same `sourceIdentityKey` simultaneously. Both might initially observe "no identity yet." Only one new record must be created; the competing worker must recognize the existing result and handle it safely without leaving two independent IdP accounts.

## 8. Effective time, late-arriving events, and state transitions

In IAM lifecycles, at least three timestamps are easily confused:

- **Event time / `emittedAt`:** when the source emitted the event.
- **Received time / `receivedAt`:** when IAM ingested it.
- **Effective time / `effectiveAt`:** when the business decision takes effect.

Suppose HR sends a department-transfer event at 09:00 on Nov 20 with an effective date of Dec 1. IAM can prepare access evaluations ahead of time, yet must not automatically activate new access on Nov 20. Conversely, if an urgent termination event is approved for immediate effect, the system needs a policy-governed priority path rather than waiting for an end-of-day batch sync.

**Versioning** guards against stale out-of-order events overwriting newer state. Version numbers are reliable only when the source defines strict ordering within a consistent scope (per subject or stream). Without reliable versions, query authoritative current state or handle conflicts explicitly; never treat a larger `receivedAt` as proof of newer business truth.

A critical implementation rule: **never let a stale joiner or mover event reactivate permissions for a terminated identity**. Termination flows may record a state epoch or check current source status prior to provisioning, subject to separate rehire policies.

## 9. Validating references and attributes affecting RBAC/ABAC

Many attributes driving access decisions are **references to other data**, not plain strings. `departmentCode = "FIN"` may be syntactically valid yet absent from authorized org catalogs. `managerRef` may point to a departed worker. `partnerId` may belong to an expired contract.

| Attribute | Required check | Risk if skipped |
| --- | --- | --- |
| `departmentCode` | Exists in catalog, active, issued by HR source | RBAC infers wrong roles or creates unknown groups |
| `managerRef` | Exists, valid status, reporting line confirmed by authoritative source | Approvals route to wrong person; missing owner |
| `partnerId` | Bound to right contract/sponsor and resource scope | Partner B accesses Partner C's resources |
| `employmentType` | Valid value from proper source | ABAC trusts wrong worker class and expands privileges |
| `dataClassification` | Supplied by resource owner or trusted classification system | Sensitive data accessible due to downgraded labels |
| `requestedRole` | Exists in catalog, requested/approved with proper authority | Arbitrary roles turn into elevated privileges |
| `serviceOwnerId` | Owner exists, holds authority, accepts accountability | Orphaned service accounts persist long-term |
| `credentialPolicy` | Matches identity type, environment, and risk | Long-lived static keys or wrong auth methods used |

**Separate reference data from decision-authorizing data.** An IdP may pass `groups` as claims, yet an application must not map every partner-emitted group name to its own admin roles without an explicit trust contract and rules.

### Least-privilege grant rules

Enrollment can determine whether an identity qualifies for a workflow, yet **final authorization decisions** must rely on RBAC/ABAC policies, resource scope, approvers, and expiration. If an attribute such as `department` remains unverified, never auto-assign roles with sensitive data read access based solely on user-entered values.

## 10. Pseudocode: validating an enrollment request

The pseudocode below highlights decision points; it cannot be used directly as a complete IAM library. In production, source authentication, correlation, transactions, concurrency controls, logging, and error handling require dedicated components.

```text
validateEnrollment(request, trustedChannelIdentity):
    contract = resolveContractFor(trustedChannelIdentity)

    if not contract.acceptsEventType(request.eventType):
        return REJECTED("UNSUPPORTED_EVENT_TYPE")

    errors = validateSchemaAndSize(request, contract.schema)
    if errors.notEmpty():
        return REJECTED("INVALID_SCHEMA", safeFieldErrors(errors))

    if not contract.canWriteAttributes(request.subject.keys):
        return REJECTED("UNAUTHORIZED_ATTRIBUTE_SOURCE")

    sourceKey = (
        trustedChannelIdentity.sourceId,
        normalizeSourceSubjectId(request.subject.sourceSubjectId)
    )

    if eventLedger.wasProcessed(trustedChannelIdentity.sourceId, request.eventId):
        return previousDecisionFor(request.eventId)

    if isOlderThanAcceptedVersion(sourceKey, request.sourceVersion):
        return IGNORED_STALE_EVENT

    if not validateLifecycleDatesAndReferences(request):
        return PENDING_REVIEW("INCONSISTENT_BUSINESS_DATA")

    proofing = lookupProofingOutcomeIfRequired(request, sourceKey)
    if proofing.isMissingOrInconclusive():
        return PENDING_EVIDENCE("PROOFING_REQUIRED")

    correlation = correlateAgainstCanonicalRegistry(sourceKey, proofing)
    if correlation.isAmbiguous():
        return PENDING_REVIEW("AMBIGUOUS_IDENTITY_MATCH")

    governance = evaluateOwnerSponsorAndPolicy(request, correlation)
    if not governance.isEligible():
        return PENDING_REVIEW("GOVERNANCE_REQUIREMENTS_NOT_MET")

    transaction:
        identity = createOrUpdateCanonicalIdentityIdempotently(
            sourceKey, correlation, request
        )
        recordAcceptedVersionAndDecision(request, identity)
        enqueueProvisioningCommand(identity, governance.approvedScope)

    return ACCEPTED(identity.id)
```

This is a **simplified model**. Real systems need SLAs, access controls, and resumption paths for `PENDING_*` requests; `IGNORED_STALE_EVENT` still requires an audit trail. When read and write steps span separate databases, use transactions + an outbox or equivalent pattern so you never encounter "identity saved while provisioning command was lost."

**Never echo the entire payload in error responses** if it contains personal data or credentials. Return error codes, relevant fields, and remediation hints as needed; sensitive investigation details belong strictly in authorized internal tools.

## 11. Validation for Joiner, Mover, and Leaver

Enrollment rules apply across **JML events** and should not be restricted to initial account creation.

### 11.1 Joiner: trusted inputs before creating permissions

New hires may carry statuses such as `PRE_HIRE`, `ACTIVE`, or HRIS equivalents. Validate staff keys, core HR data, mandatory identity proofing outcomes, manager/unit, and start date. Pre-staging pending accounts is allowed per policy, while enabling sensitive access before the effective date must be controlled.

Example: HR emits `startAt=2026-12-01`, yet an app attempts to provision permissions on Nov 23. Validation must distinguish which permissions may be staged versus activated, and ensure `departmentCode` and `role` inputs cannot self-escalate access.

### 11.2 Mover: version-accurate updates and revoking old access

When an employee moves from Sales to Finance, validate the HRIS source, effective time, department/manager validity, and before/after permissions. Mover usually includes **revoking obsolete access**. Adding `finance-user` while leaving `sales-customer-export` indefinitely causes *permission creep*.

Any handover exception retaining old access requires an approver, justification, and expiration. Mover validation must evaluate the **delta** of roles and ABAC attributes rather than checking only whether new fields are syntactically valid.

### 11.3 Leaver: termination signals and fail-safe states

Contract ends or resignations can arrive from HRIS, vendor registries, or authorized sponsors. Verify principal, source, effective timing, and urgency. Revocation workflows typically carry dedicated priority: never delay confirmed access blocking just because an optional descriptive field is missing.

Disabling an IdP account or setting `active=false` on a SCIM account does not prove all sessions, tokens, API keys, or app entitlements are revoked. After blocking and sending deprovisioning commands, verify actual state per target capability, handle exceptions, and retain audit history.

**Rehire follows dedicated rules.** Never automatically reactivate prior privileges merely because a new joiner message shares an email or staff ID; resolve the link between prior and current employment, verify identity, and approve current access scope.

## 12. Enrollment and IAM standards/integrations

### 12.1 SCIM: provisioning data does not replace source data

SCIM exchanges user and group information between provisioning engines and target systems. Common SCIM User attributes include `userName`, `active`, `emails`, `name`, and `externalId` depending on implementation. However:

- **SCIM `id`** is assigned by the service provider and identifies the resource at that provider.
- **`externalId`** is an identifier the provisioning client can supply to assist correlation within integration scope; not inherently a global key across all systems.
- **`userName`** obeys provider/schema constraints; do not equate it with `identityId` or a permanent email.
- **`active=false`** typically represents disabled state at the target application; revocation scope for sessions, tokens, and out-of-app rights must be evaluated separately.

Pre-SCIM validation must ensure attribute mappings, user identifiers, states, and approved permissions are correct. If the SCIM API rejects an operation due to a duplicate or conflict, never append a random suffix to create a new account and bypass correlation checks.

### 12.2 IdP and SSO: authentication source and implications

The IdP manages credentials, MFA, and authentication sessions. OIDC/SAML allow applications to trust authentication results within contract boundaries. Enrollment can pre-stage profiles and link identities ahead of first login, or support *just-in-time* account creation after valid authentication; yet JIT still requires **eligibility rules, role limits, and safeguards against mis-created accounts**.

Never trust `email`, `role`, or `department` claims from tokens without checking issuer, audience, signature, expiration, and source authority over those attributes. Validating a token is only one prerequisite; authorization remains governed by the receiving organization's policy.

### 12.3 RBAC/ABAC and Segregation of Duties

Enrollment data feeds RBAC role mappings or ABAC attribute evaluations. Privilege-driving attributes require strict controls: employees cannot self-select `department=Security` to gain admin rights; service accounts cannot self-declare `environment=production` without owner approval.

When a role creates a *Segregation of Duties (SoD)* conflict, the workflow must require policy-based approval or resolution even if schema and identity proofing passed.

## 13. Enrollment for external identities and service accounts

### Guest / B2B

A partner worker may sign in using an external IdP, yet the host organization must confirm **active partner relationship, valid sponsor, scoped access, expiration date, and solid identity correlation**. A partner-domain email does not substitute for sponsor approval. When the partner swaps personnel, IAM must revoke the old guest and verify the new principal rather than editing `displayName` to repurpose an old account.

Example: guest `guest-901` under contract `B2B-204` has `approvedUntil=2027-01-31`. If the underlying contract actually expires on `2026-12-15`, the workflow must enforce the contract source rather than preserving access based on the longer requested date.

### Service account / workload identity

Machine accounts have no HR files or personal ID documents. Enrollment data contracts must focus on:

- **Service identity:** `serviceId`, workload ID, purpose, environment, and operating team.
- **Owner:** accountable, authorized individual/unit with handover mechanisms on departure.
- **Credentials:** workload federation, managed identities, or secrets/certificates per policy; avoid static long-lived keys when better options exist.
- **Permissions:** resources, actions, scopes, review periods/expirations, and approvers.
- **Lifecycle:** creation, deployment changes, service transfers, workload decommissioning, and integration revocation.

A CI/CD pipeline asserting `serviceId=payments-export` must be verified against the service registry and trusted workload identity rather than granting production access based on a pipeline-supplied name. When an account exists yet its owner departs, trigger ownership handover or risk review; when a service retires, evaluate terminating associated identities and credentials.

## 14. Security and privacy in validation

Enrollment data can hold names, contact info, HR keys, proofing evidence, or sensitive attributes. Validation must safeguard the **ingestion channel**, **processing pipeline**, and **stored evidence**.

- **Do not trust raw inputs:** bound sizes, types, and structures; prevent injection in queries, paths, logs, and UIs. Use parameterized queries and proper output encoding.
- **Verify submission authority:** distinguish self-registration, HRIS, sponsors, and admins. Each source may update only fields within its authority.
- **Minimize data collected:** ingest only purposeful fields; avoid copying ID scans or biometrics into every IAM store.
- **Do not leak evidence in error messages:** callers receive appropriate reasons without exposing existing users' identifying info.
- **Never log secrets/tokens:** logs capture correlation IDs, error codes, sources, timestamps, and states—never raw credentials or sensitive payloads.
- **Govern exception approvers:** verify authority, log justification and expiration, and prevent self-approval of sensitive privileges.
- **Retention policies:** separate audit-retention records from raw evidence eligible for timely deletion; comply with applicable personal data regulations.

In public error handling, avoid APIs revealing `"this email belongs to employee X"` or `"this staff ID exists"` to unauthorized callers. Full diagnostic details belong in permissioned internal workflows.

## 15. Reconciliation and auditing post-enrollment

Validation ending at `ACCEPTED` is not enough to conclude permissions were configured accurately. Verify outputs across each target system:

| Reconciliation focus | Question | Evidence to store |
| --- | --- | --- |
| Canonical identity | Was the exact `identityId` created or linked without duplicates? | Source key, internal ID, decision record |
| IdP | Do the account's status and auth methods match policy? | IdP account, status, failed events |
| SCIM/applications | Were all target accounts and groups updated to desired state? | Per-target outcomes, correlation ID, actual state |
| RBAC/ABAC access | Does actual access align with policy/approvals? | Access drift, owner, remediation deadline |
| Leaver/revocation | Are any residual accounts, tokens, sessions, secrets, or shares left? | Revocation log and open exceptions |
| Owner/sponsor | Is accountability still clear and valid? | Current owner, review cycle, certification outcome |
| Event history | Can we trace why a value was accepted or rejected? | Source, version, policy, actor, time, decision |

An **audit trail** must tie ingestion to decision and provisioning: `requestId`, `eventId`, authenticated `sourceSystemId`, `sourceSubjectId`/link keys, `identityId`, rule version, errors/warnings, exception approvers, effective timestamps, outbound commands, and actual outcomes. Protect logs and enforce policy-based retention.

Useful operational metrics:

- Rate of enrollment requests accepted, rejected, missing evidence, or pending review by source.
- Count of ambiguous/duplicate records and time to resolve to exact identities.
- Rate of duplicate or out-of-order events handled safely.
- Latency between source event, effective date, and provisioning completion.
- Rate of orphaned app accounts, access drift, and open Leaver requests.
- Count of ownerless service accounts, expired contracts, or overdue credential reviews.

Never optimize "acceptance rate" by skipping checks. Operational success means **accurate, explainable decisions that bring systems to the right state**, not maximizing raw enrollment throughput.

## 16. Worked examples: a Joiner, a Mover, and a Leaver

### Scenario A — Joiner delivered twice

HRIS emits `eventId=evt-101` for employee `EMP-1042`. The service ingests it and creates `identityId=id-58291`, yet a network drop occurs before HRIS receives the response. HRIS replays the same event.

**Correct outcome:** the system detects the duplicate event or source-key constraint, returns the existing decision, and **creates no extra identity/account**. Auditing shows one source decision and two deliveries tied to the same canonical identity. If the replay carries a different payload, check consistency and version rules; never overwrite silently.

### Scenario B — Mover with out-of-order event

An employee already transferred from `SALES` to `FIN` at `sourceVersion=53`, yet a delayed event with `sourceVersion=52` arrives requesting `departmentCode=SALES`.

**Correct outcome:** reject the stale data when the source contract defines monotonically increasing per-subject versions; keep the newer state and do not restore Sales permissions. If source metadata cannot establish order, query the authoritative source or route to conflict handling.

### Scenario C — Leaver with lingering active session

A partner contract ends; the sponsor submits a valid revocation event. IAM updates the guest to blocked access, the IdP blocks new logins, and SCIM sets `active=false`, yet a target app retains an active session.

**Correct outcome:** the workflow must flag the incomplete target state and handle sessions/tokens per app capability, raising alerts for insufficient revocation and logging completion or exceptions. **Passing input validation does not mean offboarding passed.**

### Scenario D — Service account requesting production access

An enrollment request for `svc-report-upload` is syntactically valid, names a departed engineer as owner, specifies `environment=production`, and requests write access to all buckets.

**Correct outcome:** check the owner against HRIS/service registry, require an authorized replacement owner, verify the service exists, constrain resource scope, and evaluate access approvals. Never grant privileges simply because all JSON fields are populated.

## 17. Enrollment data validation design checklist

When deploying a new enrollment flow, the IAM team should answer specifically:

1. **Source:** Who emits messages and by what mechanism does IAM authenticate genuine source authority?
2. **Contract:** Are schemas, types, enums, size bounds, required/optional rules, and `null` semantics defined per identity type?
3. **Identity:** What are the stable source keys, uniqueness namespaces, and rules for duplicates, email changes, rehires, and bad merges?
4. **Proofing:** Which verification outcome does this principal type require, when is it issued, and when is re-verification needed?
5. **Semantics:** Are timestamps, statuses, and manager/partner/service references valid at effective time?
6. **Attribute authority:** Which sources own `employmentStatus`, `department`, `partnerId`, `ownerId`, and permissions? How are conflicts resolved by policy?
7. **JML:** Do Joiners avoid premature activation, Movers revoke old access, and Leavers prioritize blocking access while guarding against stale reactivations?
8. **Authorization:** Are data validation, role approvals, SoD checks, and RBAC/ABAC decisions separated?
9. **Idempotency:** Do retries, late events, concurrent updates, transactions, and outbox patterns prevent duplicate records or dropped provisioning commands?
10. **Target systems:** Are mappings to IdP/SCIM/APIs tested and reconciled post-execution?
11. **Security:** Do APIs, logs, error messages, evidence storage, and personal data handling follow least privilege and data minimization?
12. **Operations:** Are review queues, owners, SLAs, decision trails, and drift metrics in place?

**Enrollment data validation is the gateway admitting principals into identity governance.** This gate is trustworthy only when combining source authentication, data contracts, semantic checks, authoritative sources, identity correlation, and lifecycle policies. When these conditions are tracked and coordinated with IdP, SSO, SCIM, RBAC/ABAC, service account governance, reconciliation, and auditing, organizations create the right accounts, grant the right permissions, adjust on time, and curb residual access across JML changes.
