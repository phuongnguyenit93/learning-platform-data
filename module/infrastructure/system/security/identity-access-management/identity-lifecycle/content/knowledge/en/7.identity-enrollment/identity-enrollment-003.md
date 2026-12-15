# Assigning Employee Identifiers in Identity Enrollment

In the **Identity enrollment** workflow (recording and establishing identities), an **employee identifier** is the identifier an organization uses to recognize an HR record within a defined scope. When the HRIS (Human Resources Information System) confirms that a person has joined the organization, IAM (Identity and Access Management) must ingest or accurately link that identifier to a digital identity before creating accounts and granting permissions per policy. The goal is not merely to "populate an employee ID field," but to **bind the right HR record to the right principal, accounts, and active employment relationship**.

For example, an employee with HR ID **004281** is onboarded into the support department. IAM needs to know which HR system issued this ID, what the uniqueness scope of the ID is, whether the profile has been verified, which IdP account belongs to that person, and which permissions may be granted. Entering the wrong ID or binding it to an existing account can grant access to the wrong person. Treating an email change as a new hire can create duplicate accounts or miss old permissions during revocation.

This lesson sits in the **Identity enrollment** chapter of the IAM identity lifecycle management module. It connects employee identifier assignment to **Joiner–Mover–Leaver (JML)**, identity proofing, account provisioning, IdP/SSO, SCIM, RBAC/ABAC, reconciliation, auditing, and reducing residual access. There is no single employee ID scheme applicable to every enterprise; scope and issuance rules must come from authoritative data sources and organizational policy.

## 1. What is an employee identifier, and what is it not?

An **employee identifier** (employee ID / employee number) is a value used to identify an HR record or employment relationship within **a defined scope**. Depending on the HRIS, this value may be called employee number, personnel number, employee ID, or staff code. These labels **do not guarantee identical semantics** across systems: in some places the identifier stays with a person over time, while in others it is tied to each hire, contract, legal entity, or payroll record.

An employee identifier is **not** proof that the person signing in owns the identifier, not a password, not an access permission, and not a substitute for identity proofing. If someone knows or guesses another person's employee number, they must not be allowed to claim that identity or request an MFA reset without additional verification steps.

### 1.1. Distinguishing common identifiers

| Term | Entity identified | Key characteristics to remember |
| --- | --- | --- |
| **Person identifier** | An individual within the identity management domain. | Can persist across multiple employment relationships if the organization has suitable linking rules and evidence; not all organizations maintain one. |
| **Employee identifier / Employee number** | HR record or employee relationship as defined by the HRIS. | Must know the issuing source, uniqueness scope, and offboarding/rehire rules. |
| **Employment / Assignment identifier** | A specific employment relationship, contract, position, or assignment. | One person may have multiple work relationships and multiple assignment IDs historically. |
| **Identity ID in IAM/IGA** | Digital identity record managed by the IAM platform. | Used as an internal key for account linking, policies, and auditing; may differ from the HR ID. |
| **Directory/IdP account ID** | An account object in a directory or IdP. | Typically generated and managed by the target system; one person may have multiple accounts. |
| **Username / Email** | Name used for signing in or contacting a user. | Can change, collide in another domain, or be reused; should not default to an immutable key. |
| **SCIM User.id** | A User resource on a SCIM service provider. | Assigned by the service provider to the resource; not by default the HR employee number. |
| **SCIM externalId** | Key supplied by a provisioning client to recognize its own resource. | Requires knowing the client, namespace, and mapping rules; does not inherently equal employee number. |
| **OIDC subject (sub)** | Subject identified by the OpenID Provider within issuer scope and client rules. | Do not assume `sub` is an employee number; an IdP may use public or pairwise subjects. |
| **Service/workload identity** | Non-human application, service account, job, or workload. | Requires its own identifier and owner; typically not assigned an employee identifier like a human employee. |

**Example:** an individual has internal person ID **person-739**, employee number **004281**, IAM identity ID **iam-10018**, IdP account ID **idp-71a**, and CRM account **crm-8821**. These are **five objects/keys across different domains** that can link to the same person. Keeping these linkage relationships explicit allows changing usernames without losing history and helps offboarding find all accounts that must be revoked.

### 1.2. Two equally valid interpretations of employee number

