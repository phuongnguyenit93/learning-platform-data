# IAM Risks

## 1. Why Is IAM a Risk Management Discipline?

Imagine an enterprise with an HR system, an Identity Provider (IdP), email, source code repositories, a CRM, financial applications, and cloud resources. Employee **Huy** transfers from customer care to operations. Huy is granted the new role, yet the customer-data export permission from the old department remains. Several months later Huy leaves the company, IT locks the SSO account, and a personal access token belonging to Huy can still be used to call APIs.

In this scenario, at least three risks emerge:

1. **Privilege creep:** old permissions accumulate across role changes and exceed job needs.
2. **Residual access:** an access path remains after the employment relationship ends.
3. **Lack of detection and revocation proof:** looking only at IdP status can mislead the organization into concluding offboarding is complete.

**IAM risk (Identity and Access Management risk)** is the likelihood of loss occurring because identities, authentication credentials, accounts, access permissions, processes, or access control systems are not properly established, protected, used, modified, or revoked.

IAM risk can simultaneously affect:

- **Confidentiality:** data is read, extracted, or shared beyond authority.
- **Integrity:** data, transactions, source code, or configurations are modified without authorization.
- **Availability:** legitimate users cannot log in, systems are mistakenly locked, or services stop due to faulty revocation.
- **Accountability:** inability to determine who performed an action because permissions and accounts are shared or logs are incomplete.
- **Compliance and reputation:** inability to prove access was granted/revoked on a valid basis or failure to protect data under applicable obligations.

Within the **`SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`** module, the focus is reducing risk across **Joiner–Mover–Leaver (JML)**: verifying identities, creating accounts, granting permissions, reviewing upon role changes, and revoking upon relationship termination. **IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing** serve as coordinated control layers, not standalone silver bullets that eliminate all risk.

## 2. Distinguishing Threat, Vulnerability, Impact, and Risk

To govern IAM systematically, distinguish:

| Concept | Question | IAM Example |
| --- | --- | --- |
| **Asset** | What needs protection? | Customer data, payment APIs, source code repositories, IdP |
| **Threat** | Who or what could cause harm? | Credential thief, employee abusing privileges, integration failure |
| **Vulnerability** | Why can the threat be exploited? | Missing MFA, API lacking tenant checks, orphan accounts |
| **Threat event** | How does the risk scenario unfold? | Old token used to exfiltrate data after Leaver |
| **Impact** | If it occurs, what is the consequence? | Data breach, altered transactions, outage, compliance breach |
| **Likelihood** | How likely is the scenario under current conditions? | Depends on exposure, exploitability, and controls |
| **Inherent risk** | What is the risk before considering control effectiveness? | Broad admin rights on a payment system |
| **Residual risk** | After controls are applied, what risk remains? | Tokens not immediately revocable or legacy apps lacking connectors |

**Risk must not be equated with incident count.** A severe unexploited authorization flaw can still represent high risk. Conversely, numerous harmless failed login attempts are not automatically the system's top risk.

Conceptual explanatory formula:

```text
Risk ≈ Likelihood × Impact

Residual risk = Risk after accounting for the effectiveness
                and limitations of existing controls
```

This is **not a mandatory standard quantitative formula**. Organizations must define their own scales, evaluation criteria, and handling of uncertainty. Risk cannot be reliably derived merely by multiplying two arbitrary numbers.

## 3. IAM Risk Map Across the Lifecycle

| Stage / Layer | Risk Scenario | Primary Consequence | Key Controls |
| --- | --- | --- | --- |
| **Identity source** | Fake, duplicate, mis-owned, or stale identity status | Granting access to the wrong subject | Authoritative source, identity proofing, stable IDs |
| **Joiner** | Broad access or activation before effective date | Access beyond need | Appropriate birthright, approval, least privilege |
| **Authentication** | Phishing, session hijacking, or weak account recovery | Attacker logs in as legitimate user | Phishing-resistant MFA where feasible, session controls |
| **Authorization** | IDOR/BOLA, cross-tenant access, overly broad roles | Unauthorized data access/modification | Backend permission checks, RBAC/ABAC |
| **Mover** | Old permissions unrevoked on role change | Privilege creep, SoD violations | Desired-state diff, revoke, access reviews |
| **Leaver** | IdP locked while target tokens/accounts stay active | Residual access | Deprovisioning, token/credential revocation, reconciliation |
| **Non-human identity** | Ownerless service accounts, long-lived API keys, leaked secrets | Hard-to-attribute machine access | Owner, workload federation, rotation, decommission |
| **Privileged access** | Standing admin rights or abused break-glass | Broad blast radius | PAM, JIT, approvals, session monitoring |
| **IAM infrastructure** | IdP/connector outage or compromise | Loss of access or erroneous grants/revocations | Resilience, least privilege for automation, alerts |
| **Audit** | Drift invisible or lacking evidence | Failure to detect/remediate risk in time | Correlation, reconciliation, log protection, assigned owner |

This table serves as orientation. Practical priority depends on data sensitivity, system scope, exposure, and existing controls.

## 4. Risks from the Identity Source of Truth

