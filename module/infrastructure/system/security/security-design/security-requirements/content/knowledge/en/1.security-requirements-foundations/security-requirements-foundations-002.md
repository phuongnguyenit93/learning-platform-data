# Difference Between a Security Requirement and a Security Control

## 1. Why Distinguish Them?

A development team writes in its documentation: “Use JWT, enable HTTPS, add MFA, and install a monitoring tool.” This list names several protective measures, yet does not fully answer:

- Which asset needs protection and against which threat behavior?
- Who is allowed to perform which action, on which object?
- What level of protection must be achieved, within which scope and conditions?
- Based on which check results will the system be accepted?

If the team only picks tools, it can implement the tools correctly and still miss the behavior that needed protection. For example, an API verifies JWT signatures yet still returns someone else’s order when a user changes `orderId`.

If the team only states a wish such as “data must be safe,” it lacks a basis for design and testing. Information security objectives and threat models must be translated into concrete requirements, and then controls are chosen to satisfy those requirements.

In the **Security Requirements Foundations** chapter, this lesson clarifies two concepts:

> A **security requirement** is a security condition or behavior that a system, organization, or process must satisfy within a defined scope.
>
> A **security control** is a measure selected and operated to prevent, detect, respond to, or recover from a security risk.

The core relationship is: the requirement defines the obligation to meet; the control helps fulfill that obligation.

## 2. Distinguishing by the Role of Each Concept

| Aspect | Security requirement | Security control |
| --- | --- | --- |
| Primary question | What must strictly hold true? | Which measure is used to achieve and maintain it? |
| Role | Serves as the basis for design, sign-off, and change management | Acts on risk or supports meeting the requirement |
| Common description | Principal, action, asset, condition, limit, expected outcome | Mechanism, procedure, configuration, operational ownership |
| Example | Users may only read orders within their granted permission scope | Check permissions on the server and filter data queries by allowed scope |
| Evaluation method | Compare actual behavior against acceptance criteria | Check suitability, implementation, configuration, coverage, and operation |
| Reason for change | Changes in risk, business rules, obligations, or required protection level | Changes in architecture, technology, attack methods, or operational effectiveness |

This table describes roles rather than creating an absolute boundary based on wording. You cannot conclude whether a sentence is a requirement or a control merely because it contains “must,” “encryption,” or a product name.

### 2.1. A Requirement Is Not Just a General Wish

“All data must be protected” is a directional goal. It lacks data scope, access types, protection conditions, and verification basis.

“Unauthenticated users must not read order contents through customer-facing APIs” is a more concrete requirement: it states the principal, asset, access channel, and prohibited behavior.

A requirement can be:

- **Functional:** the system denies an unauthorized operation, logs an event, or revokes a session.
- **Quality or operational constraint:** revocation propagation time, detection time, maximum data loss limit, or recovery time.

One should not assume every security requirement is “non-functional.”

### 2.2. A Control Is Not Just Software

Controls can take multiple forms:

- **Technical:** access permission checks, encryption, rate limiting, backups, network isolation.
- **Administrative and procedural:** access grant approvals, periodic access reviews, assigning alert handlers.
- **Physical:** access control for areas housing equipment or protecting backup media.

A control can also consist of multiple coordinated components. “Responding to anomalous logins” may require event data, detection rules, alerts, on-call responders, and handling procedures. Installing a log collector alone does not complete that entire control.

### 2.3. A Mechanism Can Be Written as a Mandatory Requirement

Consider two sentences:

- “MFA is a control that strengthens authentication.”
- “Administrative accounts must use MFA before accessing the admin portal.”

The first sentence classifies a measure. The second places an obligation to deploy and enforce that measure for a specific scope. Both can be true at the same time.

A requirement may mandate a mechanism because of internal policy, contracts, integration constraints, or approved architectural decisions. In that case, document the source of the constraint and its applicability conditions. Do not discard a requirement just because it names a control.

However, “enable MFA” can still lack verifiability if it is not yet known who it applies to, in which flows, how recovery accounts are handled, and whether alternate access paths are covered.

