# Drawing the Deployment Architecture and Processing Flows of Critical Functions

When a service experiences an incident, the on-call engineer must quickly answer three questions: which functions are affected, which components do user requests pass through, and which component or dependency might be the root cause. Having only a high-level overview diagram with a few boxes labeled "frontend", "backend", and "database" makes it difficult for the team to determine the fault scope, data path, failure domain, or recovery order.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, assessing operational readiness covers ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response. Deployment architecture diagrams and processing flows of critical functions serve as the evidence connecting those elements. They help the team understand where the service is deployed, which components depend on one another, where data travels, and what happens when a link slows down or stops working.

This lesson explains how to select the functions to document, gather information, draw the appropriate views, verify the diagrams against the real system, and use the results in an Operational Readiness Review (ORR). The diagrams and component names in the examples are illustrative models; when applying them, replace them with evidence from the specific service.

## 1. Two Complementary Views

### Deployment Architecture

Deployment architecture describes where software and infrastructure components are placed, which boundaries they connect across, and how they are operated. This diagram answers:

- Which account/project, environment, region, zone, or cluster do workloads run in?
- Through which DNS, load balancer, gateway, or endpoint do users and external systems enter the service?
- Which services, workers, databases, queues, caches, and storage systems exist?
- How are components distributed, replicated, scaled, and failed over across zones/regions?
- Where are network, identity, and access boundaries located?
- Which shared dependencies or single points of failure could affect multiple functions?

This view helps clarify the footprint, failure domains, redundancy capacity, and blast radius when an infrastructure component fails.

### Processing Flow

Processing flow describes how a function performs its work from the moment it is triggered until it produces an outcome. It focuses on interaction order, business decisions, synchronous calls, asynchronous events, transaction boundaries, and error handling.

A processing flow diagram answers:

- Who or which system initiates the action?
- Which authentication, validation, processing, and data storage steps does the request go through?
- Which component calls which component, and over what protocol?
- Which steps are synchronous and which run asynchronously?
- When does the system confirm success to the user?
- If a step fails, how are data and business state handled?

A single function can span multiple deployment components, and a single deployment component can serve multiple functions. Therefore, the two views cannot replace each other. The deployment diagram shows where components reside; the processing flow shows how they collaborate to produce a result.

## 2. Selecting Critical Functions to Document

You do not need to diagram every endpoint or internal operation right away. Prioritize functions whose disruption or incorrect processing would cause significant impact to users, data, revenue, or operational obligations.

Selection criteria include:

- **Importance to users:** Is the function on a critical journey such as login, payment, ordering, lookup, or data update?
- **Impact severity:** Does an error prevent users from completing work, cause data loss, or produce incorrect results?
- **Service objectives:** Does the function have its own SLI/SLO or contribute heavily to the service's SLO?
- **Dependencies:** Does the function cross multiple systems, providers, or failure domains?
- **Operational risk:** Does it process transactions, sensitive data, background jobs, or actions that are hard to reverse?
- **Incident history:** Has the function previously been a source of errors, latency, or critical alerts?

For example, for an e-commerce platform, the flows that usually need prioritization are login, product search, ordering, payment, order status updates, and refunds. A rarely used administrative function can still be critical if it is the only path to restore data or manage access permissions.

List functions by criticality and link each function to existing SLIs/SLOs, owners, and runbooks. This selection helps bound the initial scope, which can later expand based on risk and operational evidence.

## 3. Defining Scope and Diagram Components

Before drawing, agree on which service, version, environment, and functions the diagram represents. A diagram without a clear scope is easily mistaken for describing all of production when it actually depicts only one flow or one region.

### Starting from Service Boundaries

Record:

- Service name and owner.
- Environment or environments being documented.
- Relevant application version or commit/release.
- Region, zone, cluster, and account/project.
- Functions or user journeys in scope.
- External systems considered dependencies.
- Last updated date, verifier, and data sources.

