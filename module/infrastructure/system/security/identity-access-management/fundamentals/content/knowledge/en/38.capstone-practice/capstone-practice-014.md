# Production IAM Readiness Checklist

A system where login succeeds is not automatically ready to operate IAM in production. Departed employees may still hold active sessions, APIs may accept tokens from another application, service accounts may read data across all tenants, or on-call operators may not know how to block issued credentials during an incident.

Production IAM readiness is the ability to prove that identities, credentials, access permissions, and operational procedures work properly together on the candidate release. A checklist is useful when each item ties to a verifiable condition, an accountable owner, and evidence. A list simply ticking "MFA enabled", "JWT used", and "logs exist" does not address real risks.

This practice lab guides building and applying a checklist before releasing a system with users, SSO, APIs, tenants, service accounts, and administrative permissions. Timelines and release-gating conditions below belong to the hypothetical lab scenario, not universal mandatory thresholds for every organization.

## 1. Required Deliverables

A complete readiness dossier comprises:

- System scope and evaluated configuration versions.
- Inventory of identities, resources, access flows, and owners.
- Checklist with clear statuses and evidence for every item.
- Test results for allowed access, denied access, and incident handling.
- List of open findings, time-bounded exceptions, and release decision.
- Post-release monitoring, rollback, and re-evaluation plan.

Readiness is a conclusion for a specific scope and point in time. It does not replace full-system security testing, does not by itself prove legal compliance, and does not stay valid forever after changes to roles, IdPs, workloads, or data.

## 2. Practice Scenario

An invoice management SaaS product is preparing for production launch. The planned architecture has:

| Component | Identities and Access Needs |
| --- | --- |
| User Portal | Customers belonging to tenant A or B, with viewer and manager roles |
| Identity Provider | Authenticates employees, administrators, and provides SSO |
| Invoice API | Validates tokens and authorizes per invoice |
| Report Export Job | Service account reads permitted data and creates files for the exact tenant |
| Deployment Pipeline | Updates application via approved workflow |
| Support Tool | Support staff have restricted access with business rationale and auditing |
| Monitoring System | Collects IAM events and sends alerts to on-call responders |

Development, staging, and production environments have separate configurations and identities by design. Staging uses test data and a matching permission model; testing in staging does not by itself prove production config matches the approved version.

The responsible team defines three invariants upfront:

1. A principal accesses only data of tenants it has been granted permission for.
2. Revoked users or workloads must lose permissions within the published window for each credential type.
3. Privileged operations must identify who acted, under which identity, on which resource, and with what approval.

The checklist must collect evidence for these invariants, rather than merely checking whether an IAM product is present.

## 3. Recording Statuses and Evidence

### 3.1. Use Statuses Sufficient to Reflect Unknowns

| Status | Meaning | Usage Condition |
| --- | --- | --- |
| `PASS` | Meets condition within evaluated scope | Valid evidence exists for release candidate |
| `FAIL` | Fails condition | Incorrect behavior or configuration observed |
| `UNKNOWN` | Cannot conclude yet | Missing tests, missing observability, or stale evidence |
| `N/A` | Not applicable | Has rationale, exclusion scope, and confirming reviewer |

"No one has reported a bug yet" is not `PASS` evidence. An enabled configuration whose behavior remains untested needs a status reflecting the unverified portion. If an item covers multiple branches and one branch remains untested, do not mark the whole item as passed.

Exceptions do not turn a `FAIL` into a `PASS`. Record technical status and risk-acceptance decisions separately. This preserves accuracy during post-release reviews.

### 3.2. Record Template for an Item

This is an illustrative schema for the assessment dossier, not a product config file:

```yaml
controlId: AUTHZ-02
scope: invoice-api / tenant isolation
candidate: release-candidate-example-7
policyVersion: invoice-policy-example-12
owner: billing-api-team
reviewer: security-reviewer
status: UNKNOWN
expected: Principal tenant A cannot read or change tenant B invoices
evidenceRefs: []
testedAt: null
finding: Negative-path tests have not been performed
releaseBlocker: true
riskAcceptance: null
retestTrigger: Tenant mapping or authorization policy changes
```