## 3. From Risk to Requirement, Control, and Evidence

A useful chain of reasoning is:

**Assets and context → threats and risks → protection objectives → requirements → controls → design and implementation → verification and evidence.**

These elements are not synonymous:

| Element | Example in an order management system |
| --- | --- |
| Asset | Order contents and customer shipping information |
| Threat | A logged-in user alters the order ID to read data outside their permission |
| Risk | Exposure of customer information and loss of transaction data confidentiality |
| Objective | Maintain access isolation between customers and between tenants |
| Requirement | The server must deny reading an order if the principal lacks permission for that order |
| Control | Authenticate the principal, evaluate object-level permission, and scope queries to the trusted boundary |
| Design/implementation | Service layer enforces policy; data access layer applies tenant and ownership conditions |
| Verification | Test authorized access, swapped order ID, swapped tenant, and data export paths |
| Evidence | Test results and access decision records with unnecessary sensitive data stripped |

A requirement does not create protection on its own if it has not been implemented. Nor does a control prove a requirement is met merely because its name appears in documentation.

For example, “has an authorization system” does not prove the system checks permissions on every data access path. One must know which policy is enforced, where it is enforced, and which tests confirm that enforcement.

### The Relationship Is Often Many-to-Many

One requirement may need multiple controls. Preventing unauthorized order reads may require authentication, object-level authorization, server-side tenant resolution, and protection of file download paths.

One control can also support multiple requirements. An identity management service can support authentication requirements, session revocation, and identity traceability.

Therefore, do not force every requirement to map to exactly one control. Track the links and explain what share of the obligation each control fulfills.

## 4. How to Write a Requirement Clear Enough to Implement and Verify

A simple thinking template:

> Within the defined **scope/condition**, the **responsible system or role** must perform the **protective behavior** for the **asset/principal**, with clearly described **limits or outcomes**.

To make a requirement ready for development, also record:

| Field | Purpose |
| --- | --- |
| Requirement ID | Used for consistent referencing across design, tasks, and tests |
| Source and rationale | Links to risks, policies, or justified decisions |
| Scope | Identifies applicable APIs, business flows, data, roles, and environments |
| Mandatory content | States the condition that must be met |
| Acceptance criteria | Defines observable outcomes to judge pass or fail |
| Assumptions and exceptions | Clarifies dependencies, limitations, and approved exceptions |
| Owner | Identifies who implements, verifies, and handles changes |

You do not need to repeat the entire table in every requirement sentence; this information can be managed as linked fields.

### 4.1. “Measurable” Does Not Always Require a Number

“Users in tenant A must not read orders of tenant B via the customer API” can be tested via allow/deny outcomes and returned data.

“Access permissions must be revoked quickly” needs a time limit and a starting point for measurement, such as from when the permission change is successfully recorded.

Both forms of requirements are verifiable. Do not add arbitrary numbers just to make phrasing look quantitative. When time, capacity, or frequency thresholds are needed, choose them based on risk, business impact, and system capability.

Numeric values in this lesson are **hypothetical examples to illustrate phrasing**, not default levels for every system.

### 4.2. Describe Both Valid and Prohibited Behavior

A requirement stating only “must deny unauthorized access” easily leads to tests containing only blocked scenarios. A system that rejects every request would pass that narrow test.

Criteria allowing the right principal to perform the right action must be added. The goal is to enforce the policy accurately, covering both allow and deny cases.

### 4.3. Specify Error Conditions When They Affect the Obligation

If the authorization service does not respond, does the system allow reading data? If sending an audit event fails, does the business transaction proceed, queue, or get rejected?

There is no single general answer fitting every flow. For reading sensitive data in this example, the requirement specifies denying when an allow decision cannot be established. For logging, audit needs, availability, and buffering mechanisms must be balanced; the decision must be stated explicitly by operation type.

## 5. End-to-End Example: Protecting Orders in a Multi-Tenant Application

Suppose an application exposes the API:

```http
GET /api/orders/{orderId}
```

Each tenant is a customer organization using the application. A person may be granted access in one or more tenants. This API is intended for customers to read their own orders in the active tenant. Operational support flows have separate policies and requirements.

