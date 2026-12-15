# Service isolation

## 1. Lesson objectives

**Service isolation** is the practice of designing and enforcing boundaries so that a service holds only the permissions, data, resources, and communication paths necessary for its task. When a service fails or is compromised within an examined scope, consequences must be contained rather than automatically spreading across the entire system.

In security architecture, splitting code into multiple services only creates a deployment structure. To achieve real isolation, identities, permissions, connectivity, data, secrets, resources, and operational rights must be specified.

This lesson helps learners:

- Identify trust boundaries between services.
- Distinguish logical, data, execution, resource, and administrative isolation.
- Design communication permitted only by identity and purpose.
- Translate incident propagation scenarios into verifiable requirements.
- Test valid paths, prohibited paths, dependency failures, and recovery.
- Document assumptions, high-level privileges, and residual risk.

The service names, limits, and expirations in this lesson belong to a hypothetical system. They are not mandatory configurations or universal assurance levels for every system.

## 2. What does isolation protect?

An isolation boundary can restrict:

- **Permissions:** a service cannot perform actions of another service.
- **Data:** a service cannot arbitrarily read or modify stores managed by others.
- **Secrets:** compromising one process does not obtain credentials for the whole system.
- **Execution:** behavior in one process does not gain host admin rights.
- **Resources:** one consumer does not exhaust all shared capacity.
- **Operations:** a service's deployment identity does not inherently alter every service.
- **Recovery:** restoring one part does not revert the whole system to wrong permission or data state.

The affected scope is often called the **blast radius**: the set of assets and actions an incident can affect under stated conditions. Describe this scope using concrete permissions and access paths.

For example:

> When the Notification process is controlled, the subject can access data for assigned jobs per design scope, but cannot obtain payment keys, alter transaction tables, or self-issue the Payment identity.

This is a claim requiring evidence. Merely placing Notification and Payment in two containers does not prove that claim.

### 2.1. Complementary isolation types

| Isolation type | Key question | Example |
|---|---|---|
| Identity | Who is the caller really? | Order and Notification have distinct identities |
| Communication rights | Which functions may that identity call? | Order may request payment creation; Notification may not |
| Network | Where can the component open connections? | Block Notification from connecting directly to Payment store |
| Data | Which data can the component read, edit, and export? | Payment owns transaction records |
| Execution | Which environment parts can the process affect? | Do not grant admin rights or mount unneeded host resources |
| Resource | How much capacity can the component use at most? | Limit CPU, memory, job count, and queues |
| Administration | Who can alter or bypass the boundary? | Scope release permissions and secret management |
| Recovery | How are data and rights re-established after incidents? | Reconcile transactions before reopening payment-creation paths |

No single type replaces all others. A protected connection does not prove the caller is allowed to modify a transaction.

### 2.2. Deployment boundaries differ from security boundaries

The following situations can still leave sprawling permissions:

- Multiple services share an all-powerful database account.
- Each service has its own name yet reads the same file holding all secrets.
- Services sit in different network zones yet can connect arbitrarily.
- Multiple processes share special privileges on the host.
- One pipeline can alter code, configurations, and identities of all services.
- Backups of all data are read using the same runtime permissions.

Names, folders, or deployment units organize the system. Security boundaries exist only when permissions and behavior are enforced, including on direct call paths.

### 2.3. Choose an incident model before claiming isolation

Distinguish:

1. A malformed input request.
2. A service with a business-logic bug.
3. A subject controlling process behavior with existing runtime rights.
4. A subject controlling the execution environment or host.
5. A subject holding platform admin or identity-issuance rights.

Process-level isolation does not by itself prove defense against host admin rights. Processes on the same platform may share common dependencies.

Enforcement mechanisms must be chosen per incident model. Stronger boundaries still carry dependencies and costs, so they need risk justification and matching tests.

## 3. Architecture and ownership example

Consider an e-commerce platform with four services:

| Service | Task | Required data or permissions |
|---|---|---|
| Order | Manage orders and request payment processing | Order store; granted Payment API actions |
| Payment | Manage transactions and payment integrations | Transaction store; credentials to payment providers |
| Notification | Send requested notifications | Minimal delivery messages; rights to approved delivery channels |
| Reporting | Generate reports from published data | Projection data for reporting and reader scopes |