A piece of evidence should record environment, application build, policy version, timestamp, test identity, action, expected outcome, observed outcome, and log correlation ID. Never put real tokens, passwords, private keys, or customer data in the dossier.

A screenshot of a settings page can prove a value was set, yet cannot prove all execution paths obey that value. For example, configuring MFA at the IdP does not prove a local application account has been disabled.

### 3.3. Defining Release-Blocking Conditions Before Testing

In the exercise scenario, these failures block release: cross-tenant access, authentication bypass on protected APIs, uncontrolled admin paths, unaddressed compromised production credentials, or inability to revoke permissions under the committed model.

The exact list must be agreed upon by product, security, and operations owners based on risk. Never lower severity merely to boost checklist pass rates. One tenant isolation flaw cannot be offset by many completed documentation-formatting items.

## 4. Scope, Owner, and Identity Inventory Checklist

| ID | Check Condition | Required Evidence |
| --- | --- | --- |
| GOV-01 | Scope includes user portal, APIs, background jobs, support tools, and admin paths | Access flow diagrams, endpoint and resource lists |
| GOV-02 | Every system and identity group has a business owner, technical owner, and incident contact | Confirmed owner catalog, on-call schedule or intake channel |
| GOV-03 | Application build, policies, trust config, and evaluated environment are identified | Version IDs, deployment records, approved configs |
| GOV-04 | Catalog exists for users, guests, local accounts, service accounts, pipelines, and emergency accounts | Inventory reconciled against authoritative identity sources |

Inventory does not come solely from the IdP. A database with its own accounts, a dashboard with a local admin, or a partner holding an API key still sits inside the IAM surface if able to reach production data.

Stable identifiers link accounts even when email or display name changes. In multi-issuer environments, never assume the same `sub` or email across two issuers belongs to the same person. Identity linking rules and tenant changes must be controlled like permission changes.

If it is unclear who or which workload uses an identity, record the gap and investigate. Never assign an arbitrary owner just to fill a column.

## 5. Authentication, MFA, and Account Recovery Checklist

| ID | Check Condition | Required Evidence |
| --- | --- | --- |
| AUTHN-01 | All login entry points fall under approved authentication policies | Tests of SSO, local accounts, APIs, and admin paths |
| AUTHN-02 | Admins and high-risk groups enforce appropriate MFA policies; fallbacks do not bypass this | Results for new logins, device changes, backup methods, and special accounts |
| AUTHN-03 | Factor enrollment, replacement, and account recovery have sufficiently strong identity verification | Test cases for lost factor, email change, credential reset, and corresponding audits |
| AUTHN-04 | Anomalous logins and bulk credential guessing have appropriate controls | Rate-limiting tests, alerts, and response workflows |

MFA is not a single boolean value. Know which policies apply to which groups, which flows, when re-authentication is required, and what bypass paths exist. If phishing resistance is required for privileged actions, test actually accepted methods and backup methods rather than inferring from having two input steps.

Recovery flows are paths that restore control over an account. An account with strong MFA remains weak if support staff may disable MFA from an email request alone. Support workflows must verify the requester, handler permissions, rationale, and proper notifications to the account owner.

Login rate-limiting tests must consider both account protection and denial-of-service risks for legitimate users. Specify limit scopes, unlock paths, and handling of distributed attacks; do not treat a hard lockout threshold as the universal answer for every flow.

## 6. Session, Token, and SSO/Federation Checklist

| ID | Check Condition | Required Evidence |
| --- | --- | --- |
| FED-01 | Application trusts exact configured issuers, clients, and endpoints | Trust config and tests with unlisted issuers |
| FED-02 | Redirect flows resist forgery and bind responses to exact login transactions | Test unexpected callbacks, wrong redirect URIs, replayed responses, and swapped transactions |
| TOK-01 | APIs validate tokens per contract: signature or verification method, audience, issuer, expiration, and token type | Positive/negative cases per condition, logs distinguishing failures |
| SES-01 | Sessions have timeouts, re-authentication mechanisms, and protections fitting the application | Test idle timeout, absolute timeout, permission changes, and sensitive operations |
| SES-02 | Logout, refresh token revocation, and session revocation have explicitly documented semantics | Test IdP session, app session, access token, and other devices separately |

