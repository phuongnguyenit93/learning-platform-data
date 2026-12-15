# Privacy access request: Handling personal data access requests in IAM

> **Chapter:** Privacy and identity  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`  
> **Scope:** Receiving, verifying, locating, reviewing, and delivering identity data relating to an individual under a *privacy access request*. This lesson situates such requests within the **Joiner–Mover–Leaver (JML)** lifecycle and their connections to IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, data protection, and revoking residual access.

## 1. What is a privacy access request?

A **privacy access request** is a request from an individual, or an authorized representative under applicable rules, to learn about and/or receive information regarding **personal data relating to them** that an organization processes. In many workflows, this is a form of **data subject access request (DSAR/SAR)**.

The request may cover confirming whether data is processed, categories of data involved, a copy or permitted details, processing purposes, recipients, data sources, and other information under applicable law. **Scope, exceptions, response deadlines, and fulfillment formats vary by jurisdiction and processing relationship**; there is no single mandatory reply template across all countries.

For example: after transferring departments, employee An wants to know which attributes the new department uses to calculate access permissions, which apps receive work email, and which login histories remain stored. That request concerns personal data processed in IAM.

The difficulty is that data does not live in a single table. It can reside in HRIS, the Identity Provider (IdP), SSO-enabled apps, SCIM provisioning systems, RBAC/ABAC entitlement tables, authentication logs, auditing tools, analytics warehouses, and vendor replicas.

### 1.1. Why does this topic need a dedicated workflow?

A data access request must satisfy four conditions simultaneously:

1. **Right person:** verify the requester or representative and link them to the target subject.
2. **Right scope:** identify the data and details the requester is entitled to receive, without missing relevant sources.
3. **Right security boundary:** protect authentication secrets, third-party data, investigative info, and valid disclosure restrictions.
4. **Right delivery:** supply accurate, understandable information over a secure channel, with processing evidence and timely fulfillment.

A workflow that nails the first three yet sends the export to a misconfigured email still leaks data. A well-secured workflow that searches only by current email can miss or mix historical data.

## 2. Distinguishing privacy access requests from IAM access requests

In IAM, the phrase **access request** usually means **requesting access to a resource**, whereas a privacy access request concerns **an individual's rights regarding data relating to them**.

| Criterion | IAM access request | Privacy access request |
|---|---|---|
| Core question | "Am I allowed to use this system or dataset to do my job?" | "What information about me is the organization processing, and what am I entitled to receive?" |
| Objective | Grant or adjust entitlements | Identify, review, and supply authorized data/information |
| Inputs | Role, resource, action, owner, approval | Requester, subject scope, info categories, basis, and scope |
| Decision | RBAC/ABAC, SoD, least privilege | Data-rights regulations, requester verification, privacy review, and applicable exceptions |
| Outcome | Grant, deny, revoke, or time-bound access | Response, appropriate copy/explanation, partial-restriction decision, fulfillment evidence |
| Risk | Over-granting privileges or retaining residual access | Sending to the wrong person, missing data, exposing third parties or secrets |
| Workflow owner | IAM/IT, resource owners, and approvers | Privacy/DSR owner coordinating with IAM, HRIS, security, and app teams |

**Scenario:** An left the company and no longer has SSO. An submits a privacy access request. The organization may need to reply over a verified secure channel **without re-granting a corporate account or old roles**. Being entitled to receive a copy of data under applicable rights never confers direct access to IAM databases.

### 2.1. Three actions that must never be conflated

- **Granting application access:** changing technical privileges of an account.
- **Searching data to fulfill a DSAR:** an assigned operator or service querying records for a case within permitted scope.
- **Delivering outcomes to the data subject:** returning information or copies already vetted for scope, exceptions, and third-party data.

These three actions require **separate policies and audits**; approval for the final action must never automatically unlock the first two.

## 3. The data subject is a person; an account is only a technical representation

A **data subject** is the individual to whom personal data relates under applicable statutory definitions. That person may hold multiple digital identities or accounts: an HRIS record, an IdP profile, application accounts, privileged accounts, audit entries, and service-generated records.

```mermaid
flowchart LR
    P["Data subject: An"] --> C["Core identity / personId"]
    C --> H["HRIS / HR source"]
    C --> I["IdP: issuer + subject"]
    C --> M["Account mapping"]
    M --> S["SCIM SaaS account"]
    M --> L["Legacy local account"]
    C --> R["RBAC/ABAC and entitlement history"]
    I --> O["SSO claims and login/security events"]
    C --> A["JML / approval / audit events"]
