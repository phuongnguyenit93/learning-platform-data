# Scoping Security Testing from Assets and Threats

Within the validation testing strategy (**VALIDATION_TESTING_STRATEGY**), security testing scope should start from what the system must protect and the ways those assets can be compromised. Simply listing tools or running a generic security scan across the whole application can cause the team to miss critical assets, test the wrong boundaries, or spend significant effort on low-impact issues.

An asset- and threat-based approach helps the team answer three questions: **what needs to be protected, who or what can cause harm, and what evidence demonstrates that protections work?** From there, the team identifies components, data flows, interfaces, configurations, and scenarios to test—while clearly documenting exclusions and residual risks.

## 1. Starting from Assets to Protect

### 1.1. What Is an Asset?

An *asset* is data, a capability, a component, or a resource of value to the organization, users, or system operation. Assets are not only confidential information. A feature or service can be an asset because its integrity and availability are critical.

Common asset categories:

| Asset category | Examples | Security properties of concern |
|---|---|---|
| Personal data | Names, addresses, phone numbers, user profiles. | Confidentiality, appropriate access control, compliant retention and deletion. |
| Financial data | Orders, transactions, balances, invoices, permitted stored payment info. | Confidentiality and integrity; change traceability. |
| Credentials | Hashed passwords, tokens, API keys, certificates, encryption keys. | Confidentiality, lifecycle, revocability, and protection against unauthorized use. |
| Business data | Pricing, inventory, ownership, order statuses, product configuration. | Integrity, consistency, and role-appropriate access. |
| Identities and permissions | Accounts, roles, groups, access policies, login sessions. | Authentication, authorization, session control, and auditability. |
| Services and workflows | Login, checkout, search, order processing, notifications. | Integrity, availability, abuse resistance, and recoverability. |
| Infrastructure and configuration | Databases, buckets, networks, pipelines, container images, cloud config. | Access control, secure configuration, integrity, and observability. |
| Operational assets | Logs, traces, backups, recovery keys, admin tools. | Confidentiality, integrity, retention period, and access rights. |

A single asset may reside in multiple locations. Payment data can appear in requests, queues, logs, databases, and backups. When scoping, trace the full data lifecycle rather than merely listing table or screen names.

### 1.2. Assessing Value and Sensitivity

Not every asset needs the same level of protection. Evaluate:

- **Confidentiality:** consequences if an unauthorized party views the asset.
- **Integrity:** consequences if the asset is altered, deleted, forged, or processed incorrectly.
- **Availability:** consequences if the asset or service cannot be used.
- **Traceability and accountability:** ability to determine who performed an action and when.
- **Legal and contractual obligations:** privacy, retention, data residency, or industry standard requirements.
- **Blast radius:** number of users, transactions, systems, or units affected.

Classifications such as public, internal, sensitive, and restricted can be used. The organization must agree on what each level means and how it is handled. Do not put real secrets or personal data into scope documents; record only asset categories, owners, and storage locations.

### 1.3. Identifying Owners and Storage Locations

Each critical asset should have an accountable person or role. Asset owners help validate value, sensitivity, legitimate access rights, and consequences of compromise.

Record:

- Asset name and description.
- Business or technical owner.
- Origin and storage locations.
- Components that read, write, transmit, or process the asset.
- Permitted user groups and services.
- Retention period and deletion or revocation mechanisms.
- Environments and replicas containing the asset.

An asset inventory can be built alongside architecture and data-flow diagrams. Without knowing where data travels, security testing scope can easily overlook logs, caches, backups, or integrated services.

## 2. Identifying Threats and Threat Actors

### 2.1. What Is a Threat?

A *threat* is a situation or action capable of harming an asset. Threats can come from external attackers, legitimate users abusing permissions, insiders, compromised services, or operational mistakes.

Examples:

- A user accesses another account's profile.
- An attacker steals a token and hijacks a login session.
- A user alters price or quantity in a request to create an invalid order.
- A service accepts forged messages from an unauthenticated source.
- Secrets are written into logs or included in build artifacts.
- A service is overwhelmed by automated requests or resource-heavy operations.
- Overly broad service account permissions allow a breach to spread to other systems.

Distinguish the related concepts:

