# What is Risk-based access? Risk-based access in the IAM identity lifecycle

An employee logs into the internal portal from a managed laptop using a passkey and accesses low-sensitivity documents. A few hours later, the same account requests an export of customer data from a new device, while the system has just detected signs of unusual token reuse. **Should the same decision be applied to both requests just because the user has the same role?**

**Risk-based access** is the approach of incorporating **contextual and point-in-time risk assessment** into decisions for authentication, session establishment, or authorizing actions on resources. Instead of only asking *"which role does the account have?"*, the system also evaluates *"who is requesting, from which device and channel, doing what on which resource, how trustworthy are the current signals, and what is the potential impact if the decision is wrong?"*. Based on that, the system can **allow, require additional verification, restrict scope, deny, or route to manual review** according to policy.

This lesson belongs to the **Risk-based access** chapter, under the direct topic **What is Risk-based access**, in the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module studies **Joiner–Mover–Leaver (JML)** identity lifecycle management, from verification, account creation, and entitlement provisioning to review and revocation upon role changes; connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing residual access.

After this lesson, learners can:

- Explain **risk-based access** and distinguish it from **RBAC, ABAC, adaptive authentication, conditional access, and Zero Trust**.
- Classify **identity, device, authentication, session, network, behavior, resource, and transaction** signals and their quality.
- Describe the **Policy Information Point (PIP) → Policy Decision Point (PDP) → Policy Enforcement Point (PEP)** architecture, along with logging points and feedback loops.
- Design **ALLOW / STEP_UP / RESTRICT / DENY / REVIEW** decisions, avoiding treating "unknown" as "low risk".
- Connect risk policies with **Joiner–Mover–Leaver, IdP/SSO/SCIM, PAM/JIT, service accounts, devices, and sessions/tokens**.
- Analyze the limitations of **risk scoring, late-arriving data, identity drift, privacy, false positives, and emergency situations**.
- Write illustrative policies, sketch execution logic, and build test scenarios, operational runbooks, metrics, and checklists.

## 1. Risk-based access: definition and goals

A traditional access decision typically relies on static conditions: an ACTIVE account, correct password, and membership in the `finance-users` group. Those conditions remain necessary, but they are insufficient in many situations.

For example, the same `customer.export` permission can carry different risks:

| Context | Request | Illustrative policy response |
| --- | --- | --- |
| ACTIVE Finance employee, compliant managed device, strong authentication, generating a report within assigned scope. | View aggregated data. | **ALLOW** if both role and resource authorization are valid. |
| Same person, personal machine without sufficient management evidence. | Download all customer data. | **RESTRICT** or **DENY** export; route through a protected access path. |
| Same person, device flagged high-risk by EDR. | Change payment configuration. | **DENY/CONTAIN** per policy and investigate incident. |
| Same person, valid machine, but lacks Finance role. | Execute `customer.export`. | **DENY** due to missing **authorization**, even if sign-in risk score is low. |
| Account is already a Leaver. | Access any internal resource. | **DENY/REVOKE** per lifecycle policy; do not use a low risk score to grant an exception. |

These responses are merely **examples of how policies can be designed**, not universal rules.

### 1.1. Primary goals

1. **Reduce unauthorized access** in contexts with anomaly indicators or weak identity evidence.
2. **Apply controls proportionate to risk**: add steps for sensitive tasks, reduce friction for clearly legitimate situations.
3. **Bring temporal changes** into decisions: Mover/Leaver users, lost devices, suspected compromised tokens, revoked roles.
4. **Reduce blast radius**: a valid login session is not implicitly permitted to perform every action.
5. **Improve investigation capability**: log reasons, signals, policy version, enforcement point, and outcomes.
6. **Improve operations** through feedback loops from incidents, false positives, and environmental changes.

### 1.2. Risk-based does not mean letting the system "guess" permissions

An engine must not **create nonexistent entitlements**, bypass SoD, or grant admin outside the process just because it judges "low risk". Risk-based access is typically an **additional condition layer** on top of a valid identity lifecycle and authorization baseline.

**Invariant:** *A user without business permission cannot become authorized merely because risk is assessed as low.*

## 2. How does risk-based access differ from RBAC, ABAC, and adaptive authentication?

| Concept | Focus | Example | Relationship to risk-based access |
| --- | --- | --- | --- |
| **RBAC (Role-Based Access Control)** | Role → permissions. | Reader role can read invoices. | Defines baseline permissions; risk adds conditions. |
| **ABAC (Attribute-Based Access Control)** | Subject, resource, action, and environment attributes. | Only view records belonging to assigned tenant, compliant machine. | Used to express many risk policies; not all ABAC uses a risk score. |
| **Risk-based access** | Assessing threat likelihood by context and action impact. | Bulk export requires device trust and step-up. | Can be implemented via ABAC, a policy engine, or product-specific mechanisms. |
| **Adaptive authentication** | Adjusting authentication requirements based on risk signals. | Require additional MFA on anomalous sign-in. | Is **one part** of risk-based access; does not cover API authorization. |
| **Conditional access** | Allow/disallow access based on conditions. | Only allow admin console from compliant devices. | May use risk signals; naming and capabilities vary by system. |
| **Zero Trust** | No implicit trust; explicit verification and limited access. | Re-evaluate identity, device, and resource. | Broader philosophy/architecture; risk-based decisions are a supporting mechanism. |
| **PAM/JIT** | Managing, activating, and bounding privileges. | Production admin requires approval and TTL. | Risk signals can affect eligibility/step-up and activation. |
| **SoD (Segregation of Duties)** | Preventing conflicting permissions/actions. | Expense creator cannot self-approve that expense. | Low risk **must not override SoD** without a valid exception. |

### 2.1. Baseline permissions and access-time conditions

~~~text
Baseline permissions (entitlement/role):
    Is the subject allowed to request the action on the resource?

Dynamic conditions (risk/context):
    At this point in time, with this device/session/auth context,
    should execution of that action be permitted?

Final decision:
    Must satisfy both baseline permissions + mandatory conditions.
~~~

Risk-based access can be viewed along the lines of **Risk-Adaptive Access Control (RAdAC)** in some architectural literature, though **its naming is not tied to a single standard protocol**. Specific implementation models depend on enterprise requirements, the policy engine, and the platform.

## 3. Where does risk live? Identity, session, resource, and action

It is necessary to distinguish **likelihood of abuse** from **impact severity if abuse occurs**.

- **Identity risk:** suspected credential exposure, signs of account takeover, abnormal factor resets.
- **Sign-in/session risk:** authentication request from a new environment, signs of abnormal session/token reuse.
- **Device risk:** device reported lost, non-compliant, high-risk EDR alert, expired/invalid certificate.
- **Network/context risk:** access channel, source address, proxy, contextual consistency; IP is not definitive identity.
- **Behavior/transaction risk:** actions abnormal relative to purpose and scope, such as repeated data exports.
- **Resource impact:** accessing a low-sensitivity dashboard and modifying IAM policies carry different consequences even with identical sign-in signals.

### 3.1. Risk score and resource sensitivity are two distinct axes

A design may combine session risk score with resource sensitivity, but it should not assume:

~~~text
riskScore = resourceSensitivity
~~~

**Resource sensitivity** can influence **control thresholds**: the same medium-risk session may be permitted to read a help page while being required to step up when opening a high-value transaction. A risk score itself is an **estimation model**, not mathematical proof that a request is definitely safe or dangerous.

### 3.2. Mistakes when relying solely on geolocation

"Sign-in from an unfamiliar country" can be a signal worth reviewing, but corporate VPNs, proxies, mobile roaming, and inaccurate Geo-IP databases exist. Do not infer **residence, physical location, or human identity** from IP alone. Use this signal together with device, session, auth factor, time, and user context.

## 4. Risk-based access architectural components

~~~mermaid
flowchart LR
    H["HRIS / JML / IGA<br/>Person, Engagement, entitlements"] --> PIP["PIP<br/>Trusted attributes + freshness"]
    D["UEM / MDM / EDR<br/>Device trust"] --> PIP
    I["IdP / MFA / SSO<br/>Auth + session signals"] --> PIP
    T["SOC / SIEM / Threat events<br/>Risk signals"] --> PIP
    R["Resource catalog<br/>Data classification + actions"] --> PIP
    PIP --> PDP["PDP<br/>Authorization + risk policy"]
    PDP --> PEP["PEP<br/>IdP / ZTNA / API / Application"]
    PEP --> APP["Protected resource / transaction"]
    PEP --> AUD["Decision / effect / session logs"]
    AUD --> SOC["Security monitoring + investigations"]
    SOC --> PIP
~~~

### 4.1. Roles of PIP, PDP, and PEP

| Component | Function | Operational questions |
| --- | --- | --- |
| **PIP (Policy Information Point)** | Supplies verified data from identity, device, risk, and resource sources. | Who owns the attribute, how fresh is it, and what is its namespace? |
| **PDP (Policy Decision Point)** | Evaluates baseline permissions, risk, resource/action, policy version, and decision. | If a source is missing, which rule takes precedence and why? |
| **PEP (Policy Enforcement Point)** | Blocks/allows requests or enforces conditions at a point able to control the action. | Are there API or app-local paths that bypass the PEP? |
| **Policy Administration** | Governs rules, owners, approvals, and policy versions. | Who has authority to change deny/step-up rules? |
| **Audit/Monitoring** | Logs signals, decisions, usage events, and detects drift. | Is there proof the resource actually enforced DENY? |

### 4.2. Enforcement points can vary

1. **At the IdP:** block sign-in or require MFA/step-up before issuing tokens.
2. **At ZTNA/proxy/gateway:** restrict connection paths based on user, device, and policy.
3. **At the API/application:** check role, object scope, and context for the actual action.
4. **At PAM/JIT:** bind risk to privilege activation and sessions.
5. **Within transactions:** revalidate at sensitive/commit steps if required by policy.

**Checking risk only at login does not adequately protect sensitive data** if the session remains active and critical actions are not re-checked by the API/PEP.

## 5. Signal groups for risk evaluation

| Group | Illustrative signals | Possible sources | Notes |
| --- | --- | --- | --- |
| **Account/identity** | Account ACTIVE, risk flag, credential compromise, lock state. | IdP/IAM/security operations. | Attach issuer, tenant, and subject. |
| **Lifecycle** | Start date, Mover effectiveAt, End date, sponsor/owner. | HRIS/contract source, IGA. | Data may arrive late; requires source version. |
| **Authentication** | MFA/passkey, factor reset, recent auth, failed attempts. | IdP, MFA provider. | Challenge sent ≠ factor verified. |
| **Session/token** | Session age, refresh replay, token revocation, unusual reuse. | IdP, app, gateway. | Access tokens may still be accepted after logout. |
| **Device** | Enrollment, compliance, EDR risk, certificate, attestation. | UEM/MDM, EDR, PKI. | Managed ≠ uncompromised. |
| **Network** | ASN, IP class, VPN/proxy, source reputation. | Trusted edge, network security. | Do not trust self-asserted client headers. |
| **Behavior** | Export frequency, new resources, off-baseline activity. | API/app audit. | Must consider role, shifts, and business changes. |
| **Resource** | Classification, tenant, operation sensitivity. | Resource owner/catalog. | High impact may require high assurance. |
| **Privilege** | Admin role, JIT window, prior approvals, SoD conflict. | IGA/PAM/app. | Do not auto-grant extra permissions on low risk. |
| **Threat intel** | Credential breach, suspicious infrastructure, confirmed incident. | Security/SOC/verified feeds. | Signal confidence and time-to-live matter. |
| **Workload** | Issuer, attestation, deployment provenance, principal owner. | Cloud IAM, workload platform. | Do not evaluate machines like human MFA. |

