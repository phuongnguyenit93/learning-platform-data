# Identifying External Dependencies

## 1. Why Must External Dependencies Be Identified?

A service may enforce tight permission checks in its source code and still suffer a security incident if an identity provider issues inappropriate assertions, an updated library is swapped, a log store collects tokens, or a backup cannot be decrypted after an incident.

These components share one trait: the service relies on them to perform part of its functionality, maintain a protection property, or recover operations. Specifying security solely for the development team's API and database leaves many critical assumptions outside scope.

In the **Context and Scope** chapter, identifying external dependencies aims to answer:

- Which components, services, or organizations outside the chosen boundary does the system rely on?
- What data, credentials, and decision authority cross that boundary?
- What happens if a dependency fails to operate, returns incorrect data, changes, or is compromised?
- Which party is responsible for implementing and proving each security obligation?

The expected output is an **evidenced dependency catalog, interaction diagram, and security requirements linked to risks**. It is not merely a list of vendor names.

Scenarios, identifiers, and thresholds in this lesson are hypothetical examples for learning specification writing, not descriptions of an actually surveyed system.

## 2. What Is an External Dependency?

An **external dependency** is a component, service, data source, platform, or capability managed by another party that the system relies upon, lying outside the defined analysis boundary or control boundary.

“External” is relative to the boundary:

- An identity service managed by another team in the same company can be an external dependency of the invoice service.
- A rented cloud service may have configurations managed by the application team while the underlying infrastructure is managed by the provider.
- A library running inside the application process still has a supply source and update chain external to the team.
- A service within the same organization does not automatically become trusted for all data and all actions.

### 2.1. System Boundary and Trust Boundary

The **system boundary** identifies which components are treated as internal to the subject of analysis.

A **trust boundary** appears when data or decisions cross between domains with different assumptions, identities, permissions, or control mechanisms.

The two boundaries are related but do not always coincide. Inside a system there may still be multiple trust boundaries—for example, between a public request-intake tier and a tier processing sensitive data.

Network address should not be used as the sole criterion. “On the same private network” does not answer who operates the component, what permissions it holds, or how its data is validated.

### 2.2. Dependencies, Interacting Parties, and Threat Actors

Not every entity on a diagram is a dependency in the same sense.

| Entity | Appropriate Perspective |
| --- | --- |
| Identity provider | Dependency if the system relies on authentication results or verification keys from that party |
| Customer calling API | Interacting party; inbound requests must be validated |
| Attacker sending forged requests | Threat actor, not a service the system actively relies on |
| Payment provider sending webhooks | Both a business dependency and a source of inbound messages entering the system |
| Operations team using recovery tools | Operational dependency if recovery capability relies on that tool or capability |

An entity can hold multiple roles. What matters is stating clearly **what the system relies on that entity for**, rather than merely attaching a label.

### 2.3. Depending Does Not Mean Granting Unlimited Authority

If using an identity provider to confirm users, the system must still define which claims are accepted, for which application, and which business permissions the system decides itself.

Trusting a party to perform one task does not mean accepting all data or every request from that party. Specifications must express the specific scope of trust.

## 3. Choose the Boundary Before Building the Catalog

Suppose we are designing security for a **multi-tenant invoice service**. Each tenant is a customer organization with its own data scope and access permissions.

The service provides these functions:

- Users log in and read or approve invoices.
- Authorized users request payment.
- The system receives payment status notifications.
- The system sends notifications, records audit events, and supports recovery.

Analysis conventions in the example:

| Item | Inside Application Boundary | Outside Application Team's Management Boundary |
| --- | --- | --- |
| API code and business processing | Yes | No |
| Invoice read/approve authorization policies | Yes, enforced by application team | Identity source may belong to another team |
| Invoice data model and queries | Yes | Database platform may be operated by platform team |
| Payment outcomes | Application verifies and updates status | Provider executes transaction |
| Encrypting data with provisioned keys | Application invokes and controls usage scope | Key management service holds part of responsibility |
| Audit event recording and lookup | Application generates events with accurate content | Collection and storage platform may be managed by another team |

One component may need to be described from two angles. The database is a component of the application architecture, while database operational capability is a dependency on the platform team. Link both views to avoid recording two disconnected entries and dropping responsibilities in between.

### Illustrative Context Diagram

