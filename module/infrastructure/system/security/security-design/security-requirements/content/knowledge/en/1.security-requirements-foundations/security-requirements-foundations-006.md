# Security as a Quality Attribute

## 1. Why Is Security a System Quality Attribute?

An invoice management system can create invoices, search customers, and export reports according to business logic yet still fail to meet usage needs if an employee at company A can view company B’s invoices. The “view invoice” function exists and works; what is missing is the condition for that function to operate securely.

A **quality attribute** describes an aspect of how a system operates or properties the system must maintain. Security is a quality attribute concerning the protection of data, actions, and resources against unauthorized access, use, modification, or destruction. This attribute must be considered in every function, across every trust boundary, and throughout operations—not solely at the login screen.

In security requirement design, common objectives include:

| Objective | Question to answer | Example with an invoice system |
|---|---|---|
| Confidentiality | Who is allowed to know which information? | Users may read only invoices belonging to tenants they have permission to access. |
| Integrity | Who may modify data, under which rules? | Only users with approval permission may transition an invoice to approved state. |
| Availability | Can authorized users still use the service during incidents or abuse? | Anomalous traffic from one tenant does not cause other tenants to lose lookup capability. |
| Accountability | Can the principal that performed an action be identified and verified? | Access permission changes leave a trail of principal, object, timestamp, and outcome. |

These objectives provide direction, yet **are not yet requirements sufficient for implementation**. “Data must be confidential” does not identify who may read, which data is in scope, export paths, or verification methods. The job of the requirements specifier is to translate those objectives into concrete system obligations.

Security quality should not be equated with the count of installed mechanisms. Having multi-factor authentication, encryption, and a firewall does not automatically prove the system prevents cross-tenant access. One must demonstrate the protective behavior and properties those mechanisms actually produce.

## 2. Relationship Between Functionality, Quality Attributes, and Design Constraints

Security is often grouped under non-functional requirements. This label is useful for categorizing documents, yet easily creates the misconception that security contains no functional behavior. In practice, one security objective may require business rules, processing behavior, and operational properties alike.

| Statement type | Example | Role in specification |
|---|---|---|
| Business functionality | A user opens the invoice detail page. | Defines a capability the product provides. |
| Security behavior | The system checks read permission on the requested invoice. | Defines what the system must execute to protect the function. |
| Property to maintain | Do not return invoice data to unauthorized users, even when they know the invoice ID. | Defines the protection outcome across access paths in scope. |
| Design constraint | All invoice read requests pass through a server-side access control point. | Constrains how design is permitted to satisfy the requirement. |
| Acceptance criteria | Cross-tenant access test cases receive no protected data and trigger no business side effects. | Provides the basis for verification. |

A good requirement separates the **outcome to achieve** from the **chosen solution**. For instance, “use JWT” is a technical choice that does not answer whether a tenant A user’s token can be used to retrieve tenant B’s data. “Use RBAC” also does not describe per-object permissions, tenant scope, or the case where a person holds multiple roles.

Technology constraints may still be necessary when architecture, contracts, or deployment environments mandate a solution. In that case, document the constraint’s rationale and link it to the protection requirement rather than using a technology name in place of a requirement.

Security is also not a single number. Saying “the system achieves 99.9% security” has no verifiable meaning without specifying the quantity, time interval, conditions, and evidence source. A system can protect data in transit well while still letting users modify objects they do not own.

## 3. Describing Security with Quality Attribute Scenarios

An effective way to clarify requirements is writing **quality attribute scenarios**. A scenario describes what acts upon the system, how the system must respond, and how outcomes are observed.

### 3.1. Six Components of a Scenario

| Component | Guiding question | Example |
|---|---|---|
| Source of stimulus | Who or what component creates the stimulus? | A logged-in user of tenant A. |
| Stimulus | What action or event occurs? | Sending a request to read a tenant B invoice using a known invoice ID. |
| Artifact | Which part of the system is in scope? | The invoice detail read API and the data returned by the API. |
| Environment | What state is the system in? | Normal operation, cache enabled, multiple tenants sharing infrastructure. |
| Response | What must the system do? | Check permissions, deny access, omit invoice data from the response. |
| Response measure | Based on what is it accepted or rejected? | All cross-tenant cases in the test suite are denied with no protected data in responses; events are recorded within the agreed time limit. |

The “artifact” can be a service, queue, backup, or other architectural component; it does not have to be an output file.

