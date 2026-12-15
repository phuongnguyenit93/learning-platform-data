# Authorization log in Identity Logging and IAM Identity Lifecycle Management

An **authorization log** is a structured record of **a decision to permit or deny a subject performing an action on a resource within a specific context**, along with the information needed to explain, trace, and verify the enforcement of that decision. An authorization log helps answer: **who or which workload requested to do what, on which resource, under which policy, what the decision was, and whether the action was actually executed?**

For example, user Lan belonged to the `Finance-Approvers` group before transferring to Analytics. After a **Mover** event, an `approveInvoice` request must be denied. If there is only a "Lan logged in successfully" log, auditors do not know whether ERP blocked the approval action. An **authorization log at the API** can show `DENY`, reason `ROLE_NOT_GRANTED`, the target resource, timestamp, and the policy version used. Conversely, an unexpected `PERMIT` after a Mover event is a signal of residual access that needs investigation.

In the **Identity and Access Management (IAM)** module following **Joiner–Mover–Leaver (JML)**, the authorization log links identity verification, account creation, entitlement provisioning, role changes, access revocation, and auditing. It must coordinate **IdP, SSO, SCIM, RBAC/ABAC, service accounts, session/token management, access reviews, and reconciliation**. Authorization logging does not replace enforcement: **logs record decisions; the Policy Enforcement Point (PEP) must actually block unauthorized actions**.

## 1. How does an authorization log differ from an authentication log?

| Log type | Primary question | Example events |
| --- | --- | --- |
| **Authentication log** | Did the subject prove their identity? | `LOGIN_SUCCESS`, `MFA_FAILED` |
| **Authorization log** | Is the subject allowed to perform the action on the resource? | `PERMIT invoice.read`, `DENY invoice.approve` |
| **Provisioning log** | Was the entitlement/account granted or revoked? | `SCIM_PATCH_GROUP_SUCCESS` |
| **Access request/approval log** | Who requested and approved the access? | `APPROVAL_GRANTED` |
| **Session log** | Was a session created, used, refreshed, or terminated? | `SESSION_REVOKED` |
| **Business audit log** | Did the business operation occur and what was its impact? | `PAYMENT_APPROVED` |
| **Reconciliation log** | How do desired rights differ from actual rights? | `EXCESS_ENTITLEMENT_FOUND` |

An **authentication success** only means the identity passed the authentication step; permissions across APIs cannot be inferred from it. Similarly, an **authorization Permit** does not necessarily prove the transaction committed: the system may reject it due to validation, changed data, or a backend error.

**Authorization logs and business audit logs must be linked via a correlation ID** when it is necessary to prove both the authorization decision and the actual outcome.

## 2. Where do authorization logs appear?

An architecture can record logs at:

- **PEP**: API gateway, middleware, backend service, or access control layer close to the resource.
- **PDP (Policy Decision Point)**: component that evaluates policy and returns Permit/Deny/Indeterminate/NotApplicable depending on the model.
- **Resource server**: where access tokens, scopes, tenant, ownership, and business conditions are checked.
- **IAM/IGA**: entitlement grant/revocation events related to authorization.
- **Cloud IAM**: policy decisions or API access events supported by the provider.
- **Database**: query execution privileges or sensitive data actions.
- **Application audit layer**: business completion, state changes, and object trails.

Some policy engines only return a decision, while logs are emitted from the enforcement layer. It is important to identify the **source of truth for whether the action was blocked or processed** rather than treating every line in the PDP log as the final execution result.

```mermaid
flowchart TD
    C["Client: user/workload"] --> GW["API / PEP"]
    GW --> PDP["PDP: policy + context"]
    PDP -->|"PERMIT / DENY"| GW
    GW -->|PERMIT| R["Resource / business handler"]
    GW -->|DENY| X["Response denied"]
    PDP --> DL["Decision log"]
    GW --> EL["Enforcement log"]
    R --> BL["Business audit log"]
    EL --> SIEM["Log pipeline / SIEM"]
    DL --> SIEM
    BL --> SIEM
    J["JML / IAM / SCIM events"] --> SIEM
```