**Model A — person-scoped identifier:** The HRIS issues an employee number and retains it when the employee transfers units or is rehired, within policy limits. IAM can use the **source + employee number** pair as a strong signal for linking records, while still checking verification conditions and conflicts.

**Model B — employment-scoped identifier:** Someone who leaves and returns is issued a new employee number, or holds different numbers across two legal entities. IAM needs a separate person/identity linking layer if business rules allow it, while keeping each employment record's own state and effective period.

Do not assume Model A applies to every enterprise. HRIS rules and the data contract between HR and IAM dictate the correct interpretation.

## 2. Requirements for a trustworthy employee identifier

### 2.1. Uniqueness scope must be defined

Identifier **004281** might be unique across the whole organization, or only within a subsidiary, HR tenant, or data source. Thus, the identifying key may need to be **(sourceSystem, namespace, employeeIdentifier)** rather than **employeeIdentifier** alone.

| Requirement | Sample verification question | Consequence if ignored |
| --- | --- | --- |
| **Authority** — issuance authority | Which HRIS issues the ID? Can another HR source write to this field? | Two systems issue conflicting IDs independently. |
| **Scope** — uniqueness scope | Is the ID unique per enterprise, legal entity, or tenant? | Two people with the same ID are merged into one identity. |
| **Stability** — stability | Does the ID change upon department, legal entity, or contract changes? | Attribute updates are misinterpreted as a new hire. |
| **Reuse policy** — reuse rules | Can a departed employee's ID be reissued? After how long? | Accounts or historical permissions are misbound to a new person. |
| **Canonical format** — standard format | Are leading zeros preserved? Are case, spaces, or hyphens significant? | Wrong normalization alters the actual identifier. |
| **Evidence** — linkage evidence | Is there a confirmed HR record and effective status? | ID assignment occurs on unverified data. |
| **History** — change history | Are old ID, new ID, source, reason, and effective time logged? | Cannot trace accounts and permissions created prior to a change. |
| **Security & Privacy** | Who can view/edit the ID? Can the ID be used for bulk lookup? | HR data exposure or account spoofing vectors. |

**Employee identifiers should generally be handled as strings**, even when numeric-only. String **"004281"** differs from **"4281"** if the HR source treats leading zeros as part of the identifier. Never cast the ID to an integer, strip leading zeros, or alter casing without HR-approved normalization rules.

### 2.2. Do not use employee identifiers as authentication secrets

Employee IDs may appear on badges, payslips, internal documents, or URLs. Therefore:

- Do not use an employee number as a **password**, MFA factor, or sole verification answer.
- Do not allow entering a valid employee number to automatically link an IdP account or recover access.
- Do not grant roles/entitlements simply because a client supplies an employee number in a request.
- Avoid exposing the identifier in URLs, error messages, or logs outside necessary scope; limit sequential enumeration.
- Always verify the **issuer/source** and check the permissions of the system submitting changes; data from untrusted sources should be treated as unverified input.

These requirements are especially critical when integrating multiple HRIS platforms, contractor systems, or self-service onboarding flows.

## 3. Who actually assigns employee identifiers?

In common architectures, the **HRIS or an authorized HR management process** issues the employee number. IAM ingests, validates, and binds that identifier to the identity record. IAM may generate its own **internal identity ID**, but should not invent an employee number "on HR's behalf" unless the data contract explicitly delegates that authority to IAM.

Typical roles:

| Role / Component | Responsibility |
| --- | --- |
| **HR / Authoritative HRIS** | Confirms profiles, employment relationships, employee numbers, statuses, and effective dates. |
| **Identity proofing / Enrollment owner** | Verifies the right person/record according to risk level; handles missing or conflicting evidence. |
| **IAM/IGA** | Normalizes per policy, checks duplicates, creates/links identities, evaluates access, and governs workflows. |
| **Directory / IdP** | Manages authentication accounts; stores its own account ID and permitted synced attributes. |
| **Provisioning connector / SCIM client** | Sends authorized changes to target application resources and accounts. |
| **Application owner** | Defines which entitlements match employee roles, statuses, and attributes. |
| **Security / Audit / Data stewardship** | Monitors misprovisioning, residual access, audit trails, and data protection controls. |

