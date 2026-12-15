# Third-Party Assets

## 1. Objectives and Scope

In the **Asset Classification** chapter, third-party assets must be viewed through their relationship to the system under design: which assets the system uses, which data or permissions it hands over to those assets, and what consequences it suffers if those assets are compromised. Sitting outside organizational ownership or infrastructure does not eliminate risk to the organization.

This lesson guides translating information about external assets into **concrete, measurable, and verifiable security requirements**. After this lesson, learners can:

- Identify assets, owning principals, custody locations, and parties able to control the asset.
- Classify assets by confidentiality, integrity, availability, and blast radius when incidents occur.
- Define trust boundaries, responsibilities, and evidence to collect.
- Specify requirements for authentication, authorization, data, logging, recovery, and service offboarding.
- Link each requirement to risks, architectural decisions, and test criteria across the development lifecycle.

Figures in this lesson are **assumptions for learning examples** and must be tuned to real data, threat models, and operational capacity. They are not universal security thresholds applicable to every vendor.

## 2. Properly Understanding Third-Party Assets

### 2.1. Defining Scope by Dependency Relationships

In this lesson, a third party is an organization or individual outside internal governance boundaries providing assets, services, or access capabilities on which the system depends. Examples include cloud providers, notification platforms, outsourced operators, and software library publishers.

**Third-party assets** can be data, software, infrastructure, services, or identities owned or managed externally that participate in system operations. Distinguish them from **organizational assets processed by a third party**. Both groups can appear in the same integration while carrying different ownership and control requirements.

| Scenario | External Assets | Related Organizational Assets | Core Security Question |
|---|---|---|---|
| Sending transaction notifications via external service | Notification API, processing infrastructure, vendor support accounts | Recipient addresses, message contents, integration keys | What data does the external party see and who is permitted to send? |
| Signing in via identity service | Token-issuing endpoint, public keys, auth service | User mapping, app sessions, permission policies | Which identities are trusted and how does the app decide permissions itself? |
| Installing library from package registry | Library code, release package, publisher account | App code, build environment, deployment artifacts | Which packages may run and what secrets can they reach? |
| Outsourcing database operations | Admin service, support tools, technical accounts | Database, backups, encryption keys | Who can read, edit, and restore data? |
| Receiving price lists from a partner | Price list data file or API | Pricing rules, orders, reports | How are wrong or stale data detected? |

A vendor name is information about a **principal**; APIs, accounts, stores, datasets, or software packages are the objects requiring asset profiles. Recording a single line "Vendor A" is usually insufficient to determine permissions, data, and test requirements.

### 2.2. Separating Ownership from Control Capability

For each asset, identify separately:

- **Asset owner:** party holding ownership rights over the asset in question.
- **Storing or processing party:** party storing, transmitting, operating, or transforming the asset.
- **Internal accountable point of contact:** person or team accepting risk, approving usage, and tracking security requirements.
- **Control-enforcing party:** party capable of configuring permissions, revoking keys, retaining logs, restoring, or deleting assets.

For example, the enterprise owns notification contents; the vendor stores a copy for processing; the product team owns usage purpose; the platform team manages API keys; the vendor executes deleting copies inside their system. A label "belongs to vendor" cannot replace these distinctions.

### 2.3. Identifying Indirect Dependencies

Vendors may further rely on cloud platforms, support services, or subcontractors. Direct and indirect dependencies can create additional data storage locations, access accounts, and outage points.

Development teams cannot always inventory the entire dependency chain. However, for dependencies with material impact, know at least: which functions are delegated, which data categories are reachable, which changes require notification, and who provides control evidence. Unknowns must be recorded as gaps to resolve rather than assuming zero risk.

## 3. Profiling and Classifying Assets

### 3.1. Minimum Profile for Requirements Specification

An asset profile must be detailed enough to answer "which object does this requirement protect, where, and enforced by whom?". The following fields are a practical template:

| Information Group | Content to Record |
|---|---|
| Identification | Asset ID, name, asset type, environment used, dependent services or products |
| Principals | Direct vendor, known sub-processors, internal accountable contact |
| Data | Fields sent out, received back, cached, logged, and backed up |
| Access | Machine identities, support accounts, permission scopes, auth mechanisms, and secret management points |
| Flows and locations | Sources, destinations, protocols, confirmed processing locations, and trust boundaries |
| Criticality | Confidentiality, integrity, availability levels; affected functions; impacted user scope |
| Lifecycle | Creation, use, change, retention, data export, permission revocation, and offboarding |
| Verification | Existing controls, evidence, confirmation date, limits, and residual risks |