| Concept | Meaning | Example |
|---|---|---|
| Asset | What needs protection. | Customer profile and address. |
| Threat actor | Person or system capable of causing an event. | Another user, compromised account, external service. |
| Threat | Potential harmful action or situation. | Reading a profile without ownership rights. |
| Vulnerability | Flaw or gap that can be exploited. | API checks login status without checking profile ownership. |
| Risk | Likelihood and impact when a threat exploits a vulnerability in a specific context. | Personal data could be exposed to other users. |
| Security control | Measure reducing likelihood or impact. | Server-side authorization check, access logs, anomaly alerts. |

A threat can exist even before a specific vulnerability is known. Security testing aims to uncover vulnerabilities, assess control effectiveness, and gather evidence on residual risk.

### 2.2. Identifying Actors and Their Capabilities

Do not assume all actors have the same permissions and skills. Describe the context:

- Which entry points can unauthenticated users reach?
- Can logged-in users alter identifiers or parameters to access other data?
- Can low-privilege users invoke administrative functions directly?
- Which data can support staff view, and is a reason for access required?
- Which APIs or resources can service accounts call?
- Can external services send untrusted data into the system?
- If a token, workstation, or service is compromised, how far can the impact spread?

Actor capabilities can be grouped simply: unauthenticated, standard account, privileged role, internal access, or service-level permission. Classification helps craft test cases matching each trust boundary.

### 2.3. Writing Concrete Threat Scenarios

A threat scenario should specify:

**Actor + target asset + entry point or condition + action + consequence.**

Example:

"A logged-in user modifies `orderId` in an order lookup request; if the API only validates the session without checking ownership, the user can read order details belonging to another account."

This description directly suggests concrete checks: authentication, object ownership, rejection responses, no data leakage, and appropriate access-event logging.

Avoid vague risks like "could be hacked" or "weak security." The more concrete the description, the easier it is to identify entry points, test conditions, and required evidence.

## 3. Mapping Assets, Data Flows, and Trust Boundaries

### 3.1. Tracing Data End to End

Start from how an asset is created, received, processed, stored, shared, backed up, and deleted. At each step, record the participating components and required permissions.

For example, customer profile data may flow through:

1. Browser sends a request to the API gateway.
2. Gateway validates the token and routes the request to the profile service.
3. Profile service checks ownership.
4. Service reads from the database and cache.
5. Result is returned to the browser.
6. Certain access events are written to the logging system.

Each step introduces a specific kind of risk: forged requests, gateway misconfiguration, missing authorization checks, cache serving another user's data, responses leaking sensitive fields, or logs storing unnecessary information.

### 3.2. Identifying Trust Boundaries

A *trust boundary* is where data, identity, or authority crosses from a zone of one trust level into another. Common boundaries:

- Browser or mobile app to backend.
- Internet to internal network or cloud network.
- API gateway to internal services.
- Services to databases, caches, or message brokers.
- Internal systems to external providers.
- Build pipelines to registries and deployment environments.
- Regular user accounts to administrative functions.
- Input imported from external files, webhooks, or messages into the system.

At each boundary, ask whether data is authenticated, validated, normalized, authorized, and logged appropriately. Do not assume an internal service is inherently trustworthy merely because it sits on a private network.

### 3.3. Identifying the Attack Surface

The *attack surface* is the set of points through which an actor can interact with or influence the system. It can include:

- HTTP, RPC, GraphQL endpoints, or admin interfaces.
- Forms, query parameters, headers, cookies, and file uploads.
- Webhooks, queues, event consumers, and schedulers.
- Login, password recovery, token issuance, and role-change functions.
- Data stores, buckets, caches, backups, and admin tools.
- Network configs, service ports, DNS, TLS, and certificates.
- CI/CD pipelines, dependencies, package registries, and container images.
- Logs, dashboards, tracing, and alerting systems.

The attack surface changes with versions and configuration. An endpoint disabled in one environment might remain open in another; a feature flag may expose new code paths. Identify the exact version, environment, and configuration state under evaluation.

## 4. Using Threat Modeling to Discover Test Scenarios

*Threat modeling* is a structured analysis to identify assets, actors, entry points, trust boundaries, threats, and needed controls. It helps teams select testing scope based on how the system can be abused.

### 4.1. Using STRIDE as a Prompting Framework

STRIDE is a common threat categorization. It can be applied to review each component or data flow:

