# Right Context in IAM: Making Access Decisions Based on Real-Time Conditions

In Identity and Access Management (**IAM**), the **"right context"** goal ensures that allowing or denying a request depends on **real, sufficiently trustworthy, and currently valid conditions** at access time. The same employee, holding the same permission and targeting the same resource, may be allowed to proceed in one situation yet face step-up authentication or denial in another.

For example, a finance employee with a role to view payroll reports may open the report from a managed device when their session meets the required assurance level. If that account suddenly signs in from a new browser on an unverified device, an appropriate decision could be **requiring step-up authentication**, **limiting functionality**, or **denying access**, depending on sensitivity and policy. Paper permissions did not change, yet the **request context** did.

Within the **Joiner–Mover–Leaver (JML)** identity lifecycle model, context connects HR status, IdP, SSO, SCIM, RBAC/ABAC, device posture, risk levels, service accounts, and auditing. The objective is reducing inappropriate access and **residual access** while keeping legitimate work moving smoothly.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain **right context** and distinguish it from **right person**, **right access**, **right resource**, and **right time**.
2. Categorize context signals: **identity**, **authentication/session**, **device**, **network**, **location**, **risk**, **data**, **business**, and **time**.
3. Distinguish **trusted signals**, **heuristic/inferred signals**, and **client-asserted data**.
4. Design **Conditional Access**, **Adaptive Authentication**, and **Step-up Authentication** policies using RBAC and ABAC.
5. Structure context checks prior to login, on API calls, and when state changes mid-session.
6. Recognize limitations of IP addresses, geolocation, User-Agent strings, managed devices, MFA, and risk scoring.
7. Apply context across JML, JIT privileges, privileged access, and workload identities.
8. Build test cases, audit records, and metrics to track decision quality.

## 2. Where Does "Right Context" Fit in an IAM Decision?

Suppose Minh is a tenant A employee holding `invoice:approve` with a 50M VND limit. Minh submits a request to approve a 35M invoice in tenant A. The system must also answer:

- Did Minh sign in using an authentication method meeting the assurance level required for approval?
- Does the current device meet security requirements, and is that posture evidence still fresh?
- Are HR status and permissions fetched from sufficiently up-to-date data?
- Is this a normal shift action or an anomalous request requiring further verification?
- Does the invoice trigger separation of duties (creators cannot self-approve)?
- What happens if the application cannot reach the risk signal provider, and what does policy require in that case?

These factors shape the decision **even when identity and role remain unchanged**.

| IAM Goal | Core Question | Control Example |
| --- | --- | --- |
| **Right person** | Does the requesting subject have a valid identity? | Identity proofing, token validation, HR status. |
| **Right access** | What actions may the subject perform? | Permissions, roles, entitlements, business limits. |
| **Right resource** | On which specific objects is the action allowed? | Tenant, owner, project, classification, relationships. |
| **Right time** | Are permissions and relationships valid when requested? | Start/end dates, JIT, session and entitlement lifetimes. |
| **Right context** | Are current conditions trustworthy and aligned with action risk? | MFA level, device posture, risk signals, business constraints. |

These criteria overlap somewhat. For example, **time** is both a standalone goal and an attribute within ABAC context. What must stay clear is that every decision is evaluated **at the right time with trustworthy context data**, not inferred from a single weak indicator.

## 3. What Makes Up Context?

Context is more than IP location. Multiple signal layers participate, each with different trustworthiness and volatility.

| Signal Group | Examples | What Must Be Verified? |
| --- | --- | --- |
| **Identity and relationship** | `subjectId`, `employmentStatus`, contract type, manager, tenant | Authoritative source, update timestamp, active relationship. |
| **Permissions and roles** | Roles, groups, scopes, JIT approvals, limits | Role/entitlement source, validity, current authorization. |
| **Authentication / session** | MFA type, last auth timestamp, method strength, session revocation status | Evidence from IdP or trusted auth system. |
| **Device** | Managed device, disk encryption, compliance status, endpoint evidence | Ability to bind device to session and signal freshness. |
| **Network** | Source IP, trusted proxy, corporate network, VPN/ZTNA | True observed IP at ingress, network trust boundaries. |
| **Location** | Geographic region inferred from IP, declared work location | Geolocation inaccuracy, VPN, NAT, roaming, missing data. |
| **Risk** | Anomalous login signal, new device, leaked-credential alert | Detection source, confidence, signal TTL, response path. |
| **Resource** | Classification, project status, tenant, data type | Attributes from trusted resource store, never request body. |
| **Business** | On-call shift, incident ticket, approval workflow, payment limits | Valid business basis and immutability during action. |
| **Time** | Current timestamp, session age, entitlement expiry | Trusted clock, timezone, validity boundaries. |

Sound policy considers **which signals are truly necessary** for a given action. Reading public docs rarely requires a managed device; bulk-exporting customer data or altering payout details warrants stricter context verification.

### 3.1. Context Is Dynamic

A single login session can pass through multiple states:

1. User logs in from a managed laptop: **initial context passes**.
2. Security marks the device non-compliant: **context changes**.
3. User still holds an older access token: **context inside the token may be stale**.
4. API receives a sensitive request: must evaluate current context against active policy and required freshness.

Thus, checking context **only once at login** is often insufficient for high-risk resources and actions.

## 4. Distinguishing Trusted Data from Client-Asserted Data

One of the severest flaws is letting an application rely on context signals that the caller can alter.

HTTP example:

```http
POST /api/finance/approve
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "invoiceId": "INV-104",
  "tenantId": "tenant-A",
  "deviceTrusted": true,
  "riskLevel": "LOW",
  "role": "FINANCE_APPROVER"
}
```

The values `deviceTrusted`, `riskLevel`, `role`, and `tenantId` in the body **cannot be treated as evidence** because the client controls them. The backend must derive them from trusted sources:

| Needed Field | Source to Consult |
| --- | --- |
| Subject ID, issuer, auth time | Properly verified token and session store. |
| Permissions, roles, tenant membership | Directory/IdP or authoritative entitlement store. |
| Invoice tenant | Trusted business database queried by invoice ID. |
| Device posture | Device/endpoint management system and session-binding proof. |
| Risk level | Authorized risk engine, with timestamp and confidence. |
| Decision timestamp | Server system clock under synchronized time policy. |

**Note:** naming a field "trusted" does not make it trustworthy. Verify **who generated the data, how it arrived, whether it could be forged, whether it is fresh, and whether it binds to the right subject/session/device**.

### 4.1. Proxy and API Gateway Trust Boundaries

Source IP may be forwarded via headers like `X-Forwarded-For`. If the backend trusts this header from arbitrary clients without validating trusted proxies, callers can spoof their IP.

Approach:

- Trust network headers only when set or normalized by a properly configured **trusted proxy/load balancer**.
- Define the trusted proxy list and extraction rules across multiple hops.
- Block direct backend traffic that bypasses the gateway verification layer.
- Test multi-tier proxy/NAT/CDN configurations.

Similarly, a "compliant" device flag is meaningful only with **valid, fresh evidence** from device management—not an arbitrary HTTP header string.

## 5. Context Evaluation Flow in an IAM Architecture

In enterprise architectures, signals originate from multiple sources:

- **HRIS / contractor management:** employment status and work relationships.
- **IdP:** identity, authentication, sign-in policies, and session metadata.
- **SSO:** brings users into apps via federated authentication flows.
- **SCIM or provisioning APIs:** sync accounts, groups, and attributes; do not evaluate per-request context.
- **Device management / endpoint security:** management and compliance posture.
- **Risk engine / SIEM:** signals contributing to risk assessments.
- **Business systems:** resource owner, tenant, limits, document version, incident tickets.
- **Application / API:** enforces decisions and records outcomes.

```mermaid
flowchart LR
    HR[HRIS / Contractor Source] --> CONTEXT[Context Aggregator]
    IDP[IdP / Session / SSO] --> CONTEXT
    DEV[Device & Endpoint Signals] --> CONTEXT
    RISK[Risk Signals] --> CONTEXT
    BIZ[Resource / Business Data] --> CONTEXT
    REQUEST[Incoming API Request] --> PEP[Policy Enforcement Point]
    PEP --> CONTEXT
    CONTEXT --> PDP[Policy Decision Point]
    PDP -->|ALLOW| PEP
    PDP -->|DENY| PEP
    PDP -->|STEP_UP| PEP
    PEP --> AUDIT[Audit & Monitoring]
    CONTEXT --> AUDIT
```

The **PEP** (*Policy Enforcement Point*) blocks or permits execution; the **PDP** (*Policy Decision Point*) evaluates policies; attribute providers are sometimes called **PIP** (*Policy Information Point*).

This diagram shows a **logical model**. In simpler systems, several components live together inside the backend—no need to deploy a separate microservice per box. What matters is clear trust boundaries and no paths bypassing the PEP.

## 6. Conditional Access and Adaptive Authentication

### 6.1. Conditional Access

**Conditional Access** applies policies based on current conditions. Examples:

- Allow internal portal access only while identity status is active.
- Require appropriate MFA assurance when accessing HR systems.
- Restrict sensitive data exports to managed devices.
- Deny privileged requests under unacceptable risk states.
- Allow basic reads yet deny writes on non-compliant devices.

Conditions may be evaluated **at sign-in** or **at operation time** depending on architecture. Never assume IdP sign-in policies alone protect all internal APIs and data download channels.

### 6.2. Adaptive Authentication

Instead of applying identical authentication friction everywhere, systems adapt requirements to context.

Examples:

| Situation | Appropriate Response |
| --- | --- |
| Opening public info page | No authentication required. |
| Viewing standard personal info | Valid authenticated session required. |
| Changing payroll bank account | Fresh strong authentication and business validation. |
| Sign-in from unfamiliar device with elevated risk | Additional verification step or restricted access. |
| Production access under active JIT grant | Step-up authentication, approval, and scope check. |
| High-confidence account compromise signal | Deny/suspend per policy, investigate, secure recovery. |

