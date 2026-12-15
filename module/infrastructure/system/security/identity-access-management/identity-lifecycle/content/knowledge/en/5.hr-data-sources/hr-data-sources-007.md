# Location: the location attribute in HR data sources for the IAM lifecycle

In **Identity and Access Management (IAM)**, **Location** is information about the workplace or operational scope recorded by the organization for a worker. For example, an HRIS (Human Resources Information System) profile may specify that an employee belongs to the **Ho Chi Minh City** office, works at a specific facility, is in **Vietnam**, or is managed under a **remote/hybrid** arrangement. IAM uses this data alongside personnel status, role, department, and policy to determine **account creation, access granting, access modification, and access revocation**.

Location is an attribute easily misunderstood. **A worker's HR-recorded work location** is not necessarily **the physical location of the device at login time**, **residential address**, **where data resides**, or **the employing legal entity**. Distinguishing these concepts is a prerequisite for implementing a secure, auditable **Joiner–Mover–Leaver (JML)** identity lifecycle.

This lesson belongs to the **HR Data Sources** chapter, focusing on collecting, defining, normalizing, synchronizing, and applying the Location attribute in IAM. Examples illustrate coordination across **HRIS → IAM/IGA → IdP/Directory → SSO/SCIM → target applications**, together with **RBAC/ABAC** authorization models and mechanisms to reduce **residual access**.

## 1. What questions does Location answer?

Depending on organizational policy, Location may be used to answer:

- Which **office/workplace** does an employee belong to for receiving equipment, services, contact lists, or internal access groups?
- Which **location-specific resources** is that person allowed to use, such as building management systems or on-site printers?
- Does an **office transfer / country transfer** event require changing entitlements or triggering additional approvals?
- Who is the **site operations unit / owner** responsible for verifying access, assets, or accounts at that location?
- At which Location is HR data recorded; from **which date is the info effective**, and is it trustworthy enough to feed policies?

Location is typically **one policy input**, not a conclusion that someone at location X must receive all permissions of X. Final access also depends on job title, unit, contract type, working status, project scope, actual need, and sensitivity-appropriate approvals.

### 1.1. Six distinct meanings of "location"

| Term | Meaning | Should it replace work location in IAM? |
| --- | --- | --- |
| **Work location / Assigned location** | Workplace officially assigned to the worker by HR or an authoritative source. | **Possibly**, when defined and maintained under proper processes. |
| **Office / Site / Facility** | Specific physical facility, e.g., a building or branch; has its own site code. | Suitable for facility-scoped access, but does not replace other HR info. |
| **Work country / Region** | Country or region of work per business records. | Useful for appropriate service/policy partitioning; not inherently current location. |
| **Remote / Hybrid work arrangement** | Remote, hybrid, or on-site working arrangement. | A **different attribute**; should be modeled separately if policy needs it. |
| **Residential / Mailing address** | Place of residence or contact/mailing address. | **No**; this is personal data with a separate processing purpose. |
| **Current / Session location** | Location inferred at access time, e.g., IP, device signals, or network; carries bounded reliability and error. | **No**; belongs to authentication/risk context, not official HR attributes. |

For example, an employee is assigned **site HCM-01**, has a **hybrid** arrangement, is traveling on business in **Hanoi**, and resides in another province. All four values can simultaneously be true. Taking IP location or personal address to overwrite the site in HRIS could cause IAM to accidentally revoke legitimate office access or grant wrong access.

**Further distinction:** an employee's Location does not independently determine **data residency** (where data is stored or processed), **legal entity** (employing company), or **payroll location**. These determinations may relate to each other but require separate authoritative sources and rules. Never infer legal meanings from a site name or country code without an explicit business policy.

## 2. How to model Location in personnel records

### 2.1. Use stable identifier codes rather than display names

A typical design separates a stable **location code** from descriptive metadata:

| Illustrative attribute | Example value | Role |
| --- | --- | --- |
| `identityId` | `person-2048` | Internal identity key used by IAM for linking; never use Location to identify a human. |
| `workLocationCode` | `VN-HCM-01` | HR-assigned location code; foreign key referencing the location catalog. |
| `workLocationName` | `Ho Chi Minh City Office 01` | Display name; may change if the office is renamed. |
| `workCountryCode` | `VN` | Country code per organization convention, e.g., ISO 3166-1 alpha-2. |
| `workRegionCode` | `VN-SOUTH` | **Internal** region code if the organization partitions operations. |
| `workArrangement` | `HYBRID` | Working arrangement, distinct from the office site assigned to the worker. |
| `locationEffectiveAt` | `2026-04-01T00:00:00+07:00` | Timestamp when the location change takes effect. |
| `locationSource` | `HRIS` | Authoritative source for this attribute. |

The fields above are an **illustrative internal model**, not a mandatory standard schema of HRIS, SCIM, or an IdP. Field names vary by system; meanings, value sets, owners, and change rules must be defined in a **data dictionary**.

**Note on codes:** codes like `VN-HCM-01` are organization-defined examples, not a global location code standard. If a facility changes names, keep the code stable when possible. Closing a facility and reusing its code for another place can mislink historical data or legacy policies; establish code lifecycle and migration mapping rules.

### 2.2. Location catalog (location master data)

The HR source may store the code in the employee profile while the location catalog supplies detailed semantics:

~~~json
{
  "locationCode": "VN-HCM-01",
  "displayName": "Ho Chi Minh City Office 01",
  "countryCode": "VN",
  "regionCode": "VN-SOUTH",
  "siteType": "OFFICE",
  "active": true,
  "validFrom": "2024-01-01",
  "validTo": null,
  "siteOwner": "workplace-operations"
}
~~~

This is illustrative data, **not an API contract**. A location code remaining `active` does not prove an employee works there; IAM must check the assigned HR record and effective time. Conversely, a deactivated location code may still appear in audit history.

To make it usable for IAM, agree on:

1. **Who owns the catalog?** HR, Workplace/Facilities, or a data governance team? Who may create, edit, or close sites?
2. **Is code uniqueness global?** Across the entire group or per legal entity/country?
3. **How many Locations can one person have?** Are there primary sites, secondary sites, temporary travel sites, or assignments with different effective dates?
4. **What is the policy for code changes** when offices merge, rename, or reorganize?
5. **How are empty values and exceptions represented?** `UNKNOWN`, `UNASSIGNED`, or `REMOTE` should only be used when meanings are agreed upon; never assume `REMOTE` is a physical location code.

### 2.3. Selecting authoritative sources per attribute

Not every field called "location" should come from the same system:

| Data | Common authoritative source | Used for |
| --- | --- | --- |
| Official work location, effective date | HRIS or organization-recognized contract management source. | Lifecycle, eligibility for site-based entitlements. |
| Facility details, active status, region code | Governed site/Facilities catalog. | Validating codes and looking up site metadata. |
| Approved temporary travel location | Organization-designated assignment/travel system. | Temporary access with expiration and sponsor. |
| IP, active network, device trust | IdP, corporate network, or context evaluation system. | Login risk / ABAC evaluation at access time. |
| Data scope permitted by an application | Application/data owner, business policy. | Authorization conditions on application resources. |

An HRIS may be the **source of truth for work location**, yet that does not mean it defines all application access conditions. Incorrectly entered locations still require source correction workflows, history controls, and replay of related events.

## 3. How does Location flow through the IAM system?

~~~mermaid
flowchart LR
    HR["HRIS: identity + workLocationCode + effectiveAt"] --> EV["IAM ingestion: authenticate source, normalize, validate"]
    CAT["Location master: code, status, metadata"] --> EV
    EV --> POL["IGA/IAM: evaluate JML, RBAC/ABAC, approval"]
    POL --> IDP["Directory / IdP: attributes, groups"]
    POL --> CON["Provisioning: SCIM / API / manual"]
    IDP --> SSO["SSO / applications"]
    CON --> APP["Target app: account / entitlement"]
    APP --> REC["Reconciliation & audit"]
    REC --> POL
~~~

**Illustrative flow:**