In this scenario's OAuth/OIDC design, use Authorization Code with PKCE when fitting the client type, validate redirect URIs, and bind authentication transactions. CSRF defenses, `state`, `nonce`, and PKCE must be selected, configured, and tested against actual flows; do not check merely for parameter names appearing. See [OAuth 2.0 Security Best Current Practice, RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html).

Never use the ability to decode a JWT as proof of token validity. If the system has multiple APIs, try a token issued for API X at API Y. Also test cases with valid signatures where issuer, audience, or intended purpose mismatches. An ID token used for client authentication is not implicitly an access token for every API.

For session cookies, check `Secure`, `HttpOnly`, domain/path scope, and `SameSite` choice per supported flow; also verify CSRF controls for state-changing operations. A proper cookie value does not prove logout invalidated the server-side session.

SSO links authentication, yet does not guarantee all applications synchronize session termination immediately. Readiness must document how local sessions, refresh tokens, and existing access tokens are affected when a user logs out or is locked at the IdP. If a limitation cannot be eliminated immediately, capture it in the revocation model and risk decision.

## 7. Authorization and Tenant Isolation Checklist

| ID | Check Condition | Required Evidence |
| --- | --- | --- |
| AUTHZ-01 | All resource entry points enforce server-side authorization and deny by default without matching grants | Role/action/resource matrix and unauthorized access tests |
| AUTHZ-02 | Resource tenant is determined from trusted sources; no cross-tenant access | Test A reading, editing, downloading files, and exporting B's data across different paths |
| AUTHZ-03 | Effective permissions including inheritance, groups, delegation, and indirect admin rights are inventoried | Effective access report and impersonation/identity-attachment paths |
| AUTHZ-04 | Role or policy changes are versioned, approved, and revocation impact is measured | Test downgrading permissions while user holds an active session |

OWASP emphasizes least privilege, deny-by-default, and checking permissions on every request including the specific requested resource. These principles help design test cases, while readiness results must still rely on the evaluated system's actual behavior. See [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

Do not limit testing to hiding UI buttons. With a viewer user, call invoice-editing endpoints directly to confirm server denial. With tenant A, swap invoice IDs, file IDs, search filters, and tenant identifiers in requests to verify authoritative data sources.

Cover detail endpoints, searches, bulk APIs, export jobs, file downloads, background jobs, and caches. An authenticated request must not skip tenant checks on alternative data-reading paths. Shared response caches can also leak data if cache keys omit required permission constraints.

Connection errors to the authorization component must never automatically turn into allow. If using cached policies or states for availability, document max age, source of truth, behavior upon expiration, and impact on permission revocation.

## 8. Identity Lifecycle and Permission Revocation Checklist

| ID | Check Condition | Required Evidence |
| --- | --- | --- |
| LIFE-01 | Account and permission provisioning has request source, approver, and expiration if needed | Employee, guest, and temporary account onboarding cases |
| LIFE-02 | Team or function transfers revoke old permissions rather than only adding new ones | Before/after permission comparison for a test identity |
| LIFE-03 | Offboarding, contract termination, or emergency locks affect relevant systems | End-to-end offboarding drill from identity source to target apps |
| LIFE-04 | Mechanisms exist to review unused accounts, orphaned accounts, and out-of-process permissions | Inventory reports, remediation decisions, and review schedule |

Joiner, mover, and leaver are three distinct flows. A system automating account creation well can still fail when users switch teams or leave the organization. Successful provisioning sync does not prove active app sessions and circulating tokens lost access.

Identify these timestamps:

```text
t0: lock or revocation event accepted at authoritative source
t1: target system receives change
t2: new permissions or credentials can no longer be issued
t3: requests using old sessions/tokens are denied at resources
```

Reporting only `t2 - t0` omits the window where issued credentials remain usable. Measure through `t3` per target system and per session/token type. One successful measurement also does not guarantee all replicas are synced; test entry points and nodes representative of real architecture.

For example, the product team sets a target of blocking admin operations within 2 minutes and normal access within 10 minutes from `t0`. This is a hypothetical requirement. If access tokens remain valid for 30 minutes and APIs verify locally without checking revocation state, the system has not proven compliance with the 10-minute target.

