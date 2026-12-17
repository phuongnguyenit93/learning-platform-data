# Identifying Assets to Protect

In **Security by Design**, the first question of a secure design is not "which security tools should we turn on?" but **"what is the system protecting, for whom, and what are the consequences if it is compromised?"**. The answer determines the architectural scope, trust boundaries, access permissions, defense layers, and incident response plan right from the design phase.

An *asset* is any information, capability, component, or resource that has value to the organization or its users and needs protection. A database is an asset, but **the accuracy of account balances**, **transaction approval authority**, **session signing keys**, and **order recovery capability** are also assets. Listing only servers will miss many of the most important things.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify information assets, business assets, identities, secrets, and supporting components in an architecture.
2. Determine the owner, location, movement flows, lifecycle, and dependencies of each asset.
3. Assess the impact when the **Confidentiality**, **Integrity**, or **Availability** of an asset is compromised.
4. Prioritize which assets need protection first and translate the results into verifiable security design requirements.
5. Maintain the asset inventory as systems, vendors, or business processes change.

## 2. "Assets" Are Broader Than "Technical Components"

To find all assets, look from **business outcomes** down to the **data, permissions, and systems** supporting those outcomes.

| Asset Category | Examples | What Could Happen If Compromised? |
|---|---|---|
| Personal and customer data | User profiles, addresses, order history | Data exposure, privacy loss, complaints, or incident response obligations |
| Business data and state | Pricing, balances, payment status, inventory | Fraud, incorrect billing, unreconcilable orders |
| Secrets and cryptographic material | API keys, private keys, encryption keys, refresh tokens | Service spoofing, unauthorized access, data decryption |
| Identities and privileges | Admin accounts, service accounts, deployment permissions | Takeover of control or modification of operational rules |
| Critical functions and workflows | Order creation, refunds, approvals, service recovery | Workflow abuse, bypassing confirmation steps, business disruption |
| Platform and operational dependencies | DNS, IdP, message broker, KMS, databases, network infrastructure | Loss of ability to authenticate, process, or recover |
| Software supply chain | Source code, dependencies, builds, CI/CD pipelines, registries | Introducing malicious code or misconfigurations into production |
| Copies and derived data | Backups, logs, traces, export files, caches, analytics reports | Indirect leakage, flawed recovery, or loss of forensic evidence |

**Distinguish three concepts:**

- **Asset:** the thing to keep safe, e.g., "accuracy of payment status."
- **Where the asset is stored or processed:** the `payments` table, payment API, event queue, and backups.
- **Safeguards:** authorization, webhook signature verification, database transactions, monitoring, and restore testing.

An asset may appear in multiple places; a single technical component may hold multiple assets with different protection requirements.

## 3. Determining Protection Value Using CIA and Business Impact

The **CIA** triad is the starting point for describing what needs protection:

| Attribute | Design Question | Violation Example |
|---|---|---|
| **Confidentiality** | Who is allowed to read or infer this information? | User A reads User B's address |
| **Integrity** | Who is allowed to create, modify, or delete; which changes must be verified and traced? | An order is marked "paid" without valid confirmation |
| **Availability** | How available must the service or data be to sustain the business? | The ordering system goes down during peak hours |

Depending on the asset, you also need to consider **authenticity** (whether the sender is genuine), **traceability** (who did what), and **privacy** (collecting, using, and retaining data for proper purposes). For example, a payment webhook must ensure an **authentic sender** and **content integrity**, not merely use HTTPS.

### Assess Impact Before Assessing Likelihood of Attack

When detailed risk data is not yet available, a preliminary impact scale can be used:

- **High:** can cause financial loss, widespread exposure of sensitive data, privileged takeover, or stoppage of essential processes.
- **Medium:** disrupts part of a service, requires manual intervention, or affects a limited set of users.
- **Low:** minor impact, easily reversible, does not expose sensitive information or affect critical workflows.

Assess each CIA attribute separately. A public product price table may have **low confidentiality** but **high integrity**. An access signing key may have **critical confidentiality**, even though it is only a file of a few kilobytes. Data classification levels ("Public", "Internal", "Restricted"...) also **do not automatically equal** risk priority: business consequences and system dependencies must also be considered.

This is an **impact assessment**, not the final risk score. Subsequent risk analysis must also examine threat actors, attack paths, likelihood, and existing controls.

## 4. Process for Identifying Assets in a Design

### Step 1: Start from Business Processes and Valuable Actions

List the flows users or the organization need to perform: login, search, ordering, payment, refunds, report export, deploying a new release. For each flow, ask:

- What is the correct outcome? What state must not be altered without authorization?
- What information is collected, generated, shared, or deleted?
- Who is allowed to perform the action, and who is allowed to approve it?
- If the flow is stopped, spoofed, or altered, who is affected?