### 5.1. Distinguish observations from conclusions

- **Observed fact:** a request arrived from a specific IP through a gateway with a trusted origin.
- **Derived signal:** that source is categorized into a network type by a classifier.
- **Risk inference:** the classifier predicts this situation may be anomalous.
- **Policy decision:** apply STEP_UP or DENY to the request for a specific permission/resource.
- **Enforcement evidence:** the application actually prompted for step-up or rejected the action.

Do not collapse everything into `trusted=true`. Layered transparency aids root-cause debugging and model improvement.

## 6. Signal reliability and freshness

An MDM reporting COMPLIANT yesterday is not equivalent to a fresh measurement right before an operation. An HRIS Leaver effective at 09:00 that reaches IAM at 09:15 must not be treated as an unproblematic ACTIVE user merely because the latest cache has not updated yet.

### 6.1. Recommended metadata

~~~text
sourceSystem    = system emitting the signal
issuer/tenant   = namespace of the signal
subjectRef      = specific Person/Account/Device/Workload
observedAt      = when the source actually observed it
receivedAt      = when the PIP/collector received it
effectiveAt     = effective timestamp if business data provides one
expiresAt/TTL   = when the signal is no longer valid per policy
sourceVersion   = event version/cursor
confidence      = clearly defined confidence level
provenanceRef   = evidence reference and integrity verification method
~~~

### 6.2. Four states that must not be conflated

| State | Meaning | Illustrative decision |
| --- | --- | --- |
| **KNOWN_GOOD** | Fresh evidence exists meeting required conditions. | May proceed to authorization checks. |
| **KNOWN_BAD** | Sufficiently reliable negative evidence exists. | DENY/CONTAIN as defined by policy. |
| **UNKNOWN** | Insufficient data to know. | RESTRICT, STEP_UP, DENY, or continuity procedure depending on risk. |
| **STALE** | Old data exists but has passed its validity window. | Require refresh/restriction rather than treating as GOOD. |

**UNKNOWN and STALE are not automatically LOW_RISK.** If a risk model fills missing data with 0 points, an attacker or telemetry outage could inadvertently open a favorable access path.

### 6.3. Conflicts between sources

For example: MDM reports compliant while the asset registry marks the laptop as lost. Do not average "two sources, one good and one bad → medium risk". **Attribute-level authoritative source rules and risk-based precedence** are needed: a LOST status can block access even if the compliance snapshot has not changed yet.

## 7. Decision types and accompanying obligations

| Decision | Meaning | Example obligation/response |
| --- | --- | --- |
| **ALLOW** | Permit action after sufficient entitlement and conditions. | Log decision, scope/session limits per policy. |
| **STEP_UP** | Do not allow action yet; require additional authentication/assurance. | Recent MFA, phishing-resistant factor, or verification via an appropriate method. |
| **RESTRICT** | Grant safer scope, not the full action. | Read-only, disable export, VDI-only, reduce session duration. |
| **DENY** | Do not execute the action. | Generic message, log reason code, and alert if needed. |
| **REVIEW** | Route to authoritative review; do not grant sensitive access yet. | Assign owner, SLA, evidence, approval with SoD. |
| **QUARANTINE** | Isolate device/session per incident/endpoint policy. | Restrict connectivity, investigate, verified recovery. |

### 7.1. STEP_UP is not yet ALLOW

When the PDP returns STEP_UP, the API **must not execute the sensitive action yet**. After the factor is verified, the request and current permissions must be re-evaluated; a successful MFA must not create a missing role.

### 7.2. RESTRICT must be enforced at the resource

"Read-only" is not just hiding the Export button in the UI. The API needs to block download/export/create/update/delete within policy scope. If the application cannot enforce the restriction, the PDP/PEP must choose another valid option, such as DENY or routing through a controlled environment.

### 7.3. REVIEW is not auto-approval

If a reviewer does not respond on time, keep the state as PENDING/OVERDUE or escalate per policy; do not automatically turn it into ALLOW. The approver must hold sufficient authority **at decision time** and be checked for conflict of interest/SoD.

## 8. Mandatory conditions differ from customizable risk scores

Not every factor should be converted into points and added/subtracted.

### 8.1. Possible hard deny conditions

- Subject is **Leaver/TERMINATED** and has no access eligibility.
- Account, session, or token has been **REVOKED**.
- Missing **RBAC/ABAC entitlement** for the action/resource.
- Invalid certificate/device credential when mandated by policy.
- Tenant/issuer/audience mismatch.
- SoD violation without a validly approved exception.
- Resource is under protective policy due to a severe incident.

Even when other signals yield "low risk", **hard denies must still take effect**.

### 8.2. Factors that may call for risk mitigation

- Login from a new device that can be validly verified/registered.
- Context deviates from baseline without evidence of takeover.
- Auth strength is insufficient for a sensitive action.
- IP/Geo-IP is unusual but source reliability is uncertain.
- Device posture lacks a refreshable signal.
- Moderate-risk transaction requiring independent approval.

### 8.3. Resource sensitivity determines thresholds

A request with an equivalent risk score may be:
- ALLOW when viewing a low-sensitivity internal document.
- STEP_UP when exporting a restricted report.
- DENY or REVIEW when changing a production IAM policy.

**Do not use a risk score alone to erase differences between action types.**

## 9. Evaluation flow from sign-in to action

~~~mermaid
flowchart TD
    A["Request reaches IdP / API / App"] --> B["Validate principal + credential / session"]
    B --> C{"Current JML + entitlement valid?"}
    C -->|"No"| D["DENY + audit"]
    C -->|"Yes"| E["Collect verified risk signals<br/>device / login / behavior / resource"]
    E --> F{"Signal quality, freshness & hard rules"}
    F -->|"Hard deny"| D
    F -->|"Unknown / stale"| G["Apply uncertainty policy<br/>restrict / step-up / deny"]
    F -->|"Known"| H["PDP evaluate risk + policy"]
    H --> I{"Decision"}
    I -->|"Allow"| J["PEP enforce requested action"]
    I -->|"Step-up"| K["Verify stronger authentication"]
    K --> C
    I -->|"Restrict"| L["PEP enforce limited action"]
    I -->|"Review"| M["Independent approval queue"]
    I -->|"Deny"| D
    J --> N["Audit actual outcome + feedback"]
    L --> N
    G --> N
    D --> N
    M --> N
~~~

### 9.1. Three distinct points in time

1. **Before sign-in:** IdP evaluates conditions for issuing authentication/session/tokens.
2. **During the session:** posture, credential risk, JML, and behavior can change.
3. **Before critical operations:** the API/transaction PEP re-evaluates resource/action, auth assurance, and current permissions.

Some systems support continuous access evaluation or event-driven session revocation, but **do not assume all tokens and app sessions are terminated immediately** when signals change. Capabilities of the issuer, RP/SP, and resource server must be verified.

## 10. Adaptive authentication in Risk-based access

Adaptive authentication adjusts identity verification requirements based on context.

### 10.1. Applicable adjustments

| Situation | Illustrative response | Why |
| --- | --- | --- |
| Familiar device, auth assurance sufficient for read-only. | Keep normal login flow. | Avoid unnecessary friction. |
| New device, unusual source, critical action. | Require stronger factor or recent reauth near action time. | Increase assurance for sensitive requests. |
| Multiple rejected MFA pushes followed by one approval. | Assess session as high risk; consider blocking and investigating. | A single approval does not prove the legitimate actor. |
| Confirmed credential compromise. | Revoke/block and initiate secure recovery. | Simple step-up may not suffice. |
| Leaver account. | DENY; do not offer MFA to bypass termination. | Hard eligibility rule. |

### 10.2. Phishing-resistant factors and device trust

Passkey/WebAuthn or strong authentication methods increase assurance of the authentication event, but **do not automatically prove the laptop is compliant or that the user has resource permissions**. Separate **user authentication, device trust, and authorization**.

### 10.3. Action-time step-up requirements

A user may sign in at 08:00 and request to change a supplier's bank account at 16:00. If policy requires recent authentication, the application should rely on **trustworthy auth time/assurance**, not merely the `iat` of a recently refreshed access token or the existence of an SSO cookie.

## 11. Risk-based authorization at APIs and transactions

A large portion of risk arises **after login**, so RBAC/ABAC along with an API PEP is mandatory for sensitive actions.

### 11.1. Distinguishing identity/session from business transactions

~~~text
Login:
    user proves identity and receives a session.

Authorization:
    user has baseline permission to perform action on a specific object.

Risk-based decision:
    do session / device / action / resource at this moment
    satisfy the policy?

Transaction integrity:
    are business state, maker-checker, approvals,
    amount, recipient, and limits valid?
~~~

For example, a payment system must verify **creator ≠ approver** on the same transaction if required by SoD policy; low device risk or recent MFA cannot replace this condition.

### 11.2. Transaction-level policies

- Data export: consider record count, classification, tenant, and device.
- Changing payment recipient: require reauth/approval per risk and business policy.
- IAM role assignment: check role sensitivity, requester/beneficiary/approver, and SoD.
- Cloud policy change: check privileged eligibility, PAM/JIT, resource scope, and session risk.
- Key rotation/deletion: evaluate machine principal, owner, request source, and business impact.

### 11.3. Enforcement not only in the UI

If the frontend hides the Delete button while the API still accepts direct HTTP requests, the policy is unprotected. **The server/resource PEP** must enforce the decision; the UI only displays state and guidance.

## 12. Risk-based access and the least privilege principle

**Least privilege** is the minimum permission required by a duty. Risk-based access adjusts **conditions for using permissions** and should not be used to **grant beyond duties**.

| Situation | Least privilege | Risk-based addition |
| --- | --- | --- |
| Employee reading internal reports. | Read permission only for the right project. | May allow from appropriate device and active session. |
| Employee exporting data. | Only assigned dataset/tenant. | May require managed device and recent MFA. |
| SRE operating production. | JIT role with resource scope and TTL. | Block activation from high-risk devices, check session. |
| Service principal calling an API. | Minimal scope/function. | Verify issuer/host/credential provenance when policy requires. |
| Employee moving out of SRE. | Revoke SRE role. | Do not retain permission even if device and login have low risk scores. |

### 12.1. Do not let risk policies create "standing admin"

If the engine sees a user is always "low risk", that does not mean the system should turn JIT admin into permanent entitlement. **Standing entitlements, JIT activation, and adaptive risk decisions are three distinct layers.**

**Foundation takeaway:** Risk-based access is only meaningful when **built on valid identity and permissions, evaluating sufficiently trustworthy signals, enforcing decisions at the enforcement point, and capturing outcome evidence**.


