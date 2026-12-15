# Monitoring Reporting in IAM: Measuring Identity Lifecycle, Effective Permissions, and Residual Risk

**Monitoring reporting** in Identity and Access Management (IAM) is the process of **synthesizing signals across identities, authentication, provisioning, permission usage, and revocation** into evidence that can be explained, compared, tracked, and acted upon. The goal is not merely outputting charts of account or login counts, but answering: **"Who holds what permissions, why, whether those permissions remain valid under the lifecycle, and which decisions target systems actually enforce?"**

This lesson, **"Monitoring Reporting,"** belongs to the **Identity monitoring** chapter within module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**. The module spans **Joiner–Mover–Leaver (JML)** identity lifecycle management—from identity proofing, account creation, and permission provisioning through review and revocation upon role changes—linking **HRIS, IGA, IdP, SSO, SCIM, RBAC/ABAC, service accounts, tokens, auditing**, and **residual access reduction**. Consequently, reports must trace **business event → change request → execution → actual target state → verification evidence**.

**Opening scenario:** HRIS records 100 Leavers this week. IGA reports 100 offboarding workflows completed. Yet 8 SaaS accounts lack target readback, 2 old access tokens are still accepted by an API, and 3 service credentials managed by departed staff lack owner transfers. A dashboard showing **"100% Leaver completed"** is wrong if "completed" means **no effective permissions remain on mandatory targets**. Proper reporting must show **workflow completion**, **verified revocation coverage**, **unverified exposure**, **residual ALLOW**, and **remediation owners** side by side.

## 1. What Is Monitoring Reporting and How Does It Differ from Neighboring Activities?

| Activity | Core Question | Output |
|---|---|---|
| **Monitoring** | How are IAM systems operating/changing? | Continuous events, metrics, states. |
| **Alerting** | Is there a threshold breach or violation needing immediate action? | Alerts/incidents with owners. |
| **Dashboard** | What trends and statuses need quick visibility? | Charts, tables, filters, drill-downs. |
| **Monitoring report** | Over the measurement period, what are risks, SLAs, control effectiveness, and required actions? | Report with metric definitions, sources, evidence, and decisions. |
| **Audit evidence** | Is there credible proof for a specific action or control? | Events, approvals, target states, PEP/probe results. |
| **Access review/certification** | Are granted rights still needed and confirmed by owners? | KEEP/REVOKE/EXCEPTION decisions and execution outcomes. |
| **Incident response** | Has the risk been contained and resolved? | Timeline, containment, remediation, and verification. |

**A metric in a report is not standalone evidence** if the denominator is flawed, log sources are missing, or states are misinterpreted. Reports should let authorized readers drill down from **aggregates** to **cohorts, calculations, evidence references, and observation timestamps**, while honoring privacy.

### Three Information Layers That Must Stay Separate

1. **Desired state:** what HRIS/IGA and business owners specify accounts/permissions should be.
2. **Applied/configured state:** what IdP, directory, SCIM, SaaS, API gateway, or DB record as created, edited, disabled, or deleted.
3. **Effective access:** what the Resource Server/Policy Enforcement Point (PEP) actually returns (**ALLOW/DENY**) for defined actions/resources.

**Applied does not automatically equal effective.** SCIM returning 204, IdP removing a group, or OAuth AS revoking a refresh token does not prove old access tokens, local ACLs, SaaS PATs, or DB sessions lost effect.

## 2. Who Do Reports Serve and What Decisions Must They Support?

| Audience | Questions and Decisions | Suitable Cadence |
|---|---|---|
| **IAM Operations** | Which connectors fail, which provisioning lags, which deprovisions remain pending? | Near-real-time; daily. |
| **SOC/Incident Response** | Are Leavers still accessing, any anomalous privilege escalations, token misuse? | Real-time alerts and incident reports. |
| **Application/Data Owners** | Who holds sensitive rights on apps/datasets, who must review? | Risk-based; weekly/monthly/campaigns. |
| **HR/People Operations** | Do JML events match managed identities/accounts? | Daily, per onboarding/offboarding waves. |
| **Compliance/Auditors** | Are policies, approvals, SoD, and revocation proofs complete? | Audit periods; requires reproducible snapshots. |
| **CISO/Risk Committee** | Trends in residual access, privileged exposure, control coverage, overdue exceptions? | Monthly/quarterly; risk-prioritized. |
| **Engineering/SRE** | Are IdP, SCIM, token service, PDP/PEP healthy and meeting SLOs? | Continuous, per incident/change. |
| **Service Account Owners** | Which workloads are orphaned, secrets expiring, JIT grants lingering? | Risk-based and application lifecycle. |

Never send granular identity or authentication details to every role. **Executive views** show trends, risk levels, coverage, and action owners; **analyst/auditor views** provide scoped drill-down evidence per access controls.

## 3. Define Business Questions Before Selecting KPIs

A useful report begins with the **decisions** it supports:

- **Joiner:** were eligible hires activated on the right date with the right permissions, neither provisioned early nor missing essentials?
- **Mover:** were old permissions stripped and new ones properly approved without SoD overlap?
- **Leaver:** did all mandatory targets block access within SLA, or do residual accounts/tokens/sessions persist?
- **Authorization:** do sensitive actions pass through RBAC/ABAC/SoD/PEPs; are there ALLOWs outside entitlements?
- **Authentication:** are IdP/SSO/MFA working; are users getting locked out, fatigued, or suffering token misuse?
- **Access review:** did owners certify rights; were REVOKE decisions executed and verified?
- **Non-human identities:** do service principals/batches/CI-CD have owners, scopes, credential expiries, and trusted runtimes?
- **Reliability:** are targets missing logs, connectors retrying too long, events delayed, or identity mappings unverified?
- **Audit/privacy:** can evidence be reproduced without exposing credentials or sensitive personal data in reports?

### From Question to Metric

~~~text
Question:
  Post-Leaver, does access to customer data still remain?

Scope:
  All HRIS Leavers effective during the week.
  All mandatory targets/apps/resource paths per access inventory.

Unit:
  (subject lifecycle epoch, target, entitlement, protected access path).

Evidence:
  Leaver effectiveAt + IdP/SCIM applied state
  + target readback + API/PEP DENY + no forbidden side effects.

Report:
  verified in SLA, verified late, still ALLOW,
  pending, unverified, approved exception; owner and deadline.
~~~

**Never start with a chart of "daily login failures" and guess it represents offboarding safety.** Login failures are useful yet cannot answer **whether a Leaver's token is still accepted by an API**.

## 4. Chain of Systems to Observe in the IAM Lifecycle

~~~mermaid
flowchart LR
    HR["HRIS / lifecycle events"] --> IGA["IGA / desired rights + approvals"]
    IGA --> IDP["IdP / SSO / directory"]
    IGA --> CON["SCIM / app provisioning"]
    IDP --> AS["OAuth AS / token & session"]
    CON --> APP["SaaS / ERP / local grants"]
    AS --> PEP["API / PEP / PDP"]
    APP --> PEP
    HR --> PIPE["Monitoring collection"]
    IGA --> PIPE
    IDP --> PIPE
    CON --> PIPE
    APP --> PIPE
    AS --> PIPE
    PEP --> PIPE
    PIPE --> NORM["Schema validation + identity mapping"]
    NORM --> STORE["Protected event and state store"]
    STORE --> REPORT["Reports / dashboards / alerts"]
    REPORT --> ACTION["Owners / remediation / audit"]
~~~

### Role of Each Source

| Source | Data Provided | What It Cannot Prove Alone |
|---|---|---|
| **HRIS** | Joiner/Mover/Leaver effectiveAt, employment/contract status. | Target accounts were created/revoked. |
| **IGA** | Access requests, approvals, entitlement deltas, reviews, desired state. | Target actually applied permissions. |
| **IdP/SSO** | Auth, MFA, accounts/groups, sessions, risk. | All local SaaS accounts/API sessions ended. |
| **OAuth AS** | Token issuance, refreshes, grant revocations, client identities. | All issued JWTs are immediately rejected by RS. |
| **SCIM connector** | Provision/revoke requests, ACKs, retries, target account refs. | Target API no longer accepts tokens or local PATs. |
| **Target SaaS/DB** | Account status, direct roles/ACLs, keys, grant readbacks. | All endpoints/workers enforce DENY. |
| **API/PDP/PEP** | AUTHZ_ALLOW/DENY, policy versions, actions/resources, session context. | Business transaction committed from ALLOW alone. |
| **Business ledger/audit** | Transaction commits, file exports, payment approval effects. | Unlogged behavior on other systems. |
| **Service/CI/CD/PAM** | Workload trusts, privileged activations, credential/key lifecycles. | Human owner remains active or no alternate privilege paths exist. |

**Missing telemetry or missing target inventory is a reportable state**, never silently treated as "no risk."

## 5. Data Design: Events, Snapshots, and Evidence Are Three Distinct Layers

An effective reporting platform generally needs:

1. **Event stream:** records what happened with eventId, provenance, occurredAt, observedAt, schema version.
2. **State snapshots:** desired/current values of subjects/grants/accounts/policies at capture time; needs watermarks and versions.
3. **Verification evidence:** target readbacks, API negative probes, positive controls, no-side-effect proofs, verifiedAt.
4. **Reference catalog:** mandatory sources/targets, policies, owners, data classifications, risk tiers, SLAs.
5. **Historical/temporal identity mappings:** links HRIS/IdP/SCIM/app subjects across validity intervals.
6. **Reporting facts/dimensions:** normalized data for cohorts, KPIs, and source traceability.

### Distinguishing States

~~~mermaid
flowchart TD
    A["HRIS / IGA desired-state change"] --> B["REQUESTED"]
    B --> C["APPROVED / SCHEDULED"]
    C --> D["APPLIED by connector / AS / target"]
    D --> E["TARGET READBACK CONFIRMED"]
    E --> F{"Effective authorization evidence?"}
    F -->|DENY for removed action, target healthy| G["VERIFIED_REVOKED"]
    F -->|Still ALLOW| H["RESIDUAL_ACCESS / REMEDIATION"]
    F -->|No proof / timeout / unknown| I["UNVERIFIED"]
    B --> J["FAILED / RETRY / EXCEPTION"]
    C --> J
    D --> J
~~~

**Do not force this state diagram mechanically onto every provider:** some targets support only partial readback/probing. Reports must explicitly declare **capability/coverage limitations**; never rename UNVERIFIED to SUCCESS to hit KPIs.

## 6. Event Data Contract for Reporting

Sample event structure:

~~~json
{
  "schemaVersion": "iam-monitoring-event.v1",
  "eventId": "evt-0421",
  "eventType": "ACCESS_REVOKE_APPLIED",
  "sourceSystem": "finance-erp-connector",
  "occurredAt": "2026-11-23T02:05:00Z",
  "observedAt": "2026-11-23T02:05:09Z",
  "correlationId": "corr-leaver-884",
  "causationId": "jml-leaver-884",
  "operationId": "op-revoke-445",
  "attemptId": "attempt-2",
  "actor": {
    "type": "WORKLOAD",
    "authority": "corporate-iga",
    "subjectRef": "iga-connector-prod"
  },
  "affectedSubject": {
    "type": "HUMAN",
    "authority": "corporate-idp",
    "tenantRef": "tenant-vn",
    "subjectRef": "person-884"
  },
  "targetRef": "finance-erp",
  "targetAccountRef": "finance-user-561",
  "entitlementRef": "payment.create",
  "lifecycleRevision": 42,
  "effectiveAt": "2026-11-23T02:00:00Z",
  "status": "APPLIED",
  "policyVersion": "finance-v7",
  "evidenceRef": "ev-445-apply",
  "rawCredentialLogged": false
}
~~~

**This is an illustrative schema, not a general OpenTelemetry/SCIM/SIEM standard.** Implementation requires formalizing enums, mandatory fields, producer authorities, timestamp precision, retention, and backward compatibility.

### Field Pairs That Must Not Be Merged

| Field Pair | Why They Must Stay Separate |
|---|---|
| **actor / affectedSubject** | The connector executes; the employee is whose rights change. |
| **requester / beneficiary / approver** | User A may request for User B, approved by User C. |
| **operationId / attemptId** | One logical revocation may retry multiple times. |
| **occurredAt / observedAt** | Ingestion delay does not change when the event happened. |
| **effectiveAt / appliedAt / verifiedAt** | SLA starts when change takes effect, ends upon target proof. |
| **policyDecision / businessCommit** | API ALLOW does not confirm payment/export committed. |
| **subjectId / email** | Emails change, alias, or recycle; stable IDs hold authority. |
| **target config / PEP outcome** | Removing a role from a group does not prove old tokens are blocked. |

## 7. Identifiers and Scope: Never Join Data by Email or IP

Identity mapping underpins reliable monitoring reports. An employee can hold multiple IdP identities, SaaS accounts, workload ownerships, and aliases. A legacy account may fail to link to HRIS—if so, mark **`UNVERIFIED_MAPPING`**.

| System | Keys/Namespaces to Use | Verification |
|---|---|---|
| **HRIS** | HR authority + immutable person/workforce ID + employment epoch. | HR event revision/effectiveAt. |
| **OIDC/IdP** | Issuer + subject ID + tenant/sector context per contract. | Provenance-verified IdP mapping; watch for pairwise subs. |
| **SAML** | IdP entity + NameID format + SP mapping; prefer persistent identifiers. | Never use transient NameIDs as immutable IDs. |
| **SCIM SaaS** | Target system + tenant + SCIM id; externalId with provenance if any. | Verified SCIM provisioning link. |
| **Legacy app** | App namespace + local account ID + valid interval. | Manual/connector-verified mapping. |
| **Service principal** | Trust domain + immutable workload/client principal ID. | Separate owner, app/team, and role bindings. |
| **Device** | Device authority + verified immutable device ref. | MDM/EDR/trust evidence; a device is not a person. |