For example, in a "refund" feature, the assets are not only the transaction record, but also **approval authority**, **refund amount**, **uniqueness of the refund request**, and **reconciliation evidence**.

### Step 2: Trace Data Throughout Its Full Lifecycle

For each critical data type, identify where data is **created/collected → transmitted → processed → stored → copied/shared → backed up → retained or deleted**.

Do not overlook data appearing outside the primary database: payloads sent via queues, error logs, traces, caches, temporary files, manually exported CSVs, data on developer machines, and data in vendor systems. Data can also change sensitivity when combined with other data.

### Step 3: Find Identities, Permissions, and Trust Boundaries

Record users, administrators, internal services, background jobs, automated systems, and external vendors. Point out where data or commands **cross a trust boundary**: browser → API, service → service, internal system → third party, CI/CD account → production environment.

An "internal zone" does not make every request trustworthy. Every boundary crossing needs appropriate authentication, authorization, and data validation mechanisms. In particular, **the ability to issue commands or change configuration** is often an asset with greater impact than the server executing the commands itself.

### Step 4: Document Owners and Dependencies

Each important asset needs an **owner with business or system accountability**; there may also be separate operators and data stewards. Record storage locations, inbound/outbound flows, vendors, environments, versions or asset origins, and critical dependencies.

Ask in both directions: "What does this asset depend on?" and "If this asset fails, which flows are impacted?" For example, an IdP, DNS, or key management system can be a **common dependency** across many services even without directly storing customer data.

### Step 5: Prioritize and Propose Protection Requirements

Weigh CIA impact against user count, data volume, irreversibility, recoverability, blast radius, and privilege level. Prioritize identifying **crown jewels**: assets that, if compromised, cause severe damage or grant chained access to many other assets.

Turn each requirement into a verifiable decision: "Only the payment service may update payment status after verifying the event from the provider"; "signing keys may only be read by the service that needs them and must not appear in logs"; "backups must be restorable within the agreed recovery objectives."

### Step 6: Verify the Inventory and Maintain It When Architecture Changes

Cross-check owner interviews against architecture diagrams, API contracts, data schemas, cloud resource lists, IAM, secret stores, deployment pipelines, log flows, and third-party dependencies. Never infer "there is no asset" simply because an inventory tool has not detected it.

Re-review when adding features, endpoints, access permissions, data types, vendors, integration flows, or storage mechanisms; also update after incidents and periodic architecture reviews. The inventory is a **living document** with someone accountable for updating it.

## 5. End-to-End Example: Online Ordering System

Suppose a system has a customer browser, API, order service, database, payment provider, and admin system. To reduce the scope of sensitive data, the system only stores **a reference code or token issued by the payment provider**, rather than actively storing full card details.

```mermaid
flowchart LR
    U["Customer / browser"] -->|"Log in, create order"| API["API"]
    API --> ORD["Order service"]
    ORD <--> DB[("Orders DB")]
    ORD -->|"Create payment request"| PAY["Payment provider"]
    PAY -->|"Status webhook"| API
    ADM["Operations staff"] -->|"Admin privileges"| API
    ORD --> LOG["Logs / monitoring"]
    DB --> BAK["Backups"]
```

The diagram helps reveal at least three boundaries: **user device ↔ API**, **admin staff ↔ privileged functions**, and **our system ↔ payment provider**. Log and backup flows must also be inventoried because they may contain copies of data.

### Sample Asset Inventory

This is an illustrative example; owner names and impact levels must be confirmed with the actual business.

| ID | Asset to Protect | Owner | C / I / A | Key Concerns | Initial Design Requirements |
|---|---|---|---|---|---|
| A-01 | Contact info and order history | Product/Data team | High / High / Medium | Data exposure across customers | Object-level authorization checks, minimize returned fields and log content |
| A-02 | "Paid" status and amount | Payments team | Medium / High / High | Spoofed webhooks, duplicate processing, amount tampering | Verify event source, control state transitions, idempotent processing |
| A-03 | Session signing keys and service credentials | Security platform team | High / High / High | Session or service spoofing | Secret store, least privilege, rotation, no logging |
| A-04 | Refund/admin privileges | Business operations team | Medium / High / Medium | Privilege abuse, improper approvals | Role separation, strong authentication, action limits, and audit logging |
| A-05 | Ordering service during peak hours | Orders team | Low / High / High | Order outage, duplicate orders | Load limiting, recovery mechanisms, monitoring, and fail-secure handling |
| A-06 | Order database backups | Data operations team | High / High / High | Copy leakage, inability to restore | Encryption, permission separation, retention policies, restore drills |

In the table, **C / I / A** correspond to the impact on confidentiality, integrity, and availability if violated; these ratings are for reference within the example context only. In real implementations, you should add columns for **location/data flow, environment, information classification, dependencies, owner contact, review date, and control status**.