A **projection** is a data representation built for a specific read purpose, potentially containing only needed fields. It does not inherently need all source data.

### 3.1. Permitted business flows

```mermaid
flowchart LR
    U["User"] --> G["Entry point"]
    G --> O["Order"]
    O --> OD[("Order store")]
    O -->|"Authorized API"| P["Payment"]
    P --> PD[("Payment store")]
    P --> X["Payment provider"]
    O -->|"Minimal notification request"| E["Event system"]
    P -->|"Permitted outcome events"| E
    E --> N["Notification"]
    N --> M["Approved delivery channel"]
    E --> R["Reporting"]
    R --> RD[("Report store")]
```

The diagram depicts intended flows; it does not prove connections and permissions are currently restricted. Identity, secret, monitoring, backup, and administrative flows must be declared additionally as operational dependencies.

### 3.2. Business communication matrix

| Source | Target | Permitted actions | What must be denied |
|---|---|---|---|
| Order | Payment | Create or look up payments per API contract and granted scope | Directly altering completed status or calling admin functions |
| Payment | Provider | Assigned integration operations | Using credentials for ungranted functions |
| Order, Payment | Event system | Publish listed event types | Publishing to arbitrary channels or spoofing other sources |
| Notification | Notification intake channel | Consume scoped minimal tasks | Reading all business events or issuing payment commands |
| Notification | Delivery channel | Send content per job policy | Arbitrary connections to transaction stores or out-of-scope targets |
| Reporting | Reporting data channel | Receive selected data to build read views | Modifying source data or using report views to grant business rights |

This table does not automatically allow unlisted connections. Dependencies like name resolution, identity issuance, key retrieval, logging, and time sync must be defined separately per architecture.

### 3.3. Data permission matrix

| Identity | Order store | Payment store | Notification channel | Report store |
|---|---|---|---|---|
| Order runtime | Assigned business rights | No direct access | Publish only permitted types | No default access |
| Payment runtime | No direct modification | Assigned business rights | Publish only permitted types | No default access |
| Notification runtime | No direct access | No direct access | Consume and handle assigned jobs only | No default access |
| Reporting runtime | No direct modification | No direct modification | Does not claim read access to all notices | Only build, read, or serve rights per contract |

"No direct modification" does not mean full read permission. Read permissions also need clear purpose, data fields, organization, and access paths.

When data sharing is needed, prefer expressing it via an API contract, events, or approved scoped read views. What matters is permissions and evidence, not forcing every system onto one storage style.

## 4. Identity and authorization between services

### 4.1. Self-asserted names are not identities

A header containing `serviceName: Payment` or a field in a message does not prove the sender is Payment.

Identity must be verified through an architecturally approved mechanism, with a trusted issuer, lifecycle, and usage limits. Each service needs distinct differentiation for revocation, auditing, and permission scoping.

Credentials must be verified against audience and appropriate purpose. A credential for the notification channel does not inherently allow calling the payment API.

If connections traverse proxies, define who authenticates at each hop and how source info is reliably forwarded. Do not trust identity headers merely because they are present.

### 4.2. Channel authentication does not replace action authorization

Mutual endpoint authentication, such as mTLS when chosen, can help verify workload identity per issuance mechanism. Payment must still check whether Order is permitted to call the specific action.

An allow decision may require:

> **Valid service identity + action call permission + user delegation when needed + object and business conditions.**

Do not treat originating from an internal network or an authenticated service as sufficient to skip the remaining conditions.

### 4.3. Distinguishing technical caller from represented user

Order is the technical caller. A user may be the subject Order represents.

Payment needs to know when:

- An action runs under Order's internal permissions.
- An action must bind to a user and authorized scope.
- An automated job is permitted to run without a user session.
- Permissions must be re-checked before execution.

If Payment accepts a user ID arbitrarily set by Order without suitable verification, the system may use Payment's broader permissions to act outside the original subject's rights.

Conversely, do not forward user credentials arbitrarily to every service. Restrict destination, purpose, expiration, and data genuinely needed for delegation.

### 4.4. Valid permissions still form a risk scope

