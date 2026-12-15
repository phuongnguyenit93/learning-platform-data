# Vendor access review

## 1. What does vendor access review answer?

Vendors frequently need privileged access to maintain systems, troubleshoot issues, or support a product. An approval that was valid at provisioning time does not mean that access remains necessary months later. An engineer may have switched teams, a contract may have expired, system ownership may have changed, or remote support methods may have evolved.

**Vendor access review** is an evidence-backed examination to determine whether current access privileges of each human or machine identity belonging to a vendor remain appropriate. Outcomes must lead to concrete, enforced decisions: retain with an expiration date, reduce scope, suspend, revoke, or escalate to incident response.

In PAM, the scope under review extends beyond login accounts. It includes vault entitlements, credential checkout capabilities, JIT/JEA policies, target accounts, jump host paths, open sessions, SSH keys, tokens, and direct access mechanisms that could bypass PAM.

A thorough review must answer the following questions:

- Who currently holds access capability, and which organization do they belong to?
- Who internally is accountable for the business need and access scope?
- Do documented authorized privileges match effective privileges on systems?
- For which tasks and during what periods was access actually used?
- Are there excess privileges, residual credentials, or unclosed sessions?
- Have post-review decisions taken effect at enforcement points, or do they exist only in tickets?

**No evidence of usage** and **no remaining business need** are two different conclusions. An unused privilege may be valid standby access. Conversely, a frequently used privilege may still be overly broad or unapproved.

## 2. Distinguishing reviews from related activities

| Activity | Core question | Required output |
|---|---|---|
| Access approval | Is the planned task authorized to proceed? | Scope, duration, approver |
| Privilege provisioning | Which configuration enables performing the task? | Entitlements and technical conditions |
| Session monitoring | Is ongoing activity appropriate? | Events, alerts, intervention when needed |
| Vendor access review | Are existing privileges still needed and properly scoped? | Decisions paired with enforcement evidence |
| Offboarding | How do we terminate all access capabilities? | Verified revocation |
| Incident investigation | What happened and how far did impact reach? | Evidence, impact scope, response actions |

Reviews may uncover indicators of compromise, yet do not replace incident response. If unauthorized access, exposed credentials, or suspicious live activity is found, escalate immediately based on risk; do not wait for the scheduled review cycle to close.

Review is also not simply a system owner clicking "Approve" on a list of accounts. If the list omits target accounts or hides inherited rights, confirmation only proves the reviewer examined an incomplete dataset.

## 3. Identifying the right review unit

### 3.1. Do not review merely by vendor name

One vendor may hold multiple contracts, support teams, and engineers. One engineer may access multiple environments with different roles. Recording only "Vendor A — retain access" makes it impossible to tell to whom and to which privileges that decision applies.

The decision unit should be granular enough to trace:

> Vendor → specific identity → access path → entitlement → resource or resource group sharing identical control conditions.

Example:

~~~text
Vendor: Atlas Support
Identity: atlas.nguyen-an
Internal sponsor: owner-erp
Access path: IdP → PAM gateway → jump host → ERP servers
Entitlement: erp-prod-diagnostics
Resources: erp-app-01, erp-app-02
Granted capabilities: view service status and read restricted logs
Conditions: MFA, approved ticket, 60-min JIT, session recording
Eligibility expiration: 2026-12-15
~~~

This is illustrative data. Policy names and expirations must be tailored to real systems and needs.

Separate tickets are unnecessary per host when multiple hosts share the same owner, role, and control conditions. However, group decisions must record the exact member list at review time; never use a vague group name to silently absorb future resources.

### 3.2. Distinguishing eligibility from active privileges

In a JIT model, a user may hold no active administrative privileges at the moment yet retain eligibility to request activation. Thus, "no open grants" is insufficient to conclude there is no privileged access capability.

Review separately:

- **Eligibility:** who can request or self-activate which privilege types.
- **Activation:** which privileges are currently active, under which approval, until when.
- **Credential access:** who can view, check out, or retrieve credentials.
- **Session:** which sessions are active and what effective privileges apply inside them.
- **Residual access:** credentials, keys, tokens, or target accounts still usable outside expected flows.

An engineer whose contract ended may have zero open sessions while retaining eligibility. An engineer removed from a PAM group may still hold an SSH key on a target host. Both cases require action, though at different enforcement points.

### 3.3. Distinguishing human identities from machine identities