```

One person may have **two privileged accounts** and one standard account. Conversely, two individuals might use **the same email address at different times**. Therefore, requests must resolve to the **exact person** and expand across verified mappings rather than running a global email search.

### 3.1. Identifiers to interpret accurately

| Attribute | Source/scope | Relevance to data discovery |
|---|---|---|
| `personId` | Internal IAM domain | Stable root key if designed that way by the organization |
| `employeeNumber` | HRIS | May change, be reissued, or differ on rehire |
| OIDC `iss` + `sub` | One IdP issuer | Linked identifier pair; never use `sub` alone across issuers |
| SAML `NameID` | Configured federation | Assess format and stability per service provider |
| SCIM `id` | Issued by SCIM app/server | Resource key within a single service |
| SCIM `externalId` | Assigned by provisioning client | Maps app record to source; needs app/tenant scope |
| Email / `userName` | Contact or login attribute | Can change, collide, or be recycled |
| `serviceIdentityId` | Workload/service domain | Not a data subject, though owner metadata can relate to a real person |

If the same `sub` arrives from two different issuers, never assume they point to the same person. When using OIDC pairwise IDs, different sectors can receive distinct subject IDs; IAM must manage restricted-access internal mappings.

## 4. What categories of information can an access request cover?

A request is not merely exporting `name` and `email` columns. Depending on applicable rights scope, evaluate received data, operationally generated data, third-party-supplied data, and historical records.

| Category | IAM examples | Sources to examine |
|---|---|---|
| Identity profile | Name, email, `personId`, account status | HRIS, IAM registry, IdP |
| Authorization attributes | Department, role, groups, effective timestamps | HRIS, PDP, RBAC/ABAC stores |
| Application accounts | Account ID, SaaS profile, `active`, target groups | SCIM targets, local directories |
| Verification results | Proofing status, assurance level, timestamp | Proofing provider, IdP |
| Access history | Access requests, approvals, revocations | ITSM, entitlement history, audits |
| Login activity | Timestamps, IP, device, failure events | IdP logs, SIEM, app logs |
| Inferred or observed data | Risk signals, policy outcomes, security events | Policy engine, fraud/security tools |
| Processing info | Purposes, recipient categories, intended retention, sources | Data inventory, privacy notices, contracts |
| Vendor-held data | App-stored attributes, events, state | SaaS/providers per contracts and accountability scope |

What is disclosable and what qualifies for exceptions must be evaluated **per information type**. For example, you cannot exempt all security events by default, nor assume the data subject is entitled to full fraud-detection logic or coworkers' private data.

### 4.1. Personal data differs from security secrets

Passwords, refresh tokens, recovery codes, API secrets, and private keys may tie to an account, yet disclosing their raw values can enable account takeover. Workflows must classify and assess **valid confidentiality/disclosure-restriction grounds**, rather than dumping all tokens via a database query.

When describing authentication methods, appropriate information such as "account has passkey enrolled" or "MFA enabled" may be returned depending on legal scope, without supplying key material or secrets.

### 4.2. De-identified data may still relate to an individual

A pseudonym `subject-8e2c` or an IP/timestamp pattern can still link back to An. Pseudonymization does not automatically place data outside personal data rights. Conversely, data **truly anonymized** under applicable standards may no longer link to an individual; assess re-identification risk and available linkage sources.

## 5. Scope of rights, responsibilities, and deadlines must be defined upfront

**Privacy access requests have no single global rule.** Rights and obligations vary by residence, processing location, organizational role, relationship type (employee, customer, contractor), processing purpose, and governing law.

At intake, record:

1. **Requester type:** individual, authorized representative, or competent authority.
2. **Request contents:** access, processing explanation, data copy, or paired with rectification/erasure.
3. **Applicable law/policy:** rules on rights, exceptions, deadlines, verification, and communication.
4. **Organizational role:** entity deciding purposes/means or processing on instruction.
5. **In-scope data and systems:** HRIS, IdP, SaaS, audits, service metadata, and recipients.
6. **Receipt timestamp and milestones:** per actual rules, with extension/notice mechanisms where allowed.
7. **Case owners:** coordinator, approvers, and system-by-system operators.

Never hard-code a single limit like "30 days for all requests" across the entire system: base deadlines on applicable rules. Some frameworks, such as GDPR, specify concrete communication rules and timelines; internal systems should manage them via **scope-configurable policies**.

### 5.1. When requests are overly broad or lack detail

Never automatically deem a request invalid just because the user asks "show me all data you have about me." Handlers may need to clarify scope per appropriate rules while executing a reasonable search across known systems and datasets.

Handlers should also never force requesters to know table names, account IDs, software names, or internal codes to exercise rights. The organization is the party that knows its own systems.

## 6. End-to-end processing workflow

```mermaid
flowchart TD
    A["Intake request / caseId"] --> B["Classify right, jurisdiction, deadline"]
    B --> C["Verify requester and representative authority"]
    C --> D{"Verification passed?"}
    D -- "No" --> E["Supplement proportionate evidence"]
    E --> C
    D -- "Yes" --> F["Resolve identity / account mappings"]
    F --> G["Discover sources and dispatch to owners"]
    G --> H["Collect results per source"]
    H --> I["Review scope, others' data, exceptions"]
    I --> J["Normalize, verify, approved redaction"]
    J --> K["Secure delivery and explanation"]
    K --> L["Minimal audit, close case, retain/delete export"]
```

Steps can run in parallel across systems, yet **response decisions** must rest on collected outcomes and actual processing states. For unresponsive systems or unconfirmed recipients, run exception-tracking workflows and respond per applicable obligations.

### 6.1. State machine for a case

```text
RECEIVED
  -> CLASSIFIED
  -> VERIFICATION_PENDING
  -> VERIFIED
  -> DISCOVERY_IN_PROGRESS
  -> REVIEW_IN_PROGRESS
  -> RESPONSE_APPROVED
  -> DELIVERED
  -> CLOSED

Branches: NEEDS_INFORMATION, PARTIAL_RESULT, ON_HOLD,
          EXCEPTION_REVIEW, DELIVERY_FAILED, REOPENED
```

Never rely on a single `completed=true` flag. A case can be **partially fulfilled** while a vendor investigates, or involve a justified partial retention decision; status must accurately reflect what is happening.

## 7. Request intake: security from the first step

Intake channels may include privacy portals, internal forms, dedicated email addresses, or customer support. When a request lands at a non-specialist desk, ensure a secure forwarding mechanism to the responsible team.

A case should minimally track:

```yaml
caseId: par-2026-0142
type: privacy-access
receivedAt: "2026-11-23T08:00:00Z"
requester:
  kind: data-subject
  verificationStatus: pending
subjectReference: null
jurisdictionPolicyRef: privacy-policy-scope-a
status: received
requestedScope:
  - identity-attributes
  - linked-accounts
  - authentication-events