If Order is permitted to request payments, compromising Order can still cause harm within that permission.

Payment must independently check business conditions under its responsibility, such as transaction state and defined limits. However, if a fact is delegated to Order to decide, Payment still depends on that source's accuracy.

To restrict further, design controls matching the facts and objectives, rather than merely adding a connection or service authentication step.

## 5. Isolating data, messages, and secrets

### 5.1. Data ownership must be enforced

A service owns data when it is responsible for update rules and provides approved access paths. This must be reflected in actual permissions.

For example:

- Order does not directly alter transaction status in Payment's tables.
- Notification does not directly query payment records for message contents.
- Reporting receives only fields needed for reports, scoped by reader permissions.
- Runtime does not use schema-admin permissions unless required by its task.

A "read-only" account can still expose data if allowed to read too broadly. Permissions must consider actions, resources, fields, and data scopes.

### 5.2. Infrastructure can be shared while logical boundaries remain necessary

One database server may serve multiple services with distinct identities and permissions. In that case, verify:

- Read, write, and schema-change rights of each identity.
- Ability to switch roles or bypass policies.
- Backup, recovery, and copy-access rights.
- Who can modify entitlements.
- Shared resources and failures.

Splitting into multiple stores can change failure domains or admin rights, yet still needs proper configuration. If all stores share an uncontrolled admin identity, certain risks remain.

Do not assume a schema name or table prefix is a security boundary. It becomes a boundary only when permissions are enforced.

### 5.3. Service isolation and tenant isolation are two dimensions

Service isolation answers whether Notification can read Payment data. Customer-organization isolation answers whether a Payment action can affect another organization's transactions.

Both are needed if the system serves multiple organizations.

A valid Payment identity must still verify transaction scope. Never take organization IDs from unverified parameters and treat them as sufficient authorization.

### 5.4. Events are also a permission and data-sharing path

Determine:

- Who may publish which event types.
- Who may subscribe to which channels.
- Which identity verifies the source.
- Which fields comprise the payload.
- Whether events can duplicate or arrive out of order.
- Which business side effects processing creates.

For example, a notification request might contain event ID, notice type, order reference, recipient, and selected template values. It does not need payment keys or the entire customer profile.

A `source: Payment` field in the payload does not prove provenance. The system must combine publish permissions, verified identity, and intake rules.

If Notification is compromised, notification-intake rights must not become payment-command publication rights. Channels with different purposes must have corresponding permissions.

### 5.5. Secrets and the execution environment

Runtime identities may retrieve only secrets serving their exact tasks. Examine:

- Environment variables.
- Configuration files and mounted data volumes.
- Secret or identity issuance APIs.
- Diagnostic data, logs, and dumps.
- Host resource access permissions.
- Support tools and pipelines.

A secrets folder named after a service is insufficient if all processes can read it. Secret-delivery mechanisms must verify the subject, not just trust a caller-asserted service name.

Do not grant privileges or host resources beyond need and expect API checks to contain all consequences of a compromised process.

## 6. Resource isolation and dependency failures

### 6.1. A slow service should not exhaust all caller capacity

Specify:

- Limits on pending requests.
- Concurrent connections and jobs.
- Timeouts.
- Retry policies.
- How overload or uncertain outcomes are reported.
- Scope of potentially affected resources.

If Order waits indefinitely on Payment, Payment failures can exhaust threads or connections at Order. If all flows share one resource pool, incidents can spread to unrelated functions.

Network limits do not solve this problem automatically. Limits are needed at relevant execution points and resources.

### 6.2. Timeouts do not prove business operations did not occur

Suppose Payment sent a transaction to the provider, yet the response to Order was lost. Order must not automatically create a new logical transaction merely because it timed out.

Required:

- Stable business request identifier.
- Payload bound to that identifier.
- Uncertain state and lookup or reconciliation paths.
- Resend handling rules.
- Ways to prevent duplicate business effects.

Message transport or retry mechanisms do not replace these rules.

### 6.3. Shared resources are a boundary needing verification

CPU, memory, and scratch-space limits help restrict one service from exhausting resources. Consider total resources across all running instances, not just per-process limits with uncontrolled instance scaling.