Service accounts operated by a vendor should not be bundled into an individual engineer's attestation ticket. Machine identities require an internal owner, integration purpose, API or target system scope, secret storage location, and dedicated rotation workflow.

When an engineer leaves a project, you may need to revoke their vault access and rotate secrets they could have known. Never automatically delete a service account powering a production integration without assessing impact and migration options.

## 4. Roles and responsibilities

Reviews need someone accountable for business need and someone accountable for technical changes. Assigning both solely to "the PAM team" leads to well-configured systems preserving unnecessary privileges.

| Role | Primary responsibility |
|---|---|
| Internal sponsor | Confirms vendor and individual remain assigned to work |
| System or data owner | Confirms resources, operations, and required privilege levels |
| IAM/PAM team | Provides inventory, executes changes, and stores technical evidence |
| Target operations team | Verifies privileges on OS, databases, or network devices |
| Security / SOC team | Correlates alerts and escalates anomalous indicators appropriately |
| Vendor point of contact | Confirms staff roster, roles, and external personnel changes |
| Review coordinator | Tracks deadlines, backlogs, exceptions, and closure criteria |

Vendors can confirm which engineers remain on the support team, but decisions authorizing access to enterprise assets require authorized enterprise personnel. Vendor self-attestation does not replace system owner approval.

For high-impact privileges, separate requester, decision maker, and implementer whenever feasible. If a small organization cannot fully separate them, document that constraint and apply an appropriate independent check.

## 5. When is a review needed?

### 5.1. Periodic risk-based reviews

Frequency should reflect resource sensitivity, privilege level, credential retrieval capability, network reach, and monitoring quality. Production admin access needs tighter cadence than read-only support info in test environments.

Risk tiers can structure review schedules, but avoid treating one illustrative cadence as mandatory for every system. Every tier needs an owner, an approved schedule, and overdue handling.

JIT shortens the lifespan of active privileges; it does not eliminate the need to review eligibility, approval policies, and permitted resource lists.

### 5.2. Event-driven reviews

Do not wait for periodic cycles when direct changes occur:

- Contract termination, renewal, or scope change.
- Support staff replacement, team transfers, or subcontractor use.
- Project completion, operational handover, or service decommissioning.
- Changes in system owner, data sensitivity, or access architecture.
- Discovery of shared accounts, non-compliant MFA, or direct bypass paths.
- Anomalous login, session behavior, or credential checkout alerts.
- Unreachable internal sponsor or inability to verify a user.

Personnel events must propagate to exact identities and associated privileges, not just updating contact names in contract records.

### 5.3. When reviewers do not respond

"No response" is an unresolved state, never implicit consent. Processes need reminders, escalations, and handling deadlines.

Suspension or automatic privilege expiration may apply pending re-certification, depending on policy and service continuity needs. For critical integrations, coordinate alternatives to avoid unexpected outages. Any continuation of privileges requires an explicit risk acceptor, justification, compensating controls, and clear expiration date.

## 6. Preparing data and evidence

### 6.1. Inventory must cover every access path

PAM sources show PAM entitlements, yet do not prove all out-of-PAM privileges were revoked. A review must cross-check sources matching the deployed architecture.

| Source | Information to collect | Caution required |
|---|---|---|
| Contract & work records | Expiration, scope, contacts, sponsor | Active contract does not mean everyone still needs access |
| IdP / directory | Identities, groups, status, auth methods | Old tokens or sessions may survive group changes |
| PAM | Eligibility, grants, policies, checkouts, sessions | May miss direct access paths |
| Vault | Secret permissions, retrieval history, secret versions | Never place raw secret values into review records |
| Target systems | Local accounts, roles, groups, keys, inherited rights | Effective rights may exceed role names |
| VPN / gateway / firewall | Connection paths and network reach | Network blocks do not revoke already extracted credentials |
| Tickets & change logs | Purpose, approvers, timestamps | Ticket existence does not prove behavior stayed in scope |
| Security & session logs | Logins, actions, alerts, session closures | Missing logs do not mean zero activity |

Correlate sources using stable identifiers wherever possible. Matching solely by display name or email risks misattribution when names change, emails recycle, or similar accounts exist.

### 6.2. Record snapshot timestamps and completeness

Each data bundle needs capture timestamp, log time range, environment, and export source. For example, an entitlement inventory at 09:00 and a session list at 15:00 do not represent a simultaneous snapshot.

During a review, privileges can keep changing. Therefore:

1. Record the snapshot version or timestamp.
2. Log changes occurring after the snapshot.
3. Reconcile privileges and sessions prior to closing.
4. Route newly added privileges into supplemental review if outside existing decisions.

If a connector fails, a host went unscanned, or logs are missing, document the gap explicitly. Never mark "no excess privileges found" as though the entire scope were inspected.

### 6.3. Collect sufficient, bounded evidence

Review records should reference access-controlled artifacts rather than pasting full logs and session recordings into emails. Session contents may expose sensitive or customer data.

Include only fields needed to decide: identity, resource, privilege, timeframe, ticket, outcome, and evidence references. Never store passwords, private keys, or raw tokens. Retention, access, and deletion of evidence must adhere to organizational policy and environmental requirements.

## 7. What to inspect for each privilege

### 7.1. Validity of person and business need

First confirm the person remains within authorized support scope. Cross-check vendor rosters against directory identities and internal sponsors.

Helpful questions:

- Which task is this person currently performing?
- Do they need access in the upcoming period?
- Does the work require standing access or one-time access?
- Was a replacement provisioned without revoking the departing person?
- Are shared accounts obscuring individual attribution?

If no owner or purpose can be identified, the privilege lacks grounds for recertification. Escalate and apply risk-appropriate decisions.

### 7.2. Scope of resources and operations

Review effective privileges, not merely entitlement labels. A "Support" role may inherit administrative rights through nested groups. A resource group might have expanded from two test servers to the entire production cluster.

Cross-check:

- Production, staging/test, and development environments.
- Specific hosts, databases, tenants, namespaces, or devices.
- Read, configuration change, restart, data export, or identity admin rights.
- Indirect rights such as editing groups, PAM policies, or secrets.
- Inherited privileges, nested groups, and alternate privileged accounts.
- File transfer, connection forwarding, or ability to open new access paths.

For JEA or command restriction, verify whether live policies actually restrict tasks properly. Allowing one powerful utility can still unlock unintended capabilities depending on configuration.

### 7.3. Access conditions

Right resource scope paired with weak activation conditions can still be inappropriate. Reviews must inspect MFA, device posture, connection origin, allowed hours, approvals, duration, session recording, and policy-driven intervention mechanisms.

Not every condition fits every access type. Machine identities cannot complete interactive human MFA; apply workload authentication, short-lived secrets, or suitable equivalents.

Exceptions such as direct access or password checkout require separate justifications and expiration dates. Never retain exceptions indefinitely merely because they were permitted during an earlier incident.

### 7.4. Actual usage and behavior

Cross-reference access events against approved tickets, time windows, and resources. "Login succeeded" proves only an authentication event, not work legitimacy.

Indicators requiring clarification:

- Access to resources absent from requests.
- Use of shared accounts or accounts belonging to departed staff.
- Secret checkouts lacking corresponding sessions or work tickets.
- Sessions extending past granted deadlines.
- Off-schedule access lacking valid requests.
- Creation of new accounts, keys, or tokens outside approved changes.
- Target-side access lacking PAM audit traces.

An indicator does not automatically prove malicious behavior. It raises a question that must be answered with evidence; if an active threat is plausible, transition to incident response.

### 7.5. Credentials and residual access

If a vendor ever viewed a password or retrieved a private key, removing their entitlement does not erase copies they may hold. Terminating access capability may require rotating credentials, removing keys from trust stores, revoking tokens, and checking related access paths.

Changing a secret in the vault without syncing to the target does not prove the old credential is invalid. Conversely, changing a target password without updating consuming applications can break services. Operations require verifying both authentication failure for old values and continued valid use.

## 8. End-to-end review workflow

~~~mermaid
flowchart TD
    A[Finalize scope and accountable owners] --> B[Collect inventory and evidence]
    B --> C[Compare business need against effective privileges]
    C --> D{Sufficient data to decide?}
    D -- Not yet --> E[Supplement or escalate by risk]
    E --> C
    D -- Sufficient --> F[Decide per privilege]
    F --> G[Execute changes at enforcement points]
    G --> H[Verify privileges, credentials, and sessions]
    H --> I{Required outcome achieved?}
    I -- Not yet --> G
    I -- Yes --> J[Close review and schedule next cycle]
~~~

### Step 1: Finalize scope

Specify the vendor, related contract or service, environment, identities, resources, and review period. Assign decision makers and completion deadlines.