| Category | Meaning | Application example |
|---|---|---|
| Spoofing | Impersonating a user, service, or sender. | Forged token or webhook accepted. |
| Tampering | Unauthorized modification of data or messages. | Altering order price or event payload. |
| Repudiation | Lack of evidence to determine who performed an action. | No audit log for admin role changes. |
| Information Disclosure | Data exposed to unauthorized parties. | API returns profile info of another account. |
| Denial of Service | Preventing valid requests from being served. | Resource-heavy endpoint called repeatedly. |
| Elevation of Privilege | Actor gains higher privileges than granted. | Standard user calls an admin API. |

STRIDE is a prompting checklist for asking questions, not a mandatory test suite or proof that all threats are covered. A single flow may span multiple threat categories and require domain-specific business scenarios.

### 4.2. Building Misuse Cases and Abuse Cases

Use cases describe valid behavior. Misuse cases or abuse cases describe how an actor might misuse a feature or exceed granted permissions.

Example for a shipping address update feature:

- **Use case:** the order owner updates the address before dispatch.
- **Abuse case:** another user changes `orderId` to edit the address of an order they do not own.
- **Abuse case:** a user sends repeated requests or modifies order status after the order has shipped.
- **Abuse case:** a request includes a read-only field that the server still accepts and updates.

Each abuse case must become an observable test condition—such as request rejection, unchanged data, no side effects, and security-event logging where appropriate.

### 4.3. Using Data Flow Diagrams

A simple *data flow diagram* can depict:

- External actors.
- Processing steps or services.
- Data stores.
- Data flows and protocols.
- Trust boundaries.
- Sensitive assets crossing each step.

The diagram does not need to cover the entire architecture. It only needs enough detail for the team to spot which data crosses which boundaries and where security controls require verification.

## 5. Prioritizing Threats and Selecting Test Scope

### 5.1. Assessing Likelihood and Impact

A qualitative scale can be used for prioritization:

| Level | Likelihood | Impact |
|---|---|---|
| 1 – Low | Conditions hard to meet, few entry points, or strong controls exist. | Limited impact, easy to detect and recover. |
| 2 – Medium | Realistic conditions exist, but require specific steps or privileges. | A group of users or features is affected. |
| 3 – High | Common entry point or signs of weak controls. | May expose sensitive data, alter transactions, or disrupt critical functions. |
| 4 – Very High | Easy to exploit or already showing signs of abuse. | May cause data loss, takeover, financial harm, or widespread disruption. |

A simple model can multiply likelihood by impact. However, scores only support discussion. Risks involving personal data, money, admin privileges, or transaction integrity may require high priority even when likelihood is uncertain.

### 5.2. Considering Detectability and Blast Radius

Beyond likelihood and impact, consider:

- Can anomalous behavior be detected via logs or alerts?
- How many assets can a single compromised account access?
- How many flows can a flaw in a shared service affect?
- Can tokens, keys, or permissions be revoked quickly?
- Have backups and recovery capabilities been tested?
- Can an incident spread from a test environment to other environments?

A weakness in a broadly privileged service account can have a much larger blast radius than a bug affecting a single screen.

### 5.3. Selecting Tests by Threat

| Threat | Potentially appropriate tests |
|---|---|
| Unauthorized resource access | API authorization tests, role-based and object-ownership checks. |
| Identity or token spoofing | Authentication, signature, expiration, revocation, and session-config checks. |
| Data or transaction tampering | Server-side validation, integrity, transaction, and audit-trail checks. |
| Information disclosure | Response, log, cache, file export, and data-authorization checks. |
| Injection or unsafe input handling | Code review, SAST, DAST, and boundary input validation checks. |
| Resource abuse | Rate limit, quota, size limit, timeout, and load checks. |
| File or upload abuse | File type, size, storage location, access control, and content-handling checks. |
| Exposed secrets | Secret scanning, configuration, access rights, and key-revocation process checks. |
| Dependency or build risks | Dependency scanning, provenance, signature, and build pipeline checks. |
| Lack of traceability | Audit log, required fields, log access rights, and event correlation checks. |

A single threat may require multiple testing layers. For instance, unauthorized access should be tested in policy unit tests, API tests at service boundaries, and configuration checks at the gateway if the gateway participates in enforcement.

## 6. Defining In-Scope and Out-of-Scope Boundaries

### 6.1. Stating What Is Included

Scope should list the assets, components, interfaces, and scenarios to be tested. Record:

- Assets and sensitivity levels.
- Relevant services, APIs, admin UIs, and data flows.
- Trust boundaries and attack surface.
- Roles and actor types simulated.
- Priority threats and abuse cases.
- Security controls to verify.
- Environment, version, and configuration.
- Test types and evidence to collect.