Queues can also consume space and raise processing times. Set bounds, full-queue behavior, and accountable owners for backlogs.

Test with both the load-generating service and the protected service active together. Observing the noisy process throttled does not prove other functions still meet targets.

### 6.4. Cross-service recovery

Restoring individual stores from different points in time can cause:

- Order to think payment is unpaid while Payment executed it.
- Reporting to re-consume old events and double-count metrics.
- Notification to re-send already-sent content.
- Revoked permissions to return from old configurations.

Design recovery data points, event-processing states, business identifiers, and reconciliation. Never assume a simultaneous global snapshot exists unless the architecture provides one.

Before opening paths that can create new financial impacts, resolve uncertain transaction states per approved rules.

## 7. Illustrative security requirement set

Time and resource values in this section belong to a hypothetical profile. Confirm them against real system risks, capacities, and needs.

### 7.1. Identity, permissions, and data

| ID | Requirement | Acceptance criteria |
|---|---|---|
| ISO-01 | Every inter-service flow must have source, target, action, purpose, and owner in an approved matrix; ungranted flows must not be allowed automatically | Test Notification calling Payment, connecting to Payment store, or using admin paths; blocked at designed boundaries |
| ISO-02 | Each service has a distinct identity; credentials must be verified for issuer, audience, expiration, and purpose | Self-asserting names, using Notification credentials for Payment, or using expired/wrong-audience credentials grants no access |
| ISO-03 | Target services must check action and object permissions; when representing a user, verify appropriate delegation scope | Authenticated Order still cannot run admin actions or out-of-scope transactions; tampering with user or org IDs does not bypass permissions |
| ISO-04 | Runtime holds rights only on task-scoped data; no shared all-powerful identity across services | Notification cannot read or alter Payment store; Order cannot alter transactions directly; unauthorized role switching or schema changes are denied |
| ISO-05 | Event publish and consume rights must follow channel, type, and purpose; payloads contain only approved fields | Notification cannot consume all events, issue payment commands, or spoof sources solely via payload fields |
| ISO-06 | Secrets, files, and execution permissions must be scoped per service; runtime cannot self-issue another service's identity or secrets | With Notification rights, cannot retrieve payment keys, read Payment config areas, or request Payment rights via self-asserted names |
| ISO-07 | Data in transit between services and related stored copies must be protected per policy; decryption rights follow granted resources | Non-compliant connections are rejected; co-location in the same cluster does not grant read or decrypt rights to another service's data |

In ISO-03, "Order is authenticated" and "Order is allowed to operate on this transaction" are two different conclusions. Target services need basis for both when requirements demand them.

In ISO-04, if shared storage infrastructure is used, verify actual identity permissions—not just naming conventions or developer habits.

### 7.2. Resources, operations, and recovery

| ID | Requirement | Acceptance criteria |
|---|---|---|
| ISO-08 | Total Notification runtime in the test profile is capped at 2 vCPU and 1 GiB memory; when the queue is full, exhibit clear overload behavior without reporting success for dropped items | Generate load, inspect total resources and status; evaluate Payment concurrently under the load profile described below |
| ISO-09 | Synchronous Order-to-Payment calls wait at most 2 seconds; retry at most twice with the same business identifier, never creating a new transaction when outcome is uncertain | Simulate slow responses, lost responses after intake, and resends; status is queried or reconciled without duplicate effects |
| ISO-10 | Deployment identities, configs, and secrets must have separate scopes; Notification deployment rights do not alter Payment or identity-issuance policies | Using Notification pipeline rights to edit Payment configs, alter permissions, or read secrets is denied within the defined scope |
| ISO-11 | Revoking service identity or permissions must take effect on new operations within at most 60 seconds, including APIs, data connections, and related message consumption | Test over open connections, pooled connections, and active consumer sessions; after deadline, old rights are no longer accepted |
| ISO-12 | In the defined primary-store loss scenario, recover within 4 hours; agreed data groups have at most 15 minutes data loss; executed transactions and access rights must be reconciled before opening new-impact paths | Drills with varying data points and old events; no duplicate payments or reopening revoked rights |
| ISO-13 | Security events must carry verified service identity, action, resource, outcome, and correlation ID; services cannot alter another service's evidence | Sending fake source-name fields does not alter the source identity recorded by intake; unauthorized reads, edits, or deletes are blocked; no raw secrets logged |
| ISO-14 | If mandatory identity, permission, or scope cannot be verified, target services do not default to allow; any cached decisions must have conditions and max age matching revocation requirements | Simulate dependency failures, expired caches, and missing data; no out-of-scope operations, proper errors, and operational signals |

