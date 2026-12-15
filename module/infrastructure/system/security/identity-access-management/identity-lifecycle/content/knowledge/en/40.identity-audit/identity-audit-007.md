# Provisioning Evidence in Identity Audits: Proof of Identity and Access Provisioning

**Provisioning evidence** is the auditable dossier proving that creating, updating, or activating an account and granting entitlements in a target system **originated from a valid need, was approved per policy, executed for the exact subject, and verified post-execution**. Evidence does not merely answer "did the connector run successfully?" but also answers **who requested it, for whom, which permissions, why, who approved, which policy applied, what the target system actually contains, and whether access works within exact scope**.

For example, employee An joins Accounting. HRIS emits a **Joiner** event; IAM verifies identity, selects role `invoice-reader`, obtains sensitive access approval if needed, and invokes SCIM/connector to create an ERP account. An HTTP success response only shows the technical step was accepted. To prove accurate provisioning, the audit requires **account readback, effective roles, tenant, status, timestamps, and permission test results in ERP**. If ERP automatically assigns `invoice-admin` beyond the request, provisioning fails least privilege even though the connector returned success.

Within the **Identity and Access Management (IAM)** module under **Joiner–Mover–Leaver (JML)**, Provisioning evidence belongs to **Identity audit** and connects **identity proofing, IdP, SSO, SCIM, RBAC/ABAC, approval workflows, service/machine identities, access reviews, authorization logs, and account reconciliation**. It serves as evidence of the **provisioning process and achieved outcome**, not a license to keep access forever: permissions must continue being evaluated and revoked when relationships or duties change.

## 1. What Does Provisioning Evidence Prove?

A trustworthy evidence set must allow testing these objectives:

1. **Legitimacy:** valid identity/workload and clear business justification exist.
2. **Authorization:** an authorized person or policy permitted creation/granting.
3. **Least privilege:** intended access fits duties, scope, timeframe, and resources.
4. **Correct target:** account was created/updated in the right app, tenant, environment, and subject.
5. **Correct execution:** connector/API executed the exact operation without adding unrequested access.
6. **Effective result:** target readback and, where needed, authorization tests prove actual state.
7. **Traceability:** links source event, request, approval, operation, target, and outcome.
8. **Timeliness:** provisioning completed within appropriate timeframes and not prematurely.
9. **Integrity:** evidence is traceable and protected against unauthorized modification.
10. **Lifecycle consistency:** access remains appropriate as a Joiner becomes a Mover or Leaver.

**Provisioning requested**, **provisioning approved**, **provisioning attempted**, **provisioning succeeded at connector**, and **effective access verified** are distinct milestones; do not collapse them into one "DONE" status.

## 2. Distinguishing Related Evidence Types

| Type | What Does It Prove? | Example |
| --- | --- | --- |
| **Identity source evidence** | Subject/relationship has valid basis | HRIS employee ID, partner contract |
| **Proofing/enrollment evidence** | Verification/registration process ran | Proofing result, without storing excess sensitive docs |
| **Request evidence** | Who asked to create account or grant role | Access request ID |
| **Approval evidence** | Authorized person approved the scope | Approver, timestamp, decision |
| **Policy evidence** | Applied RBAC/ABAC/SoD rules | Policy ID/version, conflict check |
| **Provisioning execution evidence** | What IAM/connector sent and received | Operation ID, sanitized response |
| **Target state evidence** | What actual account/access the app holds | Account readback, group/role list |
| **Authorization evidence** | API allows/denies specific actions | Permit/Deny for test identity |
| **Reconciliation evidence** | How actual rights differ from desired rights | Missing/excess entitlement report |
| **Deprovisioning evidence** | Access was revoked when no longer needed | Disable/revoke + negative test |

Provisioning evidence focuses on **creating and granting accurately**, yet must link cleanly to **deprovisioning evidence** to audit the full lifecycle.

## 3. End-to-End Evidence Chain

