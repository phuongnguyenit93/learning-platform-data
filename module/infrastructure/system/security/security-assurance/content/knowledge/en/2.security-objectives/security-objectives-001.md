# Confidentiality in Security Assurance

## 1. What Objective Is Confidentiality?

**Confidentiality** is the property that ensures information is disclosed only to authorized principals, within the permitted scope and context. A principal may be a user, service, process, device, or partner. "Being able to read data" is not the same as "being authorized to read data": an authenticated employee is still not automatically permitted to view every other employee's record.

Within the **CIA** security triad:

| Objective | Core Question | Example Incident |
| --- | --- | --- |
| **Confidentiality** | Who can learn the content or infer sensitive information? | An employee in branch A views salary records of branch B. |
| **Integrity** | Can data be altered without authorization or corrupted? | An unauthorized user modifies a payroll bank account number. |
| **Availability** | Can authorized users use the system when needed? | The records system goes down, preventing HR from accessing files. |

The three objectives complement one another. Encryption can help keep content confidential, but it does not automatically ensure the integrity of authorization workflows or the availability of a service.

For the **SECURITY_SECURITY_ASSURANCE** module, studying confidentiality comes with a deeper requirement: **you must prove with verification evidence that protective measures actually satisfy the objective**, spanning risk identification, requirement specification, control selection, testing, assessment, and finding remediation. Claiming "the system uses encryption" merely describes a mechanism; it is not enough to conclude that data is kept confidential.

After this lesson, learners will be able to:

1. Identify information, principals, transmission paths, and trust boundaries that require protection.
2. Translate data leakage risks into verifiable security requirements.
3. Combine access control, cryptography, data management, and operations into defense-in-depth mechanisms.
4. Design negative test cases and collect evidence for continuous security assurance activities.
5. Assess residual risk and prioritize remediation when controls fail.

## 2. Understanding the Proper Scope of Confidentiality

### 2.1. What Data Needs to Be Kept Confidential?

Names, passwords, and payment card numbers are not the only sensitive items. The scope to consider includes:

- **Identifying and personal data:** national IDs, contact details, employee records, customer profiles.
- **Business data:** private quotes, product roadmaps, unreleased contracts, transaction data.
- **Technical secrets:** API keys, tokens, passwords, signing keys, encryption keys, sensitive infrastructure configurations.
- **Inferred information and metadata:** the existence of a record, access history, customer lists, or transaction size and timing. Even when primary content is hidden, metadata can still expose what needs to be protected.

**Confidentiality and privacy are related but not identical.** Confidentiality focuses on preventing unauthorized disclosure. Privacy also concerns purpose, lawfulness, and limits on collecting and using personal data. Data may be well protected from outsiders yet still be misused by an internal group that holds access.

### 2.2. Protection Across the Entire Data Lifecycle

| State or Touchpoint | Primary Risk | Key Question to Answer |
| --- | --- | --- |
| **In transit** | Eavesdropping, data interception between services | Are connections—including internal connections—properly authenticated and encrypted? |
| **At rest** | Exposure of disks, backups, exported files, or object storage | Are data and copies encrypted, access-restricted, and covered by key management? |
| **In use** | Over-privileged users/processes, memory exposure, or temporary data leaks | Does the service read and return only the fields actually needed? |
| **Observation and operations** | Logs, traces, application errors, dumps, or support tools exposing data | Do monitoring and support channels control sensitive data? |
| **Sharing, long-term retention, disposal** | Share links persisting too long; data remaining in copies | Are recipients, expiration, retention, and deletion enforced by policy? |

Every path data travels can create a new leakage channel: documents uploaded to object storage, data copied to test environments, CSV files exported for partners, backups, or messages in queues.

### 2.3. Classifying Data to Choose Protection Levels

An organization might define tiers such as **Public → Internal → Confidential → Strictly Restricted**. Tier names may vary; what matters is having clear **rules and data owners**. For example:

| Illustrative Tier | Example | Minimum Protection Rules |
| --- | --- | --- |
| Public | Published product documentation | Ensure unpublished data is not accidentally included. |
| Internal | Internal operating guides | Viewable only by organization members; external sharing controlled. |
| Confidential | Customer contracts, payroll | Restricted by role and data object; encryption, access logging. |
| Strictly Restricted | Production signing keys, highly sensitive identity data | Least privilege, isolation, approved access when needed, monitoring, and key lifecycle control. |

Classification must be tied to **intended use** and **impact of disclosure**. Simply applying labels should not be treated as evidence that protection is effective.

## 3. From Disclosure Risks to Verifiable Requirements

Consider a **multi-tenant HR records SaaS platform** serving multiple customer companies (tenants). Company A's HR department may view records belonging to A according to assigned permissions; company B must not see A's records. Certain fields, such as bank account numbers, are restricted to authorized roles.

### 3.1. Identifying Assets, Principals, and Trust Boundaries

- **Assets:** employee records, salary data, attachments, encryption keys, backups, access history.
- **Principals:** employees, HR staff, managers, administrators, API services, background jobs, support personnel.
- **Entry points:** APIs, web UI, file download endpoints, report queries, events, admin tools.
- **Trust boundaries:** browser ↔ API; API ↔ database; tenant A ↔ tenant B; primary system ↔ storage/monitoring providers.
- **Assumptions to verify:** identity comes from a verified token; tenant is bound to identity; test environments do not use unprotected production data.

```mermaid
flowchart LR
    U["User / Browser"] -->|"TLS, login session"| API["API / Authorization"]
    IDP["Identity Provider"] -->|"Identity verification"| API
    API -->|"Query by tenant + permissions"| DB[("Database")]
    API -->|"Controlled file read"| OBJ[("File Storage")]
    API -->|"Logs with sensitive data scrubbed"| LOG["Monitoring / Audit"]
    DB -->|"Protected copies"| BAK[("Backup")]
```

The diagram maps the main data flows; it is not yet evidence that those paths are secure. Each arrow must be linked to requirements, controls, verification methods, and accountable owners.

### 3.2. Identifying Threat Scenarios

| Risk ID | Scenario | Potential Consequence |
| --- | --- | --- |
| R-01 | A user in tenant A changes the ID in a URL to fetch a tenant B record (*broken object-level authorization* – BOLA). | Cross-customer record exposure. |
| R-02 | The API returns the bank account field even though the UI does not display it. | Sensitive data appears in responses and browser developer tools. |
| R-03 | A backup bucket or file download link widens sharing permissions. | Outsiders gain access to data copies. |
| R-04 | Tokens, passwords, or record contents are written directly to logs/traces. | Users who can read logs but lack record permissions can still view the data. |
| R-05 | A service account with read access across all tenants is compromised or misused. | Widespread data exposure that is hard to contain. |
| R-06 | Encryption is enabled, but keys and data sit within the same overly broad access scope. | An attacker obtains both the data and the ability to decrypt it. |

When prioritizing, evaluate **likelihood, impact, number of affected objects, detectability, and existing controls**. Priorities may shift as architecture or data volume changes.

### 3.3. Writing Security Requirements in Testable Form

Vague requirement: "Employee information must be secure."

Measurable requirement: "The profile read API must authenticate the caller, scope queries to the tenant derived from the verified identity context, and check permissions on each individual record. When unauthorized, the API must not return record contents, including via error messages, logs, or file download paths."

Sample set of requirements:

| ID | Confidentiality Requirement | Minimum Verification Method |
| --- | --- | --- |
| C-01 | Deny access by default; every endpoint reading sensitive data must authenticate and enforce object-level authorization. | Test access without a token, with wrong roles, across tenants, and with tampered IDs. |
| C-02 | Each data field is released on a **need-to-know** basis, without over-fetching fields and hiding them only in the UI. | Compare API payloads, DTOs, and exported files against the permission matrix. |
| C-03 | Sensitive data transmission flows use encryption protocols and configurations approved by the organization. | Inspect end-to-end configuration and live connections, including internal hops. |
| C-04 | Stored data and backups are protected with encryption, least-privilege access, and key management procedures. | Configuration evidence, key policies, and access attempts from unauthorized identities. |
| C-05 | Logs, errors, traces, and monitoring metrics do not disclose secrets or unnecessary sensitive data. | Run test transactions with canary marker data and search across observability systems. |
| C-06 | Service accounts, operators, and third parties hold only necessary permissions, with revocation and periodic reviews. | Review effective permissions, privilege usage logs, and revocation evidence. |
| C-07 | Exports, share links, test environment data, and backups follow access limits, retention windows, and disposal procedures. | Attempt unauthorized access, check expiration, and reconcile against actual storage. |

Threshold values such as URL expiration, review cadence, or log retention periods must be derived from the specific system's risks and policies; no single number fits every data type.

## 4. Control Layers for Preserving Confidentiality

### 4.1. Authentication Does Not Replace Authorization

**Authentication** determines who a principal is. **Authorization** determines what that principal may do with a specific resource. A valid JWT proves the caller passed an appropriate authentication mechanism; it does not automatically grant permission to view every record the API can query.

Authorization controls should combine:

1. **Deny by default:** deny unless explicit permission exists.
2. **Least privilege:** grant only sufficient permissions, separating data-reading accounts, system administration, and key management.
3. **Object- and tenant-level authorization:** check permissions on each object and owning organization, not merely on endpoint names.
4. **Field-level authorization:** restrict sensitive fields individually; report exports and search queries must enforce this too.
5. **Separation of duties:** personnel with infrastructure operations privileges do not automatically hold permission to read record contents.
6. **Lifecycle of access:** provision, modify, review, and revoke access when roles change or personnel leave the organization.

RBAC (role-based access control) makes models easier to govern; ABAC (attribute-based access control) can add conditions such as tenant, department, reporting relationship, sensitivity level, or record status. Do not trust caller-supplied attributes like `tenantId` in a query string without verifying them against a trusted identity.

**Java/Spring example illustrating the principle** (`Actor`, `AccessPolicy`, `ProfileMapper`, repository, and exception types must be implemented per application):

```java
@Service
public class EmployeeProfileService {
    private final EmployeeProfileRepository repository;
    private final AccessPolicy accessPolicy;
    private final ProfileMapper mapper;

    public EmployeeProfileDto readProfile(UUID profileId, Actor actor) {
        // actor is built from an authentication context ALREADY verified by the server.
        EmployeeProfile profile = repository
                .findByIdAndTenantId(profileId, actor.tenantId())
                .orElseThrow(ProfileNotFoundException::new);

        // Even after scoping to tenant, still check permission on the specific profile.
        if (!accessPolicy.canRead(actor, profile)) {
            throw new AccessDeniedException("Access denied");
        }

        // Return only the fields the actor is authorized to view.
        return mapper.toAuthorizedView(profile, actor);
    }
}
```

For a real application, ensure **every read path** (detail view, search, CSV export, file download, background jobs) applies the same authorization policy, and consider additional controls at the database layer. Modifying or hiding buttons in the frontend is insufficient because clients can call the API directly.

**Common mistake:**

```java
// Unsafe: look up the record by global ID before deciding whether to return data.
return repository.findById(requestedId).map(mapper::toDto);
```

If the endpoint does not check tenant and object permissions, a user can probe other people's IDs. Even when IDs are hard to guess, that does not replace authorization.

### 4.2. Data Encryption and Key Management

Encryption is an essential component, but it only protects within an appropriate **threat model**:

- **In transit:** use policy-compliant TLS, and verify certificates and configurations where connections are actually established. After TLS terminates at a gateway, subsequent hops must still be evaluated.
- **At rest:** encrypt disks, databases, object storage, and backups as needed; restrict access to both data and keys.
- **At the application/field level:** consider this when narrowing which principals may view content; clarify who holds decryption rights and the impact on search, operations, and recovery.
- **For passwords:** store using a salted password-hashing function with an appropriate cost factor, rather than reversible encryption, for password verification.