Clearly define which boundaries are managed by the team, which are external services, and which are shared platform components. These boundaries matter when determining change authority, support contacts, and escalation paths during incidents.

### Common Component Groups

| Group | Examples | Information to Show |
|---|---|---|
| Entry points | DNS, CDN, WAF, load balancer, API gateway, ingress | Traffic path, serving region, health check, policy |
| Applications | Web frontend, API service, microservice, serverless function | Role, runtime, replicas, version, owner |
| Background jobs | Worker, scheduler, consumer, batch job | Trigger, concurrency, queue, retry, and schedule |
| Data | Database, replica, cache, object storage, search index | Location, data type, consistency, backup |
| Messaging | Message broker, event stream, service mesh | Topic/queue, protocol, delivery semantics |
| Identity and security | Identity provider, IAM, secrets manager, KMS | Trust boundary, service identity, key reference |
| External dependencies | Payment gateway, email/SMS, SaaS, partner API | Owner, SLA, timeout, quota, escalation |
| Operations | Monitoring, logging, tracing, alert manager | Signal sources, alert destinations, runbook links |

Include only the components needed to explain the function or risk under review. Avoid turning the diagram into an inventory of every resource in a cloud account.

### Distinguishing Logical Components from Deployment Resources

A single service name in the logical architecture may be deployed as multiple replicas, pods, VMs, or functions. Conversely, one cluster may host multiple workloads. Represent the right level:

- Logical diagram: services, functions, APIs, queues, and data stores.
- Deployment diagram: accounts/projects, networks, regions/zones, clusters, workloads, and resources.
- Flow diagram: actors, messages, calls, decisions, and outcomes over time.

When a logical diagram maps to deployment resources, use consistent names or IDs so on-call engineers can trace from a business component to where it runs. If a box represents multiple replicas, state the count or scaling policy explicitly instead of letting readers guess.

## 4. Drawing the Deployment Architecture

A useful deployment diagram must show traffic paths and deployment boundaries clearly enough to understand fault zones, connection points, and scaling behavior.

### Information to Gather

For each critical component, gather:

- Name, business role, and owner.
- Environment, account/project, and provider.
- Region, zone, cluster, namespace, or runtime.
- Replica/instance count and autoscaling policy.
- CPU, memory, quotas, or critical limits if needed for capacity review.
- Ingress/egress, port/protocol, and network boundaries at an appropriate level of detail.
- Endpoints and direct dependencies.
- Health checks, load balancing, failover, and deployment strategy.
- Infrastructure declaration source (IaC/manifest) and running version.

Do not include secrets, tokens, private keys, or credentials in diagrams. If you need to indicate where secrets are provisioned, write the secret management service name and a safe reference.

### Grouping by Boundaries

Group components by meaningful boundaries:

1. Users or external calling systems.
2. Public entry points or private endpoints.
3. Network boundaries and deployment zones.
4. Application workloads and background jobs.
5. Data and shared services.
6. External systems.
7. Observability and management systems.

Label each component group with its environment, region, and zone. If a workload runs multi-zone, show its distribution. If there is a DR region, show replicas, backups, or standby workloads along with activation conditions. Do not draw failover arrows if that mechanism has not been implemented or verified.

### Deployment Architecture Example

The diagram below illustrates an ordering service running in a primary region, distributed across two zones, using a database, a queue, and external services. The labels are illustrative only.

~~~mermaid
flowchart TB
    USER[User] --> DNS[DNS / CDN / WAF]
    DNS --> LB[Load balancer / API Gateway]
    subgraph PROD[Production - Primary Region]
        subgraph ZA[Availability Zone A]
            APIA[Order API replica A]
            WORKA[Order Worker A]
        end
        subgraph ZB[Availability Zone B]
            APIB[Order API replica B]
            WORKB[Order Worker B]
        end
        LB --> APIA
        LB --> APIB
        APIA --> DB[(Order Database)]
        APIB --> DB
        APIA --> Q[Message Queue]
        APIB --> Q
        Q --> WORKA
        Q --> WORKB
        WORKA --> DB
        WORKB --> DB
        APIA --> CACHE[(Cache)]
        APIB --> CACHE
    end
    WORKA --> PAY[Payment Provider]
    WORKB --> PAY
    WORKA --> MSG[Email / Notification Provider]
    WORKB --> MSG
    APIA -. telemetry .-> OBS[Logs / Metrics / Traces]
    APIB -. telemetry .-> OBS
    WORKA -. telemetry .-> OBS
    WORKB -. telemetry .-> OBS