assignedOwnerTeam: privacy-operations
```

This is an illustrative internal structure; **not a statutory legal template**. In production, include communication history, deadlines, evidence types, data protection rules, handlers, and policy references.

### 7.1. Avoiding excessive collection on intake forms

Do not force every requester to upload document photos, front/back scans, or date of birth when other proportionate verification methods exist. Never place mandatory fields for "corporate account password" or "OTP code" on a DSR form.

Initial forms may need only a secure contact method, request description, and planned verification method. Evidence proving representative authority requires its own purpose and retention.

### 7.2. Preventing information leaks via initial acknowledgments

Intake systems must not publicly confirm that email X has an account on service Y before verifying the requester, as that enables **account enumeration**. Return a neutral acknowledgment and disclose subject-specific details only after appropriate verification.

## 8. Verifying the requester: strong enough without creating a new document vault

The workflow must verify the requester's identity control commensurate with the sensitivity of the data to be released.

| Scenario | Measures to evaluate | Risk |
|---|---|---|
| Employee with active IdP session | Session + step-up MFA for sensitive exports | Session hijack or shared device |
| Leaver without SSO | Off-company channel with approved alternative verification | Cannot use former IdP |
| Customer lacking registered email | Recovery/verification flow independent of old email | Recycled email or compromised mailbox |
| Valid representative | Verify identity and delegation scope | Disclosing data beyond representative authority |
| Highly sensitive data | Elevated verification, protected delivery channel | Broad exposure if sent to wrong person |

**Never infer ownership of all historical data attached to an email solely because the sender controls that email.** Addresses can change hands. Likewise, never demand verification using an account the organization itself disabled during Leaver.

### 8.1. Storing verification outcomes under control

A metadata record might look like:

```json
{
  "caseId": "par-2026-0142",
  "verification": {
    "status": "verified",
    "workflowRef": "verify-508",
    "verifiedAt": "2026-11-23T09:10:00Z",
    "assurancePolicyRef": "privacy-access-standard"
  }
}
```

There is no need to store OTP codes, passkey private keys, or document scans inside the case if the verification source supplies a **trusted outcome and reference evidence**. If keeping evidence is mandatory, maintain a dedicated store, ACLs, retention, and purpose.

## 9. Identity resolution: match the right subject before searching data

An IAM system must maintain controlled mappings among real individuals, IdP identities, and application accounts.

```text
CoreIdentity(personId, lifecycleState, sourceRef)
IdpIdentity(personId, issuer, subject, tenantId, validFrom, validTo)
AppAccount(personId, applicationId, tenantId, externalId, scimId, active)
PrivilegedAccount(personId, accountId, systemId, validFrom, validTo)
EntitlementHistory(personId, resourceId, roleId, validFrom, validTo)
PrivacyRequest(caseId, requesterVerificationRef, personId, scope)
```

Key principles:

- Use a **stable, non-reusable** internal key per policy to prevent confusing individuals.
- Scope every `scimId` by application and tenant; SCIM IDs are not global IDs.
- Scope OIDC subjects by issuer; SAML `NameID` by the appropriate federation domain.
- Record effective timeframes whenever emails, usernames, employee numbers, or account ownership change.
- Flag **uncertain matches** for manual review; never merge two individuals merely because names match.
- Separate human accounts from workloads they own; never assume an owner is entitled to all workload data/secrets.

### 9.1. Reused email example

An used `an@example.invalid` for two years, then departed. Another employee received the same alias. If a privacy access request searches solely `email='an@example.invalid'`, the export can mix in the new hire's data.

The proper workflow uses `personId` and account mapping history with `validFrom`/`validTo`; it checks links to IdP subjects and HRIS sources at each period.

### 9.2. Rehire example

A former member returns with a new employee number. The organization must verify identity, profile-linking policy, and active periods. Never pull all historical data from every name-matching record, and **never restore old access rights** merely because entitlement history appeared during DSAR discovery.

## 10. Scoping systems and dispatching discovery per source

A data inventory clarifies **where to search and who is accountable**:

| Source | Potentially relevant data | Owner/control |
|---|---|---|
| HRIS | HR attributes, status, and relationship history | HRIS/data owner |
| IAM identity registry | Core ID, account mappings, lifecycle events | IAM team |
| IdP | SSO subject, authentication factors, status | Identity/security team |
| SCIM provisioning logs | User/Group changes, target states | IAM/integration owner |
| SaaS applications | Profiles, local accounts, direct roles, activity | Application owner/vendor |
| Policy engine | Role evaluation, attribute-based access decisions | Authorization owner |
| ITSM/access workflows | Access requests, approvals, exceptions | Workflow owner |
| Security/audit platforms | Auth events, risk signals, incidents | SOC/audit owner |
| Data warehouses/exports | Replicas used for stats or operations | Analytics owner |
| Proofing providers | Proofing evidence and verification states | Proofing service owner |
| Service registry | Owners, creators, approvals tied to individuals | Platform team |
| Backups/archives | Point-in-time historical copies | Storage/DR owner |

**This does not mean** centralizing all data into a permanent DSR warehouse. Use authenticated federated queries, pulling only results truly needed for review and response.

### 10.1. "Where does data exist?" and "what may be disclosed?" are two separate steps

The **discovery** phase should cover sources within the organization's scope of responsibility. The **disclosure review** phase determines which details are supplied, masked, or restricted per regulations. Searching only tables known as "easy to export" risks missing personal data in audits or target systems.

## 11. Collecting from IdP, SSO, OIDC, and SAML

The **IdP** may store subject info, authenticators, login history, and application release data. **SSO** enables federated login; it does not mean every application uses the exact same profile record.

### 11.1. OIDC subjects and claims

In OpenID Connect, subject identifiers are scoped by `iss` + `sub`. Standard ID tokens include protocol fields like `iss`, `sub`, `aud`, `exp`, `iat`; additional claims may include name, email, or profile attributes per policy.

When handling a privacy access request:

1. Locate the exact IdP subject for the verified person.
2. Identify **attributes processed by the IdP** within scope.
3. Determine which relying parties received which claim types via configs, logs, or appropriate evidence records; never promise complete history of every token if the system does not store them.
4. Review related login/session details.
5. Separate explainable/disclosable details from materials like session secrets or recovery codes.
6. Check whether target applications retain **local copies** derived from claims.

### 11.2. Signed JWTs do not hide payloads

A signed JWT protects integrity and issuer authenticity; its payload is normally readable unless separately encrypted. If tokens or debug traces hold emails, privileged groups, IPs, or identifiers, those replicas must be covered in the data inventory. Never include raw access tokens in responses, as that exposes bearer credentials.

### 11.3. SAML and NameIDs

SAML `NameID` format and stability depend on configuration. Assertions can carry attribute statements about the user. Do not search only OIDC `sub` and conclude no data exists when a legacy app uses SAML or local accounts.

## 12. Collecting from SCIM and SaaS: account data is not all personal data

**System for Cross-domain Identity Management (SCIM) 2.0** supports User and Group management. Resource `id` is issued by the server; `externalId` may be supplied by the provisioning client; `userName` is a required User attribute in the core schema.

Illustrative target record:

```json
{
  "id": "app-user-218",
  "externalId": "p-1207",
  "userName": "an@example.invalid",
  "active": false,
  "groups": [
    {"value": "grp-read", "display": "report-reader"}
  ]
}
```

Do not conclude all of these values are automatically disclosable personal profile fields: `groups` can reveal sensitive operational structures or relate to others, and entitlement history may sit outside the User schema.

### 12.1. Three data layers to examine in SaaS

1. **Provisioned profile:** SCIM fields synced from IAM/IdP.
2. **Application-generated data:** access timestamps, actions, configs, subject change history.
3. **Locally-managed access:** direct permissions, in-app groups, API tokens, or local accounts outside central provisioning.

Especially for Leavers, one app may retain data after `active=false`, while another deleted profiles yet kept audits. Query and response rules must fit each recipient rather than guessing from deactivation commands.

### 12.2. Vendors and processing agreements

When using vendors, clarify organizational/processor roles and responsibilities per law and contract. Know:

- Which party receives and responds to requests.
- Whether the vendor offers APIs or channels for data retrieval.
- Whether vendor-generated data or subprocessors hold records.
- To what extent the vendor can confirm comprehensive search and response.
- How limits, valid denials, errors, and response SLAs are handled.

Never record "no data in app X" before the app confirms or when it only reported that the SCIM User was disabled.

## 13. RBAC/ABAC: authorizing handlers and evaluating decision data

There are **two distinct authorization scopes** in privacy access requests:

- Access rights of **IAM operators** to search data for a case.
- **Role/attribute/decision** data concerning the data subject that may fall within request scope.

**RBAC (Role-Based Access Control)** grants access via roles such as `privacy-intake`, `privacy-reviewer`, and `system-custodian`. **ABAC (Attribute-Based Access Control)** adds case ID, tenant, assigned owner, record classification, purpose, requester verification status, and time-bound scope.

Example internal query control policy:

```text
permit(operator, action, record, case) when:
    operator.lifecycleState == "active"
    AND operator.assignedCases contains case.caseId
    AND case.verificationStatus == "verified"
    AND record.tenantId in case.authorizedTenantScope
    AND record.subjectRef in case.verifiedSubjectScope
    AND action in permissionsFor(operator.role, record.classification)
    AND requestedPurpose == "privacy-access-response"