```mermaid
flowchart TD
    S[HRIS / Contract / Workload registry] --> I[Identity correlation and eligibility]
    I --> Q[Request and entitlement catalog]
    Q --> P[RBAC / ABAC / SoD / Approval]
    P --> D{Permitted to grant?}
    D -->|No| N[Decision Deny + audit]
    D -->|Yes| C[IAM provisioning plan]
    C --> X[SCIM / Cloud API / App connector]
    X --> R[Target response]
    R --> B[Target readback / effective permissions]
    B --> V{Matches desired state?}
    V -->|No| M[Exception, remediation, retry]
    V -->|Yes| T[Authorization checks and verified evidence]
    M --> B
    T --> A[Audit store: provenance, timestamps, integrity]
    N --> A
```

Every link must be identified via **stable IDs and correlation metadata**. If a system logs only `userCreated=true` without identity ID, request, timestamp, or target account ID, reconstructing decisions is extremely difficult.

## 4. Data Sources Used as Evidence

| Source | Appropriate Evidence | Limitations |
| --- | --- | --- |
| **HRIS/contract source** | Start date, relationship type, team, status | Unaware of all target entitlements |
| **Identity proofing** | Verification outcome and assurance level | Does not itself decide role grants |
| **IAM/IGA** | Identity mapping, access requests, policy decisions | Desired state can drift from observed state |
| **Approval engine** | Decision, approver, delegation, rationale | Approval does not itself execute access |
| **IdP/Directory** | Accounts, groups, login status | Misses many local SaaS roles |
| **SCIM connector** | Create/Update/Patch requests/responses | Does not sync all tokens or local rights |
| **Application/cloud IAM** | Principals, roles, direct grants, target status | May lack business-reason provenance |
| **RBAC/ABAC policy store** | Policy/role definitions and versions | Does not prove PEP enforced them |
| **Authorization/API logs** | Permit/Deny for tested operations | Does not replace inventory |
| **CMDB/workload registry** | Service identity purpose and owner | May become stale |
| **SIEM/audit store** | Correlation, alerts, retention | Quality depends on event producers |

**IdP and target applications are two distinct sources.** If an app supports local accounts, direct role assignments, or separate sessions, not all permissions can be inferred from IdP or SCIM logs.

## 5. Minimum Schema for Provisioning Evidence

| Field | Role | Illustrative Value |
| --- | --- | --- |
| `evidenceId` | Evidence record key | `ev-prov-2048` |
| `subjectIdentityId` | Canonical identity | `human-0071` |
| `subjectType` | Human, partner, service, workload | `human` |
| `targetAccountId` | Account in target app | `erp-user-889` |
| `targetSystemId` | System/tenant/environment | `erp-prod-a` |
| `lifecycleEventId` | Related Joiner/Mover event | `jml-2026-901` |
| `requestId` | Access request | `req-6632` |
| `approvalId` | Approval decision | `approval-203` |
| `entitlementId` | Desired role/permission | `invoice-reader` |
| `policyVersion` | Policy at approval time | `rbac-19` |
| `operationId` | Connector/API command | `op-scim-331` |
| `executionStatus` | Technical command status | `SUCCESS` |
| `readbackStatus` | Observed target status | `MATCHED` |
| `authorizationOutcome` | Permission test result if run | `READ_PERMIT_WRITE_DENY` |
| `requestedAt/approvedAt/appliedAt/verifiedAt` | Timestamps | UTC timestamp |
| `evidenceSource` | API/export/run ID | `erp-readback-run-12` |
| `correlationId` | Links events | `trace-prov-02` |

This is an **illustrative model**, not a SCIM schema or certification template for a specific standard. One provisioning action can involve **multiple entitlements and multiple applications**; the data model should store one-to-many relations and per-target results rather than forcing everything into one generic status.

## 6. Example of a Normalized Evidence Record