The key lifecycle must address generation, storage, access permissions, usage, rotation, revocation, recovery, and destruction. Dedicated key management systems (KMS/HSM depending on risk) help, but cannot compensate for misconfigured access policies. If an application service has permission to decrypt every record, compromise of that service account still creates a data exposure path.

**Encryption cannot fix broken authorization:** data validly decrypted inside an API and then returned to an unauthorized caller is still a confidentiality breach.

### 4.3. Minimizing Data Exposure

- **Minimal collection:** do not collect fields unnecessary for the business purpose.
- **Minimal return:** use DTOs/response schemas that select fields by permission; do not send sensitive fields expecting the frontend to hide them.
- **Masking and redaction:** obscure data in UIs, logs, errors, and support tools. Use canary test data to verify masking actually works.
- **Pseudonymization / tokenization:** replace identifiers with reference tokens where workflows allow; mapping tables and reversal keys remain sensitive assets.
- **Anonymization:** treat data as anonymous only after re-identification risk has been properly assessed; merely removing names does not guarantee anonymity.
- **Retention and deletion:** limit retention periods and control copies, dumps, and data in non-production environments.

Do not log access tokens, passwords, keys, or full profile records; when auditing is required, prefer fields sufficient for traceability such as `actorId`, `resourceType`, `action`, `decision`, `timestamp`, `correlationId`, and resource identifiers sanitized according to sensitivity.

### 4.4. Controlling Sharing Paths and Operations

Exports, signed download URLs, snapshots, BI tools, search engines, and caches must satisfy **the same security objectives as the source data**. A signed URL still acts as an access credential if forwarded; restrict its audience, scope, and expiration, and consider revocation capabilities. Shared caches must partition keys by tenant/user and enforce policies to avoid inadvertently caching sensitive data.

In operations, manage administrative identities, emergency access, customer support workflows, production debugging tools, and vendor access. Broad permissions granted "for incident convenience" must be treated as a risk with an owner, limits, and review evidence.

## 5. Security Assurance: Proving Controls Are Effective

Security assurance does not stop at design or a one-time check. For confidentiality, the chain of reasoning must connect:

**Assets and risks → Requirements → Security controls → Tests → Evidence → Assessment results → Remediation and re-testing.**

Example traceability matrix:

| Risk | Requirement | Control | Expected Test and Evidence |
| --- | --- | --- | --- |
| R-01 cross-tenant exposure | C-01 | Derive tenant from verified identity; object-level policy on profiles | Test calling tenant B ID with tenant A token returns denial with empty content; test logs and CI report. |
| R-02 over-returned fields | C-02 | Role-based DTOs, field allowlists | Compare JSON responses per role against allowed field lists; test results. |
| R-03 backup exposure | C-04, C-07 | Private storage, encryption, least-privilege IAM | Configuration snapshots/automated config exports; access attempts using unauthorized identities. |
| R-04 log exposure | C-05 | Sensitive-data filtering at logging and tracing layers | Transaction with canary test data; search results for the canary in logs, traces, and error messages. |
| R-05 broad service permissions | C-06 | Role-separated service accounts, function-scoped permissions | Effective permission lists, over-privilege test results, review history. |
| R-06 key exposure | C-04 | KMS policies, separation of data and key permissions | Versioned policies, decryption audit logs, and denial tests on unauthorized roles. |

### 5.1. Types of Valuable Evidence

