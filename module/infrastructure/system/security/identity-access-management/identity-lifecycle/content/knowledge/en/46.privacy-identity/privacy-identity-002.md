# Minimize identity attributes: Minimizing identity attributes in IAM

> **Chapter:** Privacy and identity  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`  
> **Focus:** Collect, share, retain, and use only the identity attributes necessary for each verification, account creation, authentication, authorization, access review, and revocation decision across the **Joiner–Mover–Leaver (JML)** lifecycle.

## 1. The problem: how much does an IAM system need to know about a person?

Suppose a new employee needs access to an internal document repository. A system might ask for full name, work email, employee number, date of birth, home address, personal phone number, department, job title, manager, and identity document details. Yet to create an account and grant read access to the right department's documents, it usually only needs:

- A **stable subject identifier** to link the user and account.
- Sufficient information to **provision and authenticate the account** per the application's requirements.
- **Role/department or access group attributes** needed for access decisions.
- **Effective status** to stop access when that person changes roles or leaves the organization.

Date of birth or home address do not automatically gain operational value just because they sit in an HR record. Sending those fields to every SaaS tool increases the blast radius if an application is compromised, receives overly broad read permissions, or retains data longer than necessary.

**Minimize identity attributes** is the practice of **reducing identity data to the minimum necessary for a specific purpose**, across all four points: **collection**, **decision-making**, **transmission to recipients**, and **retention**. Minimization does not mean deleting every attribute or weakening security: the system must still keep the identifiers, state, access control data, and audit evidence required.

This principle applies throughout the identity lifecycle management module: initial proofing, account creation, IdP/SSO federation, SCIM provisioning, RBAC/ABAC authorization, access reviews, and deprovisioning when Joiner–Mover–Leaver state changes.

### 1.1. "Identity" is not synonymous with "HR profile"

Distinguish three data layers:

| Layer | Objective | Examples | Should it sync to every application? |
|---|---|---|---|
| **Source profile** | Manage HR/partner relationships and related business operations | Employee number, contact address, contract, manager | No; each purpose has its own scope |
| **Minimal IAM profile** | Know which subject, what state, and what access categories are needed | `personId`, `lifecycleState`, `orgUnitId`, account mappings | Share only the portion needed by the target application |
| **Application-specific attributes** | Support login, authorization, or contact inside a specific app | `sub`, `userName`, `role`, `active` | Governed by each application's data contract |

An attribute may be justified in the HRIS yet superfluous in the IdP; justified in the IdP yet superfluous in an application's ID token; needed for an ABAC decision yet unnecessary for long-term storage in the target system.

## 2. Security and privacy value of reducing attributes

Every data field introduces an added obligation for protection, updates, consent or lawful basis, access control, auditing, retention, and deletion. Minimization helps:

1. **Reduce breach impact:** an application holding only a pseudonymous subject ID and role exposes far less personal data than one storing full HR profiles.
2. **Limit unnecessary profile linking:** many systems do not need to know the same organization-wide identifier.
3. **Reduce inaccurate or stale data:** fewer copied attributes mean fewer locations requiring updates when names, departments, or managers change.
4. **Narrow application privilege surface:** a service without sensitive data cannot accidentally expose that data through APIs or logs.
5. **Clarify accountability:** every retained field has a defined purpose, authoritative source, owner, recipient, and retention limit.

However, **lacking essential data also creates risk**. For instance, dropping account mappings prevents Leaver workflows from finding accounts in target applications; removing employment status from policy could allow departed personnel to keep accessing systems. The goal is **enough data to make accurate decisions and prove enforcement**, not the smallest field count at all costs.

## 3. Defining "necessary" by purpose and decision

The best unit of minimization is **a concrete operation**, such as "create a work-management account," "evaluate invoice read access," or "lock access immediately when a contract ends." Avoid approving a blanket attribute bundle for all applications merely because "IAM needs to manage users."

For each attribute, answer:

1. **What is the purpose?** Which decision or operation cannot be completed safely without this field?
2. **Where is the authoritative source?** HRIS, IAM, IdP, resource owner, or which system is responsible for value accuracy?
3. **Who needs to receive it?** Central IAM, IdP, policy decision point, a SCIM app, an approver, or auditors?
4. **Is the raw value needed or an inferred conclusion?** Does the app need an exact birth date, or merely confirmation of an age condition?
5. **What freshness is required?** Read at decision time, cached for a few minutes, or state-synced by events?
6. **When is it no longer needed?** Define conditions for deletion, deactivation, revoking access, retention limits, and justified exceptions.

### 3.1. Data contract for an attribute

An **attribute contract** can specify:

| Field | Permitted purpose | Source | Recipient | Release condition | Stop sharing/retaining when |
|---|---|---|---|---|---|
| `personId` | Link identity to accounts | IAM | Provisioning service | Account creation/reconciliation | Per mapping governance and audit policy |
| `orgUnitId` | Compute baseline access groups | HRIS | IAM policy engine | Joiner/Mover and access checks | Role changes; remove stale copies |
| `managerId` | Route access approvals | HRIS | Approval workflow | Request requiring direct manager review | Workflow concludes and related evidence window ends |
| `workEmail` | Send notifications or serve as username if required by app | HRIS/IdP | Apps requiring email | Authorized and genuinely needed | Account deactivated or business need expires |
| `employmentEndAt` | Determine access termination timestamp | HRIS | IAM lifecycle engine | Contract status changes | After revocation completes and appropriate retention ends |
| `proofingStatus` | Know verification step is complete | Verification service | IAM/IdP as needed | Need to block access prior to verification | Per defined review and retention cycle |

There is no universal minimal field list. A payment application, an HR system, and a document repository have different legitimate needs. Such contracts must be approved individually based on purpose and actual deployment.

### 3.2. Classifying review outcomes

- **Required:** mandatory for safe operation or meeting clearly defined obligations.
- **Derived:** raw data can be replaced by a role, group, label, or verified assertion.
- **On demand:** read only when needed, not replicated into persistent storage.
- **Conditional:** released only when a corresponding feature is enabled or business condition is met.
- **Unnecessary:** no justified purpose; remove from schemas and sync pipelines.

A field being "handy for the future" is not a sufficient reason to push it into production systems today.

## 4. Designing selective attribute flows

Each system should see only the slice of an identity that it requires:

```mermaid
flowchart LR
    H["HRIS / HR source<br/>full business profile"] --> E["Filter by purpose<br/>and authoritative source"]
    E --> L["IAM lifecycle<br/>core ID, state, authorization attributes"]
    E --> A["Approval workflow<br/>managerId when needed"]
    L --> P["Policy engine<br/>role, orgUnitId, status"]
    L --> I["IdP<br/>subject, login, MFA"]
    I --> T["OIDC/SAML<br/>minimal claims per client"]
    L --> S["SCIM provisioning<br/>account key, username, active"]
    T --> APP["Application"]
    S --> APP
    P --> APP
    L --> AUD["Scoped audit metadata"]