Scenarios are also not solely for external attackers. The source of stimulus can be a compromised internal account, a service calling with the wrong scope, an administrator making a mistake, or an infrastructure outage. Malicious intent need not be asserted to establish a protection obligation.

### 3.2. A Complete Scenario

> When an authenticated user belonging to tenant A requests to read an invoice belonging to tenant B via the API, under normal system operating conditions with caching enabled, the system must decide permissions based on the verified identity, active membership, and the invoice’s tenant. If the user lacks permission, the system must deny the request before returning invoice data, make no business state changes, and emit an access-denial event. Cross-tenant access cases defined in the test suite must receive no invoice data; events must be queryable from the monitoring system within at most 60 seconds in the agreed test environment.

The 60-second figure in this lesson is an **illustrative value for a hypothetical system**, not a mandatory standard. Thresholds for time, load, recovery duration, and permission freshness must be finalized based on risk, operational capacity, and product needs.

This scenario surfaces crucial design decisions: where tenant comes from, whether permissions are checked on a cache hit, how revoked roles are updated, and which tool verifies events. That is why quality requirements should be written before locking detailed architecture.

## 4. From Objectives and Threat Models to Measurable Requirements

Suppose the product is an invoice management service for multiple companies. Each company is a tenant with its own users and data. One person may belong to multiple tenants, yet permissions in one tenant do not automatically grant permissions in another. Data is accessed via APIs, file export jobs, and support administration interfaces.

The reasoning flow to form requirements can be represented as follows:

```text
Assets and protection objectives
          |
          v
Threats + trust boundaries + assumptions
          |
          v
Quality scenarios with response and response measure
          |
          v
Requirements with IDs, scope, and acceptance criteria
          |
          v
Architectural decisions and implementation mechanisms
          |
          v
Testing, evidence, and operational monitoring
```

### 4.1. Identifying Assets, Risks, and Scope

Critical assets include invoice contents, export files, customer information, user permissions, audit logs, and backup data. One concrete risk is a user obtaining another tenant’s invoice by altering the object ID in a request.

Trust boundaries must be stated: the browser and user-submitted parameters are not trusted sources for deciding permissions. The server must verify the principal and evaluate permissions against the actual object. Not displaying a download button on a screen does not stop a user from calling the file download API directly.

Special privileges must also be identified. If support staff are permitted to access multiple tenants under a separate procedure, that exception requires clear grant conditions, scope, duration, and access logging. Do not let “administrators can view everything” become an implicit exception that nullifies data isolation objectives.

### 4.2. Writing Requirements Based on Observable Outcomes

**SEC-QA-01 — Isolating Invoice Read Access Between Tenants**

- **Objective:** protect invoice data confidentiality against cross-tenant access.
- **Scope:** detail, list, search, file export, and export file download APIs of the hypothetical product.
- **Rule:** every access must be permitted based on verified principal, permission for the action, and the data’s tenant. Do not rely solely on client-supplied `tenantId`. If valid permission has not been established, do not return invoice data.
- **Response when denied:** do not return protected invoice contents or metadata; cause no business state changes. Response contract does not disclose to unauthorized callers whether an invoice exists in another tenant. Security logging may be recorded for the denial.
- **Evidence:** integration tests across access paths in scope, with cache hit and cache miss, combined with design checks on permission enforcement placement.
- **Owner:** invoice domain team coordinating with identity platform team; final accountable owner must be designated in an actual project.

The rule “every access” does not force every system to query a remote permission store on each request. The system may use cached permission decisions or data if it meets agreed requirements for scope, correctness, and revocation latency. The design must explain how it satisfies that rule.

### 4.3. Defining Measurement Meaningfully

A number is useful only with context. If adding a requirement “permission check overhead p95 no more than 30 ms,” clarify:

- Is measurement taken from start to end of the server-side permission decision, or the entire HTTP request?
- Under what load, what data volume, and what cache state is it measured?
- Does it include remote authorization service call time or not?
- Measurement window, minimum sample count, and how errors are handled?
- Is it verified concurrently that authorization decisions remain correct?

**p95** is the 95th percentile of the observed duration set, not a guarantee that every request completes within that threshold. Latency thresholds serve to evaluate performance impact; they do not permit skipping permission checks when the system is slow.

Not every security measure is a duration or ratio. Properties such as “no business side effects on denial,” “do not store tokens in logs,” or “only granted roles may approve” are all verifiable through clearly defined observations.