Measurement profile accompanying ISO-08 in the example: 15 minutes, Payment receives 20 requests per second, provider simulated at 100 ms latency, Notification holds 1,000 queued jobs. Test target is 95% of Payment responses within 1 second under those conditions. Record version, environment, and measurement error; do not extrapolate this target to all production loads.

In ISO-09, retry count means at most two retries after the initial call. Wait intervals and retryable conditions must follow design; do not retry every permission error or every business outcome.

In ISO-11, rotating a connection account's password does not necessarily terminate permissions of already-open connections. Suitable revocation enforcement mechanisms and tests of new operations on those exact connections are required.

A credential auto-expiring after 5 minutes does not prove a 60-second revocation requirement is met. Additional mechanisms or requirement adjustments per proper authority are needed.

ISO-12 does not use business data-loss limits as an excuse to skip executed transactions or reopen old rights. If reconciliation sources are insufficient, keep relevant paths from creating new impacts per approved plan.

### 7.3. Failure behavior and emergency privileges

Define beforehand:

- If a target is unavailable, does the source hold, reject, or move jobs to which state?
- If queues are full, can more items be accepted?
- When credentials expire, through what mechanism are they re-issued?
- When permission evidence is lacking, how are requests denied?
- Who may use emergency rights, for how long, and with what evidence?
- When a flow is temporarily opened, what are auto-expiration or revocation conditions?

Do not switch from API calls to direct Payment-store access merely because the API is failing if that path is unengineered and unapproved. Doing so can bypass the very isolation boundary needing protection.

## 8. Independence assumptions and common failure causes

Identify permissions capable of crossing multiple boundaries:

| Shared dependency or privilege | Residual risk to consider |
|---|---|
| Identity issuer | Mis-issuance or compromise can let services spoof legitimately |
| System-wide pipeline | One change can alter multiple codebases, configs, and policies |
| Infrastructure administration | Can impact runtime environments, networks, stores, and secrets |
| Shared OS or execution platform | A process-escape bug can affect other services |
| Shared database | Admin rights, resources, or outages can affect multiple datasets |
| Shared key, backup, and log stores | One broad permission can read or destroy multiple protective sources |

Independence cannot be concluded merely because services have separate names, releases, or code repos. Check who actually holds rights to alter boundaries and under what conditions.

Every isolation decision must record the incident types addressed and risks that must be managed at other levels.

## 9. Verifying isolation boundaries

### 9.1. Testing with exact service permissions

An important test is executing out-of-task actions using actual runtime permissions in a controlled environment.

Do not use a test account weaker than runtime and conclude runtime is restricted. Also do not use system-wide admin rights in place of a process-level incident model.

Example for Notification:

- Read Payment secrets.
- Request Payment identity issuance.
- Call payment-creation or admin APIs.
- Connect directly to the transaction store.
- Consume out-of-scope event channels.
- Publish a command asserting source Payment.
- Edit another service's logs.
- Use runtime rights to alter configurations or releases.

Each action must be denied at the designed boundary, with evidence containing no secrets. Legitimate notification-sending actions must still work.

### 9.2. Test matrix