**Step-up Authentication** prompts the user for a higher-assurance factor when needed. An initial login session may suffice to read standard pages yet fall short for transferring funds or modifying IAM policies.

### 6.3. Selecting Risk-Appropriate Outcomes

Not every anomaly requires locking an account. Possible outcomes include:

- **ALLOW:** current conditions satisfy the operation.
- **STEP_UP / CHALLENGE:** stronger verification or valid approval required.
- **LIMITED_ACCESS:** allow only low-sensitivity features.
- **DENY:** conditions unmet or explicit blocking signal present.
- **MANUAL_REVIEW:** hold sensitive request for authorized human review.

These are conceptual outcomes, **not a standard enum** across all IAM products. Real policies must specify which actions support retrying after step-up, which deny outright, and how to prevent abuse of verification prompts.

## 7. Combining RBAC, ABAC, and Context in Authorization

**RBAC** answers which role a user holds. **ABAC** evaluates subject, resource, action, and environment attributes. "Right context" is typically implemented as ABAC conditions alongside role-based permissions.

Example: a user holds `FINANCE_APPROVER` yet may approve an invoice only when:

1. Account and work relationship are `ACTIVE`.
2. User's tenant matches invoice's tenant.
3. User holds an active `invoice:approve` entitlement.
4. Approval limit covers invoice amount and invoice is pending approval.
5. Approver is not the invoice creator.
6. Session has sufficient authentication assurance and freshness for sensitive actions.
7. Device/risk context satisfies current policy.

A **descriptive policy**, not vendor-specific configuration:

```text
PERMIT invoice.approve IF
    subject.status == ACTIVE
    AND subject.hasRole("FINANCE_APPROVER")
    AND subject.tenantId == invoice.tenantId
    AND entitlement.isEffectiveAt(trustedNow)
    AND invoice.status == PENDING
    AND invoice.amount <= subject.approvalLimit
    AND invoice.createdBy != subject.id
    AND session.assurance >= policy.requiredAssurance
    AND session.recentAuthentication == true
    AND device.status == COMPLIANT
    AND risk.assessment == ACCEPTABLE

IF only session assurance is insufficient:
    REQUIRE_STEP_UP

OTHERWISE:
    DENY
```

In practice, define evaluation order and **which conditions are remediable via step-up**. For instance, step-up authentication cannot fix a tenant mismatch or missing permission. Nor can users self-modify `device.status` or `risk.assessment` to satisfy conditions.

### 7.1. Never Use Low Risk to Bypass Hard Permissions

Policy must never treat `risk=LOW` as a reason to skip permission or tenant checks. **Favorable context only constrains already-valid access**, unless a formal workflow grants new justified, time-bounded, audited access.

Conversely, high privilege does not create trusted context: IAM administrators may still require step-up authentication, compliant devices, and approvals for sensitive tasks.

## 8. Context Across Joiner–Mover–Leaver

### 8.1. Joiner – Establishing Initial Trusted Context

When newcomers join, authoritative status and attributes drive identity and role provisioning. Simultaneously, the organization establishes **access assurance signals**:

1. HRIS/contractor source confirms relationship, start date, and manager.
2. IAM creates and binds a stable identity in the IdP.
3. User enrolls MFA/passkey via a verified workflow.
4. Approved devices or access mechanisms are registered where required by duties.
5. Applications receive accounts/groups via SCIM or APIs.
6. RBAC/ABAC policies define required authentication assurance, resources, and context.
7. Test access for both valid and context-deficient cases to confirm PEP enforcement.

**Example:** a new finance hire receives their job role yet has not finished enrolling the required MFA factor. The account may exist, but sensitive apps must deny or require enrollment completion before access.

### 8.2. Mover – Updating Conditions for New Roles and Duties

When changing departments or roles, a user may shift from routine support to production administration. Beyond **removing old access and granting new access**, the system must re-evaluate context:

- What authentication assurance does the new role require?
- Is the old device permitted to access the new department's data?
- Are endpoint management, certifications, or new training required?
- Are shift, project, or JIT approval constraints needed?
- Do existing tokens, sessions, and policy caches carry outdated context?
- Have legacy ACLs, groups, and credentials been revoked?

**Scenario:** Hoa transfers from customer support to infrastructure operations. Simply adding `PROD_OPERATOR` while skipping device, MFA, and approval conditions allows the new role to be exercised from an old session meant only for low-sensitivity support tasks.

### 8.3. Leaver – Valid Context Ends with the Relationship

When an employee leaves, a contract expires, or a relationship is suspended, status from the authoritative source becomes a **hard blocking condition**. Systems must cease permitting access per policy even if:

- Tokens have unexpired `exp` claims.
- Application sessions were established earlier.
- The device is still marked compliant.
- Roles remain in tokens or caches.
- SCIM sent a deactivation call not yet confirmed by the app.
- Independent API keys/PATs exist outside the IdP.

This is why JML status signals must be **synced and reconciled** across real access paths. A "secure" device or "trusted" location cannot rehabilitate a terminated identity.

### 8.4. Contractors and External Users