## 5. One Attribute Spanning Multiple Requirement Categories

The same protection objective can require multiple coordinated requirements. The table below illustrates requirements for the invoice system; numbers are hypothetical for practicing specification.

| ID | Category | Illustrative requirement | Primary verification criteria |
|---|---|---|---|
| SEC-AUTH-01 | Authentication | Before granting tenant admin permissions or issuing bulk exports, require the actor to complete MFA valid within the last 5 minutes. | Calling the API directly without meeting the condition must be denied; do not grant permissions, do not generate exports, and guide completion of additional authentication. |
| SEC-QA-01 | Authorization | Return invoice data only when the principal has permission for the action and the invoice’s tenant. | Cross-tenant access cases across API, search, export, and file download receive no protected data; no business side effects. |
| SEC-DATA-01 | Data | Apply approved encryption policy to transit channels, data stores, export files, and backups containing invoices; restrict key usage permissions by service role. | Cross-check storage scope against configuration and test key access with authorized and unauthorized identities. |
| SEC-LOG-01 | Logging | Record permission changes and denied invoice accesses with mandatory fields; do not record passwords, tokens, or invoice contents. | Events queryable within 60 seconds at agreed load; mandatory fields complete and no prohibited data appears in test cases. |
| SEC-REC-01 | Recovery | Capable of restoring invoice data within a 4-hour RTO and 15-minute RPO, while preserving tenant isolation and access permissions. | Recovery drill within defined scope, measure time, check data loss gap, and test valid/unauthorized access post-recovery. |

Multi-factor authentication requirements must cover paths that complete sensitive actions, not only the UI. “MFA enabled on the account” differs from having sufficiently fresh additional authentication proof for the action being performed.

For encryption, project documentation must specify the referenced policy, scope, key lifecycle management, and configuration ownership. Encryption does not substitute for authorization: an API permitted to decrypt can still return data to the wrong person if access control is flawed.

**RTO** is the target time to restore service after an incident; **RPO** is the target maximum data loss interval measured in time. In real projects, start milestone, end milestone, and applicable incident types must be clearly defined. Having backups does not prove recovery can meet these targets.

Related requirements must be connected. For example, recovery must not restore active validity to locked accounts without reconciling permission state discrepancies. When logs share multi-tenant infrastructure, logs themselves become assets requiring access control.

## 6. How Do Security Requirements Drive Architecture?

Quality attributes influence architecture because a local decision is rarely enough to protect an entire data flow.

### 6.1. Placing Controls at Appropriate Enforcement Boundaries

For SEC-QA-01, the UI can only assist user experience. Data read allow decisions must be enforced server-side along processing paths capable of returning data. Design must answer:

- How is the principal verified, and where is tenant membership checked against permissions?
- Do all read paths—including search, file exports, background jobs, and operational support—share the same authorization semantics?
- How are caches partitioned and permission-checked so one tenant’s data is never served to another tenant?
- How are file download URLs protected when users share links or lose permissions?
- Do service accounts hold broader permissions than end users, and how is that scope bounded?

Answers may lead to shared policy enforcement points, mandatory data filter conditions, or data store isolation. Requirements do not default to one single solution being right; the chosen solution must satisfy published scenarios and constraints.

### 6.2. Error Handling Is Also Part of Requirements

Suppose the authorization service temporarily fails to respond. If documentation states only “check permissions before reading,” implementers can still interpret failure behavior differently.

For sensitive invoice reads, the requirement can specify: **do not return data without a valid basis to allow access**. This is the principle of denying when authorization cannot be established, often called fail closed. The response may indicate the request cannot be processed temporarily per the API contract, rather than asserting the user definitely lacks permission.

If architecture allows continuing to use cached permission data in certain situations, staleness limits, action scope, and invalidation conditions must be specified. Do not use availability requirements as an implicit excuse to accept every access when the permission service fails.

### 6.3. Clarifying Permission Revocation Requirements

“Permission revocation takes effect immediately” can be too vague in distributed systems. In-flight requests, login sessions, permission caches, background jobs, and valid file download links must all be addressed.

A measurable requirement for this example could be:

> After a read permission revocation operation is confirmed successful by the system at time t0, every new read request starting from t0 + 60 seconds onward must be denied across the API, file download path, and export jobs of the revoked user. Requests started earlier are handled under a separate policy for in-flight jobs; that policy must be documented and accepted prior to implementation.