Creating a hiring requisition **does not mean** identity proofing has occurred or an activatable employment relationship exists. Depending on policy, the system may pre-stage an identity/account in a pending state, while **login activation and access grants** must wait for approved business milestones.

## 4. Workflow for assigning and linking employee identifiers during enrollment

~~~mermaid
flowchart TD
    HR["HRIS: confirmed record + employee number"] --> VAL["IAM validates source, format, scope, effective status"]
    VAL --> LOOKUP{"Existing binding for same key?"}
    LOOKUP -->|No| LINK{"Evidence linking to prior person?"}
    LOOKUP -->|Yes, consistent| EXIST["Use existing identity"]
    LOOKUP -->|Yes, conflicting| REVIEW["Halt linking and perform manual review"]
    LINK -->|Yes, approved| EXIST
    LINK -->|No| NEW["Create new IAM identity"]
    EXIST --> BIND["Persist binding with history, check uniqueness"]
    NEW --> BIND
    BIND --> POLICY["Evaluate desired access per JML, RBAC/ABAC, approvals"]
    POLICY --> PROV["Create/link accounts in IdP and applications"]
    PROV --> VERIFY["Readback/reconcile accounts, permissions, and audit"]
    VERIFY -->|Mismatch| REMED["Error ticket, owner, remediation"]
    VERIFY -->|Match| DONE["Enrollment confirmed complete"]
    REMED --> VERIFY
~~~

### Step 1 — Receive records from the authoritative source

At minimum, identify the **source system**, **employee identifier**, **ID scope**, **identity/relationship status**, **effective date**, and a reliable record reference for verification. Multiple sources may contain colliding IDs; never merge them merely because the string values match.

For example, the same string **004281** in HRIS-A of legal entity A and HRIS-B of legal entity B may belong to two different individuals. Safe identification must retain source/namespace in the binding key.

### Step 2 — Verify and validate eligibility

Verify that the record is valid under HR workflows; that the ID conforms to the format and scope published by the source; that the status permits identity creation at this time; and whether the event is duplicated, late-arriving, or superseded by a newer version.

**Identity proofing** verifies an individual using appropriate evidence; the mere appearance of an employee number in HRIS **does not automatically** perform proofing. If records are missing, the source is untrusted, or multiple records conflict, the workflow must route to verification rather than "guessing" the best match.

### Step 3 — Check duplicates and link to existing identities

IAM looks up the mapping for key **(sourceSystem, namespace, employeeIdentifier)**. If the key is already bound to a consistent identity, handle it as an existing update or change. If not, check for a verified person-level link, such as a rehire case. Without sufficient evidence, create a new identity per workflow; if collision signs appear or two identities claim the same ID, **do not auto-merge**.

Never treat **identical emails**, **matching names**, or **matching dates of birth** as sufficient to automatically conclude two records belong to the same person. Merging or splitting identities affects access permissions and audit history, requiring evidence, approval workflows, and appropriate rollback capability.

### Step 4 — Persist binding and history

Store the employee identifier as an **external identity binding** with source and scope. If an employee number is changed by HR, record the **old value**, **new value**, **effective time**, **reason, and synchronized systems**; never erase linkage traces to old accounts.

The software must prevent concurrency conflicts: two simultaneous enrollment requests must not create two IAM identities for a key verified as unique. Application-layer lookup checks should be paired with consistency constraints or atomic write operations suited to the data store design.

### Step 5 — Provision accounts/permissions conditionally, then verify

Only after the identity is linked does IAM compute **desired access** from employment status, role, department, location, and verified attributes. **RBAC** can grant baseline role permissions; **ABAC** can evaluate additional conditions at the resource or request time.

Assigning an employee identifier **does not by itself grant access**. The system must clearly separate:

- **Identity bound:** HR ID ↔ identity accurately established.
- **Account provisioned:** IdP/application account created or linked.
- **Access granted:** valid entitlements applied.
- **Verified:** actual target state reconciled and matches the decision.

If a connector fails, record the error and responsible owner; never mark the entire process successful simply because IAM saved the employee number.

## 5. Reference data model

### 5.1. Identity and binding record