```json
{
  "evidenceId": "ev-prov-2048",
  "subjectIdentityId": "human-0071",
  "subjectType": "human",
  "lifecycleEvent": {
    "id": "jml-2026-901",
    "type": "JOINER",
    "effectiveAt": "2026-11-23T02:00:00Z"
  },
  "request": {
    "id": "req-6632",
    "entitlementId": "invoice-reader"
  },
  "approval": {
    "decision": "APPROVED",
    "approverId": "finance-data-owner-11",
    "policyVersion": "rbac-19"
  },
  "target": {
    "systemId": "erp-prod-a",
    "accountId": "erp-user-889",
    "tenantId": "tenant-a"
  },
  "operation": {
    "id": "op-scim-331",
    "status": "SUCCESS"
  },
  "verification": {
    "readback": "MATCHED",
    "readPermitted": true,
    "writeDenied": true
  }
}
```

All IDs in the example are **fictional**. Real records require provenance, timestamps, and proper evidence references. Do not attach access tokens, refresh tokens, passwords, cookies, private keys, or API secrets to records.

## 7. Proving Requests Have Valid Basis

For **human identities**, granting basis may come from HRIS, managers, or authorized workflows. For **partners**, require contracts and sponsors; for **workloads**, require purpose, owner, and environment.

Reviewers should confirm:

1. Identity/workload ID exists and is not confused with another account.
2. Employment or contract relationship is active at grant time.
3. Resource/tenant lies within permitted scope.
4. Request states a specific business purpose and entitlement.
5. Reusable usernames/emails are not used as unique keys.
6. Requester and beneficiary are distinguished.
7. Request has an expiration if access is temporary.
8. An accountable owner and exception handler exist.

**A valid access request does not mean every entitlement inside it is valid.** Policies and approvers must evaluate each permission or permission combination per organizational rules.

## 8. Approval Evidence: Who Has Authority to Decide?

Approval evidence must prove **reviewer/approver authority at decision time**, not just an `approved=true` string.

| Question | Evidence |
| --- | --- |
| Who is the requester? | Requester identity ID |
| Who is the beneficiary? | Subject identity ID |
| Who is the resource owner? | Properly versioned owner mapping |
| Who approved? | Approver ID and decision timestamp |
| Was there self-approval? | Compare requester/beneficiary/approver |
| Was there delegated approval? | Delegation grant, scope, expiry |
| Was there an SoD conflict? | Rule ID, conflict assessment |
| Are entitlements expired? | End date, revocation plan |
| Is there an exception? | Risk owner, rationale, bounds, expiry |

**Separation of Duties (SoD) rules** may prohibit self-approving admin access or holding conflicting role combinations. Approval from an actor lacking authority **cannot be treated as valid evidence** merely because the workflow engine recorded APPROVED.

## 9. Automatic Birthright Access and Policy-Driven Provisioning

Not every permission needs manual human approval. Birthright roles may be granted by policy based on HRIS or identity attributes.

Example:

```text
ELIGIBLE for invoice-reader IF
    identity.lifecycle_status == "ACTIVE"
    AND identity.department == "FINANCE"
    AND identity.employment_type IN allowed_types
    AND identity.tenant == target.tenant
    AND effective_time >= identity.start_date
```

This is **pseudocode**. If approval is executed **by policy** rather than a person, evidence needs **policy ID/version, attribute sources, evaluation time, decision outcome, and policy approval controls**. Do not fabricate a "virtual approver" to mimic a manual sign-off that never happened.

**RBAC** can map roles by duties, while **ABAC/PBAC** restricts by tenant, project, environment, and contextual conditions. Evidence must reflect the exact **policy at grant time**, rather than only capturing current role definitions.

## 10. SCIM Provisioning Evidence: Requests and Responses

**SCIM 2.0** (commonly referencing RFC 7643/7644) provides User/Group models and protocols to create, update, and delete objects where targets support it. SCIM evidence should include **operation ID, endpoint/target reference, method, subject, timestamp, result, and ID correlation**.

| Operation | Technical Evidence | What Must Be Verified |
| --- | --- | --- |
| `POST /Users` | Request metadata, HTTP response, target `id` | Right user and status created |
| `PATCH /Users/{id}` | Sanitized path/op/value, response | Target attributes actually changed |
| `PATCH /Groups/{id}` | Group and membership changes | Membership effective at target |
| `PUT` if supported | Replaces resource per target semantics | Did not accidentally wipe other fields |
| `DELETE` if used | Target result | Do not infer all sessions/tokens died |
| Retry/async provisioning | Job ID, retries, acknowledgements | No duplicates created and none missed |

