# Verifying Leaver Completion: Proving Access Rights Have Been Revoked

In **Identity and Access Management (IAM)**, **Leaver** is the stage in which an individual ends an employment relationship, contract, or assignment involving access rights. **Leaver completion verification** is the step of inspecting with evidence that required actions have genuinely brought systems to the **desired access state**, at the exact timestamp and within the policy scope defined.

The most critical distinction is between **revocation requested** and **revocation succeeded**. A disable command in the **Identity Provider (IdP)**, a successful API response, or a ticket marked "Done" does not prove on its own that every application account, group, direct permission, SSO session, token, or remaining access path has lost validity.

This lesson belongs to the **Leaver lifecycle** chapter in the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. It connects the entire **Joiner–Mover–Leaver (JML)** process: Joiner requires accurate identification, account creation, and provisioning; Mover updates access per role changes; Leaver revokes and **reconciles** access across each target system. **IdP, SSO, SCIM, RBAC/ABAC, service accounts, session management, and auditing** all supply data to reach an accurate conclusion and curb **residual access**.

## 1. Learning Objectives

After this lesson, you can:

1. Explain **when a Leaver workflow qualifies for closure** and which intermediate states must not be treated as complete.
2. Identify the **list of accounts, applications, groups, roles, privileges, sessions, tokens, and physical access paths** requiring verification.
3. Distinguish **command-execution evidence**, **target-state evidence**, and **effective-access evidence**.
4. Design mechanisms for **readback, reconciliation, controlled retries, and partial-failure handling** when revoking across IdP, SSO, SCIM/APIs, and apps.
5. Build **acceptance criteria, audit records, accountable owners, and exception rules** for Leaver outcomes.
6. Handle scenarios where a person holds **multiple work relationships**, a contractor has a contract end date, or a service account was operated by the Leaver.
7. Assess completion based on **actual access state and trustworthy evidence** rather than looking solely at HR source status.

## 2. What Does "Complete" Mean?

A Leaver workflow satisfies requirements when **all revocation obligations within the event's scope** have been executed, verified, and recorded per policy. Three questions must be answered simultaneously:

- **Right subject and scope?** Which accounts belong to the individual or ended work relationship? Do any permissions still have a valid basis from another contract?
- **Right security state?** Are accounts, permissions, login ability, sessions/tokens, and related access paths blocked, revoked, or expired per each system's criteria?
- **Provable?** Do we have readback data from targets, check logs/results, and accountable owners for any incomplete items?

Not every system must **hard-delete the account**. Depending on policy, systems may disable accounts and retain records for retention, transaction preservation, and auditing. Regarding access, the core question is **whether an unauthorized person or credential can still use resources**.

| Status milestone | Meaning | Considered complete? |
| --- | --- | --- |
| **Leaver recorded** | Authoritative source recorded departure/contract end | No |
| **Deprovision requested** | IAM planned and dispatched revocation commands | No |
| **Request accepted** | IdP/SCIM/API accepted or queued the command | No |
| **Target updated** | Confirmation of target account/permission state exists | Uncertain; full scope needs inspection |
| **Access verified** | Mandatory access paths verified invalid per policy | Eligible for closure |
| **Audit closed** | Controls completed, evidence stored, errors/exceptions handled | Workflow completed per approved criteria |

**Example:** HR marks `terminated`, IAM sends SCIM `active=false` and receives HTTP success. However, the app keeps an old login session capable of reading data. The system **partially executed**, yet cannot conclude all access paths were revoked if that session falls under blocking requirements.

## 3. Selecting the Right Subject, Relationship, and Cutoff

Verification must start from an **authoritative Leaver event**, not from an arbitrary list of locked accounts.

### 3.1. Source Data to Confirm