Do not record real secret values in profiles. For API keys, record only reference IDs to secret management locations, consuming subjects, and permission scopes.

### 3.2. Assessing Across Three Attributes and Blast Radius

Classification must rest on how the asset is used within the system, not merely vendor reputation or certifications.

- **Confidentiality:** if data or access rights leak, who is affected and what information is disclosed?
- **Integrity:** if the asset is altered or spoofed, which business decisions can change?
- **Availability:** if the asset is unreachable or returns slowly, which functions stop and for how long?
- **Blast radius:** does one failure affect one transaction, one customer, or multiple systems and all of production?

A public dataset may carry low confidentiality needs yet high integrity needs if used for billing. A library storing no customer data can still carry high impact if its code runs inside a process with database access.

Also assess inferred data: recipient addresses, send timestamps, correlation IDs, and transaction frequency can reveal user activity even if message bodies are trimmed.

### 3.3. Example Classification of a Notification Integration

Suppose an ordering system uses provider **NotifyHub** to send confirmation emails. This is a hypothetical name used throughout the lesson. The example's business decision is: email-sending failures must not lose or cancel confirmed orders.

| ID | Managed Asset | Context Assessment | Requirement Implications |
|---|---|---|---|
| AS-01 | NotifyHub email-sending API and integration account | High integrity since forged content can spread; availability important for notifications | Restrict send rights, verify target endpoints, manage queues when service errors |
| AS-02 | Recipient addresses and email content sent by organization | Requires confidentiality protection; impact grows with stored record count | Minimize fields, limit retention, control access, and delete data |
| AS-03 | Machine identities and API keys used by organization | High confidentiality; key leak enables forged sends or quota exhaustion | Store in secret vault, separate environments, scope limits, and revocation workflow |
| AS-04 | Delivery-status events returned by provider | High integrity if used to update states | Authenticate origin, prevent replay, and verify link to sent messages |
| AS-05 | Content copies and logs at provider | Sensitivity depends on actual stored data | Define support access, retention, log export, and deletion evidence |

Classification levels must accompany rationale. If "high" is just a label leading to no requirements or architectural decisions, the profile is not yet aiding security design.

## 4. Trust Boundaries and Shared Responsibility

### 4.1. Draw Data Flows Before Writing Requirements

For the NotifyHub example, the primary flow can be described as:

```text
[Order service] -> [Internal queue] -> [Notification sender]
                                              |
                                      Outbound boundary
                                              v
                                       [NotifyHub API]
                                              |
                                     [Recipient inbox]

[NotifyHub] -> Inbound app boundary -> [Webhook receiver]
                                              |
                                   [Notification status]
```

Webhooks are HTTP requests actively sent by an external party to the application's receiving endpoint. Having authenticated outbound flows does not make inbound webhook flows automatically trustworthy. Each direction needs separate assumptions and controls.

Beyond primary data flows, examine administrative paths: vendor dashboards, support accounts, key-rotation actions, and log download portals. Administrative paths usually carry broader permissions than routine transaction processing paths.

### 4.2. Defining Who Acts and Who Verifies

| Activity | Consuming Organization Responsibilities | Responsibilities to Confirm with Vendor |
|---|---|---|
| Choosing sent data | Decide data fields and purpose; strip unnecessary data | Confirm data ingested, processed, logged, and forwarded |
| Identity management | Provision permissions for own apps and staff; revoke on role change | Platform authorization mechanisms, support access, and action trails |
| Securing integration | Verify connections, protect secrets, restrict permissions, authenticate webhooks | Provide suitable auth mechanisms, key management, and integration protocols |
| Incident handling | Detect impact in own systems, isolate integration, run fallback plans | Provide incident contact, impact info, and evidence within their scope |
| Recovery | Restore business states, queues, and org-managed data | Restore services, data, and backups within their operated scope |
| Offboarding | Cut data flows, revoke permissions, verify exported data | Export and delete data per agreed scope and retention schedule |

No single shared-responsibility model fits every service. If a vendor states only "encrypted" without specifying which data, at which stages, and who manages keys, that info is insufficient to write acceptance criteria.

## 5. From Assets and Threats to Verifiable Requirements

### 5.1. Traceability Chain

A useful requirement traces backward along:

```text
Asset -> Protection goal -> Threat scenario -> Risk
      -> Security requirement -> Architectural mechanism -> Tests and evidence
```