### 5.1. Risk Description

A logged-in user can alter `orderId`, tenant parameters, or browser-submitted data to request orders outside their granted scope.

What needs protection is the **relationship between principal, action, and order**, not merely the “logged in” state.

### 5.2. Requirement Specification

**SR-ORD-01 — Order Read Access Control**

For the customer-facing order read API, the server may return order contents only when all of the following hold simultaneously:

1. The principal is authenticated with valid credentials.
2. The principal is authorized to operate within the active tenant.
3. The order belongs to that tenant.
4. The principal has permission to read the order under the defined policy; in this example, the order belongs to that principal.
5. The server establishes an allow decision before returning data.

The server must deny the request if any condition is unsatisfied or cannot be determined. Decisions must not rely solely on client-asserted tenant, owner, or role values.

This requirement states the policy to achieve. It does not mandate using a specific authorization framework or product.

### 5.3. Acceptance Criteria

| Scenario | Observable outcome |
| --- | --- |
| User has permission to read their own order in a valid tenant | Returns only the authorized data |
| Unauthenticated or invalid credentials | Denies and returns no order contents |
| User A requests user B’s order in the same tenant | Denies and returns no order contents |
| User in tenant A requests an order belonging to tenant B | Denies and returns no order contents |
| Client modifies tenant header without access to that tenant | Does not expand access scope |
| Unable to establish authorization decision | Denies and returns no order contents |

The API contract must choose appropriate error responses, including status codes and response bodies. Using 403 or hiding existence with 404 must be defined consistently for the corresponding flow; a single status code alone does not prove data is protected.

The scope of “order contents” must also be defined: ensure denied information does not leak into error bodies, secondary fields, or other data return paths. Tests for one endpoint provide evidence only within the tested endpoint and scenarios, not proof that every access path is safe.

### 5.4. Selecting Controls to Satisfy the Requirement

The team can select a set of controls:

- Verify credentials and construct a trusted principal context on the server.
- Verify the relationship between principal and tenant, even when the client sends the desired tenant.
- Evaluate `read` permission on the specific order before returning data.
- Scope data queries by tenant and owner according to this API’s policy.
- Apply the same policy to attachment downloads, data exports, and related read paths if they fall within the requirement scope.

A scoped query can be illustrated as follows:

```sql
SELECT order_id, status, total_amount
FROM orders
WHERE order_id = :requested_order_id
  AND tenant_id = :authorized_tenant_id
  AND customer_id = :authenticated_customer_id;
```

Parameters must be bound safely. `authorized_tenant_id` must be verified by the server against the principal’s permissions; `authenticated_customer_id` must come from a trusted authentication context.

The query condition above is a control implementation detail for the example’s narrow policy. It does not cover delegated roles, read-on-behalf permissions, caches, export files, or other architectures. If the policy changes, the design must change accordingly.

Using parameterized queries helps prevent SQL injection. Binding parameters alone does not resolve unauthorized access if the query still filters only by `order_id`. Two controls serve different obligations even when they sit in the same data access snippet.

### 5.5. Verification Illustration

```text
Given:
  Customer A belongs to tenant T1 and owns order O1.
  Customer B belongs to tenant T1 and owns order O2.
  Customer C belongs to tenant T2 and owns order O3.

When / Then:
  A reads O1 in T1 -> allowed, returns O1 contents.
  A reads O2 in T1 -> denied, returns no O2 contents.
  A reads O3 in T1 -> denied, returns no O3 contents.
  A self-asserts tenant T2 to read O3 -> denied.
  Unauthenticated principal reads O1 -> denied.
```

This is a test description, not a runtime control used to decide permissions in production. It provides evidence for certain required behaviors.

Testing in the development process can also be organized as a preventive control against defects. However, that role differs from the runtime control enforcing permissions when users call the API. Be clear about whether you are examining a development-lifecycle measure or a runtime protection mechanism.

## 6. Examples Across Security Requirement Categories