| Field | Example | Role |
| --- | --- | --- |
| `personId` | `P-2408` | Durable individual identifier, not email alone |
| `engagementId` | `ENG-713` | Ended employment/project relationship |
| `eventId` / version | `LV-2026-031` | Traceability, duplicate/stale-event prevention |
| `leaverType` | Termination, contract expiry, assignment end | Determines policy-driven scope |
| `effectiveAt` | `2026-12-01T17:00:00+07:00` | Cutoff when access must stop |
| Authoritative source | HR, VMS/contracts, or approved process | Decision basis |
| Sponsor/manager | Internal accountable manager | Confirms scope and handover |
| Valid exception list | Other engagement, separate obligations | Prevents wrong revocation or wrong retention |

**Do not use email addresses alone** to determine accounts to revoke. Emails can change or be reused; one person may hold multiple accounts across systems, and old accounts may use different usernames. Maintain links from **durable identity → per-target account ID → grant provenance** managed since Joiner.

### 3.2. Distinguishing Org-Wide Leaver from Single-Engagement End

One individual may simultaneously be a regular employee and an advisor on another project, or a contractor across two contracts. When one engagement ends, do not blindly **delete all accounts and permissions** if another valid relationship persists. Conversely, an account remaining active does not justify **keeping permissions for the ended project**.

Two cases demand distinct outcomes:

- **All valid relationships end:** Block the individual's ability to access disallowed resources per policy deadlines and handle related sessions/credentials.
- **Only one project or role ends:** Revoke permissions belonging to the terminated engagement while keeping permissions proven valid by another engagement.

A completed workflow must document the basis for both **revoked permissions** and **intentionally retained permissions**. Retaining a permission without a clear sponsoring source signals a need for investigation.

## 4. Verification Scope Must Extend Beyond the IdP

First, construct an **inventory of access paths** from Identity Governance/Administration (IGA) data, IdP, application catalogs, direct grant sources, privileged access management, machine accounts, and physical systems.

| Component to verify | Example leftover access | Evidence to collect |
| --- | --- | --- |
| **IdP / primary account** | Account still enabled or reactivated by delayed sync | Account status, groups, enforcement time, readback |
| **SSO / federation** | Active session or app still accepting issued tokens | Session/token state, app behavior, expiration policy |
| **SCIM / provisioning** | App has not applied `active=false` or removed groups | Actual target user/group state, sync errors |
| **Business applications** | Local roles, export rights, approval rights | Effective entitlements, user status, direct grants |
| **PAM / privileged accounts** | Local admin, unexpired JIT privilege, jump host access | Vault status, roles, sessions/checkouts, admin rights |
| **API / OAuth / personal access tokens** | Personal token or refresh token keeps calling APIs | Token revocation/expiration and enforcement mechanism verification |
| **Code repos / cloud / CI/CD** | SSH keys, deploy keys, IAM policies, direct repo access | Actual memberships, keys, roles, resource policies |
| **Data and shares** | Direct folder shares, ACLs, report permissions | Share lists, ACLs, effective permissions |
| **VPN / ZTNA / devices** | VPN accounts, personal device certificates | Network access state, certificates, related sessions |
| **Physical access** | Employee badge still opens doors or restricted areas | Badge status and per-door/site access |
| **Legacy systems / shadow accounts** | Local user unlinked from IdP, lacking connector | Inventory evidence, manual workflow, verification outcome |
| **Related machine identities** | Secrets/credentials contractor previously held or knew | Ownership transfer, review, rotation/revocation outcomes |

**Verification scope** is the set of systems and permission types the organization requires revoking for this event. Never assume one SCIM connector covers every account and permission inside an application. Establish a **mandatory targets list** with owners accountable for verifying each target.

### Four Commonly Confused Layers

1. **Authentication:** Does the IdP or application still allow this person to log in?
2. **Provisioning:** Is the user account disabled/deleted and are groups updated at the target?
3. **Authorization:** Do APIs and data still permit actions via roles, ACLs, tokens, groups, or ABAC conditions?
4. **Session/credential control:** Can sessions, keys, and tokens issued prior to the event still be used?

Completing layer two does not automatically guarantee the other three layers are secure.

## 5. Leaver Completion Verification Flow

