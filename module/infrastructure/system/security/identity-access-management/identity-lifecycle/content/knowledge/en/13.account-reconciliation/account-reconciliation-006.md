# Detecting Attribute Drift in Account Reconciliation

> **Chapter: Account reconciliation.** In **Identity and Access Management (IAM)**, **attribute drift** occurs when one or more attributes of an identity or account at a target system do not match the **value that should exist according to authoritative sources and current policies**. Detecting drift helps curb misassigned identities, RBAC/ABAC decisions made on stale data, out-of-scope access grants, and residual access after Joiner–Mover–Leaver.

## Learning Objectives

After this lesson, you can:

1. Distinguish **attribute drift**, **identity-correlation conflict**, **entitlement drift**, and **valid synchronization lag**.
2. Identify authoritative sources **per attribute**, construct desired values, and collect actual values across HR, IAM, IdP, SCIM, and applications.
3. Design normalized comparisons accounting for persistent identifiers, tenants, null/absent, multivalued attributes, timestamps, and observation completeness.
4. Relate attribute drift to **Joiner–Mover–Leaver** risks, RBAC/ABAC, least privilege, and auditing.
5. Classify discrepancies by impact, remediate manually or sync automatically per **field ownership**, verify results, and avoid bidirectional overwrite loops.
6. Apply an end-to-end process to detect, remediate, measure, and monitor drift in distributed systems.

## 1. What Is Attribute Drift?

An identity may appear simultaneously across multiple systems:

- **HRIS/HCM** records employee ID, department, direct manager, contract type, and effective dates.
- **IAM/IGA** links source IDs to `identityId`, computes lifecycle state, and applies policies.
- **IdP** stores Users, sign-in status, groups, and organizational attributes for SSO.
- **SaaS or internal applications** store local accounts with `userName`, `active`, `department`, `manager`, `tenant`, or attributes synced via SCIM/API.
- **Policy engines** may read `department`, `employmentStatus`, or `tenantId` to enforce ABAC.

For example, HR records that employee **An** transferred from **Support** to **Finance** on 01/12. IAM and IdP updated `department` to Finance, yet CRM still stores Support. That may be **attribute drift**. If CRM uses `department` to decide which customer records An can view, this discrepancy becomes an **authorization risk**, not just a display issue.

Other discrepancies:

| Attribute | Desired value | Target value | Risk |
| --- | --- | --- | --- |
| `department` | FINANCE | SUPPORT | ABAC permissions or approval routing continue using the old department. |
| `manager` | ID-MGR-CHI | ID-MGR-BINH | Wrong person approves access; old manager still views subordinate data. |
| `employmentStatus` | TERMINATED | ACTIVE | Target continues permitting access after Leaver. |
| `endAt` | 2026-12-31 | Missing value | Contractor may retain access past expiration. |
| `tenantId` | tenant-b | tenant-a | User assigned to wrong organization/data scope. |
| identity link | HRIS:EMP-2041 | Linked to EMP-2042 | Risk of granting or revoking permissions for the wrong person. |
| `displayName` | An Nguyen | An N. | Primarily affects UI display unless used as a key or access condition. |

**Not every difference is drift needing repair.** Two systems may format display names differently by design; an update may sit within an acceptable synchronization lag window. You must evaluate *authoritative source*, *transformation rules*, *effective time*, *observation confidence*, and *attribute impact* before concluding.

### Distinguishing Four Problem Types

| Problem | Nature | Example | Handling direction |
| --- | --- | --- | --- |
| **Attribute drift** | Normalized attribute value at target differs from normalized desired value. | HR shows Finance, IdP still shows Support. | Reconcile field, check freshness, sync from the right source. |
| **Identity-correlation conflict** | Unsure which identity owns an account, or mapping is wrong. | A SCIM User shares `externalId` with two HR persons. | Halt auto-edits, verify identity and mapping. |
| **Entitlement drift** | Actual roles, groups, or permissions differ from policy. | An retains `SupportAdmin` role. | Revoke/grant via workflow, check SoD and approvals. |
| **Synchronization lag** | New value has not yet reached target within expected latency window. | SCIM update awaiting app processing. | Track pending, retry readback, do not mark permanent drift prematurely. |

These types are **related yet distinct**: drifted `department` can cause entitlement drift; excess roles may persist even after `department` is fixed. Therefore, verifying one field does not prove all access rights are valid.

## 2. Defining Authoritative Sources Per Attribute