```mermaid
flowchart LR
    U[Users]
    I[Identity provider]
    P[Payment provider]
    N[Notification service]
    L[Audit store]
    K[Key management service]
    B[Backup and recovery service]

    subgraph APP[Invoice application boundary]
        A[API and business processing]
        D[Invoice data]
        A --> D
    end

    U -->|API requests| A
    I -->|Identity claims and verification keys| A
    A -->|Payment command| P
    P -->|Status webhook| A
    A -->|Notification send request| N
    A -->|Selected-field events| L
    A -->|Key usage request| K
    D -->|Backup data| B
    B -->|Recovery data| D
```

The diagram focuses on logical interactions. It does not yet fully represent credential issuance paths, DNS, time, networking, or the software supply chain. Those items must be added when identifying dependencies across operational phases.

## 4. Commonly Overlooked Dependency Categories

### 4.1. Runtime Serving Dependencies

| Category | Examples | Security Clarifications Needed |
| --- | --- | --- |
| Identity and authorization | Identity provider, policy decision service | Which assertions are trusted, usage scope, and revocation validity |
| Business | Payments, customer lookup, document signing | Which decisions are delegated, which data must be reconciled |
| Data and storage | Managed databases, object stores, queues | Access permissions, tenant isolation, retention, encryption |
| Communications | Email, SMS, push notifications | Outbound data, recipients, abuse prevention |
| Platform | DNS, network, clock, certificates, key management | Target identity, expiration, dependencies at startup or verification |
| Observability | Log collection, tracing, error monitoring | Sensitive data, retrieval permissions, integrity, and completeness |

The time platform can affect expiration checks and event ordering. DNS can affect connection destinations. There is no need for a separate entry for every detail, yet a foundational capability must be identified whenever it is a critical assumption of a security requirement.

### 4.2. Build and Release Dependencies

An application might never call a package repository while serving users, yet code running in production was built from that repository's contents.

Common dependencies:

- Source code repositories and code access-control platforms.
- Libraries, software packages, base images, and registries hosting them.
- Build tools, plugins, and steps in CI/CD workflows.
- Services signing or verifying release provenance.
- Artifact repositories used for deployment.

An **artifact** here is a deliverable produced for release, such as an application package or container image.

The risk is not only “unable to download a library,” but also “deploying content that does not match an approved source.” Therefore, a catalog listing only runtime APIs is insufficient when scope includes the development lifecycle.

### 4.3. Operational and Recovery Dependencies

A system may keep serving during a temporary outage of the backup store, yet cannot recover if it loses the primary data store.

Consider:

- Permissions and accounts used during incident response.
- Source of keys and secrets needed to read backups.
- DNS, identity, or infrastructure services needed during rebuild.
- Vendor support procedures and focal points.
- Storage locations for configurations and recovery runbooks.
- Alerting systems and responsible responders.

Dependencies appearing only during incidents still belong in security scope if objectives include recoverability.

### 4.4. Direct and Transitive Dependencies

**Direct:** the application calls a payment API.

**Transitive:** the payment SDK pulls in other libraries, or the provider uses a sub-processor to process data.

Not every transitive dependency can be surveyed to the very end. Define meaningful depth:

- Which dependencies can execute code or access secrets?
- Which dependencies receive sensitive data?
- Which dependencies can distort security or business decisions?
- Which dependencies create a common point of failure across multiple services?
- Which parts lack information and who is responsible for verifying them?

An unknown gap must be recorded as an unknown gap. Never turn missing information into an assumption that it is “already safe.”

## 5. Process for Identifying Dependencies by Business Flow and Lifecycle

### Step 1: Pick a Concrete Journey

For example: “user approves and pays an invoice.”

List assets to protect: invoice contents, approval permissions, payment commands, credentials, and audit trails. Ask questions from the moment the user starts until the final effect is recorded.

This identifies dependencies by actual role rather than only looking up product names in an infrastructure diagram.

### Step 2: Track Data and Decisions Across Each Step

At each step, determine:

- Who supplies the input?
- Which component verifies identity and permissions?
- Which data is sent out or stored outside the boundary?
- Which result is used to alter business state?
- Which secrets or keys are used?
- Which events are recorded for later reconciliation?

An external result might be merely reference data, or it might be used as evidence for a critical decision. The two roles require different levels of protection.

### Step 3: Find Both Outbound Connections and Inbound Interactions