An IAM workflow is only as trustworthy as its input events and attributes. Especially in JML, the **authoritative source** determines whether an identity remains valid.

### 4.1. Unverified Identity Risk

An admin creates an IdP account for an email address not yet tied to a contract or verified subject. If IAM auto-assigns default groups by email domain, that account can access applications with no business basis.

**Controls:**

- Define sources per identity type: HRIS for employees, contract system/sponsor for contractors, service catalog for workloads.
- Maintain stable identity IDs and explicit authority to create/restore records.
- Vet sponsors, effective dates, and relationship types before granting access.
- Check duplicate accounts and rehire cases; never auto-restore old permissions.

### 4.2. Mis-Mapping an Account to the Wrong Person

If email is used as the sole unique key, name changes, email reuse, or tenant moves can link a target account to the wrong identity.

For example, `finance.shared@example.org` once belonged to contractor A and is later assigned to person B. If a connector auto-matches accounts by email without verifying source IDs, B may inherit A's account or data.

**Controls:** use immutable internal IDs within clear scopes, map by source/tenant/account ID, record linkage provenance, and reconcile orphan accounts.

### 4.3. Delayed or Conflicting Data Risk

HRIS changed `department=Finance`, yet the IdP still says `Support`. Apps using the stale attribute for authorization may keep allowing access to the former department's resources.

**Controls:** attribute-level authority matrix, event versioning, effective-time controls, attribute refresh mechanisms, reconciliation, and alerts when drift exceeds thresholds.

The authoritative source determines the **desired state**; actual state in applications must still be observed separately.

## 5. Joiner Risks: Granting Too Early, Too Much, or to the Wrong Person

**Joiner** is the process of verifying, creating identities/accounts, and granting needed permissions when a subject begins an organizational relationship.

Common errors:

1. **Uncontrolled pre-provisioning:** accounts prepared before the start date already hold access to sensitive data.
2. **Overly broad birthright:** all new hires in a general group can view financial data or admin rights.
3. **Insufficient title-based grants:** a role named `Engineer` is treated as equivalent to production access even when duties do not require it.
4. **Missing duplicate checks:** one employee has two accounts, with one outside the lifecycle.
5. **Out-of-band manual grants:** service owners add roles directly without IAM visibility.
6. **Cancelled onboarding:** candidate declines or does not start, yet the pending account persists.

### Joiner Example with Standard and Exception Access

| Need | Risk-Reduction Approach | Evidence to Verify |
| --- | --- | --- |
| Email, time tracking, intranet | Birthright for active employees | Account matches right subject, effective on start date |
| Support team CRM | Team-scoped RBAC `SupportAgent` | Actual role/tenant and API enforcement |
| Production log read | Separate request/approval, narrow time-bound access | Owner, expiration, grant/revoke readback |
| IdP administration | PAM, appropriate approver, SoD | Excluded from baseline, privileged logs retained |

**Residual risk:** even if the grant decision is right, provisioning may fail or target the wrong account. Therefore verify target-system outcomes and do not treat `APPROVED` status as permissions accurately provisioned.

## 6. Mover Risks: Privilege Creep and Conflicting Permissions

**Mover** is often the stage that generates residual access: someone changing departments, teams, projects, or duties gets new permissions without losing old ones.

An employee transferring from Support to Finance:

```text
Current permissions:
  {crm.ticket.read, crm.ticket.update, docs.read}

Target permissions:
  {finance.report.read, docs.read}

Permissions to evaluate for revocation:
  {crm.ticket.read, crm.ticket.update}

Permissions to grant upon approval:
  {finance.report.read}
```

### Why Is Mover Harder to Control Than Set Subtraction?

- A permission may come from **nested groups, direct roles, or inherited cloud policies**.
- An employee may validly keep project access, but it needs an **owner, reason, and expiration**.
- A `department` change might not yet be reflected in app tokens/sessions.
- New and old permissions may combine to violate **Separation of Duties (SoD)**.
- The target system may accept a group-removal command while another grant path remains.

SoD example: one person both creates payee details and has permission to self-approve transactions. Both permissions may be valid in separate roles, yet **combining** them increases fraud and error risk.

### Mover Controls

1. Receive authoritative change events with effective dates.
2. Recompute **desired access** from new roles, ABAC, project rights, and approvals.
3. Read **actual effective access** from target systems, including direct and indirect grants where possible.
4. Check SoD and privileged rights; do not auto-grant before required justification exists.
5. Revoke old permissions; for handover rights, set expiry and an owner.
6. Reconcile actual permissions and resolve unrevoked exceptions.

**Appropriate KPI:** count of active permissions outside the target entitlement set after Mover, especially on sensitive systems—not merely the count of closed transfer requests.

## 7. Leaver Risks: Residual Access After Relationship Termination

**Leaver** is the stage for revoking access when a person leaves the organization, a contractor's agreement ends, or a workload retires.

A dangerous mistake is treating **IdP lockout** as synonymous with **all access revoked**. In practice, access paths can persist via:

| Access Path | Why Can It Persist? | Risk-Reduction Action |
| --- | --- | --- |
| **Local SaaS accounts** | App maintains independent state and credentials | Deactivate/deprovision via SCIM/API or controlled workflow |
| **Existing web sessions** | Sessions have lifetimes independent of new logins | Session revocation or in-app blocking controls |
| **OAuth refresh tokens** | Clients can obtain new tokens if unrevoked | Revoke per IdP/authorization server capability |
| **Issued access tokens** | Self-contained JWTs may still be accepted by resource servers until expiry | Appropriate TTL, introspection/revocation/status checks where supported |
| **PATs/SSH keys/API keys** | Credentials may not depend on SSO sessions | Revoke or rotate related credentials |
| **Cloud IAM roles** | Assigned directly or via groups separate from IdP | Reconcile all effective roles/policies |
| **Special admin accounts** | Independent login or delegation paths | PAM, privileged inventory, revoke per procedure |
| **Service ownership** | Automations and machine accounts may be managed by that person | Transfer owner, evaluate and revoke related credentials |

### Revocation Time Is the Risk Factor

Distinguish between:

- `effectiveAt`: when the relationship ends per authoritative source;
- `processedAt`: when IAM processes the event;
- `enforcedAt`: when the target system actually blocks access;
- `verifiedAt`: when blocking is confirmed.

If HRIS records Leaver at 18:00 but the cloud account is blocked only at 22:00, that is a **four-hour residual access window** in that system; it cannot be considered completed at 18:00.

### Emergency Revocation and Retention

High-risk events may require rapid lockout via an authorized contact without waiting for non-critical handover tasks. On the other hand, **disabling access does not mean immediately deleting data**: records and logs can be retained under policy without keeping active permissions.

## 8. Authentication Risks: Account and Session Takeover

Even a strong authorization system fails if an attacker obtains a privileged user's credentials or session.

### Common Scenarios

| Scenario | Weakness | Consequence |
| --- | --- | --- |
| **Phishing** | User enters credentials on fake page | Attacker takes over account |
| **Password reuse / credential stuffing** | Leaked password reused across services | Account accessed without authorization |
| **MFA fatigue / social engineering** | User tricked into approving prompts or sharing codes | Bypasses additional authentication step |
| **Weak account recovery** | Helpdesk or self-service reset insufficiently verifies identity | Attacker links a new authenticator |
| **Session theft** | Stolen cookies/refresh tokens | Can use session without knowing password |
| **Unrevoked credentials** | Long-lived or ownerless keys/tokens | Residual access after Mover/Leaver |
| **Too many admin accounts** | Privileged credentials with broad blast radius | Wide impact upon compromise |

### Control Layers

- Prefer **phishing-resistant authentication** such as passkeys/WebAuthn/FIDO2 when appropriate and supported.
- Apply risk-based MFA; review **recovery methods** because weak recovery can nullify strong MFA.
- Protect sessions, refresh tokens, and cookies; limit lifetimes and revoke by design.
- Require **step-up authentication** for sensitive actions when needed, without confusing strong auth with business authorization.
- Monitor authenticator changes, anomalous logins, risky sessions, and privileged actions.
- On Leaver events or credential incidents, address both login paths **and** potentially still-valid tokens/sessions.

**MFA reduces takeover risk; it does not fix over-provisioned permissions.** A validly authenticated account can still be abused if roles and access scope are wrong.

## 9. Authorization Risks: Valid Login, Over-Privileged Access

**Authentication (AuthN)** verifies identity; **Authorization (AuthZ)** decides whether the subject may perform an action on a resource in the current context.

Critical AuthZ flaws:

1. **Broken object-level authorization (BOLA/IDOR):** API only authenticates the user without checking permission on the **specific object**.
2. **Broken function-level authorization:** admin endpoints lack role/permission checks.
3. **Cross-tenant access:** missing tenant filter when querying or reading data.
4. **Mass assignment / unauthorized field updates:** allowing users to alter attributes outside their authority.
5. **Overly broad roles:** an `AllEmployees` group can view sensitive data.
6. **Stale policy/cache:** ABAC uses department/role from an old session after Mover/Leaver.
7. **Frontend-only controls:** hiding buttons or routes while the API still accepts direct calls.

### BOLA Example

User A logs in and calls:

```http
GET /api/invoices/INV-100 HTTP/1.1
Authorization: Bearer <redacted>
```

The app only validates the token and fetches the record by ID. A changes the URL to `INV-101` belonging to another tenant and reads the invoice. This is an **object-level** authorization bug even though AuthN worked perfectly.

### Controls at the API

An illustrative policy:

```text
PERMIT invoice.read WHEN
    subject.isAuthenticated == true
    AND subject.lifecycleStatus == "active"
    AND subject.hasEntitlement("invoice.read")
    AND subject.tenantId == resource.tenantId
    AND subject.region == resource.region
    AND resource.classification IN subject.allowedClassifications
ELSE DENY
```

This is **pseudocode**, not a specific product's syntax.

- **RBAC** helps manage roles and duty-aligned entitlement sets.
- **ABAC** adds tenant, region, resource type, and session-context constraints.
- **PEP (Policy Enforcement Point)** must enforce decisions at the backend/API; a PDP (Policy Decision Point) may assist with evaluation.
- **Deny by default** when trusted basis or matching allow rules are absent.