| Test | Boundary verified | Expected outcome |
|---|---|---|
| Notification calls Payment with its own identity | Identity and API permissions | Cannot perform payment actions |
| Notification self-asserts Payment in header or payload | Identification source | Self-asserted name grants no permission and does not alter recorded identity |
| Using event-channel credentials to call Payment | Audience and purpose | Denied |
| Order calls granted action on in-scope transaction | Valid path | Succeeds per business rules |
| Order calls admin action or swaps out-of-scope object | Target rights and delegation | Denied despite valid Order identity |
| Notification runtime reads Payment tables or data areas | Data permissions | Cannot read, alter, or switch to a privileged role |
| Reporting uses read view to modify source data | Data ownership | Prohibited |
| Notification consumes unlisted channel or publishes payment command | Event permissions | Blocked by identity and channel |
| Access out-of-task secret areas or host resources | Execution and secrets | No access within defined model |
| Revoke rights while data and consumer connections stay open | Permission lifecycle | New operations no longer use old rights after 60 seconds |
| Payment slow or response lost after intake | Dependency failure | Order does not wait forever or arbitrarily create new logical transactions |
| Notification under heavy load while Payment serves reference load | Resources and cascading failure | Notification bounds and Payment targets met for test profile |
| Notification pipeline edits Payment or identity policies | Administration and release | Denied within stated permission scope |
| Restore stores from different timestamps and replay events | Recovery and business effects | No duplicate transactions or aggregate metrics violating rules |
| Permission dependency unavailable or cache expired | Failure behavior | No default-allow; proper status and alerts |

A blocked network path is evidence, yet insufficient to skip permission checks at the target service. Verify the authorization layer with connectivity reaching the target via an allowed test path.

Conversely, API denial does not prove direct store access paths are isolated. The matrix must cover those independent paths.

### 9.3. Testing live connections and in-flight jobs

Permission revocation must check:

- A new API call on a reused connection.
- A new query in a database connection pool.
- A subsequent message consumption.
- Background jobs queued before revocation.
- Permissions cached at proxies, services, or helper libraries.

Operations that already caused external effects before revocation do not undo themselves. Separate rules are needed for stopping, reconciling, or continuing in-flight work.

Do not claim full revocation just because new credentials fail to log in while old connections keep executing new operations.

### 9.4. Testing resources and timing under proper conditions

For the ISO-08 profile, record:

- Total resources of all in-scope Notification instances.
- How load and queue depth are sustained during measurement.
- Payment load, simulated provider latency, and test duration.
- Latency distribution, errors, and rejected requests.
- Status when the queue is full.
- Limit-exceeding events and post-load recovery behavior.

In the hypothetical measurement phase, keep the Notification queue at target depth to observe resource contention, rather than injecting one batch and letting the queue drain before measuring.

Results must distinguish impacts within the service from impacts on the shared platform. If the platform runs out of resources outside bounded parts, update assumptions and design.

### 9.5. Evidence must have clear limits

Each result must bind to:

- Requirement ID, scenario, and test ID.
- Version, environment, and permission configuration.
- Actual identities and permissions used.
- Synthetic data, failure conditions, and load.
- Expected and actual outcomes.
- Untested areas or areas needing independent verification.

A test controlling the Notification process does not prove defense against subjects controlling the host or identity issuer. Those scopes must be evaluated separately.

## 10. Illustrative isolation decision record

The following YAML example describes the Notification scope under design. It does not represent a specific platform configuration or verified outcome:

```yaml
decisionId: ISO-DEC-NOTIFICATION-001
decisionStatus: selected-for-verification
service: Notification

failureModel:
  assumedCapability: "Subject controls process behavior with Notification runtime permissions."
  notClaimed:
    - "Compromising host or execution platform."
    - "Compromising identity issuer."
    - "Holding system-wide administrative privileges."

identity:
  principalReference: notification-runtime
  cannotSelfAssignOtherServiceIdentity: true

allowedBusinessFlows:
  - destination: notification-request-channel
    actions:
      - consume-assigned-message-scope
  - destination: approved-delivery-channel
    actions:
      - send-approved-notification

operationalDependencies:
  - own-identity-lifecycle
  - scoped-secret-delivery
  - approved-name-resolution
  - protected-security-event-collection

forbiddenCapabilities:
  - direct-payment-database-access
  - payment-api-operation
  - payment-secret-access
  - publish-payment-command
  - alter-other-service-deployment
  - alter-other-service-audit-records

dataScope:
  input: approved-notification-fields
  excludes:
    - payment-credentials
    - full-customer-profile
    - unrestricted-payment-events

resourceProfile:
  aggregateMaxVcpu: 2
  aggregateMaxMemoryMiB: 1024

requirements:
  - ISO-01
  - ISO-02
  - ISO-04
  - ISO-05
  - ISO-06
  - ISO-08
  - ISO-10
  - ISO-11
  - ISO-13
  - ISO-14

verificationPlan:
  - TC-NOTIFY-PAYMENT-API-DENIAL
  - TC-NOTIFY-PAYMENT-DATA-DENIAL
  - TC-NOTIFY-IDENTITY-SPOOF-DENIAL
  - TC-NOTIFY-TOPIC-SCOPE
  - TC-NOTIFY-RESOURCE-CONTAINMENT
  - TC-NOTIFY-LIVE-CONNECTION-REVOCATION

commonDependencies:
  - identity-authority
  - runtime-platform
  - deployment-governance
  - event-platform

residualConcerns:
  - "Data genuinely needed for notifications remains within runtime rights."
  - "Abuse of valid sending rights requires separate business and operational controls."

responsibility:
  riskOwnerRole: customer-notification-business-owner
  controlOwnerRole: notification-platform-owner
```