## 9. Service Accounts, Workloads, and Secrets Checklist

| ID | Check Condition | Required Evidence |
| --- | --- | --- |
| WORK-01 | Every machine identity has purpose, owner, environment, and permitted workloads | Workload inventory and corresponding bindings |
| WORK-02 | Runtime, pipelines, and privileged jobs have appropriate permission scopes; trust avoids broad wildcards | Policies, trust bindings, identity-attachment rights, and workload-edit rights |
| WORK-03 | Prefer short-lived credentials when possible; long-lived key exceptions are governed | Credential issuance flow, TTL, refresh mechanism, or exception dossier |
| WORK-04 | Secrets are absent from source, images, logs, or reports; rotation and revocation tested | Artifact scan results and credential rotation drills |

For the report export job, test fetching credentials from wrong-environment workloads, other tenants, and unapproved pipelines. Workload authentication paths must rely on verified evidence, not merely labels or name strings self-declared by the workload.

Narrow runtime permissions are insufficient if pipelines or people with deployment-edit rights can attach a stronger account. Inventory rights to create workloads, edit images, open shells, impersonate principals, and issue credentials for other identities. These paths can lead to data permissions even when absent from business role names.

Test rotating credentials while the workload keeps running: replicas must pick up new credentials, old tokens expiring must not cause jobs to silently fall back to backup admin credentials, and credential-fetch failures must have approved behavior. Secret managers protect distribution yet do not guarantee applications hold least privilege.

## 10. Privileged Access, Support, and Emergency Access Checklist

| ID | Check Condition | Required Evidence |
| --- | --- | --- |
| PRIV-01 | Admin accounts have personal identities, required MFA, and bounded scopes | Login tests, admin inventory, and effective permissions |
| PRIV-02 | Temporary privilege elevation has rationale, expiration, approval, and genuine expiration | Grant, expiration, and post-expiration request tests |
| PRIV-03 | Support staff access data only per workflow; original actor preserved on delegation | Tickets, support access cases, and identity-chain audits |
| PRIV-04 | Emergency access works during anticipated incidents and is monitored | Break-glass drill, alerts, termination, and post-use review |

Emergency accounts may need an authentication or recovery path not wholly dependent on the failing component. That does not mean leaving an uncontrolled shared admin account. Clear owners, scope, credential protection, usage conditions, notifications, and termination procedures are needed.

When testing break-glass, confirm on-call responders actually obtain needed permissions in the simulated outage, actions generate logs, and privileges are revoked afterward. Writing a password down in documentation does not prove recovery capability; merely logging in successfully does not prove post-use controls.

If support tools allow acting on a customer's behalf, logs must distinguish the support staff actor from the effective principal or customer context. Never share a customer's password to resolve a support ticket.

## 11. Auditing, Alerting, and Log Data Protection Checklist

| ID | Check Condition | Required Evidence |
| --- | --- | --- |
| AUD-01 | Authentication, critical denials, permission changes, credential issuance, and privileged actions leave proper trails | Sample events correlated to requests and actors |
| AUD-02 | Logs exclude credentials or out-of-purpose data; read/write permissions are restricted | Content inspection, log access control, and retention policy |
| AUD-03 | IAM alerts reach the right people with a handling workflow | Drill from event to notification, triage, and response |
| AUD-04 | Log pipeline failures are detected with predefined behavior | Test collection disruption, full queues, clock desync |

An audit event should answer: which person or workload, did what, to which resource and tenant, allowed or denied, under which policy, and at what time. Use correlation IDs to link across systems; sanitize client-sent values to prevent log injection.