~~~

When adapting this example into a real diagram, add the account/project, necessary subnets or network boundaries, actual regions/zones, replica policies, data store locations, service owners, and shared dependencies. Clearly indicate if the database or cache resides in only a single zone, as that can limit fault tolerance.

### Showing Scalability and Failure Domains

The diagram should answer:

- When load increases, which components scale horizontally/vertically and what are the limits?
- Does the load balancer remove unhealthy instances?
- Does the database have replicas, automatic failover, or manual procedures?
- Can the queue accumulate messages when workers stop?
- Are there quotas or connection limits on external services?
- Can a single region or shared dependency stop the entire function?

Do not equate having multiple replicas with high availability. If all replicas depend on a single-zone database, a single DNS zone, a single KMS endpoint, or a single provider, that can still be a single point of failure. Document failure domains and shared dependencies explicitly.

## 5. Drawing End-to-End Processing Flows for Critical Functions

A processing flow should start from the user's goal and end at the outcome committed by the system. Do not draw only a chain of API calls; show business decisions, data updates, and confirmation points.

### Identifying Actors and Triggering Events

An actor can be a user, a partner system, a schedule, or a worker. The triggering event should be explicit, such as "user submits a valid order request" rather than "API is called".

Identify input preconditions, identity, permissions, required data, and pre-processing state. If a flow has multiple entry points, draw separate flows or show the branches clearly.

### Documenting Processing Order and Transaction Boundaries

For each step, record:

- Executing component.
- Business action or decision.
- Data read or written.
- Synchronous call or asynchronous message.
- Success and failure conditions.
- Timeout, retry, idempotency, or deduplication mechanism.
- Result returned to the user or passed to the next step.

Distinguish among "request received", "transaction recorded", "processing completed", and "completed with external systems". These states are not synonymous. For example, an API may return HTTP 202 after writing a request to a queue; that only confirms acceptance, not that payment or delivery has finished.

### Synchronous and Asynchronous Flows

In a synchronous flow, the caller waits for the result from the dependency. Latency or errors in the dependency can directly impact user experience. Show timeouts, retries, circuit breakers, and overall processing deadlines.

In an asynchronous flow, the caller usually receives an acknowledgment after the event or job is durably recorded. Workers process it afterward. Show the queue/topic, consumer, delivery semantics, retry, dead-letter queue, replay, and how the user checks the final status.

A message broker does not by itself guarantee exactly-once business execution. Many systems provide at-least-once delivery, so consumers need idempotency or reconciliation mechanisms to handle duplicate messages.

### Sequence Diagram Example: Placing an Order

The following flow illustrates a common design pattern. A real system may use a different architecture; accurately reflect the actual sequence and commitments.

~~~mermaid
sequenceDiagram
    actor User as User
    participant API as Order API
    participant Auth as Identity Service
    participant DB as Order Database
    participant Q as Message Queue
    participant Worker as Payment Worker
    participant Pay as Payment Provider
    participant Notify as Notification Service

    User->>API: Submit order request + idempotency key
    API->>Auth: Authenticate and check permissions
    Auth-->>API: Valid identity
    API->>DB: Validate and create order in PENDING state
    API->>DB: Write outbox event in same transaction
    DB-->>API: Commit succeeds
    API-->>User: Return order ID and PENDING status
    Q->>Worker: Deliver event from outbox
    Worker->>Pay: Request payment
    Pay-->>Worker: Payment result
    Worker->>DB: Update order status
    Worker->>Notify: Request notification delivery
    Notify-->>User: Result notification