```

Establish clear boundaries among:

- **Source of truth:** where source information is managed and updated.
- **Policy decision point (PDP):** where necessary attributes are used to evaluate access.
- **Provisioning connector:** where selected fields are transmitted to create/update accounts.
- **Token issuer:** where appropriate claims are issued for *a relying party* (an application consuming federated identity).
- **Audit store:** where evidence needed for traceability is stored, without turning it into a complete copy of personal data.

An **attribute release policy** is the set of rules specifying which client or service receives which claim/field under what conditions. This policy must be reviewed per application, and changes must be auditable.

## 5. Minimization at each Joiner–Mover–Leaver stage

### 5.1. Joiner: just enough data to verify, create accounts, and grant baseline access

A new employee typically passes through three distinct needs:

| Task | Data actually worth considering | Data typically unnecessary to send to every target |
|---|---|---|
| **Identity proofing** | Evidence matching required assurance level, verification outcome, timestamp, and trusted source | Document copies, biometric images, or raw verification artifacts |
| **Create identity/IdP account** | Core key, suitable login name, state, authentication method | Home address, family records, salary history |
| **Initial provisioning** | `orgUnitId`, `jobFunctionCode` or approved role, start date, access groups | Full contract description or recruiting dossier |
| **Create SaaS account** | `externalId`, `userName`, `active`, and specific fields the SaaS genuinely requires | All HRIS attributes merely because the connector can sync them |

When document verification is needed: prefer having a specialized service process it and return a clearly sourced result, such as `proofingAssuranceLevel` and `verifiedAt`. Do not send document images or ID numbers to a task management app simply because it requires verified users.

**Note:** "Substituting a verification result" is appropriate only if the recipient trusts the asserting source and legal/business requirements permit it. Certain specialized workflows genuinely require retaining original evidence in a controlled environment.

### 5.2. Mover: update relevant portions and revoke stale data/access

An employee transfers from Engineering to Finance:

1. HRIS updates `orgUnitId` and `jobFunctionCode` with an effective date.
2. IAM recomputes roles, groups, and policy attributes.
3. Applications managing permissions via groups receive only membership changes; they do not necessarily need the new department, title, and manager.
4. Revoke old roles, entitlements, attribute copies, or claims that no longer apply; refresh caches/sessions when policy requires.
5. Record changes and reconciliation results, avoiding copying the full HR profile into the audit trail.

Do not solve every update by running a "sync full profile" across all systems. Sending a **delta** of relevant fields reduces data propagation, but must be paired with reconciliation to correct drifted state.

### 5.3. Leaver: enough keys to revoke, no replication of termination reasons

To disable and revoke access, the lifecycle engine primarily needs to know **which identity**, **which accounts/credentials**, **effective timestamp**, **processing priority**, and **outcome at each target**.

Detailed termination reasons, medical details, or disciplinary records should not automatically appear in deprovisioning tickets, SCIM payloads, or SaaS logs. If urgent branching is required, use a limited operational code such as `deprovisionPriority=urgent` with narrow access scope.

Blocking login is not equivalent to deleting personal data. Separate:

- **Deactivation / revocation:** block sessions, tokens, accounts, and entitlements.
- **Retention:** keep evidence or account mappings for a justified duration.
- **Deletion / anonymization:** process no-longer-needed data across replicas and target systems per policy.

A Leaver event still requires a stable identifier key and an account mapping list. Deleting them too early can cause the system to miss residual access rights.

## 6. IdP, SSO, and OIDC: releasing claims per client need

The **IdP (Identity Provider)** authenticates the subject; **SSO** lets applications consume authentication outcomes. A federated identity system should not issue a single "all-user-fields" ID token to every relying party.

### 6.1. Scopes and claims

In **OpenID Connect (OIDC)**, the `openid` scope is used for OIDC authentication requests. Scopes such as `profile`, `email`, `address`, and `phone` request distinct groups of information; which specific claims the IdP returns depends on configuration, request parameters, and release policies.

Example with two applications:

| Application | Purpose | Scopes/claims worth considering |
|---|---|---|
| Document repository requiring login only | Identify subject and enforce permissions via internal service | `openid`, `iss`, `sub`, and mandatory token fields |
| Notification email app | Identify user and deliver notifications | `openid email` if email is genuinely needed |
| App needing display name | Personalized UI | Permitted name claim, rather than full `profile` if the IdP supports claim selection |

A conceptual login request:

```http
GET /authorize?response_type=code
    &client_id=docs-app
    &scope=openid
    &redirect_uri=https%3A%2F%2Fdocs.example.invalid%2Fcallback
    &state=<random-state>
    &nonce=<random-nonce>
    &code_challenge=<pkce-challenge>
    &code_challenge_method=S256