1. **HRIS emits an event or IAM reads data:** identity `person-2048` changes `workLocationCode` from `VN-HCM-01` to `VN-HAN-02`, with `effectiveAt`.
2. **Ingestion validates and normalizes:** does the Location code exist, is it valid at the effective time, is the event duplicated or late? Does the mapping preserve the right identity?
3. **Policy engine computes new desired access:** are old location-based access groups still needed? Does the new Location grant automatic access or require approval?
4. **Provisioning updates each target:** directory, IdP groups, facility operations apps, data warehouses, or specialized systems if relevant policies apply.
5. **Reconciliation confirms actual state:** old site permissions are removed, new ones accurately granted, and connection errors assigned for remediation.

**SSO does not replace provisioning.** The IdP can hold Location attributes to pass to applications or evaluate policies, yet a user logging in via SSO does not prove an entitlement was added/removed in the application. Similarly, **SCIM helps manage accounts and groups**, but does not decide which roles belong to which Location.

### 3.1. Passing Location via SCIM: avoid assuming field names

In **SCIM 2.0**, the standard User object has `addresses` (which can represent a work address with `type = "work"`), yet **has no mandatory core attribute named `workLocationCode`**. The Enterprise User extension has fields such as `department`, `division`, `costCenter`, `employeeNumber`, `manager`, etc.; **do not arbitrarily repurpose one of those fields as a Location code**.

If an application supports custom extensions, the organization can define a Location attribute in an **agreed schema extension**. If the application accepts only groups, `workLocationCode` can be mapped to appropriate memberships. Every implementation must verify the schema actually supported by the target application.

Example of a **logical mapping**, not a standard SCIM payload:

~~~yaml
source:
  system: HRIS
  field: workLocationCode
  value: VN-HCM-01
targetA:
  system: CorporateIdP
  attribute: custom.workLocationCode
  value: VN-HCM-01
targetB:
  system: FacilityAccess
  entitlement: access-site-hcm-01
  condition: employee-active-and-site-approved
~~~

A text office address in `addresses` can be convenient for a directory, but is not ideal as an authorization key: formatting variations, multiple languages, or building moves easily cause drift. Use **normalized codes and explicit mappings** for decisions requiring consistency.

### 3.2. IdP groups and SSO claims have different meanings

- **Location groups in directory/IdP** can be used for app assignment, group-based access, or input data for apps.
- **Location claims in SAML/OIDC** can pass user info at sign-in if agreed between IdP and application. A custom `locationCode` is not a claim universally understood by every protocol and application.
- **Application authorization** still needs to verify the claim came from a trusted issuer, is valid, and fits the resource/action. Long-lived tokens or sessions may carry stale attributes after a Mover event.
- **SCIM/API deprovisioning** modifies accounts/groups/permissions at the application and may need to be paired with session termination or token revocation depending on app capabilities.

A common mistake is treating a `locationCode` claim from an old SSO session as an immutable source of truth. For Location changes affecting sensitive access, systems need controlled update mechanisms (e.g., appropriately short sessions, permission re-evaluation, state sync, or session revocation when needed).

## 4. Location in the Joiner–Mover–Leaver model

### 4.1. Joiner: assign the right site from the start

A new employee is onboarded at office **HCM-01**. After verifying identity and employment relationship, HRIS sends the site code and start date. IAM can use Location to **suggest needed permissions** such as local printer groups, room-booking apps, or office announcement channels.

However, Location alone is insufficient for sensitive access. Working at HCM-01 does not automatically require system admin rights for HCM-01; such access must still rely on **role, duties, and approval**.

The joiner workflow should confirm:

1. Identity and `workLocationCode` link to the right employee.
2. Site is valid; code is not confused with display labels.
3. Policy defines clearly which entitlements are **auto-granted** and which require approval.
4. Accounts and permissions provision successfully in target systems; results are reconciled.
5. If HR has not determined Location yet, sensitive site-based permissions remain ungranted until reliable data arrives.

### 4.2. Mover: changing Location must account for old permissions

An employee transfers from **VN-HCM-01** to **VN-HAN-02**. This event may not change department or job title, yet still impacts site-based permissions:

| State | Illustrative IAM consequence |
| --- | --- |
| **Before transfer** | Holds `facility:hcm-01:employee` and HCM announcement group. |
| **Effective transfer date** | Recompute desired access from new Location, current role, and valid exceptions. |
| **Permissions to remove** | Remove `facility:hcm-01:employee` when no longer needed or lacking retention approval. |
| **Permissions to grant** | Grant `facility:han-02:employee` once conditions/approvals are met if required. |
| **After sync** | Verify groups/entitlements in target systems match new policy. |

**Granting new access without revoking old site access** creates **access accumulation** and **residual access**. A valid handover window between two sites may exist, but must have explicit duration, approval authority, and revocation schedule; never keep old permissions indefinitely by default.

**Timing note:** a change event entered on 25/03 but effective on 01/04 should not grant all new-site access immediately on 25/03. The system must know when to apply changes, whether to pre-provision accounts, and when to revoke old access.

### 4.3. Leaver: HR status matters more than Location

When an employee leaves the organization, Location-based permissions must also fall inside offboarding scope. Still, **changing or clearing Location in HRIS is not a reliable sole signal to conclude Leaver**. Termination decisions must rely on HR events/statuses confirmed by an authoritative source.

The Leaver workflow must verify:

- IdP/Directory accounts are disabled per effective time and policy.
- Site-based permissions, local groups, and entitlements at target apps are revoked.
- Separate login paths, sessions, API keys, or usable tokens are handled as needed.
- Audit records remain linked to the prior Location for investigations, even if the account is disabled or deleted per retention.
- Deprovisioning errors are alerted with an owner; never log "completed" while actual access persists.

### 4.4. Temporary Location changes, multi-site work, and rehires

Not every event is a permanent site transfer:

- **Business travel:** temporary access to another location may be granted via an approved request with start/end dates, without overwriting primary Location in HRIS.
- **Hybrid/remote:** may require a primary site for HR administration while rarely present physically; physical badge access may be governed by separate policies.
- **Covering multiple sites:** requires an assignment list or supplementary entitlement model; a single-valued Location field cannot express full scope if operations legitimately permit multiple sites.
- **Rehire:** must re-link identity under verification workflows and compute fresh desired access; never automatically restore all entitlements from the prior Location.

These cases require clear definitions of **primary location**, **secondary assignment**, and **temporary access**, rather than turning one text field into comma-separated concatenated values.

## 5. How does Location participate in RBAC/ABAC?

### 5.1. RBAC: Location as an extra criterion for role assignment

In **Role-Based Access Control**, permissions attach to roles; Location can help choose an appropriate role or group. For example, a **support staff member at site HCM-01** is assigned `support-hcm-operator`, while someone in the same role at HAN-02 gets `support-han-operator`.

Distinguish:

- **Business role:** `support-operator` — expresses duties.
- **Scope/site constraint:** `VN-HCM-01` — restricts where or which resources can be acted upon.
- **Technical entitlement:** `ticketing:queue-hcm:read` — specific application permission.

Creating a distinct role for every combination of `department × job × location × project` causes role explosion and maintenance difficulty. Depending on platform capabilities, use business roles combined with scope groups or ABAC policies instead of proliferating hundreds of roles.

### 5.2. ABAC: combining Location with other attributes

In **Attribute-Based Access Control**, policies evaluate subject, resource, action, and context attributes. Illustrative example:

~~~text
ALLOW read site-document
WHEN
    subject.employmentStatus == "ACTIVE"
    AND subject.jobRole == "SITE_SUPPORT"
    AND subject.workLocationCode == resource.siteCode
    AND resource.classification != "RESTRICTED"

ELSE DENY
~~~

This is **pseudocode**, not the syntax of a specific policy engine. Real policies must also handle empty/untrusted attributes, exceptions, evaluation order, and other protective conditions.

In the example:

1. `subject.workLocationCode` comes from HRIS or an IAM-normalized source.
2. `resource.siteCode` is a resource attribute managed by the application owner.
3. `employmentStatus` and `jobRole` restrict who may access.
4. `classification` may require a separate policy for restricted documents.

Do not use the same ambiguous `location` string to compare **HR site** with **login session geo-IP**. If enforcing policies based on network or login country, name them separately such as `session.networkZone` or `session.estimatedCountry` and evaluate signal trustworthiness.