**PDP decides, PEP enforces.** If an endpoint bypasses the PEP or fails to call the PDP when required, decision logs may be missing even though the action still occurred.

## 3. Minimum fields of an authorization record

A log structure uses stable IDs, bounded resource identifiers, and clear policy metadata:

| Field | Role | Illustrative example |
| --- | --- | --- |
| `eventId` | Unique key to prevent confusing events | `evt-authz-00042` |
| `eventTime` | Decision timestamp in UTC | `2026-11-23T03:30:00Z` |
| `decision` | Authorization outcome | `DENY` |
| `subjectId` | Stable identity | `identity-128` |
| `accountId` | Technical account at the application | `erp-user-87` |
| `subjectType` | Human, partner, service, workload | `human` |
| `clientId` | Calling or authorized application | `erp-web-client` |
| `action` | Requested action | `invoice.approve` |
| `resourceType` | Resource type | `invoice` |
| `resourceId` | Controlled resource key or reference | `inv-1042` |
| `tenantId` | Tenant boundary | `tenant-a` |
| `policyId`, `policyVersion` | Rule used to decide | `authz-finance/17` |
| `reasonCode` | Coded reason | `ROLE_REVOKED` |
| `requestId`, `traceId` | Links logs across services | `req-.../trace-...` |
| `enforcementPoint` | Where the block/allow occurred | `erp-api` |
| `authContext` | Authentication level, applicable session type | `mfa-satisfied` |
| `lifecycleContext` | Relevant JML state | `mover-effective` |
| `outcome` | Enforcement result if available | `BLOCKED` |

These fields are an **illustrative schema**, not a mandatory standard. `resourceId`, IP addresses, and subject IDs can still be sensitive data; collection and access must be restricted according to policy.

**Do not log access tokens, refresh tokens, ID tokens, session cookies, API keys, private keys, or passwords in authorization logs.**

## 4. Sample log: decision and enforcement

```json
{
  "eventId": "evt-authz-00042",
  "eventTime": "2026-11-23T03:30:00Z",
  "requestId": "req-billing-1042",
  "traceId": "trace-demo-17",
  "subject": {
    "id": "identity-128",
    "type": "human",
    "accountId": "erp-user-87"
  },
  "clientId": "erp-web-client",
  "resource": {
    "type": "invoice",
    "id": "inv-1042",
    "tenantId": "tenant-a"
  },
  "action": "invoice.approve",
  "decision": "DENY",
  "reasonCode": "ROLE_REVOKED",
  "policy": {
    "id": "authz-finance",
    "version": "17"
  },
  "enforcementPoint": "erp-api",
  "outcome": "BLOCKED",
  "lifecycleContext": "MOVER"
}
```

The data above is **completely synthetic**; it is not information about a real user. The log describes `DENY` at the API and `BLOCKED` at the PEP. If there is only `decision=DENY` from the PDP without knowing how the PEP enforced it, the audit should mark **enforcement unverified** rather than assuming the request was blocked.

## 5. Decision, reason, and business outcome

Three layers must be distinguished:

1. **Decision**: the policy returns Permit/Deny or another decision status.
2. **Enforcement outcome**: whether the PEP properly blocked/allowed/forwarded the request.
3. **Business outcome**: whether the resource operation completed, committed, or failed.

| Scenario | Decision | Enforcement | Business outcome |
| --- | --- | --- | --- |
| User lacks read role | DENY | BLOCKED | No data read |
| User has role, read succeeds | PERMIT | FORWARDED | Read succeeded |
| Has role but invoice is already closed | PERMIT per IAM, rejected by business rule | FORWARDED | Validation failed |
| PDP unresponsive | ERROR/INDETERMINATE | Fail closed per policy | Not processed |
| PDP DENY but endpoint bypasses PEP | DENY | Bypass/violation | Data may have changed |