**Never use client-supplied role claims** as permission grounds. Issuer, audience, token validity, attribute sources, and resource relationships must be verified per protocol/architecture.

## 10. IdP, SSO, and Federation Risks

**IdP and SSO** unify authentication, yet simultaneously become high-impact components affecting many applications.

### Typical Risks

| Risk | Scenario | Mitigation |
| --- | --- | --- |
| **Compromised IdP** | Attacker modifies groups, trust config, or issues unauthorized sessions | Admin protection, PAM, strong MFA, change monitoring, separation of duties |
| **OIDC/SAML misconfiguration** | App accepts improper issuer/audience or assertions | Verify signatures, issuer, audience, expiry, nonce/state, and conditions |
| **SSO account mis-mapping** | Matching by reused email addresses | Use appropriate subject ID/source, verify account mappings |
| **Single point of failure** | IdP or IdP connectivity outage blocks login to many apps | HA/DR design, monitoring, runbooks, and controlled emergency paths |
| **Privilege propagation** | Erroneous IdP group synced across multiple apps | Approval for sensitive group changes, reconciliation, alerts |
| **Residual sessions/tokens** | IdP status changed while app sessions remain active | Session/credential lifecycle, lifetimes, and proper revocation mechanisms |

In OIDC, **ID tokens** carry user authentication results to the client; **OAuth access tokens** are for accessing resource servers under an authorization grant. APIs must not mistakenly accept ID tokens as access tokens. Resource servers must validate tokens meant specifically for them and check resource permissions.

### Availability Risk and Break-Glass

During an IdP outage, legitimate users lose access, creating pressure to open insecure bypasses. **Break-glass accounts** support emergency recovery, yet are themselves high-risk privileged accounts.

Required controls: minimal scope, strong credential protection, secure storage, restricted operators, activation alerts, logging/post-use audit, and periodic recovery testing.

## 11. SCIM and Provisioning Connector Risks

**SCIM 2.0**, connectors, and admin APIs support creating, updating, and disabling accounts/groups. They connect **JML events** to target systems, so bugs at this layer can cause widespread permission drift.

### Risks to Distinguish

- **Mis-targeted provisioning:** wrong account or tenant mapping, creating duplicate accounts.
- **Over-privileged connectors:** connector credentials hold full admin rights across the entire app; compromise causes wide impact.
- **Incomplete sync:** app accepts only partial attributes/groups, or lacks session handling.
- **Partial failure:** IdP is locked while SaaS returns an error; workflow falsely finishes while app stays active.
- **Out-of-order events:** older Mover arrives after Leaver and accidentally reopens access.
- **Manual drift:** permissions edited manually in the target app outside IAM.
- **Provisioning loops:** two systems both authorized to write attributes overwrite each other endlessly.
- **API rate limits/outages:** JML queues lag, especially dangerous for revocation requests.

### SCIM Deactivation Example

```http
PATCH /scim/v2/Users/6a0bd642-4492-48c6-91e0-f9638c9657ad HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <redacted>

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
```

This request expresses setting a SCIM User's `active` attribute to `false`. **Whether the app immediately revokes sessions, tokens, and local permissions still depends on the implementation**. Therefore test and reconcile results rather than relying solely on HTTP 200/204.

### Connector Controls

1. Apply **least privilege** to provisioning tokens/credentials and restrict tenant scope.
2. Protect secrets in a proper vault; maintain owner, rotation, and revocation procedures.
3. Use event IDs/versions and **idempotent** operations to handle duplicates safely.
4. Implement retries with backoff, dead-letter handling, alerts, and an accountable owner.
5. Run **readback/reconciliation** comparing desired and actual states.
6. Monitor connector configuration changes and anomalous bulk change batches.
7. Test state-transition rules for suspended, terminated, and rehire accounts.

## 12. Service Account and Non-Human Identity Risks

**Non-human identities (NHIs)** include service accounts, workloads, bots, API-calling apps, pipelines, and automations. They typically maintain continuous access, involve little human interaction, and may use automated credentials.

### Prominent Risks

| Risk | Example | Consequence |
| --- | --- | --- |
| **Ownerless** | Service account retains production rights after creating team disbanded | Nobody reviews or revokes it |
| **Long-lived secrets** | API key stays in old environment variables for years | Hard to detect leaks and revoke |
| **Shared credentials** | Multiple pipelines share one key | Cannot trace which workload called an API |
| **Overprivileged roles** | Bot only needs queue read yet has storage admin | Larger blast radius if token leaks |
| **Secrets in repos/logs** | Key accidentally committed or printed to logs | Higher likelihood of unauthorized use |
| **Untied decommissioning** | Container deleted while principal, key, and IAM policy remain | Orphan machine permissions |
| **Broad trust policies** | Workload from another environment can impersonate service principal | Cross-environment / cross-tenant access |

### JML Controls for Workloads

- **Joiner:** identify service catalog entry, owner, purpose, environment, principal, and least privilege.
- **Mover:** when team, environment, or function changes, re-evaluate roles, trust relationships, and credentials.
- **Leaver:** when retiring a service, revoke associated principals/roles/keys/certs/trusts and verify they no longer work.
- **Review:** periodically review unused accounts, broad roles, non-expiring credentials, and changed owners.