The 60-second limit represents an acceptable lag in the example, so it must be weighed by the risk owner. If the data type cannot tolerate this delay, stricter requirements and matching architectural choices are needed. It should not be interpreted as guaranteeing “instant revocation.”

## 7. Balancing Against Other Quality Attributes

Security interacts with performance, availability, usability, privacy, and modifiability. Interaction analysis enables justified decisions; it does not mean arbitrarily lowering protection requirements.

| Interaction | Potential conflict | How to express as a verifiable decision |
|---|---|---|
| Security and performance | Remote permission checks increase latency. | Set a latency budget for permission decisions; if caching is used, pair with revocation limits and correctness tests. |
| Security and availability | Authentication or authorization dependency outages block legitimate users. | Define failure modes, fallback capacity, and conditions for using still-valid permission state. |
| Security and usability | Too-frequent additional authentication disrupts work. | Specify sensitive actions, authentication recency, and completion or cancellation flows. |
| Investigability and privacy | Detailed logs help investigation yet can contain sensitive data. | Specify recorded fields, prohibited data, retention limits, authorized readers, and masking rules. |
| Security and modifiability | Scattered policies make new APIs prone to missing controls. | Define where policies are managed, mandatory enforcement points, and sign-off criteria when adding access paths. |

For example, caching permission decisions can lower latency yet increase how long stale permissions remain accepted. That decision is complete only when documenting benefits, applicability scope, revocation lag, invalidation mechanisms, and test evidence.

Similarly, logging is not simply “log as much as possible.” Logging entire requests can expose tokens or customer data. Logging too little prevents identifying principals and actions during investigations. Requirements must describe the minimum data sufficient for the purpose, with clear read permissions and retention duration.

## 8. Verification: From Requirements to Evidence

### 8.1. Distinguishing Protection Obligations from Test Scope

“Strictly prohibit unauthorized data reads” is the system’s obligation. “100% of defined test cases were denied properly” is the outcome of a finite test suite. That outcome is necessary yet does not prove every possible attack path has been eliminated.

Therefore, combine appropriate sources of evidence:

| Evidence source | What it can verify |
|---|---|
| Requirement and design review | Whether data scope, trust boundaries, assumptions, and enforcement points are identified. |
| Unit tests for policies | Whether combinations of roles, tenants, actions, and object states evaluate properly. |
| Integration tests | Whether APIs, data queries, caches, and background jobs enforce requirements consistently. |
| Threat-driven targeted tests | Whether swapping object IDs, spoofing tenants, bypassing UI, or using revoked permissions bypasses controls. |
| Configuration and operational checks | Whether encryption, service permissions, log routing, and backup settings match specification. |
| Recovery drills | Whether service, data, and access controls restore under stated conditions. |

The goal is evidence suited to the requirement’s nature. Checking that a `checkPermission()` function was called is insufficient to prove users do not receive unauthorized data.

### 8.2. Example Acceptance Criteria for SEC-QA-01

```gherkin
Feature: Tenant isolation for invoice data

  Scenario: Tenant A user reads tenant B invoice
    Given user U has a valid session
    And U only has permission to read invoices in tenant A
    And invoice INV-B belongs to tenant B
    When U calls the detail API directly for INV-B
    Then the response contains no protected invoice contents or metadata
    And the response complies with the contract not to disclose INV-B’s existence
    And no business state change occurs on the invoice
    And a denial event tied to the principal and correlation ID is generated
```

The test suite must include allowed cases to prevent a system from “passing security” merely by denying everyone. For the same user U, requesting an invoice belonging to tenant A must return the right data if all other permission conditions are met.

Test dimensions must be derived from requirement scope:

- Principal: unauthenticated, authorized, wrong tenant, revoked permission, service account.
- Data path: detail, list, search, export, file download, and background jobs.
- State: cache hit, cache miss, recently changed permissions, failed authorization dependency.
- Outcome: returned data, business side effects, security events, and error contract.

There is no need to generate the entire Cartesian product mechanically. Combinations can be selected by risk, provided critical covered cases and assumptions underlying the remainder are stated.

### 8.3. Verifying Logging Without Creating Additional Leaks

An access-denial event may include timestamp, correlation ID, internal principal identifier, principal’s tenant, action, resource type, outcome, and reason code. Whether to record the requested object identifier must follow the log data policy; unauthorized users must not read logs to infer another tenant’s data.