### 5.3. Principles when Location is missing or invalid

- **Missing Location:** never assume the worker belongs to the most-privileged site or system default site. For sensitive site permissions, avoid auto-granting until missing data is resolved.
- **Invalid Location:** route the event into inspection/mapping workflows, tracked via tickets or error queues; never silently coerce it into a code with a different meaning.
- **Late Location update:** assess impact on old/new permissions and effective time; never trust processing events in arrival order as sufficient.
- **Conflicting two sources:** apply organization-defined precedence, store justification, and fix at source. Never let target systems arbitrarily overwrite the authoritative HR source.
- **Approved exception access:** record explicit scope, reason, approver, and expiration date; changing Location may force re-evaluating the exception.

**Principle:** an invalid Location attribute need not strip all basic user permissions; consequences must match each permission's risk level. Yet for access requiring a verified Location, never expand privileges merely because data is empty.

## 6. Data accuracy and change synchronization

### 6.1. Data quality of the Location attribute

| Check | Question | Appropriate action |
| --- | --- | --- |
| **Completeness** | Do workers subject to site requirements have `workLocationCode` populated? | Request completion or handle exceptions explicitly. |
| **Validity** | Is the code in the catalog and valid at the effective time? | Block wrong mapping; notify data owner. |
| **Uniqueness/Scope** | Does the same code mean the same thing across all legal entities or tenants? | Define explicit namespaces or composite keys. |
| **Consistency** | Do country/region match the site code and HR-recorded relationship? | Reconcile against master data and business rules. |
| **Timeliness** | Does IAM learn of changes before enforcement time? Is there unhandled lag? | Measure latency, handle late-arriving events. |
| **History** | Are old/new values, reason, and change times known? | Record event audits, versions, or effective history. |
| **Correlation** | Does the event map to the right identity and right account per system? | Use stable identifiers and account linking. |

Distinguish **missing data** from **not applicable**: a remote contractor may lack a physical site; if `workLocationCode` is mandatory for employees yet not applicable to contractors, data should reflect that policy difference instead of assigning an arbitrary office code.

### 6.2. Time-aware event handling and preventing backward overwrites

For example, HRIS emits:

~~~json
{
  "eventId": "hr-location-1007",
  "identityId": "person-2048",
  "eventType": "WORK_LOCATION_CHANGED",
  "oldWorkLocationCode": "VN-HCM-01",
  "newWorkLocationCode": "VN-HAN-02",
  "effectiveAt": "2026-04-01T00:00:00+07:00",
  "recordedAt": "2026-03-28T09:30:00+07:00",
  "source": "HRIS",
  "sourceVersion": 18
}
~~~

This is an **illustrative internal event**, not a standard HRIS or SCIM format. `recordedAt` shows when the source recorded it; `effectiveAt` is when the new Location takes effect; `sourceVersion` identifies change ordering when the source supports versioning. Design for:

1. **Idempotency:** receiving `eventId` again does not create duplicate groups/accounts or execute erroneous provisioning.
2. **Ordering:** a late-arriving old event must not overwrite a newer effective state. Compare version or effective time per authoritative rules, not merely message receipt order.
3. **Scheduling:** apply changes on the right date; pre-provisioned rights and effective rights must remain separate.
4. **Retry:** SCIM/API errors require bounded retries and alerting, avoiding unsafe repeated operations.
5. **Readback:** after updates, fetch target state or use trusted reconciliation to confirm it actually changed.

If HR makes a **retroactive correction**, workflows must re-evaluate current permissions and record change history; never erase trails of previously executed decisions.

### 6.3. Desired state and actual state

Suppose policy requires an employee moving to HAN-02 to have badge/physical access only to HAN-02. IAM computes:

| | Access to HCM-01 | Access to HAN-02 |
| --- | --- | --- |
| **Desired state after effective date** | No | Yes |
| **Actual state after failed sync** | Yes | Yes |
| **Assessment** | HCM-01 access is **residual access** requiring remediation. | HAN-02 access was provisioned successfully. |