~~~

The diagram should be augmented with failure branches: authentication failure, database write failure, unpublished event, payment timeout with unknown outcome, duplicate message delivery, and notification failure. In particular, a timeout from the payment provider does not necessarily mean payment failed; the system may need to query status or reconcile before retrying.

### Flowchart Example: Order Processing State

~~~mermaid
flowchart TD
    A[Receive order request] --> B{Valid authentication?}
    B -- No --> X[Return authentication error]
    B -- Yes --> C{Idempotency key already processed?}
    C -- Yes --> D[Return stored result]
    C -- No --> E[Validate data and inventory]
    E --> F{Can order be created?}
    F -- No --> Y[Return business error]
    F -- Yes --> G[Write PENDING order and outbox event]
    G --> H{Commit succeeds?}
    H -- No --> Z[Return error / allow safe retry]
    H -- Yes --> I[Return PENDING order ID]
    I --> J[Worker processes payment]
    J --> K{Payment result?}
    K -- Success --> L[Update CONFIRMED]
    K -- Explicit failure --> M[Update PAYMENT_FAILED]
    K -- Unknown --> N[Reconcile / query status]
    L --> O[Notify result]
    M --> O
    N --> J
~~~

The "Unknown" branch must limit the number of status queries and have an escalation procedure when the status cannot be determined. Do not automatically repeat a payment request without knowing whether the provider already processed the previous attempt.

## 6. Documenting Dependencies and Criticality

A dependency is a component or system that a function needs to complete its work. A dependency may reside within the same service, be provided by an internal platform, or belong to a third party.

### Classifying Dependencies

| Type | Examples | Operational Question |
|---|---|---|
| Runtime dependency | Database, cache, queue, identity, payment API | If unavailable, which functions stop or degrade? |
| Control-plane dependency | DNS, secrets manager, KMS, container registry, deployment platform | Can we deploy, authenticate, scale, or recover when this component fails? |
| Data dependency | Master data, search index, object storage, data stream | Is data fresh, accurate, and available enough? |
| External dependency | Payment provider, email/SMS, SaaS, partner | What are the SLA, quota, support, and escalation paths? |
| Human/operational dependency | On-call, approver, support team, manual procedure | Are the right people and permissions available when action is needed? |

Some dependencies are not on the per-request path yet remain critical during incidents. For instance, KMS might not be called on every data read, but if KMS is unavailable during database recovery, the DR procedure can fail.

### Assessing Criticality

For each dependency, document:

- Which functions depend on it.
- Whether it is mandatory for completion or the function can degrade.
- Whether calls are synchronous or asynchronous.
- Importance to SLIs/SLOs.
- Timeouts, retries, quotas, and limits.
- How failures are detected and who receives alerts.
- Fallback, cache, queue, circuit breaker, or alternative options.
- Internal owner and vendor support contact.
- Data consequences if the dependency responds slowly, duplicates work, or returns wrong results.

A simple classification can be used:

- **Critical:** A critical journey cannot complete if the dependency fails; requires clear alerting, runbooks, and mitigation.
- **Important:** The function may degrade or slow down, but there is a way to maintain partial service.
- **Optional:** Secondary functionality can be disabled or deferred without corrupting the core transaction.

Criticality must be tied to each function. The same email delivery service may be optional for placing an order yet critical for confirming a security action. Do not assign criticality solely by product name or vendor contract.

### Sample Dependency Table

| Dependency | Using Function | Criticality | Failure Modes to Consider | Controls to Document |
|---|---|---|---|---|
| Identity provider | Login, API auth | Critical for protected flows | Timeout, token rejection, key rotation failure | Appropriate cache/JWKS, timeout, alert, safe fallback |
| Order database | Create and read orders | Critical | Connection loss, failover, locks, connection exhaustion | Replica, backup, pool limit, restore runbook |
| Message queue | Background job processing | Critical for async steps | Queue unavailable, backlog, duplicates, poison message | Retry policy, DLQ, idempotency, lag alert |
| Payment provider | Collect payment | Critical for payment | Timeout, quota, unknown status | Idempotency, status inquiry, reconciliation, escalation |
| Notification provider | Send email/SMS | Can be optional after order recorded | Rate limit, outage, bounce | Queue, retry, DLQ, resend |