The following table shows how to separate obligations, controls, and evidence. Each row is a starting point for more detailed specification, not a complete checklist to sign off a system.

| Category | Illustrative requirement | Possible controls | Appropriate verification |
| --- | --- | --- | --- |
| Authentication | Every administrative access path in scope must require MFA; exceptions must be explicitly defined and approved | Identity provider integration, MFA policy, exception management mechanism | Test logins across listed access paths, new sessions, and recovery flows |
| Authorization | Customers may read only orders within granted permission scope | Object-level permission checks, query scoping by tenant and owner | Test valid access, wrong owner, wrong tenant, and related read paths |
| Data | Backups containing customer data must be encrypted; permission to read backups does not automatically grant permission to use decryption keys | Backup encryption, separated key permissions, operational identity controls | Inspect backups, permission configurations, and decryption capability using test roles |
| Logging | Administrative permission changes must generate audit events containing actor, target, time, outcome, and correlation ID; no passwords or tokens logged | Structured audit events, allowed-field list, log access controls | Perform permission changes, reconcile events, test with secret-bearing inputs, and inspect outputs |
| Recovery | After an incident within a defined scenario, the service must recover within approved RTO and meet approved RPO | Backups, appropriate copy storage, recovery procedures, drills | Perform test recovery, measure times, reconcile data points, and verify functions |

### 6.1. Authentication Does Not Replace Authorization

Authentication identifies the principal at the trust level of the mechanism used. Authorization determines whether that principal may perform an action on a specific resource.

A JWT may be part of an authentication mechanism or carry information used for authorization. Receiving a token does not automatically prove permission to read every resource. Verifying a signature is also insufficient if other required validation conditions are not checked per the design.

Similarly, MFA increases protection for authentication, yet does not fix an API bug that reads another owner’s order.

### 6.2. “Encrypt Data” Must Be Split by Scope

A data protection requirement must specify whether it applies to:

- Data transmitted between components.
- Data stored in databases, files, or caches.
- Backups and exports.
- Keys and permission to perform decryption.

Backup encryption does not stop an API from returning data to an unauthorized person after the application has validly decrypted it. Each control has its own scope and assumptions.

Saying only “use strong encryption” still leaves the team unaware of which data is protected, who can decrypt it, and what evidence must be produced.

### 6.3. Logging Requires Both Content and Operational Obligations

“Has logs” may mean nothing more than having an error log file. An audit requirement must define events to record, required fields, who may view them, integrity protection, and retention period.

If a 90-day retention period is set in a business example, explain that it is a decision for that context. Do not turn it into a default for every data type. Retention must also weigh sensitive data volume and access permissions.

Logs do not automatically become detection capability without monitoring rules and responders. If detection or response within a timeframe is required, write corresponding obligations and controls.

### 6.4. Having Backups Does Not Prove Recoverability

- **RPO — Recovery Point Objective:** acceptable data loss limit, usually expressed as the time interval between the recovered data point and the incident.
- **RTO — Recovery Time Objective:** target time to restore a service or function within a defined scope.

Illustrative example: 15-minute RPO and 2-hour RTO. A requirement using these two values must specify the incident type, applicable data and functions, start/end measurement milestones, and dependencies.

“Nightly backup” is a control decision. That control alone cannot satisfy a 15-minute RPO. Even with a suitable backup schedule, one must still verify the ability to read copies, access keys, restore data, and bring required functions back online.

## 7. Linking Requirements to Architecture and Test Criteria

A traceability table helps avoid two gaps: a requirement with no implementing control, and an installed control whose obligation is unclear.

| Risk ID | Requirement ID | Control / enforcement point | Expected evidence |
| --- | --- | --- | --- |
| R-ORD-01: unauthorized order read | SR-ORD-01 | Check principal, tenant, and read permission in the order service | Test results for allow and deny cases |
| R-AUD-01: untraceable permission changes | SR-AUD-01 | Emit audit event on grant/revoke permission operations | Sample events and required-field validation results |
| R-REC-01: data loss after incident | SR-REC-01 | Backups and recovery within defined incident scope | Recovery report with actual measured RPO/RTO |