**A 200/201/204 response is not always proof of accurate runtime authorization.** Some systems apply eventual consistency or attach extra local default roles. Read back User/Group/entitlements from the target.

**SCIM is not a universal protocol for managing all OAuth clients, API keys, certificates, or access tokens.** Service identities typically require cloud/API-specific provisioning evidence.

## 11. Target Readback: Evidence of Actual State

**Readback** verifies what occurred at the target after a provisioning command:

1. Look up the account via received **target immutable ID**, not username alone.
2. Confirm accurate issuer, tenant, environment, and status.
3. Inspect assigned groups/roles/ACLs.
4. Expand nested groups and inherited roles where applicable.
5. Reconcile entitlements beyond the request (default/direct grants).
6. Check effective time and TTL for temporary permissions.
7. Identify permissions coming from ABAC policies or resource-level grants.
8. Record API/export details, timestamps, and sync lag.
9. Mark `VERIFIED` only when results meet approved criteria.
10. If mismatched, open remediation with owner and deadline.

**Account existence readback differs from accurate permission readback.** A user may be created successfully yet lack a role, or hold excess roles from default configurations.

## 12. Effective Access and Negative Authorization Tests

For sensitive resources, a role list is insufficient; test allowed and prohibited actions **on test resources**:

| Check | Expected Result |
| --- | --- |
| User with reader role reads invoice in own tenant | PERMIT |
| Same user edits invoice | DENY |
| Tenant A user reads Tenant B invoice | DENY |
| User with approver role created the transaction themselves | DENY if transactional SoD rule applies |
| Role before effective date | DENY |
| Unverified account | Receives no sensitive permissions outside policy |
| Workload with only `queue.publish` attempts `queue.admin` | DENY |
| Credential with wrong API audience | DENY |

**A PDP Permit decision does not prove a business operation succeeded**, just as UI button visibility does not prove the API will allow it. Strong evidence binds **request, response, authorization decision, and enforcement outcome** as appropriate.

## 13. Provisioning Evidence in Joiner

A typical Joiner scenario:

```mermaid
flowchart LR
    H[HRIS: Joiner / start date] --> I[Proofing and identity mapping]
    I --> R[Birthright + access requests]
    R --> A[Approval / SoD / policy]
    A --> C[IdP / SCIM / connector]
    C --> T[Target user + roles]
    T --> V[Readback + authorization tests]
    V --> E[Immutable evidence + audit]
```

Audits must confirm **accounts are not activated prior to valid start time**, identity proofing is appropriate, roles match duties, and no duplicate accounts exist. If accounts are prepared early, distinguish **pre-provisioned** from **usable access**. Creating an account does not mean it may log in and call APIs before the start date.

For instance, employee A joins on Dec 1, and the system prepares the account on Nov 28. Evidence must show controls preventing access from taking effect prior to the permitted date, if policy requires it.

## 14. Provisioning Evidence in Mover

Mover typically requires both **provisioning new access** and **deprovisioning old access**. Checking only new grants misses privilege accumulation.

| Before Mover | Approved After Mover | Required Evidence |
| --- | --- | --- |
| Finance editor | Analytics reader | Analytics role granted; Finance role removed |
| Project A operator | Project B operator | Scope A gone, B right role |
| Production support | Security reviewer | SoD checked against remaining access |
| Tenant A support | Tenant B support | A access revoked; B granted |
| Ordinary account | Privileged admin | Independent approval, PAM/JIT, and expiry |

The evidence set must link **HR Mover event, desired entitlement revision, old revoke operations, new grant operations, observed target state, and API tests**. If old roles linger in tokens/sessions, evaluate **time-to-deny**, rather than declaring Mover complete solely because SCIM group removal succeeded.

## 15. How Provisioning Evidence Relates to Leaver

Leaver primarily generates **deprovisioning evidence**, yet provisioning audits must verify **no commands re-grant access after the relationship ended**.