To detect drift, first answer **who holds authority to decide the right value**. Never call HR or the IdP the source of truth for *all* fields.

| Attribute | Common authoritative source | Design notes |
| --- | --- | --- |
| `personId`, `employmentType` | HR / contract management system | Do not derive from email or username. |
| `department`, `position`, `lineManager` | HR or delegated organizational source | Needs effective timestamp; matrixed projects may have separate sources. |
| `startAt`, `endAt`, `employmentStatus` | HR / contract registry | Used to compute JML, activation, and access expiration. |
| `identityId`, account mappings | Identity governance / IAM system | Must protect uniqueness and link history. |
| proofing result | Delegated identity proofing process/unit | Do not infer from successful MFA sign-in. |
| authenticator enrollment, sign-in control | IdP / authentication system | Does not determine job title or contract. |
| approved role/entitlement | Policy engine/IGA, resource owner, PAM by privilege type | Must follow approvals and expiry; never treat current state as policy. |
| app-specific profile | Application owning that data | Validly differs from similarly named HR attributes. |
| workload owner, service purpose | Service registry / technical owner | Machine accounts do not have an HR line manager in the usual sense. |

**Field ownership** maps which source may write and which may only read each attribute. If HR owns `department` yet a SaaS admin can edit `department` directly, the system should treat that manual edit as an **exception/drift** or sync back via an approved workflow—never arbitrarily pick the "newest" value from any source.

### Conceptual Mapping Configuration

The following example only illustrates an internal configuration idea, not a SCIM standard:

~~~yaml
attributeRules:
  - field: department
    authority: HRIS
    target: IDP.user.department
    transform: organizationalCodeMap
    compareAs: enum
    affectsAuthorization: true
  - field: manager
    authority: HRIS
    target: SAAS.enterpriseUser.manager.value
    transform: resolveManagerToTargetUserId
    compareAs: targetReference
    affectsAuthorization: true
  - field: displayName
    authority: HRIS
    target: CRM.user.displayName
    transform: allowedDisplayNameFormat
    compareAs: normalizedText
    affectsAuthorization: false
~~~

In implementation, each rule also requires namespace/tenant, missing-value handling, normalization, error handling, allowed lag, and an owner. The **manager** field typically needs resolving from the manager's HR ID to their specific User ID in the target system; comparing two ID strings from different namespaces directly is wrong.

### Desired State Is Not a Copy of Another System

Suppose the IdP shows `department=Support` and CRM also shows `Support`, yet HR moved An to Finance. **Two systems agreeing does not prove they are right.** Desired state must be computed from current authoritative sources, mapping rules, and effective timestamps. Conversely, if HR's future-dated transfer has not taken effect yet, today's active `department` must not be flagged as drift.

## 3. Before Comparing: Link the Right Identity and Account

Detecting attribute drift by comparing two different people can cause worse damage than missing drift. Every reconciliation must verify **identity correlation**.

A reliable link may traverse:

~~~mermaid
flowchart LR
    H["HRIS<br/>source + personId"] --> I["IAM<br/>identityId"]
    I --> P["IdP<br/>subject / User ID"]
    I --> S["SCIM service provider<br/>User.id / externalId"]
    I --> C["Local application<br/>localAccountId"]
    H --> E["Expected attributes<br/>version + effectiveAt"]
    P --> O["Observed attributes"]
    S --> O
    C --> O
    E --> D["Compare per rules"]
    O --> D
    D --> F["Drift findings<br/>and risk severity"]
~~~

### Non-Interchangeable Identifiers

- **`source + personId`:** key in HR/contract source. A `personId` may not be unique outside its issuing source.
- **`identityId`:** internal key of the IAM system, stable across the lifecycle.
- **IdP subject/User ID:** identifier at an issuer/IdP; requires issuer and tenant context.
- **SCIM `id`:** resource ID assigned by the SCIM service provider; not automatically equal to `employeeId`.
- **SCIM `externalId`:** value supplied by the provisioning client for correlation; requires verifying namespace, source, and uniqueness.
- **`localAccountId`:** account key at a specific application.
- **`email`, `userName`, `displayName`:** can change, collide, or be reused; should not serve as sole evidence for merging or overwriting accounts.

For example, HR code `EMP-2041` does not imply SCIM User has `id=EMP-2041`. A connector might map `EMP-2041` to SCIM `id=49fd3`, while `externalId` stores `EMP-2041`. If two accounts in the same tenant share the same `externalId`, open an **identity conflict** before updating `department` or disabling an account.