The IDs in the table are illustrative. In a project, link them to real requirement and risk descriptions.

### 7.1. Requirements Must Be Allocated to Enforcement Components

For SR-ORD-01, it must be clear which component:

- Authenticates the principal.
- Verifies the principal’s tenant and permissions.
- Blocks data return when no allow decision exists.
- Enforces the policy for queries, caches, and export files if in scope.

If every component assumes another component already checked permissions, the requirement may end up enforced nowhere.

Conversely, if there are multiple layers of defense, identify which layer holds primary responsibility and which layers are supplementary. Having many controls does not mean obligations are clear or layers are independent.

### 7.2. Acceptance Criteria Determine Which Evidence to Collect

| Question to answer | Appropriate evidence |
| --- | --- |
| Does the policy cover the right principals and assets? | Review of requirements, permission matrix, and access flow model |
| Does the source code enforce decisions in the right place? | Design and code review at data return or operation execution points |
| Does the system actually deny unauthorized access? | Integration or behavioral tests in an appropriate environment |
| Does the control work under failure conditions? | Results of testing defined error conditions |
| Does recoverability meet targets? | Recovery drill results and measurements |

No single type of evidence replaces all others. A screenshot showing authorization enabled does not prove no bypass path exists. A scan report with zero findings also does not prove every requirement is met.

## 8. Tracking Requirement Status and Control Status Separately

The following statuses answer different questions:

- **Requirement specified:** obligations and acceptance criteria are clearly documented.
- **Control selected:** an approach to meet it is chosen along with scope and assumptions.
- **Control implemented:** the mechanism or procedure exists.
- **Requirement verified:** evidence matching the acceptance criteria has been collected.
- **Operating effectively:** evidence shows the control continues to work under live conditions.

For example, the application integrated an identity provider, yet a legacy admin path still does not require MFA. In that case, a control has been implemented, while the MFA requirement for all admin paths in scope has not yet been proven met.

Nor should one conclude “tested once” means “will always pass.” Changes to configuration, permissions, architecture, or operations can render a control ineffective. Evidence must be tied to the version and verification context.

## 9. Handling Cases Where a Control Does Not Meet the Requirement

Suppose a requirement states that revoked admin permissions must expire within 60 seconds after the revocation operation is recorded successfully. The design uses only self-contained tokens valid for 60 minutes, and the system does not check revocation status during that interval.

In that case, merely reducing permissions in the database may not satisfy the requirement. The actual permission enforcement path must be evaluated.

There are three ways to handle this:

1. **Add or modify controls:** check current permission status appropriately, support revocation, or adjust session design.
2. **Clarify or revise the requirement with justification:** if measurement start points, operation scope, or assumptions are ambiguous, update them through an authorized owner and assess impact.
3. **Record an exception and accept risk:** if it cannot be met yet, an authorized decision-maker must define scope, duration, and compensating controls if any.

Do not rewrite a requirement to match a tool just to mark it passed. A compensating control such as alerting on post-revocation actions is also not automatically equivalent to blocking the action; residual risk must be evaluated.

Risk acceptance is a governance decision. It does not make system behavior satisfy the original requirement on its own.

## 10. Common Confusions and How to Fix Them

| Phrasing or conclusion | Problem | How to improve |
| --- | --- | --- |
| “The system must have good security” | Unknown obligations, scope, and sign-off conditions | Break into requirements by asset, action, and threat scenario |
| “Used JWT, so authentication and authorization requirements are met” | Conflates technology, authentication mechanism, and permission policy into one conclusion | Specify identity verification and permission decisions per action |
| “Hiding the delete button is authorization” | UI does not control direct API calls | Server enforces delete permission before modifying data |
| “HTTPS is enabled, so data is safe” | Transmission hops, stored data, and data read permissions are unaddressed | Write requirements by scope to protect, select controls per scope |
| “Encrypt with algorithm X” is a complete requirement | May miss target data, key management, and decryption permissions | Add scope, constraint source, operational conditions, and evidence |
| “Installed a logging tool, so audit is satisfied” | Unknown whether events, fields, and retrieval capability are sufficient | Check obligations for events, data, read access, and retention |
| “Has a backup schedule, so recovery requirement is met” | Execution schedule does not prove successful restoration | Test recovery and measure outcomes by scenario with RPO/RTO |
| “Has authorization tests, so the system is always right” | Evidence is bounded by tested scope, data, and version | Link tests to requirements and add appropriate evidence on change |