### From Inventory to Attack Scenario

Consider the event "payment provider reports success":

1. **Asset:** accuracy of payment status A-02.
2. **Boundary:** webhook enters the API from the external network.
3. **Threat:** an attacker sends a forged request or replays a valid event.
4. **Protection requirement:** verify signature/sender per provider guidance, match transaction ID and amount, verify allowed state transitions, and process idempotently so repeated events cause no side effects.
5. **Verification evidence:** tests sending invalid signatures, mismatched amounts, wrong transactions, and duplicate deliveries must all fail to illegally transition an unpaid order to "paid."

The key point is that security decisions stem from **the value of asset A-02**, after which controls are chosen to fit the boundaries and attack paths.

## 6. Connecting Assets to Secure Design Principles

Asset identification is the input for the core principles of the module:

| Principle | Question Derived from the Asset | Application |
|---|---|---|
| **Least privilege** | Who actually needs to read, modify, or use the asset? | A reporting service account only reads necessary fields and has no refund permissions |
| **Secure by default** | When permissions are unconfigured or conditions unverified, how should it behave? | Deny sensitive operations by default; do not make newly added data public |
| **Defense in depth** | If one layer is bypassed, can another layer still protect the asset? | Protect orders at the gateway, at the service layer, and at record-level authorization checks |
| **Fail securely** | If a supporting service fails, does the system accidentally grant access or confirm invalidly? | Never mark payment as successful when webhook verification fails |
| **Minimize attack surface** | Through which unnecessary interfaces is the asset exposed? | Remove redundant admin endpoints, restrict access to logs and backups |
| **Clear trust boundaries** | Which data and commands flow from less trusted zones into privileged zones? | Validate all inputs, authenticate service-to-service calls, separate admin channels |

A safeguard can protect multiple assets, but it can also create **new critical dependencies**. For example, when many services share a KMS or IdP, the KMS/IdP itself becomes an asset requiring protection and an appropriate recovery plan.

## 7. Common Pitfalls

1. **Inventorying only servers and databases:** overlooking transaction correctness, permissions, secret keys, background jobs, and approval workflows.
2. **Looking only at data in primary storage:** failing to assess logs, caches, exports, backups, analytics systems, and data passing through vendors.
3. **Confusing "public" with "unimportant":** a public pricing table still has very high integrity requirements.
4. **Having no accountable owner:** no one decides classification, retention periods, acceptable downtime, or exception handling.
5. **Trusting internal traffic by default:** a compromised service account or pipeline can become a pathway to crown-jewel assets.
6. **Prioritizing solely by data size:** a small signing key or deployment permission can cause greater impact than a large dataset.
7. **Creating the inventory only once:** new flows, new SaaS tools, new permissions, and new data copies quickly render the old model inaccurate.

## 8. Practice Exercise: Finding Assets Before Choosing Controls

A medical appointment booking system allows patients to book/cancel appointments, staff to adjust schedules, and a service to send notifications to patients. Data passes through a mobile app, an API, a database, and a notification provider.

**Tasks:**

1. Name at least **six assets**, including information, business state, identities, and operational capabilities.
2. For the three most critical assets, specify the owner, storage/transit points, one trust boundary, and CIA impact.
3. Choose one scenario, such as "a user modifies another person's appointment," and propose at least two testable protection requirements.
4. Identify one asset easily overlooked in logs, backups, or third-party systems.

**Reference hints:** assets may include patient profiles, appointment content/time, staff schedule-editing permissions, login sessions, data sent over notification channels, provider access keys, schedule availability, and backups. For modifying an appointment, you must authenticate the caller, check permission on the **specific target appointment**, record an audit trail of the change, and ensure denied operations do not alter data. These are examples only; specific protection requirements must align with actual data types and workflows.

## 9. Completion Criteria During Design Review

A team can consider the asset identification step sufficient to proceed to threat analysis when:

- Primary business flows and states that must be preserved are clearly stated.
- Important assets are not limited to a list of servers; data, identities, secrets, permissions, logs, backups, and deployment chains have been considered.
- Each crown-jewel asset has an owner, data locations/flows, relevant lifecycle or retention policies, and key dependencies.
- **C/I/A** impacts are documented separately and priorities have business justification.
- Trust boundary crossings and third-party integrations have been identified.
- Each crown-jewel asset has at least one verifiable protection requirement.
- There is a process to update the inventory when the architecture changes or after an incident.

**Conclusion:** Identifying assets to protect is the step that bridges **business value** with **secure architectural decisions**. Only when you know precisely which data, states, permissions, and capabilities are critical can the design team place trust boundaries in the right places and apply least privilege, secure by default, defense in depth, and fail-secure handling without compromising system safety.