Not every value listed above is required in every PDP. Choose an appropriate taxonomy and **distinguish policy decisions from HTTP status codes**. HTTP 403 may be a consequence of authorization Deny, whereas 401 is usually related to missing or insufficient authentication proof; response behavior depends on the architecture and reasons should not be reverse-inferred solely from status codes.

## 6. Structured reason codes and information disclosure risk

A consistent `reasonCode` list helps detect trends:

| Example code | Meaning |
| --- | --- |
| `SUBJECT_INACTIVE` | Identity is disabled or invalid |
| `ROLE_NOT_GRANTED` | Missing required role/permission |
| `ROLE_REVOKED` | Entitlement was revoked per event |
| `TENANT_SCOPE_MISMATCH` | Subject and resource belong to different tenants |
| `RESOURCE_OWNER_MISMATCH` | Resource ownership does not match |
| `SOD_CONFLICT` | Separation of Duties violation |
| `STEP_UP_REQUIRED` | Stronger authentication level required |
| `POLICY_CONTEXT_MISSING` | Missing trusted attributes for evaluation |
| `TOKEN_INVALID` | Token has invalid issuer/audience/expiry/signature, per classification |
| `SESSION_REVOKED` | Session/token was revoked |
| `POLICY_EVALUATION_ERROR` | PDP could not render a valid decision |

**Do not send full internal reason codes to the client** if doing so exposes permission structures, account states, or resources. User-facing responses can be generic messages, while internal logs contain detailed reason codes with restricted access.

## 7. Identity correlation and the multiple-account problem

One person may have a regular account, a privileged account, and a local SaaS account. A service may have multiple service principals or credentials. When analyzing, distinguish:

- **Identity ID**: stable subject in IAM/IGA.
- **Account ID**: account in a specific application/IdP/tenant.
- **Client/workload ID**: application or process initiating the request.
- **Credential/token reference**: masked identifier, if correlation is needed.
- **Actor vs beneficiary**: the one performing the operation and the one granted/receiving the benefit.
- **Delegation/impersonation**: acting on behalf of whom, and under what authorization basis.

Do not link logs solely by email, username, or `displayName` because they can be renamed, duplicated, or reused. For `on-behalf-of` actions, there must be sufficient trail to distinguish **end-user, service caller, and delegated authority**; do not treat every machine-to-machine request as directly operated by the service owner.

## 8. Authorization logs in Joiner

**Joiner** progresses from identity proofing, account creation, and initial provisioning to using permissions. Observe:

1. Account before effective date: requests are properly denied.
2. Identity has not completed proofing or MFA/step-up: sensitive actions are not permitted.
3. Birthright access granted: Permit within the right tenant and scope.
4. Unapproved permissions: Deny before and after direct API access attempts.
5. Policies bound to `department`, `employmentType`, or `project` attributes must use trusted sources.
6. An account linked to the wrong identity must be detected during correlation.

To verify provisioning, do not look only at `SCIM_CREATE_SUCCESS`; it is necessary to prove **actual authorization at the target matches the desired state**, for example, data read requests are Permitted while administrative requests are Denied.

## 9. Authorization logs in Mover

**Mover** carries the risk of accumulating old roles because workflows only grant new permissions while forgetting to remove prior ones.

Example:

```text
T0 User Lan has Finance role -> invoice.approve PERMIT
T1 HR updates Lan to Analytics
T2 IAM/SCIM removes Finance entitlement
T3 Lan uses old session/token to call invoice.approve
T4 ERP API must DENY within the defined SLA
```

Records should link **Mover event ID, role revoke request, connector status, API decision, policy version, and timestamp of first Deny**. If `PERMIT invoice.approve` continues after the time the old permission should have expired, investigate stale session claims, directly assigned roles, caches, or delayed grant events.