Updating Location in HRIS or IdP is **not enough** to claim physical access was revoked in the door-access system. IAM must track per-target status, alert the right owner on errors, and verify after remediation.

## 7. Accountability, auditing, and protecting Location data

Location is HR data; in some contexts, combining it with work schedules or fine-grained location data can reveal an individual's movements. Systems should collect and transmit **only the level of detail necessary** for access management.

### 7.1. Evidence that should be stored

A Location change impacting access rights should capture:

- **Identity ID**, old/new Location codes, source system, source recorded time, and effective time.
- **Event ID / correlation ID**, authorized actor or source system, policy/version used for evaluation.
- **Entitlements to grant, keep, and revoke**, exception reasons, and approver when needed.
- **Provisioning tasks**, target systems, processing results, retries, errors, and remediation owner.
- **Reconciliation results:** actual permissions after the change, verification time, and ticket closure status.

Audit trails must distinguish who **proposed the HR data change**, who **approved business access**, which actor **executed the technical change**, and who is **accountable for resolving drift**. A service account running a connector is the executor, not the person who decided the authorization policy.

### 7.2. Securing Location data

1. **Least data:** transmit Location only at the site/region granularity needed; avoid passing residential addresses, GPS coordinates, or detailed travel itineraries unnecessarily.
2. **Access control:** only authorized systems and roles may read/edit HR attributes; log changes with accountability.
3. **Audit integrity:** restrict log edits/deletions, standardize timestamps, and retain history per applicable retention rules.
4. **Purpose separation:** login risk signals like IP/geo-IP belong to security context, never turning automatically into official HR profile locations.
5. **Retention/Deletion:** retain or delete data per organizational policy and applicable law, balancing audit needs with personal data protection.
6. **Keep secrets out of logs:** tokens, credentials, or unnecessary sensitive data must be stripped or masked.

### 7.3. Service accounts do not inherit Location from human owners

**Service accounts** and **workload identities** have lifecycles independent of employees. When a service's owner transfers from HCM to HAN, do not automatically modify the workload's `workLocationCode` or revoke service permissions as if it were a personal account. Instead, evaluate based on:

- **Execution location or environment of the workload**, if application policy genuinely requires it.
- **New owner** accountable for managing and approving permissions.
- **Accessed resources**, existing credentials, and least-privilege requirements.
- **Handover plan**, rotating secrets when needed, modifying entitlements, or deprovisioning when the service retires.

A human owner's Location, **workload deployment region**, and **data residency location** are three distinct attributes. Modeling them separately avoids technical permission changes unrelated to operations.

## 8. Practical scenario: transferring from Ho Chi Minh City to Hanoi

**Context:** Lan currently works at `VN-HCM-01` with access to the HCM office access-control system. HR confirms Lan transfers to `VN-HAN-02` effective **01/06**. Lan retains the business role `support-specialist` and has no approval to keep using the HCM facility past the transfer date.

**Step 1 — Data source:** HRIS updates `workLocationCode`, preserves Lan's `identityId`, and emits an event with the effective date. The site catalog confirms both codes exist and are within scope.

**Step 2 — Policy evaluation:** IAM retains permissions tied to the general support role. For site-based access, IAM computes:

~~~text
KEEP:   support:ticket-read
REMOVE: facility:VN-HCM-01:employee
GRANT:  facility:VN-HAN-02:employee
REVIEW: any time-bound exception for VN-HCM-01
~~~

**Step 3 — Synchronization:** IAM updates groups/entitlements in the access-control system, updates Location in the IdP if needed, and records per-target results. If an application supports only manual configuration, tasks are assigned to the owner and confirmed.

**Step 4 — Reconciliation:** HAN access control granted access while HCM retained old access because one connector errored. IAM raises an alert, requires remediation, and re-checks actual permissions. Before closing the Mover event, confirm the HCM entitlement is gone or covered by a valid, time-bound exception.

**Step 5 — Auditing:** When asked "Why does Lan have HAN access?", the organization points to the HR location assignment, site-based access policy, event ID, and provisioning result. When asked "Was HCM access revoked?", it must present actual verification results and completion timestamps, not just the HRIS notice.