Do not look solely for HTTP calls actively initiated by the application.

Examine webhooks, queue messages, imported files, sync schedules, admin tools, third-party JavaScript running in browsers, and data download links.

A payment webhook can create business impact even though the network connection is initiated by the provider. That is still an interaction with a critical external dependency.

### Step 4: Expand to Startup, Build, and Recovery

Ask further:

- When the application starts fresh, where must it read keys, secrets, or configuration from?
- During release, where do code and tools come from?
- When the identity verification component becomes unreachable, what changes?
- When recovering from backups, is an account or key required that was lost alongside the primary system?

A dependency not invoked frequently can still determine whether the system operates securely.

### Step 5: Separate Evidence from Assumptions

In a real project, evidence sources may include architecture documents, interface contracts, deployment configurations, dependency manifests, legitimately collected connection telemetry, and discussions with system owners.

These sources complement one another:

| Source | What It Can Show | Limitations |
| --- | --- | --- |
| Architecture diagrams | Intended components and primary flows | May omit recent integrations or operational paths |
| Configuration and integration code | Connection targets, libraries, usage patterns | May contain unused branches or differ across environments |
| Operational observation | Interactions that actually appeared during observation | May miss rare flows, recovery, or unactivated features |
| Contracts and focal points | Responsibilities, support capability, data obligations | Do not by themselves prove actual deployment complies |

The list above describes how to work when surveying a system. It does not mean a single source or a single observation suffices to conclude the catalog is complete.

### Step 6: Assign Owners and Prioritize Clarification

Every dependency needs someone who knows what it serves and someone accountable for tracking its corresponding obligations.

Prioritize clarifying dependencies that affect access permissions, money, sensitive data, code execution, keys, or recovery. Priority must reflect impact and likelihood in context, not merely how well-known or obscure a vendor is.

### Step 7: Link to Requirements and Verification

If a risk is identified without concrete obligations, the catalog has not yet fulfilled its security design role.

For example:

- Identity provider present → specify conditions for accepting identity assertions.
- Webhooks present → specify source authentication, content reconciliation, and replay/duplicate prevention.
- External log store present → specify allowed outbound data and retrieval permissions.
- Key service present → specify key usage permissions and behavior when keys are unreachable.
- Backups present → specify recovery conditions including permissions and keys.

## 6. What to Record in a Dependency Profile?

A sufficient profile can include these fields:

| Field | Content to Record |
| --- | --- |
| ID and name | Stable identifier to link with risks and requirements |
| Role | Function or protection property the system relies upon |
| Usage phase | Build, deploy, startup, serving, operations, recovery |
| Owner | Provider party, integration focal point, internal accountable party |
| Interface and direction | API, webhook, queue, file, library; inbound or outbound |
| Data | Data fields, sensitivity classification, affected tenants, downstream storage |
| Identity and permissions | Machine identity, secrets, granted permissions, delegation scope |
| Trust scope | Which outputs are relied upon and which still require validation |
| Operating conditions | Limits, latency, versions, change mechanisms, and required availability |
| Failure scenarios | Unresponsive, delayed response, bad data, compromise, interface change |
| Application behavior | Deny, wait, retry, queue, or serve a defined subset of functionality |
| Requirements and evidence | Requirement IDs, acceptance criteria, planned verification checks |
| Unknown gaps | Missing information, verifier, and target date to finalize |

Do not put real secret values in the catalog. Record credential types, management location, and rotation responsibilities at the necessary level of detail.

### Illustrative Profile for a Payment Provider

```text
ID: DEP-PAY-01
Role: Execute transactions and notify payment status
Phase: Serving and post-incident reconciliation
Interaction direction:
  - Application sends payment commands
  - Provider sends webhooks
  - Application queries status when outcome is indeterminate

Data:
  - Internal transaction ID
  - Amount, currency
  - Provider-issued reference
  - Only fields approved for payment purposes

Permissions:
  - Machine identity usable only for necessary accounts and functions
  - Webhooks must not be treated as invoice approval permission

Risks:
  - Timeout even though transaction was executed
  - Forged, replayed, or out-of-order webhooks
  - Valid transaction belonging to wrong account or wrong invoice

Linked requirements:
  - SR-PAY-01: Verify source and business constraints
  - SR-PAY-02: Do not create duplicate effects on retry or re-delivery
  - SR-PAY-03: Preserve and reconcile indeterminate status

Unknown gaps:
  - Provider's idempotency key guarantees and retention duration
  - Webhook credential rotation procedure
```