**Do not conclude a Mover has clean permissions just because the IdP group removal log succeeded.** Permissions must be verified where business actions are enforced.

## 10. Authorization logs in Leaver

Upon a **Leaver** relationship change, new logins, existing sessions, tokens, and application access paths must be blocked per policy **without waiting for periodic recertification**.

| Verification path | Logs to correlate |
| --- | --- |
| New login at IdP | Authentication denied / account disabled |
| Token refresh | Refresh grant denied or revoked |
| RP/local session | Session invalidation or local authorization Deny |
| Non-expired access token | Resource server Deny per time-to-deny SLA |
| Local application role | Deprovision/reconciliation + API Deny |
| Secondary privileged account | Account/identity correlation and Deny |
| Partner API key | Key revoke and API Deny |
| Device/mobile/offline | Deny upon sync/reconnection |
| Workload managed by leaver | Revoke human custody without breaking the workload |

An account disabled at the IdP may still have an active RP session or valid self-contained token. **SCIM `active=false` does not prove authorization is blocked at every API.** Authorization logs must contribute evidence of **negative authorization tests at the target system**.

## 11. RBAC, ABAC, PBAC, and SoD in logs

### RBAC

When policies are role-based, it is necessary to know the **effective role** and grant source; for example, whether the role comes from a direct grant or a nested group. Do not copy the entire sensitive group list into every log line; instead log **policy reference, evaluated role, and source by ID**.

### ABAC/PBAC

Policies may evaluate user, workload, resource, and environment attributes: `tenantId`, `classification`, `projectId`, JML state, timestamp, or trust level.

Log **the decision factors needed**, policy version, and attribute source, while avoiding copying personal data or unrelated resource contents.

### Separation of Duties

For `approvePayment`, a user with the approver role may still be denied if they created the transaction themselves. Logs should link:

- Executing subject/identity.
- Resource/transaction ID.
- Policy `no-self-approval`.
- Decision `DENY` and reason `SOD_CONFLICT`.
- Correlation to the business audit of the creator.
- Enforcement outcome at the API.

**Hiding the approve button in the UI does not replace blocking at the backend**; authorization logs from the API help prove the policy is enforced.

## 12. Tokens, sessions, and authorization logs

Authorization logs should not contain raw bearer token values, but may need references to correlate events:

| Information | Store? | Explanation |
| --- | --- | --- |
| Raw token / session cookie | **No** | Credentials can be replayed |
| `jti` or protected token reference | Conditional | Evaluate correlation capability and metadata leakage |
| Issuer/audience | Usually useful | Distinguishes tokens used on the wrong API |
| Client ID / subject ID | Usually required | Traces the actor |
| Expiry/issued-at metadata | Conditional | Analyzes stale tokens and residual lifetime |
| Full access token claims | **Not by default** | May contain PII and sensitive information |
| Revocation/session generation | Conditional | Determines whether the session was already revoked |
| API result | Needed within protected scope | Proves actual Permit/Deny |

**An OIDC ID token is not an access token for calling APIs.** If an API log shows "accepted ID token," treat it as a token validation misconfiguration rather than normal behavior.

## 13. Authorization logs for service and machine identities

Non-human accounts may use OAuth client credentials, workload federation, managed identities, certificates, or API keys. Logs must explain **which workload holds the permission**, rather than attributing every action to an employee who once created the account.

Useful fields:
- `principalId` or service identity ID.
- `workloadId`, `environment`, `tenantId`.
- `clientId`, issuer, or trust reference.
- `ownerTeamId` per inventory, without necessarily copying it into every event.
- Resource/action, role/scope, and Permit/Deny result.
- Reference to credential metadata, without logging secrets.
- Policy version, trace ID, and timestamp.

For example, a pipeline has retired, yet the OAuth client still calls `deploy.production`. A Permit log after the retirement timestamp signals **privilege residue**. The IAM team must check issued tokens, trust bindings, cloud roles, and IaC/GitOps sources that might re-provision them.