~~~json
{
  "identity": {
    "identityId": "iam-person-739",
    "type": "HUMAN",
    "lifecycleState": "PENDING_START"
  },
  "employmentBinding": {
    "sourceSystem": "HRIS-A",
    "namespace": "legal-entity-VN01",
    "employeeIdentifier": "004281",
    "employmentRecordId": "hr-contract-1901",
    "effectiveFrom": "2026-08-01T00:00:00+07:00",
    "effectiveTo": null,
    "verificationStatus": "VERIFIED",
    "sourceVersion": 18
  },
  "accountBindings": [
    {
      "targetSystem": "CorporateIdP",
      "targetAccountId": "idp-71a",
      "accountState": "STAGED"
    }
  ]
}
~~~

This is an **illustrative schema constructed for this lesson**, not an official payload of any IAM standard. Fields are separated to avoid overloading a single value for multiple purposes:

- **identityId** is IAM's internal identity management key.
- **employeeIdentifier** is the employee ID following HRIS semantics.
- **employmentRecordId** identifies the employment relationship/record if supplied by the source.
- **targetAccountId** is the account key managed by the IdP or application.
- **effectiveFrom/effectiveTo** determine when the binding is active over time.
- **sourceVersion** helps identify stale vs. newer updates when the source supplies meaningful versions.

Real systems may require a separate person identity, multiple employment bindings, multiple accounts, approval history, and exception states. Avoid cramming every relationship into a single employee number field.

### 5.2. Uniqueness rules and concurrency handling

A sound design can build a lookup key of **sourceSystem + namespace + employeeIdentifier** and constrain it so that within the same effective interval, one key cannot simultaneously bind to two conflicting identities. If HR permits ID reuse or concurrent contracts, the key and effective-dating history must accurately reflect that model; do not impose arbitrary all-time uniqueness if the business model prohibits it.

The pseudocode below illustrates the order of controls:

~~~text
enroll(hrEvent):
    require authenticatedAuthoritativeSource(hrEvent)
    require validEmployeeIdentifier(hrEvent)

    key = (
        hrEvent.sourceSystem,
        hrEvent.namespace,
        canonicalizeByApprovedSourceRules(hrEvent.employeeIdentifier)
    )

    begin transaction
        if eventAlreadyProcessed(hrEvent.eventId):
            return recordedOutcome(hrEvent.eventId)

        current = findEffectiveBinding(key, hrEvent.effectiveAt)

        if current conflicts with verified person or employment evidence:
            recordReviewRequired(hrEvent.eventId, "IDENTITY_COLLISION")
            commit
            return REVIEW_REQUIRED

        identity = current.identity
                   or resolvePreviouslyVerifiedPerson(hrEvent)
                   or createNewIdentity()

        saveBindingAtomically(identity, key, hrEvent.sourceVersion)
        recordDecisionAndSourceEvidence(hrEvent.eventId, identity)
    commit

    enqueueProvisioningForDesiredState(identity, hrEvent.eventId)
    return PENDING_TARGET_VERIFICATION
~~~

Pseudocode is **not a production implementation**. Real systems require source authentication, transaction/constraint management, recovery rules, identity-linking invariants, race-condition handling, and an appropriate event-ordering model. Creating accounts in external applications outside the IAM data transaction must be managed via stateful jobs, idempotency/retries, and post-execution reconciliation.

### 5.3. Why not use employee number as the primary key for every table?

Suppose all entitlements and audit logs directly reference the employee number. If HR must change the ID due to a legal-entity merger or a rehire receives a new ID, numerous links must be rewritten, risking loss of audit history. An **internal identity ID independent of HR ID formats** preserves linkage, while the employee identifier is stored as a source-scoped, time-bounded binding.

This does not mean an internal identity ID automatically proves two HR records belong to the same person. Linking still requires governance and verification evidence.

## 6. Mapping employee identifiers to IdP, SSO, and SCIM

### 6.1. IdP and SSO use authentication-domain identifiers

Directories/IdPs typically have their own account IDs, usernames, and extended attributes. IAM can synchronize the employee number for lookup and reconciliation **when sharing is permitted and necessary**. However:

- **IdP account ID** does not have to match the employee number.
- **Username/email** may change when a user changes names, domains, or departments.
- **OIDC `sub`** must be interpreted within the issuer context and IdP subject generation rules; never assume employee number is the default for `sub`.
- **SAML `NameID`** has multiple formats and lifecycles; do not assume it is an immutable HR key.
- **SSO authenticates** and passes identity assertions; it does not guarantee that the application account holds valid permissions or has been revoked.