**Safety rule:** When account linking is insufficiently reliable, mark **`UNRESOLVED_IDENTITY`**; never auto-edit or delete attributes of a User found solely by name or email.

## 4. Normalizing to Avoid False Discrepancies

Systems often store the same meaning in different formats. The engine must separate **meaningful differences** from **formatting differences**, without over-normalizing away critical distinctions.

| Attribute type | Desired | Observed | Appropriate handling |
| --- | --- | --- | --- |
| Department code | `FINANCE` | `FIN` | Apply approved mapping table; do not compare raw text directly. |
| Timestamp | `2026-12-01T08:00:00+07:00` | `2026-12-01T01:00:00Z` | Same instant; compare timestamps after conversion. |
| Display name | `Nguyễn Văn An` | `Nguyễn  Văn An` | Whitespace may be normalized for display if permitted by rule. |
| Email | `An@Example.Org` | `an@example.org` | Use only policy/provider-confirmed normalization rules; do not strip dots or plus tags arbitrarily. |
| Manager | `HR:EMP-1004` | `SCIM:scim-u-771` | Resolve mapping to the same identity/target ID before comparing. |
| Group list | `[A, B]` | `[B, A]` | If semantics are a set, compare elements rather than order. |
| Status | `TERMINATED` | `active=false` | Requires product semantic mapping, not raw string comparison. |
| Tenant | `tenant-a` | `tenant-b` | Genuine difference; never ignore namespace. |

### Distinguishing Absent, Null, Empty, and Unknown

This is a frequent source of reconciliation errors:

| State | Possible meaning | Handling |
| --- | --- | --- |
| **Absent** | Field not returned due to projection/filter, read permissions, or unsupported schema. | Do not conclude target value is empty; verify readability. |
| **Null** | System explicitly indicates no value or requests clearing per convention. | Compare per field/API definition; do not blindly equate with absent. |
| **Empty string** | Empty string stored or returned. | May be an invalid value for mandatory fields. |
| **Empty collection** | Observed multivalued set is empty. | Meaningful only if scan is guaranteed complete. |
| **Unknown / incomplete** | Unreadable or insufficient evidence. | Keep inconclusive; retry/investigate observation. |
| **Explicit value** | Specific value with clear provenance. | Normalize and compare per rule. |

For example, a SCIM response requesting only `userName` omits `department`. You cannot infer `department` was deleted merely because the field is absent. Similarly, missing pages in a multivalued query cannot be interpreted as removed groups.

### Minimum Normalization Steps

1. **Select the right rule by field, identity type, tenant, and target system.**
2. **Verify provenance:** which source provided the data, effective time, version, and read mechanism.
3. **Preserve raw values per retention policy** or protected references to explain conclusions; use normalized values only for comparison.
4. **Apply versioned mappings:** organization codes, statuses, contract types, manager IDs, and tenant dictionaries.
5. **Specially tag unreadable/missing values**, avoiding collapsing everything into `null`.
6. **Check security semantics:** for case/Unicode or email, apply only provider-compatible rules; for security codes/tokens, never lowercase arbitrarily.
7. **Bind results to `sourceVersion` and `observedAt`** to avoid comparing a future value against a past snapshot.

## 5. Effective Time, Freshness, and Eventual Consistency

HR, IAM, and SaaS systems usually sync asynchronously. A difference appearing briefly after Mover may be *pending sync*, or it may be an urgent bug if it preserves admin rights after Leaver.

Timestamps to record:

- **`sourceEffectiveAt`:** when does the HR value take business effect?
- **`sourceVersion`:** what is the latest source record/event?
- **`ingestedAt`:** when did IAM receive the data?
- **`provisionedAt`:** when was the change sent/applied to the target system?
- **`observedAt`:** when was the target snapshot read?
- **`verifiedAt`:** by when was the right value/condition confirmed?

For instance, An transfers to Finance at 08:00. A CRM snapshot read at 07:58 showing Support **is not evidence of post-Mover drift**. A 08:05 snapshot showing Support may sit within an acceptable sync window; a 10:00 snapshot still showing Support past expected lag is an actionable finding.

### Preventing Out-of-Order Events

Webhooks can arrive duplicated or out of order:

~~~text
HR event v41: department = Support
HR event v42: department = Finance
Connector receives v42 first, then receives v41 again
~~~