### Temporal Correlation

~~~text
identityLink:
  canonicalSubjectRef: person-884
  sourceAuthority: corporate-idp
  sourceSubjectRef: oidc-sub-152
  targetSystem: finance-erp
  targetTenant: tenant-vn
  targetAccountRef: finance-user-561
  validFrom: 2026-01-12T00:00:00Z
  validTo: 2026-11-23T02:00:00Z
  verificationStatus: VERIFIED
  mappingEvidenceRef: link-991
~~~

Simulated data only. **Never use current mappings to auto-attach historical logs to a rehired employee sharing the same email.** When building JML cohorts, separate **person identity**, employment periods, and **account epochs**, all mapped by authority and timestamp.


## 8. Time: Reporting Periods, Event Time, Watermarks, and Snapshots

Daily/weekly/monthly reports must explicitly state **measurement period, timezone, data cutoff (as-of), late-event handling, and policy version**.

| Timestamp | Meaning | Purpose |
|---|---|---|
| **effectiveAt** | HRIS/policy timestamp when access must begin or end. | Compute JML SLAs and residual access. |
| **occurredAt** | When producer reports event happened. | Build event timelines, noting clock uncertainty. |
| **observedAt/ingestedAt** | When collector received the event. | Measure ingestion lag and catch late arrivals. |
| **appliedAt** | Change applied at source/target per semantics. | Measure connector provisioning, distinct from PEP verification. |
| **verifiedAt** | Target/PEP produced proof of compliant enforcement. | Compute verified revocation latency. |
| **reportPeriodStart/End** | Window selecting cohorts or events. | Keep denominators consistent. |
| **dataAsOf** | Latest data snapshot included. | Explain provisional vs finalized reports. |
| **generatedAt** | When aggregation job ran. | Report generation audit; never substitutes for as-of. |

### Reporting Period Differs from Completion Time

Suppose a Leaver has `effectiveAt` at **23:59 on month-end**, and target DENY verifies at **00:05 the next month**. Reports grouped by **Leaver effectiveAt cohort** must keep that subject in the prior month's denominator and update the outcome as **verified late/within SLA** per policy. Never shift the subject to next month merely because `verifiedAt` landed next month.

### Timezones and Late Data

- Store timestamps in UTC/explicit offsets and render per reader timezone; disclose report timezone.
- Use half-open intervals: **`start <= effectiveAt < end`** to prevent double counting period boundaries.
- Late data may require **provisional reports** and **finalized snapshots** past a published watermark/cutoff.
- Published reports need a **reportVersion**, snapshot hash/reference, and corrections/appendices rather than silently mutating historical numbers.
- When producer clocks skew or lack granularity, disclose **clock uncertainty**; never publish fake millisecond SLA precision.
- Rehires or subjects with two employment epochs in one period require accurate cohort keys.

## 9. Catalog of Monitoring Reports by Use Case

| Report | Primary Question | Unit and Key Evidence |
|---|---|---|
| **Identity inventory** | How many human/non-human identities, statuses, owners? | Principal/account IDs, owner, mapping, last reviewed. |
| **Joiner activation** | Were hires granted right permissions at the right time? | Joiner epoch × required targets, effectiveAt, verified ALLOW. |
| **Mover entitlement delta** | Old rights removed, new rights properly approved? | Subject × target × entitlement, SoD, PEP checks. |
| **Leaver deprovision** | Do active accounts/tokens/PATs remain post-offboarding? | Leaver cohort × required access paths, verified DENY. |
| **Access request/approval** | Were rights granted with proper authority and scope? | RequestItem, decision, role snapshot, target readback. |
| **Access review** | Were rights re-certified/revoked per review? | ReviewItem, reviewer/decision, execution evidence. |
| **Privileged access/JIT** | Do privileged grants enforce TTL, SoD, session audit, revoke? | Activation × target, approval, target DENY post-expiry. |
| **Authentication/SSO/MFA** | Login errors, MFA fatigue, step-up, risky sessions? | Auth events, IdP health, reason codes. |
| **Token/session lifecycle** | Do old tokens still work after revoke/Leaver? | AS grant/token refs + RS decisions. |
| **Service/workload identities** | Do non-human accounts have valid owners, scopes, credentials? | Workload principal × target grants/trusts. |
| **Connector/SCIM health** | Are requests/ACKs/readbacks/verifications lagging or failing? | Logical operations, attempts, target states. |
| **RBAC/ABAC drift/SoD** | Role/attribute/tenant mismatches or duty conflicts? | Policy evaluation, effective rights, transaction history. |
| **Coverage/data quality** | Which targets lack telemetry/probes or reliable mappings? | Approved target catalog × observed coverage. |
| **Residual access/incidents** | Which paths marked for revocation still ALLOW? | Actual PEP outcomes, no-side-effect/commit evidence. |

Reports do not share the same cadence. **Critical residual ALLOW** must trigger alerts and incidents immediately rather than waiting for weekly reports.

## 10. Joiner Reporting: Right Person, Right Day, Right Permissions

Good Joiner reporting counts more than created accounts; it measures **activation readiness** and alignment with approved baseline privileges.

### Cohort and States

**Cohort:** Joiners whose HRIS employment `effectiveAt` falls in the period, keyed by stable subject/employment epoch. **Required targets:** derived from onboarding/role/location/contract policies, never using created accounts as the denominator.

| Case | What the Report Must Show |
|---|---|
| Account created pre-start date for device prep. | `PRE_PROVISIONED`; never treat early provisioning alone as a violation. |
| User allowed sensitive data access pre-effectiveAt against policy. | `EARLY_ACCESS` violation candidate. |
| Joiner ACTIVE, 7/8 targets have needed permissions. | `PARTIAL_PROVISIONING`; 8th target has owner/remediation. |
| SCIM returns 201 yet app login fails. | `APPLIED_UNVERIFIED`; do not mark READY if policy requires positive test. |
| User granted admin group outside approved baseline. | `EXCESS_ENTITLEMENT` finding, even if all other targets are ready. |
| Lacks required identity proofing/enrollment. | `IDENTITY_PROOFING/ENROLLMENT_GAP`; never report pass just because account exists. |

### Suggested KPIs

- **On-time activation rate:** Joiners with all essential rights working by deadline and no excess rights ÷ Joiners with complete requirements.
- **Missing entitlement instances:** count of subject–target–entitlements missing vs desired state.
- **Early-access violations:** privileged accesses PEP ALLOWed before effectiveAt violating policy.
- **Excess grants:** effective rights outside baselines/approved exceptions.
- **Time to readiness:** from complete eligibility/approval to verified readiness; define clock start separately from when HRIS created the record.
- **Joiner verification coverage:** verified required paths ÷ total required paths.

**Do not optimize solely for provisioning speed:** an "on-time" onboarding that accidentally grants tenant-wide admin is a security failure.

## 11. Mover Reporting: Reconciling Deltas and Overlapping Rights

A Mover involves at least three entitlement groups: **toRevoke, toKeep, and toGrant**. Reports must reconcile **exact deltas**, avoiding marking role changes successful while old grants linger.

~~~mermaid
flowchart LR
    HR["HR Role Changed"] --> D["Compute desired delta"]
    D --> REV["Revoke outdated rights"]
    D --> KEEP["Retain still-approved rights"]
    D --> GR["Grant new approved rights"]
    REV --> V["Target readback + effective DENY"]
    KEEP --> V
    GR --> V
    V --> S["SoD, token/session and policy coverage"]
    S --> R["Mover report: verified / partial / residual"]
~~~

### Example: Mover from Sales to Finance

| Entitlement | Pre-Mover | Desired Post-Mover | Check |
|---|---|---|---|
| `sales.crm.customer.write` | ALLOW | REVOKE | CRM API DENY; check old PATs/local roles. |
| `sales.analytics.read` | ALLOW | KEEP if owner confirms | Still ALLOW within approved scope. |
| `finance.invoice.read` | DENY | GRANT | Finance API ALLOW for right tenant. |
| `finance.payment.approve` | DENY | PENDING_APPROVAL | Do not auto-ALLOW just for holding Finance role. |
| `cloud.iam.admin` | DENY | DENY | Verify no abnormal privilege paths exist. |

### Viewing SoD Properly

Someone moving from **Payment Creator** to **Payment Approver** may keep a JWT carrying the old role until expiry if RS ignores current state. If the new Approver role activates while Creator remains ALLOW, reports must show **SoD overlap exposure**. Even after the old role is removed, **transaction-level SoD** still bars users from approving payments they originally created.

### Suggested KPIs

- **Mover verified revoke rate** across mandatory old-entitlement paths.
- **Unauthorized overlap duration** of conflicting role/action pairs in effective access.
- **Wrong grants/failed scope reduction**, paired with approval snapshots.
- **Target convergence latency** from policy effectiveAt to actual PEP state.
- **Token/session residual access count**: old role actions still ALLOWed post-revoke.
- **Unverified mapping/coverage** for legacy apps, never dropped from denominators.

One `ROLE_CHANGED` event does not make an accurate denominator if multiple permissions/targets must change or one person holds multiple employment/access epochs.

## 12. Leaver Reporting: Closure Criterion Is Verified Deprovisioning

Leaver is usually the highest-risk report. Distinguish **account disablement**, **entitlement revocation**, **token/session termination/restriction**, and **effective access evidence**.

### Per-Access-Path Report Statuses

| Status | Meaning | Handling |
|---|---|---|
| **NOT_STARTED** | Revoke not yet sent or effectiveAt not reached. | Track deadline/owner. |
| **REQUESTED** | Request dispatched/connector queued. | Track retries/backlog. |
| **APPLIED** | IdP/SCIM/target accepted change. | Must not report VERIFIED yet. |
| **READBACK_CONFIRMED** | Config/grant absent per target state. | Verify token/session/PEP behavior per capabilities. |
| **VERIFIED_DENY** | Revoked access path denied by PEP per policy, with positive control/no forbidden side effects. | Count as pass for that path. |
| **RESIDUAL_ALLOW** | PEP still executes old action. | Containment, incident/remediation, SLA risk. |
| **UNVERIFIED** | Missing telemetry/negative proof, target outage, or untrusted mapping. | Count as coverage gap, not success. |
| **EXCEPTION_APPROVED** | Owner/risk-approved exception with scope and expiry. | Report separately; never blend into verified deny. |
| **FAILED** | Connector/target returned substantive error. | Escalate and retry per runbook. |

### Separating Workflow Completion from Security Outcomes

~~~text
Leavers effective this week                    : 100
IGA workflows marked completed                : 100
Required target-access paths                  : 420
Paths with verified DENY                      : 405
Paths with residual ALLOW                     : 2
Paths lacking proof / unavailable             : 13

Workflow completion                           : 100/100
Required-path verification coverage           : 405/420
Overall "all required paths verified"         : NOT MET
~~~

**Hypothetical figures illustrating the gap, not real enterprise metrics.** Counting **405 verified paths** and claiming "100% Leavers safe" goes beyond what the evidence supports.

### Leavers Can Involve Many Credentials

- IdP/SSO sessions and app-local sessions.
- Issued OAuth access tokens, refresh grants; JWTs still holding `exp`.
- SaaS PATs/API keys managed outside OAuth infrastructure.
- VPN, PAM activations, DB roles/sessions, cloud federation.
- Application-side direct ACLs and group-based roles.
- Rights to read vaults or edit CI/CD/repos holding service credentials.
- Workloads still running validly where the **human owner** needs permissions removed and handed over.

**Never delete an approved workload solely because its human owner left**, yet record new owners, removed personal access, and credential rotation needs.

## 13. Residual Access Reporting

**Residual access** is effective permission persisting after a policy/event required it to end, typically caused by **unexpired JWTs/sessions, local ACLs, caches, connector lag, app-specific PATs, stale trusts, mis-provisioning**, or execution paths bypassing PEPs.

### Signals to Correlate

1. **Effective event** from HRIS/IGA or expiry policy.
2. **Desired revoked permission set** by subject/target/action/resource.
3. **Connector/IdP/SCIM events** sharing operationId/correlationId.
4. **Target readback** of roles/credentials/account status.
5. **Token issuance/introspection/session events** where available and permitted.
6. **API/PEP decisions** matching subject, action, tenant, and timestamp.
7. **Business commit outcomes** revealing whether side effects occurred.
8. **Exception/incident state** and exact owner.

### Distinguishing Observations from Conclusions

| Observation | What Can Be Substantiated? |
|---|---|
| Leaver gets `AUTH_SUCCESS` at IdP. | Potential identity/session policy drift; verify subject/authority. |
| API logs `AUTHZ_DENY` post-Leaver. | Request path was blocked; not successful access. |
| API logs `AUTHZ_ALLOW` post-effectiveAt. | One path permitted per logs; check provenance, business effects, exceptions, scope. |
| API HTTP 503 during test. | Authorization unverifiable; do not count as `VERIFIED_DENY`. |
| SCIM 204 yet local PAT still exports. | Actual residual access via local PAT path. |
| Zero API logs all week. | Unknown whether API saw traffic; does not mean access is gone. |

### Prioritize by Risk

A read-only token on public resources and a cross-tenant privileged account able to delete data should not simply sum as **"1 residual credential"** in a single summary table. Display **risk tier, data sensitivity, blast radius, exploitability, duration, and owner**, while keeping raw counts for audit.

## 14. Access Request, RBAC/ABAC, SoD, and Access-Review Reporting

### Approval-to-Effective-Right Reconciliation

Separate entities clearly in reports:

| Object | Fields to Store | Meaning |
|---|---|---|
| **Access request** | requestId, requester, beneficiary, resource, requested scope. | Initial demand. |
| **Approval** | approver identity, decision, policyVersion, timestamp. | Authoritative decision. |
| **Approved entitlement snapshot** | roles/actions/tenant, TTL, conditions, version. | Permitted grants. |
| **Provisioning operation** | operationId, target, status, attempt. | Execution step, may retry. |
| **Actual target state** | role membership/direct ACL/current config. | Existing grant. |
| **Effective authorization** | verified actor/action/resource/context and ALLOW/DENY. | Rights enforced at PEP. |
| **Access review item** | reviewer, KEEP/REVOKE/EXCEPTION, dueAt. | Whether rights remain valid. |
| **Review remediation evidence** | appliedAt, target readback, verifiedAt. | Whether REVOKE decisions took effect. |

### Reports to Support

- **Self-approval violations:** requester/beneficiary/approver share stable subjects where SoD forbids.
- **Unapproved privileged grants:** target holds roles/rights lacking matching approved snapshots.
- **Review decisions pending execution:** reviewer selected REVOKE yet connector/PEP has not DENIED.
- **Review coverage & aging:** due/overdue items, reviewer delegations, active exceptions.
- **RBAC role drift:** role definitions differing from catalog/approvals.
- **ABAC policy gaps:** PEPs failing to enforce tenant/resource classification, subject lifecycle, or dynamic policy conditions.
- **Transaction-level SoD:** employee holds new role yet created historical payments and cannot self-approve them.

**A reviewer marking KEEP does not legitimize out-of-band grants**, especially admin roles or cross-tenant rights. Likewise, unexecuted REVOKE review items must report **`PENDING_REMEDIATION`**, not blend into "campaign completed."


## 15. Privileged Access, PAM/JIT, and SoD Violation Reporting

Privileged permissions may be **short-lived activations**, yet direct grants and live sessions can outlast requested windows. Reports must measure **effective privilege**, not merely approved JIT ticket counts.

| Measurement Group | Data | Alerts |
|---|---|---|
| **Standing admin grants** | Principal × target × admin actions/grants without short expiry. | Long-lived, ownerless, or unapproved privileges. |
| **JIT activations** | Request, approver, scope, start/end, reason, sessions. | Activations outside change windows or self-approved. |
| **JIT expiry enforcement** | Target grant readback and API/role-assumption DENY post-expiry. | Expired in PAM yet still ALLOW at target. |
| **Break-glass usage** | Emergency identity, approver/incident, actions, reason, post-use review. | Used without incident or lacking post-review. |
| **Sensitive credential use** | Secret/key accesses, token issuances, role assumptions. | Leaver human owners still able to read service keys. |
| **SoD** | Creator/Approver, grantor/reviewer, policy editor/auditor. | One effective controller controls both sides. |
| **Session recording coverage** | Required privileged sessions having protected audits. | Direct API/SSH paths bypassing recording. |

### Privilege-Hours

A useful metric when backed by reliable validity intervals:

\[
\text{PrivilegeHours} =
\sum_i \text{durationHours}(\text{effective grant interval}_i)
\]

Counting must handle **overlaps**: one principal holding two overlapping grants for the same action should not necessarily double-count **effective capability** hours, though both grants must report separately as **two permission paths**. Never use **requested** hours in place of actual **ALLOW** hours.

### Control-Level SoD

Two differently named service accounts may be controlled by the same admin or pipeline operator. SoD reporting must trace **trust/assumeRole graphs, workflow editors, secret readers**, and approval authorities—not usernames alone. When risk appears, require evidenced owner reviews rather than assuming fraud automatically.

## 16. IdP, SSO, MFA, and Risk-Based Access Reporting

Authentication reports evaluate **availability, risk, and resilience**, yet must never equate login success with API permissions.

### Useful Measurement Tables

| Metric | Proper Interpretation | Common Measurement Traps |
|---|---|---|
| **Authentication success/failure** | Auth attempts by principal/client, reason codes. | One user retrying repeatedly; high failures may be misconfiguration. |
| **MFA enrollment coverage** | Share of in-scope identities with policy-compliant authenticators. | Enrollment does not prove the factor was used on critical actions. |
| **Phishing-resistant usage** | Share of high-risk requests using compliant assurance. | `amr=mfa` alone does not prove phishing resistance. |
| **Step-up required/completed** | Challenges issued, verified completions, fails/cancels/timeouts. | Completion does not equal business authorization ALLOW. |
| **Suspicious sign-ins** | Risk-engine detections with provenance/timestamps/FP reviews. | IP/geo/NAT alone cannot prove compromise. |
| **SSO login failures by app** | Separate IdP, SP, and SAML/OIDC config drift. | Never merge API 401/authz 403 into IdP auth failures. |
| **Factor recovery/changes** | MFA changes, password resets, admin recoveries, trusted approvals. | Recovery can serve as an assurance bypass vector. |
| **Session age and revocation** | Session creation/termination, current policy state, active sessions. | IdP logout does not kill SP sessions/issued JWTs. |

### MFA and Step-Up in Reports

A user may complete MFA at 08:00 yet require WebAuthn reauthentication at 16:00 to approve a payment. Check **verified authentication time, required assurance, policy version, and final PEP decision**, rather than treating access token `issuedAt` or refresh times as fresh authentication proofs.

Without metrics tracking **false step-ups** or **factor recovery friction**, organizations risk piling on prompts without raising security. Reports should separate **real phishing attempts, user cancellations, IdP outages, expired challenges, and helpdesk recoveries**.

## 17. OAuth Access Token, Refresh Token, and Session Reporting

In OAuth/OIDC systems, **IdP sessions, RP sessions, authorization grants, refresh tokens, and access tokens** follow distinct lifecycles. Tracking them under one label "session revoked" generates misleading reports.

### Token Signal Set

- **AS token issuance**: issuer, client, protected subjectRef, audience, scopes, expiry, grantRef, tokenRef if any.
- **Refresh grant changes**: issued/rotated/revoked/reuse detected and owner/client context.
- **API JWT validation**: signature/issuer/audience/token type/exp/nbf outcomes, key/JWKS drift.
- **Opaque token introspection**: active/inactive outcomes, cache/availability, and fail-safe behavior.
- **Resource authorization**: action, tenant/resource, PEP ALLOW/DENY, current entitlements/policies.
- **Revocation events**: effectiveAt/appliedAt, RS deny evidence, stale token caches, leftover sessions.
- **App-local API keys/PATs**: inventoried/revoked separately if outside OAuth infrastructure.

### Separating Token Errors from Permission Errors

| API Event | Outcome Type | Reporting Guidance |
|---|---|---|
| Expired JWT/invalid audience. | Authentication/token validation reject. | Client token flow error, token misuse, or config bug. |
| Valid token, insufficient scope. | Authorization DENY. | Scope/grant mismatch against approved access. |
| Valid token, cross-tenant object. | Resource authorization DENY. | PEP blocking properly; investigate intent by context. |
| Valid old token, Leaver user, API still ALLOWs. | Residual effective access. | Critical review, containment, and evidence. |
| Refresh token revoked yet old JWT ALLOWs. | New issuance blocked, old access remains. | Track two stages; measure revocation latency. |
| API 503 during old-token probe. | Target unavailable/unknown. | UNVERIFIED, never count as DENY. |

**Never log raw access/refresh tokens to join logs.** Use protected token references/correlation per issuer contracts and access controls, or test with controlled test tokens where authorized.

## 18. Service Account and Non-Human Identity Reporting

IAM reports must cover **service principals, CI/CD identities, Kubernetes ServiceAccounts, batch accounts, machines, and API clients**. "Non-interactive" does not mean low risk.

| Metric | Unit | What to Check |
|---|---|---|
| **Owner coverage** | Workload principals with active business/technical owners. | Departed/transferred human owners; `ownerRef` needs updates. |
| **Approved need/expiry** | Service identities with purpose, asset owner, review/expiry. | Orphan principals lacking applications or targets. |
| **Broad grants** | IAM roles/API scopes/DB privileges exceeding duties. | Effective permissions, inheritance/assumeRole, wildcards. |
| **Cross-environment trust** | Dev/staging principals able to assume prod. | Issuer/subject/branch/namespace trust policies. |
| **Credential posture** | Secret/key/cert age, expiry, rotation, old-key validity. | Rotations not revoking old tokens/keys immediately. |
| **Token issuance anomalies** | Off-schedule/off-run app-only tokens, odd audiences/scopes. | Job schedules are not time-bound entitlements. |
| **Decommission verification** | Trusts, grants, sessions, PATs, and PEP DENY. | Deleting a CronJob/VM does not revoke OAuth clients/DB logins. |
| **CI/CD control graph** | Who edits pipelines/repos/approvals and reads secrets. | One person controlling multiple service accounts creates SoD conflicts. |
| **Batch reliability** | Expected runs, actual runs, retries, duplicates/timeouts. | Missed runs break business workflows even while permissions stay valid. |

### Human Owner Leaver Differs from Workload Leaver

When a job's owning employee leaves, **never auto-delete batch accounts serving valid work**. Transfer ownership, strip the former employee's repo/vault/CI/CD access, evaluate secret rotation, and confirm the service still runs properly in scope. Reports must track **both dimensions**: human access revoked and workload continuity maintained.

## 19. SCIM, Provisioning Connectors, and Reconciliation Reporting

A connector may **ACK** success while the target fails to update or other roles/tokens linger. Separate operational reliability from effective permissions.

### Logical Operation Funnel

~~~mermaid
flowchart LR
    R["Approved operation"] --> S["Sent to connector"]
    S --> A["Target ACK"]
    A --> B["Target readback"]
    B --> V["PEP verification"]
    V --> C["Completed with evidence"]
    S --> F["Failure / Retry / DLQ"]
    A --> F
    B --> F
    V --> F
~~~

| Metric | Definition | Alert |
|---|---|---|
| **Queue lag** | Wait time from eligible operation to first dispatch. | Do not count pending approvals as connector lag. |
| **Attempt rate** | Attempts per logical operation. | Retry counts must not count as multiple revoke requests. |
| **HTTP 429/5xx by target** | Rate limits/network/provider errors. | Never auto-classify 404/409 identically across providers; check semantics. |
| **Dead-letter count/age** | Operations stuck without automated handling. | DLQs must preserve operation/subject correlation. |
| **ACK rate** | Connector received success response per contract. | Neither target readback nor verified rate. |
| **Readback rate** | Target state matches desired snapshot. | May still fail to block JWT/SP sessions. |
| **Verified enforcement rate** | Required access paths passed appropriate probes. | Depends on coverage and target health. |
| **Provisioning drift** | Actual roles differ from desired/approved. | Manual out-of-band grants require investigation. |
| **Late event/replay** | Stale lifecycle revisions skipped or misapplied. | Regrants after Leaver are incidents. |

**Never equate "connector response 200/204 = entire account is safe."** When a target supports SCIM yet lacks effective-access probing APIs, record the **coverage limitation** and apply owner-accepted compensating controls.

## 20. Data Quality, Integrity, and Coverage

A KPI can be severely skewed by **missing logs, bad mappings, clock drift, schema mismatches, or delayed data**. Those limitations themselves must become dedicated reports.

### Quality Dimensions

1. **Completeness:** which sources and required targets report full data? Are there missing intervals?
2. **Validity:** do eventType, schemaVersion, status, and reference keys match contracts?
3. **Uniqueness:** are matching eventIds duplicate deliveries or real distinct business attempts?
4. **Consistency:** HRIS says Leaver yet IdP is ACTIVE and ERP still ALLOWs?
5. **Freshness:** `dataAsOf`, lag, and TTLs of risk/entitlement caches?
6. **Provenance:** do logs have trusted producers, cryptographic transport, and traceability?
7. **Temporal correctness:** time-valid subject mappings, lifecycle revisions, clock quality?
8. **Coverage:** do required targets/PEPs/resource paths have real probes or telemetry?
9. **Privacy/security:** are raw credentials kept out of raw logs, query exports, and dashboards?
10. **Reproducibility:** do identical snapshots/policies/calculation versions yield identical numbers?

### Reports Must Never Turn UNKNOWN into PASS

| Deficiency | Proper Recording |
|---|---|
| Target SaaS lacks audit API. | `TELEMETRY_UNAVAILABLE`, risk owner, compensating control. |
| Identity mapping relies on email alone. | `UNVERIFIED_MAPPING`; never attribute actions automatically to staff. |
| Probe returns 503. | `UNVERIFIED_OUTAGE`, do not count as policy DENY. |
| Connector drops events for 2 hours. | `INGESTION_GAP`, affected window and reduced completeness. |
| Source clock skewed by minutes. | `CLOCK_UNCERTAIN`; SLAs must account for error margins. |
| Late event arrives after report release. | Late correction/version, never silent edits. |
| Unable to determine service principal owner. | `OWNER_UNKNOWN` and remediation. |
| API logs only authorization ALLOW, no business commit. | `ACTION_ALLOWED`, business outcome `UNKNOWN`. |

### Sampled Traces Differ from Audit Events

Distributed traces are often sampled to save costs. Never use **sampled spans** as the audit denominator for permission grants/revocations where critical actions must be logged completely. Monitoring must distinguish **sampling ratios, dropped event counters, audit delivery guarantees, and unlogged targets**.


## 21. KPI Dictionary: Name, Unit, Denominator, Time, and Accountability

Each metric requires a **data contract**. Terms like "Leaver completion," "MFA compliant," or "revoke success" are easily interpreted differently across HR, IAM, SOC, and Audit.