## 7. Showing Failures, Timeouts, and Degradation Behavior

Diagrams that show only the happy path are insufficient for readiness. Operators need to know where failures can occur and how the system will respond.

### Common Failure Modes

- **Unavailable:** The dependency refuses connections or fails immediately.
- **Slow response:** The dependency responds too slowly, holding connections/threads and causing cascading congestion.
- **Partial failure:** A subset of replicas, zones, or partitions fails while the rest keep operating.
- **Stale data:** Replicas or caches are behind, causing business decisions based on outdated data.
- **Duplicate delivery:** Messages are processed multiple times or callers resend requests after timeouts.
- **Unknown outcome:** The caller does not know whether the operation was executed by the dependency.
- **Capacity exhaustion:** Exhaustion of connections, threads, queue quotas, storage, or rate limits.
- **Credential/configuration failure:** Expired secrets, broken certificates, policy changes, or misconfiguration.
- **Cascading failure:** Retries, long timeouts, or backlogs cause failures to spread to other components.

For each failure mode, document detection signals, user impact, mitigation, responder, and recovery criteria.

### Timeouts and Retries

Timeouts must be set according to the end-to-end latency budget. If a request has a 3-second deadline, three sequential dependencies cannot each wait 3 seconds. Allocate timeouts per step, accounting for network and processing time, and propagate deadlines or cancellations where supported by the platform.

Retries can overcome transient errors but can also amplify load. Ensure you:

- Retry only errors likely to be transient and operations safe to repeat.
- Use retry count limits, backoff, and jitter.
- Enforce a retry budget and overall deadline.
- Avoid simultaneous retries across multiple layers that multiply request volume.
- Use idempotency keys or deduplication for write operations.
- For unknown outcomes, query or reconcile status before resending.

### Circuit Breakers, Bulkheads, and Fallbacks

- **Circuit breaker:** Temporarily stops calling a failing dependency to avoid adding load; requires a half-open state and recovery criteria.
- **Bulkhead:** Isolates connection pools, threads, or queues so one dependency cannot exhaust resources for the entire service.
- **Fallback:** Uses cached data, recent results, or alternative functions when appropriate. Fallbacks must state their limits and must not corrupt business logic.
- **Rate limit / load shedding:** Limits traffic when nearing capacity to protect core functions.
- **Queue and DLQ:** Decouples processing from user requests and retains failed messages for investigation and controlled replay.

Not every function should fail open. For access checks or financial transactions, allowing execution when a security dependency is unavailable can create serious risk. Explicitly record the fail-open/fail-closed choice and its approver.

### Sample Failure Analysis Table

| Failure Point | Symptoms | Impact | Expected Behavior | Evidence |
|---|---|---|---|---|
| Identity timeout | Login/API slow or failing | Unable to authenticate | Short timeout, alert, policy-compliant cache/token handling | Outage test, latency dashboard |
| Database unavailable | Order read/write fails | Unable to create or look up orders | Appropriate failover/rollback, preserving integrity | Restore/failover exercise |
| Payment timeout | Payment status unknown | Risk of double charging or stuck orders | Inquiry/reconciliation before retry | Idempotency and unknown-status tests |
| Queue backlog | Orders stay pending too long | Delayed confirmation | Lag/age alerts, consumer scaling, DLQ | Backlog and replay drill |
| Notification outage | Cannot send email/SMS | Users receive updates late | Retain jobs and retry with limits | Retry/DLQ test |

## 8. Ensuring Consistency Between Diagrams, Data, and Live Systems