External users may access via federated identities from partner IdPs. Status sources, MFA assurance, devices, and contract scope can differ from internal employees.

Before accepting claims from external IdPs, define:

- Which federation relationships does the organization trust?
- Which claims are permitted for authorization?
- Does authentication assurance meet internal policy?
- Who is the sponsor/owner and when does access expire?
- Can local access be revoked even while the partner IdP session remains active?

Never assume two IdPs share identical claim names or assurance level definitions.

## 9. Network and Location Context: Useful Signals with Limits

### 9.1. IP and Location Do Not Prove Identity

IP addresses change across VPNs, NAT, mobile carriers, proxies, CGNAT, and public hotspots. IP geolocation has inaccuracies and need not match physical location. Therefore:

- A corporate-network IP **does not by itself prove** an authorized user sent the request.
- An unfamiliar IP **does not by itself prove** account takeover.
- IP location should be one input among multiple signals where policy warrants it.
- For anomalies, also assess authentication, device, HR status, resource, and session history.

For instance, a traveling engineer may use a cellular carrier exiting in another region. Automatically locking accounts on every IP change causes disruption without proportional risk reduction.

### 9.2. "Internal Network" Is Not Implicitly Trusted

Under Zero Trust, network location alone cannot authorize access. A host inside a VPN may be compromised, or a valid account may run on an unapproved device.

Defense should layer identity, device, resource policy, authentication, relationships, and current context. Constrain VPN/network access while continuing backend/API enforcement.

### 9.3. Unusual Locations and "Impossible Travel"

Two logins from distant regions within an implausibly short window can indicate risk. Yet corporate VPNs, proxies, mobile networks, and background sync can generate false positives. Risk evaluations should include **confidence levels**, timing evidence, and exception handling rather than treating alerts as automatic convictions.

## 10. Device Context: Health, Provenance, and Freshness

A device marked managed at `T0` is not guaranteed compliant at `T1`. Consider:

- Which management inventory covers the device?
- Is there proof binding the session/token to that device?
- Which system attests compliance state?
- When was posture last updated, and what is the maximum acceptable TTL?
- If a device becomes non-compliant, how quickly do API decisions reflect it?
- What happens if the posture source is unavailable?

### 10.1. Managed Does Not Mean Compromised-Proof

A managed device may be properly configured yet still compromised. Device management should therefore act as a **risk-reducing condition**, not a substitute for user authentication, permission checks, or anomaly detection.

Highly sensitive actions may combine managed devices, phishing-resistant auth, fresh sessions, and JIT privileges. Routine actions may apply lighter conditions per policy.

### 10.2. BYOD and Restricted Access

For personal devices (*Bring Your Own Device – BYOD*), an organization may permit limited functionality—e.g., viewing announcements without downloading sensitive attachments. Policy must be enforced **at the application and real data channels**, not merely by hiding download buttons in the UI.

### 10.3. Missing or Stale Context Data

If the backend lacks current device posture, **never default to `COMPLIANT`**. Responses depend on policy, such as:

- Denying privileged actions or confidential exports.
- Allowing clearly bounded low-risk features.
- Requiring re-verification or switching to an eligible device.
- Logging alerts and reasons for operations follow-up.

Distinguish "data unavailable" from "confirmed non-compliant"; both may deny access, yet user guidance and remediation steps differ.

## 11. Session Age, Step-Up Auth, and Mid-Session Context Shifts

### 11.1. One Morning SSO Does Not Cover All Actions All Day

SSO establishes an initial sign-in session. Yet a morning session may be inadequate for a sensitive evening action, particularly when:

- The user just changed roles or had permissions revoked.
- The device lost compliance posture.
- Risk levels rose.
- The operation demands *fresh authentication*.
- The session/token was revoked or expired.

Systems must define **when to re-evaluate** and how IdP and applications coordinate step-up prompts.

### 11.2. Claims in Tokens Are Not "Live" State

An access token may carry roles, tenant, auth timestamp, or assurance claims. These reflect **state at issuance time** and issuer configuration. If roles or device posture change afterward, old token claims may be stale.

Risk-proportionate mitigations:

1. Bound token lifetimes appropriately.
2. For sensitive actions, verify current permissions/context on the backend or policy service.
3. Implement session/token revocation aligned with system capabilities.
4. Trigger cache invalidation on JML, revocation, and device non-compliance events.
5. Track latency from change event until enforcement points deny requests.

**Do not assume:** locking an IdP account immediately invalidates every access token validated offline by other applications.

### 11.3. Bind Step-Up to the Specific Action

When stronger authentication is required, bind the step-up result to the **subject, session, and valid purpose**, with an appropriate expiration. Never let step-up for a minor action unlock all administrative functions.

For example, stepping up to update payroll banking details does not authorize changing IAM policies or approving out-of-scope transactions. **Permissions and business rules must still be checked independently.**

### 11.4. Long-Running Tasks, WebSockets, and Background Jobs

A task accepted at creation time may run after context shifts. Define:

- When must permissions and device conditions be re-checked?
- If the subject is suspended while queued, should the job cancel?
- If a job represents an independent business authorization, what scope and TTL govern that snapshot?
- For WebSockets or streams, can the channel close or reject further operations when conditions change?
- Does the background worker act with scoped caller identity or overly broad service privileges?

This is the **time-of-check/time-of-use (TOCTOU)** challenge. No single rule suits every workflow; state clear policies and enforce them consistently at effective boundaries.

## 12. Backend Context Policy Design Example

Consider a customer data platform. A user holds `CUSTOMER_ANALYST` and requests an export containing sensitive data. The backend must verify **identity, permissions, resource, and context** before queuing the export job.

**Pseudocode** example, framework-agnostic:

```text
function requestSensitiveExport(accessToken, datasetId):
    principal = verifyToken(
        accessToken,
        expectedIssuer,
        expectedAudience,
        allowedAlgorithms
    )

    subject = directory.loadSubject(principal.subject)
    dataset = resourceStore.loadDataset(datasetId)
    session = trustedSessionStore.load(principal.sessionId)
    device = trustedDeviceService.assess(session.deviceBinding)
    risk = riskService.assess(principal.subject, session.id)
    now = trustedClock.now()

    if subject is null OR dataset is null:
        DENY
    if subject.status != ACTIVE:
        DENY
    if subject.tenantId != dataset.tenantId:
        DENY
    if not policy.hasPermission(subject, "dataset:export", dataset):
        DENY

    if session.recentStrongAuthentication is insufficient:
        REQUIRE_STEP_UP

    if device.dataMissingOrTooOld:
        DENY_OR_LIMIT_AS_POLICY_REQUIRES
    if not device.compliant:
        DENY

    if risk.highConfidenceCompromiseSignal:
        DENY_AND_ALERT

    authorization = issueScopedExportAuthorization(
        subjectId = subject.id,
        datasetId = dataset.id,
        expiresAt = now + shortLifetime,
        policyVersion = policy.currentVersion
    )

    audit(subject.id, dataset.id, "EXPORT_REQUESTED", authorization.id)
    queueExport(authorization)
```

Key takeaways:

- Client inputs **never directly determine** role, risk, tenant, or device posture.
- `verifyToken` checks issuer, audience, signature, expiry, and required bindings.
- The API loads the real resource and enforces **object-level authorization**.
- When step-up is needed, do not execute the export before verified step-up completion.
- The export job carries a **narrowly scoped authorization**, not default worker admin rights.
- Policy must specify re-check or cancellation conditions when the job executes.
- Systems must log denied decisions and critical signal-retrieval failures without leaking sensitive data.

### 12.1. Policy Outputs Need Not Be Strictly Boolean

An extended decision structure might look like:

```json
{
  "decision": "STEP_UP",
  "subjectId": "P-2048",
  "action": "dataset:export",
  "resourceId": "DATASET-31",
  "policyId": "export-sensitive-v4",
  "requirements": [
    "RECENT_STRONG_AUTHENTICATION",
    "DEVICE_COMPLIANCE_VERIFIED"
  ],
  "evaluatedAt": "2026-11-23T08:00:00Z"
}
```

This structure is **illustrative**. Production systems must enforce `STEP_UP` semantics server-side and never accept client-submitted `decision` values. Results should include policy version and reason codes for auditing while avoiding disclosing sensitive detection internals to unauthorized users.

## 13. Context for Service Accounts and Workload Identities

"Right context" is not just for humans. For workloads, more meaningful signals than IP or geolocation include:

- In which **namespace, cluster, project, or environment** is the workload running?
- Was the service identity issued by a trusted mechanism (e.g., workload identity federation, mTLS identity)?
- Does the artifact/instance belong to an approved deployment pipeline?
- Is access bound to **purpose, resource, and duration**?
- Are credentials short-lived or long-lived shared secrets?
- Do the workload's owner and owning application still exist?

For example, `billing-exporter-prod` may write to the production reporting bucket. A process in test claiming `serviceName=billing-exporter-prod` must never inherit that access. Use workload identities issued by trusted mechanisms and verify audience, namespace, environment, or equivalent bindings.

### 13.1. Environment-Aware Workload Policy

```text
PERMIT secret.read IF
    workload.identity is verified
    AND workload.environment == "production"
    AND workload.application == "billing-exporter"
    AND secret.namespace == "billing"
    AND secret.purpose == "report-export"
    AND credential.isValidNow
    AND serviceOwner.isActive
OTHERWISE DENY
```

These conditions are illustrative. Clearly define how `serviceOwner.isActive` is verified so legitimate owner changes do not cause unintended outages. The aim remains **accountable ownership, right workload, right resource, and right context**.

### 13.2. Owner Leaver Events and Non-Human Context

When a service account's owner leaves the organization, live workloads do not necessarily shut down immediately. Instead, trigger an **ownership transfer or re-evaluation workflow**:

1. Confirm whether the service is still needed.
2. Transfer valid ownership.
3. Review credentials, secrets, permissions, and environment bindings.
4. Revoke unused accounts/secrets.
5. Record evidence, completion timestamps, and the new accountable owner.