The profile does not replace the requirements specification. It provides context so requirements are not written on implicit assumptions.

## 7. Analyzing Risks at Each Dependency Boundary

For each dependency, use these questions to transition from the catalog to the threat model.

### 7.1. If Unreachable, What Is Affected?

Distinguish:

- Unable to perform a business function.
- Unable to authenticate a new session.
- Unable to evaluate permissions for a sensitive action.
- Unable to record trails per audit obligations.
- Unable to decrypt or restore data.

Each situation needs its own behavior. A notification service outage need not halt all invoice reads. Without a valid authorization decision, however, the API must not skip the authorization step just to keep serving.

### 7.2. What If Returned Data Is Wrong or Tampered?

“HTTP success” does not equate to “content qualifies to trigger side effects.”

Validate semantically:

- Does the result belong to the rightful user, tenant, and object?
- Do amount and currency match the intended transaction?
- Is the new status valid relative to the current state?
- Could stale, duplicate, or out-of-order data reopen a completed operation?
- Could values or links in the response be used to call an unapproved destination?

Valid formatting is a necessary condition at many interfaces, yet does not replace business and permission checks.

### 7.3. If Credentials Leak, What Is the Blast Radius?

A single machine key shared across all tenants and all operations increases blast radius if exposed.

Define least privilege needed, permitted environments, secret storage, rotation, and revocation capabilities. Keep secrets out of source code, dependency profiles, and logs.

Permission to call a provider's API also differs from a user's business permission. The server having payment capability does not mean every user is authorized to tell it to pay.

### 7.4. What If the Provider or Supply Chain Is Compromised?

Consider the possibilities:

- Library code runs with the application's privileges.
- Data is read or sent to another party.
- Authenticated responses arrive from a compromised party containing bad content.
- Integration credentials are used beyond their intended purpose.
- A new release alters behavior or access permissions.

Source authentication establishes which party sent a message; it does not guarantee every message from that party is business-valid. Limit trust scope and permitted impact.

### 7.5. What If the Dependency Changes or Terminates?

A dependency may change interfaces, keys, formats, data storage regions, or support levels.

Clarify change notification mechanisms, compatibility testing, support timelines, and data export or migration capabilities if business requires them. These become requirements when they affect protection objectives or service continuity.

## 8. From Dependencies to Verifiable Security Requirements

A useful reasoning pattern:

> Because the system depends on **X** to perform **Y**, scenario **Z** can affect **asset A**. Therefore the system or responsible party must satisfy **obligation B**, verified by **evidence C**.

Not every dependency has just one requirement. A single provider may need separate requirements for identity, authorization, data, logging, and recovery.

### 8.1. Identity Provider: Bounding What Is Trusted

**Risk:** The application accepts credentials with wrong audience, wrong issuer, or expired validity; or uses identity claims to infer overly broad permissions.

**SR-ID-01 — Conditions for Accepting Identity**

The application shall construct a user context only from authentication credentials meeting all conditions of the chosen protocol: approved issuer, proper intended audience, time validity, and authenticity per trusted configuration.

With signed tokens, checking only the signature is insufficient. Validate relevant constraints such as issuer, audience, and lifetime per design. Verification key sources must also come from trusted configuration, never fetched arbitrarily from untrusted data inside the token.

**SR-ID-02 — Separating Identity and Business Permissions**

Tenant and role claims shall be used solely according to defined mapping policies. Before reading or approving an invoice, the application shall check permissions on the exact action and object.

**Planned Verification:**

- Credentials with valid issuer and audience are handled per policy.
- Wrong issuer, wrong audience, expired, or unverifiable credentials are rejected.
- Authenticated principals lacking permission on the invoice produce no effect.
- Key rotation or connectivity loss scenarios are tested per specified policy.

Temporary unreachability of the identity provider has no one-size-fits-all handling across architectures. One system can still validate tokens using validly cached keys; another requires online checks. Specify staleness bounds, conditions for using cached data, and appropriate revocation limits rather than blindly accepting every session or denying every feature.

### 8.2. Payment Provider: Source Authentication and Impact Reconciliation