Prefer **workload identity federation**, short-lived tokens, or environment-attested credentials where supported. This reduces the need for long-lived static keys, yet **does not replace** least-privilege policies and trust controls.

If a service account owner resigns, **transfer ownership and review credentials** for active workloads; do not mechanically delete accounts running live business services.

## 13. Privileged Access and Emergency Account Risks

Privileged access can allow modifying security settings, exporting large datasets, issuing tokens, administering the IdP, or changing cloud policies. A small mistake with such privileges can have massive impact.

### Risk Characteristics

- Admin permissions granted **standing (permanently)** for tasks needed only occasionally.
- Requesters can **self-approve** their own privileges.
- Admin accounts also used for daily email/browsing, expanding phishing exposure.
- Shared accounts lacking individual accountability.
- Emergency access lacking activation criteria, logging, and post-use audit.
- Special privileges remaining valid after Mover or Leaver.

### Mitigation Measures

**Privileged Access Management (PAM)**, **Just-in-Time (JIT)**, and **Just-Enough-Administration (JEA)**—or equivalent capabilities—reduce privilege duration and scope. Combine:

- Approval from authorized owners/resource owners and SoD checks.
- Strong/step-up authentication commensurate with risk.
- Granting access only to needed actions/resources.
- Short lifetimes with automatic revocation and post-expiry verification.
- Monitoring admin sessions/actions per policy and privacy rules.
- Reviewing exceptions and testing recovery capabilities during IdP/PAM outages.

**JIT does not mean automatically safe.** A badly scoped JIT request or unverified subject can still grant dangerous privileges; proper policies, approvals, and enforcement are essential.

## 14. Risks from Contractors, Partners, and External Identities

External identities typically have finite engagement windows and multi-party accountability: the vendor, internal sponsor, and application owner.

Risk scenarios:

1. **Contract ends without a Leaver event:** sponsor fails to renew/close the contract on time; the account stays active.
2. **Permissions reused for a new project:** old permissions have a different scope yet go unreviewed.
3. **Sponsorless guest accounts:** nobody is accountable for deciding to keep or revoke.
4. **Using third-party federated identities:** organization relies on partner auth/attributes without verifying trust and limits.
5. **Overly broad cross-tenant sharing:** access to docs, groups, or apps given to guests beyond intended scope.
6. **Vendor personnel turnover:** a new person uses the previous person's account/credentials, destroying accountability.

Mitigate via contract-bound access deadlines, mandatory sponsors, verified onboarding, resource/tenant-scoped RBAC/ABAC, periodic reviews, and revocation when engagements end.

For sensitive privileges, define **who may verify external information**, which identity data must stay fresh, and an emergency blocking option when risk is detected.

## 15. Audit and Observability Risks

An organization may deploy many controls yet still not know whether they work if logs and reconciliation are unreliable.

### Common Weaknesses

- Logs only record “revoke command sent” without recording actual target state.
- Cannot link `person-204` to `crm-user-77` and related tokens.
- Cannot tell whether access came from a group, role, exception, or manual edit.
- Failed events are dropped from queues or lack an owner.
- Admins can edit/delete logs without leaving a trace.
- Logs contain access tokens or excessive personal data.
- Access reviews mark “completed” even though rejected permissions remain active.

### What an Audit Record Must Answer

**Who → received what decision → on which resource → why → when → enforced where → verified yet?**

Illustrative log example:

```json
{
  "eventType": "access.entitlement.revocation",
  "eventId": "iam-evt-901",
  "sourceEventId": "hr-leaver-812",
  "identityId": "person-204",
  "targetSystem": "crm",
  "targetTenant": "company-prod",
  "accountId": "crm-user-77",
  "entitlement": "customer.export",
  "reason": "employment-ended",
  "actor": "iam-automation",
  "policyVersion": "policy-2026-11",
  "result": "verified",
  "effectiveAt": "2026-11-23T09:00:00Z",
  "enforcedAt": "2026-11-23T09:00:16Z",
  "verifiedAt": "2026-11-23T09:00:20Z",
  "correlationId": "jml-req-882"
}
```

This is an **illustrative schema**, not a universal requirement across all platforms. Real audits may split records linked by correlation ID. Protect integrity, restrict read access, manage retention periods, and **never log secrets, passwords, or bearer tokens in plaintext**.

### Access Reviews Are Detective and Corrective Controls

Reviews are meaningful when managers/resource owners verify **actual permissions**, decide to keep or revoke, and revocations are **executed and verified**. A review report showing only approval click counts does not prove residual access was eliminated.

## 16. Threat Model: From Lifecycle Failure to Unauthorized Access

A risk chain can start from a normal business event and turn into a security incident:

```mermaid
flowchart TD
    J["Employee changes dept (Mover)"] --> S["HRIS updates accurately"]
    S --> M{"Does IAM recompute and revoke old access?"}
    M -->|"No"| P["Old permissions remain present"]
    M -->|"Yes"| X["Send revoke to target system"]
    X --> V{"Read back effective access?"}
    V -->|"No / error"| P
    V -->|"Yes, access gone"| OK["Residual risk reduced"]
    P --> T["Credentials or sessions still usable"]
    T --> A["User or attacker accesses old data"]
    A --> I["Confidentiality / integrity / compliance impact"]
```