An application requiring identity correlation must use a designed mapping between the IdP subject and the application account rather than matching solely on display name or email.

### 6.2. SCIM has `employeeNumber`, but not all applications support it

In **SCIM 2.0**, the **employeeNumber** attribute is defined in the **Enterprise User extension** (RFC 7643), not as a required attribute in the User core schema. Check whether the target application supports this extension, its mapping behavior, and data constraints.

Three common fields with distinct roles:

| SCIM field | Meaning | Cautious usage |
| --- | --- | --- |
| **User.id** | Resource ID assigned by the SCIM service provider. | Used for resource operations on that specific provider; do not overwrite with HR ID by assumption. |
| **externalId** | Reference ID supplied by the provisioning client for the resource. | Can carry the IAM identity ID or a custom key per connector contract. |
| **Enterprise User.employeeNumber** | Employee ID in the Enterprise User extension. | Can hold the HR employee identifier if the app supports it and synchronization is appropriate. |

Example **illustrative User creation payload** for a provider supporting the Enterprise User extension:

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User",
    "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"
  ],
  "userName": "nhanvien.4281@example.invalid",
  "externalId": "iam-person-739",
  "active": false,
  "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User": {
    "employeeNumber": "004281",
    "department": "CustomerSupport"
  }
}
~~~

In the example, **`active: false`** represents an account staged before activation; actual behavior depends on policy and provider capabilities. The creation response typically returns the **provider's `id`**, which must be saved back to the account binding. The HR ID should be transmitted as a string; never automatically turn it into a username or access key.

If a provider supports only SCIM core or lacks `employeeNumber`, IAM can keep the mapping internally and send only attributes genuinely supported by the application. Do not abuse other fields such as `department`, `costCenter`, or address fields to store employee numbers.

### 6.3. Custom APIs and applications without SCIM

For applications using custom APIs or manual provisioning, still maintain:

1. Target application account key and stable mapping to IAM identity ID.
2. Clear rules for locating accounts when email/username changes.
3. Logged account create/update/disable results with task IDs.
4. Detection of duplicate or orphaned accounts after sync.
5. Periodic reconciliation, since permissions may be granted directly by admins outside IAM.

Accurate identification only answers **"whose account is this?"**; authorized permissions must still be governed by policy and approvals.

## 7. How Joiner–Mover–Leaver affects employee identifiers

### 7.1. Joiner: establish linkage and activate on time

**Scenario:** HRIS generates employee number **004281** for a new hire starting on Aug 1. Before that date, IAM may record the identity in a pending state, validate data, and stage accounts per policy. Once eligible:

1. Receive the onboarding event from the authoritative HRIS.
2. Verify/accept evidence of the person and employment relationship.
3. Check for duplicate HR keys in the appropriate namespace.
4. Assign or bind the internal identity ID and employee identifier.
5. Compute baseline access and process approvals for sensitive permissions.
6. Provision to IdP/SCIM/API, enforce MFA requirements, and verify outcomes.

The **existence of an employee identifier** does not mean access must be granted immediately; HR often creates records ahead of the start date.

### 7.2. Mover: usually keep the identifier and update permissions

**Scenario:** an employee transfers from support to finance under the same employment relationship. The employee number usually **does not need to change**, unless HR policy dictates otherwise. IAM updates role, department, or location attributes, recalculates desired access, **removes obsolete permissions**, and grants new ones after required approvals.

The employee identifier helps IAM correlate the event to the right identity even if the user changed email or username. For administrative permissions, evaluate **Segregation of Duties (SoD)** and prune excess access; keeping a stable employee number never justifies retaining all old-role privileges.

**Variant:** transferring to a different legal entity may generate a new employment record or employee identifier in the HRIS. In that case, do not automatically treat them as a brand-new person or automatically equate the two profiles; IAM must rely on person-linking evidence and approved transfer rules.

### 7.3. Leaver: disable access while preserving necessary audit links

When HR confirms an employee's departure, IAM uses identity and account bindings to locate **all related accounts**, then disables/deprovisions them per policy, removes entitlements, handles active sessions/tokens/credentials as needed, and verifies target applications.