~~~mermaid
flowchart TD
    A["Authoritative source<br/>Leaver event + effective time"] --> B["Verify identity, engagement,<br/>account list, and targets"]
    B --> C["Compute desired access state<br/>per policy and valid exceptions"]
    C --> D["Dispatch deprovision commands<br/>IdP, SCIM/API, apps, PAM, badge"]
    D --> E["Track per-target outcomes"]
    E --> F["Read back account state,<br/>effective access, sessions/tokens"]
    F --> G{"All mandatory items<br/>meet criteria?"}
    G -->|Yes| H["Record evidence, timestamp,<br/>and confirm completion"]
    G -->|Errors or unclear| I["Create issue, owner, deadline,<br/>and mitigating controls"]
    I --> J["Remediate / controlled retry<br/>or handle approved exception"]
    J --> F
    H --> K["Post-closure reconciliation<br/>detect reappearing access"]
~~~

### Step 1 — Lock Down Basis, Effective Timestamp, and Scope

Verify the HR/VMS event, identity status, engagements, and target systems to handle. For irregular terminations, policy may require **immediate revocation**; for planned contract endings, actions can be prepared ahead of cutoff while permitting valid access only until the authorized time.

### Step 2 — Compute Desired Access State

Desired post-Leaver permissions may be empty for an identity with no remaining valid relationships. For someone continuing on another project, desired permissions retain only what has a valid remaining basis. Check **RBAC, ABAC, nested groups, direct grants, resource policies, and time-bound exceptions**.

### Step 3 — Revoke Using Each Target's Mechanisms

IAM uses IdP, SCIM/APIs, PAM, or controlled manual procedures to disable users and revoke permissions. Systems may process **asynchronously**; track jobs, command acknowledgments, partial failures, and readbacks.

### Step 4 — Reconcile Actual State

Read back accounts/permissions at targets or gather equivalently trustworthy evidence. If live access checks are needed, prefer **authorized, non-disruptive verification methods** such as policy inspection, token revocation/status checks, or read-only checks on test data. Never execute risky business actions just to prove access is gone.

### Step 5 — Record Evidence and Conditional Closure

Conclude `COMPLETED` only when **all mandatory items** pass specific criteria, or approved exceptions are separately governed per policy. Never silently turn errors/unchecked targets into "revoked." Post-closure reconciliation detects access re-created by faulty syncs or out-of-band grant sources.

## 6. Distinguishing Command-Execution Evidence from Access-Gone Evidence

| Evidence | What does it prove? | Limitations |
| --- | --- | --- |
| HR/VMS termination event | Business basis exists to start Leaver | Proves no account has been locked |
| API/SCIM command dispatched | IAM requested a change | Command might time out or run later |
| HTTP 2xx / job accepted | Target accepted action or partially processed per spec | Does not guarantee sessions, tokens, ACLs, or sub-apps revoked |
| Readback `active=false` | Target user record is inactive | Independent tokens, other accounts, or shared rights may remain |
| Readback groups/roles/ACLs | Configured permissions at target changed | Must check inherited rights, direct grants, and caches |
| Session/token check | Specific set of sessions/credentials revoked or expired | Must consider inspectability and other token types |
| Effective-access check | Authorization decision for tested action/resource denied | Covers only the tested actions/resources |
| Full mandatory inventory reconciliation | All verifiable states meet goals | Depends on inventory completeness, source quality, and read timing |
| Closed record with owner & timestamp | Workflow confirmed per policy | Does not replace technical evidence above |

"Readback" means **reading back applied data at the target system**, or an observation source with appropriate trustworthiness and freshness. Reading back a sender-side cache may prove only **intent to change**, not target execution.

### Evidence Freshness

For asynchronous systems, reading too early can return stale state; closure rules must define **inspection timing, wait/reconciliation timeouts, and final outcome criteria**. If a target cannot be verified within allowed limits, the item must stay `PENDING_VERIFICATION` or `FAILED` and follow policy. Never assume success.

## 7. IdP, SSO, and Login Sessions: What to Verify

The **IdP** is typically the first point to block new logins. Yet access to individual apps also depends on **SSO sessions, internal sessions, issued tokens, federation mechanisms, and how apps enforce authorization**.

### 7.1. Account Status at IdP

Verify:

- The account tied to the exact identity is in a state prohibited from logging in.
- IdP-managed groups, roles, or permissions were removed per policy.
- Policies have no automated task or reverse sync **reactivating** the account from stale records.
- Authentication and account recovery methods cannot self-reopen access improperly.

### 7.2. SSO Sessions and Tokens

One person may concurrently hold:

- A login session at the IdP.
- An app-specific session created via SSO.
- Issued access tokens, including timed *self-contained tokens*.
- Refresh tokens used to obtain new access tokens.
- Personal access tokens, API keys, or app-created tokens.

**Disabling a user in the IdP does not guarantee immediate invalidation of all issued tokens and sessions.** Evaluate each app's mechanisms: session revocation, per-request account status checks, token age limits, token introspection, refresh token revocation, back-channel logout, or other supported solutions.

Never claim "immediate revocation" if systems rely solely on **timed tokens staying valid until expiry**. When policy requires earlier cutoff, add app/API controls or appropriate mitigations.

### 7.3. Verifying Authorization at the Application Layer

Whether an API operation is permitted must be decided by **current authorization**, not merely presence of a login UI. Independent API paths, legacy endpoints, and internal roles must be included in reviews if they can reach sensitive resources.

## 8. SCIM, Application Accounts, and Partial Sync Failures

**System for Cross-domain Identity Management (SCIM)** supports user/group lifecycle management across systems, yet which operations an app fully supports and how they affect sessions/roles varies by implementation.

Illustrative SCIM user-status update payload, for example only:

~~~http
PATCH /scim/v2/Users/12345
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "replace",
      "path": "active",
      "value": false
    }
  ]
}
~~~

`active=false` may indicate the user is inactive on the SCIM resource. **Do not assume** that every role, group, session, API key, or alternate account in the app was deleted. Verify actual integration behavior.

### Partial Failure Example

~~~text
Leaver event: LV-2026-031
Identity: P-2408
Revocation cutoff: 17:00

IdP:
    DISABLED       - readback PASS
CRM:
    INACTIVE       - readback PASS
Code repository:
    USER REMOVED   - readback PASS
Finance application:
    SCIM ERROR     - readback FAIL
VPN:
    SESSION ACTIVE - verification FAIL

Overall status:
    PARTIAL / NOT COMPLETED
    Finance owner handles connector
    Network owner handles VPN session
~~~

Systems must not close Leaver just because **most** targets passed. For incomplete mandatory targets, record **risk tier, accountable owner, discovery timestamp, processing limits, and interim controls** per policy.

### Safe Retries

- Check actual state before retrying; the prior command may have succeeded despite a response timeout.
- Use event IDs, correlation IDs, and idempotency logic to avoid acting on the wrong account.
- Never create or activate a new account by misprocessing stale events.
- Never delete another person's account on name/email collisions; resolve identity conflicts first.
- After each change, **read back** rather than saving only a new response code.

## 9. RBAC/ABAC and Effective Access Permissions

When a Leaver departs, IAM must typically revoke permissions from **roles (RBAC)** and make **attribute/context (ABAC)** conditions fail. However, access can exist outside primary roles.

Example:

~~~text
Report read permission granted by:
  Group "finance-readers"              -> revoked
  Direct share to user P-2408          -> still present
  Local role "report-exporter"         -> still present

Result:
  Removing the group is insufficient to prove read/export access is gone.
~~~

**Effective entitlement** evaluation must examine all relevant sources:

- Permissions from groups, roles, and nested groups.
- Direct grants to users, emails, or app accounts.
- *Resource policies* or out-of-band shares outside IAM.
- Temporary exceptions, privileges, and permissions in active sessions.
- ABAC conditions such as `engagementStatus`, `projectId`, and effective time.

### Computing Desired State

Expressible via sets:

~~~text
EffectiveBefore = actual permissions pre-Leaver
DesiredAfter    = permissions still allowed across all valid engagements
ToRevoke        = EffectiveBefore - DesiredAfter
ToKeep          = EffectiveBefore ∩ DesiredAfter

No valid engagement:
    DesiredAfter = {}