Diagrams are trustworthy only when reconciled against actual deployments. Diagrams drawn from memory or intended architecture can omit legacy resources, new dependencies, or data flows introduced after go-live.

### Gathering Evidence from Multiple Sources

Common sources include:

- Infrastructure as Code, manifests, and pipelines: desired configuration and declared changes.
- Cloud inventory or management APIs: actual resources, regions, networks, and provisioned services.
- Cluster/runtime inventory: workloads, replicas, namespaces, versions, and status.
- Service catalog / CMDB: owners, service relationships, and classifications.
- API specifications and contracts: interfaces, protocols, and dependencies.
- Distributed traces: actual request paths and per-span durations.
- Application logs and audit logs: execution branches, errors, and change operations.
- Metrics and dashboards: traffic, latency, saturation, error rates, and queue lag.
- Network flow or service mesh telemetry: connections between workloads and endpoints.
- Vendor documentation: limits, serving regions, SLAs, and support.

No single source is complete on its own. IaC describes desired state but may miss drift; traces show only paths observed during the collection window; a service catalog may have stale owners. Cross-check sources and clearly mark unverified items.

### Diagram Verification Process

1. Choose a specific function and environment.
2. Trace the request or event from its trigger to its outcome.
3. Reconcile each component against inventory and runtime configuration.
4. Compare calls shown on the diagram against traces, logs, or network flows.
5. Verify data stores, transaction boundaries, and synchronous/asynchronous mechanisms.
6. Check whether declared dependencies are actually called, and whether any undocumented dependencies exist.
7. Verify owners, alerts, and runbooks for critical components.
8. Record the verification date, verifier, evidence sources, and discrepancies to resolve.

If a dependency cannot be observed due to vendor limitations, clearly mark it as an assumption or vendor-provided information, along with alternative checks. Never present assumptions as verified facts.

### Diagram Versioning

Store diagrams alongside repositories or version-controlled documentation systems. Each change should record:

- Date and author.
- Changed components, dependencies, or flows.
- Link to the related change request or release.
- Evidence source.
- Reviewer and verification status.

Diagrams should be updated in the same change that alters the architecture or processing flow. Automated detection of IaC or manifest diffs can prompt updates, but review by people who understand the business logic and operations is still required.

## 9. Using Diagrams in an Operational Readiness Review

ORR uses diagrams to verify whether assumptions about architecture and processing flows match how the service will actually be operated.

### Deployment Architecture Questions

- Does the diagram match the target environment, version, and service scope?
- Are regions, zones, clusters, network boundaries, and endpoints verified?
- Do critical components have clear owners and replica counts / scaling mechanisms?
- Are there uncontrolled single points of failure or shared dependencies?
- Are runtime dependencies clearly distinguished from control-plane dependencies?
- Have the failover, backup, and DR mechanisms on the diagram been tested?

### Processing Flow Questions

- Do critical functions have end-to-end flows from actor to final outcome?
- Can synchronous steps, asynchronous steps, and transaction boundaries be identified?
- Is the moment of confirmation to the user accurately described?
- Have timeouts, retries, duplicates, unknown outcomes, and dead-letter paths been addressed?
- Can data states be reconciled after failures?
- Do failure paths lead to specific alerts and runbooks?

### Dependency and Operational Questions

- Do dependencies have criticality, owners, limits, and escalation paths?
- Is the system protected against cascading failures?
- Do dashboards observe critical steps in the flow?
- Do alerts reflect user symptoms and root-cause signals?
- Can on-call engineers use the diagrams to isolate and resolve incidents?
- Do ORR findings have owners, deadlines, and closure evidence?

If a diagram shows only the happy path, lacks dependency owners, or cannot identify where data resides, that is a readiness gap to address before handoff.

## 10. Example: Analyzing an Incident Using Diagrams

Suppose after deploying a new release, the rate of confirmed orders drops. The API still returns HTTP 202, so dashboards checking HTTP success do not immediately surface the problem. The flow diagram shows that the API only writes a `PENDING` order and emits an event via an outbox; a worker is responsible for calling the payment provider and updating the final status.