This applies JML discipline to non-human identities without tying a service account's availability directly to a single employee.

## 14. Risk Signals, Scoring, and Proportionate Responses

Some systems combine signals into a risk score. However, **a risk score is not absolute truth** and must be calibrated to system context.

Example request signals:

| Signal | Cautious Interpretation |
| --- | --- |
| Never-before-seen device | Needs further verification; could be a legitimate replacement device. |
| IP in unusual location | Could be travel, VPN, or mobile carrier. |
| Phishing-resistant MFA succeeded | Raises authentication confidence; does not prove the device is malware-free. |
| HR status `TERMINATED` | Hard blocking condition regardless of normal network signals. |
| Endpoint compromise alert | Critical risk indicator; respond per security policy. |
| JIT entitlement expired | Permission no longer valid; deny privileged operation. |

Policies should **separate hard blocking conditions** (e.g., missing permission, wrong tenant, terminated relationship) from **probabilistic risk signals** (unfamiliar IP, new device). Hard blocks can never be "scored away" by signing in from a familiar network.

If scoring is used, establish model ownership, false-positive/false-negative testing, scope limits, explainability, and incident procedures. Never apply arbitrary numeric thresholds universally without real data and policy backing.

## 15. Exceptions and Operational Resilience

Overly rigid context policies can block legitimate work, especially when users replace devices or risk providers experience outages. Prepare controlled exception workflows:

- **Device/MFA replacement support:** re-verify subject via an independent channel before re-issuing factors.
- **Break-glass emergency access:** accountable owner, justification, time limit, alerts, and post-audit.
- **Device disconnected from posture source:** explicitly define which functions run in degraded mode.
- **Risk or IdP outages:** distinguish sensitive operations that must fail closed from low-risk operations allowed under approved fallback controls.
- **Partner SSO federation outage:** maintain contact/recovery paths without falling back to unverified app-asserted claims.

Never treat exceptions as permanent bypasses. Every exception needs **justification, scope, expiration, approver, and usage logs**.

### 15.1. Failures When Fetching Context

A major risk is **failing open**: when device posture fails to load, defaulting to `COMPLIANT` to avoid user friction. This opens a path for policy-violating access.

For sensitive actions, the safe path is denying or holding requests until trusted signals return. For lower-risk functions, pre-approved limited modes may apply. Log **signal source unavailability** accurately rather than falsely claiming the user violated policy.

## 16. Privacy, Transparency, and Context Data Minimization

Context may involve IPs, device identifiers, location, sign-in history, and behavioral signals. Over-collection increases privacy risk and governance overhead.

Responsible design requires:

1. **Collect only signals required for defined security purposes.** For example, precise GPS coordinates are unnecessary to authorize reading low-sensitivity pages.
2. **Restrict secondary data reuse.** Access-control context signals should not automatically be repurposed for employee productivity surveillance.
3. **Bound retention and access.** Logs holding IPs or device IDs need access controls and policy-driven retention.
4. **Minimize log payloads.** Never log tokens, passwords, secrets, full documents, or unnecessary sensitive data.
5. **Provide actionable user explanations.** E.g., "device does not meet requirements" without exposing internal fraud-detection algorithms.
6. **Measure inaccuracy impact.** Location/network signals can misclassify and block valid work; maintain support channels and quality checks.

Specific legal requirements vary by jurisdiction and organization. Technically, IAM policies should follow **data minimization and purpose limitation**.

## 17. Testing "Right Context" with a Scenario Matrix

Testing only with valid-role accounts misses critical risks. Vary individual signals independently and check the resulting decision.

| Case | Subject / Access / Resource | Context | Expected Outcome (Example Policy) |
| --- | --- | --- | --- |
| Employee viewing standard doc | Valid | Valid session | **ALLOW**. |
| Employee exporting sensitive data | Valid | Lacks recent strong auth | **STEP_UP** before export. |
| Production admin role | Valid | JIT grant expired | **DENY** despite successful MFA. |
| Tenant A user | Holds `invoice:read` | Requests tenant B invoice | **DENY** even on compliant device. |
| `TERMINATED` employee | Unexpired old token | Familiar network and device | **DENY** per relationship status. |
| Login from new IP | Valid | Verified device, strong MFA | Additional check; do not auto-lock on IP alone. |
| Confidential export | Valid | Device posture source temporarily down | **DENY/hold** per sensitivity policy. |
| Production workload | Valid identity | Credential used in test environment | **DENY** on environment binding mismatch. |
| Department Mover | Token holds old role | Identity/role context changed | Re-verify and remove residual access. |
| Device/MFA change | Valid user | Lost old device | Verified recovery workflow; never re-issue on self-asserted info alone. |

ALLOW/STEP_UP/DENY expectations here illustrate **sample policy** and must be tailored to each real system.

### 17.1. Key Technical Tests