Other engagement exists:
    DesiredAfter = separate justified permissions of that engagement
~~~

This is a conceptual formula. In practice, store **grant provenance** to remove only unjustified grants; deleting one grant may not eliminate effective access if another grant remains. Completion assessment must rely on **final access capability**, not merely count of removed groups.

## 10. Related Credentials, API Keys, and Service Accounts

A Leaver may have operated **service accounts**, created API keys, managed secrets, or held system recovery access. Machine accounts may continue serving production systems, so someone departing does not mean every service account must be deleted immediately.

Distinguish:

1. **Personal identity:** Accounts and permissions directly owned or controlled by the departing individual.
2. **Credentials that person could still use:** API keys, SSH keys, tokens, shared machine passwords, or known secrets.
3. **Valid workload identity:** Machine accounts serving apps that may need to remain, but must have safe owners and secrets.

### Minimum Verification for Service Accounts

| Question | Required evidence |
| --- | --- |
| Which workload does the machine account serve? | Service catalog, technical owner, and resource scope |
| Which credentials could the Leaver read or manage? | Vault/repository permissions, access logs, or handover evidence |
| Which secrets/tokens risk being copied by the Leaver? | List of credentials needing replacement per risk assessment |
| Have ownership and admin permissions been transferred? | Updated new owner and vault/admin roles |
| Were required credentials rotated or revoked? | Status of new and old secrets/keys; verification that systems still run |
| Are service account permissions right-sized? | Current policy, effective permissions, and review schedule |

If a personal credential leaked or could be reused post-Leaver, revoking access to the **secrets manager** alone does not invalidate copies already retrieved earlier. Decide **rotate/revoke** by risk and inspect systems consuming that credential.

## 11. Physical Access, Devices, and Digital Assets

A Leaver may still hold badges, laptops, VPN certificates, or device management accounts. These items require verification per policy and task scope.

| Asset / access path | Verification criterion |
| --- | --- |
| **Badges, door codes, parking, server rooms** | Physical access revoked in physical access control systems |
| **VPN/ZTNA and corporate Wi-Fi** | Scoped accounts, certificates, and active sessions blocked |
| **Managed devices** | Handover status, machine admin rights, related keys/certs handled |
| **Code repositories** | Memberships, SSH keys, personal tokens, direct access revoked |
| **Documents/data shares** | User's share rights, ACLs, and permissioned links handled |
| **Mailboxes, calendars, document stores** | Login blocked; work transferred and data retained per policy |
| **Resource ownership rights** | Ownership transferred to authorized person; no orphan resources |

**Revoking access does not mean wiping all data.** Organizations may need to retain emails, logs, transaction proofs, or documents per regulations. Leaver closure evidence must separate **terminating access capability** from **handing over/reassigning assets** and **fulfilling retention obligations**.

## 12. States, Closure Criteria, and Exception Handling

A workflow needs sufficiently precise states:

| Status | Operational meaning | Eligible to mark `COMPLETED`? |
| --- | --- | --- |
| `PENDING_EFFECTIVE_DATE` | Waiting for Leaver effective timestamp | No |
| `DEPROVISIONING` | Sending and tracking revocation actions | No |
| `PARTIALLY_REVOKED` | Some targets succeeded; others incomplete | No |
| `PENDING_VERIFICATION` | Changes made yet lacking reliable readback evidence | No |
| `BLOCKED_BY_TARGET` | API/SCIM failure, unsupported app, or account conflict | No |
| `RISK_REVIEW_REQUIRED` | Special permissions/credentials lack a conclusion | No |
| `VERIFIED_REVOKED` | Every mandatory item met revocation criteria | Ready for audit sign-off |
| `COMPLETED` | Verification and audit evidence confirmed sufficient | Yes |
| `EXCEPTION_TRACKED` | Exception recorded, controlled, and tracked separately | Only under policy-permitted rules; never disguised as revoked |

This is a **reference status set**, not a specific IAM product schema. Organizations may define different labels, provided they preserve distinctions across **unstarted, requested, executed, verified, and excepted**.