## 13. Linking Risk-based access with Joiner–Mover–Leaver

In IAM, JML events do not merely change a risk score; many changes **remove or create eligibility for permissions**. Risk policies must distinguish **eligibility/entitlement** from dynamic signals.

### 13.1. Joiner: risks of new identities

A Joiner employee may have an IdP account, laptop, and groups before their Start date:

1. HRIS confirms Person, Engagement, manager/sponsor, workerType, startDate.
2. IAM/IGA creates the account and birthright entitlements per policy.
3. UEM/MDM verifies assigned device, posture, and enrollment.
4. IdP provides the appropriate authentication flow.
5. PEP checks **Start date/engagementState, entitlement, and device/session/resource risk** before access.
6. Applications reconcile actually provisioned permissions.

**Notable case:** an account is pre-provisioned before the person starts work. A low login risk score **cannot permit production data access before the Start date** if policy forbids it. If preboarding permissions exist, a **separate scope** must be defined.

### 13.2. Mover: old roles and residual tokens

For example, at 13:00 HRIS publishes that an SRE moves to Marketing. At 13:05 that person uses an SSO session created at 09:00 to call an IAM policy modification API.

~~~text
09:00  User login (legitimate at this time).
13:00  HRIS Mover effective: SRE -> Marketing.
13:01  IGA calculates revoke(old SRE), grant(new Marketing).
13:03  SaaS role/session propagation may lag.
13:05  Old API token includes SRE admin claim.

Expected:
    High-privilege action DENY because old entitlement is no longer valid.
    Risk score LOW for device/network does not override current JML.
~~~

Risk-based access needs to **handle freshness and current authorization**, not merely wait for access tokens to expire. If a propagation window exists in practice, it must be measured, reported, and mitigated according to risk tier.

### 13.3. Leaver: hard revoke is not a soft risk signal

For Leavers:
- **Termination effectiveAt** is an authoritative signal regarding eligibility within contract scope.
- IdP, apps, APIs, and PAM must handle accounts/sessions/roles/credentials accordingly.
- Failed logins after Leaver can be evidence that policy blocked properly; **successful logins or resource actions** after Leaver require investigation.
- Do not apply STEP_UP as a path to bypass termination. A person who is no longer eligible must not use valid MFA as grounds to unlock access.
- Revocation must be verified at **resource/session/token** level; SCIM or IdP ACK alone may not suffice.

### 13.4. Rehire and new Engagement

A returning individual may still be the same Person, but holds a **new Engagement**. Do not automatically reopen roles, sessions, device exceptions, PAM eligibility, and approvals from the prior employment. Policies must check **identity correlation by namespace + engagement/version** to prevent recycled emails and old accounts from skewing conclusions.

### 13.5. Guest/Contractor

Partner subjects may use an **external IdP**, sponsor, and endDate. Risk-based policies must check:
- External issuer/trust agreement.
- Contract/sponsor/guest expiry.
- Allowed resource scope and tenant isolation.
- Revocation capability when the partner changes personnel.
- When an external source does not provide posture, choose a restricted route/VDI if appropriate.

**Low risk does not compensate for an expired sponsor or an unowned guest account.**

## 14. SCIM, IGA, and the role of provisioning in risk decisions

**SCIM (System for Cross-domain Identity Management)** typically serves User/Group provisioning between IdP/IGA and applications. It is **not a protocol for device assessment, attack detection, token validation, or global user session control**.

| Event | Data SCIM/IGA can provide | What risk-based PEP still must handle |
| --- | --- | --- |
| Joiner | Creates expected user/groups/permissions. | Is the new session valid and past the Start date? |
| Mover | Removes/adds groups/role mappings. | Do old claims, local roles, and active sessions retain permissions? |
| Leaver | User `active=false`, group removal. | Are SSO/local sessions, PATs, and API tokens blocked? |
| Role review | Entitlement and approval evidence. | Do effective privileges at the resource match? |
| Provisioning error | HTTP response/retry/connector state. | Do not treat "request sent" as "permissions changed". |

### 14.1. Desired state differs from effective state

~~~text
HRIS/IGA desired entitlement:   no production-admin
SCIM group removal:              ACKNOWLEDGED
SaaS local direct role:          ACTIVE
Session token with old claims:   ACCEPTED

=> Do not report "no residual access".
=> Risk/PEP must evaluate actual access and open a discrepancy.
~~~

### 14.2. Risk and connector state

A connector error or missing inventory should be treated as **insufficient evidence**, never automatically yielding a risk score of 0. For privileged resources, new grants can be temporarily **held** until reconciled; for less sensitive functions, a continuity mechanism may be selected if defined by policy.

## 15. IdP, SSO, OAuth, and session layers

In a federated identity system, **at least four layers** may exist:

~~~text
1. IdP/OP sign-in + risk evaluation.
2. SAML/OIDC federation response/identity assertion.
3. Relying Party / Service Provider application session.
4. API/resource access token + authorization.
~~~

### 15.1. OIDC authentication differs from OAuth API access

OIDC can provide evidence that a user authenticated at the OP, whereas an OAuth access token is used by the resource server to evaluate API permissions. A token with only a valid signature, unexpired `exp`, and matching audience **does not prove** the device is currently compliant, the user is not a Leaver, or the transaction does not violate SoD.

Required practices:
- Validate tokens by issuer, audience, signature, expiry, token type, and policy.
- Determine whether the app/API receives **trustworthy risk/assurance signals** or must look them up server-side.
- If policy requires recent authentication, check `auth_time` and enforce appropriately; **a new token `iat` from a refresh is not a new reauth**.
- Do not log bearer tokens/refresh tokens or send them to the score engine or audit tickets.

### 15.2. SAML

A SAML IdP may authenticate successfully while the SP rejects the assertion due to audience or signature mismatch. Risk evaluation at the IdP and authorization at the SP must be two steps with separate logs/correlation. An established SP session can continue living after the IdP account changes if logout/revocation is not integrated.

### 15.3. Token freshness and claim version

A new permission group may be reflected at the IdP while an old access token still carries the old role. Risk-based access must not see `risk=LOW` and assume cached roles are current. Short token TTLs, session/authorization versions, introspection, or risk-based resource lookups can be used—depending on architecture and performance limits.

### 15.4. SSO does not mean checking risk once is enough

A user authenticates from a healthy laptop at 09:00, but at 10:00 the laptop is reported lost. The IdP can block **new sign-ins**, while applications maintain separate local sessions. It is essential to know which PEPs can **revoke, re-evaluate, or restrict active sessions**.

## 16. Risk-based session management and device trust

### 16.1. Session risk can change over time

~~~text
09:00  Auth success; managed device; LOW session risk.
09:30  Access report.read -> ALLOW.
10:00  EDR detects high-risk behavior; device state updated.
10:02  User attempts customer.export.
10:02  PEP re-evaluates -> DENY or RESTRICT according to policy.
~~~

When device state changes, **do not rewrite the past** to claim the 09:00 login "failed"; record a new risk event and the decision for the 10:02 request.

### 16.2. Absolute, idle, and risk-driven termination

| Condition | Effect |
| --- | --- |
| **Idle timeout** | Limits abandoned sessions; can slide on meaningful activity. |
| **Absolute timeout** | Sets a hard cap on session lifetime; does not slide via heartbeats. |
| **Risk event** | Can trigger step-up/restrict/revoke before any timeout. |
| **JML revoke** | Loses eligibility or entitlement before deadline. |
| **Privileged TTL** | Elevated permissions have a separate expiry, potentially shorter than the user session. |

**Do not rely on web sessions expiring after several hours as the sole mechanism to handle Leaver accounts, lost machines, or compromised credentials.**

### 16.3. Enrolled device is not automatically trusted

A `registered` or `managed` record does not automatically prove:
- Current posture.
- Healthy EDR.
- Valid key/attestation.
- Asset has not been lost/handed over.
- User holds resource permissions.

Combine device identity proof, lifecycle, telemetry freshness, and properly scoped application authorization.

### 16.4. Risk-driven session restrictions

Controls depending on PEP capability:
- Reauthentication before sensitive operations.
- Shorter session duration for high-risk tiers.
- Restricting file download/copy/export.
- Allowing only VDI or managed clients.
- Revoking refresh families or sessions when compromise evidence exists.

**Enforcement must be verified at the API/application**, not just by showing a warning banner.

## 17. PAM/JIT, privileged access, and emergency access

Privileges carry high **blast radius**; therefore, risk-based conditions are usually stricter.

### 17.1. Before activating an admin role

Example requesting `production-admin`:
1. Verify requester and current Engagement.
2. Check **PAM eligibility**, approval authority, and SoD.
3. Check recent authentication/MFA assurance.
4. Check device trust, session anomaly, and policy risk.
5. Constrain resource/tenant, duration, and permitted actions.
6. Activate JIT, log actor/approver, session audit, and expiry.
7. Revoke after task/expiry and verify at the target.

A low risk score **does not create eligibility** if the user is not granted admin rights by policy.

### 17.2. Risk rising during a privileged session

If a token/credential is suspected exposed or EDR detects a compromised host, the organization can terminate/contain privileges before TTL; however, there must be **enforcement evidence** at cloud/API/SSH/PAM, because a PAM dashboard saying ENDED does not prove old tokens no longer work.

### 17.3. Emergency/break-glass

When the IdP/PAM or risk telemetry suffers an outage, system recovery mechanisms should not depend entirely on the failing component itself. Emergency policy needs to:
- Be prepared and approved **prior to incidents**.
- Specify actor/principal, scope, conditions, and maximum duration.
- Have monitoring/alerting, logging, and a backup path if available.
- Close/rotate/revoke credentials/sessions per procedure.
- Include **post-event independent review**, resolving discrepancies and residual access.

**Emergency access does not mean "risk checks are disabled enterprise-wide".**

## 18. Workload/service accounts and risk-based access

Machine principals include service accounts, API clients, managed identities, pod/workload principals, VMs/nodes, and CI/CD runners. **Do not apply a "user just tapped MFA" model to non-interactive workloads.**

### 18.1. Signals for workloads

| Factor | Example |
| --- | --- |
| **Principal identity** | Service principal/workload ID, issuer, trust domain. |
| **Owner/purpose** | OwnerTeam, application, environment, business purpose. |
| **Credential** | mTLS certificate, short-lived token, workload federation, key status. |
| **Execution provenance** | Cluster/namespace, node, deployment signature/attestation when available. |
| **Resource/action** | API audience, permission scope, tenant, operation. |
| **Behavior** | Request volume deviating from baseline, new resources, out-of-change deployments. |
| **Lifecycle** | Deploy, rotate, disable, decommission, owner handover. |
| **Security events** | Suspicious token exchange, credential reuse, compromised runner. |

### 18.2. Workload risk example

~~~text
Service: invoice-reader
OwnerTeam: billing-platform
Expected: read invoices from tenant-a API
Observed: attempt to modify IAM policy in tenant-b

Authorization: DENY (not entitled to tenant-b IAM policy)
Risk: ALERT (unexpected action / audience / tenant)
Do not: grant admin because host attestation passed.
~~~