| Evidence Type | What Does It Prove? | Limitations to Recognize |
| --- | --- | --- |
| Data flow designs, threat models, classification tables | Scope, assumptions, and risks have been identified | Does not prove the implementation behaves correctly. |
| Policy, IAM, KMS, TLS, and IaC configurations | Intended controls are configured in a defined environment | May differ from live runtime state due to overrides or exceptions. |
| Automated tests, cross-tenant tests, API authorization tests | Observed behavior for the tested cases | Covers only the scenarios, version, and environment of the tests. |
| Penetration testing and design review results | Identifies flaws not easily caught by functional tests | Reflects only the scope and point in time of the assessment. |
| Audit logs and access review histories | Who accessed what, which privileges were used, how issues were handled | Logs must retain integrity and must not become a leakage channel themselves. |
| Remediation tickets, commits, and retest results | Findings were addressed and new behavior was verified | Closing a ticket alone does not prove the bug is gone. |

Good evidence must be **traceable** back to requirements/risks, tied to **version and environment**, include **timestamp**, **executing actor or system**, **outcome**, and enough detail for an independent assessor to verify. Reports used for illustration must redact real sensitive information.

### 5.2. Designing Tests Around Unauthorized Behavior

Test cases must go beyond "authorized user can view record." Include at least:

| Test Case | Expected Security Outcome |
| --- | --- |
| Missing token / invalid token / expired token | No sensitive data returned. |
| Tenant A user requests tenant B profile ID | Rejected; no content, fields, or attachments disclosed. |
| Same-tenant user lacking salary-view permission | Salary field absent from JSON, reports, and file download endpoints. |
| Service account restricted to group A requests group B data | Permissions are enforced in practice, not merely intended in config. |
| Expired or revoked share URL | File can no longer be retrieved. |
| System triggers an error on input containing canary sensitive data | Messages and logs do not leak full data or secrets. |
| Account lacking backup or decryption permissions | Access and decryption attempts are denied and properly audit-logged. |

**API test example using MockMvc (illustrative code with prepared fixtures):**

```java
@Test
void userFromAnotherTenantCannotReadProfile() throws Exception {
    // tokenTenantA: valid token for a user in tenant A
    // profileIdTenantB: profile belonging to tenant B
    mockMvc.perform(get("/api/profiles/{id}", profileIdTenantB)
            .header("Authorization", "Bearer " + tokenTenantA))
        .andExpect(status().isNotFound())
        .andExpect(content().string(""));
}
```

The example chooses **404 with an empty body** to avoid confirming the existence of another tenant's record; a system may choose a different error contract, provided it is consistent and reveals no content. Corresponding tests are needed for **list APIs, search, reports, data exports, file endpoints, and field-level permissions**. For pagination, also test counts and metadata that could allow inferring out-of-scope data.

In testing, use synthetic data; avoid putting real customer data or production secrets into reports, pipeline logs, and third-party tools.

### 5.3. Metrics Supporting Continuous Assessment

Track metrics directly tied to the objective:

- **Percentage of sensitive APIs covered by unauthorized-access tests** against an up-to-date API inventory.
- **Number of open data-exposure findings**, broken down by severity, owner, and age.
- **Percentage of inventoried data stores and backups with valid protective configuration evidence.**
- **Percentage of privileged accounts reviewed** within the defined cycle; count of privileges no longer needed.
- **Time from detection to remediation and re-verification** for confidentiality-impacting defects.
- **Number of active approved exceptions** and the residual risk of each exception.

Never use a single metric to conclude "secure." For example, high test coverage means little if new endpoints or cross-tenant cases are missed.

## 6. Operating Continuous Assurance Across the Development Lifecycle

| Phase | Required Activities to Consider | Artifacts to Retain |
| --- | --- | --- |
| **Design** | Data classification, data flow diagramming, threat identification, permission matrix definition | Data inventory, threat model, C-xx requirements, design decisions. |
| **Implementation** | Backend authorization controls, minimal DTOs, secret management, storage and key configuration | Code reviews, versioned policies and configurations. |
| **CI and Testing** | Negative authorization tests, secret scanning, config checks, leak scenario tests | Results per commit/build, defect reports, reproduction evidence. |
| **Pre-release** | Reconcile live controls with requirements, time-bound exception approvals | Assessment records, residual risk list, release decision. |
| **Operations** | Monitor anomalous access, asset inventory, access reviews, verify shares and backups | Audit logs, periodic reports, re-verification evidence. |
| **On findings/incidents** | Isolate leak path, revoke relevant privileges or keys, assess impact scope, fix root cause | Tickets, remediation plan, retest results, lessons learned. |