Employee numbers should not be deleted or reused in the IAM store in a way that breaks audit history. However, **retention** of identifiers must have a valid basis and timeframe per data protection policies; do not assume all data is kept indefinitely.

The Leaver process is complete only when required access paths have been **verified as blocked**, not merely when the HRIS status field flips to terminated.

### 7.4. Rehire: "returning person" or "new profile"?

A former employee returns after two years. Possibilities include:

| HR policy | Required enrollment handling |
| --- | --- |
| **Reissue the same employee number** | Check history and same-person evidence; re-establish active relationship; recompute permissions from scratch. |
| **Issue a new employee number** | Verify linkage to prior person/identity where permitted; record new binding; never auto-merge solely by email or name. |
| **Old ID reused for a different person** | Distinguish via source, namespace, effective history, and verified attributes; never assign predecessor's accounts/permissions to the new hire. |
| **Concurrent multiple contracts** | May hold multiple employment/assignment IDs; decide single vs. multiple identities/accounts per policy while isolating permissions per relationship. |

A rehire is **not** grounds to restore all previous permissions by default. New access must be evaluated against current status, role, scope of work, and approvals.

## 8. Handling edge cases in identifier assignment

### 8.1. Cross-source identifier collisions

HRIS-A and HRIS-B both send **004281** for two different employees. If IAM looks up solely by the `employeeNumber` string, it could merge two people into one identity and expose permissions. Always include **source/namespace** per identification rules, reconcile data, and block merges lacking evidence.

### 8.2. Employee number changes due to data correction or system migration

When HR changes an ID from **004281** to **004982**, the system must determine whether this is **the same verified person/relationship**, a new HR record, or a data-entry correction. The workflow must preserve old and new alias/binding history, update technical links that depend on the old ID, and re-verify application accounts. If a system uses employee number as a username, the change must be planned and coordinated to prevent login disruption.

### 8.3. Late-arriving or replayed events

Suppose HR emits version 18 with a valid ID update, and later a queue replays version 17. If the system overwrites in arrival order, mappings can revert and misgrant permissions. When sources supply **event IDs, source versions, and effective times**, IAM must enforce idempotency/ordering rules, maintain history, and verify current source state.

### 8.4. Two records that look like the same person

Shared names, emails, or birth dates may result from HR typos, recycled contact details, or two distinct individuals. Never auto-merge identities based on superficial similarity. Verify via authoritative sources and accountable workflows, especially when either profile holds privileged access or sensitive data.

### 8.5. New hires without an employee number yet

Some HRIS platforms issue employee numbers after initial profile creation. Organizations can use an IAM-generated **provisional identity ID** in a pending state, tied to a valid HR requisition, and attach the employee identifier once HR issues it. Access granted during the pending phase must be strictly constrained by policy; never use dummy placeholders like **000000** for multiple employees, as this creates collisions.

### 8.6. Contractors and non-human accounts

Not every IAM principal has an employee number. Contractors may have a **contractor ID** or **partner identity ID** and a sponsor; workloads/service accounts require their own **workload ID**, owner, purpose, and credential lifecycle. If a service account owner leaves, IAM must transfer ownership and review service permissions rather than deleting the account based on the former owner's employee identifier.

## 9. Accountability, auditing, and protecting employee identifiers

An employee-number binding decision should carry sufficient evidence to answer: **who or which source supplied the ID, who verified it, which identity it bound to, when it took effect, which accounts were created, and which permissions were granted or revoked?**

| Evidence | Purpose |
| --- | --- |
| Source system, namespace, event ID, HR record ref | Establishes basis and scope of the issued identifier. |
| Before/after employee identifier, identity ID, effective time | Traces ID changes without confusing principals. |
| Proofing/correlation outcome and exception approver | Explains why an ID was linked to an existing identity. |
| IdP/app account IDs, connector task ID, SCIM/API outcomes | Proves which accounts were created, updated, or disabled. |
| Policy/version, relevant role/ABAC attributes, approvals | Explains which permissions were authorized and why. |
| Reconciliation/verification and remediation tickets | Proves actual target state matches the decision. |

### 9.1. Example confirmed binding event record