```

`requestedPurpose` must be bound on the backend to a trusted client/case/workflow. Never trust a user-supplied request header to bypass privacy policies.

### 13.1. Operator access should be time-bound

Once a case closes, operators should no longer hold open query permissions for processed subjects. Use **temporary access**, case assignments, approvals, query audits, and bulk-export controls for sensitive data.

### 13.2. A subject's rights are not permission to self-edit roles

While reviewing disclosed info, a subject might see they once held `finance-reader` or were denied due to `orgUnitId`. Being entitled to receive information **never lets them set `isAdmin=true`** or alter current privileges; rectification requests or decision appeals follow separate workflows with authoritative sources.

## 14. Joiner: data access rights can arise before an account exists

During **Joiner**, organizations may process candidate or contractor info before an IdP account is created. Records such as proofing evidence, contact details, onboarding dossiers, or pre-provisioned accounts must also be reviewed on valid requests.

Common scenarios:

- A candidate supplied data, then hiring did not proceed.
- A new hire has not activated SSO yet wants to know what data is shared with SaaS tools.
- A Joiner accidentally got two identity records.
- A proofing service retained document scans while IAM holds only `proofingStatus`.
- A test account was created before the start date, then onboarding was canceled.

Privacy access requests must search by **subject identity and authoritative data sources**, independent of "has ever logged in via SSO."

### 14.1. Failed onboarding does not erase data automatically

If an account is canceled after one week, HRIS, IdP invitations, SCIM targets, and logs may still hold records. DSAR scope must cover deactivated records and data processed prior to official relationship start.

## 15. Mover: changing attributes without erasing valid history

When an employee changes roles, attributes like `orgUnitId`, `managerId`, or group memberships change. Access requests must distinguish:

| Component | Current state | Historical data |
|---|---|---|
| `orgUnitId` | Used to compute permissions under the new role | Old records may be retained for audit per policy |
| SSO claims | Reflects post-Mover state per refresh mechanisms | Old tokens may stay in logs if validly retained |
| SCIM groups | New group memberships | Group add/remove events if stored by app or IAM |
| Entitlements | Only currently valid rights | Evidence of why past rights were granted or revoked |
| Approvals | Approver under active workflows | Who approved past decisions |

A privacy access request may require **permitted historical views**, not solely current values. Still, keeping history to answer requests never lets the policy engine use stale attributes to grant new access.

### 15.1. Requests uncovering inaccurate data

If An discovers an audit showing a wrong `orgUnitId`, the workflow may spawn a separate **rectification request**. IAM must inspect HRIS sources, `effectiveAt`, source versions, and access decisions. Never silently alter immutable logs to "sync" everything with current state; use correction events and distinguish historical records from mis-entered data.

## 16. Leaver: receiving requests after login access is revoked

**Leaver** is a crucial intersection between privacy and security. When an employment relationship ends:

- The IdP may lock the account and block new authentication.
- Sessions/refresh tokens/API credentials must be revoked per system.
- SaaS accounts may be deactivated via SCIM or dedicated workflows.
- Account mappings and audits may be kept under control to prove revocation and meet obligations.
- The subject may still relate to historical records retained by the organization.

Consequently, **a former employee may need an off-SSO verification channel** to submit a privacy access request, depending on rights scope. Never reopen old accounts and roles merely so they can self-download data: that creates **residual access** risk.

### 16.1. Separating access request handling from deprovisioning

```mermaid
sequenceDiagram
    participant H as HRIS
    participant IAM as IAM lifecycle
    participant APP as IdP / SaaS
    participant P as Privacy workflow
    participant S as Former employee
    H->>IAM: Leaver event
    IAM->>APP: Disable / revoke
    APP-->>IAM: Confirmation / pending
    S->>P: Privacy access request via separate channel
    P->>P: Verify requester
    P->>IAM: Locate scoped identity and account mappings
    IAM-->>P: Identifiers, source/target references
    P->>APP: Request data per policy
    APP-->>P: Controlled results
    P->>P: Review and redaction
    P-->>S: Response via secure channel