Example:

```text
AS-04: Delivery-status events
Goal: Update status only from valid events matching the right message.
Threat: Attacker sends forged webhooks or replays old events.
Risk: Application records wrong delivery outcomes, causing reconciliation errors.
Requirement: Verify signature, check timestamp, prevent duplicate processing, and bind event.
Architecture: Webhook verifier before state-writing layer, backed by event ID store.
Testing: Invalid signature, altered payload, expired timestamp, replay, and wrong account.
```

### 5.2. Structure of a Requirement

Each requirement should state clearly:

1. **Object and condition:** which asset, flow, or environment it applies to.
2. **Mandatory behavior:** what the system or vendor must perform.
3. **Metric or limit:** time, permission scope, dataset, or rejection conditions.
4. **Accountability:** who implements, who operates, and who provides evidence.
5. **Acceptance criteria:** how to test and what observable results pass.

For example, "the vendor must be secure" has no testable target. It can be made concrete: "All staff accounts accessing the production dashboard must use multi-factor authentication; operations exports account lists and auth configurations for inspection before launching the integration, then re-checks on the agreed schedule."

Application-control requirements belong in design and testing. Requirements on vendor internal behavior must be verified via observable configurations, service terms, appropriate reports, or vendor-supplied evidence. Never treat signed contract terms as proof that controls are actively operating.

## 6. Specifying Core Requirement Groups

### 6.1. Authentication and Secret Management

Identities must be separated per application and environment. One key shared between testing and production widens blast radius if the test environment is compromised.

In the NotifyHub example, set requirements:

- **REQ-AUTH-01:** The production notification sender retrieves integration keys solely from the secret store via a service runtime identity granted read access to that exact key. Keys must not appear in source code, URLs, logs, or error responses. Verify via permission config checks and a test send inspecting logs.
- **REQ-AUTH-02:** Old keys must be disabled at the provider within 15 minutes of the incident lead confirming key compromise. After revocation, a new request using the old key must be rejected. Drill using a dedicated test key, measuring time and recording results.
- **REQ-AUTH-03:** Staff accounts with production integration admin rights must use MFA and attribute to individuals. Permission grants, edits, and revocations must leave an audit trail.

Revoking a key does not prove previously accepted requests were canceled. Define separately how queued jobs, active sessions, and tasks the provider already started executing are handled.

### 6.2. Authorization and Scope Limits

Granted permissions must match integration functionality. For a notification service, inspect permissions to send, read contents, export recipient lists, manage keys, and alter configs.

**REQ-AUTHZ-01:** The production notification-sending identity may send only using approved sending domains and has no permission to manage users or create new keys. Acceptance criteria cover succeeding with valid domains, rejection when using out-of-scope domains, and inability to perform admin actions.

If the provider lacks fine-grained permissions as required, document the gap explicitly. Evaluate a separate account, outbound flow restrictions, or alternative integrations. Record "least privilege applied" only after actual effective permissions are verified.

For vendor support access into organization-managed assets, requirements must state resources, purpose, permission duration, approver, and action evidence. Standing support rights across entire environments must be evaluated as a distinct risk.

### 6.3. Data and Usage Limits

Encryption protects against certain unauthorized access scenarios yet does not replace deciding whether the external party needs the data at all. Services processing content usually must access plaintext at some stage.

**REQ-DATA-01:** Confirmation email sending flows transmit only recipient address, notification ID, language, template ID, and content parameters listed in the data contract. Never send payment info or full customer records. Verify via contract tests with synthetic data and payload checks at the integration boundary.

**REQ-DATA-02:** API connections must use HTTPS, verifying certificates and hostnames per application policy. Connections with untrusted certificates or hostname mismatches must fail without falling back to unencrypted connections.

**REQ-DATA-03:** The vendor must clearly confirm processing locations, access scopes, usage purposes, and sub-processors for transmitted data. Changes exceeding approved scope must be assessed before permitting data transfers under the new scope.

For retention, separate active data, logs, backups, and data at sub-processors. For example, require deleting email content from active stores within 7 days after processing completes and purging from backup cycles within at most 35 days. Both milestones need separate evidence; UI deletion confirmation does not prove every copy was removed.

If verification relies solely on vendor attestations, the profile must note the evidence limitation. Before ingesting sensitive data, address gaps via data minimization, architecture, or accountable risk-acceptance decisions.

### 6.4. Integrity of Incoming Data

Data from third parties remains input requiring validation. Encrypted connections do not prove business correctness or absence of replay.