If the connector applies `v41` last simply because it arrived later, it introduces new drift and may restore old permissions. Use **authoritative versions/timestamps**, conditional update guards, or per-subject queues. In reconciliation, when a stale snapshot is detected, never treat outdated data as desired state.

### Eventual Consistency Traps

- Do not mark **`VERIFIED`** merely because a PATCH command returned success.
- Do not treat a pending difference below the lag threshold as a permanent failure.
- Never allow excess access post-Leaver to persist indefinitely under the excuse "syncing."
- If an API only returns stale cached data, account for freshness limits or use an appropriate alternative observation source.
- When all accounts are scanned yet entitlements or attributes are incomplete, conclude **partial coverage**, not full account compliance.

## 6. End-to-End Attribute Drift Detection Flow

~~~mermaid
flowchart TD
    E["JML event / scan schedule / alert"] --> S["Load authoritative source<br/>and current version"]
    S --> R["Resolve identity and target account<br/>namespace + local ID"]
    R --> C{"Link certain?"}
    C -->|No| U["IDENTITY_CONFLICT<br/>manual review"]
    C -->|Yes| D["Compute desired attributes<br/>field ownership + effectiveAt"]
    D --> O["Read observed attributes<br/>and completeness metadata"]
    O --> Q{"Snapshot complete and reliable?"}
    Q -->|No| X["OBSERVATION_INCOMPLETE<br/>retry / owner"]
    Q -->|Yes| N["Normalize per field rules"]
    N --> F["Diff per field<br/>and RBAC/ABAC impact"]
    F --> T{"Meaningful drift?"}
    T -->|No| V["MATCH / VERIFIED<br/>store readback"]
    T -->|Yes| H["Classify risk, source, and owner"]
    H --> K{"Auto-fix allowed?"}
    K -->|No| M["Manual review / approval<br/>compensating controls if needed"]
    K -->|Yes| P["Remediate idempotently<br/>per field owner"]
    P --> B["Readback and re-check<br/>latest desired state"]
    B --> Z{"Matched?"}
    Z -->|Yes| V
    Z -->|No| Y["PARTIAL_FAILURE<br/>retry and escalation"]
~~~

### Step 1 — Select Scope and Rules

Define identity types (employees, contractors, workloads), sources/destinations, in-scope attributes, read/write permissions, and owners. Use an approved field catalog instead of pulling every API attribute and auto-editing fields you do not understand.

### Step 2 — Compute Point-in-Time Desired State

Read current HR/contract sources and JML events; apply transformation rules and approvals. If a Mover has a future effective date, update desired state only when policy allows. For effective Leavers, desired access must reflect access termination—never let stale jobs re-enable accounts.

### Step 3 — Verify Identity Correlation

Use source keys, `identityId`, issuer/tenant, and local account IDs. If duplicate or conflicting accounts exist, never auto-merge, alter attributes, or lock an unidentified person's account. For high-risk cases, use an investigation workflow and restrict access **within verified scope**.

### Step 4 — Read Complete Observed State

Use valid APIs/directories, ensuring pagination, filters, schemas, read permissions, and observation timestamps. Capture reliability metadata: partial responses, unsupported app fields, cached data, or fetch timeouts must be recorded.

### Step 5 — Normalize and Diff

Apply per-field mappings; compare states attribute-by-attribute rather than comparing raw JSON strings. For `manager`, compare resolved references; for multivalued fields, compare elements by semantics; for timestamps, compare instants; for account status, apply mappings factoring in actual target behavior.

### Step 6 — Classify and Decide

Prioritize drift affecting identity binding, Leaver status, tenant, ABAC, and privileged access. Display attributes can be processed in batches. For app-owned fields, do not overwrite from HR unless policy permits.

### Step 7 — Remediate and Verify

Update via appropriate APIs, deduplicate by task key, re-check the latest lifecycle/version, and **read back the target state**. If results still diverge, retain the error state with reason and owner; never hide it behind a generic success flag.

## 7. Detecting Drift with SCIM and IdP

**SCIM (System for Cross-domain Identity Management)** provides a `User`/`Group` model and API for provisioning, updating, and querying accounts. Many SaaS platforms support SCIM, yet **not every app stores the same attributes or shares identical semantics**.

### Example of Observing a SCIM User

Illustrative User response:

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User",
    "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"
  ],
  "id": "scim-an-77",
  "externalId": "EMP-2041",
  "userName": "an@example.org",
  "active": true,
  "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User": {
    "employeeNumber": "EMP-2041",
    "department": "Support",
    "manager": {
      "value": "scim-binh-15",
      "displayName": "Binh"
    }
  }
}
~~~