**Risk:** Forged or replayed webhooks alter invoice state; valid results belong to another transaction; timeouts lead to duplicate payments.

**SR-PAY-01 — Conditions for Updating Status**

Before updating payment status, the application shall authenticate the message using an approved provider-supported mechanism and reconcile receiving account, transaction reference, invoice, amount, currency, and permitted state transitions.

An authenticated message source does not grant permission to approve invoices and does not allow arbitrary modification of invoice contents.

**SR-PAY-02 — No Duplicate Effects**

Re-receiving messages or retrying requests for the same business transaction shall not create additional payment actions or duplicate payment records within the system's scope of responsibility.

This requirement may need persistently managed idempotency keys, consistency constraints in the application, and provider processing guarantees. Do not just add a header and assume every scenario is solved.

**SR-PAY-03 — Managing Indeterminate Outcomes**

If a payment command times out after dispatch, the application shall preserve an indeterminate state and perform reconciliation per policy before deciding to send a new transaction.

A timeout indicates only that the application did not receive a result within the limit; it does not prove the provider did not process it.

**Planned Verification:**

- Unauthenticated webhooks do not alter data.
- Validly sourced webhooks with mismatched amounts or references are rejected per policy.
- Re-sending the same message produces no duplicate effect.
- Out-of-order messages do not transition the transaction into invalid states.
- Simulate response loss after provider processing to verify reconciliation.

Tests should use appropriate test environments and test data, with the ability to simulate required verification states.

### 8.3. External Log Store: Defining Data Permitted to Leave the System

**Risk:** Logs contain tokens, payment details, or invoice data beyond need; people authorized to read logs have an overly broad data scope.

**SR-LOG-01 — Bounding Outbound Data**

The application shall send only approved fields per event type to the observability store. Passwords, access tokens, and authentication secrets shall not appear in event payloads, extra attributes, or attached error data.

Inspect tracing, error records, and data automatically captured by integration libraries. Application code not explicitly logging tokens does not prove a library isn't logging requests or headers.

**SR-LOG-02 — Audit Retrieval Permissions**

Permissions to read and export audit events shall follow defined roles and scope. Retention and deletion periods must have a clear policy source, applying to copies within control scope or contractual obligations.

**Planned Verification:** Create test data containing secrets, trigger various errors, inspect data actually sent and stored; test read/export permissions across relevant roles.

A provider's infrastructure security commitment does not replace the application's obligation regarding outbound data content.

### 8.4. Key Management and Backups: Verifying the Recovery Path

**Risk:** Backups exist without permissions or keys to decrypt; restoring data brings back previously revoked permissions.

**SR-REC-01 — Safe Recovery Conditions**

The recovery procedure shall restore in-scope data and configurations, possess permission to use necessary keys, and verify permission states before reopening sensitive operations.

When setting RPO and RTO, specify scenarios, measurement points, and available dependencies:

- **RPO:** recovery point objective, typically expressing acceptable data loss in terms of time.
- **RTO:** target time to recover functionality within defined scope.

Do not substitute file-copy duration for full business recovery time.

**Planned Verification:** Run recovery drills under defined realistic access conditions, verifying keys, data, identities, and permissions; note which dependencies were simulated or remained live during the test.

### 8.5. Software Supply Chain: Controlling Release Inputs

**Risk:** Builds use unapproved content or build tools hold overly broad access to secrets.

**SR-BUILD-01 — Identifiable Release Inputs**

The release process shall identify versions and contents of inputs within its control scope, obtain them from approved sources, and verify them using the designed trust mechanism.

A hash value is useful only when its expected value or verification source is managed trustworthily. Downloading a package and a hash from the same unverified source does not prove valid origin.

**SR-BUILD-02 — Restricting Build Step Privileges**

Steps and tools shall access only secrets and resources required for their tasks. Separate jobs processing untrusted code from jobs granted release privileges.

**Planned Verification:** Reconcile build inputs, test mismatched or unapproved content, review permissions of each step, and retain evidence tied to the release.

## 9. Defining Behavior When a Dependency Fails

Build a per-function table rather than using one rule for the entire system.