- **Client context spoofing:** tamper with `riskLevel`, `deviceTrusted`, `tenantId` in request bodies and headers.
- **Forwarded IP spoofing:** inject or alter `X-Forwarded-For` outside trusted proxies.
- **Cross-issuer tokens:** test tokens with matching `sub` but different issuer/audience.
- **Stale roles/claims:** remove a role in the IdP while an old token stays unexpired; verify sensitive APIs respond per policy.
- **Mid-session compliance loss:** change device posture after session creation.
- **JIT expiration:** send requests right at `validUntil` and afterward.
- **Missing context:** disconnect risk/device feeds; verify the app does not default to ALLOW.
- **Mid-session network change:** switch IPs or valid network paths; assess impact and explainability.
- **Background jobs:** alter subject status between job submission and execution.
- **Resource changes:** alter owner, tenant, or classification; ensure stale caches are not honored.
- **Service accounts:** attempt to use credentials in unauthorized namespaces/environments.
- **MFA recovery:** verify an attacker possessing public facts cannot hijack authentication factors.

### 17.2. Testing with Simulated Clocks and States

For timing thresholds or temporary grants, use a **controllable test clock** instead of sleeping for real time. Simulate transitions such as `ACTIVE → SUSPENDED → TERMINATED`, `COMPLIANT → NON_COMPLIANT`, or `LOW_RISK → HIGH_RISK` and assert PEP behavior across data versions and timestamps.

In distributed environments, also test **late events, duplicate events, out-of-order arrivals, and cache inconsistency** to surface windows where policy is not yet enforced.

## 18. Auditing and Measuring Context Quality

### 18.1. Evidence for an Access Decision

An illustrative record:

```json
{
  "decisionId": "authz-8271",
  "subjectId": "P-2048",
  "action": "invoice:approve",
  "resourceId": "INV-104",
  "tenantId": "TENANT-A",
  "decision": "STEP_UP",
  "reasonCode": "AUTHENTICATION_FRESHNESS_REQUIRED",
  "policyId": "invoice-approval-v5",
  "sessionRef": "session-hash-reference",
  "devicePosture": "COMPLIANT",
  "deviceAssessedAt": "2026-11-23T07:58:00Z",
  "riskCategory": "LOW",
  "evaluatedAt": "2026-11-23T08:00:00Z",
  "correlationId": "req-20941"
}
```

This is not a mandatory schema. Logs must omit access tokens, secrets, excessive location data, or document contents. `sessionRef` should be a safe reference, not a reusable cookie/secret. Depending on sensitivity, store **reason codes** and minimized context metadata.

### 18.2. Useful Metrics

| Metric | Meaning | Issue Surfaced |
| --- | --- | --- |
| **Decisions with all required signals rate** | Requests obtaining needed context / total in-scope requests. | Missing context feeds or integration errors. |
| **State propagation latency** | Elapsed time from effective JML/device event to PEP enforcement. | Stale caches and exposure windows. |
| **Step-up completion rate** | Step-up prompts completed validly / total step-up challenges. | User friction, authenticator issues. |
| **Missing-signal denial rate** | Requests denied due to absent/stale context feeds. | Availability and fallback behavior. |
| **Out-of-context test bypasses found** | Invalid-context scenarios succeeding in tests. | API, gateway, cache, or sync flaws. |
| **Overdue exception rate** | Expired exceptions still active. | Residual exceptional access. |
| **Verified false-positive rate** | High-risk flags later confirmed legitimate. | Signal quality and user disruption. |
| **Confirmed post-Leaver revocation rate** | Target apps confirming block within SLA / total targets. | Gap between policy and real state. |

When reporting metrics, state denominators, measurement timestamps, data freshness, action categories, and inconclusive states. "SCIM command sent" or "revoked in IdP" must never be equated with **all access paths confirmed blocked**.

## 19. Common Mistakes

| Anti-Pattern | Consequence | Improvement |
| --- | --- | --- |
| Treating corporate IP as sufficient for ALLOW | Ignores identity, device, and real resources. | Enforce full authentication/authorization server-side. |
| Trusting client-sent `deviceTrusted=true` | Clients self-elevate device posture. | Verify evidence from trusted device management. |
| Evaluating context only at SSO | Sessions/tokens stay usable after Mover/Leaver or posture loss. | Define re-check points and revocation/cache invalidation. |
| Using IP location as hard proof | Valid users locked out, or attackers bypass via VPN. | Combine multiple signals with explicit confidence. |
| Exempting admin roles from context policy | High privileges used on unfit devices/sessions. | Step-up, JIT, posture checks, and auditing. |
| Using low risk score to bypass tenant checks | Cross-tenant data exposure. | Separate hard blocking rules from risk scoring. |
| Failing open when context feeds error | Outage exposes sensitive data. | Risk-based safe degradation modes. |
| Caching claims or decisions too long | Stale permissions and context. | Appropriate TTLs, event invalidation, freshness checks. |
| Ignoring background jobs | Tasks continue after user suspension. | Scope job grants and re-check at business milestones. |
| Over-collecting location/behavior data | Privacy risks and operational cost. | Minimize data, state purpose, limit retention and log access. |
| Sharing one service credential across environments | Breaks prod/staging/dev context isolation. | Per-workload identity, scope, and environment binding. |
| Unbounded authentication exceptions | Turns emergency bypasses into standing access. | Approval, owner, expiry, alerting, and post-audit. |