**REQ-INT-01:** Webhook endpoints process only events with valid signatures per agreed protocol, timestamps within a 5-minute tolerance window, and previously unseen event IDs. When the protocol signs raw bodies, verification must use exact received byte sequences prior to payload transformation.

Beyond signatures, events must belong to the proper integration account, reference an existing notification, and produce a valid state transition. Processed event IDs are stored durably for 7 days; this assumes coverage of the vendor's entire allowed retry window. If retry schedules change, re-evaluate anti-replay retention.

Test criteria include: valid events processed once; invalid signatures, tampered bodies, or expired events rejected; duplicate events cause no extra business effects; validly signed events belonging to another account do not update data. Replay protection must hold even when two copies arrive concurrently.

For reference data such as price lists, criteria may include approved origin, version, maximum staleness, format, value ranges, and variance thresholds requiring review. Never use signatures as the sole criterion for business validity.

### 6.5. Logging and Investigability

Logs must connect internal operations to outbound requests, inbound results, and administrative actions. However, logs are also data copies needing classification.

**REQ-LOG-01:** Every API call logs correlation ID, internal notification ID, service identity, timestamp, operation type, outcome, and normalized error code. Logs exclude API keys, tokens, email contents, or full recipient addresses.

**REQ-LOG-02:** All key creation, permission changes, and production integration config edits emit trails with actor, timestamp, target, and outcome. In the example, trails must be queryable within 10 minutes of the action and retained for 90 days with restricted access.

Correlation IDs should contain no direct personal data. If linking to users is needed, lookup permissions on mapping tables must be separately controlled. Avoid assuming hashing an email address makes data non-sensitive.

Verify logs using a deliberate sequence of actions: successful send, failed auth, rejected webhook, and config change. Reconcile actual outputs against required log fields; test access with unauthorized identities. Where vendor-side logs are lacking, explicitly record which investigative steps cannot be performed.

### 6.6. Availability and Recovery

Vendor uptime commitments do not create application resilience by themselves. Architecture must define behavior when external parties fail, slow down, return ambiguous results, or discontinue service.

In the NotifyHub example:

- **REQ-REC-01:** Email-sending service failures do not lose confirmed orders. Send requests persist durably and reconcile against orders after recovery. Use process-crash tests at state transition points to verify no requests are lost.
- **REQ-REC-02:** Every API call has at most a 3-second timeout. Retry mechanisms are bounded, use exponential backoff, and respect rate-limit signals. Requests with undetermined outcomes have a reconciliation method prior to retrying to reduce duplicate-send risk.
- **REQ-REC-03:** Simulating a 30-minute vendor outage, the system continues accepting orders and preserving send requests. Once service returns, the queue drains within 60 minutes assuming up to 10,000 queued requests and new traffic at most 100 requests per minute.

The final requirement is meaningful only when send quotas, processing capacity, and measurement methods are confirmed. Switching to a backup provider also requires verifying data, keys, sending-domain configs, and duplicate-send risks; failover cannot be treated as merely swapping a URL.

If an external asset stores recoverable data, specify **RPO** and **RTO** as well. RPO is the maximum acceptable time-based data loss; RTO is the target timeframe to restore operations after disruption. Evidence must come from restoring actual data and functions appropriately, not merely having backup files.

## 7. Asset Lifecycle Changes and Offboarding

Asset classification is not done only at vendor selection. Any change can alter initial data, permissions, or dependencies.

| Event | What to Review | Required Outcome |
|---|---|---|
| Adding data types or purposes | Confidentiality level, usage scope, log sinks, and retention | Asset profile and data requirements updated prior to use |
| Installing SDK or updating packages | Code execution rights, package source, collected data, build impact | Approved version, inspection evidence, and rollback capability |
| Changing APIs, signing, or rate limits | Auth, data contracts, deduplication, and resilience | Affected integration and ops tests re-executed |
| Changing sub-processors or locations | Data paths and control verifiability | Change assessment and accountable approval decision |
| Support staff role changes | Accounts, lingering rights, and active sessions | Revoke rights, handle sessions per real mechanism, keep evidence |
| Offboarding | Active flows, data, keys, webhooks, copies, and ongoing charges | Complete service-exit criteria |

A set of offboarding criteria can require: halting new request generation; draining queued jobs; exporting data in readable formats; verifying counts, relationships, and usability of exported data; revoking keys; disconnecting webhooks; closing accounts; and confirming data deletion across each storage layer.