Do not simply write "test security of the entire system." That statement identifies no assets, environments, roles, or criteria.

### 6.2. Stating Exclusions and Rationale

Some areas may go untested due to lack of permission, unsuitable environments, third-party dependencies, or time limits. Exclusions must include impact and follow-up plans.

Examples:

| Exclusion | Reason | Residual risk and action |
|---|---|---|
| Production payment system | Live financial transactions are not permitted in testing. | Use sandbox; note lack of production evidence and verify via controlled deployment process. |
| Provider infrastructure | Outside direct testing authority. | Review security documentation, contracts, and independent attestations; record remaining dependency. |
| Disruptive load testing | Shared environment prohibits heavy load. | Use dedicated environment and obtain scope approval before running. |
| Deprecated legacy component | Outside current platform support matrix. | Explicitly state excluded items and remaining affected users if any. |

Never label an excluded area as "no risk" simply because it sits out of scope. An exclusion is an evidence limitation and must be reviewed by an authorized decision maker when impact is significant.

### 6.3. Distinguishing Technical Scope from Authorized Scope

Desired technical scope must stay within authorized execution scope. Security testing can affect data or availability, so clearly establish allowed systems, environments, timeframes, accounts, and test activities.

For potentially disruptive tests, agree beforehand on:

- Permitted target systems and addresses.
- Environment and execution window.
- Test accounts, roles, and test data.
- Allowed test techniques and load limits.
- Incident escalation contacts.
- Stop and recovery conditions.

Do not include third-party systems or assets in scope just because they appear in dependency diagrams. Obtain proper permission and agreements before testing.

## 7. Mapping Assets and Threats into a Test Plan

A solid plan connects the chain:

**Asset → Threat → Weakness or Control → Test Scenario → Evidence → Residual Risk.**

Examples:

| Asset | Threat | Control to verify | Test scenario | Evidence |
|---|---|---|---|---|
| Customer profile | User reads another user's profile. | Server-side ownership check. | Call API using account A with profile ID of B. | Request rejected; no sensitive data returned; appropriate log recorded. |
| Order | User alters price or status without authorization. | Price and status determined server-side. | Send request containing uneditable price or status fields. | Values remain unchanged; response and audit log are valid. |
| Access token | Expired or revoked token is still accepted. | Signature, expiry, and revocation verification. | Use an expired or revoked token in the test environment. | Request rejected per contract; no side effects occur. |
| Service secret | Key written to logs or artifacts. | Secret management and log filtering. | Check pipelines, configs, and logs using identifiable test tokens. | No secrets found in artifacts/logs; access rights restricted. |
| Payment service | Forged or replayed callback. | Signature check, idempotency, and transaction state check. | Send test callback with invalid signature and duplicate callback. | Invalid callback rejected; valid duplicate causes no double processing. |

This matrix shows why each test exists. If a critical asset has no corresponding threat or control, check whether analysis missed something or if the asset is genuinely out of scope.

## 8. Choosing Security Testing Methods

No single tool covers every threat. Choose methods based on asset type, entry points, boundaries, and development phase.

### 8.1. Source Code and Configuration Checks

- **SAST:** analyzes source code or bytecode for security flaw patterns.
- **Secret scanning:** finds keys, tokens, or credentials committed to code and repository history.
- **Dependency scanning:** identifies libraries with known vulnerabilities or risky versions.
- **IaC scanning:** reviews infrastructure-as-code configs, permissions, networks, and resources.
- **Security code review:** inspects authentication, authorization, validation, error handling, and data handling.

Automated tools can produce false positives or miss logic flaws. Findings must be verified against context, versions, and real exploitability.

### 8.2. Running Application Checks

- **DAST:** tests running applications from outside to detect issues at reachable entry points.
- **API security testing:** verifies authentication, authorization, validation, rate limits, and error handling at endpoints.
- **Deployment configuration checks:** verify TLS, headers, service permissions, network policies, and default settings.
- **Session checks:** verify cookies, timeouts, logout, revocation, and token lifecycle.
- **File and data checks:** verify uploads, downloads, exports, and resource access permissions.

DAST does not replace business-logic review or source code inspection. It only observes reachable behavior under provided conditions and accounts.

### 8.3. Penetration Testing and Deep Assessments