Several scenarios:
- Connector retries an earlier grant post-Leaver.
- IaC/GitOps re-creates roles for a retired account.
- Old access approval remains valid even though beneficiary departed.
- User is rehired (Rejoiner) without separating old and new identity generations.
- Leaver's secondary/privileged account retains local grants.
- SCIM `active=false` applied yet tokens/sessions still execute.

**Leaver must take appropriate precedence over prior grants.** Evidence should record policy/lifecycle versions, timestamps, and outcomes blocking late provisioning. Avoid one rigid rule for every rehire; evaluate the new relationship under current policy and accurate correlation.

## 16. Provisioning Evidence for Service and Machine Identities

**Non-human identities** may lack HR employee IDs, yet must have accountable owners, workloads, and business purposes.

| Subject | Required Provisioning Evidence |
| --- | --- |
| Service account | Service/workload ID, owner, target system, grants |
| OAuth client | Client ID, issuer, auth method, scopes, owner |
| Managed identity | Resource association, principal, cloud role binding |
| Workload federation | Issuer, subject, audience, trust policy version |
| Kubernetes ServiceAccount | Cluster, namespace, RBAC binding, workload |
| Database technical user | Owner, account, grants, and consumers |
| API key | Key ID/fingerprint, scope, expiry, vault reference |
| Partner integration | Contract/sponsor, tenant, expiry, and resource grants |

**Do not store plaintext client secrets, private keys, API keys, or tokens** in audit packages. Keep only metadata and protected references. Post-provisioning, read back permissions at issuer/resource, not just in CI/CD manifests.

If an owner is a Mover/Leaver, transfer ownership and remove personal access to vault/CI/CD; **do not delete active workloads by default**.

## 17. Privileged Access, SoD, and Emergency Access

Elevated privileges require stronger evidence than standard permissions:

1. Confirmed **business justification and scope**.
2. **Resource/security owner approval** per policy.
3. **SoD analysis**: requester/beneficiary/approver or role conflicts.
4. **PAM/JIT/JEA**: activation time, TTL, action/resource scope.
5. **Session/command audit** where controlled.
6. **End of privilege**: temporary rights revoked at expiration.
7. **Target readback and negative tests** after privilege ends.
8. **Exceptions** with risk owner, rationale, and expiration.

For **break-glass**, approved emergency processes may be used, including compensating controls and post-use review; "emergency" must never excuse omitting all evidence. Evidence should link incident ID, activator, scope, timestamps, and cleanup.

## 18. Reconciliation: Desired vs. Observed After Provisioning

```text
desired = approved_accounts_and_entitlements(identity, lifecycle, policy)
observed = target_accounts_and_effective_permissions(identity)

missing = desired - observed
excess = observed - desired
```

This is a **logical model**, not a complete algorithm for ABAC or inherited permissions. Compare by **identity ID, account ID, tenant, resource, action, and context**.

| Discrepancy | Example | Action |
| --- | --- | --- |
| **Missing account** | Joiner approved yet ERP user uncreated | Controlled retry, readback |
| **Missing entitlement** | Account exists yet lacks role | Check mapping and grant |
| **Excess role** | Default ERP admin assigned unrequested | Revoke excess, review policy |
| **Wrong target** | Granted in wrong tenant | Block and fix per incident/change |
| **Wrong beneficiary** | Wrong identity correlation | Prioritize fix, audit check |
| **Stale approval** | Old request granted post-Mover | Re-evaluate before grant |
| **Duplicate account** | Retry POST created second account | Idempotency/correlation cleanup |
| **Provisioning drift** | Role appeared via local admin | Owner review and reconciliation |
| **Privilege resurrection** | IaC re-granted removed role | Fix source-of-truth, fence events |

**Connector result SUCCESS cannot replace reconciliation.** Final closure criteria must verify every discrepancy was resolved at the target system.

## 19. Eventual Consistency, Retries, and Ordering

Provisioning is typically asynchronous: HRIS, IAM, queues, connectors, and target apps do not update within one transaction.