When threat modeling, do not only ask **“Who can log in?”**, also ask:

- **Which subjects** have access paths to sensitive data or actions?
- Is the access path formed via **groups, roles, tokens, API keys, trusts, delegation, or local accounts**?
- Which conditions must cause that access path to expire?
- If the source system, connector, or target app fails, what happens?
- Can we **detect**, **block**, **revoke**, and **prove** the final state?

Effective controls can reside in multiple places: identity source, policy, provisioning, resource server, PAM, or monitoring. Never build a single control point and assume every access path is eliminated.

## 17. Assessing Risk Levels and Prioritizing Remediation

### 17.1. Define Concrete Scenarios

Avoid vague risk entries like “IAM might be insecure.” A good scenario specifies **asset, subject, access path, weakness, and consequence**.

Example:

> “Contractor accounts in the reporting system remain active after contract expiration because there is no Leaver feed from the contract system; the accounts hold customer-data export permissions, creating a data exposure risk.”

This scenario allows designing clear controls, owners, and metrics.

### 17.2. Illustrative Qualitative Priority Matrix

Use likelihood and impact to guide prioritization:

| Impact \ Likelihood | Low | Medium | High |
| --- | --- | --- | --- |
| **Low** | Low | Low–Medium | Medium |
| **Medium** | Low–Medium | Medium | High |
| **High** | Medium | High | Very High |

This is only an **illustrative scale**, not a standard scoring model for every organization. Criteria must be defined per level; cloud admin access risk cannot be equated to a delayed doc-read grant merely by label name.

### 17.3. Factors to Consider

- **Sensitivity** of data and ability to alter resources.
- **Scope/breadth of access:** one resource, one tenant, or the entire organization?
- **Exploitation path:** internet-exposed, internal-only, via user account, or via workload?
- **Detectability:** are there logs/alerts and an assigned owner?
- **Residual window:** minutes, hours, or months?
- **Existing controls:** MFA, ABAC, PAM, short sessions, reconciliation, and verified effectiveness.
- **Remediability:** are there revoke APIs, readback, runbooks, and an accountable team?
- **Business constraints:** could a false lockout disrupt critical service availability?

A formally **accepted** risk still requires an owner, rationale, review deadline, and limits; never use “accepted” status to ignore ownerless orphan accounts.

## 18. Example Risk Register for IAM Lifecycle

A risk register must track risks from detection through remediation:

| ID | Scenario | Impact | Planned Controls | Owner | Required Evidence |
| --- | --- | --- | --- | --- | --- |
| R-01 | Leaver keeps SaaS account after departure | Data exposure | SCIM/API revoke, overdue alerts | IAM + app owner | Inactive account readback |
| R-02 | Mover accumulates old team roles | Over-privilege/SoD | Desired-state diff, access review | IAM + manager | Post-change effective access |
| R-03 | Admin account lacks strong MFA | Privilege takeover | Phishing-resistant MFA, PAM, JIT | Identity Security | Enrollment report and testing |
| R-04 | API allows reading cross-tenant invoices | Multi-tenant exposure | Object-level ABAC/backend checks | API owner | Negative tests and decision logs |
| R-05 | Service account has ownerless key | Residual machine access | Ownership, rotation, workload federation | Platform owner | Inventory and revoke evidence |
| R-06 | Connector fails yet workflow reports done | Access drift | Retries, reconciliation, alerts | IAM Operations | Per-target execution outcomes |
| R-07 | IdP downtime lacks recovery plan | Loss of access availability | HA/DR, runbook, controlled break-glass | Identity Platform | Drills and recovery results |

These values illustrate how to structure a risk register, not a claim that a specific organization has these flaws.

### A Practical Risk Item

```yaml
riskId: R-02
title: "Residual entitlement after department change"
asset: "CRM customer records"
scenario: "Mover retains legacy export permission"
riskOwner: "CRM application owner"
controlOwner: "IAM operations"
desiredControls:
  - "Authoritative Mover event"
  - "Role diff and SoD check"
  - "Target-side entitlement reconciliation"
evidence:
  - "HR change event"
  - "Policy decision and approval"
  - "CRM role readback after revocation"
reviewCadence: "risk-based"
status: "mitigation-in-progress"
```

This data is illustrative, not a mandatory schema. Real implementations should add inherent/residual ratings, target dates, action owners, remediation status, and approval decisions.

## 19. Control Design: Preventive, Detective, and Corrective

An IAM risk problem typically requires three control layers:

| Control Type | Objective | Examples |
| --- | --- | --- |
| **Preventive** | Reduce chance of mis-provisioning or account takeover | Identity proofing, MFA, approvals, RBAC/ABAC, SoD, least privilege |
| **Detective** | Know when permissions/actions exceed policy or systems drift | Reconciliation, auditing, admin role alerts, access reviews, orphan detection |
| **Corrective** | Return actual state to policy compliance | Revoke, deprovision, rotate secrets, terminate sessions, retry/escalation |