```

Both flows can run concurrently. Targets lacking revocation confirmation must remain tracked by IAM; privacy requests must never cause revoked credentials to reactivate.

### 16.2. Rehire and old emails

If a departed person is rehired or an email is reassigned, use verified person/account mapping history. Being entitled to data from a past employment period does not automatically grant views into a new period if subject identity or legal scope differs.

## 17. Protecting third-party data in responses

One IAM record can involve multiple data subjects:

```json
{
  "requestId": "access-grant-482",
  "subjectId": "p-1207",
  "requestedRole": "repository-reader",
  "approvedByPersonId": "p-8760",
  "managerComment": "Approval reviewed with team",
  "systemOwnerId": "p-3301",
  "outcome": "granted"
}
```

Here data pertains to the grantee, the approver, and the system owner. Not every record is automatically disclosed verbatim to one requester; evaluate other people's rights, confidentiality duties, and applicable rules.

### 17.1. Field-level review rules

| Case | How to evaluate |
|---|---|
| Requester's `subjectId` | Directly relevant; evaluate disclosure scope |
| `approvedByPersonId` | Third-party data; check necessity to disclose and valid basis |
| Comments naming coworkers | Review context, redaction, or summarization |
| Logs with multiple accounts/shared IPs | Never attribute all activity to the requester |
| Sensitive roles | May relate to subject yet expose system topology |
| Secrets or tokens | Protect credentials; never export raw values mechanically |
| Others' proofing data in a shared file | Separate or mask per rights and regulations |

Redaction must be **justified and reviewed**. Never run a blind filter like "strip all fields ending in Id," which can make responses inaccurate or incomplete; equally, never export unvetted raw logs.

### 17.2. Records involving multiple people

A customer support ticket may mention support staff, customers, approvers, and account owners. When identifying info relevant to the requester, examine **context and each party's rights**, not just string matching on names.

## 18. Privacy review: complete, accurate, understandable, and secure

Post-discovery, evaluate every record:

1. Does it genuinely relate to the verified data subject?
2. Is it within the **system, timeframe, purpose**, and scope of the request?
3. Do any permitted exceptions or restrictions apply?
4. Does it contain third-party info or security secrets requiring protection?
5. Is the data stale, lacking context, or in need of source explanation?
6. Do duplicate sources cause the same record to repeat unnecessarily?
7. Are purpose/recipient/retention explanations needed alongside raw data copies?

A good response is not just a massive unreadable JSON blob. Combine **plain-language explanations** with structured tables or exports where appropriate.

### 18.1. Data provenance and timestamps

If an app holds `department=engineering` while the current source says `finance`, determine whether it is historical data, a stale cache, or a sync error. When supplying appropriate information, distinguish:

- **Value at the time recorded.**
- **Currently effective value.**
- **Source of the value.**
- **Last updated timestamp.**
- **Verification/reconciliation status.**

Preserving this distinction helps subjects understand data and provides a clear basis if they submit a rectification request.

### 18.2. Never supply guessed data

If a connector cannot query logs or a vendor has not replied, never fabricate an "estimated" list. State explicitly which systems were checked, which remain pending, and next actions under real workflows.

## 19. Safe data export and delivery to the requester

Outputs may be explanations, structured files, secure portal views, or combinations thereof per applicable rules.

### 19.1. Data export principles

- Only verified and authorized individuals receive exports.
- Scope data per review, redaction, and purpose decisions.
- Use **secure channels**, recipient controls, access expirations, and step-up auth where appropriate.
- Never use guessable URLs or overly long-lived download tokens.
- Configure **no-index**, and avoid capturing export contents in analytics, logs, or routine emails.
- Enforce expiration and cleanup of export copies after confirmed delivery.
- Log authorized delivery/receipt timestamps without logging full export contents.

### 19.2. Defending against CSV formula injection

If user-entered data is exported to CSV and opened in spreadsheet software, cells starting with formula characters can be interpreted as commands/formulas upon opening. Use tested export and escaping methods suited to target tools; never assume CSV quoting alone neutralizes every formula.

For JSON, verify encoding, exclude out-of-scope contents, and prevent directly usable access tokens or secret references.

### 19.3. Pre-delivery checks

An export review step should confirm:

| Check | Objective |
|---|---|
| Case and subject IDs match | Never send another person's data |
| Correct tenant/applications | Never mix cross-organization data |
| Redactions approved | Protect third-party info and secrets |
| No bearer tokens/passwords/recovery codes | Reduce account takeover risk |
| File opens cleanly, proper encoding | Ensure response is usable |
| Channel and recipient verified | Prevent misdelivery |
| Reasonable access window | Limit persistence of sensitive copies |
| Delivery audit holds sufficient metadata | Prove fulfillment without copying raw data |

## 20. Logging, auditing, and evidence of handling privacy access requests

A case needs enough history to show **what was processed**, yet audit logs themselves must never become a second sensitive-data warehouse.

Event example:

```json
{
  "eventId": "par-event-818",
  "caseId": "par-2026-0142",
  "action": "target-data-reviewed",
  "subjectRef": "p-1207",
  "targetSystemId": "idp-main",
  "operatorRole": "privacy-reviewer",
  "policyVersion": "privacy-response-v4",
  "decisionRef": "review-528",
  "outcome": "approved-for-response",
  "occurredAt": "2026-11-23T10:15:00Z"
}
```

Never attach complete HRIS records, passport photos, raw session logs, or tokens to this event.

### 20.1. Per-target evidence to maintain

- `targetSystemId` and owner.
- Search status: `pending`, `found`, `no-match`, `not-accessible`, `failed`.
- Timestamp, method, and subject/tenant scope of the query.
- Review decisions and restriction rationales if permitted to store.
- Policy version and approver.
- Reference to the protected response package.
- Retries/errors and accountable owner if incomplete.

### 20.2. Case and export retention

DSARs generate new personal data: requester info, verification method, correspondence, export files, restriction rationales, and audits. Define separate retention per purpose, law, and policy. Consolidated exports can be especially sensitive by aggregating multi-system data; never keep them forever "for support convenience."

## 21. Handling difficult cases

### 21.1. Legal holds or evidence-preservation duties

A record may be held for audits, disputes, or proper investigations. **Being retained** does not automatically decide whether the record is supplied verbatim. Assess access rights, exceptions, others' information, and whether disclosure impairs protected activities separately.

### 21.2. Security monitoring data

IdP or SIEM logs can contain IPs, timestamps, devices, and login outcomes linked to a subject. Assess access scope and valid restrictions. Never assume all security logs are non-personal data; equally, never export full detection rules, tokens, or investigative secrets.

### 21.3. Data in backups

Backups may preserve old copies erased from operational databases. Access-rights policies for backup data depend on retrieval feasibility, accountability, and applicable duties. Establish review and restore workflows so completed deletions/revocations are never reversed.

### 21.4. Data in service accounts

A service identity is not an individual, yet records may say:

```json
{
  "serviceIdentityId": "svc-report-prod",
  "ownerPersonId": "p-1207",
  "approvedByPersonId": "p-9901",
  "credentialRef": "vault/service/report-prod"
}
```

If An is `ownerPersonId`, owner metadata may relate to An. Exports must still exclude workload secrets or all private info of the approver. Reconcile owners and creators via authoritative sources.

### 21.5. One email mapping to multiple individuals

With shared mailboxes or recycled emails, email searches can pull other people's data. Halt automated exports, verify identity mappings, and check time windows.

### 21.6. Requester submits duplicate requests

Detect linked cases to avoid risky duplicate exports while honoring rights and deadlines per regulations. Never automatically deny a request merely because "you asked earlier" if data state or request rights have changed.

## 22. Designing a privacy access request orchestration system

```mermaid
flowchart TD
    IN["Privacy intake"] --> WF["Case workflow + deadlines"]
    WF --> V["Requester verification"]
    V --> RES["Subject resolution / scoped mapping"]
    RES --> COL["Source collectors"]
    COL --> HR["HRIS"]
    COL --> IDP["IdP / SSO"]
    COL --> SCIM["SCIM / SaaS adapters"]
    COL --> ENT["RBAC/ABAC and approvals"]
    COL --> SEC["Audit / security"]
    COL --> SRV["Service identity registry"]
    HR --> ST["Restricted staging"]
    IDP --> ST
    SCIM --> ST
    ENT --> ST
    SEC --> ST
    SRV --> ST
    ST --> REVIEW["Privacy and security review"]
    REVIEW --> OUT["Secure response package"]
    OUT --> DEL["Verified delivery"]
    DEL --> AUD["Case audit and retention"]