```

The values in this example are illustrative only. Actual implementations must adhere to OIDC/OAuth security requirements and appropriate client protections; reducing claims does not mean omitting mandatory fields or anti-attack steps.

A valid ID token still requires mandatory protocol claims such as `iss`, `sub`, `aud`, `exp`, and `iat`; you cannot "minimize" by stripping them. Tokens should carry the exact receiving service in `aud`; never take a token issued for application A and send it to application B.

### 6.2. Subject IDs and avoiding unnecessary cross-linking

`sub` is the subject identifier within the scope of an `iss`. If the IdP supports OIDC **pairwise subject identifiers**, relying parties in different sectors can receive distinct `sub` values, reducing unnecessary cross-application behavioral correlation.

Note: pairwise subjects are separated by **sector identifier**, not necessarily a unique value per client. IAM can still maintain a secure internal mapping to execute Joiner–Mover–Leaver. Avoid using email, phone number, or employee number as the ID token subject merely for convenient cross-system log joining.

With SAML, similarly consider a stable, low-disclosure `NameID` if supported by the provider; do not assume email is an immutable identity key.

### 6.3. Do not stuff "convenience" data into tokens

What to avoid:

- Placing date of birth, address, personal phone number, or full department hierarchy into tokens simply because an app asked for it once.
- Embedding hundreds of groups into every token, exposing organizational structure, bloating tokens, and carrying potentially stale permissions.
- Putting tokens or claims into URLs, client-side analytics, or access logs.
- Granting long-lived scopes like `offline_access` when an application has no need for long-lived refresh tokens and has not met token protection requirements.

Instead, use claims scoped to the application's purpose, permission-controlled endpoints to fetch additional data when required, appropriate token lifetimes, and access-state update/revocation mechanisms.

## 7. SCIM: syncing only the fields an application needs

**SCIM 2.0** defines User/Group resources and standardized APIs to provision, update, and deactivate accounts. SCIM does not dictate that an application must receive all HRIS data.

In the SCIM Core Schema, `userName` is a required User attribute; `id` is issued by the service provider; `externalId` is typically a linking key supplied by the client and is optional in the standard. Some applications require extra fields via connectors or custom schemas, which must be documented in the data contract.

Minimal account creation payload example:

```http
POST /scim/v2/Users HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <redacted-provisioning-token>