```text
T0: Request approved
T1: IAM creates operation
T2: Connector accepted
T3: Target account created
T4: Role/group propagated
T5: API effective access verified
```

Evidence needs **separate timestamps**. Do not use T2 as the time "actual access was obtained" if the resource only accepts it at T5.

Technical controls to consider:

- **Idempotency:** retries neither create extra accounts nor double-grant.
- **Generation/version:** old grants do not overwrite newer Movers/Leavers.
- **Ordering:** late/out-of-order events are handled accurately.
- **Timeout/SLA:** Pending operations are never marked Success indefinitely.
- **Partial success:** one permission group succeeds while another fails.
- **Dead-letter/exception queue:** has owners resolving unrecoverable errors.
- **Eventually consistent readback:** bounded retries while recording sync lag.
- **Rollback/compensation:** erroneously granted access is revoked with verification.

Audit reports must distinguish **operation failed**, **still pending**, **completed at target**, and **verified effective**.

## 20. Protecting Integrity and Provenance of Evidence

An evidence package should store:

- **Source identity and target system** (ID, tenant, environment).
- **Extraction method**, API version, job/run ID, filters, and scope.
- **Event time** and **ingestion time** if a log pipeline is used.
- **Sanitized raw responses**, or references to protected snapshots.
- **Normalized records** and transformation/mapping versions.
- **Policy ID/version** at approval/execution time.
- **Correlation IDs** linking request → connector → target → test.
- **Reviewer/approver attestations** with timestamps and scope.
- **Digest/integrity references** of appropriate artifacts.
- **Access controls, retention, and history** of evidence.
- **Exception/remediation statuses** and readback results.

**A hash only proves the artifact has not changed since hashing; it does not prove contents are accurate, complete, or validly collected.** Provenance, completeness checks, and source controls are required alongside integrity.

## 21. Do Not Collect Sensitive Credentials into Evidence

Provisioning involves issuing passwords, secrets, certificates, or tokens, making accidental log leaks easy.

| Data | Recommended Handling |
| --- | --- |
| Initial passwords, temporary passwords | **Never store plaintext**; record provisioning outcome/mechanism only |
| MFA seeds, OTPs, recovery codes | **Exclude from audits** |
| Access/refresh/ID tokens | **Never store raw tokens** |
| API keys/client secrets | Store metadata/key ID or secret reference only |
| Private keys | Never store; protect in vault/HSM or equivalent |
| Public certificate metadata | Store issuer, serial, fingerprint as needed |
| SCIM request/response bodies | Redact sensitive attributes and secrets if present |
| Email/HR attributes | Minimize personal data, control access |
| Policy evaluation context | Retain only data needed to reconstruct decisions |

Connector logs must never dump full request payloads automatically. A succeeding response that leaks a secret into SIEM is a **security incident caused by auditing itself**.

## 22. Sample-Based Audit Testing

When auditing large volumes of provisioning events:

1. Define **population** by application, tenant, time period, and request type.
2. Prove full record extraction, pagination, and source coverage.
3. Stratify **birthright, manual request, privileged, partner, service identity** by risk.
4. Select samples consistently and preserve selection trails.
5. For each sample, trace from source eligibility → request → approval/policy → operation → target.
6. Check **effective validity timing** and absence of prohibited self-approval.
7. Check exact role scope and absence of extra permissions.
8. Collect readbacks and negative authorization tests for sensitive permissions.
9. Record exceptions, owners, deadlines, and resolution statuses.
10. Do not extrapolate full-system completeness from samples if source population completeness is unproven.

**A sample drawn from "successful connector operations" is biased**: it omits failed requests, timeouts, missing operations, and out-of-band grants. Population must reflect the control objective, not merely convenient events to extract.