~~~json
{
  "eventId": "identity-enrollment-612",
  "eventType": "EMPLOYEE_IDENTIFIER_BOUND",
  "source": {
    "system": "HRIS-A",
    "namespace": "legal-entity-VN01",
    "employeeIdentifier": "004281",
    "recordRef": "hr-contract-1901",
    "sourceVersion": 18
  },
  "target": {
    "identityId": "iam-person-739",
    "bindingStatus": "VERIFIED"
  },
  "decision": {
    "method": "AUTHORITATIVE_SOURCE_MATCH",
    "policyRef": "identity-link-policy-v3",
    "decidedAt": "2026-07-23T09:10:00+07:00"
  },
  "nextStep": "PROVISION_ACCOUNTS_AFTER_EFFECTIVE_DATE",
  "correlationId": "joiner-workflow-739"
}
~~~

This is an internal example; it does not replace any product's standard event schema. When errors occur, record separate events for **review required**, **correction**, **relink**, or **reconciliation failure** so prior decisions are never overwritten.

### 9.2. Protecting data and linkage trails

- **Data minimization:** pass employee identifiers only to systems that genuinely need them; many applications only require an IAM ID or linked account mapping.
- **Access control:** restrict who can read/edit identifiers or manually link identities; sensitive operations require approvals or appropriate segregation of duties.
- **Audit integrity:** log mapping edits and owner changes; protect logs from unauthorized modification or deletion.
- **Anti-enumeration:** APIs querying by employee number require authentication, authorization, rate limiting, and non-disclosing error messages.
- **Do not log authentication secrets:** although an employee number should not be treated as a secret, never log tokens, passwords, or detailed proofing documents alongside it.
- **Purposeful retention:** preserve history long enough for reconciliation, audits, or applicable obligations, and archive/delete per valid policy.

In particular, never expose an endpoint allowing account ID changes solely by supplying an employee number. Attackers could obtain an ID and attempt to bind their own account to someone else's HR profile to gain privileges.

## 10. End-to-end example: Joiner, email change, Mover, and Leaver

**Context:** HRIS-A assigns ID **004281** to Hà in the operations team at the HCM office. IAM creates internal identity **iam-person-739**; the IdP issues account **idp-71a**.

| Milestone | Event | What the system must ensure |
| --- | --- | --- |
| **Joiner** | HR confirms the hire and ID 004281 with a start date. | Verify source and bind to the right identity; create accounts on schedule with approved permissions. |
| **Email change** | Hà's corporate email changes. | Do not create a new identity; update username/address on supported targets while keeping audit links to identity/account IDs. |
| **Mover** | Hà moves from operations to internal audit. | Same employee number under this HR policy; remove operations permissions and grant new ones after SoD and least-privilege checks. |
| **Leaver** | HR confirms Hà's contract ends. | Locate all accounts via bindings, disable/revoke required permissions/credentials, and verify targets. |
| **Rehire** | Hà returns under a new or old HR ID per policy. | Verify person linkage, create a new active relationship, and recompute permissions; avoid auto-restoring old permissions. |

Suppose after a Mover event, an old application account still holds an admin role due to a connector error. The employee identifier helps IAM locate the right account to inspect, but **does not revoke permissions on its own**. IAM must evaluate desired state, execute deprovisioning, and verify actual state; failures require tickets and owners. If after a Leaver event the IdP account is disabled while an application retains a local account or independent session, **residual access** may still remain to address.

An end-to-end data view:

~~~text
HRIS-A / legal-entity-VN01 / employeeIdentifier "004281"
           |
           v
IAM identity "iam-person-739"
           |
           +--- IdP account "idp-71a" ------> SSO / MFA
           |
           +--- CRM account "crm-8821" -----> Entitlements & sessions
           |
           +--- Git account "git-5023" -----> Repositories & access tokens
           |
           +--- Audit events --------------> Decisions / execution / verification
~~~

For each target, account IDs and entitlements must be reconciled per system. One cannot simply search for an employee number string across every application and treat that as conclusive identity proof.