Suppose HR currently has **`department=Finance`**, **`manager=EMP-1005`** (Chi), and the mapping table confirms **`EMP-1005 → scim-chi-21`** at this SaaS app. Reconciliation finds two drifts:

1. **`department`:** `Support` at target vs. `Finance` per mapping.
2. **`manager`:** `scim-binh-15` at target vs. desired `scim-chi-21`.

Do not draw conclusions solely by reading `manager.displayName`, as that is a display label; **`manager.value`** references the manager's `User` resource at the SCIM service provider. Likewise, **`id`**, **`externalId`**, and **`userName`** carry distinct meanings; verify identity mapping before any update.

### Field-Scoped Updates and Re-Verification

When rules are approved and the service provider supports it, `department` can be updated via an illustrative SCIM PATCH:

~~~http
PATCH /scim/v2/Users/scim-an-77 HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer [REDACTED]

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "replace",
      "path": "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User:department",
      "value": "Finance"
    }
  ]
}
~~~

This is a conceptual example; the target system must support the corresponding schema, path, and update capability. For `manager`, resolve the manager's existing target record before updating the reference. After PATCH, perform a GET/readback to confirm the value, check whether an app rule overwrote it, and inspect impacted permissions.

### SCIM Limitations

- **SCIM `active`** is not a default mirror of HR status; mapping may depend on pending activation, suspension, Leaver, and app policy.
- **SCIM is not an identity proofing system**; `active=true` does not prove the user passed sufficient identity verification.
- **SCIM does not guarantee effective access**: direct roles, ACLs, sessions, PATs, tokens, and app caches may sit outside `User`/`Group` resources.
- **SSO/OIDC/SAML** transfers authentication results/claims; claims in existing sessions may keep pre-Mover `department`. Updating a SCIM `User` does not necessarily refresh active tokens/sessions immediately.
- Field reconciliation must know **which apps may write back**: a user-editable profile field should not be treated as HR drift unless policy explicitly assigns HR ownership.

## 8. Classifying Drift by Security Impact

Not all discrepancies carry equal severity. A stale display name differs in risk from an account status or tenant attribute governing access.

| Drift category | Example | Impact | Response |
| --- | --- | --- | --- |
| **Identity binding** | `externalId`/account mapping points to wrong person. | May grant or lock access on the wrong subject. | Prioritize investigation, block auto-edits, control verified paths. |
| **Lifecycle status** | HR shows Leaver yet app has `active=true`. | Residual access post-termination. | Prioritize lock/revocation, handle sessions/credentials and readback. |
| **Tenant / organizational scope** | Wrong `tenantId`, wrong `department` used by ABAC. | Out-of-scope data reads or actions. | Fix field, re-check permissions and policy caches. |
| **Manager / approver relationship** | Former manager still receives approval requests. | Wrong approver, inappropriate subordinate visibility. | Update mapping, reroute pending approvals, review dependent access. |
| **Contract end date** | Contractor lacks `endAt`. | No automated revocation deadline. | Verify source, enforce expiry policy, investigate exception. |
| **Authentication attribute** | Recovery email belongs to wrong person. | Risk of account takeover or recovery abuse. | Protect recovery flow, verify owner and update source. |
| **Display/profile** | Display name formatting differs. | Mostly UI confusion, occasionally business impact. | Handle per rules and standard scan cadence. |

**Risk conclusions must rest on how the application uses the attribute.** If a system merely displays `department`, drift may be low impact; if ABAC uses `department` to authorize viewing invoices, the same drift is an access control vulnerability.

### Consequences for RBAC/ABAC

**RBAC** typically assigns permissions via roles; HR attributes may govern which roles are assigned. **ABAC** directly evaluates subject, resource, and context attributes at access time.

Pseudocode example:

~~~text
ALLOW invoice.read WHEN
    subject.lifecycleStatus = ACTIVE
    AND subject.department = FINANCE
    AND subject.tenantId = invoice.tenantId
    AND subject.proofingRequirementSatisfied
    AND session.authStrength sufficient for data
ELSE DENY
~~~

If `department` at the app remains Support after Mover, it can cause **missing valid access**; worse, if policy relies on Support to grant viewing support data, it can preserve **stale unneeded access**. Thus, after fixing attributes, recompute desired access, check roles/ACLs, and confirm enforcement points use fresh values.