```

**Restricted staging** is solely an encrypted, access-controlled temporary workspace, not a permanent consolidated profile. Source collectors should return only data within verified search scopes.

### 22.1. Trust boundaries

1. **Between requester and intake:** never trust self-asserted identity claims from the requester.
2. **Between workflow and source collectors:** each connector uses dedicated credentials and scopes; avoid shared super-admin tokens whenever possible.
3. **Between collectors and staging:** never pull out-of-scope raw logs or credentials.
4. **Between staging and reviewers:** RBAC/ABAC restricts data/fields per case.
5. **Between reviewers and export:** only decided data enters the response package.
6. **Between export and recipient:** authentication, transport channel, time-limited access tokens, and auditing.
7. **Post-completion:** enforce retention and purge staging/export zones per policy.

### 22.2. Consistency and error handling

Systems must support **idempotency**, retries, tenant isolation, source versioning, correlation IDs, and per-target status. Two vendor APIs do not sit inside a single transaction; partial successes and failures must be recorded explicitly.

Never convert "not found" into "target confirmed no data" if a connector errored or lacked read permissions.

## 23. Example contract for a source collector result

```json
{
  "caseId": "par-2026-0142",
  "sourceSystem": "idp-main",
  "scope": {
    "tenantId": "company-a",
    "subjectId": "issuer-a:subject-902"
  },
  "collectionStatus": "succeeded",
  "collectedAt": "2026-11-23T10:30:00Z",
  "datasetRefs": [
    {
      "datasetId": "idp-profile",
      "category": "identity-profile",
      "recordCount": 1
    },
    {
      "datasetId": "idp-auth-events",
      "category": "authentication-events",
      "recordCount": 16
    }
  ],
  "requiresReview": true,
  "errors": []
}
```

This contract describes only **collection metadata**; never attach secrets or raw data to status messages. Raw retrieved data sits in protected temporary storage with references and appropriate retention.

### 23.1. Pseudocode for collector scope checking

```java
CollectionResult collectForPrivacyAccess(
        PrivacyCase request,
        SourceConnector connector) {

    if (!request.isVerified()) {
        throw new SecurityException("Requester not verified");
    }
    if (!request.hasApprovedScopeFor(connector.sourceId())) {
        throw new SecurityException("Source outside approved scope");
    }

    SubjectLink link = subjectResolver.resolveFor(
            request.verifiedPersonId(),
            connector.sourceId(),
            request.tenantScope());

    if (!link.isVerified()) {
        return CollectionResult.needsManualResolution();
    }

    CollectionResult result = connector.collectScopedRecords(
            link,
            request.collectionPolicyVersion(),
            request.caseId());

    auditCollectionMetadata(request.caseId(), connector.sourceId(), result);
    return result;
}
```

This is **Java pseudocode**, not a complete runnable snippet. Production systems also require token/service-identity checks, legal conditions, third-party protections, rate limits, timeouts, schema validation, exception handling, encryption, anti-replay, safe logging, and staging controls. Collectors **must never unilaterally decide final disclosable data** without passing through privacy review.

## 24. Practical scenario: privacy request after Mover and Leaver

Suppose An worked in Engineering, moved to Finance, and then departed. An requests to know linked accounts and IAM information still stored.

| Step | Activity | Outcome to verify |
|---|---|---|
| 1 | Receive request from An via off-SSO channel | Log case ID and deadline policy |
| 2 | Verify requester | Link to exact `personId`, not email alone |
| 3 | Query HRIS and identity registry | Find Engineering, Finance, and Leaver periods |
| 4 | Query IdP/SSO | Locate subject, profile, and scoped login events |
| 5 | Query SaaS via account mappings | Find deactivated users and app-retained data |
| 6 | Query entitlements/audits | Separate current rights from historical entitlement events |
| 7 | Review others' data, secrets, and exceptions | Exclude OTPs, tokens, and approvers' private details |
| 8 | Format response | Explain data, sources, purposes, and recipients when in scope |
| 9 | Deliver via verified channel | Do not reactivate accounts; enforce download expiry |
| 10 | Close and retain minimal evidence | Exports/temporary staging processed per retention |

**Note:** If a SaaS still holds an active account for An post-Leaver, that is a **deprovisioning incident requiring IAM remediation**. A privacy access request may expose drift, yet must never replace access-revocation runbooks.

### 24.1. When inaccurate data is discovered

Suppose An sees Finance roles recorded as active prior to the transfer date. The privacy access request outcome may alert An to the issue, yet **rectification requests** must route to workflows evaluating HRIS/policy/audit sources. Never edit immutable entitlement history directly over an email thread.

### 24.2. When exports contain manager data

If an approval record contains private manager notes, reviewers must decide how much to disclose, mask, or summarize per valid bases. Never automatically treat the entire audit record as solely An's data.

## 25. Testing the workflow before deployment

| Scenario | Expected outcome |
|---|---|
| Unverified requester knows an email | Never disclose account existence or details |
| Leaver has no SSO | Secure verification method outside IdP exists |
| Representative lacks valid authority | No data released; flow to supplement authority exists |
| Email was recycled | Old subject and new hire never mixed |
| One person holds multiple accounts/tenants | Verified linked accounts located accurately |
| Same OIDC `sub` across different issuers | Not treated as the same identity |
| Subject has pairwise IDs across clients | Reconcile valid mappings; never guess by email |
| SaaS returns only SCIM User | Do not claim coverage of all app-generated data |
| App times out during collection | Status failed/pending, never treated as "no data" |
| Audit record has approver and subject | Third-party data reviewed |
| Export contains refresh token or secret | Blocked/redacted per policy decision |
| CSV export has cell starting with `=` | Formula injection mitigated |
| Operator attempts to open unassigned case | RBAC/ABAC denies and logs |
| Operator swaps purpose string on client | Backend validates case/consumer; ignores self-declared value |
| Mover has new HRIS values | Current and historical attributes distinguished |
| Leaver has active target account | Escalate to IAM for residual access; never re-enable SSO |
| Legal hold on certain records | Disclosure rights evaluated separately from retention hold |
| Backup holds old records | Retention/restore rules enforced; permissions not resurrected |
| Vendor has not confirmed | Per-target status and owner tracking exist |
| Two consecutive duplicate requests | Linked cases managed without dropping valid rights |
| Response file expires | No longer downloadable; audit metadata kept per policy |
| Service identity owner metadata | Workload secrets and others' data excluded |

### 25.1. Operational metrics

- **Verified request ratio:** proportion of requesters adequately verified to proceed.
- **Identity matching exceptions:** uncertain cases when linking people and accounts.
- **Discovery coverage:** percentage of in-scope sources queried with valid outcomes.
- **Per-target success rate:** rate of collectors responding fully per contract.
- **Pending vendor responses:** targets unconfirmed or failing.
- **Third-party redaction review:** volume of records requiring third-party rights assessment.
- **Secure delivery success:** rate of delivery to the right recipient over approved channels.
- **Overdue requests:** requests exceeding applicable policy/statutory deadlines.
- **Residual access discovered:** active accounts/rights spotted post-Leaver.
- **Temporary export retention violations:** exports/staging unprocessed after purpose expires.

Metrics must align with risk and output quality. "Fast case closure" is no proof of proper fulfillment if exports missed data or went to the wrong recipient.

## 26. Common pitfalls to avoid

**"A privacy access request is requesting a role to enter the system."** It is a workflow addressing rights over personal data; it never automatically grants login, database, or internal system access.

**"Sender email alone suffices for verification."** Emails can be compromised or recycled; data must tie to a verified subject.

**"Departed data subjects have no remaining rights."** Data rights may still apply depending on law and circumstances even after IdP accounts are disabled.

**"Once IdP is disabled, apps no longer retain data."** SSO, provisioning, local accounts, activity logs, backups, and vendor data follow independent lifecycles.

**"Exporting the user profile is enough."** Audits, entitlements, login events, app-generated data, and replicas may fall within search or review scope.

**"Everything in a log about a subject gets exported verbatim."** Logs may include third-party details, secrets, or validly restricted operational data.

**"JWTs are signed, so raw tokens can go into exports."** JWT payloads are readable and bearer tokens grant access; credentials must be protected.

**"Stripping email anonymizes records."** Pseudonyms, event timestamps, and permissions can still identify individuals.

**"Data access rights let users edit their own roles."** Rectification differs from self-granting entitlements; authoritative sources and policy govern.

**"SCIM PATCH returning 200 proves all data was searched or deleted."** User PATCH operates only on the API resource; SaaS may retain much else.

**"A legal hold lets us deny the entire privacy request."** Evaluate specific scope, rights, and exceptions; retention and disclosure are distinct decisions.

**"Sending a request to a vendor lets us close the case."** Outcomes must reflect actual state, errors, and exceptions per source.

**"Keep exports forever so we do not search twice."** Consolidated exports heighten risk and need dedicated purpose-bound retention.

## 27. Checklist for implementing privacy access requests in IAM

| Check question | Recommended evidence |
|---|---|
| Are IAM access requests and privacy access requests separated? | Separate intake docs and workflows |
| Are law, rights scope, and deadlines identified accurately? | Case classification and policy version |
| Are intake channels provided pre-Joiner and post-Leaver? | Secure off-SSO intake when needed |
| Are requesters and representatives verified? | Verification workflow and outcomes |
| Are stable identity keys and time-bounded mappings used? | `personId`, `iss`/`sub`, app ID + tenant |
| Are reused emails and rehires handled? | Matching exceptions and verification flow |
| Is a complete data inventory scoped? | List of sources, owners, and vendors |
| Are raw data, generated data, and audits distinguished? | Collector contracts and review rules |
| Is operator access controlled by case and purpose? | RBAC/ABAC, access expiry, auditing |
| Is current state separated from Mover history? | Source version, `effectiveAt`, and labels |
| Is Leaver residual access checked? | Separate IAM reconciliation |
| Is third-party data reviewed? | Field-level review/redaction decisions |
| Are secrets and security info protected? | Export allowlists and protection policies |
| Is clear context provided? | Response templates with sources and explanations |
| Are exports restricted and channels secured? | Secure downloads, auth, expiration |
| Are CSV/JSON issues and misdelivery prevented? | Output validation and recipient checks |
| Are per-target statuses, retries, and errors tracked? | Collector confirmations and handling owners |
| Are vendor responses managed? | Contracts, handling channels, scope |
| Is retention defined for staging, exports, and cases? | Retention schedules, deletion confirmations |
| Is auditing adequate without storing excessive raw data? | Decision IDs, policy, target, time, outcome |
| Are legal holds and privacy exceptions tested? | Review workflows and decision rationales |
| Are restores and deprovisioned data tested? | Revocation ledger and reconciliation |
| Are workflows reviewed on system or law changes? | Policy version, owner, approval, tests |

## 28. Takeaways

A **privacy access request** is the workflow fulfilling an individual's request to know about or receive personal data relating to them under applicable rights and conditions. In IAM, fulfillment demands **locating the right person, covering the right sources, and supplying the right scope** while protecting others' rights and security data.

For **Joiner**, data may exist before an account becomes active. For **Mover**, separate current attributes, new rights, and old history. For **Leaver**, accounts and credentials must be revoked while data-rights requests remain processable over an off-SSO channel. Sources across **IdP/SSO, SCIM, RBAC/ABAC, audits, SaaS, and service identities** require matching query, review, confirmation, and retention mechanisms.

The operational rule is **never turn a privacy access request into direct access to internal systems**. Orchestrate scoped discovery, inspect data, protect third-party details, deliver securely, and record true outcomes—while continuing to revoke any residual access uncovered along the way.

### References

- [GDPR, Article 12 — Transparent information and communication](https://gdpr-info.eu/art-12-gdpr/) and [Article 15 — Right of access](https://gdpr-info.eu/art-15-gdpr/): examples of data access rights and response rules in a specific legal framework; verify applicability and exceptions.
- [GDPR, Article 4 — Definitions](https://gdpr-info.eu/art-4-gdpr/): concepts of data subject, controller, and processor under that framework.
- [IETF RFC 7643 — SCIM Core Schema](https://www.rfc-editor.org/rfc/rfc7643) and [RFC 7644 — SCIM Protocol](https://www.rfc-editor.org/rfc/rfc7644): User/Group attributes and provisioning APIs.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `iss`/`sub` identifiers, claims, pairwise subjects, and federation mechanisms.
- [NIST Digital Identity Guidelines](https://pages.nist.gov/800-63-4/): reference framework for identity proofing, authentication, and federation.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): access control and reducing sensitive data in logs.