## 23. Common Mistakes in Provisioning Evidence

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Keeping only Approved tickets | Unknown if access was provisioned properly | Target readback |
| Storing only connector HTTP 200 | Does not prove effective access | Risk-based runtime tests |
| Unlinked identity/account IDs | Unknown who received access | Stable correlation IDs |
| Recording only current role names | Cannot reconstruct historical policy | Policy versions and snapshots |
| Missing requester/beneficiary | Easily misses self-approval | Separate actor and beneficiary |
| Skipping birthright | Unverified auto-granted access | Policy-driven evidence |
| Pulling only active accounts | Misses duplicates/disabled or pending | Population definition |
| Not checking excess roles | Overly broad default roles remain | Effective entitlement checks |
| Omitting timestamps | Cannot measure provisioning SLAs | Event timestamps |
| Ignoring event retries | Duplicate accounts and grants | Idempotency + ordering |
| Using ID tokens as API credentials | Broken token model | Verify exact access token/audience |
| Logging client secrets | Credential exposure | Redact and reference |
| Ignoring Mover/Leaver | Access granted from expired requests | Re-evaluate lifecycle |
| Ignoring direct local grants | Desired/observed drift | Target reconciliation |
| Tracking only reviewer decisions | Unknown if remediation completed | Verified closure |

## 24. Test Matrix for Provisioning Controls

| Scenario | Expected Evidence and Outcome |
| --- | --- |
| Joiner before effective date | No usable access outside policy |
| Valid Joiner birthright | Policy decision + target role readback |
| User requests sensitive role | Authorized approval and exact scope |
| Requester self-approves own admin role | Blocked by SoD/approval policy |
| Tenant A user requests Tenant B role | Denied or scoped accurately to tenant |
| SCIM POST succeeds | Has target account ID and readback |
| SCIM PATCH updates role | Target entitlement updates |
| Connector HTTP timeout | Never mark Success before target check |
| Retry creates duplicate account | Detected and handled idempotently |
| Old Mover request finishes late | Does not re-grant unneeded role |
| Leaver post-approval yet pre-grant | Blocks granting against lifecycle |
| SaaS has unrequested default admin role | Excess entitlement detected |
| Inherited cloud role | Checks effective permissions, not just direct grants |
| Ownerless service principal | Investigated, never granted default privileged roles |
| Expired partner contract | No new OAuth clients/roles outside contract |
| Privileged JIT granted with TTL | Activation and expiration proven |
| Expired access yet token still Permits | Negative test fails; remediation |
| IaC re-grants removed role | Drift detected and desired state fixed |
| Audit evidence altered | Integrity verification fails |
| Export pagination incomplete | Population completeness fails |

## 25. Pseudocode for Verifying Access Provisioning

```text
test "approved role is provisioned without excess privilege":
    identity = create_test_identity(status="ACTIVE", tenant="tenant-a")
    request = request_role(identity, "invoice-reader", target="erp-prod")
    decision = approval_engine.evaluate(request)

    assert decision == APPROVED
    operation = provisioning.execute(request, decision)
    assert operation.has_correlation_id()

    observed = target_api.read_account_and_roles(identity.target_account_id)
    assert "invoice-reader" IN observed.effective_roles
    assert "invoice-admin" NOT IN observed.effective_roles

    assert erp_api.read_test_invoice(identity) == PERMIT
    assert erp_api.approve_test_invoice(identity) == DENY

    evidence.record(
        request_id=request.id,
        policy_version=decision.policy_version,
        operation_id=operation.id,
        target_readback_ref=observed.reference,
        authorization_test="PASS"
    )
```

This is **pseudocode**, not immediately runnable API/syntax. Real tests require **test identities, isolated resources, cleanup, deadlines, and asynchronous evaluation**. Never use real invoice data or real user passwords to generate evidence.

## 26. Metrics and Quality Tracking

| Metric | Control Value |
| --- | --- |
| **Provisioning request coverage** | Share of requests with full trace |
| **Valid approval rate** | Share of grants with valid approvals/policies |
| **Target readback coverage** | Share of operations with target evidence |
| **Verified provisioning rate** | Share of permissions accurate post-readback/test |
| **Provisioning latency** | Time from effective date until access is ready |
| **Excess entitlement rate** | Count of grants outside desired state |
| **Wrong-beneficiary incidents** | Access granted to wrong person/account |
| **Duplicate-account rate** | Duplicate accounts created via retries |
| **Privilege policy exception age** | Age of unresolved exceptions |
| **Mover grant/revoke consistency** | Accuracy of new/old access post-role-change |
| **Late grant after Leaver** | Access granted after relationship termination |
| **Service identity owner coverage** | NHIs with valid owners |
| **Evidence integrity failure** | Unverifiable dossiers |
| **Reconciliation remediation rate** | Discrepancies resolved and read back |
| **Missing-source coverage** | Systems/operations lacking audit data |