When architecture changes (adding an API, onboarding a new partner, changing storage, or modifying authentication), update the threat model and test cases before treating prior evidence as still valid. Security assurance is a **continuous update process**, not a permanent checkmark.

### 6.1. Process for Handling a Finding

Suppose testing discovers that a CSV export endpoint fails to scope by `tenantId`:

1. **Record:** create a ticket with the endpoint, safe reproduction steps, test data, impact, severity, environment, and assignee.
2. **Contain:** search for other export paths sharing the same query and identify potentially affected data and tenants.
3. **Mitigate immediate risk:** restrict or disable the feature if risk requires; ensure investigation causes no further exposure.
4. **Fix root cause:** enforce tenant and object authorization policies in the backend; unify logic with other read paths.
5. **Retest:** run the reproduction case, valid role checks, similar API paths, and log checks; record results against the deployed build.
6. **Update assurance:** update the C-01/C-02 matrix, regression tests, residual risk assessment, and finding closure evidence.

If there are signs of unauthorized data access, the workflow must also trigger incident response and notification obligations under applicable policies, contracts, and laws; fixing the bug alone does not resolve a disclosure that already occurred.

## 7. Common Pitfalls and How to Spot Them

| Misconception or Bad Practice | Problem | How to Verify/Improve |
| --- | --- | --- |
| "We use HTTPS, so data is confidential." | HTTPS does not control who can read data after it reaches the server. | Combine authorization tests, inspect transmission hops, and verify API outputs. |
| "Once a user logs in, the API can return the data." | Authentication does not equal authorization for every object. | Test wrong roles, cross-tenant access, and BOLA on every endpoint. |
| "Hiding the salary field in the frontend is enough." | Users can still inspect the raw network payload. | Verify backend payloads by role, DTOs, and exported files. |
| "Database encryption is on, so data cannot leak." | Services can still decrypt and return data to unauthorized callers; keys can be abused. | Review data/key permission policies and test runtime behavior. |
| "We only log for debugging, so it is harmless." | Logs are copied, searched, and viewed by a different audience than source data. | Test with canary data in logs/traces and restrict log access. |
| "Last year's pentest passed, so we are still compliant." | APIs, permissions, infrastructure, and partners change over time. | Bind evidence to versions and retest on significant changes. |
| "Closing the ticket means the risk is gone." | Changes may miss other paths or fail to deploy to the right environment. | Retest after deployment and reassess residual risk. |

## 8. Applied Exercise

A company allows team leads to view profiles of members in their team, HR to view profiles within their assigned scope, and employees to view only part of their own profile. The system exposes detail, search, PDF download, and report export endpoints; logs currently record the entire request body.

Build a compact assurance dossier containing:

1. A list of sensitive data, principals, trust boundaries, and at least three unauthorized disclosure scenarios.
2. An authorization matrix by **role × resource type × data field × context**, including deny-by-default rules.
3. At least four C-xx requirements with concrete acceptance criteria, including one for PDF export and one for logging.
4. One negative test case per access path; state what evidence to retain and how to ensure evidence contains no real sensitive data.
5. How to respond if testing reveals team lead A can download team B's report, covering scoping, remediation, retesting, and risk updates.

**Self-assessment criterion:** someone else should be able to read the requirements, rerun tests on synthetic data, clearly observe pass/fail outcomes, and trace them back to the original risk without relying on an assertion that "it was configured securely."

## 9. Key Takeaways

Confidentiality is the objective of **preventing information disclosure outside authorized boundaries** across every path and lifecycle stage. Granular authorization, data minimization, encryption, key management, and secure operations must work together, because each mechanism addresses only part of the risk. In security assurance, this objective must be expressed as measurable requirements, linked to controls and **evidence of actual behavior**, and re-verified whenever the system or risks change.