Even when reviewing a targeted event like an engineer replacement, inspect indirect privileges and credentials tied to that person, not only accounts matching their name.

### Step 2: Normalize the privilege list

Build a reconcilable table linking people, groups, entitlements, and target systems. Separate states for identities, privileges, sessions, and credentials.

Each row should show whether privileges are direct or inherited. For inherited privileges, record the group or policy chain leading to them so revocation targets the right source.

### Step 3: Reconcile need and evidence

System owners confirm required tasks; sponsors confirm operators; technical teams confirm effective access capability. Treat recent usage as decision support, never as the sole criterion.

If tickets say "diagnostics" while entitlements allow full database modification, resolve that discrepancy even if no modification activity has occurred yet.

### Step 4: Decide per privilege

Choices must carry clear semantics:

| Decision | When applied | Mandatory information |
|---|---|---|
| Retain with expiration | Need and controls remain appropriate | Justification, scope, accountable owner, next deadline |
| Reduce | Need exists, but privilege is too broad | Target privilege, privileges to drop, execution date |
| Suspend | Unverified or access must be blocked pending resolution | Reactivation criteria, deadline, decision maker |
| Revoke | Need ended or eligibility no longer met | Related identities, entitlements, credentials, sessions |
| Time-bound exception | Target controls cannot be met immediately | Risk, compensating controls, risk acceptor, expiration date |
| Escalate to incident | Indicators warrant investigation or urgent intervention | Incident reference and initial containment measures |

Do not collapse "decided to revoke" into "revoked". Decisions and execution results require two distinct state fields.

### Step 5: Execute

Apply changes wherever access capability actually originates. Depending on architecture, address directories, PAM, vaults, target accounts, keys, tokens, firewall/connection rules, and sessions.

When narrowing privileges supporting valid ongoing work, coordinate with the system owner to configure replacement rights and test permitted tasks. Where urgent blocking is needed, prioritize suitable isolation and document expected impact.

### Step 6: Post-change verification

Read back configurations from enforcement points. Check groups, eligibility, grants, and session states after defined propagation intervals.

Controlled access tests may verify revoked actions are blocked while valid tasks still operate. Test strictly within authorized scope; never grab real vendor accounts to test logins outside procedure.

### Step 7: Close or keep open

Close only once required changes have adequate evidence. Incomplete items require an owner, deadline, and backlog status; exceptions require an expiration date.

Record completion time and the last reconciled change. A completed prior review does not automatically cover privileges provisioned the next day.

## 9. Sample review record

The sample below illustrates record structure, not configuration for a specific PAM product.

~~~yaml
reviewId: VAR-2026-042
scope:
  vendorId: atlas-support
  service: erp-support
  environment: production
  snapshotAt: "2026-11-20T09:00:00+07:00"
  activityWindow:
    from: "2026-10-01T00:00:00+07:00"
    to: "2026-11-20T09:00:00+07:00"

subject:
  identityId: ext-1842
  identityType: human
  internalSponsor: owner-erp
  entitlementId: erp-prod-admin
  targetSet:
    - erp-app-01
    - erp-app-02
  accessMode: pam-jit

assessment:
  businessNeed: "Continue ERP diagnostic support"
  finding: "Administrative privileges broader than diagnostic tasks"
  evidenceRefs:
    - "inventory-export-20261120"
    - "ticket-CHG-1842"
    - "session-metadata-erp-1842"

decision:
  action: reduce
  approvedBy: erp-system-owner
  approvedAt: "2026-11-21T10:00:00+07:00"
  targetEntitlement: erp-prod-diagnostics
  eligibilityExpiresAt: "2026-12-15T18:00:00+07:00"

implementation:
  state: verified
  changeRef: "CHG-1901"
  removedEntitlements:
    - erp-prod-admin
  grantedEntitlements:
    - erp-prod-diagnostics
  activeSessionsHandled: true
  credentialExposureAssessment: "No secret-viewing flows detected within available log scope"
  verifiedAt: "2026-11-22T15:00:00+07:00"
  verifiedBy: pam-operator-02
  evidenceRefs:
    - "effective-access-readback-1901"
    - "controlled-access-check-1901"

followUp:
  nextReviewDue: "2026-12-10"
  unresolvedItems: []
~~~

The credential assessment field in this example states clear boundaries: it speaks strictly about available log sources. Never replace this phrasing with "credentials were definitely never copied" when collection mechanisms cannot prove that.