## 9. Detecting Drift Across Joiner–Mover–Leaver

| Lifecycle event | Attributes to check | Typical discrepancy | Handling requirement |
| --- | --- | --- | --- |
| **Joiner** | `personId`, `identityId`, `tenant`, `department`, `manager`, `startAt`, `active`. | Account created for wrong person, missing manager, or activated before start date. | Verify proofing/source, correlate, match timing, minimal baseline access. |
| **Mover** | `department`, `title`, `manager`, `cost center`, `tenant`, `project scope`. | Retains old department or manager, causing stale roles/ABAC. | Sync new attributes, remove invalid access, update approvals. |
| **Leaver** | `employmentStatus`, account `active`, `endAt`, owner, related credentials. | App remains active, unexpired tokens, local accounts outside inventory. | Prioritize access blocking, revoke and verify actual state. |
| **Rehire** | source person mapping, account link, effective start. | Auto-reopens old account by email, restoring old access. | Verify right-person link and grant access per current job. |
| **Service owner change** | `serviceOwner`, workload identity, trust/role mapping. | Former owner departed yet credentials remain known. | Transfer owner, rotate credentials as appropriate, review machine access. |

### Joiner: Pre- and Post-Provisioning Checks

Before creating a User in IdP or sending SCIM, verify source identifiers and mandatory fields; if `manager` cannot resolve or `department` is undefined, place in a pending-data state per policy. After provisioning, read back to confirm the account was created for the **right identity**, in the approved activation state and scope.

### Mover: Detecting Access Relying on Stale Attributes

An changes departments; HR updates `department` and `manager`. The engine must:

1. Check `sourceVersion` and change effective time.
2. Compare org attributes across IdP and target apps.
3. Fix drift per field ownership and monitor issued caches/claims.
4. Recompute roles/permissions per RBAC/ABAC; revoke old group access and grant new access upon approval.
5. Reconcile effective permissions, not just confirm the `department` string changed.

### Leaver: Accurate Fields Alone Do Not Guarantee Revocation

HR may record `TERMINATED` and SCIM show `active=false`, yet the departed user retains a PAT or an app session. In that case, **attribute drift is resolved** while **residual access persists**. Leaver workflows must extend reconciliation across accounts, sessions, tokens, credentials, and local permissions per target capability.

**Do not wait to finish fixing a display drift before revoking Leaver access.** Prioritize dangerous access paths and effective cutoff times.

## 10. Detection Algorithm and Safe Remediation Rules

The following pseudocode illustrates the logic of an **attribute drift** check. It is not full SCIM/IdP production code:

~~~text
detectAttributeDrift(identityId, targetSystem):
    identity = loadIdentity(identityId)
    latest = loadAuthoritativeLifecycle(identity.sourceKey)
    rules = loadApprovedFieldOwnershipRules(targetSystem)

    link = resolveAccountWithStableKeys(
        identity,
        targetSystem,
        issuerAndTenant
    )
    if link.ambiguous:
        openIdentityConflictCase(identityId, targetSystem)
        return IDENTITY_CONFLICT

    snapshot = fetchTargetAttributes(
        link.localAccountId,
        requiredFields=rules.fields
    )
    if not snapshot.complete or snapshot.stale:
        recordObservationGap(snapshot)
        return OBSERVATION_INCOMPLETE

    findings = []
    for rule in rules:
        expected = deriveFromAuthority(rule, latest)
        actual = readObservedField(snapshot, rule.field)

        if actual.isUnknown or expected.isUnresolved:
            findings.add(INDETERMINATE(rule.field))
            continue

        normalizedExpected = normalizeForField(rule, expected)
        normalizedActual = normalizeForField(rule, actual)

        if not semanticEquals(rule, normalizedExpected, normalizedActual):
            findings.add(DRIFT(
                field=rule.field,
                expected=normalizedExpected,
                observed=normalizedActual,
                risk=assessImpact(rule, latest)
            ))

    for finding in findings:
        if finding.isDrift:
            routeToOwnerOrRemediate(
                finding,
                expectedSourceVersion=latest.version
            )

    verification = readBackAfterSafeChanges(targetSystem)
    audit(identityId, rules.version, findings, verification)
    return summarize(findings, verification)
~~~

### Rules for Automated Remediation