The record shows what Notification may do, may not do, and which assumptions limit conclusions. A label like "split into services" does not carry that information.

Every permission or dependency must map to runtime configuration and evidence. A test plan in YAML is not a passing result.

### 10.1. Linking to assets, risks, and requirements

Traceability chain example:

> **Asset:** payment credentials.  
> **Threat:** Notification process is controlled and attempts to obtain Payment keys.  
> **Risk:** notification-sending rights turn into financial-operation capabilities.  
> **Decision:** separate identities, secret scopes, network rights, and identity-issuance mechanisms.  
> **Requirements:** ISO-01, ISO-02, ISO-06.  
> **Evidence:** attempt secret retrieval, spoof Payment, and call forbidden targets using exact Notification rights.  
> **Limit:** does not claim protection against subjects with admin rights over the secret-delivery source.

Traceability must read both from scenarios to requirements and from requirements back to protection objectives.

## 11. Trade-offs and lifecycle management

### 11.1. Deciding isolation by consequence

Increasing separation can add costs:

- More identities and credential lifecycles.
- More permission policies and operational paths.
- Projections or events needing reconciliation.
- Latency, dependency failures, and harder recovery mechanisms.
- Larger testing and monitoring demands.

Ask which impact path a new isolation layer reduces, whether it is verifiable, and who maintains it.

Splitting every function into a service is unnecessary for security. Nor can permission boundaries be dropped merely because components are built by the same dev team.

### 11.2. Distinguishing protection levels from evidence levels

Separating identities and permissions is a protective design change. Testing unauthorized calls and reviewing configs is gathering evidence.

Both must align:

- A design with many boundaries yet untested provides no certain conclusion.
- A good test report does not create least privilege absent from the system.
- Independent review may be needed when consequences or policies demand, yet still needs clear scope.

Target post-design risk differs from residual risk assessed from evidence. Never equate "deployed" with "requirements met".

### 11.3. Changes requiring review

| Change | Content to examine |
|---|---|
| Adding a service or call path | Source, target, permission, and dependency matrix |
| Adding a background job or event channel | Source, recipients, data, duplication, and ordering |
| Adding data to payloads | Disclosure scope and actual recipient needs |
| Sharing an identity or connection library | Accumulated permissions and revocation effectiveness |
| Changing storage infrastructure | Permissions, shared data, backups, and resources |
| Changing user delegation | Audience, scope, and permissions at execution time |
| Changing execution platform or pipeline | Admin boundaries and common failure causes |
| Changing timeouts, retries, or recovery | Duplicate business effects and uncertain states |
| Incidents or tests contradicting assumptions | Blast scope and residual risk |

When retiring a service, revoke remaining identities, secrets, data rights, event channels, and configurations. Stopping a process does not automatically delete all granted permissions.

### 11.4. Decisions and exceptions

If a temporary flow requires permissions exceeding the matrix, the exception record must include:

- Source, target, action, and data.
- Rationale, risk, and accountable owner.
- Appropriately authorized approver.
- Expiration, compensating measures, and revocation method.
- Evidence or exit conditions.

Do not let a temporary permission become permanent by default due to lack of tracking. For requirement sources disallowing waivers, comply or change scope under proper authority.