| Failing Dependency | What Must Be Clarified | Illustrative Behavior Appropriate to Scope |
| --- | --- | --- |
| Authorization service unresponsive | Does any other valid decision source remain? | Disallow approvals when permissions cannot be established |
| Payment provider times out | Was the transaction received? | Hold indeterminate state; reconcile before creating new transaction |
| Notification service outage | Is notification a condition for business completion? | May queue if policy permits and data in queue is controlled |
| Audit store rejects data | Are events persisted durably elsewhere? | Proceed only while specified audit obligations remain met |
| Key service unreachable | Which functions actually require keys right now? | Halt decryption-dependent paths if no valid key usage exists; evaluate remaining paths separately |
| Reference data source outage | How long may stale data be used and for which decisions? | Use only within approved staleness and scope |

Illustrative behaviors must be tailored to real requirements. “Fail closed” at a sensitive decision point does not mean shutting down the entire system on every outage. “Degraded service” likewise does not mean dropping protection obligations.

### Retries Are a Decision Needing Control

When adding retries, determine:

- Is the operation safe to repeat?
- Does the provider support idempotency and how long does it retain keys?
- Can an old request still complete after the caller gives up waiting?
- What are the retry count and time limits?
- Does retrying introduce extra data or secrets into logs?

Increasing retries can improve response rates during transient faults, yet can also amplify load or cause duplicate effects if design lacks constraints.

## 10. Viewing Dependencies as a Graph

Flat lists miss single points of failure and dependency cycles.

### 10.1. Common Points of Failure

Suppose the API, alerting system, and recovery tools all rely on the same identity service. An identity outage can simultaneously disrupt business operations and block operators from accessing response tools.

Similarly, two providers labeled “redundant” may still share the same infrastructure region, DNS, keys, or accounts. Provider count alone does not prove independent paths.

Record shared dependencies relevant to protected scenarios and verify independence assumptions as needed.

### 10.2. Recovery Dependency Cycles

For example:

```text
To access backups -> need account from identity service.
To restore identity service -> need backups.
To decrypt backups -> need key accessible only via identity service.
```

Without an appropriate bootstrap and access-restoration path, the plan may be unexecutable.

Recovery requirements must define how to break cycles: a controlled emergency access mechanism, protected recovery material, or an independent bootstrap capability fitting the architecture. These mechanisms still need authorization, auditing, and verification because they carry highly sensitive privileges.

### 10.3. Limits of Dependency-Chain Assessment

Full visibility into every sub-processor cannot be assumed. Vendor documentation, control attestations, and change notification clauses may be required.

Unverified parts must be paired with assumptions and residual risks. A vendor's assessment report is helpful input, yet does not prove the application's own integration uses the right permissions or sends the right data.

## 11. Allocating Responsibilities and Managing Unknowns

“The provider is responsible for security” is too broad. Break down by obligation.

| Obligation | Application Responsibility | Provider Responsibility to Confirm |
| --- | --- | --- |
| Connection and message authentication | Configure trust roots, validate properly, manage integration secrets | Authentication mechanisms, key rotation, protocol behavior |
| Data minimization | Select fields, verify recipients, trim unnecessary data | Processing, retention, access, and deletion within service scope |
| No duplicate effects | Transaction identifiers, state management, consistent handling | Idempotency semantics and status lookup mechanisms |
| Audit logging | Generate accurate events and fields, reconcile | Storage, retrieval, and protection capabilities per commitment |
| Recovery | Scenarios, ordering, permissions, re-opening checks | Recovery capabilities provided and required support |

An availability SLA does not prove all security obligations. For instance, high uptime does not prove webhooks are bound to the right invoice or logs exclude tokens.

### Managing an Assumption

Record as:

```text
ASM-PAY-01:
  Assumption: Provider preserves idempotency key validity long enough
              for the application's entire retry and reconciliation window.
  Impact: If false, retries may create duplicate effects.
  Verifier: Payment integration owner.
  Required evidence: Confirmed interface semantics and appropriate tests.
  Status: Unverified.
  Related requirements: SR-PAY-02, SR-PAY-03.
```

At release decision time, critical unverified assumptions must enter review. Never flip status to passed merely because no incident has happened yet.

An exception or risk-acceptance decision requires an authorized decision-maker, scope, and expiration. It does not turn an unmet requirement into a met one.

## 12. Maintaining the Catalog Across the Development Lifecycle

The external dependency catalog needs updating when changes can affect trust scope:

- Adding APIs, webhooks, libraries, or third-party code.
- Changing permissions of integration accounts.
- Sending additional data fields or adding data storage locations.
- Changing authentication mechanisms, keys, or configuration sources.
- Changing providers, deployment regions, or failover paths.
- Adding operational, data export, or recovery procedures.
- Changing the build chain and release permissions.

On every change, re-check the chain:

**Dependency → trusted data and permissions → threat scenarios → requirements → design → evidence.**

For example, switching from internal email delivery to a new provider is not just changing a URL. Inspect outbound data fields, credential management, recipients, retention, error logs, and delivery failure handling.

Re-verifying every requirement after every change is unnecessary. Re-verification scope should target obligations and assumptions actually affected.

## 13. Common Misconceptions

| Misconception | Gap Created | How to Clarify |
| --- | --- | --- |
| “Same company means internal and always trusted” | Ignores differences in owners, permissions, and data sources | Choose control boundaries and describe trust scope |
| “Only outbound API calls are dependencies” | Misses webhooks, imported files, and inbound messages | Track all interaction directions and impacts |
| “Only runtime needs inventorying” | Misses build chain, tools, and release inputs | Examine the entire in-scope lifecycle |
| “HTTPS is enough” | Content can still have wrong permissions, wrong transaction, or be replayed | Check source alongside business constraints |
| “Provider authenticated, so no authorization needed” | Identity accepted yet acts on wrong object | Decide permissions by principal, action, and resource |
| “Timeout means unprocessed” | Retries can create duplicate payments | Preserve indeterminate state and reconcile |
| “Two providers means no single point of failure” | Both may depend on same infrastructure or identity | Inspect dependency graph and common-failure scenarios |
| “Having backups means self-recoverable” | Missing keys, permissions, or bootstrap path | Drill the entire recovery chain |
| “Contract covers security so app passes” | Obligations at integration point are unimplemented | Allocate responsibilities and collect evidence per requirement |

## 14. Practice Exercises

### Exercise 1: Finding Dependencies by Lifecycle

An application:

- Authenticates via the company identity service.
- Downloads a library from a package registry during build.
- Sends errors to an observability service.
- Restores data using keys issued by a key management system.

Identify the dependency phase and one risk for each component.

**Hint:** The identity service affects identity and access; the package registry affects released code; the observability service receives data at risk of containing secrets; the key service can determine whether backup data is usable.

All four must be examined if the problem boundary includes the application and its operational lifecycle, even though only some appear in daily API flows.

### Exercise 2: Distinguishing Source Authentication from Action Authority

A payment provider sends a webhook whose source is authenticated, yet the amount differs from the pending transaction. May the invoice be marked paid?

**Hint:** Insufficient grounds. Must reconcile transaction, account, invoice, amount, currency, and state transitions per policy. Source authentication does not replace business checks.

### Exercise 3: Clarifying a Vague Requirement

Initial statement:

> “If an external service fails, the system must still keep operating.”

Add:

1. Which dependency and failure type are meant?
2. Which functions must continue and which may stop?
3. Which security obligations remain mandatory?
4. May cached data, queuing, or retries be used?
5. What are the time, capacity, and reconciliation limits?
6. Which tests confirm the behavior?

**Hint:** Queuing notifications may fit if business allows; dropping permission checks to continue approvals fails authorization obligations.

### Exercise 4: Finding Recovery Cycles

Recovery tools, backups, and the identity service all require an account authenticated solely through the primary identity service. That service has lost data.

**Hint:** A designed and protected recovery bootstrap path is required. Verify not only backup files, but also access permissions, keys, documentation, and restore order. Emergency access mechanisms must have separate controls and verification evidence.

## 15. Readiness Criteria for Design Use

A dependency is sufficiently described to proceed with design when the team can answer:

- Which boundary does it lie outside and who manages it?
- Which function or protection property does it serve?
- Which data, identities, permissions, and results cross the boundary?
- What does the system trust, and what must it still verify?
- If unavailable, returning wrong data, or compromised, what is the impact?
- Have related build, startup, and recovery paths been examined?
- Which requirements apply to the application and which require provider execution?
- What evidence suffices to verify within the defined scope?
- Do unknown gaps have owners responsible for clarification?

Identifying external dependencies surfaces the assumptions the system relies upon. When each assumption is bound to data, permissions, failure scenarios, and accountable owners, security goals can become concrete requirements verifiable at the right boundary.