On-call engineers can investigate in order:

1. Check the order completion rate SLI and latency from `PENDING` to final state.
2. Check queue lag, oldest message age, retry counts, and the DLQ.
3. Use traces/logs to determine whether workers are receiving messages and calling the payment provider.
4. Check timeouts, quotas, and errors from the payment provider.
5. Verify transaction status before replaying messages to avoid double charging.
6. If backlog grows, evaluate worker and database capacity before scaling.
7. Update order statuses, notify support teams, and confirm users can look up results.

If the diagram had shown only "API -> Database", operations could wrongly conclude orders completed when the API write succeeded. A flow diagram explicitly showing the queue, worker, and payment provider clarifies the true completion boundary and where to observe.

## 11. Metadata Template for a Diagram

Metadata can be stored alongside diagrams to align on scope and responsibilities. The following YAML example is a descriptive template, not infrastructure configuration:

~~~yaml
service: "<service-name>"
owner: "<service-owner>"
environment: "production"
version_or_release: "<release-id>"
last_verified_at: "<YYYY-MM-DD>"

views:
  - name: "deployment"
    purpose: "Show footprint, network boundaries, and failure domains"
    source_references:
      - "<iac-or-inventory-reference>"
    verified_by: "<reviewer>"
  - name: "critical-order-flow"
    purpose: "Trace order request from intake to outcome"
    source_references:
      - "<api-contract-reference>"
      - "<trace-or-runbook-reference>"
    verified_by: "<reviewer>"

critical_functions:
  - name: "place-order"
    sli_reference: "<sli-definition>"
    slo_reference: "<slo-definition>"
    dependencies:
      - "<order-database>"
      - "<message-queue>"
      - "<payment-provider>"
    runbook_reference: "<runbook-location>"

known_gaps:
  - description: "<unverified-dependency-or-flow>"
    owner: "<responsible-team>"
    due_date: "<YYYY-MM-DD>"
~~~

Keep sensitive values in access-controlled systems. Diagrams shared across broader audiences may need an overview version without sensitive internal details and a detailed operational version for authorized personnel.

## 12. Pre-Handoff Checklist

Before accepting diagrams as readiness evidence, confirm:

- [ ] Service scope, environment, release, and functions are clearly described.
- [ ] Deployment architecture includes entry points, workloads, runtimes, regions/zones, network boundaries, and data stores.
- [ ] Logical components map to deployment resources and owners.
- [ ] Replicas, autoscaling, failure domains, single points of failure, and failover mechanisms are accurately represented.
- [ ] Critical functions have processing flows from actor to final outcome.
- [ ] Synchronous/asynchronous calls, transaction boundaries, events, queues, and confirmation points are documented.
- [ ] Dependencies include criticality, owners, timeouts, retries, quotas, and escalation paths.
- [ ] Major failure modes have degradation behavior, fallbacks, reconciliation, and recovery procedures.
- [ ] Diagrams are reconciled against IaC, inventory, runtime, traces/logs, or appropriate evidence.
- [ ] Updated date, verifier, and links to runbooks/SLIs/SLOs are present.
- [ ] No secrets or credentials appear in the diagrams.
- [ ] Discrepancies and gaps have owners, deadlines, and closure criteria.

## Conclusion

Deployment architecture and processing flows are two essential views for understanding a service in production. Deployment diagrams show where workloads and dependencies live, which boundaries they connect across, and which failure domains affect them. Processing flow diagrams show the steps through which critical functions execute, how data changes, and how the system responds when failures occur.

When diagrams are selected around user journeys, reconciled against inventory and telemetry, and linked to owners, SLIs/SLOs, and runbooks, teams can use them to uncover weaknesses before go-live, isolate incidents, and demonstrate readiness during an Operational Readiness Review. Diagrams must be updated alongside system changes so they continue to reflect the running service accurately.