An example for residual permissions after Mover:

- **Preventive:** recompute target entitlement set and auto-revoke old groups.
- **Detective:** periodically reconcile CRM roles against updated job roles.
- **Corrective:** generate owned revoke tasks, alert if overdue, re-verify target roles.
- **Evidence:** retain source event, connector result, and CRM permission readback.

### Desired State, Actual State, and Acceptable Latency

For an entitlement:

```text
Desired state = Permissions allowed per JML + policy + approvals
Actual state  = Permissions actually active in the target system

Drift = Difference between actual and desired state
```

Drift may not always be fixable instantaneously in distributed systems, yet IAM must **detect and explicitly manage latency**. Sensitive privileges may need emergency blocking or compensating controls while a target fails.

## 20. Incident Handling Scenario: Detecting an Active Token After Leaver

Suppose HRIS confirms employee **Minh** left at 18:00. The IdP is locked on time, yet an API detects Minh's personal access token being used at 18:15.

Handling steps should include:

1. **Verify signal:** which token/principal, which request, which resource, and what actual access result occurred?
2. **Containment:** use supported mechanisms to revoke the token, lock the target account, or block access at the API/resource server; prioritize protecting high-risk resources.
3. **Scope assessment:** identify linked accounts, sessions, API keys, roles/groups, and inherited permissions for that identity.
4. **Root cause investigation:** did a provisioning connector fail, was the token missing from inventory, did the app keep a session, or was mapping wrong?
5. **Durable remediation:** fix the Leaver workflow, add readback, credential revocation mechanisms, alerts, and retries.
6. **Verification:** confirm the token can no longer be used per platform mechanisms and target accounts/entitlements match policy.
7. **Evidence preservation and postmortem:** timestamps, affected resources, responder, control gaps, and actions to prevent recurrence.

Do not attempt to use someone else's credentials as an unauthorized “test.” Verification must use organizationally authorized tools/checks without increasing secret exposure risk.

### What If the Target System Is Unavailable?

A connector may report an error while the target account remains active. The workflow should indicate **partial failure**, assign an owner, and evaluate compensating blocks. Avoid marking “Leaver completed” when only part of the tasks have been verified.

## 21. Measuring and Alerting on IAM Risk

Metrics should reflect **actual permissions and access paths**, not just ticket volume.

| Metric | Risk Governance Meaning | Common Pitfall |
| --- | --- | --- |
| **Leaver revocation latency** | Time from departure effective time until each target confirms blocked | Measuring command dispatch instead of actual block |
| **Mover residual entitlement count** | Permissions outside desired state after role change | Counting only IdP groups, ignoring local app permissions |
| **Orphan account rate** | Accounts not linked to valid identity/owner | Excluding service accounts and guests |
| **Privileged standing access** | Principals holding permanent privileges | Failing to separate needed rights from overdue exceptions |
| **Expired exception still active** | Expired permissions still usable | Checking `expiresAt` in tickets without readback |
| **MFA/phishing-resistant coverage** | Percentage of in-scope accounts meeting required auth methods | Counting any MFA regardless of method and risk tier |
| **Provisioning failure/age** | Failed grant/revoke tasks and unresolved age | Reporting only API success rates |
| **Access review remediation completion** | Revoke decisions executed and verified | Counting people who finished clicking reviews |
| **Workload owner/credential coverage** | Percentage of NHIs with proper owner, scope, expiry/rotation | Omitting legacy or uncataloged pipeline accounts |
| **Authorization negative-test coverage** | Coverage testing privilege escalation, BOLA, cross-tenant denial | Testing only valid users accessing allowed data |
| **IAM recovery exercise outcomes** | Ability to restore IdP/connectors without dangerous bypasses | Having DR docs without ever testing them |
| **Audit linkage coverage** | Whether events correlate source, policy, target, and verification | Having logs that cannot join by identity |

### Setting Priority-Based Alerts

Signals warranting rapid alerting:

- Accounts belonging to `terminated` identities still active in sensitive apps.
- Anomalous admin grants outside workflow or post-Mover.
- Failed/overdue deprovisioning connectors.
- Ownerless, overdue, or anomalously active NHI credentials/tokens.
- New authenticators added to sensitive accounts or unscheduled break-glass usage.
- A principal accessing unusually many tenants or triggering repeated access denials.

Alert thresholds and frequency must reflect normal baselines, potential impact, and response capacity; noisy alerts without owners degrade detection capability.

## 22. Practice: Threat Modeling a JML System

Consider a system with:

- HRIS as Joiner/Mover/Leaver source for employees.
- IAM orchestrator computing access via RBAC/ABAC.
- IdP providing SSO login and MFA.
- SCIM connector syncing accounts/groups to the CRM.
- Cloud IAM managing service accounts and production permissions.
- Audit pipeline collecting changes and actual states.

### Question 1: Where Are the Trust Boundaries?