{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
  "externalId": "p-8c12",
  "userName": "u-p8c12",
  "active": true
}
```

Here `userName` is an alias rather than a personal email. This approach works only if the application supports it. Some apps require email to send invitations or serve as the account key; in those cases work email may be necessary, but that does not mean other apps must receive it too.

The application returns its provider-assigned `id`, e.g., `user-1024`. The provisioning service stores the link:

```text
personId=p-8c12
applicationId=task-app
tenantId=corp
externalId=p-8c12
scimId=user-1024
```

This mapping table must be protected, yet it is essential data for updating and revoking the right account. Avoid using a single global `externalId` without tenant or application boundaries.

### 7.1. Mover: syncing changes by group instead of profile

If an application only needs to know whether an employee has `finance-reader` access, one approach is for IAM to update SCIM group membership; the app does not need to see exact department names, job titles, or managers. However, verify how the app maps groups to permissions and whether it revokes rights when a group is removed.

### 7.2. Leaver: sending status instead of sensitive reasons

User deactivation example:

```http
PATCH /scim/v2/Users/user-1024 HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <redacted-provisioning-token>

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "replace", "path": "active", "value": false}
  ]
}
```

This payload does not need to attach detailed termination reasons. Afterward, IAM must still reconcile actual state and revoke non-SCIM access paths such as app sessions, API keys, or local accounts where applicable.

## 8. RBAC and ABAC: using minimal attributes for access decisions

**RBAC (Role-Based Access Control)** grants permissions through roles; **ABAC (Attribute-Based Access Control)** makes decisions based on attributes of the subject, resource, action, and environment.

### 8.1. Choose roles or groups when sufficient

If an application only needs to know "can this person read financial reports?", you can grant a `finance-report-reader` entitlement rather than supplying department, title, level, manager, and contract type.

Conversely, an ABAC-based application may genuinely need `orgUnitId` because documents span multiple units and decisions depend on the owning unit. The key is to **pass only attributes evaluated by policy**, from trustworthy sources and at sufficient granularity.

| Access requirement | Usable approach | Typically unnecessary |
|---|---|---|
| Read department document store | `orgUnitId` or `department-reader` | Home address, phone number |
| Access production while on-call | `onCallEligible=true` or on-call group, device posture | Entire organization's full on-call schedule |
| Check invoice approval limit | `approvalTier` or `maxApprovalAmount` per policy | Personal salary, contract dossier |
| Only trained personnel may operate machinery | `trainingValid=true` and expiration date | Complete exam answers and evaluation forms |

### 8.2. Supply conclusions instead of raw data

When a business process only needs to know whether a condition is satisfied, a **derived attribute** can be used:

```text
No need to provide:
  dateOfBirth = 1992-04-17