Live records also require protection against uncontrolled edits. If decisions or evidence change, preserve history showing who modified what and when.

## 10. Practical scenario: narrowing ERP support privileges

### Context

Atlas Support has three engineers supporting ERP. Initially, all three received administrative eligibility across all ERP hosts for deployment. Once operations stabilized, routine work consists solely of checking service status and reading logs.

The review uncovers:

- One engineer moved to a different project.
- The remaining two engineers still need support access, yet their entitlement covers database servers as well.
- One administrative session remains open from before the review began.
- One target account remains in a local administrators group even though the corresponding PAM group was modified.
- Support records show a password-viewing exception granted during deployment.

### Analysis and decisions

For the departed engineer, confirm identity and status with the sponsor and decide to revoke. Revocation covers eligibility, active grants, and all access methods tied to that individual.

For the remaining two engineers, transition to diagnostic entitlements on the two application servers. Do not retain database admin privileges merely for convenience on hypothetical future tasks; out-of-scope work will require separate requests.

Inspect the open session and terminate or re-establish it under the new privileges, per system capability. Never assume changing eligibility immediately strips privileges inside an already created session.

Handle the local administrators group membership on the target system. This demonstrates why reviewing only PAM configuration misses residual privileges.

Inspect the password-viewing exception separately. If the departed engineer could have known a still-valid credential, assess rotation, impact on consumers, and how to verify the old credential no longer works.

### Closure conditions

The review closes when:

1. The departed identity has no remaining access paths within the audited scope.
2. The remaining two engineers hold diagnostic privileges only on the exact resources.
3. The old session has been handled with evidence.
4. Excess local administrative privileges have been removed.
5. Related credentials have been handled per recorded decisions.
6. Legitimate support tasks remain executable through the new flow.

A ticket stating "removed from PAM group" does not satisfy all these conditions.

## 11. Verifying revocation: look across multiple layers

| Layer | What to verify | Conclusion NOT to infer |
|---|---|---|
| Identity | Account disabled or no longer eligible | Disabling an account always invalidates all tokens immediately |
| Eligibility | No longer able to request/activate revoked rights | Zero open grants means zero eligibility |
| Grant | Temporary rights expired or revoked | Grant expiration always kills all processes |
| Session | Related sessions terminated or controlled per decision | Group removal automatically closes all sessions |
| Vault / secrets | No secret retrieval rights; exposed secrets handled | Removing vault access erases copies of secrets |
| Target systems | Roles, groups, keys, tokens, and accounts match expected state | PAM config fully reflects local rights |
| Network path | Unauthorized routes blocked | Blocking VPN suffices to invalidate all credentials |

Verification depth should match the decision and architecture. Not every product has every layer above; identify which layers actually exist in your access paths.

Revocations can propagate asynchronously across systems. Records must distinguish when a request was sent, when an enforcement point confirmed it, and when outcomes were verified. If a change is still syncing, status must reflect that.

## 12. Handling missing data and exceptions

### 12.1. Valid need but missing logs

You cannot conclude past activity was appropriate without data to inspect. Current need may be assessed, while explicitly documenting what usage could not be verified.

Follow-up actions include adding log collection, tightening durations and scope, requiring per-instance approvals, or increasing monitoring during remediation. Retaining privileges requires an accountable decision; never automatically flip to "review passed".

### 12.2. Unused but designated as standby access

Inspect the standby scenario, accountable owner, activation controls, and controlled testing approach. Bounded eligibility may be retained if need is confirmed, rather than keeping standing admin privileges.

If privileges are kept merely because "might need it someday" without scenarios or owners, that justification is insufficient for recertification.

### 12.3. Vendor uses a shared account

A shared account obscures individual accountability and per-person revocation. Identify paths to migrate to individual identities via PAM and bind operators to sessions over target accounts.

During transition, know at minimum who is allowed to use it, who used it, when, how credentials are controlled, and how departures are handled. Session recordings alone do not eliminate all limits of shared accounts.

### 12.4. Unlisted subcontractor

Verify whether contract scope and access policy permit that party. Require individual identification, an internal sponsor, and appropriate approval before retaining privileges.

Never treat users as valid simply because their email shares the vendor's domain or another engineer vouched for them.

### 12.5. Cannot revoke immediately due to service impact

Document dependencies, projected impact, migration timeline, and compensating controls—for example, temporarily tightening resources and access windows, requiring live monitoring, or scheduling verified credential replacement.