- **Never auto-fix when identity mapping is ambiguous.** A linking error can cause the tool to edit data or disable someone else's account.
- **Never write fields the connector does not own.** For instance, user-edited SaaS profile fields may validly differ from HR data.
- **Never auto-grant privileged permissions solely because an attribute or role looks missing.** Policies, approvals, and SoD must still pass.
- **Never write using an old `sourceVersion`.** Before creating/enabling an account, re-read the latest lifecycle state and block if Leaver is effective.
- **Never clear data on incomplete observations.** API timeouts or missing read permissions are not proof of field absence.
- **Never retry infinitely.** Distinguish transient errors from data conflicts, policy rejections, and targets not supporting a field.
- **Never mark success solely from a write response.** Read back and verify impacted authorization consequences.

### Competing Two-Source Write Loops

For example, HR manages `department`, yet another app sync continuously reverts IdP `department` to Support. Reconciliation may fix it back to Finance every hour only for drift to return minutes later.

The solution is identifying **source of authority, field ownership, and competing writers**, auditing actors making changes, fixing the source rule, and blocking the unauthorized write path. Never sustain an infinite "ping-pong update" loop; it floods logs and produces unstable access decisions.

## 11. Tracking Drift Findings and Audit Evidence

A finding should hold enough data to answer:

- **Who?** `identityId`, authoritative source, target account/local ID, tenant.
- **Which field?** canonical field name, mapping rule, data type, semantics.
- **Which values?** normalized expected/observed, while protecting personal data and secrets.
- **Based on what?** `sourceVersion`, `effectiveAt`, `observedAt`, snapshot completeness, policy version.
- **What risk?** impact on sign-in, permissions, tenant, approvals, or merely UI display.
- **Who is accountable?** owner, resource owner, service desk, or IAM team.
- **What was done?** action, approval, timestamps, status, readback, and follow-up deadline.

Example internal finding record, **not a protocol standard**:

~~~json
{
  "findingId": "drift-01294",
  "identityId": "ID-AN-2041",
  "sourceKey": "HRIS:EMP-2041",
  "sourceVersion": 42,
  "target": {
    "system": "CRM",
    "tenant": "tenant-b",
    "localAccountId": "crm-u-903"
  },
  "attribute": "department",
  "expected": "FINANCE",
  "observed": "SUPPORT",
  "effectiveAt": "2026-12-01T08:00:00+07:00",
  "observedAt": "2026-12-01T08:30:00+07:00",
  "ruleVersion": "attr-map-v8",
  "observationComplete": true,
  "classification": "AUTHORIZATION_RELEVANT_DRIFT",
  "status": "ACTION_REQUIRED",
  "owner": "IDENTITY_OPERATIONS",
  "correlationId": "mover-2041-v42"
}
~~~

In production, not every expected/observed value should be stored verbatim. For sensitive data, store reference codes, controlled hashes, or appropriate error descriptions; protect logs, restrict read access, and set retention periods.

### Operational Metrics

| Metric | Meaning | Notes |
| --- | --- | --- |
| **Attribute coverage** | Percentage of critical fields/targets with complete observability. | Do not count API-unsupported fields as verified. |
| **Drift detection latency** | Lag from when source change takes effect to drift detection. | Distinguish from webhook arrival time. |
| **Time to remediate** | Time from finding until readback succeeds. | Prioritize lifecycle/authorization drift. |
| **Critical drift count** | Discrepancies involving identity binding, active state, tenant, privileges. | Investigate actual access impact. |
| **Repeated drift rate** | Discrepancies fixed then reappearing. | Hunt competing writers or bad mappings. |
| **Unresolved identity conflicts** | Accounts unmappable with certainty to an identity. | Do not auto-fix by email; monitor risky access. |
| **Observation gaps** | APIs missing fields, missing pages, fetch errors, stale data. | Protects against false absent conclusions. |
| **Incorrect remediation incidents** | Editing the wrong field/person/tenant. | Measures mapping quality and approval controls. |
| **Residual access after JML** | Access lingering after Mover/Leaver due to attribute or permission drift. | Combine with entitlement/session/credential reconciliation. |

Scan cadence should be risk-based: fields governing sensitive access decisions or Leavers generally require tighter monitoring than `displayName`. Do not enforce one fixed threshold across all applications.

## 12. Practice Scenarios

### Scenario A — Department Drift After Mover

**Context:** HR records An transferred to Finance at 08:00; IdP shows Finance; CRM still shows Support at 09:30. CRM uses `department` as an ABAC condition.

**Question:** What conditions establish meaningful drift and how should it be handled?