For partner integrations, logs should include **partner ID, tenant, contract, or entitlement scope** in an appropriate reference form to detect access after contract expiration.

## 14. End-to-end correlation across systems

A journey can consist of:

```mermaid
flowchart LR
    H["HRIS: Mover/Leaver"] --> I["IAM: revoke decision"]
    I --> C["SCIM / connector"]
    I --> A["IdP / token issuer"]
    C --> R["ERP resource server"]
    A --> R
    R --> L["Authorization log"]
    I --> S["SIEM / Audit correlation"]
    C --> S
    A --> S
    L --> S
    S --> D["Time-to-deny, discrepancy, evidence"]
```

Correlation IDs should be designed purposefully:

- **Lifecycle event ID**: Joiner/Mover/Leaver from an authoritative source.
- **Change/request ID**: access request and approval decision.
- **Provisioning operation ID**: SCIM/connector execution command.
- **Trace/request ID**: application request.
- **Authorization decision ID**: PDP/PEP result.
- **Business transaction ID**: action on the resource.
- **Incident ID**: anomaly or incident investigation.

Not all IDs are propagated directly across every system. Correlation can be built using **identity/resource ID + time window + trace metadata**, but must record the **confidence level**; do not arbitrarily conclude two events belong to the same person just because of a matching username.

## 15. Time-to-deny after revocation

**Time-to-deny** measures the interval from when a revocation decision takes effect until the API actually denies the revoked action.

```text
T0: Leaver/Role Revoke decision takes effect
T1: IAM updates desired state
T2: Connector/IdP completes change
T3: Resource server receives new state
T4: Protected request with old session/token -> DENY

time_to_deny = T4 - T0
```

To compute this, there must be a **PERMIT/DENY event or negative test at the enforcement point**. If there are no requests at all after T0, **T4 cannot be inferred** merely from the absence of logs. In that case, a synthetic/controlled negative authorization test must be executed or other verification evidence declared.

With self-contained JWTs, role caches, or introspection, the time from T0 to Deny may depend on TTL, invalidation, and multi-region synchronization. Do not report "instant revocation" if the actual architecture has an exposure window.

## 16. Defining log coverage and events to record

It is not necessary to log every read request at maximum detail, as that can be massive and contain sensitive data. Design coverage based on risk:

| Action type | Design recommendation |
| --- | --- |
| Grant, modify, revoke access | Log full administrative events and outcomes |
| Admin/break-glass | High-detail logging, anomaly alerting |
| Sensitive data access | Log decisions and necessary metadata |
| Self-approval/SoD | Log Deny and transaction correlation |
| Cross-tenant request | Log Deny, appropriately masked tenant scope |
| Revoked token/session | Log subsequent usage if detected |
| Low-risk public API | Sampling/aggregation per policy, without dropping audit requirements |
| High-traffic read endpoint | Tune sampling and retention per resource classification |

**Do not use sampling as an excuse to completely drop logs of privileged actions or audit-mandatory events.** Some infrastructures only log failed access, while others log both Permit and Deny: coverage limits must be known before analyzing.

## 17. Security and privacy of authorization logs

Authorization logs serve both as security evidence and can expose:

- Identities, tenants, and resource locations.
- Sensitive roles/groups and system structure.
- Authorization policies and denial reasons.
- Relationships between users, partners, and data.
- Activity times, source addresses, and device indicators.

Principles:

1. **Data minimization**: collect only fields needed for audit, detection, and investigation.
2. **Pseudonymization/reference IDs** when permitted by purpose.
3. **RBAC/ABAC for log viewers**, especially for privileged records and personal data.
4. **Encryption in transit and at rest** per architecture.
5. **Integrity protection**: append-only logs or protection against unauthorized modification/deletion where appropriate.
6. **Separate operational permissions from log deletion permissions** per SoD.
7. **Policy-driven retention**: do not retain indefinitely and do not delete evidence needed for active investigations.
8. **Audit access to logs**: who queries, exports, or modifies log configurations.
9. **Do not log secrets**, even when requests fail.
10. **Limit client responses** to avoid exposing overly detailed internal reasons.