Acceptance criteria should separate “event generated in the application” from “event queryable at the investigation store.” If the requirement is queryable within 60 seconds, measure across transport and indexing as well, with a clearly defined start point such as when the server records the denial decision.

If the log pipeline fails, requirements must specify buffering capability, alerting, and behavior of the associated operation. Do not assume every operation must halt, nor assume losing trails is allowed; the choice depends on the action type and accepted risk.

## 9. Traceability in the Development Lifecycle

Security requirements serve as quality attributes only when maintained through design, implementation, release, and operations. A small traceability matrix helps avoid losing links between initial risks and final evidence.

| Risk | Requirement | Architectural points to satisfy | Expected evidence |
|---|---|---|---|
| R-01: cross-tenant invoice access | SEC-QA-01 | Permission enforcement point, data query layer, cache, file export flow | Test results across data paths and isolation design review |
| R-02: account takeover for administrative actions | SEC-AUTH-01 | Additional authentication flow and sensitive action APIs | API tests with missing, expired, and valid authentication proof |
| R-03: unable to investigate permission changes | SEC-LOG-01 | Event emission, log transport, and access-controlled query store | Tests for complete fields, prohibited data, and retrieval latency |
| R-04: data loss or flawed permission restoration | SEC-REC-01 | Backups, recovery, encryption keys, and permission state synchronization | Drill report with RTO, RPO, and post-recovery permission checks |

Every requirement should have an owner, version, scope of application, and evidence links. One requirement can relate to multiple risks, and one risk often needs multiple requirements together. The matrix should not force those relationships to be one-to-one.

When adding a new invoice export API, re-verify SEC-QA-01, SEC-DATA-01, and SEC-LOG-01 on the new path. When changing how permissions are cached, review revocation limits. When moving backup storage locations, review recoverability and key usage permissions. This is requirement change management, not merely updating a checklist at release time.

If the project accepts a temporary exception, the exception record must specify affected requirements, residual risk, compensating controls, approver, and review date. Do not flip a failing test case to passing by deleting it without a requirement change decision.

## 10. Common Specification Mistakes and How to Fix Them

| Insufficient phrasing | Problem | How to rewrite |
|---|---|---|
| “The system must be secure.” | Identifies no asset, principal, action, or outcome. | Write a concrete scenario with stimulus source, environment, response, and response measure. |
| “Login is enough.” | Authentication does not decide permissions on each resource. | Bind every sensitive action to principal, data scope, and allow conditions. |
| “Using HTTPS protects the data.” | Addresses only one part of the data path. | Identify transit channels, storage locations, exports, backups, and authorized viewers. |
| “All accesses are logged.” | Unclear events, fields, latency, read permissions, and prohibited data. | Specify event groups to log along with data contract and retrieval criteria. |
| “Never gets attacked.” | Not a commitment provable by a finite process. | Define protection obligations, threat model, and evidence scope; document assumptions. |
| “Revoke permissions immediately.” | Unclear timeline, in-flight requests, and state replicas. | State effective milestone, maximum lag, access paths, and how to measure. |
| “Security testing passed.” | Cannot trace to requirements, versions, and tested scope. | Link results to requirement IDs, configuration, data, and concrete test cases. |

## 11. Applied Exercise

A company wants to add a feature to share invoice export files via download links. Files contain customer data and may be generated by a background job. A user may lose invoice read permission after the file has been generated.

Perform the following steps:

1. Identify assets, valid principals, and at least two threats, including access via forwarded links and using links after losing permission.
2. Write a six-component scenario for the file download operation, clearly stating the environment and response when permission is no longer valid.
3. Propose requirements on download permission, link lifetime, log data, and revocation lag. State clearly that numbers are proposals needing risk-based approval.
4. State at least one interaction with performance or user experience, then record the decision and verification conditions.
5. Write allowed, denied, and post-revocation test cases; identify evidence to collect for each requirement.

A strong line of reasoning will clarify whether the link is a bearer credential granting download permission or merely a reference to a resource that still requires permission checks. These two designs carry different risks when links are forwarded. Test criteria cannot be decided solely from whether the URL is hard to guess.

After this lesson, learners should be able to explain security as a system-wide property; write requirements with scope, conditions, responses, and verification criteria; and connect those requirements to risks, architectural decisions, and evidence across the development lifecycle.