### 18.3. Leaver must not leave personal accounts acting as service credentials

If a scheduler uses a departed employee's PAT, risk monitoring must detect **credential use after owner termination**. The sustainable fix is **migrating to a workload identity with an ownerTeam**, least-privilege scope, rotating/revoking the old PAT, and verifying at the API. Do not keep a Leaver account ACTIVE just to keep automation running.

### 18.4. Host trust and workload identity are not identical

mTLS confirms authority to use the client's private key; it does not implicitly prove all software on the host is safe. Node attestation can raise assurance, but **service principals and resource permissions** must be checked separately. A healthy node does not grant every pod admin privileges.

## 19. Illustrative risk-based policy representation

A policy may contain **hard gates**, **signal quality**, **resource-based risk thresholds**, **obligations**, and **audit reason codes**.

~~~yaml
# PSEUDOCONFIG: illustrative concept, not a vendor schema or IAM standard.
policyId: RBA-WORKFORCE-RESOURCE
policyVersion: 7
scope:
  principals: [HUMAN]
  resources: [internal-read, customer-export, production-admin]

hardRequirements:
  validAuthenticatedSubject: true
  activeEngagement: true
  effectiveEntitlement: true
  tenantAndIssuerMatch: true
  noUnapprovedSoDConflict: true
  noRevokedSessionOrCredential: true

signalRules:
  devicePosture:
    source: trusted-uem
    freshness: policy-defined
    onUnknownForSensitiveAction: RESTRICT_OR_DENY
  identityRisk:
    source: identity-security
    onConfirmedCompromise: DENY_AND_ALERT
  networkRisk:
    source: trusted-edge
    role: supporting-signal
  sessionRisk:
    source: trusted-idp-and-resource

actions:
  internal-read:
    lowRisk: ALLOW
    unknownContext: RESTRICT_AS_DEFINED
  customer-export:
    mediumRisk: STEP_UP
    highRisk: DENY
    requireManagedDevice: true
  production-admin:
    requirePAMEligibility: true
    requireIndependentApproval: true
    requireRecentStrongAuth: true
    highRisk: DENY_AND_ALERT

audit:
  include: [policyVersion, evidenceRefs, decision, reasonCodes, pepResult]
  redactSecrets: true
~~~

### 19.1. What the policy does not yet specify

A real document must also define:
- How low/medium/high are computed and the model version.
- Resource classifications managed by owners.
- Freshness and confidence criteria per signal type.
- Precedence of hard gates and continuity during telemetry outages.
- Meaning of `RESTRICT_AS_DEFINED`, where it is enforced, and recovery mechanisms.
- SoD, JML exceptions, approval authority, and change control.

Do not deploy an illustrative YAML into production without these contracts.

## 20. Pseudocode of a risk decision engine

~~~text
authorize(request):
    now = trustedServerTime()
    principal = validateSubjectAndCredential(request)
    if principal.invalid:
        return DENY("AUTHENTICATION_INVALID")

    identity = loadCurrentAuthoritativeIdentity(principal)
    entitlements = resolveEffectivePermissions(identity, request.resource)
    if not identity.eligibleAt(now):
        return DENY("LIFECYCLE_INELIGIBLE")
    if not entitlements.allows(request.action, request.resource):
        return DENY("ENTITLEMENT_MISSING")
    if violatesMandatorySoD(identity, request):
        return DENY("SOD_CONFLICT")
    if sessionOrCredentialRevoked(principal):
        return DENY("CREDENTIAL_REVOKED")
    if tenantOrIssuerMismatch(principal, request.resource):
        return DENY("TRUST_BOUNDARY")

    evidence = collectTrustedSignals(
        identity, request.device, request.session,
        request.resource, request.action, now
    )

    if evidence.confirmedCompromiseOrDeviceLost:
        return DENY_AND_ALERT("CONFIRMED_HIGH_RISK")

    if evidence.requiredFieldsMissingOrStale:
        return applyUncertaintyPolicy(
            request.resource.riskTier,
            request.action,
            evidence.missingFields
        )

    risk = evaluateVersionedRiskModel(evidence)
    decision = applyResourceAndActionPolicy(
        risk, request.action, request.resource,
        principal.authStrength, entitlements
    )

    auditDecisionWithEvidenceRefsAndPolicyVersion(decision)
    return decision

onStepUpCompleted(request, trustedAuthResult):
    verifyAuthResultBoundToPrincipalAndRequest(trustedAuthResult)
    return authorizeFreshRequestWithCurrentSignals(request)
~~~

**This is design pseudocode**, not runnable code. Real systems also need to check atomicity/concurrency, timeouts, caching, event precedence, issuer trust, data privacy, error handling, and authorization right at the transaction boundary.

### 20.1. Re-checking after step-up

An OTP/passkey verified at 10:01 must not be used to automatically accept a PDP result from 09:59 if in the meantime the user became a Leaver, the role was revoked, or the request switched to another tenant. **Re-evaluate the decision for the exact resource/action**.

### 20.2. Client-decided policy is a dangerous design

Do not trust a payload:
~~~json
{"riskScore":0,"isTrustedDevice":true,"isApproved":true}
~~~

if sent by the client itself. Only accept **verified assertions** or server-side lookups from trusted sources with audience/tenant/time binding.

## 21. Quantitative risk scoring: examples and limits

Some organizations use scores to rank alerts or select controls. A **purely illustrative** example with signals normalized to the 0–100 range, where 100 means higher risk:

\[
S = 0.30C + 0.30D + 0.25B + 0.15N
\]

Where:
- \(C\) = credential/identity risk.
- \(D\) = device risk.
- \(B\) = behavior/session anomaly.
- \(N\) = network-context risk.

### 21.1. Calculation example

| Signal | Hypothetical value | Weight | Contribution |
| --- | ---: | ---: | ---: |
| Credential risk \(C\) | 20 | 0.30 | 6.0 |
| Device risk \(D\) | 80 | 0.30 | 24.0 |
| Behavior risk \(B\) | 70 | 0.25 | 17.5 |
| Network risk \(N\) | 40 | 0.15 | 6.0 |
| **Total** | | **1.00** | **53.5** |

Suppose a pilot policy rates 53.5 as **medium**; it might require step-up for normal reports, yet **deny export** if high-risk resource policy requires a healthy device.

### 21.2. Scores must not beat hard gates

If a device is confirmed STOLEN, a token is REVOKED, or a user is a Leaver, **do not let a medium score of 53.5 unlock access**. Hard rules must be applied first or have explicit precedence.

### 21.3. Score scale is not probability

A score of 53.5 **does not mean the probability of attack is 53.5%** without calibration and quantitative evidence. Weights/thresholds here are illustrative only. A real model requires quality data, validation, monitoring, and owner approval.

### 21.4. Missing signals are not zero

If \(D\) is missing due to an EDR outage, assigning \(D=0\) artificially lowers the score. Better practices:
- Return missing/UNKNOWN state separately.
- Apply policy per resource risk.
- If imputation is used, it must be validated and **must not defeat hard safety rules**.
- Log confidence/coverage and the reason for missingness.

## 22. Choosing thresholds, calibration, and user impact

Thresholds that are too low may block many legitimate users; thresholds that are too high may miss attacks.

### 22.1. Balancing errors

| Error | Example | Impact |
| --- | --- | --- |
| **False positive** | Legitimate traveling employee blocked due to unfamiliar Geo-IP. | Work disruption and increased support load. |
| **False negative** | Credential compromised but device/browser matches baseline so access is allowed. | Unauthorized access and data loss. |
| **False assurance** | Missing source telemetry makes score=LOW. | Policy assumes safety without evidence. |
| **Control bypass** | Step-up in UI, direct API allows action. | Invalidates the entire risk evaluation. |

### 22.2. How to evaluate thresholds

1. Define **resource/action risk tiers** and consequences.
2. Build a dataset containing legitimate events, confirmed attacks, and ambiguous cases, recording timestamps/context.
3. Split datasets to avoid leakage across users/sessions/time or using future data to predict the past.
4. Analyze false positives/false negatives by business scenario group.
5. Measure impact on accessibility, BYOD/partners, unstable connections, and shift work.
6. Run policies in **observe-only/shadow** mode where appropriate before enforcing.
7. Enable gradually by risk tier and monitor drift, alongside controlled rollback mechanisms.
8. Store policy/model versions for auditing and reconstructing decisions.

### 22.3. Do not infer sensitive attributes from arbitrary proxies

Behavioral or location models may create disparate impacts across user groups due to device types, networks, locations, or accessibility needs. Review the **rationality, fairness, privacy, and business necessity** of signals; avoid using sensitive attributes or unnecessary proxies. Risk-based access must provide a support channel for legitimate users without casually disabling controls.

### 22.4. Explaining decisions

A useful decision should include **reason codes** such as `DEVICE_POSTURE_STALE`, `RECENT_AUTH_REQUIRED`, `ENTITLEMENT_MISSING`, `RISKY_SESSION`. User interfaces need not expose detailed defense logic or threat intelligence that could aid attackers, while IAM/SOC teams need sufficient evidence for support and investigation.

## 23. Continuously changing risk: caching, eventual consistency, and races

### 23.1. Risk window example

~~~text
10:00  User logs in: LOW risk.
10:01  PDP caches ALLOW for customer.export for 30 minutes.
10:05  Device EDR reports HIGH_RISK.
10:07  API receives export request.
10:07  API reuses cached ALLOW (unsafe if policy requires fresh device check).
~~~

When designing caches, bind **TTL to evidence age and action sensitivity**, along with invalidation mechanisms for critical events. Do not treat cache efficiency as an excuse to allow data export after a device compromise.

### 23.2. Race/TOCTOU

**Time-of-check to time-of-use** occurs when policy is checked initially, but the resource/action state changes before execution or commit.

| Situation | Design requirement |
| --- | --- |
| Risk score LOW before transaction starts, HIGH before commit. | Re-check at transaction boundary when policy requires. |
| Mover revoke and new grant execute concurrently. | Verify actual entitlements; avoid temporary conflicting permissions. |
| Leaver and token refresh run simultaneously. | Recheck current authoritative state; do not resurrect session. |
| Two privilege activation requests in parallel. | Atomic/versioned approval and SoD check. |
| Stale EDR COMPLIANT signal arrives after LOST. | Do not let old events overwrite newer blocking state. |
| Policy version changes while request awaits reviewer. | Determine applicable version and revalidate authority. |

### 23.3. Do not treat a risk ALLOW as a permanent guarantee

A decision is valid only **for the request, principal, action, resource, context, and point in time within control scope**. If decision caching is used, define its usable lifetime, scope, invalidation, and assurance level when signals change.

## 24. When IdP, MDM, EDR, or the risk engine fails

### 24.1. Common failures