Design redaction mechanisms **before data enters the log pipeline** whenever possible. Removing secrets after they have been replicated to multiple sinks is difficult to guarantee thoroughly.

## 18. Ensuring log pipeline reliability

A critical Deny decision missing from the centralized system may be a pipeline failure rather than a policy not running.

| Issue | Consequence | Control |
| --- | --- | --- |
| Logs dropped under load | Loss of evidence | Buffering, retries, monitoring, and capacity |
| Duplicate events | Inaccurate Deny counts | Event ID, deduplication |
| Out-of-order events | Misread JML sequence | Event time and ingestion time |
| Clock skew | Inaccurate time-to-deny | Clock synchronization, record timezone/UTC |
| Pipeline disconnected | Delayed alerts | Health alerts, backlog monitoring |
| Tampered logs | Loss of audit trust | Integrity, independent permissions, secure storage |
| Incompatible schema change | SIEM parser drops events | Schema versioning and contract tests |
| Role logging disabled | Only authentication logs remain | Coverage tests and telemetry inventory |
| Data contains PII/secrets | Information leakage | Redaction and access control |

Record both **event timestamp** and **ingestion timestamp** when measuring latency. Do not use log ingestion time in place of the time the API made the decision when analyzing event sequences.

## 19. Alerting and anomaly detection

Authorization logs help generate contextual alerts:

- **PERMIT after Leaver**: account whose relationship has ended still executes sensitive actions.
- **PERMIT of old role after Mover**: residual role at the API or in JWT/session cache.
- **Burst of DENYs due to `TENANT_SCOPE_MISMATCH`**: could be a client bug or cross-tenant probing.
- **DENY due to `SOD_CONFLICT`**: self-approval attempt or misconfigured workflow.
- **Retired service principal still gets PERMIT**: machine-to-machine rights still active.
- **Break-glass without linked incident**: out-of-process privilege activation.
- **Spike in `POLICY_EVALUATION_ERROR`**: PDP failure or missing attributes.
- **PERMIT for privilege escalation** after a role change.
- **Missing authorization logs** from a critical application despite ongoing traffic.
- **Revoked token continues to be accepted by API** beyond the defined window.

A sequence of multiple Denies **does not by itself prove an attack**: it could be an integration bug, permission cache, or retries. Alerts need severity, context, an owner, and a triage process; avoid generating an unmanageable volume of alerts.

## 20. Illustrative analytical queries

Assume the centralized logging system provides an `authorization_events` table and a JML state table `lifecycle_events`. Illustrative query:

```sql
-- Illustrative SQL; syntax/data types vary by warehouse.
SELECT
    a.subject_id,
    a.resource_type,
    a.action,
    a.event_time,
    a.policy_version
FROM authorization_events AS a
JOIN lifecycle_events AS l
  ON a.subject_id = l.identity_id
WHERE l.event_type = 'LEAVER'
  AND a.decision = 'PERMIT'
  AND a.event_time >= l.effective_at;
```

This query **is only an investigative signal**, not necessarily a violation: it is necessary to distinguish multiple Leaver events, rehired accounts, effective timestamps, and the permission scope of each action. Before concluding, check identity correlation, enforcement outcome, and business outcome.

Another example: Deny distribution by reason code.

```sql
SELECT reason_code, COUNT(*) AS total_denied
FROM authorization_events
WHERE decision = 'DENY'
GROUP BY reason_code
ORDER BY total_denied DESC;
```

An increase in Deny counts could indicate controls working well or legitimate users being wrongly blocked. **Do not evaluate security quality solely by Deny counts.**

## 21. Authorization log test cases