### Suggested Acceptance Criteria

A Leaver can complete only when:

- Exact identity/engagement and cutoff timestamp are established from a trusted source.
- List of mandatory targets and permission types is complete with assigned owners.
- Mandatory targets reach revoked, disabled, or corresponding desired states.
- Sessions/tokens/credentials capable of post-cutoff access are handled per policy.
- Remaining effective permissions have a valid basis or are governed via formal exception workflows.
- Readback results are sufficiently fresh and bound to exact account, app, and event.
- All errors/exceptions are documented with owner, risk tier, mitigations, and remediation deadline.
- Record proving verifier, timestamp, policy version, and final outcome is stored.

**Exception case:** If a system lacks direct inspection support, the organization may define approved **alternate evidence and compensating controls**. Status must honestly show an exception applies rather than faking full readback evidence.

## 13. Sample Leaver Verification Record

The record below is a **conceptual example**, not a standard schema, real data, or proof that any system executed revocation:

~~~json
{
  "leaverEventId": "LV-2026-031",
  "personId": "P-2408",
  "engagementId": "ENG-713",
  "effectiveAt": "2026-12-01T17:00:00+07:00",
  "source": "AUTHORITATIVE_HR",
  "verificationPolicyVersion": "leaver-policy-v3",
  "targets": [
    {
      "system": "corporate-idp",
      "accountId": "IDP-108",
      "expected": "DISABLED",
      "observed": "DISABLED",
      "observedAt": "2026-12-01T17:01:12+07:00",
      "verification": "TARGET_READBACK",
      "status": "PASS"
    },
    {
      "system": "finance-app",
      "accountId": "FIN-224",
      "expected": "ACCESS_REVOKED",
      "observed": "UNKNOWN",
      "observedAt": null,
      "verification": "PENDING",
      "status": "PENDING"
    }
  ],
  "overallStatus": "PENDING_VERIFICATION",
  "assignedOwner": "IAM_OPERATIONS",
  "closedAt": null
}
~~~

Data must be protected via authorization and appropriate retention policies. Production records should include **correlation IDs, readback sources, permission-check outputs, errors, exception approvers**, and protected evidence links. Never log access tokens, passwords, or secrets.

**Notable detail:** The IdP target PASSED, yet `finance-app` remains `UNKNOWN`. Overall status must stay `PENDING_VERIFICATION` until sufficient evidence arrives or policy-compliant exception handling takes over.

## 14. Pseudocode for Evaluating Completion Conditions

A completion checker should **refuse closure when evidence is missing**, rather than assuming missing data means revoked.

~~~python
# Illustrative pseudocode; map to actual policy and targets.
def evaluate_leaver_completion(leaver_event, required_targets, results):
    if not leaver_event.authoritative or not leaver_event.is_effective:
        return "PENDING_SOURCE_OR_EFFECTIVE_TIME"

    if not required_targets or not leaver_event.inventory_confirmed:
        return "PENDING_INVENTORY"

    for target in required_targets:
        observed = results.get(target.target_id)

        if observed is None:
            return "PENDING_VERIFICATION"

        if observed.identity_id != leaver_event.person_id:
            return "BLOCKED_IDENTITY_MISMATCH"

        if observed.status in ("UNKNOWN", "FAILED", "PENDING"):
            return "PARTIALLY_REVOKED"

        if not observed.evidence_is_trustworthy_and_fresh:
            return "PENDING_VERIFICATION"

        if not observed.access_matches_expected_state:
            return "PARTIALLY_REVOKED"

        if observed.credential_or_session_risk_unresolved:
            return "RISK_REVIEW_REQUIRED"

    if leaver_event.unresolved_required_exceptions:
        return "RISK_REVIEW_REQUIRED"

    if not leaver_event.audit_record_ready:
        return "PENDING_AUDIT_CLOSURE"

    return "COMPLETED"
~~~

This code **explains closure conditions** and does not replace multi-engagement logic, deadlines, credentials, per-app policies, or approved exceptions. In real systems, reconciliation must also watch for **permissions re-granted** post-readback via cyclic syncs or stale data sources.