If backups persist until retention cycles expire, record expiration dates and how deleted data is prevented from re-entering active stores upon restoration. Ending a contract or receiving an export file does not prove all dependencies are terminated.

## 8. Traceability Matrix for Development

The table below links classification to concrete engineering and testing tasks in the example:

| Asset and Risk | Related Requirements | Architectural Decisions | Acceptance Evidence |
|---|---|---|---|
| AS-03: Leaked key allows forged sends | REQ-AUTH-01, REQ-AUTH-02, REQ-AUTHZ-01 | Secret store, dedicated identity, send-permission scope | Permission config; unauthorized key-fetch tests; revocation drill; over-privilege tests |
| AS-02, AS-05: Data sent or kept beyond scope | REQ-DATA-01, REQ-DATA-03 and retention requirements | Allowed-data mapper; retention config; deletion workflow | Test payloads; confirmed processing scope; per-layer config and deletion evidence |
| AS-04: Spoofed or replayed webhook corrupts state | REQ-INT-01 | Verify prior to updates; durable deduplication; state transition checks | Tests for signature, timestamp, concurrent duplicates, wrong account, and wrong link |
| AS-01: Vendor outage loses notifications | REQ-REC-01, REQ-REC-02, REQ-REC-03 | Durable send-request persistence, queues, retries, and reconciliation | Fault injection at state transitions; outage simulation; backlog drainage metrics |
| AS-01, AS-05: Cannot trace incident root cause | REQ-LOG-01, REQ-LOG-02 | Correlation IDs, trail collection, restricted log reads | Event-chain reconciliation; log latency measurement; unauthorized log-read tests |

In requirements management, each row should carry an accountable owner, implementation status, links to evidence, inspection date, and residual risk. Passing tests reflect only tested versions and scopes; permission or config changes can invalidate old evidence.

If a control is infeasible, explicitly document affected assets, open scenarios, compensating controls, accountable risk acceptor, and review date. Never downgrade asset labels merely to fit a vendor's current capabilities.

## 9. Common Oversights

| Oversight | Consequence | Remedy |
|---|---|---|
| Classifying only self-hosted data | Misses external copies, logs, and permissions | Follow entire send, receive, support, backup, and deletion flows |
| Treating public data as unimportant | Ignores risk of corrupting business-critical data | Assess integrity and impact on decisions using that data |
| Assigning one level to all data at a vendor | Overly broad or inaccurate controls | Separate by asset type, dataset, environment, and function |
| Demanding only "encryption, logs, backups" | Lacks clear test conditions | Specify scope, mandatory behavior, metrics, ownership, and evidence |
| Using generic certifications instead of integration tests | Unknown whether your own config and data flows are protected | Reconcile report scope and inspect real configs, rights, and flows |
| Equating valid signature with business-valid event | Valid-source events for wrong account or link still get processed | Verify origin, timestamp, anti-replay, and business constraints |
| Passing tests in staging and calling it done | Production permissions, data, and quotas differ | Confirm config deltas and evidence for target environment |
| Having a backup vendor without testing failover | Failover may fail to send or cause duplicate sends | Drill under defined load, data, and failure conditions |

## 10. Applied Exercise

A retail system plans to add an externally provided behavioral analytics tool. The SDK runs in browsers, sends events to vendor servers, and lets external technicians assist with configuration. The development team plans to send customer IDs, page URLs, and error messages to investigate payment issues.

Perform the following steps:

1. Create separate profiles for the SDK, event ingestion endpoint, analytics dataset, and support identities. Distinguish vendor-owned assets from organization-transferred data.
2. Draw data flows, highlighting how URLs or error contents might carry sensitive info and identifying what privileges the SDK holds inside payment pages.
3. Classify confidentiality, integrity, availability, and blast radius; explain using concrete scenarios rather than merely assigning labels.
4. Write at least one verifiable requirement per group: authentication, authorization, data, logging, and recovery. Choose justified thresholds and state how to measure them.
5. Identify which evidence the dev team can collect itself, which must come from the vendor, and which gaps need resolution before launch.
6. Propose offboarding conditions, including removing the SDK, cutting data-sending paths, revoking support rights, and handling externally stored data.

A satisfactory result links each asset to risks and each requirement to a verification method. For example, "do not send payment information" must be made concrete via an allowed-field list, URL/error scrubbing before transmission, and tests using synthetic data containing values to strip. Simultaneously, the SDK's access inside the payment page must be assessed separately; filtering app-sent payloads does not prove all behavior of external code is constrained.