```mermaid
flowchart LR
    H["HRIS / business source"] -->|"Verified events"| O["IAM / IGA"]
    O -->|"SCIM/API"| A["SaaS/CRM"]
    O -->|"Account / group"| I["IdP"]
    I -->|"OIDC/SAML"| A
    W["Service catalog"] -->|"Workload event"| O
    O -->|"Role/policy"| C["Cloud IAM"]
    A -->|"Readback/audit"| R["Reconciliation / SIEM"]
    C -->|"Readback/audit"| R
    I -->|"Auth events"| R
```

At every arrow, verify:

- Who is permitted to send changes, and what is the source evidence?
- What if messages are delayed, duplicated, or out of order?
- How broad are the integration credentials' permissions?
- Are tenant, account ID, and target resource scope validated?
- On error, who is alerted and how quickly must it be handled?
- Is there reliable data proving the final state?

### Question 2: Test Three Negative Scenarios

**Scenario A – Mover:** HRIS changes department, IdP updates groups, yet CRM retains data export rights via a direct role.

Expected: reconciliation spots permissions outside desired state, generates a revoke, and verifies effective access in CRM.

**Scenario B – Leaver:** IdP disables the account, yet an already-issued access token is still accepted by the app.

Expected: token revocation/lifetime limits and risk-based resource server controls; never report completion while valid access paths remain.

**Scenario C – Workload:** a pipeline stops running, yet a cloud principal with admin permissions remains.

Expected: service catalog/decommission emits an event, the owner is accountable, and roles/credentials are revoked with evidence.

### Question 3: What Evidence to Retain?

Capture the chain:

```text
Authoritative event
  -> Identity/account mapping
  -> Policy / approval
  -> Target entitlement set
  -> Changes in each target system
  -> State readback
  -> Remaining drift / remediation / exception closure
```

This forms the basis for measuring residual risk and assessing whether controls actually operated.

## 23. Misconceptions to Avoid

| Misconception | Why Is It Wrong? | Proper Approach |
| --- | --- | --- |
| “Using SSO makes IAM secure” | SSO handles federated auth, not right permissions or revoked accounts | Combine AuthN, AuthZ, provisioning, and governance |
| “Enabling MFA eliminates account takeover” | Phishing, session theft, and weak recovery can still occur | Strong MFA, session controls, monitoring, and secure recovery |
| “SCIM returning 200 means access is gone” | Accounts/sessions/tokens and local permissions may not revoke as expected | Readback and per-app behavior testing |
| “Only add new roles on Mover” | Accumulating old roles creates residual access | Recompute desired state and revoke old permissions |
| “Leaver only requires locking IdP” | PATs, SSH keys, local accounts, or tokens may stay valid | Deprovision all related access paths |
| “ABAC always updates instantly” | Attributes/tokens/caches can go stale | Attribute freshness, TTL, API status checks |
| “No incidents means no risk” | Many authorization bugs are simply unexploited or undetected | Threat modeling, testing, and auditing |
| “Service accounts don't need JML” | Workloads are also created, changed, and retired | Service catalog, ownership, privilege lifecycle |
| “Ticket expiry means access is revoked” | Target system might not enforce expiration | Read actual state and evaluate effective access |
| “Lots of logs means good control” | Logs may lack context or actionable follow-up | Correlation, owned alerts, auditing, and remediation |

## 24. IAM Risk Assessment Checklist

Before concluding a system has effective IAM controls, answer:

1. Which **identities** are humans, partners, or workloads, and which sources confirm validity?
2. Are there stable IDs and mappings to know **all target accounts** of a subject?
3. Does Joiner access match role, resource, tenant, and **effective date**?
4. Do sensitive permissions have clear approvals, SoD, expirations, and owners?
5. On **Mover**, are old permissions revoked and direct/indirect permissions reconciled?
6. On **Leaver**, have IdP, SaaS, cloud, sessions, tokens, PATs, SSH keys, and related credentials been addressed?
7. Have deprovisioning and revocation behaviors of SSO/SCIM apps been **tested**?
8. Does the backend enforce **RBAC/ABAC and object-level authorization** per resource, not just the frontend?
9. Do service accounts have owners, purposes, least privilege, rotation plans, and decommission events?
10. Are connector credentials and IdP admins protected as privileged assets?
11. Does the system handle **late, duplicate, and out-of-order** events without re-granting revoked access?
12. Are **desired vs. actual state** and failure retries/alerts tracked?
13. Do access reviews result in **verified revocations**, rather than just ticket decisions?
14. Do IdP/PAM/connectors have recovery plans and **controlled break-glass**?
15. Can audits trace **source event → policy/approval → target task → execution evidence**?
16. Do remaining risks have appropriate owners, priorities, actions, deadlines, and acceptance decisions?

### Key Takeaways

**IAM risk arises when identity, access permissions, and actual state fall out of alignment with job relationships, policies, or safeguards.** Joiner can over-provision, Mover can accumulate privileges, and Leaver can leave active accounts or credentials behind. IdP/SSO supports authentication, SCIM/connectors manage accounts, RBAC/ABAC protect resources, PAM/JIT limit privileges, and audit/reconciliation prove outcomes. Effective risk management requires combining **preventive, detective, and corrective controls**, with clear owners and evidence that **residual access has genuinely been resolved in target systems**.