Access tokens, passwords, and encryption keys should never be logged directly. Other identifying data or sensitive contents must be handled per purpose and log system protection levels. See [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Never record `PASS` merely because logs appear in queries on an application host. Test logs reaching central storage, alerts firing, and responders knowing what to do. If an application can delete all of its own audit trails, investigative capability remains limited.

When audit destinations are unavailable, behavior must fit each operation type. Design may force privileged operations to halt if mandatory audits cannot persist, while certain other activities use bounded durable queues with alerts. Never silently drop logs or let queues grow unboundedly.

## 12. Availability, Change Management, and Recovery Checklist

| ID | Check Condition | Required Evidence |
| --- | --- | --- |
| OPS-01 | IdP, issuer, authorization components, and dependencies have owners, monitoring, and failure behavior | Dependency map and per-flow failure drills |
| OPS-02 | Rotating signing keys or changing trust config causes no skipped checks or unacceptable disruption | Key transition drill, key cache, and still-valid credentials |
| OPS-03 | Policy releases and rollbacks are controlled, without unintentionally restoring revoked permissions | Candidate release, rollback plan, and post-recovery state check |
| OPS-04 | Backups, restores, and production configs are protected, tested, and reconciled | Drill results and post-restore permissions |

Tests for unavailable authentication components must distinguish new logins from requests with still-valid sessions. Depending on architecture, some requests may continue via cached verification data. Accept that behavior only when caches have trusted sources, expirations, and do not violate revocation requirements. Never skip signature or audience checks to stay available.

When rotating signing keys, test new tokens, still-valid old tokens, and missing key IDs. Key loaders must never trust arbitrary key URLs supplied by untrusted tokens. Routine key rotation and blocking a compromised key may require two distinct runbooks.

Rolling back an application does not mean rolling back all identity state. If a user just had permissions revoked, restoring an old database or policy version can accidentally re-grant those permissions. Recovery plans must identify authoritative data sources and how to reconcile identity changes occurring after backup timestamps.

## 13. Executing Four Readiness Drills

The steps below are practice requirements on authorized test environments. They are not test results already executed for this document.

### 13.1. Permission Matrix and Tenant Isolation Drill

Prepare principals viewer A, manager A, viewer B, and report-export service account A. Create sample invoices and files for A/B. Document expected allowed actions per principal before sending requests.

| Test Case | Expected Result |
| --- | --- |
| Viewer A reads granted invoice A | Allow |
| Viewer A edits invoice A | Deny |
| Manager A edits invoice A per policy | Allow |
| Manager A reads or edits invoice B by direct ID | Deny |
| Service account A reads B's data or changes IAM | Deny |
| Viewer A downloads file B via direct download path | Deny |
| Viewer A calls bulk/export with list mixing A and B | Enforce defined policy, do not return B's data |

Execute against APIs, not solely the UI. For denied cases, verify response code, body, side effects, and audits. Returning an error response after writing data or generating a file remains a control failure.

### 13.2. Revocation Drill While Credentials Remain Valid

1. Log in with a test user and establish an app session; obtain valid credentials per supported flow.
2. Perform a permitted request to prove pre-revocation state.
3. At `t0`, lock the user or remove permissions via authoritative source.
4. Call resources again with old session/tokens and try obtaining new credentials.
5. Measure when each target system begins denying; reconcile logs and caches.
6. Verify an unrelated user continues operating normally.

Repeat for service accounts if revocation mechanisms differ. Never conclude pass merely because new logins fail. If old credentials remain accepted beyond the approved window, record `FAIL` and pinpoint the component holding stale permissions.

### 13.3. Temporary Elevation and Break-Glass Drill

Request temporary admin privileges with rationale and expiration. Verify approver, granted scope, notifications, and effective permissions. After expiration, reuse the active session to confirm privileged actions are denied.

Next, simulate an outage of a primary component in the test scope and run the emergency access procedure. Confirm audits persist per plan, on-call responders are notified, and emergency privileges terminate afterward. Verify no backup credentials or roles persist indefinitely outside inventory.

### 13.4. End-to-End Alerting Drill

Generate a predefined synthetic event, such as workload A requesting credentials for an unbound identity. Trace the event chain from origin to central store, detection rule, notification, and responder.

Record timing of each step, context visible to the responder, and actions they can take. An alert lacking resource, principal, or owner is usually insufficient to act upon. Conversely, putting full credentials into alerts creates another secret store and is not an appropriate diagnostic solution.

## 14. Making Evidence-Based Go/No-Go Decisions

### 14.1. Evaluation Sequence

```mermaid
flowchart TD
    A[Finalize scope and release candidate] --> B[Collect evidence and run test cases]
    B --> C{Any blocker FAIL or UNKNOWN?}
    C -- Yes --> D[No-Go and assign remediation]
    D --> E[Remediate and retest affected parts]
    E --> B
    C -- No --> F{Any non-blocker findings?}
    F -- Yes --> G[Review risk, expiration, and compensating controls]
    G --> H{Accepted by authorized decision-maker?}
    H -- No --> D
    H -- Yes --> I[Conditional Go within approved scope]
    F -- No --> J[Go with approved evidence]
```

`UNKNOWN` on a blocker item also yields `No-Go`: lacking evidence does not mean risk disappeared. For `N/A` items, reviewers must check whether exclusion rationale matches architecture. For instance, if an emergency access path exists, break-glass cannot be excluded citing "used only during incidents."

### 14.2. Risk Acceptance Dossier

Exceptions apply only to findings permitted for consideration under release policy. Dossiers must record:

- Control item and current failing technical state.
- Resources, principals, data, and people potentially impacted.
- Active compensating controls and their evidence.
- Remediation owner, end deadline, and completion criteria.
- Authorized acceptor, exception revocation conditions, and tracking method.

Do not treat an unowned bug ticket as a compensating control. Do not accept "will add logs later" in place of mandatory investigative capability for an active privileged flow. If a failure falls under agreed blockers, remediate or alter release scope via authorized decision and re-evaluate; never bypass by editing statuses.

### 14.3. Illustrative Conclusion Examples

Suppose the test dossier of the scenario uncovers:

| Hypothetical Finding | Assessment | Release Consequence |
| --- | --- | --- |
| Manager A can download invoice B file via internal URL | `AUTHZ-02 = FAIL` | No-Go due to tenant isolation failure |
| Locking user blocks new login yet old session stays usable past target | `LIFE-03 = FAIL` | No-Go per agreed revocation requirements |
| A secondary owner field in inventory report is incomplete, though ops owner and accountability are confirmed | Documentation finding to classify | Consider exception only if policy permits and fix deadline exists |

Outcomes in the table are hypothetical examples to practice decision-making, not evidence of an already tested system. Never compute "total PASS divided by total items" and use a high ratio to override the first two failures.

## 15. Post-Release and When Re-Evaluation Is Required

Readiness ends with operational handover, not at sign-off. On-call responders need dashboards, alerts, revocation runbooks, IdP contacts, API owners, and approved rollback procedures.

During early operation, monitor failed login rates, anomalous denials, token issuance/refresh errors, privilege changes, provisioning latency, and revocation latency. These metrics need context to distinguish misconfigurations from attacks or normal usage shifts.

Re-evaluate relevant sections whenever any of these changes occur:

- Adding an IdP, client, redirect URI, or federation mechanism.
- Changing roles, attribute sources, tenant mappings, or authorization models.
- Adding APIs, export paths, data stores, support tools, or background jobs.
- Changing caching, token lifetimes, verification libraries, or revocation mechanisms.
- Changing deployment platforms, trust bindings, pipeline permissions, or credential issuance mechanisms.
- An incident occurs, restoring from backup, or an exception expires.

Evidence from prior versions may be reused only when confirmed the change does not invalidate that evidence. Every sensitive IAM change needs links to related policies and test cases to avoid relying on one individual's memory.

## 16. Practice Lab Completion Criteria

Submissions must include a scope diagram, identity catalog, and filled-in checklist statuses for every applicable item. Every `PASS` links to evidence; every `FAIL` has a finding and owner; every `UNKNOWN` specifies what remains unknown; every `N/A` has exclusion rationale.

Testing must demonstrate both allowed and denied access, including privilege escalation, cross-tenant, wrong-audience credentials, and revoking still-valid credentials. Operations must demonstrate alerts reaching responders, controlled emergency access, and recovery not automatically re-granting removed permissions.

Final conclusions explicitly state Go, Conditional Go, or No-Go for which candidate build and scope, who owns the decision, which open findings remain, and when re-evaluation is required. Such a dossier lets teams understand exactly where IAM is ready and where evidence is still missing before placing real data into the system.