In an app needing only an age check:
  ageRequirementMet = true
  assertionIssuer = verified-attribute-service
  validUntil = 2026-12-31
```

This example illustrates the technical pattern only; selecting evidence and validity must align with business, legal, and trust-model requirements. A boolean flag is untrustworthy if the issuing system lacks verification backing or if its validity period cannot be checked.

### 8.3. Sample authorization policy

```text
permit(subject, action, resource, env) when:
    subject.lifecycleState == "active"
    AND action == "read"
    AND subject.orgUnitId == resource.ownerOrgUnitId
    AND env.deviceCompliant == true
```

In this example, the PDP needs active status, org unit ID, resource owner unit, and device compliance state. Full name, date of birth, or home address are not needed. Attributes can be fetched via a controlled interface at decision time rather than packing everything into long-lived tokens.

Minimization must go hand-in-hand with attribute **freshness**. An `orgUnitId` value lingering from before a mover transfer can grant erroneous access. Designs must explicitly specify cache TTLs, event synchronization, source unavailability handling, and behavior when required attributes are missing.

## 9. Privacy-preserving techniques: not every method replaces minimization

| Technique | Primary effect | Limitations to remember |
|---|---|---|
| **Field removal** | Avoids processing unnecessary data | Requires knowing actual purpose and requirements |
| **Generalization** | Reduces granularity, e.g., keeping region instead of street address | May still identify individuals when combined with other fields |
| **Derivation / predicate** | Converts sensitive values into verified conditions | Requires trusting the source and tracking expiration |
| **Pseudonymization** | Replaces direct identifiers with linkable pseudonyms | Not automatically anonymous; mapping tables are highly sensitive |
| **Tokenization** | Replaces values with tokens and stores mappings in a separate vault | Token vault requires access controls and lifecycle governance |
| **Hashing** | Supports matching in certain problems | Hashes of predictable values like emails can be dictionary-guessed; does not eliminate identifiability |
| **Attribute-on-demand** | Supplies attributes only when needed | Requires access control, caching strategy, availability, and logging controls |
| **Data retention policy** | Deletes or restricts data when purpose ends | Must cover replicas, caches, backups, logs, and third parties |

**Encryption** protects data against unauthorized reading, yet the receiving system can still decrypt and use it; encryption does not replace removing unnecessary fields. **Pseudonymization** likewise does not automatically stop data from being personal data.

Do not invent custom anonymization algorithms or declare "absolute safety" simply because names were removed. Combinations such as small departments, rare job titles, and activity timestamps can re-identify an individual.

## 10. Non-human identities: minimizing both attributes and privileges

Service accounts, workload identities, pipelines, and bots must be managed in IAM, yet do not need human-style personal profiles.

A service identity may need:

```json
{
  "serviceIdentityId": "svc-reporting-prod",
  "ownerTeamId": "team-platform",
  "purposeCode": "nightly-report",
  "environment": "production",
  "allowedResourceIds": ["reporting-bucket"],
  "credentialType": "workload-federation",
  "reviewDueAt": "2027-01-31T00:00:00Z"
}
```

Use an **owner team** where appropriate rather than copying the names and personal emails of everyone who has ever maintained the service across multiple registries. IAM still needs to resolve an accountable point of contact, but contact details can be resolved through a controlled internal directory.

Minimization here has two related yet distinct halves:

- **Attribute minimization:** the service identity holds only information required for management, authentication, review, and operation.
- **Least privilege:** the service identity itself receives only permissions genuinely needed on the right resources, environments, actions, and timeframes.

When an owner leaves the organization, IAM updates ownership relationships and reviews service secrets/privileges; avoid tying service accounts to a departed employee's credentials. Do not automatically delete an active production workload merely because its creator left the company.

## 11. Logs, audit trails, and observability must also be minimized

IAM auditing needs to answer:

- Which subject was granted or revoked which entitlement?
- Which event and policy triggered the decision?
- Who or which mechanism approved it?
- Which targets received commands, and what were the verification results?
- Are there residual privileges or incomplete reconciliation steps?

These questions usually do not require full copies of HR profiles, verification documents, token contents, or raw SCIM payloads.

Example of a scoped audit event:

```json
{
  "eventId": "evt-3982",
  "correlationId": "jml-1142",
  "timestamp": "2026-11-23T08:45:00Z",
  "subjectId": "p-8c12",
  "sourceEventId": "hr-evt-774",
  "action": "account.deactivated",
  "targetApplicationId": "task-app",
  "policyVersion": "lifecycle-v3",
  "result": "confirmed"
}
```

Use opaque IDs only when investigators have an authorized lookup path. Logs may still be linkable to an individual and must be protected as identifiable data while correlation remains possible.

### 11.1. Fields to exclude from default logs

- Passwords, OTPs, private keys, access tokens, refresh tokens, provisioning bearer tokens.
- Full OIDC ID tokens or SAML assertions when there is no specific operational need.
- Document scans, home addresses, personal phone numbers, raw proofing data.
- Full HRIS payloads and fields not participating in the decision.
- Error strings returned by target systems that might contain passwords, auth headers, or PII.

Using a **log field allowlist** is more effective than merely filtering a list of known secrets: when the source schema adds a new field, that field will not inadvertently be written into logs. Protect log stores with access controls, bounded retention periods, and appropriate tamper-resistance measures.

## 12. Managing copies, caches, and retention limits

Removing an attribute from a provisioning payload does not guarantee existing copies disappear. Inventory data locations:

| Storage location | Risk | Control |
|---|---|---|
| HRIS / business source | Profiles used beyond original purpose | Split APIs by purpose, restrict roles |
| IAM identity store | Becomes a full mirror of the HRIS | Import only required fields, define ownership |
| IdP / user directory | Every relying party can read overly broad profiles | Claim release policy, API access control |
| SCIM target / SaaS | Data retained after user departure | Data contracts, deletion workflows, contract reviews |
| Tokens, sessions, and caches | Stale claims continue granting access | TTLs, invalidation, and entitlement event controls |
| Logs, traces, event queues, dead-letter queues | PII leaks in debug or error payloads | Redaction, restricted access, per-type retention |
| Data warehouse / analytics | Identity data reused for profiling | Aggregation, pseudonymization, purpose reviews |
| Backups / snapshots | Copies outlive operational records | Retention/restore policies, cyclical cleanup as appropriate |

Example lifecycle rule for `managerId`: only the approval workflow needs it directly; post-approval, audit evidence can retain the **actual approver's ID** and policy version instead of replicating the current manager ID to every application. If a manager changes later, approval history must still reflect the decision at that point in time.

Deletion policies must account for retention obligations, applicable regulations, disputes, and investigative needs. No single fixed TTL fits every type of identity data; retention must be defined per purpose and data layer.

## 13. Designing a "minimum attribute set" per application

### 13.1. Practical case: report-reading application

Requirement: employees can log in and read reports for their own unit; the app does not send email, does not verify identity documents, and does not self-approve permissions.

**Initial design (overly broad):**

```json
{
  "employeeNumber": "E-2026-0042",
  "fullName": "Tran Linh",
  "workEmail": "linh@example.invalid",
  "personalPhone": "+84-000-000-000",
  "dateOfBirth": "1992-04-17",
  "homeAddress": "example address",
  "departmentName": "Finance",
  "jobTitle": "Analyst",
  "managerName": "Example Manager",
  "orgUnitId": "finance",
  "entitlements": ["report-read"],
  "active": true
}
```

**Controlled minimal design:**

```json
{
  "subject": "app-scoped-subject-761",
  "active": true,
  "entitlements": ["report-read"],
  "orgUnitId": "finance"
}
```

In this design, `orgUnitId` is kept because the application must filter reports by unit; `entitlements` expresses access reviewed by IAM. If an external policy engine can check data scope without sending `orgUnitId` to the application, the payload can be narrowed even further. Conversely, if the app truly sends notifications, work email can be added for that specific purpose.

Conditions for the minimal design to remain secure:

- The application validates token/session integrity, subject, and audience; it does not trust an `active` flag from user-controlled input.
- `entitlements` and `orgUnitId` are issued by a trustworthy source with appropriate freshness.
- IAM retains an internal mapping from the app-scoped subject to the core identity to support mover/leaver flows.
- Data-scope filtering is enforced at the backend or policy layer, not merely by hiding UI buttons.
- Revocation or update mechanisms exist when the user changes units or leaves the organization.

### 13.2. Example attribute contract for an application

```yaml
applicationId: reporting-app
purpose: "Log in and read unit-scoped reports"
identityLink:
  source: iam
  subjectKind: app-scoped-opaque-id