## 15. Real-World Scenario: Leaver Incomplete Despite IdP Lock

**Context:** A financial analyst departs at 17:00 Friday. HR emits the Leaver event. IAM disables the IdP and removes the `finance-readers` group. However, this person previously held:

- A local account in the invoicing application.
- A personal access token for the reporting API.
- A direct share to a financial data folder.
- An active VPN session.
- Administrative permissions over a report-sync service account.

### If Only the IdP Is Checked

The system might report `DONE` because the user can no longer start new logins at the IdP. Yet several access paths **still persist**, failing real revocation criteria.

### Proper Verification Steps

1. **Identify exact person:** match `personId`, HR event, invoicing-app account ID, and inventory data.
2. **Verify IdP:** account disabled, groups updated, revocable sessions handled appropriately.
3. **Verify invoicing app:** local account disabled or stripped of access; no usable direct roles remain.
4. **Verify reporting token:** personal token revoked/expired or API path denies per policy; confirm scope.
5. **Verify shares:** direct ACLs on folder removed and effective access gone.
6. **Verify VPN:** related account/certificate and session terminated as required.
7. **Verify service account:** Leaver's admin rights revoked; new owner confirms credentials rotated or revoked by risk without breaking the pipeline.
8. **Read back and preserve trail:** each target has readback time, result, and owner. Close only once mandatory items pass.

### Suppose the Invoicing App Account Remains Active

Status must remain **incomplete**, recording the failure and accountable owner. Depending on policy and technical capabilities, interim controls such as app/network blocking or locking related credentials may be needed while fixing the connector. Verify real effectiveness and never confuse "interim control in place" with "fully revoked."

## 16. Two Additional Scenarios to Analyze

### Scenario A — Contractor Ends Project A While Remaining on Project B

Contractor Minh works concurrently on Projects A and B. Contract A expires while Contract B remains valid for three more weeks. The IdP account is shared for both projects.

**Requirement:** Verify Leaver completion for engagement A without disrupting B's access.

**Approach:** Inventory permissions per engagement; compute desired access from B; revoke permissions, tokens, and shares exclusive to A. **Keep the account if still needed for B and compliant with policy.** Closure records must explain which rights stayed for B and which were revoked for A.

### Scenario B — Legacy Application Without a Revocation API

An internal app only allows admins to lock users via UI. IAM creates a ticket, and the operator replies "done," without system readback.

**Requirement:** Can verification close the Leaver?

**Approach:** Require organization-accepted evidence such as an account status lookup output, system log, protected status capture, or another authorized timestamped/attributed check. If no trustworthy evidence exists, keep `PENDING_VERIFICATION` or route through an approved exception. An unverified statement is not automatically equivalent to verified revocation.

## 17. Measuring Completion Verification Quality

Metrics should evaluate **actual outcomes**, not merely execution activity:

| Metric | Suggested definition | Distinction to maintain |
| --- | --- | --- |
| **Verified leaver completion rate** | Events meeting all mandatory criteria / total due events | Exclude tickets closed with failing targets |
| **Time to verified revocation** | From cutoff time until final outcome is verified | Can differ from command dispatch time |
| **Residual access count** | Unjustified permissions still effective post-Leaver | Include direct grants and inherited rights |
| **Target verification coverage** | Percentage of mandatory targets with valid readback evidence | Incomplete inventory skews figures |
| **Unresolved sessions/tokens** | In-scope sessions/credentials with unverified status | Distinguish "uninspectable" from "invalidated" |
| **Partial deprovision rate** | Leavers with at least one failed/pending target | Segment by app/connector and root cause |
| **Exception aging** | Duration exceptions remain unresolved | Track owner, deadline, and risk tier |
| **Reactivation after closure** | Accounts/permissions reappearing after closure | Detects stale syncs or old sources |
| **Orphan account discovery** | Accounts lacking valid identity/owner/engagement | Includes legacy apps and machine identities |

No single SLA fits all industries and risk levels. Organizations must set **revocation deadlines, verification deadlines, and priorities** per policy, resource sensitivity, legal obligations, and technical capabilities. Delayed verification must be recorded truthfully rather than backdating event timestamps to make metrics look better.