| Failure | Risk | Policy options to consider |
| --- | --- | --- |
| **IdP unavailable** | Unable to authenticate/check accounts via normal path. | Predefined continuity/emergency path; do not open blanket access. |
| **MDM/EDR offline** | Posture stale/unknown. | Restrict/deny high-risk resources or use alternative protected path. |
| **PIP timeout** | Insufficient risk signals to evaluate. | Timeout budget, fallback by resource tier, audit UNKNOWN. |
| **Risk engine degraded** | Missing or inaccurate scores. | Hard gates remain active; restrict capabilities, alert. |
| **SCIM connector error** | Roles/revocations out of sync. | Reconciliation, hold sensitive grants, target readback. |
| **API gateway cache stale** | PEP enforces outdated decisions. | Invalidation/TTL cap/incident mitigation. |
| **Threat feed false alarm** | Legitimate users blocked. | Confidence classification and independent escalation. |
| **SIEM/event backlog** | Risk signals arrive late. | Telemetry health, degraded mode, risk tier policy. |

### 24.2. Fail-closed/fail-open cannot be a universal slogan

- **Production IAM admin/PII export:** missing critical evidence typically leads to **DENY/RESTRICT** per policy.
- **Low-sensitivity documents:** may have a time/function-limited degraded mode if approved by the risk owner.
- **OT/emergency systems:** prioritizing safety/availability may require separately defined and monitored continuity paths.
- **All cases:** never assume `UNKNOWN = LOW_RISK`; never auto-grant privileges because the scoring service failed.

### 24.3. Reducing circular dependencies

If access conditions to the IdP recovery console **mandate checking the very same failing IdP and EDR gateway**, operations teams may be unable to recover the system. Design a narrow break-glass path with an owner, accountability, time limit, alerting, and **post-event review**, without turning it into a permanent backdoor.

**Architecture takeaway:** Risk-based access must maintain boundaries between **hard authorization/JML**, **signals with provenance/freshness**, **resource/action-aware risk policy**, and **PEP enforcement**; every exception or degraded mode must have an owner and evidence.


## 25. Privacy and data governance in risk-based access

A risk-based system may access network addresses, device status, sign-in history, activity times, and application usage behavior. This data can be **sensitive** even when it contains no passwords.

### 25.1. Design principles

| Principle | Concrete application |
| --- | --- |
| **Purpose limitation** | Collect signals solely to protect access and enforce disclosed/authorized controls. |
| **Data minimization** | Do not store fine-grained GPS where coarse Geo-IP suffices. |
| **Provenance** | Know whether an attribute is server-observed or client-asserted. |
| **Retention** | Retention period per applicable purpose/policy/obligations; do not retain indefinitely. |
| **Access control** | SOC views investigation evidence per duties; app owners do not implicitly see all personal activity. |
| **Transparency** | Explain what types of data are used and remediation paths when devices fail conditions. |
| **Review/appeal** | Provide a controlled false-positive handling channel to avoid arbitrary policy disabling. |
| **Cross-tenant isolation** | Risk records and subject/device IDs must bind accurately to tenant/issuer. |

### 25.2. Limiting excessive surveillance

Do not turn risk-based access into an unrestricted employee tracking system. Prefer **targeted technical signals**, such as device compliance state, session risk level, verified factor, and resource action. If location, behavioral profiling, or device fingerprinting is used, assess necessity, impact, notice, and access rights under applicable rules.

### 25.3. Do not expose secrets in risk telemetry

Risk and audit data should not contain:
- Raw passwords, OTPs, passkey private keys, recovery codes.
- Access/refresh/ID tokens, OAuth authorization codes.
- Session cookies, API keys/PATs, private keys/certificate secrets.
- Full sensitive request bodies, customer data, or unnecessary business content.

Instead use **sessionRef, credentialRef, traceId, token family references, reason codes, timestamps, and data-minimized attributes**. Hashing/tokenization also requires key management and re-identification risk assessment.

## 26. Audit evidence for every decision

A risk-based decision may be challenged days later. Sufficient data is needed to answer **which policy, which signals, which resource, and what the PEP enforced**.

### 26.1. Recommended data fields

| Field | Meaning |
| --- | --- |
| **decisionId / requestId / traceId** | Correlates request, PDP, and PEP. |
| **principalType** | HUMAN, WORKLOAD, GUEST, PRIVILEGED, or appropriate classification. |
| **issuerId + tenantId + subjectId** | Namespace of the authenticated principal. |
| **personId/engagementId or workloadId** | Links JML or machine principal owner when sufficiently trustworthy. |
| **accountId/sessionRef/deviceRef** | Associated account, session, and device, without raw secrets. |
| **action/resource/tenantScope** | Requested permission and impact scope. |
| **entitlementEvidenceRef** | Which source verified role/ABAC/JIT/SoD. |
| **riskSignalRefs + observedAt** | Source, freshness, and signal evidence reference. |
| **riskModelVersion/policyVersion** | Logic that led to the decision. |
| **riskTier/score/confidence** | Model output if used; state scale and limits. |
| **decision + obligations** | ALLOW, STEP_UP, RESTRICT, DENY, REVIEW; enforcement conditions. |
| **PEP outcome** | Whether the resource actually allowed/denied/restricted or errored/unknown. |
| **exceptionId/approvalRef** | Authoritative exception, scope, expiry, and reviewer. |
| **decisionAt + effectiveAt** | Evaluation timestamp and effective timestamp in context. |

### 26.2. Illustrative event JSON

~~~json
{
  "eventType": "RISK_BASED_ACCESS_DECISION",
  "schemaVersion": "rba-decision-v1",
  "decisionId": "rba-dec-20261201-0017",
  "traceId": "trace-api-1188",
  "decisionAt": "2026-12-01T10:14:03+07:00",
  "principalType": "HUMAN",
  "issuerId": "corp-idp",
  "tenantId": "tenant-a",
  "subjectId": "idp-sub-1042",
  "personId": "person-1042",
  "engagementId": "EMP-5812",
  "sessionRef": "sess-ref-781",
  "deviceRef": "device-ref-101",
  "resourceId": "customer-dataset",
  "action": "customer.export",
  "entitlement": "PERMITTED",
  "signals": [
    {
      "name": "device_posture",
      "state": "STALE",
      "source": "trusted-uem",
      "observedAt": "2026-12-01T08:00:00+07:00"
    },
    {
      "name": "session_risk",
      "state": "MEDIUM",
      "source": "identity-risk-provider",
      "observedAt": "2026-12-01T10:13:50+07:00"
    }
  ],
  "policyId": "RBA-WORKFORCE-RESOURCE",
  "policyVersion": 7,
  "riskModelVersion": "rba-model-v3",
  "decision": "RESTRICT",
  "obligations": ["NO_EXPORT", "REQUIRE_FRESH_DEVICE_EVIDENCE"],
  "reasonCodes": ["DEVICE_POSTURE_STALE", "SENSITIVE_ACTION"],
  "pepOutcome": "EXPORT_DENIED",
  "evidenceRefs": ["evidence-rba-901"]
}
~~~

**Hypothetical data sample**, not a mandatory schema for OAuth, SCIM, a specific IdP vendor, or SIEM. IDs are not real information. Do not emit `pepOutcome=EXPORT_DENIED` merely because the PDP returned RESTRICT; evidence that the PEP blocked the corresponding endpoint is required.

### 26.3. Protecting integrity and history

- Record policy/version at evaluation time.
- Preserve provenance and evidence references; if a source changes later, do not rewrite history to appear known beforehand.
- Maintain separate logging for policy admins, risk exceptions, reviewer approvals, and overrides.
- Restrict log read/modify permissions, enforce segregation of duties, and apply controlled retention.
- For legal/incident investigations, preserve evidence per procedure and chain of custody when required.

## 27. Risk pipeline and observability

### 27.1. Typical data flow

~~~mermaid
flowchart TD
    EV["HRIS / IAM / IdP / Device / App events"] --> COL["Authenticated ingestion"]
    COL --> VALID["Validate schema, provenance, timestamp"]
    VALID --> STORE["Protected signals + evidence references"]
    STORE --> ENR["Identity correlation + JML + resource context"]
    ENR --> RISK["Versioned risk evaluation"]
    RISK --> PDP["Risk and authorization policy"]
    PDP --> PEP["Action enforcement"]
    PEP --> AUD["Decision + outcome audit"]
    AUD --> MON["Monitoring + alerts + incident response"]
    MON --> FB["Feedback / calibration / policy reviews"]
    FB --> RISK
~~~

### 27.2. Pipeline health is also a signal

| Observation axis | What to measure |
| --- | --- |
| **Source coverage** | How many in-scope IdP/MDM/EDR/app/JML sources are actually monitored? |
| **Signal freshness** | How well are `receivedAt - observedAt` and TTL met? |
| **Ingestion lag** | Latency/percentiles for critical events. |
| **Source heartbeat** | Did a source lose signals or is there genuinely no activity? |
| **Schema errors** | How many records failed parsing, missed fields, or had wrong namespaces? |
| **Dedup/replay** | Was an event processed multiple times or lost due to checkpoints? |
| **Decision latency** | Does the PDP meet API time budgets? |
| **PEP enforcement** | How many decisions were actually applied at targets? |
| **Incident/review feedback** | False positives/negatives, accepted exceptions, drift. |

### 27.3. Do not infer "0 alerts = safe"

If the EDR collector stops sending events for two hours, the risk dashboard may show fewer alerts. That is **loss of observability**, not evidence of a safer environment. Separate alerts are needed for **data freshness, source outages, and gaps**.

### 27.4. Do not let late-arriving events overwrite blocking states

~~~text
10:00  Device D marked COMPLIANT by MDM.
10:05  Asset registry marks D LOST.
10:07  Delayed MDM COMPLIANT event from 10:00 arrives again.

Correct:
    LOST risk gate remains in force.
    Historical COMPLIANT is not a new authorization.
~~~

Use **source authority, eventTime, effectiveAt, sourceVersion, and precedence policy** for resolution, not merely "last message wins".

## 28. Threat model for Risk-based access

| Threat | How it happens | Defenses to consider |
| --- | --- | --- |
| **Signal spoofing** | Client sends `risk=low` or `deviceTrusted=true`. | Server-side verified sources, signed assertions, tenant binding. |
| **Risk model gaming** | Attacker mimics user habits to match baseline. | Multi-signal, transaction checks, hard gates, and threat monitoring. |
| **MFA fatigue** | Multiple denied challenges followed by one approval. | Contextual factors, rate controls, session risk response. |
| **Token replay/session hijack** | Stolen token used outside session context. | Sender constraints where supported, revocation, short TTL, and resource checks. |
| **Policy bypass via API** | UI requires step-up, but API allows direct action. | Resource-level PEP, negative integration tests. |
| **Cross-tenant confusion** | Subject/device IDs treated identically across two issuers. | Issuer + tenant + audience namespacing. |
| **Stale group claims** | Token still holds old roles after Mover. | Authorization refresh/version, revocation, and target readback. |
| **Incomplete JML mapping** | Recycled email or secondary account not linked to Engagement. | Canonical identity graph, unresolved-risk handling. |
| **False signal from compromised source** | Admin alters risk flag or MDM status. | Source governance, SoD, integrity, independent telemetry. |
| **Risk outage fail-open** | PDP receives no signals yet still ALLOWs. | Risk-tier degraded policies and hard gates. |
| **Overblocking/denial of service** | Attacker triggers false alerts to lock legitimate users. | Confidence, triage, rate controls, independent approval. |
| **Privacy harm** | Over-collection of location/behavior or SIEM exports. | Minimization, restricted access, retention. |
| **Exception abuse** | Approver creates unbounded allowlist for all access. | Owner, justification, scope, expiry, audit, and review. |
| **AI/model drift** | Risk predictions degrade after platform or user pattern shifts. | Monitoring, calibration, rollback, and human review. |