**Variant:** if Lan travels to HCM for three days in July, temporary access should be granted via an approved request with an expiration time, without necessarily changing **primary work location**. If Lan leaves the company while traveling, the Leaver workflow must still revoke all active access per policy.

## 9. Common Location implementation mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Using text addresses or display names as authorization keys. | Capitalization, renames, or translations break mappings. | Use standard Location codes and a reference catalog. |
| Treating login geo-IP as HR Location. | Business travel/VPN gets interpreted as an office transfer. | Separate **HR work location** from **session location**. |
| Assigning access by Location without checking employment status and role. | Over-privileges all personnel at a site. | Combine RBAC/ABAC, least privilege, and approvals. |
| Only adding new permissions upon site transfer. | Old-site access lingers, especially in local systems. | Compute desired-state diffs and revoke old permissions. |
| Overwriting Location with late-arriving old events. | Permissions flip back to the prior site. | Check source version/effective date, idempotency, and ordering. |
| Defaulting missing Location to the largest site. | Grants access without basis. | Distinguish missing/unknown/not applicable; handle exceptions safely. |
| Treating SCIM `addresses` as standard site code. | App receives data without understanding it or maps entitlements wrongly. | Agree on schema extensions/mappings per target. |
| Changing Location in IdP and assuming all access updated. | Local groups/entitlements and old tokens/sessions may persist. | Deprovision, reconcile targets, and handle sessions when needed. |
| Lacking old/new Location history and effective timestamps. | Cannot explain when permissions were granted or revoked. | Audit events, identity correlation, and effective data. |
| Tying a service account's Location to its owner's location. | Inappropriate workload access changes when owner transfers sites. | Model workload identity and owner independently. |

## 10. Design checklist and self-check exercises

When building or reviewing an **HRIS → IAM** integration for the Location attribute, verify:

1. **Semantics:** does Location represent primary site, secondary site, business region, or work arrangement? Are definitions and examples consistent?
2. **Authoritative source:** who owns the field, which codes are valid, who approves data edits, and when do changes take effect?
3. **Mapping:** is the location code stable, unique within scope, and forwarded to the right IdP/SCIM/API targets?
4. **JML:** how are joiners missing a site handled? Does Mover **remove old / grant new**? Does Leaver strip site-based permissions?
5. **Authorization:** which permissions genuinely depend on Location? Are roles, status, privileges, and SoD checked?
6. **Event safety:** how are late, duplicate, backdated edits, site openings/closings, and temporary assignments handled?
7. **Reconciliation:** is site-based access verified at every target app? Who receives alerts on failure?
8. **Auditing and privacy:** is there sufficient accountability evidence while protecting Location data strictly for necessary purposes?

### Case exercises

**Scenario A — Remote employee:** An employee works remotely in Da Nang while managed by HR under site `VN-HCM-01`. A system detects an IP in Da Nang and automatically changes `workLocationCode` to `VN-DAN-01`. Explain which data source was misused and how to separate login risk checks from HR profile updates.

**Scenario B — Delayed Mover event:** HRIS emits a change from HCM-01 to HAN-02 at version 18; later, a queue redelivers version 17. Describe how to use version/effective date to prevent backward overwrites and how to verify old permissions were revoked.

**Scenario C — Secondary site:** An engineer needs access to two server rooms for two weeks for maintenance, while `workLocationCode` holds only the primary site. Design a temporary entitlement with owner, approval, scope, and expiry without corrupting primary Location semantics.

**Scenario D — Residual access:** After an employee transfers sites, the IdP updates the attribute successfully, yet permission groups in the door-access system have not changed. Point out the difference between **source update**, **provisioning success**, and **verified actual access**, and who is accountable for remediation.

**Key takeaway:** In the IAM lifecycle, **Location is HR data with explicit semantics and ownership**. When properly normalized and synchronized, it helps RBAC/ABAC policies scope access appropriately across Joiner, Mover, and Leaver. When misused or unreconciled, Location creates excessive privileges and residual access. To control risk, always separate **HR-assigned location**, **current login context**, and **resource location**, and verify grant/revocation outcomes at every target system.