The risk owner manages decisions on consequences and residual risk. Control owners maintain individual boundaries, while shared administrative rights must be governed at an appropriate level.

### 11.5. Metrics to help find gaps

Track:

- Actual flows missing from the approved matrix.
- Identities shared across multiple services.
- Data or secret rights exceeding task needs.
- Event channels lacking owners or payload scopes.
- Connections continuing to use old rights past limits.
- Evidence affected by changes.
- Expired exceptions and rights of retired services.

For example:

> Ratio of inter-service flows with valid permission decisions = number of actual in-scope flows with confirmed source, target, permissions, and owner / total flows discovered in the same scope and timeframe.

The denominator must come from suitably discovered flows, not only those already documented. The metric reflects observed scope, not proof that every path has been found.

## 12. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Separating processes while keeping system-wide rights | Compromising one service impacts widely | Separate identities, rights, and secrets by task |
| Trusting service name in headers | Callers can spoof sources | Verify identity through trusted mechanisms |
| Skipping authorization because mTLS exists | Valid callers still act out of scope | Check actions, objects, and delegation at target |
| Letting services call each other's stores directly | Bypasses rules and hinders change isolation | Choose clear sharing contracts and data permissions |
| Granting read-only yet allowing all data reads | High disclosure risk remains | Limit resources, fields, and purposes |
| Restricting network yet sharing all secrets | Exposed credentials open other paths | Combine network limits with secret and identity scopes |
| Consuming all events for dev convenience | Services receive unneeded data and rights | Separate channels, types, and payloads |
| Creating new transactions on timeout | Can duplicate effects that already occurred | Use stable IDs and reconciliation |
| Limiting per process while scaling instances unbounded | Total resources still exhaust platform | Set and measure aggregate resource budgets |
| Rotating credentials without checking old connections | Old rights stay active | Test new operations on open channels |
| Restoring stores and opening immediately | Divergent states or events cause duplicates | Reconcile before creating new effects |
| Calling microservices absolutely independent | Overlooks shared admin rights and platforms | Record common failure causes and evidence limits |

## 13. Applied exercise

A system consists of Order, Payment, and Notification. All three share a database account able to read and write every table. All secrets sit in the same configuration area.

Payment trusts service-name and user-ID fields in requests. Notification consumes all event channels. When Payment is slow, Order waits indefinitely and then creates a new transaction. One pipeline can edit every service. The team thinks isolation is achieved because each service runs in its own deployment unit.

Tasks:

1. Choose an incident model for Notification and state the scope to contain.
2. Build three rows of an allowed communication matrix and three actions that must be denied.
3. Write requirements for identity, data permissions, and secrets.
4. Design one spoofed-identity test and one Payment-store access test.
5. Write requirements for timeouts, resends, and uncertain states.
6. Name one shared dependency remaining after separating runtime rights.

### Self-check hints

- Assume a subject controlling the Notification process with runtime permissions, excluding host admin rights.
- Notification needs to consume tasks and use approved delivery channels. It does not need to read Payment's store, retrieve payment keys, or issue financial commands.
- Self-asserted service names and user IDs cannot verify origin or delegation.
- Distinct identities and checks at Payment are needed, plus scoped data rights and secret delivery.
- Tests must use exact Notification permissions, including requesting other identities, calling Payment, and reading data.
- Order needs timeouts, retry limits, and stable business IDs. Uncertain outcomes must be queried or reconciled, not turned into new transactions.
- Pipelines or platform admin rights can still be shared impact points requiring separate management.
- Splitting deployment units is only part of design; evidence is required for claimed boundaries.

## 14. Lesson deliverables

For a specific set of services, learners need to produce:

1. List of tasks, assets, and incident models.
2. Matrix of sources, targets, actions, and permitted rights.
3. Data, event, secret, and admin permissions per service.
4. Requirements for resources, dependency failures, revocation, and recovery.
5. Tests of valid paths and out-of-task operations using exact runtime permissions.
6. Records of protection bounds, common dependencies, evidence, and residual risk.
7. Update and revocation rules when services change or retire.

Results must answer: **which service may do what with which assets, which boundary enforces that limit, what can still be affected if one service is compromised, and what evidence confirms the claimed isolation scope**.