## 11. Common implementation mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Treating email or username as an immutable employee identifier. | Email changes create duplicate identities or break mappings. | Separate HR employee number, IAM identity ID, and account ID. |
| Storing employee number without source/namespace. | ID collisions across HRIS/legal entities are mis-merged. | Use a properly scoped key confirmed by HR. |
| Casting string employee numbers to integers. | Drops leading zeros, breaking lookups and correlation. | Preserve string type per the data contract. |
| IAM inventing HR IDs without authority. | HR data sources become fragmented and inconsistent. | HRIS issues HR IDs; IAM issues internal IDs or distinct provisional IDs. |
| Auto-merging by identical name/email. | Mixes permissions and history of two people. | Enforce proofing, evidence checks, and conflict review workflows. |
| Using employee number as an authentication factor. | Easy to guess or expose, increasing account takeover risk. | Keep AuthN/MFA independent of staff numbers. |
| Equating SCIM `id`/`externalId` with `employeeNumber`. | Semantic mismatch; ID changes break account correlation. | Map according to actual schema and connector contract. |
| Granting all baseline roles merely because an ID exists. | Pre-start-date access or provisioning invalid records. | Check status, effective time, role/policy, and approvals. |
| Mover adds new roles without removing old ones. | Privilege creep and SoD violations. | Compute new desired state and reconcile old vs. new entitlements. |
| Leaver deletes all mappings immediately. | Loses audit evidence and hinders orphaned account detection. | Block access, keep history per retention, and reconcile targets. |
| Two workers processing the same event create two identities. | Duplicate identities/accounts, fragmented permissions. | Idempotency, key constraints, and atomic writes. |
| Using an owner's employee ID for a service account. | Workload lifecycle wrongly depends on an individual. | Manage workload identity and ownership separately. |

## 12. Design checklist and practice scenarios

Before deploying **employee identifier assignment** to production, you should be able to answer:

1. **Source:** Which system has authority to issue employee numbers? Are there multiple sources or legal entities?
2. **Semantics:** Does the ID represent a person, an employment record, or another business relationship? Can it be reused?
3. **Format:** Are uniqueness scope, leading zeros, length, case sensitivity, and canonicalization rules defined?
4. **Proofing:** Is there valid identity/profile evidence? Who resolves conflicting records or duplicate people?
5. **Binding:** Are IAM identity ID, employee number, source, account IDs, and effective history cleanly separated?
6. **Concurrency:** Could duplicate, late-arriving, or concurrent events create multiple identities for one person?
7. **Provisioning:** Do target applications and SCIM connectors genuinely support the planned attributes/mappings?
8. **JML:** Are Joiners activated on time? Do Movers remove old permissions? Do Leavers find all accounts to revoke and reconcile?
9. **Governance:** Are source logs, linking decisions, approvals, execution outcomes, and error owners tracked?
10. **Security:** Is the employee identifier prevented from being used as an auth secret or overly exposed in logs/APIs?

### Scenario A — Two HRIS systems with the same ID

HRIS-A and HRIS-B both emit employee number **004281**, belonging to two different people. What problem arises from matching by number alone? Propose an identifying key, verification checks, and how to prevent misprovisioning when both events arrive closely together.

### Scenario B — Rehire with a new ID

An employee previously held employee number **004281** and returns three years later with ID **009731**. Their email has also changed. Explain why automatic person linking by name alone is prohibited, and what evidence/relationships must be preserved if both employment records are linked to one identity.

### Scenario C — SCIM provider does not support Enterprise User

A target application supports only the core User schema and issues its own **User.id**. IAM needs to provision an account for an employee with employee number **004281**. Determine where the mapping should be stored, which fields may be used per contract, and why the employee number must not be forced into a semantically wrong field.

### Scenario D — Permission revocation after Mover

HR changes Hà's role from operations to audit. The employee number stays unchanged and the IdP account remains active, yet the Git application retains the old admin privilege. Distinguish the responsibilities of **identity binding**, **policy evaluation**, **deprovisioning**, and **reconciliation**; identify the evidence required before concluding the privilege was revoked.

**Key takeaway:** An employee identifier is a **source-scoped and domain-scoped HR key**, assigned or confirmed via authoritative HR processes. IAM must **link the right person and employment relationship**, keep **identity ID, employee number, and account ID** as distinct concepts, safely handle collisions/changes/rehires, and use lifecycle states and JML policies to **grant, review, and verifiably revoke permissions**. Simply "having an employee number" is the starting point of accountable identity management, not self-sufficient proof for login or access.