## 11. Applying the Distinction in the Development Lifecycle

### During Analysis

Start from assets, business flows, trust boundaries, and threat scenarios. Turn risks to be addressed into concrete obligations, agreeing on principals and acceptance criteria.

For example, turn “users swap IDs to read other orders” into a requirement on object- and tenant-level read permissions. Do not stop at putting the name of an authorization library into the backlog.

### During Design

Select controls based on obligations, architecture, and existing constraints. Document enforcement points, trusted data, dependencies, and error behavior.

For example, if permissions are decided at the service layer, ensure all data-returning paths in scope actually pass through that decision.

### During Implementation and Verification

Link implementation tasks to requirement IDs. Test allowed behavior, denied behavior, boundary cases, and relevant failure conditions. Collect evidence matching agreed criteria.

Do not use “installation succeeded” as sign-off for a behavioral requirement.

### During Operations and Change

Monitor control effectiveness, handle permission and configuration changes, and re-verify affected obligations.

For example, adding an order export feature can open a new data read path. The tenant isolation requirement remains, yet implementation scope and verification must be updated for the export path.

## 12. Self-Check Exercises

### Exercise 1: Classify by Primary Role

Classify the following sentences by their primary role:

1. “Customers must not read other customers’ orders.”
2. “Add tenant and owner conditions to the order read query.”
3. “Shipping data leakage impacts customers.”
4. “Test that A reading B’s order is denied.”
5. “Administrative accounts must use MFA before entering the admin portal.”

**Suggested answers:**

1. An authorization requirement; needs additional scope and policy details if the system has delegated roles.
2. A control and implementation decision; effectiveness depends on parameter provenance and path coverage.
3. A risk impact description; not yet a concrete obligation.
4. A verification check; also needs response body inspection and valid-access testing.
5. A requirement mandating a specific control. Access paths, recovery, and exceptions must still be clarified.

### Exercise 2: Rewrite a Vague Sentence

Initial sentence:

> “There must be security logging.”

A clearer phrasing:

> Every grant or revocation of administrative permission must generate an audit event containing the acting principal ID, target ID, change type, timestamp, outcome, and correlation ID. The event must not contain passwords or access tokens.

**Candidate controls:** emit structured events at permission change points, allowlist a defined set of fields, and restrict write/read access to the audit store.

**Initial acceptance criteria:** perform permission grant and revocation; verify corresponding events, required fields, and secret exclusion.

The specification still needs event appearance latency, write-failure handling, retrieval permissions, integrity protection, and context-based retention period. Recognizing these gaps helps separate requirements needing refinement from chosen tools.

### Exercise 3: Evaluate a Solution

A team says: “HTTPS and MFA are enabled, so customers cannot read other people’s orders.”

**Evaluation:** these two controls do not justify that conclusion. An order read permission requirement and controls enforcing the relationship between principal and order are needed. Appropriate evidence includes testing valid access, wrong owner, wrong tenant, and all read paths in scope.

## 13. Quick Review Questions While Working

When encountering a security statement, ask in order:

1. Is this an objective, obligation, control, implementation detail, or evidence?
2. Which asset does it protect against which scenario?
3. Are the scope, principals, and conditions clear?
4. If it is a requirement, what observable result determines pass or fail?
5. If it is a control, which part of which requirement does it fulfill, where, and what does it depend on?
6. Have both allowed and prohibited behaviors been tested?
7. When a control fails or architecture changes, which obligations might no longer be met?

Clear requirements help the team choose and evaluate controls. Appropriate controls turn requirements into concrete protective behavior. Linking both to risks, architecture, and evidence makes security decisions explainable, verifiable, and updatable throughout the development lifecycle.