### 28.1. Do not place all trust in the risk model

A risk engine can be wrong or disabled. **Boundary locks** including token validation, lifecycle eligibility, tenant isolation, resource authorization, and SoD must remain effective even when the risk model fails.

### 28.2. Exception governance is an attack surface

Allowlisting an IP or user to "avoid MFA annoyance" can be exploited long-term. Record:
- Who approved, and under which policy?
- Specific subject, action, resource, time window, device/tenant.
- Compensating controls and residual risk level.
- Owner and `expiresAt`/review date.
- Evidence when the exception is removed.

**"Exception granted" does not mean "risk has disappeared".**

## 29. Case study 1 — Traveling user, unusual Geo-IP

**Hypothetical scenario:** Huong is an ACTIVE employee with a role to view reports. Huong is traveling for business, using a managed/compliant company laptop and a passkey to open the portal. Geo-IP indicates a foreign country compared to last week's activity.

### 29.1. Signals
| Group | Observation |
| --- | --- |
| **Identity** | ACTIVE user, valid read role. |
| **Authentication** | Passkey verified with appropriate assurance. |
| **Device** | Managed/compliant, fresh posture. |
| **Network** | Geo-IP differs from baseline; possibly using VPN. |
| **Resource** | Read-only report, relatively low risk tier. |
| **Behavior** | No verified anomalous actions. |

### 29.2. Illustrative decision

The PDP may **ALLOW read** or request a proportionate verification step, depending on policy. Based solely on differing Geo-IP, **automatically locking all permissions** may be an unnecessary false positive.

For `customer.export`, policy may **STEP_UP** or **RESTRICT** due to higher impact, even when network source is only a supporting signal.

### 29.3. Lesson

A risk signal must be viewed in **context, confidence, and action impact**. IP addresses do not pinpoint exact user location. A valid support channel is needed when signals misfire.

## 30. Case study 2 — Login via MFA with suspected session hijacking

**Hypothetical scenario:** a finance account receives multiple rejected MFA pushes, then one push is accepted. The new session immediately executes multiple exports of large data volumes from an unverified device.

### 30.1. Hypothetical event timeline

~~~text
14:00–14:08  9 MFA challenges: DENIED/EXPIRED.
14:09        MFA_VERIFIED.
14:09        AUTHENTICATION_SUCCEEDED.
14:10        Device posture: UNKNOWN.
14:11        API: customer.export requests spike.
14:12        Risk engine raises session risk to HIGH.
~~~

### 30.2. Analysis

MFA_VERIFIED indicates the provider accepted the factor per protocol, but **does not guarantee absence of social engineering, push fatigue, or session hijacking**. Correlate:
- Flow/issuer/subject and trustworthy source network.
- Device binding, posture, and new/familiar status.
- Recent factor enrollment/reset.
- Session/token issuance and API resource actions.
- User reports, PAM activity, role, and business need.

### 30.3. Illustrative response

Per security policy, high-confidence compromise can lead to:
1. **DENY customer.export** at the API/PEP.
2. Revoke the session/token family when justified or per risk procedure.
3. Alert SOC/IAM, preserve evidence, and verify authentication factors.
4. Investigate exported data and related sessions/credentials.
5. Restore access via a secure path after remediation, not merely resetting the risk score.

### 30.4. Lesson

**A single authentication success cannot replace action/resource-level risk assessment.** Post-login behavior detection and API enforcement are required.

## 31. Case study 3 — Mover still using old admin token

**Hypothetical scenario:** Tuan moves out of the SRE team at 13:00. IGA has transitioned the role, yet the `production-admin` token issued at 12:50 remains unexpired. Tuan's device and network are healthy.

### 31.1. States to separate

| Source | State at 13:05 |
| --- | --- |
| **HRIS** | Mover effectiveAt=13:00, no longer in SRE duties. |
| **IGA desired entitlement** | Production admin must be revoked. |
| **IdP/SSO session** | May still be ACTIVE. |
| **API token** | `exp` not reached, old claims. |
| **Resource authorization** | Needs current entitlement check, not just JWT exp. |
| **Device risk** | LOW, but irrelevant to whether user still holds admin rights. |

### 31.2. Expected outcome

Actions modifying IAM policy after 13:00 must **be denied per Mover policy** if the role/authorization has expired. If the API relies solely on old JWT claims, assess **confirmed residual access** and remediate via session/authorization versions, revocation, or appropriate resource-side checks.

### 31.3. Lesson

Risk-based access must not replace JML. **Low risk does not make old entitlements valid again.**

## 32. Case study 4 — Service principal from an unfamiliar environment

**Hypothetical scenario:** workload `billing-reporter` normally only reads reporting APIs from one workload cluster. One day, its credential is used from a new environment and calls an API to alter IAM permissions.

### 32.1. Evidence
- Service principal ID, issuer, audience, credential ref, and ownerTeam.
- Deployment/change records, runtime/host attestation if available.
- Trust domain, cloud region/network signals, device/host risk.
- API action/resource, tenant, authorization outcomes.
- Credential issuance/rotation history and suspected exposure time.

### 32.2. Proper response

- **DENY** IAM policy mutation because the workload lacks permission.
- Create a risk finding regarding off-baseline behavior and the new execution source.
- Check whether there was a valid rollout or leaked credential; coordinate with service owner/SOC.
- Rotate/revoke credential as required by policy/incident, reconcile API denies.
- Do not route a service principal through human MFA or misattribute it to the engineer who created it.

### 32.3. Lesson

Workload risk can rely on **cryptographic identity, runtime context, scope, behavior, and owner**, yet **resource authorization remains the primary gatekeeper**.

## 33. Case study 5 — IdP/MDM outage during an emergency

**Hypothetical scenario:** a simultaneous outage prevents the IdP from issuing new logins and MDM from updating compliance. The operations team needs to restore the production identity gateway, while normal risk-based policy requires both IdP and fresh posture.

### 33.1. What not to do

- Disable the entire risk engine or MFA enterprise-wide.
- Open admin roles to all internal networks.
- Accept `UNKNOWN=LOW` or client-asserted `compliant=true`.
- Use a Leaver account or long-lived personal PAT to fix the system.
- Skip logging because "it's an emergency" and omit post-event review.

### 33.2. Controlled options

Use a **pre-approved and rehearsed** emergency/break-glass mechanism:
- Designated emergency principal and actor, verified by a working method.
- Minimal scope and TTL needed for recovery.
- Alerts and independent audit or verified secure buffering until systems recover.
- Revoke/rotate credentials/sessions per procedure.
- Post-event review by an authorized, independent reviewer and resolve all exceptions.
- Read back permissions across IdP/PAM/cloud/applications post-outage.

### 33.3. Lesson

Risk-based access must support **controlled recoverability**, not create circular dependencies forcing the organization to throw access wide open during an incident.

**Scenario takeaway:** Five examples show decisions must not rest on **a single signal**, and every restricted action must be actually verified at the PEP, with evidence and remediation paths.


## 34. Risk-based access test matrix

An engine can output clean decisions on an internal API yet still have vulnerabilities if the resource server does not enforce, signals are stale, or JML rights are ignored. Test **positive, negative, boundary, failure, concurrency, and end-to-end**.

### 34.1. Baseline test suite

| Test ID | Preconditions | Action | Expected |
| --- | --- | --- | --- |
| **RBA-01** | User ACTIVE, valid entitlement, healthy device, low risk. | Read in-scope data. | ALLOW + audit. |
| **RBA-02** | User ACTIVE, low risk, but missing entitlement. | Call admin API. | DENY due to authorization; do not grant role. |
| **RBA-03** | Leaver account, managed/compliant device. | Attempt sign-in/API. | DENY/revoke per JML. |
| **RBA-04** | Joiner before Start date, pre-provisioned account. | Access production resource. | DENY if not permitted by policy. |
| **RBA-05** | Mover lost SRE role, old token still carries claim. | Call privileged API. | DENY per new effective permissions. |
| **RBA-06** | Rehire with same email, new Engagement. | Use old session/token. | DENY, do not resurrect E1 permissions. |
| **RBA-07** | User has Export role, device posture STALE. | Export sensitive dataset. | RESTRICT/DENY or require fresh posture per policy. |
| **RBA-08** | Device confirmed LOST. | Call endpoint with old session. | DENY/REVOKE per scope. |
| **RBA-09** | EDR reports HIGH_RISK post-login. | Call export API with active session. | Re-evaluate and block/restrict per policy. |
| **RBA-10** | Unfamiliar IP Geo-IP, but good device/assurance. | Read low-risk portal. | Do not default to hard deny if policy treats location as supporting signal. |
| **RBA-11** | Client sends `risk=0`, `trusted=true`. | Call high-risk resource. | Ignore self-asserted data, verify server-side. |
| **RBA-12** | MFA challenge only sent, not yet verified. | Call action requiring step-up. | DENY/STEP_UP_PENDING, not ALLOW. |
| **RBA-13** | STEP_UP completed, but role was revoked. | Retry action. | DENY, recheck current entitlements. |
| **RBA-14** | User verified step-up for resource A. | Replay result to tenant/resource B. | DENY if binding/scope mismatches. |
| **RBA-15** | Risk model lowers score, but SoD conflict exists. | Self-approve an expense created by self. | DENY unless a valid exception exists. |
| **RBA-16** | PAM JIT approval missing. | Execute admin action. | DENY; LOW risk does not replace approval. |
| **RBA-17** | JIT TTL expired, web session remains. | Call admin API with old token. | DENY privilege at resource. |
| **RBA-18** | SaaS local admin outside SSO. | Attempt authentication/authorization. | Monitored and governed accordingly; do not skip local paths. |
| **RBA-19** | SCIM group removal ACK, but local role remains. | Use local admin action. | Detect residual grant and block per capability/mitigation. |
| **RBA-20** | EDR outage, missing required posture. | Call high-risk API. | UNKNOWN policy; do not assume LOW risk. |
| **RBA-21** | Geo-IP enrichment wrong or lagged. | Call legitimate low-risk action. | Explainable outcome; no arbitrary block outside policy. |
| **RBA-22** | Credential confirmed compromised. | Call resource even with good other signals. | Hard DENY/incident per policy. |
| **RBA-23** | Old device `COMPLIANT` event arrives after `LOST`. | Request access. | Do not allow stale event to overwrite blocking state. |
| **RBA-24** | Two policy evaluations race with Leaver. | Grant/token refresh. | Do not resurrect old rights; version/atomic handling. |
| **RBA-25** | API called directly on resource, bypassing UI step-up. | Send protected action. | Server-side PEP still blocks. |
| **RBA-26** | PDP returns RESTRICT read-only. | Attempt export/update/delete. | Out-of-scope operations are denied. |
| **RBA-27** | Session revoked, token still has valid `exp`. | Call resource API. | Matches revocation policy; report if immediate enforcement is impossible. |
| **RBA-28** | Valid workload, healthy node, wrong audience. | Call another tenant's API. | DENY trust/resource boundary. |
| **RBA-29** | Workload owner is Leaver, job still uses personal PAT. | Check API/credential activity. | Finding + migration/rotation per policy. |
| **RBA-30** | Two accounts for same canonical Person. | Self-approve privileged exception. | Block SoD/self-approval. |
| **RBA-31** | Reviewer became Mover/Leaver. | Use old approval link. | Recheck authority and deny/escalate. |
| **RBA-32** | Risk model/telemetry outage. | Production admin request. | Defined degraded mode; no blanket ALLOW. |
| **RBA-33** | Risk score LOW, client lacks device proof. | Call resource requiring device identity. | DENY/STEP_UP per policy; do not trust score alone. |
| **RBA-34** | Device cert revoked, old PEP cache remains. | mTLS/auth API. | Deny within committed propagation bound; log window and defect. |
| **RBA-35** | Transaction started when LOW, risk HIGH before commit. | Commit sensitive change. | Recheck at transaction boundary per policy. |
| **RBA-36** | Permitted user, export volume exceeds limit. | Call bulk export. | Limit/approval/deny per business policy. |
| **RBA-37** | Exception past `expiresAt`. | Use exception for high-risk action. | DENY/normal routing; no auto-extend. |
| **RBA-38** | Cross-tenant subject/device IDs share identical strings. | Attempt to access other tenant. | DENY via issuer/tenant namespace. |
| **RBA-39** | Risk scoring changes model version. | Replay labeled cases. | Hard gates preserved; drift/coverage report generated. |
| **RBA-40** | Risk engine returns STEP_UP, client ignores challenge. | Call action with original request. | DENY, no side effects. |