| Scenario | Outcome to verify |
| --- | --- |
| Anonymous call to protected API | Request is denied and appropriately logged |
| User with right role, right tenant | Permit recorded with accurate resource/action |
| User in wrong tenant | Deny, reason scope mismatch |
| User lacking role | Deny, cannot bypass PEP |
| SoD self-approval of transaction | Deny with transaction correlation |
| Mover role removed but old token not expired | API Denies within SLA; logs reflect it |
| Leaver with old RP session | Action not executed; evidence exists |
| Token with wrong audience | RS rejects, no token leaked in logs |
| Retired service account | Does not continue getting Permit against policy |
| PDP outage | Enforcement per failure policy, error logged |
| Log collector outage | Health monitoring active and backlog handled |
| Duplicate event | Deduplicated by event ID without losing events |
| Trace across gateway and service | Correlation ID across layers |
| Log viewer permissions | Only authorized users view sensitive details |
| Policy version change | Logs reflect the exact policy applied |
| API bypassing gateway | Direct backend test detects vulnerability |

Do not test on real business data or real user tokens when **test identities and test resources** can be used. Test evidence must mask session IDs and secrets.

## 22. Pseudocode for testing Deny and log records

```text
test "Mover authorization deny is logged":
    identity = create_test_identity(role="invoice-approver")
    token = issue_test_access_token(identity)
    resource = create_test_invoice(tenant=identity.tenant)

    assert api.approve(resource, token) == PERMIT

    event = iam.apply_mover(identity, new_role="analytics-reader")
    wait_until_policy_propagates(timeout=policy.sla)

    response = api.approve(create_test_invoice(identity.tenant), token)
    assert response == DENY

    logs = search_audit_events(
        identity_id=identity.id,
        event_type="AUTHORIZATION_DECISION",
        action="invoice.approve",
        after=event.effective_at
    )
    assert logs.contains(decision="DENY", outcome="BLOCKED")
    assert logs.do_not_contain_raw_access_token()
```

This is **pseudocode**. In implementation, distinguish the token from the API result; testing the first `PERMIT` may create a business change, so dedicated test resources and controlled cleanup are needed.

**Log presence alone is insufficient to prove Deny is effective** if the PEP still proceeds with processing. Tests must verify the action is blocked and logs reconcile with the actual result.

## 23. Operational and audit metrics

| Metric | Governance value |
| --- | --- |
| **Authorization log coverage** | Percentage of in-scope APIs/resources with decision logs |
| **PEP enforcement verification rate** | Percentage of Denies verified as actually blocked |
| **Permit-after-Leaver incidents** | Count of permissions still usable after Leaver |
| **Mover residual access** | Old permissions still Permitted after role change |
| **Time to deny** | Latency from effective revocation to API Deny |
| **SoD denial trend** | Detection of policy-violating self-approvals |
| **Cross-tenant deny rate** | Trend of requests crossing tenant boundaries |
| **Policy evaluation error rate** | Policy engine error rate |
| **Orphan workload Permit** | Ownerless machine accounts still operating |
| **Log pipeline loss/delay** | Loss and latency of evidence |
| **Schema validation failures** | Malformed events |
| **Privileged event coverage** | Coverage of privileged actions |
| **Correlation completeness** | Percentage of events linked to JML/change/incident |
| **Audit retention compliance** | Retention per policy and log protection |

A dashboard showing **100% SCIM deprovision completed** does not mean **100% of APIs are Denying**. Authorization logs and negative authorization testing verify the final enforcement layer.