Exceptions need expiration dates and accountable owners. Once expired without remediation, route to follow-up escalation rather than silently extending.

## 13. Metrics for tracking effectiveness

Metrics should measure both decision making and execution. A review completed rapidly without removing excess rights fails to deliver the desired result.

| Metric | Interpretation | Note |
|---|---|---|
| Inventory coverage rate | Privileges included in review vs. defined scope | Denominator must include non-PAM sources where applicable |
| On-time decision rate | Privileges decided before deadline | Does not yet show changes took effect |
| Verified execution rate | Change decisions backed by completion evidence | Do not compute solely from closed tickets |
| Sponsorless privileges | Privileges lacking an internal accountable owner | Track aging and risk level |
| Revocation latency | From decision or trigger event to verified effect | Define start timestamp consistently |
| Overdue exceptions | Expired exceptions still unresolved | Distinguish new exceptions from extended ones |
| Target-side residual privileges | Unintended rights found during reconciliation | May indicate incomplete inventory or revocation flows |
| Missing-evidence rate | Privileges lacking logs or metadata to evaluate | Do not interpret as unauthorized activity count |

Never treat "number of revoked privileges" as the sole measure of review quality. A well-managed scope may require few revocations. Conversely, a review finding zero issues amid incomplete data is not proof of strong control.

## 14. Common flaws and improvements

**Certifying by vendor name.** This ignores differences across individuals and environments. Decide at the level of scoped identities and entitlements.

**Checking only account status.** An active account does not reveal effective privileges; a locked account does not prove all sessions and credentials are dead. Reconcile across access-enabling layers.

**Deciding everything from last login.** Recent activity may be illegitimate, while standby rights may sit unused. Combine business need, privileges, and evidence.

**Bulk approving without justification.** Reviewers cannot be held accountable without seeing resources, privileges, and changes since the last cycle. Present sufficient data for specific decisions.

**Revoking in PAM while forgetting targets.** Inspect local roles, groups, keys, tokens, and related access paths.

**Closing tickets when change commands succeed.** Read back state and verify outcomes at enforcement points; a sent request does not equal effective enforcement.

**Keeping open-ended exceptions.** Require expiration dates, risk acceptors, compensating controls, and remediation schedules.

**Attaching secrets or excessive session data.** Use access-controlled evidence references and retain only data necessary for decisions.

## 15. Practice exercise

### Scenario

A vendor has four engineers supporting the payment system. Initial inventory reveals:

- Engineer A remains under contract but only needs to read logs.
- Engineer B left the support team last week.
- Engineer C holds JIT admin eligibility with no active grants.
- Engineer D had a valid incident ticket, yet the session ran past the approved window.
- A shared SSH key remains trusted on two target hosts.
- PAM logs are complete, but local account states on one host have not been collected.

Determine decisions for each item and list required evidence before closure.

### Analysis guidance

For A, compare log-reading tasks against effective privileges. If broad admin rights exist, propose narrowing scope and verify permitted tasks post-change.

For B, verify the departure event and revoke related access paths. Assess credentials B could have known, including the shared SSH key if within B's reach.

For C, review eligibility even without active grants. Confirm business need, target scope, approval conditions, and expiration date. Never mark "no access" based solely on current grant lists.

For D, clarify whether work remains ongoing and whether a valid extension was approved. Handle the session per decision and risk; the original ticket does not implicitly extend all terms.

For the shared SSH key, identify everyone potentially holding the private key, where the key is trusted, and operational dependencies. Plan replacement or removal, then verify state on both hosts.

For the host missing local data, keep the unverified item explicitly open. Do not close the entire scope as though inventory were complete. Complete independent verified items while tracking the missing piece.

### Self-check questions

1. Why doesn't "no open sessions" prove a vendor holds no remaining privileges?
2. When must entitlement removal pair with credential rotation?
3. What data must a decision maker see before retaining privileges?
4. How do you distinguish a revocation decision from effective revocation?
5. If snapshot data is stale, what must happen before closing a review?
6. Why do service accounts require a separate review unit?
7. Which components must a time-bound exception contain?
8. What evidence proves target-side privileges match approved scope?

Vendor access review is complete when every in-scope privilege has an accountable decision, required changes have executed, and outcomes are verified. Its value lies in sustaining access for the right person, right task, right scope, and right duration throughout the vendor lifecycle.