**Expected** must be bound to the organization's real policy. Not every PEP supports RESTRICT or QUARANTINE; systems lacking those capabilities must have an approved alternative, rather than assuming the feature exists.

### 34.2. Evidence per test case

~~~text
testRunId / testCaseId
policyId / version / riskModelVersion
subject / issuer / tenant / engagement or workload owner
device / session / resource / action
preconditions and signal timestamps
expected decision + expected enforcement
actual PDP decision
actual API/PEP outcome
traceId / evidenceRefs
cleanup and residual access verification
PASS / FAIL / BLOCKED / INDETERMINATE
~~~

**Do not count BLOCKED/INDETERMINATE as PASS**. If a critical telemetry source is offline, tests for sensitive resources must assess risk/fallback and record the gap, rather than inflating pass rates.

## 35. Qualitative, property-based, and failure-injection testing

### 35.1. Invariants worth verifying

~~~text
LOW risk cannot grant an entitlement that is absent.
TERMINATED subject cannot access protected resources.
REVOKED credential/session cannot authorize new actions.
Unapproved SoD conflict cannot be bypassed by scoring.
STEP_UP_PENDING cannot commit protected business action.
RESTRICT cannot be bypassed by direct API route.
Unknown mandatory signals cannot silently become known good.
Stale COMPLIANT cannot overwrite newer LOST.
Cross-tenant issuer/subject/device identifiers cannot collide.
Exception expiry must not create a renewed privilege.
Review decision cannot directly activate a privilege.
PEP outcome must match the security decision.
~~~

Property-based tests can generate combinations of subject/device/resource/action/time to verify invariants. **Do not use a copy of the same policy engine as the oracle** if both can share the same bug; use independent test cases derived from approved policy.

### 35.2. Failure injection in staging

- IdP sign-in service unavailable.
- UEM/EDR signal stale or missing.
- Policy engine latency exceeds timeout budget.
- SCIM connector returns error/retry.
- Risk events arrive late/out of order.
- Redis/session cache retains stale ALLOW.
- PAM elevation ends while API token remains unexpired.
- HRIS sends Leaver concurrently with token refresh.
- Authenticated log producer sends malformed schema record.
- Reviewer loses authority before approving.

### 35.3. Positive controls are as important as negative controls

If an engine DENYs everything, many negative tests will PASS, yet the system fails business needs. Verify that **legitimate users in low-risk conditions can access permitted resources**, and remediation/step-up paths can succeed when conditions are met.

### 35.4. Safety during exercises

Use staging, test tenants, synthetic data, test service principals, and authorized scenarios. Do not perform destructive actions in production, steal real tokens, spam real users with MFA, or disable real IAM policies to "test blocking". Test accounts/keys/sessions must have owners and undergo cleanup/readback.

## 36. KPIs for evaluating Risk-based access quality

A good system does not necessarily have the most DENYs; measure **correct decisions, sufficient signals, reasonable latency, and business impact**.

| KPI | Calculation/interpretation | What to watch out for |
| --- | --- | --- |
| **Policy coverage** | Required resources/actions with risk policy ÷ total scope. | Missing scope inflates results falsely. |
| **PEP enforcement coverage** | Resource paths checking actual enforcement ÷ paths needing protection. | PDP decision does not replace API checks. |
| **Risk signal freshness rate** | Decisions using in-TTL evidence ÷ decisions requiring evidence. | Do not count missing as fresh. |
| **Unknown/stale decision share** | Decisions missing mandatory signals ÷ total checks needed. | Missing telemetry is not safety. |
| **Step-up completion rate** | Legitimate challenges completed ÷ step-ups issued, segmented by context. | Low rate may indicate UX/outage issues. |
| **False-positive rate** | Findings verified mistaken ÷ conclusive findings. | Do not treat UNKNOWN as false positive. |
| **False-negative findings** | Bypasses/attacks discovered after policy ALLOW. | Requires ground truth sources and review. |
| **High-risk action block success** | Known disallowed high-risk actions blocked by PEP ÷ evidenced cases. | A single critical bypass can block release. |
| **Risk decision latency p50/p95/p99** | Time for PDP/PIP to serve requests by percentile. | Averages hide outliers. |
| **Risk propagation latency** | From signal observedAt to PEP enforcement. | Reveals residual access windows. |
| **Lifecycle revoke latency** | Leaver/Mover effectiveAt to actual deny at target. | Must be scoped per application. |
| **Privileged exception compliance** | Exceptions with owner/expiry/verification ÷ required exceptions. | Accepted does not mean resolved. |
| **Device high-risk access** | Requests ALLOWed from confirmed high-risk devices against policy. | Metric requires reliable evidence. |
| **Session residual risk** | Sessions/tokens remaining valid post-revoke against policy. | Do not infer from IdP disabled alone. |
| **User impact** | Support tickets, legitimate denials, recovery/reauth time. | Security must consider usability. |
| **Model/rule drift** | Shifts in signal distributions and outcomes across versions. | Policy/source changes can create artificial drift. |
| **Coverage gaps** | Apps/tenants/principal types insufficiently observed. | Do not report "0 issues" in blind spots. |

### 36.1. Hypothetical operating report example

~~~text
RISK-BASED ACCESS – ILLUSTRATIVE OPERATING REVIEW
As-of: 2026-12-01 10:00 +07:00

In-scope protected action paths: 120
Paths with integrated risk PEP: 110
Coverage: 110 / 120 = 91.67%

Decisions observed in scope: 50,000
ALLOW:     42,000
STEP_UP:    4,000
RESTRICT:   2,000
DENY:       1,700
REVIEW:       300
Total:     50,000

Decisions with missing/stale mandatory signal: 600
Confirmed critical API bypass defects: 2
Leaver post-effective-access confirmed findings: 1
Privileged exceptions overdue: 3
Missing protected paths: 10
Next actions:
  - Fix two API bypass defects before widening rollout.
  - Investigate one post-Leaver access incident.
  - Onboard ten uncovered paths and resolve stale telemetry.
  - Review three overdue privileged exceptions.
~~~

**Numbers are purely illustrative.** 50,000 decisions represent requests observed by integrated systems, not every access. Do not infer "84% ALLOW means 84% safe" or "91.67% coverage is passing" when critical bypasses exist.

### 36.2. Beware the denominator

If 110/120 PEP paths are protected while the remaining 10 paths include all production admin APIs, **count-based coverage** hides real exposure. Report **coverage by risk tier, application, credential/grant path, and sensitivity**, not just a single aggregate percentage.

## 37. Runbook for anomalous risk decisions

### Step 1 — Identify request and system

Collect `decisionId`, `traceId`, issuer/tenant, principalRef, resource/action, eventTime, policy/riskModel version, and PEP outcome. Do not copy raw tokens or credentials into tickets.

### Step 2 — Verify input data

Cross-check:
- Identity/Engagement from authoritative source.
- Device lifecycle and freshness; is it LOST/REVOKED/STALE?
- IdP/session/token assurance and issuer/audience.
- Current entitlements/SoD/approvals.
- Risk signal provenance/ingestion lag, including possibility of false positives.

### Step 3 — Classify the issue

| Type | Example | Handling direction |
| --- | --- | --- |
| **False positive** | Legitimate traveling user denied by Geo-IP. | Locate faulty threshold/correlation, provide valid verification path. |
| **False negative / bypass** | Admin API ALLOWs despite Leaver or revoked role. | Contain, file incident/defect, assess impact, and fix PEP. |
| **Telemetry issue** | EDR outage causes UNKNOWN risk. | Restore source, apply degraded policy and owner. |
| **Policy misconfiguration** | STEP_UP on action not supporting challenges. | Fix policy/PEP mapping, run regression tests. |
| **JML drift** | Old group/local grant remains after Mover. | Reconciliation and verified revocation. |
| **Credential compromise** | Token reuse or abused issuer trust. | Revoke/rotate, investigate resource access. |
| **Business exception** | Emergency requiring special workflow. | Independent escalation/approval, scope/TTL/audit. |

### Step 4 — Appropriate mitigation

May DENY resource, RESTRICT session, require step-up, revoke token family, isolate device, or route to human review per risk policy. Do not grant blanket admin or disable MFA for all users just to fix one false positive.

### Step 5 — Fix and verify

Run negative/positive/boundary tests, check actual API/PEP responses and business side effects. If the API executed an action against policy, assess **transaction/data changes that already occurred**; do not declare the incident closed merely because subsequent requests return DENY.

### Step 6 — Close case and feed back to model

Record root cause, impact, confidence, signal gaps, affected versions, remediation owner/dueAt, verifiedAt, and authorized policy/model changes. Do not delete original events when conclusions change.

## 38. Phased rollout and release gates

### 38.1. Phase 1: define scope and governance

1. Inventory apps, APIs, workforce/partner identities, service principals, and privileged paths.
2. Classify resources/actions by risk tier.
3. Identify data sources, owners, privacy/retention, and trust boundaries.
4. Author hard gates + signal freshness + escalation policies.
5. Prepare UX for step-up, restricted routes, and support for misblocked users.

### 38.2. Phase 2: observe and calibrate

1. Enable **observe-only/shadow policy** where feasible.
2. Measure missing signals, false positives, latency, and policy distribution.
3. Verify identity correlation and PrincipalType classification.
4. Run test cases for JML, device, MFA, session/token, PAM, and workloads.
5. Assess fairness/privacy and ensure policy owner decision authority.