releasedAttributes:
  - name: active
    purpose: "Allow only active subjects"
    source: iam-lifecycle
  - name: entitlements
    purpose: "Assert report-read permission"
    source: access-policy
  - name: orgUnitId
    purpose: "Scope reports by unit"
    source: hris-via-iam
unreleasedAttributes:
  - personalPhone
  - dateOfBirth
  - homeAddress
  - managerName
reviewTriggers:
  - role-change
  - application-feature-change
  - policy-change
  - periodical-access-review
```

This YAML illustrates an internal contract structure, not a universal SCIM/OIDC configuration standard. In practice, add access control, release conditions, freshness, retention, contract owner, and missing-data handling.

## 14. Embedding minimization into development and operations

A practical implementation process:

1. **Map data flows:** from HRIS/partner sources through IAM, IdP, policy service, SCIM, SaaS, logs, and analytics stores; establish tenant boundaries.
2. **Inventory actual fields:** include schema fields, token claims, headers, traces, queues, backups, and exported reports.
3. **Bind a purpose to every field:** if there is no concrete consumer and decision, flag it for removal.
4. **Pick lower-disclosure representations:** roles, groups, opaque IDs, boolean predicates, or on-demand queries if still accurate.
5. **Restrict schemas/claims per recipient:** allowlists for OIDC, SAML attribute release, SCIM mappings, logs, and API responses.
6. **Set freshness controls:** JML events, authoritative sources, timeouts, cache invalidation, reconciliation, and source-outage handling.
7. **Define retention and deletion:** by field type, purpose, receiving system, audit evidence, and legal obligations.
8. **Test with role-change/departure scenarios:** verify unnecessary attributes vanish while accounts, sessions, and entitlements are still thoroughly revoked.
9. **Monitor drift:** alert when a SaaS adds new sync fields, tokens gain extra claims, logs contain PII, or audit loses required evidence.
10. **Re-review when features change:** a previously needed field may become redundant; a new purpose must be evaluated separately.

### 14.1. Example automated attribute allowlist check

An application or connector can validate provisioning payloads before sending:

```python
ALLOWED_SCIM_FIELDS = {"schemas", "externalId", "userName", "active"}