| Metric | Unit/Object | Proper Denominator | Pass Criteria | Typical Owner |
|---|---|---|---|---|
| **Joiner readiness** | Joiner employment epoch | Cohort of Joiners needing provisioning | All mandatory entitlements verified by deadline, zero excess access. | IAM Ops/HR. |
| **Mover revoke coverage** | Old-right access path | All paths required revoked per approved delta. | Verified DENY at target. | IGA/App owner. |
| **Leaver verified coverage** | Required access path | All mandatory Leaver paths in inventory. | Verified DENY or separately classified policy exception. | IAM/Security. |
| **Leaver all-target completion** | Leaver epoch | Cohort of effective Leavers in period. | All required paths verified, zero residual access. | IAM Ops. |
| **Revocation on-time rate** | Required revoked path/Leaver epoch, clearly defined | Paths with SLA deadlines falling due in cohort. | `verifiedAt <= deadline`, all evidence criteria met. | IAM/SRE. |
| **Residual ALLOW rate** | Access path or actual action | Scope required revoked per policy. | Any ALLOW post-effectiveAt outside approved exceptions. | SOC/App owner. |
| **Access review closure** | Review item | Review items due. | Decision recorded plus execution evidence for REVOKE. | Access Governance. |
| **Privileged exception expiry** | Time-bound exception | Active/due exceptions. | Revoked/verified on time. | PAM/Security. |
| **MFA compliance** | In-scope human identity | Accounts mandated MFA by policy. | Enrolled and validated policy-required authenticator; track usage separately. | IdP team. |
| **Service owner coverage** | Non-human identity | In-scope workload identities, including dormant. | Verified active accountable owner. | Platform/IAM. |
| **Target reporting coverage** | Required target/path | Mandatory source/target catalog, not observed logs alone. | Telemetry + verification capability meet policy. | IAM/SRE. |
| **Data freshness** | Producer/time window | All in-scope sources. | `observedAt/dataAsOf` within SLO, zero missing data windows. | Data Platform. |
| **SoD conflict count** | Conflict instance | Evaluated scope of effective roles/transactions. | Unresolved conflicts, with severity/owner. | Control owner. |
| **Token grant hygiene** | OAuth app/client/subject grants | In-scope approved grants. | Proper audience/scopes/expiry; stale grants cleaned up. | AS/Client owner. |

**Reports must state exact units**: "96% target paths verified" differs completely from "96% of Leaver employees are safe." A single Leaver with 20 unverified targets must not vanish inside a per-person average if the metric measures paths.

### Mandatory Metadata for Every KPI

~~~yaml
metricDefinition:
  id: leaver_verified_required_path_coverage
  version: "2"
  unit: required-access-path
  cohortBy: leaver-effectiveAt
  filters: [approved-required-target-scope, valid-subject-link]
  numerator: countVerifiedDenyPaths
  denominator: countRequiredPaths
  exclusions: [none-by-default]
  exceptionsReportedSeparately: true
  timeZone: UTC
  eventTimeField: effectiveAt
  asOfField: dataAsOf
  requiredEvidence: [target-healthy, effective-policy-deny, no-forbidden-side-effect]
  ownerRef: iam-operations
  description: "Share of required-to-revoke access paths with valid DENY evidence"
~~~

This is an **illustrative data specification**, not syntax of a specific reporting engine. Never accept a metric showing only a name, value, and stoplight color **without denominator and evidence definitions**.

## 22. Monitoring Formulas: Coverage, Latency, Backlog, Error Budget

### 22.1. Coverage by Access Path

Let \(T\) be the **set of required access paths** in scope, and \(V\) be the set of paths with valid **verified deny evidence** at reporting time:

\[
\operatorname{Coverage}_{\mathrm{verified}} =
\begin{cases}
\dfrac{|V|}{|T|}\times 100\%, & |T|>0\\
\text{N/A}, & |T|=0
\end{cases}
\]

**Never let a zero denominator output 100%.** Output N/A or `NO_APPLICABLE_TARGETS` backed by inventory verification; if inventory is missing, report UNKNOWN, not 0.

### 22.2. On-Time Revocation

For required paths that are due and have applicable deadlines:

\[
\operatorname{OnTimeRate} =
\frac{\#\{p \in T_{\text{due}}: \operatorname{verifiedAt}_p \leq \operatorname{deadline}_p\}}
{|T_{\text{due}}|}\times 100\%
\]

Separate **verified late**, **still ALLOW**, **unverified**, **failed**, and **approved exception**. If policy sets SLAs **per whole Leaver**, take the timestamp when that Leaver's **final mandatory target** is verified.

### 22.3. Revocation Latency

\[
L_p = \operatorname{verifiedAt}_p - \operatorname{effectiveAt}_p
\]

\[
L_{\mathrm{workflow}} =
\max_{p \in \mathrm{requiredPaths}}(\operatorname{verifiedAt}_p)
-\operatorname{effectiveAt}_{\mathrm{workflow}}
\]

Compute **completed** workflow latency only when **every required path has a valid `verifiedAt`** tied to the right `effectiveAt`. If any path is missing, retain `INCOMPLETE/UNVERIFIED` and never include that workflow in a "successful completions" histogram without disclosing selection bias.

### 22.4. Connector Backlog and Age

~~~text
PendingOperations(t) =
  logical operations not yet at policy terminal state at time t

OldestPendingAge(t) =
  t - min(eligibleAt of pending operations)

RetryAmplification =
  total delivery attempts / distinct logical operations in scope
~~~

Never count one operation retried three times as three access requests. Preserve `operationId` across attempts; lacking idempotency/provenance inflates metrics.

### 22.5. SLAs and Error Budgets

If policy specifies e.g. **99.5% of required Leaver paths must reach verified DENY within 15 minutes**, measure against explicit cohorts/target risk tiers. This is an **illustrative assumption**, not a mandatory standard. Late-path allowances under an SLO must specify rounding rules and sample sizes; a single critical admin path may carry **zero-tolerance** even if overall rates exceed target.

### 22.6. Things That Must Not Be Combined

- **Authentication failures** and **authorization denials** are two distinct categories.
- **User counts** and **account counts** differ; one user holds multiple accounts.
- **Operations** and **attempts** differ.
- **Access review decisions** and **actual entitlement revocations** differ.
- **Role assignments** and **effective capabilities** differ.
- **Raw access events** and **committed business actions** differ.
- **System healthy** and **security verified** are not synonymous.

## 23. Illustrative SQL: Reporting Input Data Model

The following queries use **PostgreSQL-like syntax** over normalized logical tables, not vendor DDL or live tables. Production requires **data contracts**, PII protection, schema versions, trusted identity mappings, and accurate target inventories.

~~~sql
-- Cohort business events:
-- lifecycle_event(event_id, authority, tenant_id, subject_id,
--   employment_epoch, event_type, revision, effective_at,
--   occurred_at, observed_at)
--
-- Required paths from approved access inventory at lifecycle boundary:
-- required_revoke_path(path_id, lifecycle_event_id, target_id,
--   target_account_id, entitlement_id, action_id, resource_scope,
--   deadline_at, risk_tier)
--
-- Verification evidence (validated and linked to actual PEP path):
-- verification_evidence(evidence_id, path_id, evidence_type,
--   status, occurred_at, observed_at, verified_at,
--   target_healthy, no_unauthorized_side_effect)
--
-- Effective authorization events:
-- authorization_event(event_id, authority, tenant_id, subject_id,
--   target_id, action_id, resource_ref, decision,
--   occurred_at, observed_at, business_effect)
--
-- Verified identity mapping/link tables are assumed to exist;
-- never join by mutable email or IP.
~~~

### Query Guardrails

- Scope by **authority, tenant, subject/epoch, target, and time interval**.
- Use **`required_revoke_path`** from approved catalogs as denominator, not targets that happen to emit logs.
- Deduplicate **delivery duplicates** via eventId/source/version while preserving distinct real business attempts.
- Never treat **`CONNECTOR_ACK`** events as verified evidence.
- Use half-open intervals and declare UTC/cutoffs.
- Check **clock skew, event revisions, late arrivals** before computing SLAs.
- Never output raw tokens, session cookies, credentials, or full personal payloads.

## 24. SQL: Verified Revocation Rate and Classifying Unfinished Paths

Illustrative query demonstrating how **missing evidence is never converted to PASS**. For reproducible reports, queries must run against **locked consistent snapshots** rather than mutating streams lacking an as-of cutoff.

~~~sql
WITH cohort AS (
    SELECT e.event_id
    FROM lifecycle_event e
    WHERE e.event_type = 'LEAVER_EFFECTIVE'
      AND e.effective_at >= TIMESTAMPTZ '2026-11-16 00:00:00+00'
      AND e.effective_at <  TIMESTAMPTZ '2026-11-23 00:00:00+00'
),
proof AS (
    SELECT
        v.path_id,
        MAX(v.verified_at) AS last_verified_at
    FROM verification_evidence v
    WHERE v.evidence_type = 'EFFECTIVE_ACCESS_PROBE'
      AND v.status = 'VERIFIED_DENY'
      AND v.target_healthy = TRUE
      AND v.no_unauthorized_side_effect = TRUE
    GROUP BY v.path_id
),
population AS (
    SELECT
        p.path_id,
        p.deadline_at,
        proof.last_verified_at
    FROM required_revoke_path p
    JOIN cohort c
      ON c.event_id = p.lifecycle_event_id
    LEFT JOIN proof
      ON proof.path_id = p.path_id
)
SELECT
    COUNT(*) AS required_paths,
    COUNT(last_verified_at) AS verified_paths,
    COUNT(*) - COUNT(last_verified_at) AS missing_proof_paths,
    COUNT(*) FILTER (
        WHERE last_verified_at IS NOT NULL
          AND last_verified_at <= deadline_at
    ) AS verified_within_deadline,
    ROUND(
        100.0 * COUNT(last_verified_at) / NULLIF(COUNT(*), 0),
        2
    ) AS verified_coverage_percent
FROM population;
~~~

### Limitations to Address Before Production

- **`MAX(verified_at)`** selects the latest observation in this example; it can mask a path **regranted after an earlier DENY**. Production must inspect **as-of state, event revisions, sustained DENY**, and absence of unauthorized reactivations.
- The query omits **`RESIDUAL_ALLOW`, approved exceptions, and SLA breach categories**; join appropriate event/case sources.
- If a path spans multiple RS nodes or routes, **`path_id` must cover all policy-required endpoints** or child coverage records; one probe does not automatically cover every node.
- If verification evidence came from an untrusted source or tested an already-expired token where early revocation was needed, mark proof invalid.
- **`deadline_at`** must derive from policy/risk/target rather than adding a fixed TTL to every case.
- When count = 0, division yields **NULL**, which must render as N/A with catalog scope rather than defaulting to 100%.
- Example SQL does not solve **rehires, subject identity ambiguity, clock drift, or late ingestion**; those belong to the pipeline.


## 25. SQL: Detecting API ALLOW After Leaver or Mover

When searching for **post-Leaver residual access**, never join solely by email or unscoped subjects. Assume tables map reliable **authority + tenant + stable subject ID** over time and events carry verified provenance.

~~~sql
WITH leaver AS (
    SELECT
        e.authority,
        e.tenant_id,
        e.subject_id,
        e.employment_epoch,
        e.effective_at,
        e.event_id
    FROM lifecycle_event e
    WHERE e.event_type = 'LEAVER_EFFECTIVE'
      AND e.effective_at >= TIMESTAMPTZ '2026-11-16 00:00:00+00'
      AND e.effective_at <  TIMESTAMPTZ '2026-11-23 00:00:00+00'
)
SELECT
    l.event_id AS lifecycle_event_id,
    l.subject_id,
    l.tenant_id,
    a.target_id,
    a.action_id,
    a.resource_ref,
    a.event_id AS authorization_event_id,
    a.occurred_at AS allowed_at,
    a.business_effect
FROM leaver l
JOIN authorization_event a
  ON a.authority = l.authority
 AND a.tenant_id = l.tenant_id
 AND a.subject_id = l.subject_id
 AND a.occurred_at >= l.effective_at
WHERE a.decision = 'ALLOW';
~~~

### Post-Query Checks Needed

1. **Temporal subject/account mapping:** users may rehire after Leaver; API logs must bind to the exact **employment/account epoch**. This simple query omits that logic.
2. **Target/action scope:** approved exceptions or legal retention can alter conclusions; check policy.
3. **Trust and event sources:** "ALLOW" API logs can be spoofed by clients if ingestion skips provenance checks.
4. **Authorization vs commit:** an ALLOW does not prove transactions/exports completed; join downstream business events where needed.
5. **Coverage:** if an app emits no logs, 0 rows does not mean zero access.
6. **Clock drift:** when event times are unreliable, inspect sequences/traces and uncertainty rather than relying on absolute timestamp comparisons.
7. **Sensitive data:** `subjectRef`, IPs, and `resourceRef` can be personal data; restrict output to authorized viewers.

### Mover Queries Must Inspect Permission Deltas

For Movers, do not flag every post-effectiveAt ALLOW as wrong: **toKeep** and **toGrant** are permitted. Join against **approved revoked-entitlement sets** and **resource-level permission mappings**, avoiding treating one role name as a single API action.

## 26. SQL: Reporting Pending Access-Review REVOKEs

Assume normalized tables:

~~~sql
-- access_review_item(
--   review_item_id, campaign_id, subject_ref, target_id,
--   entitlement_id, reviewer_ref, decision, decided_at)
--
-- review_revocation(
--   review_item_id, operation_id, required_path_id, deadline_at)
--
-- verification_evidence (... path_id, status, verified_at, ...)
~~~

Example query for **review remediation backlog**:

~~~sql
WITH verified AS (
    SELECT DISTINCT v.path_id
    FROM verification_evidence v
    WHERE v.evidence_type = 'EFFECTIVE_ACCESS_PROBE'
      AND v.status = 'VERIFIED_DENY'
      AND v.target_healthy = TRUE
      AND v.no_unauthorized_side_effect = TRUE
)
SELECT
    i.campaign_id,
    i.review_item_id,
    i.subject_ref,
    i.target_id,
    i.entitlement_id,
    r.operation_id,
    r.deadline_at,
    CASE
      WHEN v.path_id IS NOT NULL THEN 'VERIFIED_AT_LEAST_ONCE'
      WHEN CURRENT_TIMESTAMP > r.deadline_at THEN 'OVERDUE_UNVERIFIED'
      ELSE 'PENDING_VERIFICATION'
    END AS report_state
FROM access_review_item i
JOIN review_revocation r
  ON r.review_item_id = i.review_item_id
LEFT JOIN verified v
  ON v.path_id = r.required_path_id
WHERE i.decision = 'REVOKE';
~~~

**Important:** `VERIFIED_AT_LEAST_ONCE` is not a final state if **regrants/rollbacks** happen or multiple endpoints need coverage. Production reports must verify **latest authoritative state as-of**, effective rights per target, exceptions, and items lacking reviewers/approvals. Using `CURRENT_TIMESTAMP` varies with runtime; reproducible reports require **freezing `asOf`** and storing execution metadata.

## 27. Java Pseudocode: Snapshot-Based Report Calculation Model

Reporting jobs must not calculate rates solely by reading connector success counts. Minimal designs require **cohorts, required paths from approved inventory, verified evidence, and an as-of cutoff**.

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Set;

record RequiredPath(
    String pathId,
    String lifecycleEventId,
    String subjectRef,
    String targetId,
    String entitlementRef,
    Instant effectiveAt,
    Instant deadlineAt
) {}

record VerifiedEvidence(
    String evidenceId,
    String pathId,
    Instant verifiedAt,
    boolean targetHealthy,
    boolean policyDenied,
    boolean noForbiddenSideEffect
) {}

record MetricResult(
    int requiredPaths,
    int verifiedPaths,
    int unverifiedPaths,
    int onTimeVerifiedPaths,
    Instant dataAsOf
) {}

interface ApprovedInventory {
    List<RequiredPath> requiredPathsForCohort(
        Instant cohortStart, Instant cohortEnd, Instant dataAsOf);
}

interface EvidenceRepository {
    List<VerifiedEvidence> evidenceForPathsAsOf(
        Set<String> pathIds, Instant dataAsOf);
}

// Pseudocode: helper classes/constructors not shown.
final class RevocationReportService {
    private final ApprovedInventory inventory;
    private final EvidenceRepository evidence;

    MetricResult compute(
        Instant start, Instant end, Instant dataAsOf) {

        List<RequiredPath> required =
            inventory.requiredPathsForCohort(start, end, dataAsOf);

        Set<String> ids = required.stream()
            .map(RequiredPath::pathId)
            .collect(java.util.stream.Collectors.toSet());

        Map<String, List<VerifiedEvidence>> byPath =
            groupByPath(evidence.evidenceForPathsAsOf(ids, dataAsOf));

        int verified = 0;
        int withinSla = 0;

        for (RequiredPath path : required) {
            boolean hasValidProof = byPath
                .getOrDefault(path.pathId(), List.of())
                .stream()
                .anyMatch(v ->
                    v.targetHealthy()
                    && v.policyDenied()
                    && v.noForbiddenSideEffect()
                    && !v.verifiedAt().isAfter(dataAsOf));

            if (hasValidProof) {
                verified++;
                boolean onTime = byPath.get(path.pathId()).stream()
                    .anyMatch(v ->
                        v.targetHealthy()
                        && v.policyDenied()
                        && v.noForbiddenSideEffect()
                        && !v.verifiedAt().isAfter(path.deadlineAt())
                        && !v.verifiedAt().isAfter(dataAsOf));
                if (onTime) withinSla++;
            }
        }

        return new MetricResult(
            required.size(),
            verified,
            required.size() - verified,
            withinSla,
            dataAsOf
        );
    }
}
~~~

### Important Limitations of This Java Example

- This is **architectural pseudocode**, as `groupByPath` and repository adapters are omitted; it cannot be compiled/run as-is.
- **`anyMatch`** only proves one point-in-time DENY and does not prevent **subsequent regrants**. Production must compute latest as-of and **sustained effective state**, replays/revisions, and all required nodes/actions.
- **`ApprovedInventory`** needs reliable source/policy snapshots, handling **subject epochs** and complete target catalogs rather than reading "targets with logs."
- If API evidence came from a 503 or an expired token when early revocation proof was required, repositories must **exclude it from `VERIFIED_DENY`** per evidence contracts.
- Never collapse one person with multiple targets into "Leaver completed" before checking all-target closure.
- `DataAsOf` must accompany **snapshot/reference versions, ingestion watermarks**, and reproducibility metadata.
- Never log full raw evidence or subject profiles when exporting metrics.

### Why Compute Two Separate Metrics?

**Verified paths** measures evidence coverage; **on-time verified paths** measures SLA performance. A path verified past SLA **should count as covered yet still late**. That avoids erasing an SLA breach just because remediation eventually succeeded.

## 28. YAML: Contract for a Reproducible Monitoring Report

~~~yaml
report:
  id: iam-lifecycle-health-weekly
  version: "1.3"
  title: "IAM Lifecycle Monitoring - Weekly"
  language: vi
  ownerTeam: iam-operations
  approvers: [iam-governance, security-assurance]
  frequency: weekly
  timezone: Asia/Ho_Chi_Minh
  periodStart: "2026-11-16T00:00:00+07:00"
  periodEndExclusive: "2026-11-23T00:00:00+07:00"
  dataAsOf: "2026-11-23T04:00:00+07:00"
  revision: 1
  status: PROVISIONAL
  cohortKey: [subjectAuthority, tenantRef, stableSubjectRef, employmentEpoch]
  datasets:
    - hr_lifecycle_event
    - iga_entitlement_snapshot
    - idp_token_session_metadata
    - scim_connector_operations
    - required_target_inventory
    - target_grant_readback
    - pep_verification_evidence
    - protected_audit_events
  metrics:
    - id: leaver_required_path_verified_coverage
      definitionVersion: "2"
      groupBy: [riskTier, targetType]
    - id: mover_revoke_overlap_window
      definitionVersion: "1"
    - id: non_human_owner_coverage
      definitionVersion: "3"
  evidencePolicy:
    connectorAckIsNotVerified: true
    requireTargetHealthyForDenyProbe: true
    requireNoForbiddenSideEffects: true
    distinguishUnknownFromPass: true
  output:
    viewers: [iam-ops, security, authorized-auditors]
    includeRawCredentials: false
    includeUnverifiedTargetList: true
    includeIncidentAndOwnerRefs: true
  reproducibility:
    sourceSnapshotRef: snapshot-iam-20261123-04
    calculationVersion: "iam-report-code-v8"
    policyCatalogVersion: "access-policy-v21"
    requiredTargetCatalogVersion: "target-catalog-v10"
~~~

This is an **illustrative report contract**, not a specific platform schema. If the cutoff period lacks complete data (watermark unreached), mark **`PROVISIONAL`**, publish deltas when releasing `FINAL`, and preserve **revision audit trails**.


## 29. Sample Weekly Report: Identity Lifecycle Monitoring

**Illustrative report framework — hypothetical data, not real enterprise data.**

**Report title:** Identity Lifecycle Monitoring — Week of 16–22/11/2026.  
**Measurement period:** `[2026-11-16 00:00, 2026-11-23 00:00)`, Asia/Ho_Chi_Minh.  
**As-of:** 2026-11-23 04:00, Asia/Ho_Chi_Minh.  
**Status:** PROVISIONAL (one target SaaS app still missing data feed).  
**Governing units:** IAM Operations; Security Assurance; application owners.

### A. Executive Snapshot

| Metric | Hypothetical Result | Interpretation |
|---|---:|---|
| Joiner employment epochs | 60 | 58 READY, 2 PARTIAL; do not assume the 58 lack excess grants. |
| Mover employment events | 35 | 32 VERIFIED, 3 pending target/SoD review. |
| Leaver employment epochs | 100 | 100 workflow records completed in IGA; insufficient evidence for full scope. |
| Leaver required access paths | 420 | Denominator from approved target inventory. |
| Verified DENY paths | 405 | 398 within SLA, 7 past SLA. |
| Residual ALLOW paths | 2 | API/credentials detected still allowing access; incident needed. |
| Unverified/missing-proof paths | 13 | Missing readback/probes, outages, or incomplete mappings. |
| Non-human identities | 450 | 12 lack verified active owners. |
| Privileged/JIT activations | 86 | 2 activations have expiry/readback gaps. |
| Monitoring coverage gaps | 3 sources | Impact must be verified; never assume safe. |

### B. Calculated Metrics

~~~text
Required access paths                          420
Verified DENY                                  405
Verified within deadline                       398
Verified late                                    7
Residual ALLOW                                   2
Unverified                                      13

Verified coverage                 = 405 / 420 = 96.43%
Verified within SLA               = 398 / 420 = 94.76%
Residual path fraction            =   2 / 420 =  0.48%
Unverified path fraction          =  13 / 420 =  3.10%
Verified but late                 =   7 / 420 =  1.67%
~~~

Percentages are rounded independently; do not sum percentages expecting an exact 100% if rounding error exists. **These are illustrative data**, and 420 is total **paths** rather than 420 people. Data is insufficient to state **how many of the 100 Leavers completed all paths**, because how the 15 unverified/residual paths distribute across individuals is not given.

### C. Open Risks and Owner Decisions Needed

| Finding | Hypothetical Severity | Evidence/Limitation | Owner | Action |
|---|---|---|---|---|
| R-101 | CRITICAL | Finance API still ALLOWs actions post-Leaver effectiveAt. | Finance API owner + SOC. | Contain credentials/grants; verify DENY across required routes. |
| R-102 | HIGH | Legacy SaaS PAT remains active after user disabled. | SaaS owner/IAM. | Revoke PAT, inspect local ACLs and export logs. |
| R-103 | HIGH | 8 required paths lack target readback. | SCIM/Target ops. | Fix connector/provider visibility; manage as UNVERIFIED. |
| R-104 | MEDIUM | 5 path probes failed due to target unavailable. | SRE/Application owner. | Positive control then rerun negative probes. |
| R-105 | HIGH | 12 service principals lack active owners. | Platform/Asset owner. | Ownership attestation, check trusts/grants, limit orphan risk. |
| R-106 | HIGH | 2 JIT roles lack target expiry evidence. | PAM/Cloud owner. | Readback/deny probes, assess privileged exposure. |

### D. Data Status

- **One SaaS audit feed not yet synced:** report is PROVISIONAL; do not report "0 incidents" for this target.
- **Policy/catalog versions** stored in report metadata for reproducibility.
- **Finalization** scheduled after late-event watermark if policy allows; critical residual ALLOW must be handled immediately without waiting for FINAL.
- **Exception register** tracked separately with scope/owner/expiry and risk acceptance; never inflates verified deny rates.

### E. Sign-Off

**Report owner** confirms scope and calculations. **Security/Risk owner** approves priorities. **Target owners** receive remediations and deadlines. **Auditors** can open protected evidence per RBAC; sign-off does not mean all findings are closed.

**Implementation note:** The template above uses standard Markdown to fit diverse rendering tools. All figures are purely illustrative and do not depict real enterprise data.

## 30. Dashboards and Tracing from Overview to Evidence

A strong dashboard **does more than color boxes green/red**. Readers need to know what is being measured and with what confidence.

### Executive Page

- Monthly JML status by risk tier, trends vs prior periods.
- Leaver verified coverage and on-time rates, **clear units: path vs person**.
- Open residual ALLOWs and critical exceptions.
- Coverage gaps/UNVERIFIED with severity and target owners.
- Privileged/grants posture and service identity owner coverage.

### IAM Operations Page

- Queue backlog by logical operation, attempts, retry reasons, DLQ age.
- SCIM target health: request ACK, readback, verification; distinct statuses.
- Processing duration percentiles by app/risk tier, late events, propagation lag.
- Failure drill-down by correlationId, event revision, target account, connector code.
- Target inventory and data freshness checks.

### Security/SOC Page

- Residual ALLOW post-effectiveAt, token/session anomalies, privileged out-of-band grants.
- Unusual role escalations, SoD candidates with verified actor/resource history.
- Risk-based access challenges vs final API outcomes.
- Evidence timelines and current containment status.

### Application Owner / Auditor Page

- Current effective permissions vs approved snapshots.
- Access review campaign decisions, revoke backlogs, policy exceptions.
- Protected drill-downs: event IDs, approval refs, target readbacks, PEP probes.
- ReportVersion/dataAsOf/source snapshots and how to reproduce figures.

### Display Rules

1. **Metric names and units** always visible (subjects, access paths, operations, events).
2. **As-of, timezone, policy version, and source coverage** displayed.
3. **`UNKNOWN/UNVERIFIED`** rendered distinctly from **`FAILED`** and **`VERIFIED_DENY`**.
4. Filtering available by **tenant, risk tier, target, lifecycle stage, severity, environment** within authorized permissions.
5. Never mix **subject counts** and **token issuance counts** arbitrarily on one chart.
6. Good percentages must never hide **1 critical unverified target**.
7. Numbers changing from corrections/late events require **revision/variance explanations**.
8. Never expose full emails, access tokens, or sensitive HR dossiers to unauthorized viewers.

## 31. When to Alert Immediately vs When Periodic Reporting Suffices

Monitoring reports serve trends and governance, yet high-impact situations demand **detection/response without waiting for scheduled reports**.

| Scenario | Handling |
|---|---|
| **Leaver API still ALLOWs privileged action** | Immediate security alert/incident; contain and verify. |
| **Staging workload assumes production admin out of policy** | Alert immediately; revoke trusts/credentials per incident response. |
| **SaaS SCIM 429s spiking near deadline** | Operational alert and remediation prior to SLA breach. |
| **Service principal ownerless for 30 days** | Governance backlog/risk escalation; not necessarily immediate incident absent abuse. |
| **MFA completion rate trending down week over week** | Trend analysis and UX/IdP provider review. |
| **Access reviews approaching deadline** | Scheduled owner reminders/escalations with deadlines. |
| **Critical app report ingestion gap** | Telemetry health alert, separate from "no incidents." |
| **JIT admin grant still ALLOWs post-TTL** | Risk-based security alert/containment; never wait for monthly reports. |

### Combining Thresholds and Purpose

Never set severity solely by **volume**. One residual cross-tenant privileged grant can be worse than 50 login failures from a misconfigured app. Risk prioritization combines **asset sensitivity, privilege, actor context, actual ALLOW, exploitability, duration, and coverage**.

### Minimal Incident Handoff

~~~yaml
findingRef: residual-access-20261123-011
sourceReportRef: iam-lifecycle-health-weekly-1.3
businessEventRef: jml-leaver-884
affectedSubjectRef: person-884
targetRef: finance-api
action: payment.approve
firstObservedResidualAt: "2026-11-23T02:07:00Z"
lastObservedResidualAt: "2026-11-23T02:10:00Z"
severity: CRITICAL
evidenceRefs:
  - api-allow-331
  - current-role-readback-812
  - lifecycle-effective-884
ownerTeam: finance-security-operations
status: CONTAINMENT_IN_PROGRESS
rawCredentialIncluded: false
~~~

Simulated schema. Alerts require **evidence references and owners**; never send secrets over unprotected chats/webhooks.

## 32. Risk Prioritization and Exception Reporting

Reports may rank findings to focus remediation. Never treat an arbitrary score as a security guarantee.

### Attributes for Risk Evaluation

- **Privilege:** aggregate read-only, PII export, tenant admin, cloud IAM admin, token signing keys.
- **Resource sensitivity:** production/customer data, payments, HR records, secrets.
- **Actual outcome:** did a configured role merely sit there, or did PEP ALLOW transactions post-effectiveAt?
- **Exposure duration:** from policy cutoff to reliable containment/verified DENY.
- **Blast radius:** one tenant, all tenants, one region, or entire organization.
- **Compensating controls:** network isolation, approvals, step-up, transaction SoD, short-lived tokens.
- **Exploitability:** leaked credentials, publicly reachable endpoints, attacker indicators.
- **Uncertainty:** does the target lack logging/verification, or is identity mapping shaky?
- **Owner/expiry:** do findings and exceptions have accountable owners/deadlines?

### Exceptions Must Be an Independent State

If a risk owner accepts a **temporary access exception** for a migration, reports must list **reason, approver, exact principal/action/resource, effective interval, TTL, monitoring, and exit plan**. Never convert exceptions into `VERIFIED_DENY`, because access is **intentionally permitted to continue ALLOW**; measure active/overdue exceptions and govern them.

**Never allow "open-ended/infinite" exceptions** or self-approvals by the benefiting principal where policy requires independence. Hard regulatory/SoD prohibitions may disallow exception overrides altogether.

## 33. Privacy, Security, and Retention of IAM Reports

IAM reports can link **employee accounts, login history, device metadata, relative locations, sensitive permissions, API behaviors, and incidents**. This is high-sensitivity data requiring access controls and purpose limits.

| Control | Solution |
|---|---|
| **Purpose limitation** | Collect strictly for approved JML/operations/security/audit goals. |
| **Data minimization** | Use protected subject refs and aggregated metrics instead of raw HR profiles. |
| **Credential hygiene** | Never log/export raw access/refresh tokens, passwords, OTPs, MFA seeds, private keys, or API keys. |
| **Role-/attribute-based viewing** | Executive summaries differ from SOC details; audit evidence differs from helpdesk views. |
| **Tenant isolation** | Reports/queries/exports prevent Tenant A reviewers from viewing Tenant B without authorization. |
| **Export protection** | Encrypted storage/transit, controlled downloads, watermarks/classifications as needed. |
| **Retention** | Retention aligned with policy/law, authorized legal holds, timely deletion. |
| **Tamper resistance** | Protected append-only/audit trails, separated admins/SoD between report generation and evidence deletion. |
| **Reproducibility** | Snapshot refs, calculation versions, report revisions, signed/attested releases where risk warrants. |
| **Access auditing** | Who viewed, filtered, or exported sensitive reports and when? |
| **Pseudonymization** | Keyed HMAC/managed identity refs when reasonable, protecting mapping keys. |
| **Secure distribution** | Never attach full lists of privileged identities to broad mailing lists. |

### Pseudonymized Does Not Mean Anonymous

If a `subjectRef` or HMAC ID can link back to a person, the data may still constitute **personal data**. Never run plain hashes on low-entropy emails and claim anonymization. Govern mapping keys, access logs, retention, and legal bases per applicable policy.

### Separate Report Generation from Evidence Modification

A production admin should not be able to **delete traces of their own privileged actions** undetected. Reports must build from provenance-verified sources with audit integrity and proper sign-off controls.


## 34. Reliability of Reporting Pipelines and Monitoring the Monitoring System

A fundamental problem: **if the monitoring system breaks, security reports can look deceptively green** because zero bad events arrive. Monitor the data pipeline itself, from producers through report publishing.

~~~mermaid
flowchart TD
    P["IdP / HRIS / IGA / API producers"] --> C["Secure ingestion / collector"]
    C --> V["Schema validation + redaction"]
    V --> Q["Queue / buffer / replay"]
    Q --> N["Normalize + temporal identity mapping"]
    N --> M["Metrics / evidence store"]
    M --> R["Report generation + snapshots"]
    R --> A["Owner access + distribution audit"]
    P -.-> H["Pipeline-health metrics"]
    C -.-> H
    Q -.-> H
    N -.-> H
    M -.-> H
    R -.-> H
    H --> I["Alert on blind spots"]
~~~

### Operational Failures to Detect

| Failure | Report Impact | Control |
|---|---|---|
| **Collector down** | Missing events mistaken for zero abuse. | Producer heartbeats, ingestion gaps, dead-letter/replays. |
| **At-least-once duplicate delivery** | Inflated counts. | EventId/source dedup, keeping distinct business attempts. |
| **Late events** | Reports finalized before complete evidence arrives. | Watermarks, provisional/final revisions. |
| **Out-of-order JML events** | Old Mover arrives after Leaver, creating wrong state. | Lifecycle revision/current-state checks. |
| **Stale identity links** | Person A's actions blamed on Person B. | Temporal mappings/owner verification. |
| **Schema field renamed** | Status unreadable or semantics shifted. | Contract tests/schema versioning. |
| **Clock skew** | Broken causal order and SLA latencies. | Clock health, uncertainty, event sequences. |
| **RS node missing logs** | Route bypassing PEP goes unseen. | Required path coverage and canary probes. |
| **Over-privileged reporter service** | Reports can read/write out-of-scope data. | Read-only least privilege, independent audit. |
| **Metric definition drift** | Same "verified" name changes formula across periods. | Versioned metric dictionary and change reviews. |
| **Report job times out post-publish** | Duplicate or half-published artifacts. | Atomic artifact release, idempotent runRefs, revisions. |

### When Verification Is Unavailable

Never declare dashboards "healthy" while **required sources are silent**. Report status accurately as **`DEGRADED_MONITORING/UNKNOWN`**, disclosing affected scope, estimated gaps, owners, and mitigations. For critical actions, IAM policies/PEPs must continue enforcing rather than failing open because monitoring is unstable.

## 35. Case Study: Leaver Completed in IGA Yet Finance API Still ALLOWs

### Context

**An** leaves the company at 17:00. HRIS, IdP, IGA, SCIM, and Finance API are all integrated. Ops generates the Leaver report at 18:00 and checks only **100% connectors ACK**.

### Timeline

| Time | Event/Evidence | Proper Interpretation |
|---|---|---|
| 17:00 | `HR_LEAVER_EFFECTIVE`. | Cutoff when rights must end. |
| 17:01 | `IGA_REVOKE_REQUESTED`. | Workflow starts. |
| 17:02 | `IDP_ACCOUNT_DISABLED`. | Blocks new sign-ins/issuances; does not prove old JWTs. |
| 17:03 | `SCIM_USER_DISABLED`, status 204. | Connector ACK; target processed per contract. |
| 17:04 | `ERP_ACCOUNT_READBACK` inactive. | Config updated; local PATs need separate check. |
| 17:05 | OAuth refresh grant revoked. | Blocks further refreshes per AS contract. |
| 17:06 | Finance API `AUTHZ_ALLOW` via old token for `reports.export`. | **Residual access**; contain and check export side effects. |
| 17:09 | API PEP current-state policy updated. | Early-blocking mechanism takes effect. |
| 17:10 | Safe negative probe at Finance API returns policy DENY. | Evidence for tested path, assuming positive control/API healthy. |
| 17:14 | Local SaaS PAT still ALLOWs `reports.download`. | Alternate unblocked path. |
| 17:17 | PAT revoked; SaaS negative probe DENYs. | Closes local path per evidence. |
| 17:18 | Required paths readback/probed cleanly, data complete. | Can mark VERIFIED if inventory is complete. |

### What Must the Report Highlight?

1. Workflow **ACK complete** at 17:03 is **not** verified deprovision time.
2. Finance API stayed ALLOW for **at least an interval post-effectiveAt**, and the 17:06 API event requires checking whether file exports/side effects occurred.
3. SaaS PATs are a separate permission source, unrevoked by OAuth or IdP logout.
4. SLA deadlines follow target/risk policy; under a hypothetical **10-minute SLA from 17:00**, the SaaS path verified at 17:17 is **late**, even though eventually safe.
5. If the reporting period closed at 17:15, display **PARTIAL at as-of** and release a revision once 17:17 evidence arrives.
6. If the 17:06 API log reached the collector at 18:20, the 18:00 report needs a **data freshness warning**, never using 0 to declare zero residual access.

### Root Cause and Follow-Up

Classify root causes: **stale JWT**, **missing PEP current-state**, **local PAT outside provisioning**, **insufficient inventory**, **monitoring latency**. Each finding carries a distinct owner: AS team, Finance API team, SaaS owner, and Data Platform. Reports must drive remediation rather than repeating charts.

## 36. Case Study: Mover and SoD Conflict Masked by Provisioning Metrics

### Context

Employee **Mai** transfers from Sales Operations to Finance Payment Approver. Initial dashboards measure **"new role provisioned in 2 minutes"** and mark PASS. However, the old Creator role remains permitted via local ACL/JWT before revocation finishes.

### Timeline

~~~text
09:00  HRIS Mover effectiveAt, revision 28.
09:01  IGA computes rights: revoke Creator, grant Approver.
09:02  IdP group Creator removed; Finance role approved.
09:03  SCIM returns ACK; new Approver role active.
09:04  Old access token still allows payment.create.
09:05  Current-state PEP policy starts denying Creator.
09:06  Safe negative probe confirms Creator DENY.
09:07  User completes WebAuthn step-up for Approver.
09:08  User attempts to approve payment created by same subject.
09:08  Transaction-level SoD correctly DENYs.
~~~

### Report Must Show Three Result Rows

| Control | Observation | Status |
|---|---|---|
| **New Approver provisioning** | Granted and tested within approved scope. | `VERIFIED_GRANTED` if exact rights/targets match. |
| **Old Creator revocation** | ALLOW after 09:00 until PEP was updated. | `VERIFIED_LATE` with residual interval. |
| **Transaction SoD** | Self-approval blocked by backend despite user step-up. | PASS for tested check. |

**Never collapse these three rows into one unexplained "Mover SUCCESS" metric.** If policy prohibits even minutes of overlap, the 09:04 observation remains a finding. Separate **role-based SoD** from **transaction history**, because changing roles does not erase the `createdBy` history of past payments.

## 37. Case Study: Batch/Service Account Loses Owner with Residual Secrets

### Context

A daily revenue-reporting batch job uses a **Kubernetes ServiceAccount** at runtime and **OAuth client credentials** to call the Finance API. The owning employee resigns; the system deletes their personal account without checking the workload registry.

### Initial Report Data

| Indicator | Observation | Risk |
|---|---|---|
| Human owner Leaver. | HRIS subject INACTIVE. | Who owns the job, secrets, and incidents? |
| Workload still runs at 02:00. | Job retains valid business purpose. | Must not auto-delete job without business-owner approval. |
| Client credential unrotated. | Former owner had vault read access. | Copied credentials may exist; risk assessment needed. |
| Broad issuer/subject trust. | Staging can assume production roles. | Cross-environment privilege path. |
| Finance API grants. | `finance.reports.read` and `finance.admin` exist. | Admin scope exceeds job needs. |
| Output bucket. | Reports downloadable outside allowed group. | Read-only source data can still leak at destination. |
| Token issuance. | Tokens requested off regular schedule. | Investigate caller/runner and provenance. |

### Recommended Report Actions

1. **Transfer owner** to an accountable team; verify contacts and on-call.
2. **Revoke former human owner's rights** in repos, vaults, CI/CD, and cloud management.
3. **Narrow service principal scope** to exact app actions/tenants/prefixes; review role inheritance.
4. **Tighten trust** by issuer, namespace, ServiceAccount, repository, branch, and environment.
5. **Evaluate rotating credentials** and invalidating old-key trust; inspect issued tokens.
6. **Check output data controls**: ACLs/encryption/retention aligned with classification.
7. **Verify effective access** via positive/negative probes: valid `reports.read` ALLOWs, admin/cross-tenant DENYs.
8. **Monitor expected runs, duplicates/retries, and off-schedule access**.
9. Update inventory/review deadlines/owners and evidence references.
10. Decommission the job only when business purpose ends; then revoke all runtime/target grants/trusts/PATs and verify DENY.

### Lesson

**Human Leaver and workload Leaver are two distinct lifecycle events.** Reports counting only human accounts miss service trusts and owner transitions, while automation immediately deleting service accounts disrupts legitimate business operations.


## 38. IAM Monitoring Reporting Test Matrix

Test suites should use **synthetic HRIS/IGA/IdP/SCIM/API events, simulated target responses, policy snapshots, and an independent test oracle**. Never touch real accounts/credentials to generate metrics or test unauthorized access.

| ID | Case | Expected Report Outcome |
|---|---|---|
| IM01 | 10 Joiners reach effectiveAt; 9 complete mandatory targets, 1 missing. | Readiness 9/10; 1 PARTIAL, exact unit. |
| IM02 | Joiner pre-provisioned before start date per policy. | Not flagged as violation merely for existing early. |
| IM03 | Joiner accesses sensitive app data before effectiveAt against policy. | `EARLY_ACCESS` finding. |
| IM04 | Joiner granted extra unapproved global admin. | Excess grant finding even if onboarding is complete. |
| IM05 | One person holds 3 target accounts. | Count identities, accounts, and required paths separately. |
| IM06 | Two users share the same email across two eras. | Never merge; use stable IDs and epochs. |
| IM07 | OIDC pairwise subjects differ across clients. | Link only when IdP/IGA mapping is verified. |
| IM08 | SCIM target ID 17 in Tenant A and Tenant B. | No cross-tenant joins. |
| IM09 | HRIS Mover changes roles: 2 revoke, 1 KEEP, 1 grant. | Report exact delta; never flag KEEP as stale. |
| IM10 | Mover old group removed yet old API still ALLOWs. | Residual old-right, not verified revoked. |
| IM11 | Mover gets new Approver while Creator stays effective. | SoD overlap finding. |
| IM12 | Post-Mover, user self-approves a payment they created. | Transaction-level SoD finding, not just role checks. |
| IM13 | Mover approved new rights yet target unprovisioned. | `PENDING_GRANT`, not reported complete. |
| IM14 | HRIS Leaver 100/100 IGA workflows completed, 1 RS still ALLOWs. | Do not report all-target Leaver VERIFIED. |
| IM15 | SCIM PATCH 204 yet target role remains. | `ACK_ONLY/TARGET_DRIFT`, not VERIFIED. |
| IM16 | Target role removed yet old token still ALLOWs. | `RESIDUAL_ALLOW` per PEP. |
| IM17 | Refresh grant revoked yet unexpired JWT still ALLOWs. | Token lifecycle gap; separate new issuance from old access. |
| IM18 | SaaS PAT still active after IdP disable. | Residual app-local credential finding. |
| IM19 | API 503 on negative probe. | `UNVERIFIED_OUTAGE`, never count as DENY. |
| IM20 | HTTP 403 yet async export worker generated file. | FAIL no-side-effect; not VERIFIED. |
| IM21 | Token expired naturally when policy required early revoke proof. | Never accept expired-token-only outcomes as early revoke proof. |
| IM22 | One required target lacks telemetry. | Missing coverage remains in denominator. |
| IM23 | Required target inventory includes only apps emitting logs. | Data contract/test FAILS for incomplete denominator. |
| IM24 | One Leaver has 20 required paths: 19 verified, 1 missing. | Person all-target completion = false. |
| IM25 | 405/420 paths verified, 2 residual, 13 unverified. | Coverage 96.43%; residual/unverified reported separately. |
| IM26 | Denominator 0 because no valid required events. | Display N/A, never default to 100%. |
| IM27 | Cohort start inclusive, end exclusive. | Boundary event belongs to exactly one period. |
| IM28 | Leaver effective month-end, verified next month. | Stays in prior month's cohort; closure updates at sufficient as-of. |
| IM29 | Connector log ingested 30 minutes after occurredAt. | SLAs use effective/verified times; ingestion lag tracked separately. |
| IM30 | Producer clock skewed 5 minutes. | `CLOCK_UNCERTAIN`; never publish fake millisecond SLAs. |
| IM31 | Mover revision 41 arrives after Leaver revision 42. | Stale event does not regrant and preserves causal order. |
| IM32 | Duplicate delivery with same eventId. | Does not double-count business events. |
| IM33 | One revoke operation retried thrice. | One logical operation, 3 attempts, accurate error categories. |
| IM34 | Connector timed out yet target applied change. | Reconciliation confirms state rather than reporting FAILED from timeout alone. |
| IM35 | One target verified once, then regranted later. | Latest as-of does not report VERIFIED if now ALLOWing against policy. |
| IM36 | API DENY proved on one node while second node is stale. | Do not mark entire RS cluster covered. |
| IM37 | Staging token calls production API. | Record cross-env violation/reject per policy; never merge tenants. |
| IM38 | User holds `APP_ROLE` read, attempts PII export. | Separate authn success from authz DENY; report data risk. |
| IM39 | Review campaign 100 items, 90 decisions, 10 REVOKE unapplied. | Decision coverage separated from remediation closure. |
| IM40 | Requester self-approves admin violating policy. | SoD finding using stable principal identity. |
| IM41 | Reviewer selects KEEP for permission lacking approved business need. | Alert review/approval policy gap; never auto-legitimize. |
| IM42 | JIT role expired in PAM yet cloud role still ALLOWs. | Privileged residual access. |
| IM43 | Privileged role has 2 overlapping grants for 1 hour. | Effective-capability privilege-hours do not double-count. |
| IM44 | User holds properly scoped, unexpired approved exception. | Report separately as `EXCEPTION_APPROVED`, not `VERIFIED_DENY`. |
| IM45 | Expired exception continues suppressing alerts. | `EXPIRED_EXCEPTION` finding. |
| IM46 | MFA enrolled yet privileged login used weaker factor than policy. | Do not count as assurance-usage compliant. |
| IM47 | Fresh access token `issuedAt` yet stale `auth_time`. | Do not report user just stepped up. |
| IM48 | Risk-based step-up succeeded yet API DENYs on SoD. | Report proof success and final authz DENY separately. |
| IM49 | IdP login failed due to outage. | Do not default to credential compromise; classify outage. |
| IM50 | Active service principal lacks owner. | `OWNER_UNKNOWN`; track in non-human inventory. |
| IM51 | Human owner Leaver while job retains approved purpose. | Transfer ownership; do not auto-decommission job. |
| IM52 | Batch job deleted yet OAuth client grant stays active. | Decommission residual finding. |
| IM53 | Client secret rotated yet old key still works. | Incomplete credential rotation. |
| IM54 | Service token issued off approved schedule. | Anomaly candidate; inspect runner/issuer rather than assuming attacker immediately. |
| IM55 | CI/CD dev principal assumes production admin. | Privileged trust path risk. |
| IM56 | Service holds app-only token yet reports events as owning user. | Identity attribution FAILS; separate technical actor/owner. |
| IM57 | Missing required source heartbeat for 3 hours. | Report `DEGRADED/UNKNOWN`, never assume zero incidents. |
| IM58 | Sampling dropped audit traces while security events survived. | Use audit events for evidence; disclose trace limits. |
| IM59 | API PEP logged ALLOW yet DB transaction rolled back. | Do not record successful business action. |
| IM60 | Report generator re-runs on identical as-of/snapshot. | Reproducible metrics and idempotent release. |
| IM61 | Metric definition changed between periods. | Version/changelog; never plot unannotated trends. |
| IM62 | Preliminary report impacted by late event post-watermark. | New revision/correction audit; never edit quietly. |
| IM63 | Auditor scoped to Tenant VN tries exporting Tenant SG. | Tenant isolation DENY. |
| IM64 | Raw report storage holds access token despite redacted dashboard. | Security/privacy FAIL and credential exposure handling. |
| IM65 | Report shows all-green while 1 critical target is UNVERIFIED. | Surface critical gap clearly; never collapse into overall PASS. |
| IM66 | Dashboard chart mixes subjects/targets in one ratio. | Metric unit mismatch FAIL. |
| IM67 | Negative probe gets DENY due to API down; positive control also fails. | Probe UNVERIFIED; reject proof. |
| IM68 | Secret owner Leaver keeps vault read rights while service runs fine. | Human rights revoked separately, workload continuity reported. |
| IM69 | SoD policy editor can delete own audit logs. | Governance/tamper-resistance finding. |
| IM70 | Incident closed while one required path still ALLOWs. | Not VERIFIED deprovision; reopen/escalate. |

### Where Must the Test Oracle Come From?

- **HRIS lifecycle truth**: identities, employment epochs, effectiveAt.
- **Approved IAM policy**: required entitlements, role deltas, SoD rules, exceptions.
- **Required target inventory**: systems/access paths to inspect, even those without logs.
- **Synthetic PEP/transaction outcomes**: ALLOW/DENY, provenance-backed no-side-effect/commit evidence.
- **Test specification**: definitions of "verified," sample boundaries, and report as-of independent of implementation.
- **Data quality expectations**: source gaps prevent reports from faking SAFE status.

### End-to-End Testing of Reporting Products

~~~mermaid
flowchart LR
    FIX["Seed synthetic HRIS/IGA/IdP/SCIM/API events"] --> PIPE["Run normalize + temporal link"]
    PIPE --> SNAP["Build point-in-time snapshots"]
    SNAP --> CALC["Compute versioned metrics"]
    CALC --> COMP["Compare independent expected oracle"]
    COMP --> SEC["Check RBAC/privacy/export access"]
    SEC --> OUT["Verify report revision + evidence links"]
~~~

A proper regression suite tests **both positive and negative controls**, rather than merely checking that CSV reports have rows and plausible-looking KPIs.


## 39. Common Pitfalls When Building Monitoring Reports

| Mistake | Consequence | Fix |
|---|---|---|
| Reporting "Leaver done" from completed tickets. | Accounts/tokens/PATs still ALLOW while dashboards stay green. | Separate workflow completion, target readback, verified PEP DENY. |
| Counting IdP users only, skipping SaaS/local/DB. | Leavers or service accounts retain off-IdP rights. | Full human/non-human + required path inventory. |
| Using targets with logs as denominator. | Silent targets vanish from coverage rates. | Approved required-target catalog. |
| Treating SCIM HTTP 204 as successful revocation. | Local grants and old JWTs/sessions stay usable. | Target readback + actual effective-access probes. |
| Merging `AUTHN_FAILURE` with `AUTHZ_DENY`. | Cannot distinguish login errors from permission blocks. | Clear event taxonomy/reason codes. |
| Counting retried operations multiple times. | Inflates provisioning/revocation volumes. | Separate logical `operationId` and `attemptId`. |
| Using email as join key. | Rehires/aliases shift and misattribute people. | Authority + immutable subject + temporal mapping. |
| Using IP/geo to declare fraudulent access. | VPNs/NAT/roaming trigger false positives. | Trusted multi-signal and review. |
| Ordering timelines by ingestion timestamp. | Queue lag scrambles event order. | `effectiveAt`/`occurredAt`/`observedAt` and causation/revisions. |
| Omitting `dataAsOf`/timezone. | Metrics irreproducible and SLA boundaries wrong. | Versioned report snapshots. |
| Having "success count" only, no UNKNOWN. | Hides target outages/missing evidence. | Multiple statuses, dedicated UNVERIFIED. |
| Measuring verified latency on connector ACK. | Artificially short SLAs. | `effectiveAt` → PEP `verifiedAt`. |
| Averaging latency only over completed workflows. | Hides flows that never finish. | Report completion distributions, backlog age, censored cases. |
| Treating API 503 as authorization DENY. | Outages miscounted as blocked. | Positive controls + policy reason proofs. |
| Treating expired JWT as early revocation proof. | Unknown whether old token ALLOWed before `exp`. | Controlled valid-token/PEP checks per capability. |
| Treating API `AUTHZ_ALLOW` as business commit. | Reports money moved/exported despite transaction rollback. | Join transaction ledgers and side-effect events. |
| Merging service principal owner with actor. | Wrong attribution/SoD and incident response. | Separate technical actor, initiating human, owner. |
| Deleting Leaver's jobs despite valid workloads. | Business disruptions. | Transfer owners and revoke human controls. |
| Counting role assignments as effective capabilities. | Role inheritance/assumeRole/direct ACLs missed. | Effective permission reconciliation. |
| Unprotected cross-tenant aggregations. | Exposes other customers' identities/permissions. | RBAC/ABAC and tenant-isolated queries/exports. |
| Every KPI green when SIEM drops data. | False security assurance. | Pipeline-health/report completeness indicators. |
| Metric labels holding individual `subjectId`. | High cardinality and privacy risks. | Aggregate labels, protected references in audit store. |
| Logging raw tokens/credentials to join. | SIEM turns into a credential replay store. | Protected `tokenRef`/correlation, redaction at producer. |
| Editing published reports without revisions. | Auditors cannot reproduce figures. | Immutable/revisioned artifacts and correction logs. |
| Findings lacking owners/deadlines. | Reports merely describe without driving remediation. | Action registers, escalations, SLAs, verification closures. |

### How to Vet a KPI Before Presenting to Leadership

Check every question: **What is the unit? Who is in the denominator? Are any targets unlogged? Are numbers event-based or state-based? As-of time? Exceptions? Can evidence be drilled down? How do late events change numbers? Who is accountable?** If any core answer is unclear, show confidence limits instead of claiming an "exact" rate.

## 40. IAM Monitoring Reporting Implementation Checklist

1. **Business objective:** clearly state the decision/action each report supports.
2. **Owners and audiences:** IAM Ops, Security, App/Data Owners, HR, Auditors have distinct needs and access scopes.
3. **Human + non-human scope:** workforce, contractors, service accounts, devices/trusts per policy.
4. **Source inventory:** HRIS, IGA, IdP, SSO, OAuth, SCIM, SaaS, DB, API/PEP, PAM, CI/CD.
5. **Required target catalog:** includes targets lacking logs/probes, owners, and risk tiers.
6. **Stable identity mapping:** authority + subject/tenant/employment epoch, never join by email/IP.
7. **Time-valid mappings:** handle rehires, aliases, account renames, and target reuse.
8. **Event taxonomy:** REQUESTED/APPLIED/READBACK/VERIFIED/RESIDUAL/UNKNOWN separated.
9. **Schema versioning:** eventId, eventSource, principal, action/resource, policyVersion, status per contract.
10. **Business correlation:** lifecycleEventId, operationId, attemptId, causationId sufficient to join retries.
11. **Time semantics:** `effectiveAt`, `occurredAt`, `observedAt`, `appliedAt`, `verifiedAt` clear.
12. **As-of/cutoffs:** reportPeriod, timezone, late-data handling, provisional/final revisions.
13. **Metric definitions:** numerators, denominators, units, exclusions, exceptions, calculation versions.
14. **No silent unknowns:** missing evidence/coverage becomes UNVERIFIED.
15. **Joiner coverage:** pre-start access, required entitlements, excess privileges, verified readiness.
16. **Mover coverage:** revoke/keep/grant deltas, old tokens/sessions, SoD overlaps, new access.
17. **Leaver coverage:** IdP, SCIM, local apps, OAuth/PATs, privileged grants, PEP DENY.
18. **Authentication/SSO:** login success/fail, MFA strength, tokens/audiences, session states, provider health.
19. **Risk-based access:** step-up outcomes vs final authorization, trusted risk signals, hard-denies.
20. **RBAC/ABAC:** current policies, resources/tenants, direct ACLs, role inheritance, deny reasons.
21. **Access reviews:** campaign decisions, owners, overdue reviews, REVOKE execution, verified closures.
22. **Privileged access:** PAM/JIT TTLs, approvals/SoD, effective role expirations, break-glass usage.
23. **Service identities:** owners, workload trusts, client grants, key rotations, abnormal issuances, decommissioning.
24. **Connector observability:** attempts, 429/5xx, DLQs, readbacks, lag, target behaviors.
25. **API/PEP checks:** token validity, object-level authorization, zero unauthorized side effects.
26. **Residual access metrics:** actual ALLOWs post-effectiveAt, reason/target/action/owner.
27. **Target verification:** positive controls + valid negative probes, healthy targets, policy reasons.
28. **Risk-tiered SLAs:** business/risk-based deadlines, no fake universal number for all apps.
29. **Incident integration:** critical findings carry containment, owners, action deadlines, closure evidence.
30. **Data quality:** completeness, uniqueness, late events, clock drift, mapping confidence, freshness.
31. **Pipeline resilience:** collector health, audit delivery, buffered retries, incidents on blind monitoring.
32. **Reproducibility:** source snapshots, policy/catalog versions, metric code versions, report revisions.
33. **Privacy:** personal data minimization, protected refs, tenant boundaries, credential redaction.
34. **Security:** controlled exports, encryption, reader audits, SoD between report producers and evidence admins.
35. **Audience-tailored dashboards:** executive trends separate from analyst protected details.
36. **Unknown/no-data rendering:** distinguish N/A, zero, missing, and UNVERIFIED.
37. **Regression testing:** synthetic events, independent oracles, positive/negative and boundary tests.
38. **Performance:** query cost/size, indexing, cardinality, timely report generation.
39. **Governance:** approved report definitions, exception expiries, owner attestations, audit sign-offs.
40. **Action registers:** every finding carries severity, target, owner, remediation, verified status.
41. **Success criteria:** prove both legitimate ALLOWs and unauthorized DENYs at required systems.
42. **STEP 4 scope:** after writing Knowledge, specialized Content QA is a separate phase; do not treat WRITTEN files as production-validated.

### Minimum Acceptance Criteria

- Every KPI specifies **source, scope, numerator, denominator, time window, and version**.
- Leaver/Mover reports **never confuse SCIM ACK/IdP disable with PEP DENY**.
- Maintain a **required target inventory** to catch missing coverage.
- Enforce **temporal stable identity mappings**, avoiding false joins.
- Include **unknown/exception/outage states** and action owners.
- Report replays on identical as-of/snapshots produce explainable results with privacy-protected audits.
- Tests confirm **legitimate rights are ALLOWed** and **revoked rights are DENYed** per policy.


## 41. Self-Check Questions with Answers

**Question 1.** How do IAM monitoring reports differ from pure operational dashboards?

**Answer:** Reports connect **business decisions, metric definitions, scopes, and evidence**, rather than merely plotting charts. Dashboards can present reports yet never replace report metadata and auditability.

**Question 2.** Why can we not conclude "Leaver 100% safe" when 100/100 IGA workflows are completed?

**Answer:** Completed workflows may reflect connector/IdP states only. Tokens, local PATs, direct ACLs, or APIs/PEPs can still ALLOW. Inspect all **required paths** with target readback and **effective-access DENY** per policy.

**Question 3.** What is the right denominator to measure Leaver verification coverage?

**Answer:** **Total required access paths** in the approved cohort/target catalog (or total Leaver epochs if defined per person requiring all paths). Never use targets with logs as the denominator.

**Question 4.** When there are zero required paths in a cohort, what is verified coverage?

**Answer:** **N/A or not applicable** if the catalog confirms zero paths; never auto-report 100%. If the catalog/inventory is missing, status must be UNKNOWN.

**Question 5.** 405/420 required paths reached verified DENY. Can we tell how many of the 100 Leavers are fully safe?

**Answer:** **Not yet** without knowing which Leavers own the 15 unverified/residual paths and which mandatory paths remain. Path-level coverage ≠ person-level all-target completion.

**Question 6.** Why must `effectiveAt` and `verifiedAt` stay separate?

**Answer:** `effectiveAt` is when policy mandates rights stop, whereas `verifiedAt` is when PEP actually proved denial. The difference **`verifiedAt − effectiveAt`** measures revocation latency given valid evidence.

**Question 7.** SCIM returns HTTP 204 and target readback shows the role gone. Do APIs still need checking?

**Answer:** Yes when policy requires effective-access proof, because JWTs, app-local sessions/PATs, caches, or alternate API routes can still ALLOW.

**Question 8.** An API returns 503 during a negative probe; what should the report record?

**Answer:** **`UNVERIFIED_OUTAGE`**, never policy DENY. Require positive controls proving the target is healthy and valid probes to verify.

**Question 9.** Why avoid using email as the sole join key across HRIS, IdP, and SaaS?

**Answer:** Emails change/recycle, alias, and lack tenant scope. Use **stable authority-scoped IDs**, verified target mappings, and valid-time intervals—especially for rehires.

**Question 10.** A Mover retains the old Creator role via an old token while the new Approver role is granted. What must the report show?

**Answer:** Report **SoD overlap/residual old-right**, token/session state, old-action PEP DENY verification, and new approved grants. Never declare Mover complete merely because the new role provisioned.

**Question 11.** Why does a reviewer choosing REVOKE not equate to the permission being gone?

**Answer:** Review decisions are only desired governance state; connector execution, target readback, and effective PEP results are needed. Report `PENDING_REMEDIATION` for unverified items.

**Question 12.** A user holds 3 different accounts. Can reports set total identities equal to total accounts?

**Answer:** No. Person/workload principals, target accounts, and effective access paths are different units; state metric units clearly to avoid double counting.

**Question 13.** How do we detect orphaned service accounts?

**Answer:** Compare non-human identity/grant inventories against **approved business purposes, active owners, applications/jobs, trusts, reviews/expiries, and telemetry**. Absent usage logs alone do not prove non-use.

**Question 14.** A batch account's owner is a Leaver employee. Should the job be automatically deleted?

**Answer:** Not while the job serves a valid purpose. **Transfer ownership**, revoke human access, check vaults/CI-CD/credential rotation, and preserve service continuity. Workload decommissioning is a separate workflow when business purpose ends.

**Question 15.** Why does an app logging only `AUTHZ_ALLOW` fail to prove a payment committed?

**Answer:** Authorization decides permission; transactions can still time out or roll back. Join business ledger/commit events when reports must establish actual effects.

**Question 16.** How should reports handle late-arriving events?

**Answer:** Use `occurredAt`/`effectiveAt` accurately, preserve `observedAt`/ingestion lag, declare watermarks/`dataAsOf`, and issue **versioned report revisions/corrections** if late events alter figures rather than mutating signed reports silently.

**Question 17.** Why can P95 revocation latency of the verified subset be misleading?

**Answer:** Cases that never verified get dropped from the sample, causing **selection bias**. Report pending/unverified/overdue counts and ages alongside completion stats.

**Question 18.** A JIT role expired in the PAM UI yet the target still accepts `assumeRole`. Which report catches this?

**Answer:** **Privileged access/JIT expiry enforcement report**, joining activation expiry, target role readback, and negative probes at the target/PEP.

**Question 19.** Why does a low risk score not render a residual global-admin right harmless?

**Answer:** Sensitivity and blast radius must be assessed independently of volume and risk scores. One cross-tenant admin grant can be critical even when aggregate metrics look healthy.

**Question 20.** A user enrolled MFA yet used a weaker factor than policy mandates for payment approval. How should compliance reports count this?

**Answer:** Separate **enrollment coverage** from **actual assurance at action**; require `auth_time`, trusted factor/ACR contracts, and final PEP decisions.

**Question 21.** Why avoid logging raw access tokens to simplify correlation?

**Answer:** Raw bearer tokens are replayable credentials. Use protected token references/correlation, secret redaction, and RBAC; store needed issuer/client/audience/timestamp metadata.

**Question 22.** If a reporting job re-runs with the same source snapshot and calculation version, what should result?

**Answer:** **Reproducible/idempotent** outputs per data contracts, absent versioned corrections. Store `reportVersion`, `sourceSnapshotRef`, policy/catalog versions, and `asOf`.

**Question 23.** Does "No alerts this week" prove zero incidents?

**Answer:** Not when monitoring can suffer **log loss, sampling, blind spots, or detection gaps**. Maintain separate data-quality/coverage monitoring rather than equating unseen with non-existent.

**Question 24.** What is the ultimate objective of IAM monitoring reporting?

**Answer:** Turning identity and permission data into **accountable decisions**: valid access stays supported, expired access gets blocked within SLA, uncertainties remain visible, and every issue has an **owner, action, and verification proof**.

## 42. Foundational References and Implementation Cross-Checks

| Topic | Related Standards/Ecosystem | What to Verify on Live Systems |
|---|---|---|
| **IAM/account management controls** | NIST SP 800-53 Access Control, Audit and Accountability families, and applicable controls. | Owners, approvals, recertification, audit evidence, and exceptions. |
| **Security log management** | NIST SP 800-92; OWASP Logging Cheat Sheet. | Logging schemas, completeness, redaction, integrity, incident use. |
| **Identity authentication assurance** | NIST SP 800-63 series. | IdP/MFA/step-up, session age, account recovery, and risk. |
| **ABAC** | NIST SP 800-162 and policy engine specs. | Subject/resource/context attributes and PEP/PDP decisions. |
| **SCIM** | RFC 7643 and RFC 7644. | User/group provisioning, target account mappings, PATCH/bulk/readback. |
| **OAuth tokens** | RFC 6749/6750, token revocation RFC 7009, introspection RFC 7662, and applicable updates. | Access/refresh token lifecycles, issuer/audience, RS enforcement. |
| **OIDC/SSO** | OpenID Connect Core, SAML 2.0 profiles when using federation. | Sessions, subjects, authentication/authorization separation. |
| **Distributed event correlation** | W3C Trace Context, OpenTelemetry. | Trace/operation correlation, sampling, async retries, privacy. |
| **Incident and audit processes** | Internal SOC/IGA/HRIS procedures and per-app policies. | EffectiveAt/verifiedAt, severity, target owners, risk acceptance. |
| **Metrics and SLOs** | Organizational SRE/error-budget/reporting practices. | SLOs, time windows, censored cases, target availability, `dataAsOf`. |
| **Data privacy and retention** | Applicable laws and enterprise data policies. | Lawful purpose, field access, data classification, retention, exports. |

**Source documents do not replace platform verification:** Every IdP, SaaS app, SCIM connector, IAM/PAM vendor, and API has unique semantics. During implementation, verify **what supports readback, what supports effective-access probing, which timestamps are trustworthy, revocation propagation times, and which permission sets are mandatory**. Never assume all standards or vendors share an identical instantaneous "revoked" state.

---

**Takeaway:** **Strong IAM monitoring reporting does not measure success by how many grant/revoke commands were sent, but by proving identity states and effective permissions match policy.** Across **Joiner–Mover–Leaver**, connect **HRIS → IGA/approvals → IdP/SSO/OAuth → SCIM/target accounts → RBAC/ABAC/PEP → audit/evidence**; keep **subject authority, target, entitlement, cohort, effectiveAt, appliedAt, verifiedAt, dataAsOf, and denominators** crystal clear. Separate **ACK, readback, VERIFIED DENY, RESIDUAL ALLOW, and UNVERIFIED**, report non-human accounts, SoD, tokens/sessions, and monitoring gaps explicitly. A report proves its worth when **valid users keep working, residual rights get spotted and blocked, exceptions stay governed, missing data is never hidden, and every finding carries an owner and remediation proof**.