## 24. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Merging authentication and authorization logs | Cannot explain Permit/Deny on resources | Separate event categories |
| Logging only HTTP 403 without action/resource | Hard to investigate reasons | Decision/context schema |
| Logging only PDP decision | Unknown if PEP actually blocked | Enforcement outcome |
| Missing policy version | Cannot reconstruct historical decisions | Policy ID/version |
| Using email for identity correlation | Mixes accounts after rename/reuse | Stable subject/account ID |
| Logging JWTs or cookies | Leaks replayable credentials | Redact/token reference |
| Logging all resource data | PII leakage, high cost | Data minimization |
| Collecting only IdP logs | Misses SaaS roles and sessions | Instrument at resource server |
| Missing service/client ID | Cannot identify active workloads | NHA inventory correlation |
| Ignoring stale caches/tokens | Residual Mover/Leaver permissions | Time-to-deny testing |
| Missing log pipeline health | Silent event loss | Ingestion monitoring |
| Not separating event time / ingestion time | Incorrect incident timeline | Time normalization |
| Not logging SoD resource context | Cannot prove self-approval was blocked | Business transaction ID |
| Using Deny count as the sole KPI | Misjudges security posture | Coverage + outcome + remediation |

## 25. Authorization log design checklist

- [ ] Clearly identify protected APIs/actions/resources requiring logging.
- [ ] Distinguish authentication, authorization, provisioning, and business audit.
- [ ] Record subject ID, account ID, and client/workload ID by context.
- [ ] Include tenant, action, resource reference, and policy version.
- [ ] Include decision, reason code, and enforcement outcome.
- [ ] Correlate JML events, approvals, sessions, and business actions when needed.
- [ ] Never log plaintext tokens, cookies, passwords, secrets, or private keys.
- [ ] Limit PII, resource data, and sensitive information in logs.
- [ ] Enforce access control, integrity protection, encryption, and retention.
- [ ] Control for dropped events, duplicates, clock skew, and schema versions.
- [ ] Monitor log pipeline health and detect coverage gaps.
- [ ] Log privileged, break-glass, SoD, and cross-tenant actions by risk.
- [ ] Test API Denies directly instead of trusting the UI alone.
- [ ] Include Mover/Leaver tests using old tokens or sessions.
- [ ] Measure time-to-deny and feed results into reconciliation.
- [ ] Assign owners and SLAs for anomalous Permit findings.
- [ ] Ensure reports distinguish log decisions from actual business outcomes.

## 26. Self-check questions

**Scenario A:** IdP logs Login Success, yet the user lacks permission to approve invoices. Which log should you check? **The authorization log at the ERP/API**, rather than inferring permissions from successful authentication.

**Scenario B:** PDP logs Deny, yet the API still performs the action because the endpoint bypasses middleware. Is the system protected? **No.** Enforcement at the PEP and actual business testing are required.

**Scenario C:** A Leaver user no longer performs new logins, yet an old ERP cookie still calls the API. Is relying on SCIM status sufficient? **No.** Session/token state and authorization at the resource server must be checked.

**Scenario D:** Logs contain the full bearer access token for "easy debugging." Should you do this? **No.** It is a sensitive credential requiring redaction and safe referencing.

**Scenario E:** No Permit events are found after revocation. Can you conclude the API Denied all requests? **No.** There may have been no requests or logs were lost; coverage and negative tests must be checked.

**Scenario F:** A retired service account has a Permit log for production deployment. What should be checked? **Principal, role, credential, trust, old tokens, and whether IaC/connectors re-provisioned it**, while confirming actual enforcement.

**Scenario G:** Multiple Denies due to tenant mismatch appear. Is it definitely an attack? **No.** Investigate integration bugs, users, and context before concluding.

## Key Takeaways

An **authorization log** is evidence of **decisions and enforcement of authorization for each action on a resource**, not merely a login log or account provisioning log. A good design must record **identity/account/workload ID, action, resource, tenant, policy version, Permit/Deny, reason, enforcement outcome, and correlation**, while protecting **secrets, privacy, integrity, and availability of the log pipeline**. Combine **Joiner–Mover–Leaver, IdP/SSO, SCIM, RBAC/ABAC, SoD, service identity, session/token revocation, audit, and reconciliation** to detect **residual access** and prove **APIs actually deny access when permissions have been revoked**.