def build_scim_user(identity):
    payload = {
        "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
        "externalId": identity.person_id,
        "userName": identity.app_username,
        "active": identity.is_active,
    }
    unexpected = set(payload) - ALLOWED_SCIM_FIELDS
    if unexpected:
        raise ValueError(f"Unexpected attributes: {sorted(unexpected)}")
    return payload
```

This is illustrative Python pseudocode. Production systems still require SCIM schema validation, error/timeout handling, safe retries, and connector authentication. The core idea is to **explicitly select released fields** so HRIS schema extensions never accidentally push extra PII to every application.

### 14.2. Metrics to track

| Metric | Interpretation | Usage |
|---|---|---|
| **Excess attributes per integration** | Number of shared fields lacking an approved purpose | Prioritize removal by sensitivity |
| **Sensitive claim exposure** | Number of clients receiving sensitive claims | Review necessity and tighten release controls |
| **Attribute freshness** | Delay between source change and state used for authorization | Assess mover/leaver risk |
| **PII in logs incidents** | Log/trace events containing unauthorized data | Fix logging and redaction pipelines |
| **Retention exceptions** | Records past scheduled processing deadlines without an approved exception | Clean up data or document valid basis |
| **Reconciliation gap** | Number of targets whose data/access diverges from desired state | Focus on residual access |

Do not treat "fewest fields" as the sole KPI; if essential fields are stripped, provisioning failures or missed access revocations may rise. Track IAM quality concurrently.

## 15. Common mistakes

**Syncing the entire user profile for convenience.** This turns every application into a partial HR repository. Start from the application's function and justified minimal fields.

**Assuming every claim in the IdP is safe to release.** The IdP stores data to serve many functions; each relying party's read scope must be restricted individually.

**Using email as a long-term linking key.** Emails can change or be recycled. IAM needs a stable identity key; applications can use opaque subjects when supported.

**Replacing date of birth with a flag without guaranteeing source or expiration.** Derived attributes still require verifiable trustworthiness, scope, and validity period.

**Deleting account mappings too early to reduce data.** Without knowing which target accounts belong to a departed employee, IAM struggles to reconcile or revoke remaining access. Retention periods must match security and audit needs.

**Trimming API payloads while forgetting logs, caches, and replicas.** A field removed from SCIM that still sits in traces or a data warehouse fails lifecycle-wide minimization.

**Keeping stale mover attributes indefinitely to avoid disruption.** Historical rights and evidence can be retained under control; claims and entitlements used for current access must reflect the new role.

**Treating pseudonyms or hashes as anonymous data.** If reverse linking or individual inference remains possible, identifiability risks and corresponding protective obligations still apply.

**Stripping essential audit information too.** Reducing data must never prevent the system from proving who granted access, who approved it, and where access was revoked.

## 16. Quick review checklist before releasing an attribute

| Check question | Passing sign |
|---|---|
| Does each attribute have an explicitly stated purpose? | Concrete consumer and decision identified |
| Have lower-disclosure values been evaluated? | Evaluated roles/groups/derived attributes |
| Is there a stable key for managing JML? | Opaque ID and properly scoped mapping |
| Are data source and freshness clear? | Source of truth, event/version, and TTL documented |
| Do OIDC/SAML tokens release only required claims? | Client-specific release policy |
| Does SCIM send only fields genuinely serving accounts? | Allowlist mapping and connector tests |
| Do RBAC/ABAC have enough data for accurate decisions? | Policy tests for joiner, mover, leaver |
| Are logs free of secrets or profile copies? | Logging allowlist, redaction, access control |
| Do service identities have clear owners and scope? | No dependency on personal credentials |
| Are retention, deletion, and reconciliation defined? | Schedule and owner per storage location |

## 17. Conclusion

Minimizing identity attributes is a **purpose- and lifecycle-driven design decision**, not a column-pruning cleanup at the end of a project. IAM needs a stable identity to accurately manage subjects, JML state, and access; each IdP, application, and policy engine needs only the slice of data suited to its task.

For **Joiner**, collect enough to verify and provision baseline access. For **Mover**, update necessary attributes and remove stale rights/claims. For **Leaver**, keep enough mappings and evidence to revoke access thoroughly while stopping unnecessary data sharing and processing. Across all stages, restrict information flowing through **SSO/OIDC/SAML**, **SCIM**, **RBAC/ABAC**, and **auditing**, including for service accounts.

A system doing minimization well can answer two questions with evidence: **"Why does this system need that attribute?"** and **"When that reason expires, how are the data and related access updated or revoked?"**

### References

- [RFC 7643 — System for Cross-domain Identity Management: Core Schema](https://www.rfc-editor.org/rfc/rfc7643), describing User/Group attributes, `id`, and `externalId`.
- [RFC 7644 — System for Cross-domain Identity Management: Protocol](https://www.rfc-editor.org/rfc/rfc7644), describing provisioning APIs and PATCH.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html), including ID tokens, scopes, claims, and pairwise subject identifiers.
- [NIST SP 800-63 Digital Identity Guidelines](https://pages.nist.gov/800-63-4/), guidance on identity proofing, authentication, and federation by assurance level.