## 20. Practical Scenarios

### Scenario A – Valid Employee on an Unfamiliar Device

An HR employee holds `employee:read` and is assigned to review records in tenant A. They sign in from a new personal laptop with MFA, yet lack proof the device meets company policy. They attempt to bulk-download all HR records.

**Question:** Is there sufficient basis to ALLOW? What else should be checked?

**Hint:** MFA and a valid role do not suffice for sensitive bulk exports. Check required device posture, signal freshness, dedicated export permission, tenant, and sensitivity; deny export or require an eligible device, while permitting lower-risk functions if policy allows.

### Scenario B – Signing In from Another Geographic Region

An employee switches to mobile tethering while traveling. Source IP geolocates to a neighboring country, yet the user authenticated with a passkey on a compliant device. The system plans to lock every session with an unusual IP location.

**Question:** Why is this policy flawed, and how should it improve?

**Hint:** IP geolocation can err due to VPNs, NAT, and carrier routing. Combine authentication strength, posture, HR status, and risk signals; choose step-up or proportionate verification rather than treating IP as absolute proof.

### Scenario C – API Trusts Client-Asserted Context

An application requires sending `{"deviceTrusted":true,"risk":"low"}` in the body to approve wire transfers. Any request with both fields succeeds if the caller holds the approval role.

**Question:** Where is the vulnerability?

**Hint:** The client controls context inputs without trustworthy evidence. The backend must verify device and risk via trusted sources and enforce subject, action, resource, SoD, and context together—never trusting self-asserted flags.

### Scenario D – Leaver Account Yet Compliant Device

Linh's account is marked `TERMINATED` in HRIS at 18:00. Device management still reports Linh's laptop compliant, and an access token was issued at 17:55. An API checks only token signature and device compliance, allowing an operation at 18:03.

**Question:** What control is missing?

**Hint:** Check current identity/permission status, token freshness, and session/revocation mechanisms. Healthy device context cannot override a terminated relationship; verify access paths in target apps post-revocation.

### Scenario E – Cross-Environment Workload

An automated job running in the test namespace uses a production service account credential to read production secrets. Cloud IAM permits the call.

**Question:** How do we upgrade from "right access" to "right context"?

**Hint:** Issue distinct workload identities per environment, verify identity source and namespace/project, restrict audience/resources, prefer short-lived credentials, and deny whenever workload context fails environment binding.

### Scenario F – Context Changes While a Job Is Queued

A report export request is approved at 10:00. At 10:05 the device loses compliance; the job runs at 10:20. The system still exports because checks passed at 10:00.

**Question:** Must the job be canceled?

**Hint:** Depends on business policy. If permissions and context must remain valid at execution time, re-check before exporting. If the job received an independent task authorization, bound resources, duration, and evidence—never use default admin rights to bypass conditions.

## 21. System Design Implementation Checklist

Before deploying a context-based policy, the design team should verify:

- [ ] Actions and resources requiring extra context signals are explicitly identified.
- [ ] Signals used in decisions come from **authoritative sources** with clear trust levels.
- [ ] Token claims are validated for issuer, audience, expiry, signature, and proper bindings.
- [ ] Servers do not trust client-asserted roles, tenants, posture, or risk values.
- [ ] Proxied network signals are processed strictly at trusted boundaries.
- [ ] RBAC/ABAC, resource scope, and JML status are consistently enforced.
- [ ] Step-up addresses only authentication assurance gaps, never bypassing missing permissions or hard denies.
- [ ] Policies define behavior when context is missing, stale, or unavailable.
- [ ] Mechanisms update decisions upon Mover/Leaver, compliance loss, or JIT expiration.
- [ ] Background tasks, downloads, WebSockets, and internal APIs enforce policies.
- [ ] Service accounts bind strictly to the right workload, environment, and resources.
- [ ] Exception workflows require approval, narrow scope, expiration, and post-audit.
- [ ] Logs capture enough detail to explain decisions without leaking secrets or sensitive data.
- [ ] Test suites cover stale tokens, spoofed proxies, missing state, cache errors, and mid-session context shifts.
- [ ] Metrics track propagation latency, false positives, missing signals, and residual access.

## 22. Key Takeaways

**Right context** ensures **actual conditions at access time** match the risk of the action and resource. Context encompasses identity, permissions, relationship status, session, authentication method, device, network, risk feeds, resource attributes, and business rules. Each signal is valuable only when obtained from a **trusted, sufficiently fresh source bound to the right subject**.

In JML, Joiner establishes initial conditions; Mover triggers re-evaluation of roles, devices, and assurance; Leaver terminates access regardless of favorable token or device state. **IdP/SSO** handle authentication and sessions, **SCIM** syncs accounts, **RBAC/ABAC** express permissions and conditions, and **APIs/backends** must enforce policy on real actions. Auditing and reconciliation reveal whether new context truly changed effective access.

When analyzing any request, ask: **Does this person or workload have permission for this resource, are current conditions trustworthy enough to permit the operation, and what happens if context changes right after the decision?**