**High connector success rates do not equal high provisioning accuracy.** Measuring quality requires target readbacks, effective permissions, approval validity, and discrepancy resolution results.

## 27. Checklist for Preparing Provisioning Evidence

- [ ] Clear scope, control objectives, and audit period.
- [ ] Inventory of applications, tenants, and identity/workload sources.
- [ ] Stable subject IDs, account IDs, and target system IDs.
- [ ] Specific request, requester, beneficiary, purpose, and entitlement.
- [ ] Valid approval or versioned policy-driven grant.
- [ ] SoD checks and least-privilege conditions verified.
- [ ] JML effective dates and eligibility checked at grant time.
- [ ] Operation IDs, connectors/APIs, responses, and timestamps recorded.
- [ ] No passwords, tokens, secrets, or private keys recorded in evidence.
- [ ] Target readback, roles/groups/ACLs, and account state recorded.
- [ ] Checks for default/direct/inherited entitlements beyond the request.
- [ ] Runtime authorization tests for sensitive permissions.
- [ ] Correlation from source → decision → execution → target.
- [ ] Mechanisms handling Pending/Failed/Partial, retries, and event ordering.
- [ ] Separation between operation success and verified effective results.
- [ ] Exceptions, owners, deadlines, remediation, and readback tracked.
- [ ] Evidence packages protected for integrity/retention.
- [ ] Population completeness and sampling methodology documented for sample audits.
- [ ] Checks preventing late grants post-Mover/Leaver.
- [ ] Traceability and handling for out-of-band provisioning.

## 28. Self-Check Questions

**Scenario A:** Manager approves `invoice-reader`, connector returns HTTP 201, yet ERP auto-assigns `invoice-admin`. Can provisioning be concluded complete? **Not yet.** Requires target readback, excess privilege detection, and remediation.

**Scenario B:** A birthright role is auto-provisioned without manual approval. Does it always lack evidence? **No.** Requires policy ID/version, attribute sources, valid decision, and readback.

**Scenario C:** Role was approved before Mover yet grant reaches target after Leaver. Can granting proceed? **Not if the beneficiary is no longer eligible.** Re-evaluate lifecycle state before provisioning.

**Scenario D:** SCIM group update succeeded, yet SaaS kept a local admin role. What evidence is missing? **Effective entitlement readback and authorization test** in SaaS.

**Scenario E:** A service account created by a departed engineer still runs production. Should it be deleted immediately? **Not by default.** Transfer ownership, revoke personal access, and evaluate workload purpose/dependencies.

**Scenario F:** Evidence has a hash yet export missed an API page. Sufficient for auditing? **No.** Integrity does not substitute for completeness.

**Scenario G:** Reviewer certified provisioned access yet lacks target account ID. Fully traceable? **Not yet.** Link to target principal/account and verification results.

**Scenario H:** Access granted per valid role yet test token carries `aud` for another API. What should the API do? **Deny.** Token validation and authorization must match the resource server.

## Key Takeaways

**Provisioning evidence** must prove that **access was validly requested, policy-approved, provisioned to the exact identity/resource, effective at the exact time, and verified at the target system**. The chain **source → request → approval/policy → connector/API → target readback → authorization evidence → audit** must be linked by stable IDs, policy versions, and timestamps. Across the **Joiner–Mover–Leaver** lifecycle, coordinate **IdP/SSO, SCIM, RBAC/ABAC, SoD, service/machine identities, access reviews, and reconciliation** to detect mis-provisioned, over-provisioned, or re-provisioned obsolete access. **Provisioning outcomes can be marked control-complete only once objective-appropriate evidence is verified**, never merely when a connector returns Success.