*Penetration testing* evaluates the exploitability of weaknesses within an approved scope and conditions. This activity is valuable for critical assets, complex flows, or ahead of major releases.

Scope should state targets, environments, privileges, test types, impact limits, stop rules, and reporting format. Penetration testing provides point-in-time evidence; it does not prove a system is vulnerability-free and does not replace continuous lifecycle checks.

### 8.4. Operational and Detection Checks

Security is not just prevention. Teams also need to verify that the system detects and responds to anomalous behavior:

- Audit logs record sensitive actions.
- Alerts trigger when anomalous indicators appear.
- Logs do not expose unnecessary confidential data.
- Events can be linked via traces or correlation IDs.
- Token or key revocation procedures work in practice.
- Backups and restores are tested per requirements.
- On-call owners receive alerts and know how to respond.

A control without operational evidence or monitoring may not deliver the expected protection.

## 9. Example: Scoping Security for an E-Commerce Application

Suppose an application has customer accounts, product catalogs, carts, orders, payments, and an admin portal. The team needs to scope testing for a release adding a new payment flow.

### 9.1. Asset Inventory

| Asset | Owner | Sensitivity | Where processed |
|---|---|---|---|
| Customer profiles and addresses | Product/data owner | Sensitive | Profile service, database, cache |
| Orders and totals | Order service owner | Internal/sensitive | Checkout API, order database |
| Integration tokens and keys | Security/platform owner | Restricted | Secret store, runtime, CI/CD |
| Transaction states | Payment service owner | Sensitive | Payment service, database, callback handler |
| Admin privileges | Application owner | Restricted | Identity provider, admin API |
| Logs and audit events | Operations/security owner | Internal, may contain sensitive data | Logging platform, audit store |

### 9.2. Priority Threat Scenarios

- User alters order ID to view another account's order.
- User submits client-supplied price or order status to alter payment outcome.
- Exposed token remains usable after user logout.
- Forged or replayed callback alters transaction status.
- Support account can view excessive customer data.
- API key appears in logs or build artifacts.
- Search or fee-calculation endpoint is abused to exhaust resources.

### 9.3. Proposed Test Scope

| Component | Assets and threats | Tests to perform |
|---|---|---|
| Identity and sessions | Forged, expired, or unrevoked tokens. | Verify signatures, expiration, logout, and token revocation. |
| Profile API | Reading or modifying another user's profile. | Test ownership enforcement across multiple accounts and roles. |
| Checkout API | Unauthorized price, quantity, or status modification. | Verify server-side validation, permissions, and transaction integrity. |
| Payment callback | Forged or duplicate callbacks. | Verify signature checks, idempotency, and terminal states. |
| Admin API | Privilege escalation or excessive access. | Test roles, per-function permissions, and audit logs. |
| CI/CD and secret store | Exposed integration keys. | Secret scanning, permission checks, and verifying no secrets in artifacts. |
| Logging platform | Exposure of personal data or tokens. | Check masking, log access rights, and logged fields. |

### 9.4. Boundaries and Exclusions

Scope can include release APIs and services on staging, the payment sandbox, test accounts with customer and admin roles, and corresponding deployment configs.

Internal payment-provider infrastructure and live production financial transactions can be excluded. These must be documented as evidence limitations. The team can review provider security docs, verify sandbox integration, and recommend controlled post-deploy checks per release procedures.

### 9.5. Completion Criteria

- Critical assets have assigned owners and sensitivity levels.
- Relevant data flows and trust boundaries are mapped.
- Priority threats are translated into test scenarios.
- Authentication, authorization, integrity, secrecy, and audit controls are verified.
- Failures and findings are triaged and tied to impact severity.
- Exclusions and residual risks are recorded.
- Authorized decision makers review unresolved risks prior to release decisions.

## 10. Security Testing Scope Template

Use the following template for planning and alignment with asset owners, development, operations, and security.

~~~text
System / Release Name:
Version, Environment, and Configuration:
Testing Objective:

Assets to Protect:
- Name and Description:
- Owner:
- Sensitivity / Value Level:
- Storage and Processing Locations:
- Properties to Protect (Confidentiality / Integrity / Availability):

Actors and Threats:
- Actor:
- Capabilities / Current Privileges:
- Target Asset:
- Entry Points and Conditions:
- Possible Actions:
- Consequences:

Data Flows and Trust Boundaries:
Attack Surface:
Security Controls to Verify:

Test Scenarios:
- Initial Conditions:
- Test Roles / Accounts:
- Actions:
- Expected Outcomes:
- Evidence to Retain:

In Scope:
Out of Scope and Rationale:
Environment / Dependency Limitations:
Rules of Engagement and Stop Conditions:

Priority and Assessment Basis:
Owner:
Open Bugs and Findings:
Residual Risk:
Decision / Risk Acceptor (if any):
Next Review Date:
~~~

For small changes, the template can be condensed. For systems with many assets and boundaries, maintain separate asset inventories, data-flow diagrams, and scenario catalogs linked to the test plan.

## 11. Reporting Findings and Managing Residual Risk

A security finding must contain enough detail for recipients to understand impact and re-verify. Reports should include:

- Affected assets and components.
- Threat or plausible scenario.
- Conditions and roles required to reproduce.
- Evidence collected in an authorized environment.
- Impact on confidentiality, integrity, availability, or related obligations.
- Priority level and assessment basis.
- Remediation or mitigation steps.
- Assignee and due date.
- Re-test results after fixing.

Do not report merely tool names and alert counts. Validate findings in system context, dismiss false positives with justification, and preserve untested limitations.

Residual risk must be documented explicitly when a threat cannot be eliminated or part of the scope is excluded. Authorized owners must understand which assets are affected, potential consequences, existing mitigations, and re-evaluation triggers. Testers may offer recommendations, not accept risk beyond their authority.

## 12. Maintaining Security Scope as the System Evolves

Update the asset inventory and threat model when:

- Adding APIs, webhooks, workers, or admin UIs.
- Changing data flows, schemas, or storage locations.
- Adding new roles, permissions, or providers.
- Changing authentication, sessions, tokens, or encryption mechanisms.
- Modifying infrastructure, networking, cloud policies, or pipelines.
- Discovering security bugs or real incidents.
- Changing data classifications or compliance obligations.

After each change, inspect new assets, new entry points, new boundaries, and emerging threat scenarios. A full model rewrite is unnecessary for minor changes; update the affected parts and determine which prior evidence remains valid.

Discovered security bugs should become appropriate regression tests. For example, if a cross-account access flaw occurred, maintain API ownership tests and re-check related flows whenever identifier structures or authorization logic change.

## 13. Common Mistakes

- **Starting from tools:** running scanners before knowing assets and risks generates noisy alerts while missing critical flows.
- **Treating only secret data as assets:** transaction states, admin privileges, and availability also require protection.
- **Describing threats too vaguely:** "can be hacked" specifies no actor, entry point, or consequence.
- **Ignoring trust boundaries:** internal services, webhooks, queues, and pipelines can also be entry points.
- **Testing only login:** authenticated users may still access unauthorized resources or functions.
- **Testing only happy paths:** also verify rejection behavior and lack of side effects when permissions or inputs are invalid.
- **Equating scanner alerts with confirmed vulnerabilities:** findings must be validated in context.
- **Overlooking logs, backups, and pipelines:** these locations often hold high-value data or privileges.
- **Omitting exclusions:** readers may falsely assume the entire system was evaluated.
- **Not updating after changes:** the attack surface shifts even when main features remain unchanged.

## 14. Pre-Lock Review Checklist

- [ ] Critical assets are listed with owners and sensitivity levels.
- [ ] Data lifecycle and storage, processing, and transit locations are identified.
- [ ] Actors, privileges, and capabilities are described.
- [ ] Threats are written as concrete scenarios with asset, entry point, and consequence.
- [ ] Trust boundaries and attack surface are mapped.
- [ ] Security controls are linked to scenarios requiring verification.
- [ ] Prioritization reflects likelihood, impact, and blast radius.
- [ ] Test methods fit asset types and threats.
- [ ] Inclusions, exclusions, and environment limitations are explicitly recorded.
- [ ] Technical scope stays within authorized execution scope.
- [ ] Evidence, findings, and open bugs have assigned owners.
- [ ] Residual risks are reported and accepted at the proper authority level.
- [ ] A plan exists to update scope when architecture, data, or configuration changes.

## Conclusion

Security testing scope is well-grounded when it starts from assets to protect, traces data flows and trust boundaries, and identifies actors alongside plausible threat scenarios. Teams should map each scenario to appropriate controls and evidence, prioritize by consequence, clearly state inclusions and exclusions, and manage residual risks. This approach keeps testing focused on what holds value for the system and builds a clear foundation for release decisions.