**Hint:** Verify HR version, effective time, allowed sync lag, CRM readback completeness, and department mapping. If drift exceeds valid limits, update per field ownership; simultaneously evaluate old ABAC/roles, caches, and active sessions—do not stop at updating the `department` string.

### Scenario B — Manager Display Differs Yet Reference Matches

**Context:** HR calls the manager "Nguyễn Thị Chi," while SaaS displays "Chi Nguyen." Both reference the same identity and SCIM User ID.

**Question:** Must manager relationship drift be flagged?

**Hint:** No. Compare manager references via identity mapping, not just `displayName`. If synchronizing display labels is desired, handle via a separate rule with appropriate priority.

### Scenario C — Field Not Returned

**Context:** The connector calls an API fetching `userName` and `active`; the response lacks `endAt`. The engine flags `endAt` as deleted and auto-updates the account.

**Question:** What is wrong?

**Hint:** Missing fields may result from projections or unsupported APIs, not proof of `null`. Distinguish absent/unknown and verify schema/observability before diffing/remediating.

### Scenario D — Two Users Sharing `externalId`

**Context:** A SaaS app has two accounts sharing `externalId=EMP-2041`; one has admin privileges.

**Question:** Can we pick the first account and sync `department`?

**Hint:** No. This is an identity-correlation conflict. Reconcile source, tenant, local ID, linking evidence, and owner; avoid erroneous edits or lockouts. Confirmed access paths pose a risk needing controlled workflow containment.

### Scenario E — Leaver Has `active=false` Yet Retains Access

**Context:** HR confirms Leaver and SCIM User shows `active=false`. However, Git still accepts an old PAT.

**Question:** Can we conclude attribute reconciliation ensured offboarding?

**Hint:** No. Account state may match while residual access remains. Token/credential reconciliation, proper revocation, and separate Git access verification are required.

### Scenario F — Continuous Overwrite Loop

**Context:** IAM sets `department=Finance`; another integration reverts it to Support hourly, and reconciliation keeps fixing it back to Finance.

**Question:** What is the sustainable fix?

**Hint:** Identify writers and field owner; inspect logs, write permissions, and mapping configs. Fix the competing writer or restrict update permissions. Do not just increase reconciliation frequency.

## 13. Self-Check Questions

**1. Do two systems both showing `department=Support` prove the data is correct?**

No. You must verify against the authoritative source, version, and effective time; both may have synced from an old snapshot.

**2. Why shouldn't `managerEmployeeId` and SCIM `manager.value` be compared as ordinary strings?**

Because they belong to two different namespaces. Resolve the HR manager to the service provider's right User ID and compare in the same frame of reference.

**3. If a target API omits `department`, can that be treated as "department deleted" drift?**

Not automatically. Verify whether the API requested and is authorized to read that field; if unclear, conclude `observation incomplete`.

**4. An attribute matches, yet old roles remain after Mover. Is the account completely accurate?**

Not yet. Attribute and entitlement drift are two distinct check layers; evaluate roles, ACLs, sessions, and effective access.

**5. Why store `sourceVersion` and `effectiveAt` on a finding?**

To distinguish fresh vs. stale snapshots, prevent out-of-order event processing, and compare values at the right business timestamp.

**6. When identity mapping is ambiguous, should accounts be auto-deleted by email?**

No. Evidence-based identity resolution and risk controls are required; emails can change or be reused.

**7. For Leavers, why is `active=false` insufficient?**

Because separate local accounts, issued tokens, sessions, or credentials may still work; each access path must be checked and revoked.

## Takeaways

- **Detecting attribute drift** means comparing **desired values from authoritative sources** against **actual values of the right account**, after normalizing by semantics and effective time.
- **Field ownership, identity correlation, and versioned mappings** make diffs meaningful; never use email/`displayName` as the sole correlation key.
- **Absent, null, empty, unknown, pending, and mismatch** must be separated; incomplete observations prove neither deletion nor compliance.
- **Joiner** requires accurate sources, attributes, and activation; **Mover** must sync org attributes and revoke old access; **Leaver** requires verified absence of remaining access.
- **SCIM/IdP/SSO** support accounts, sync, and login; **RBAC/ABAC** may consume attributes to enforce access. Fixing a field does not guarantee revoking all tokens, sessions, or privileges.
- **Risk classification, owner-aligned remediation, idempotency, version checks, readback, and audit** resolve drift without editing the wrong person, over-provisioning, or triggering sync loops.