### 38.3. Phase 3: risk-based enforcement

Can start with **well-controlled high-impact actions**, or roll out cautiously by app/tenant to limit disruption; strategy depends on recovery capability and risk appetite. Needed:
- Controlled A/B or canary without expanding access beyond policy.
- Monitor API bypasses, adverse user impact, and outages.
- Approved incident/rollback plan, never "rollback = disable all controls".
- Train Helpdesk/SOC/App owners on reason codes and remediation paths.
- Pre/post rollout evidence by policy version.

### 38.4. Phase 4: operations and continuous improvement

- Review thresholds/model drift and changing threats.
- Reconcile privileged, direct/local, group, and service credentials.
- Update owners, exception expiries, and support playbooks.
- Drill outages/emergencies, JML drift, and source tampering.
- Periodically review coverage by app, API, tenant, and principal type.

### 38.5. Risk-based release gates

| Gate | Expected condition |
| --- | --- |
| **Hard gate regression** | No test demonstrates LOW risk bypassing Leaver/entitlement/SoD. |
| **API enforcement** | Critical actions protected at server/resource. |
| **Session/token integration** | JML/security revocations not bypassed by active tokens per policy. |
| **Signal provenance** | Client spoofing and stale/unknown handling tested. |
| **Positive usability** | Legitimate users not blanket-denied outside policy. |
| **Audit completeness** | Decisions, policy version, and PEP results have evidence. |
| **Break-glass readiness** | Recovery has scope, TTL, alerting, and post-event review. |
| **Owner sign-off** | Risk, Security, IAM, and App owners approve scope and risk debt. |

These gates are **design templates**; final severity, thresholds, and authority are determined by the organization.

## 39. Operating model and division of responsibilities

| Role | Responsibility |
| --- | --- |
| **HRIS/People Ops** | Person, Engagement, Start/End/Move effectiveAt, HR data sponsor. |
| **IAM/IGA** | Identity correlation, entitlements, approvals, JML reconciliation. |
| **IdP/SSO owner** | Authentication, MFA assurance, sign-in/session signals, token lifecycle. |
| **UEM/MDM/EDR** | Device identity/posture/risk, evidence freshness. |
| **Application/API owner** | Resource classification, PEP, object-level authorization, and action audit. |
| **PAM/Security Ops** | Privileged activation, JIT/SoD, emergency access, and monitoring. |
| **Workload/Platform owner** | Service principals, issuers, deployment, and credential lifecycle. |
| **Detection/SOC** | Threat signals, incident validation, feedback loops, and false-positive review. |
| **Risk/Governance** | Appetite, exception policy, compensating controls, approval authority. |
| **Privacy/Compliance** | Data minimization, processing purposes, retention/access rights. |
| **SRE/Platform** | Reliability, latency, caches, circuit breakers, and continuity. |
| **Audit** | Evaluating evidence and control effectiveness, without altering raw logs. |

### 39.1. No "single team owns every risk field"

Account status from HRIS/IGA differs from device risk from EDR and transaction value managed by business applications. **Data contracts** are needed per signal: source owner, authority, version, freshness, error semantics, and traceability checks.

### 39.2. SoD in policy administration

Anyone creating exceptions or changing thresholds must not be able to grant themselves sensitive rights and self-certify safety. Require **change approval, auditing, independent review, and separation of policy administration from enforcement** according to risk level.

## 40. Common misconceptions and implementation mistakes

| Misconception/mistake | Why it is wrong | How to fix it |
| --- | --- | --- |
| **Risk-based = just adding MFA at login.** | Misses transaction/API/session changes. | Enforce policies at resource/action level and within sessions. |
| **Risk LOW means all permissions allowed.** | Risk differs from entitlement. | Enforce RBAC/ABAC/SoD hard gates before ALLOW. |
| **Having an admin role means always admin.** | Ignores JIT, session, device, and risk. | Privilege TTL, scope, approval, PEP. |
| **Managed device is trusted forever.** | Posture changes; devices get lost/compromised. | Fresh UEM/EDR/credential/lifecycle evidence. |
| **MFA challenge sent = verified.** | Challenge can be denied/timed out. | Verify factor outcome. |
| **Unfamiliar IP means definitely attacker.** | VPN/proxy/Geo-IP inaccuracies. | Multi-signal and user context. |
| **Missing signal = risk 0.** | Outages make the system permissive. | Explicit UNKNOWN/STALE policy. |
| **Score 80 means 80% chance of hack.** | Scores are often uncalibrated probabilities. | Document scale and calibration. |
| **Only need PDP to return DENY.** | App/API may bypass PEP. | Actual resource/transaction tests. |
| **SCIM 204 means session is cut.** | Provisioning and sessions differ. | Session/token/PAM/target readback. |
| **IdP disable cuts all SaaS access.** | Local sessions and PATs stay alive. | Multi-path revocation, effective-access evidence. |
| **Leaver can MFA to save the system.** | Lost eligibility cannot be bypassed via auth step-up. | Separate emergency governance and valid named actors. |
| **Risk score always scales accurately with risk.** | Models experience drift/false signals/bias. | Monitor, test, owner review. |
| **Overdue review auto-ALLOWs.** | Opens privileged doors without approval. | Independent escalation and deny/hold. |
| **Issuing new tokens refreshes old permissions.** | Stale JML/roles or refresh bypass. | Current authority check, token family constraints. |
| **Exceptions can live indefinitely.** | Uncontrolled standing bypass. | Scope, owner, expiry, compensating controls. |
| **No alerts means no problems.** | Collectors may be broken. | Source health, coverage, gap detection. |
| **Collect as much user data as possible.** | Privacy/retention risk. | Data minimization and purpose limitation. |
| **Approving a risk policy finishes the job forever.** | Roles, apps, threats, and data change. | Regression, monitoring, periodic review. |

## 41. Risk-based access practical checklist

### 41.1. Identity, permissions, and policy

1. Are **authoritative Person/Engagement or workload principals** and issuer/tenant namespaces clearly defined?
2. Are **risk signals** separated from **entitlements, authorization, and hard denies**?
3. Are **Joiner pre-Start date, Mover role loss, Leaver termination, and Rehire** checked accurately via effectiveAt?
4. Do all critical actions have **resource owners, classifications, and risk tiers**?
5. Do RBAC/ABAC, object/tenant scope, and SoD remain enforced even when score is LOW?
6. Do risk policies have **IDs/versions, owners, reason codes, and approval/change control**?
7. Do exceptions have **scope, time limits, approval authority, owners, and compensating controls**?

### 41.2. Signals and trustworthiness

8. Does every signal have **provenance, source authority, observedAt, TTL, and sourceVersion**?
9. Does the system distinguish **GOOD/BAD/UNKNOWN/STALE**?
10. Is it protected against **client-supplied risk scores, spoofed device trust, and cross-tenant identifiers**?
11. Are Geo-IP/network signals used with appropriate **uncertainty**?
12. Are **IdP/SSO, UEM/MDM, EDR, PAM, HRIS/IGA, apps, and threat feeds** checked within scope?
13. Do MDM/EDR outages and telemetry lag have clear **degraded policies**?
14. Is precedence logic in place to prevent old `COMPLIANT` events from overwriting newer `LOST`?
15. Have **privacy, data minimization, retention, and fairness** of signals been evaluated?

### 41.3. Enforcement and sessions

16. Are PDP decisions **enforced by PEPs at APIs/apps/resources**, not just the UI?
17. Is STEP_UP **bound to the right principal/action/resource** and re-evaluated upon completion?
18. Does RESTRICT actually block export/write/delete when allowing read-only?
19. Are **IdP sessions, RP/SP sessions, access/refresh token families, and resource authorization** distinguished?
20. Is there handling for **tokens/sessions still alive after Mover/Leaver/compromise**?
21. Does PAM/JIT have **eligibility, approval, SoD, TTL, target verification, and risk checks**?
22. Do workloads have **ownerTeam, credentials, scope, issuer, and runtime context** separate from user MFA?
23. Does continuity/break-glass avoid circular dependencies on failing IdP/MDM?

### 41.4. Testing, auditing, and improvement

24. Are **positive/negative/boundary/failure/concurrency** cases tested against PEP outcomes?
25. Are **API bypass, cross-tenant, stale signals, client spoofing, JML, SoD, and MFA fatigue** tested?
26. Are **revoked credentials/tokens** verified to be rejected by APIs per policy?
27. Are **false positives, false negatives, source gaps, user friction, and model drift** tracked?
28. Are **policy/model versions, evidenceRefs, decisions, reasons, and PEP results** logged without leaking secrets?
29. Do reports break down **denominators by resource/action/tenant/principalType/risk tier**?
30. Are **risk engine or telemetry outages** detected rather than reporting 0 alerts?
31. Does each high-risk finding have **severity, owner, dueAt, mitigation, and verified closure**?
32. Do changes to roles, device policies, IdP, SCIM, PAM, or APIs trigger **regression tests**?
33. Are **PASS, FAIL, BLOCKED, INDETERMINATE, and NOT_RUN** distinguished when tests lack evidence?
34. Do test users, tokens, JIT roles, and policy exceptions undergo **cleanup and readback**?
35. Is there a support channel for misblocked users that **preserves risk controls**?
36. Are reviews conducted **periodically or after material changes** under designated owner responsibility?

## 42. Conclusion: risk-based access is contextual access control, not an auto-granting scoring machine

A solid implementation connects:

~~~text
VALID IDENTITY LIFECYCLE AND ENTITLEMENTS
    Person / Engagement / Workload / Tenant
    Joiner – Mover – Leaver + RBAC / ABAC / SoD
                         ↓
TRUSTWORTHY RISK SIGNALS
    IdP / MFA / Session + Device / EDR + Behavior
    observedAt + freshness + provenance + uncertainty
                         ↓
PDP EVALUATES BY RESOURCE AND ACTION
    Hard gates first; risk tier + auth assurance
    ALLOW / STEP_UP / RESTRICT / DENY / REVIEW
                         ↓
PEP ENFORCES EFFECTIVE PERMISSIONS
    IdP / ZTNA / API / Application / PAM
    No API bypass or stale session grants
                         ↓
AUDIT, RECONCILIATION, AND FEEDBACK
    Decision/evidence + JML drift + incident response
    Metrics + calibration + privacy + exception expiry
~~~

**Key takeaway:** **Risk-based access incorporates contextual, temporal, and action-impact risk into access decisions**, rather than merely placing a score next to an account or prompting MFA on every login. Verify **valid identity and baseline permissions**, gather **IdP/SSO, device, session, behavior, and resource** signals with clear provenance/freshness, apply **policies by risk tier and action type**, and verify **PEP enforcement**. Within the **Joiner–Mover–Leaver** lifecycle, low risk **must not override** Start dates, terminations, entitlements, SoD, or credential revocations. Risk-based access only delivers real value when tied to **RBAC/ABAC, SCIM, PAM/JIT, service/workload identities, auditing, and residual access detection**, while governing **missing signals, false positives, privacy, exceptions, and incident recovery**.