## 18. Self-Check Exercises

**Question 1:** HR marked someone terminated, SCIM returned HTTP success, yet no evidence came from the app. Can Leaver be closed?

**Suggested answer:** Not sufficient if the app is in mandatory scope. Reliable readback of account/permission state is needed, or handle under exception policy if uninspectable.

**Question 2:** IdP account is disabled, yet a personal access token can still call APIs. Which layer failed?

**Suggested answer:** Credential/token control and effective authorization at the app/API failed. Revoke the token or block access via supported mechanisms and verify.

**Question 3:** A user leaves Project A while keeping Contract B. Should the entire identity be disabled?

**Suggested answer:** Only if policy and valid relationships require it. Separate engagements and permissions, revoke A's grants, retain justified B permissions, and verify.

**Question 4:** A service account continues running after its creator leaves. Is that automatically a Leaver failure?

**Suggested answer:** Not necessarily. Evaluate ownership, the departing user's admin rights, credentials they may know, and risk-based rotation/revocation. Machine identities can remain valid under a new owner.

**Question 5:** Target returns "inactive" status, yet an old session can still read reports. Which evidence matters more for the access-blocking goal?

**Suggested answer:** Evaluate actual access capability and policy requirements. Account status does not replace evidence that the app/session stopped permitting access.

**Question 6:** Out of 12 mandatory apps, 11 PASSED and 1 target is `UNKNOWN`. What should completion status be?

**Suggested answer:** The Leaver event is incomplete under "all mandatory targets pass." You can report 11/12 progress, but do not mark the event `COMPLETED`.

## 19. Leaver Completion Verification Checklist

Use the following as a review framework; tailor application to each organization's policy:

- [ ] **Source and timing:** Authoritative Leaver event, exact `personId`, exact engagement, and effective timestamp.
- [ ] **Scope:** Inventory of accounts, apps, groups, roles, direct permissions, privileges, physical systems, and mandatory targets is complete.
- [ ] **Multiple engagements:** Still-valid permissions have clear provenance; neither accounts wrongly deleted nor unjustified access retained.
- [ ] **IdP/SSO:** Accounts, groups, and new auth blocked per policy; related SSO sessions assessed.
- [ ] **SCIM/API:** Each target system has updated state and readback evidence, not merely command-sent logs.
- [ ] **Applications:** Internal roles, ACLs, direct permissions, nested groups, shared resources, and effective authorization reviewed.
- [ ] **Sessions/tokens:** Sessions, refresh tokens, personal tokens, keys, certificates, and independent paths handled per risk and policy.
- [ ] **PAM/sensitive rights:** Admin rights, JIT, vault, jump hosts, and open privileged sessions inspected.
- [ ] **Machine identities:** Service account owners transferred if needed; permissions/secrets held by Leaver assessed and handled.
- [ ] **Devices/physical:** Badges, VPN/ZTNA, device trust, and assets with access paths handed over/revoked properly.
- [ ] **Errors and exceptions:** No `UNKNOWN`/`FAILED` mandatory targets hidden; every exception has an owner, deadline, basis, and controls.
- [ ] **Evidence:** Readback bound to exact account ID, target, and timestamp, sufficiently reliable with an audit trail.
- [ ] **Process closure:** Authorized actor confirms outcome and records timestamp, policy, and final state; "command sent" not confused with "verified."
- [ ] **Post-closure checks:** Mechanisms exist to detect leftover permissions, orphan accounts, or reappearing access after closure.
- [ ] **Privacy and retention:** Logs/records protected; data needing retention handled separately from access revocation.

**Key Takeaway:** **Leaver completion verification** is the final test of the entire identity lifecycle: the organization must prove that **the right accounts and right permissions actually lost validity in the right systems at the policy-required timestamp**. Closure decisions must rest on **readback, effective-access verification, session/token control, exception governance, and audit evidence**. Only with those facts can IAM credibly reduce residual access after the Joiner–Mover–Leaver lifecycle.
