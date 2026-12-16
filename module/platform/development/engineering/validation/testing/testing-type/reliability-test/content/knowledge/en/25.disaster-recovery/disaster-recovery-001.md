# Distinguishing Component Recovery from Full-Service Restoration

During a major incident, a component may already be back online while the service users depend on remains unusable. The database might start up and accept connections, while the application has not yet been redeployed, credentials have not been issued, queues still hold backlogs, or data across systems is inconsistent. Therefore, it is necessary to distinguish **component recovery** from **full-service restoration** when planning and testing disaster recovery capabilities.

Component recovery confirms that an individual resource has returned to a technically operable state. Service restoration confirms that the entire required dependency chain is working together, data meets business requirements, and users can complete critical workflows within RTO/RPO limits. These two levels are related, but they cannot substitute for each other.

## 1. What is component recovery?

A component is an element in the system, such as an application server, database, storage cluster, queue, identity service, load balancer, DNS, certificate, network, or infrastructure zone. Component recovery means bringing that element back to a state where it can perform its assigned technical function.

Examples:

- A database node starts successfully, the volume is attached, and the process accepts connections.
- An application virtual machine is recreated from an image, the service runs, and the health endpoint returns healthy.
- A queue is rebuilt, the broker accepts connections, and allows publishing/consuming messages.
- A storage volume is restored, files are readable, and checksums match.
- An identity service is operational and can authenticate a test account.

These checks are necessary to know how far a component has recovered. However, they only prove functionality at the component boundary. A health check returning HTTP 200 may only prove that the process is running; it does not prove that the application can access the database, permissions are correct, data is synchronized, or business transactions can complete.

A component can also be in a partially operational state. For example, a database accepts read queries but does not yet allow writes; a broker accepts connections but does not yet have enough replicas; an application node is healthy but cannot fetch secrets. When reporting recovery, the level of restored functionality and any remaining limitations must be explicitly stated.

## 2. What is full-service restoration?

A service is a capability consumed by users or other systems, created by multiple collaborating components. Service restoration means returning the necessary components and data to a coordinated state so that defined workflows can complete with acceptable quality.

An ordering service may depend on:

- Gateway and DNS for user access.
- Authentication service to verify identity and permissions.
- Ordering API to execute business logic.
- Database to store orders and transaction states.
- Queue to send events for background tasks.
- Payment and inventory services to confirm related steps.
- Object storage to store invoices or attachments.
- Observability system to monitor errors and verify status.

To declare a service restored, it is necessary to prove that essential dependencies are ready and critical workflows pass end to end. For example, a user can log in, create an order, receive an order ID, query its status, and see related background tasks complete according to rules. If the API returns success but messages are not processed or payment status does not match, the service may not yet be fully restored.

Service restoration does not necessarily require every auxiliary feature to return at the same time. An organization may define a minimum acceptable service level, such as allowing order viewing and new order intake while temporarily deferring reporting. The condition is that the degraded scope must be disclosed, core flows must be accurate, and operations that have not actually completed must not be confirmed as complete.

## 3. Comparing the two recovery levels

| Criterion | Component recovery | Full-service restoration |
| --- | --- | --- |
| Scope | A single node, process, database, queue, network, or resource | Chain of components and dependencies serving a business capability |
| Objective | The component performs its individual technical function again | Users complete required workflows |
| Verification | Process health, connectivity, mount, replica health, local API | End-to-end requests, transactions, data, permissions, background tasks, and user experience |
| Data | Readable/writable at the component according to technical state | Data consistent across components and conforming to business invariants |
| Completion point | The component meets defined recovery criteria | Service criteria and minimum quality level are met |
| RTO | Recovery time of the component | Time from incident until the service reaches the defined service level |
| Residual risk | Other dependencies may still be broken or out of sync | Residual risk is assessed against disclosed features or degradation levels |

The two milestones should be recorded separately. Reporting only “database recovered in 12 minutes” does not allow readers to infer that the service resumed serving after 12 minutes. Both the time when the database meets criteria and the time when the end-to-end business flow meets criteria must be recorded.

## 4. Defining service scope and the dependency graph

Before running a drill, identify which services need to be restored and which components are mandatory to deliver each service. Do not start with a mere list of servers; start from the business workflows users need to complete and trace technical dependencies backward.

For each workflow, build a dependency table:

| Workflow | Mandatory components | Components that can be delayed or substituted | End-to-end verification |
| --- | --- | --- | --- |
| Login | DNS/gateway, identity, session store | Login analytics, reporting | Test account logs in and receives correct permissions |
| Create order | API, database, inventory or reservation service | Notification email can be processed later | Create order, receive ID, and read back correct status |
| Payment | API, database, payment gateway or adapter, idempotency store | Invoice delivery can be processed later | Transaction has a deterministic status with no duplicate recording |
| Order tracking | Read API, appropriate database or read replica | Analytics dashboard | Order status is readable and matches the created transaction |
| Event processing | Broker, worker, database, and retry mechanism | Certain aggregate reports | Messages are processed exactly once in terms of business effect or have deduplication |

The dependency graph helps identify the restoration order. For example, workers need the broker and database; the API needs the database and identity service; the gateway needs DNS and certificates. If workers are restored before the broker and database are ready, workers may fail continuously or create a retry backlog. If traffic is opened before schema migrations and data are verified, requests may write into an incompatible state.

Distinguish among:

- **Hard dependency:** without this component, the core flow cannot operate correctly.
- **Soft dependency:** can be substituted by cache, fallback data, or deferred processing for an acceptable duration.
- **Operational dependency:** needed for observability, administration, authorization, or executing recovery procedures, even if not on every user request path.

Classification must be based on actual behavior and service commitments. A dependency can be soft for read functions but hard for write functions.

## 5. Ordered and phased recovery

Restoration order should be based on dependency relationships and safety conditions. A general sequence may include:

1. **Establish the recovery zone:** verify accounts, management network, DNS, access permissions, capacity, and required tools.
2. **Restore foundational data:** bring storage, databases, backup catalogs, and data components to the selected consistency point.
3. **Restore platform:** stand up network, secrets, certificates, identity, broker, and essential platform services.
4. **Restore applications:** deploy compatible versions, configuration, dependency connections, and workers in order.
5. **Internal verification:** check health, schema, replicas, queues, permissions, and dependent endpoints.
6. **Controlled traffic opening:** start with probes or test request groups, then ramp up gradually as SLIs pass.
7. **Business flow verification:** execute end-to-end transactions and reconcile data and background tasks.
8. **Stability monitoring:** observe errors, latency, backlog, retries, replication lag, and service metrics before declaring completion.

This is a reference framework, not a rigid order for every system. Some platforms require identity or network before data can be restored; some systems require the database and message broker to share a checkpoint. The runbook must describe the specific sequence, prerequisites, owners, and verification step after each phase.

### Prioritized service opening

When all functions cannot be restored simultaneously, group them by tier:

- **Core level:** primary value-creating flows and data that cannot be lost or corrupted.
- **Supporting level:** functions necessary for operations that can be temporarily reduced or started later.
- **Non-essential level:** reporting, analytics, or utilities that can be deferred per commitment.

Before opening a level, identify dependencies, data, SLIs, load limits, and how to roll back to a safe state if checks fail. Do not send full traffic just because all processes are healthy.

## 6. Service-level data consistency

Restoring individual databases or volumes separately can produce different points in time. When related components are restored from unsynchronized points, business state may no longer be consistent.

For example, the order database is restored to 10:00, the payment database to 09:55, and the event queue contains messages up to 10:02. If the service is opened immediately, the system may see a created order without a corresponding payment status, or reprocess an event already reflected in the database.

Before restoring the service, it is necessary to:

- Choose an appropriate consistency strategy: coordinated snapshots, shared checkpoints, log recovery, or post-restore reconciliation.
- Identify confirmed transactions, in-flight transactions, and transactions with unknown outcomes.
- Check idempotency keys, outbox/inbox, message offsets, and duplicate-prevention mechanisms.
- Reconcile record counts and key data aggregates across components.
- Verify business invariants, such as payment totals matching orders and no invalid state transitions.
- Determine how to handle late-arriving data, backlogged messages, and records generated after the recovery point.

Concurrent writes should not be opened on two recovery environments or on both the old and new zones if the architecture does not guarantee single-writer authority. Split-brain cases can create conflicts that are difficult to merge. Confirm the primary, fencing, or write-lock mechanism explicitly before opening write traffic.

## 7. Measuring RTO and RPO at both levels

RTO and RPO need to be tied to a specific scope. A component may have its own RTO, but the target that matters to users is usually the service RTO.

**Component RTO** is measured from the agreed incident start or recovery trigger until the component meets technical criteria. **Service RTO** is measured until selected workflows can complete at an acceptable quality level. Service RTO is usually longer because it includes restoring multiple dependencies, synchronizing data, verifying, and opening traffic.

**Component RPO** can describe the latest recoverable data point of a single data store. **Service RPO** must account for collaborating data stores and event streams to form a consistent business state. If database A can be restored to 10:00 but database B only to 09:50, service RPO cannot simply use 10:00 if cross-store transactions cannot be reconciled.

Example:

| Drill milestone | Timestamp |
| --- | --- |
| Incident confirmed | 10:00 |
| Database meets technical recovery criteria | 10:18 |
| Broker and worker ready | 10:27 |
| API and gateway pass internal checks | 10:32 |
| Data reconciliation and backlog processing complete | 10:41 |
| Order creation and order query flows pass end-to-end checks | 10:45 |

In this example, database RTO is 18 minutes, while ordering service RTO is 45 minutes. If the latest consistent data point recoverable for the entire order flow is 09:54, the measured service RPO is 6 minutes. Compare these values against the corresponding targets agreed before the drill.

Do not stop the service RTO clock when the gateway returns 200 or process health turns green. The completion milestone must be when representative workflows meet criteria, data is accurate, and the declared service level can be sustained.

## 8. Service restoration acceptance criteria

A service-level checklist needs to cover multiple dimensions, not just infrastructure status:

| Category | Verification question | Evidence |
| --- | --- | --- |
| Access | Can users reach endpoints and authenticate properly? | Probes from real access paths, gateway logs, and login results |
| Functionality | Do core workflows complete? | End-to-end test transactions and business states |
| Data | Is data accurate, consistent, and free of duplicates/loss? | Reconciliation, invariant checks, checksums, or verification queries |
| Dependencies | Are hard dependencies operational with sufficient capacity? | Health, latency, error rate, connection pools, replication lag |
| Background processing | Are backlogged messages and tasks processed properly? | Queue age, backlog, retries, dead-letter, and worker results |
| Performance | Does the service meet minimum SLIs? | Success rate, p95/p99, and throughput |
| Security | Do permissions, secrets, certificates, and audit work properly? | Permission checks, authentication, and audit events |
| Operations | Can monitoring, alerting, and administrative actions be performed? | Dashboards, alert tests, runbooks, and operational access |

Criteria may vary by recovery level. For example, a service may be declared “minimally restored” when reading and request intake work, but only declared “fully restored” when background tasks, reporting, and all committed features also pass. Status names and scopes must be defined in advance to avoid misunderstanding.

## 9. Designing drills that distinguish the two recovery levels

A good drill intentionally records two separate milestones: component recovered and service restored. It can be structured in steps:

1. Select a critical business flow and define the service's SLIs/SLOs and RTO/RPO.
2. Draw the dependency graph and choose a representative failure, such as losing the database zone or losing connectivity to the broker.
3. Identify backups, replicas, checkpoints, access permissions, and the recovery environment.
4. Record timestamps at incident start, recovery start, and when each component meets criteria.
5. Check each component with its own probe; clearly mark any component operating only partially.
6. Restore remaining dependencies per the runbook and verify coordinated data.
7. Open limited traffic, execute end-to-end transactions, and check background tasks.
8. Record service recovery only when acceptance criteria are met; if functions remain degraded, explicitly record the service level and limitations.
9. Calculate component and service RTO/RPO separately, then compare against targets.
10. Record manual steps, wait times, runbook errors, and points of reliance on a single individual or system unavailable during a disaster.

Also rehearse cases where components recover but the service still fails. For example, the database starts up but lacks logs; the broker works but consumer offsets do not match; the API is healthy but the identity provider has not recovered; or data is restored but write authority has not been fenced. These scenarios test whether the procedure properly detects the gap between component health and service readiness.

## 10. Example: database recovered but service not ready

Suppose a ticketing platform loses its primary region. The team restores the database from backups and standby replicas. The database process starts, simple test queries succeed, and dashboards report healthy. However:

- The identity service still points to the old region's endpoint.
- Some application connection secrets have not been updated.
- The broker recovered, but consumer offsets have not been reconciled with ticket order data.
- The booking API can read data but cannot write yet because the new primary has not been confirmed.
- Confirmation emails are backlogged and must be processed after verifying ticket status.

At the moment the database is healthy, only the database component recovery can be reported. The ticketing service is not yet restored because users cannot safely complete the booking flow.

The team continues by updating routing and secrets, confirming single-writer authority, reconciling ticket data with messages, handling unknown transactions, and testing the booking flow from login to receiving a ticket code. Only when these checks pass and minimum SLIs stabilize does the team record the service as restored at the defined level. If emails are still delayed without affecting ticket validity, a minimally restored status with degraded notifications may be announced according to service policy.

## 11. Common mistakes

- Treating process health or a single health endpoint returning success as proof that the service is restored.
- Using database RTO as the RTO of the entire service.
- Restoring data stores to different points in time without checkpoints or reconciliation.
- Opening write traffic before confirming single-writer authority and data state.
- Ignoring queues, workers, and asynchronous tasks once the API is up.
- Failing to verify permissions, secrets, certificates, DNS, or routing configurations in the recovery zone.
- Measuring time until the restore job finishes rather than until business workflows can be served.
- Failing to define a minimum recovery level, causing operations and users to interpret service status differently.
- Drilling only individual components and never testing the dependency chain and end-to-end flows.
- Failing to save timestamps, evidence, and manual steps, making recovery time impossible to explain or improve.

## 12. Service recovery verification checklist

- [ ] The service and business workflows requiring restoration have been identified.
- [ ] The dependency graph clearly classifies hard, soft, and operational dependencies.
- [ ] Essential components meet technical criteria with the correct version/configuration.
- [ ] Data across stores, logs, and queues has been synchronized or reconciled.
- [ ] Single-writer authority, idempotency, and unknown transaction states have been resolved.
- [ ] Gateway, DNS, identity, secrets, and certificates work in the recovery zone.
- [ ] Representative end-to-end transactions complete and results can be read back.
- [ ] Workers, backlogs, retries, and dead-letters are verified according to rules.
- [ ] Minimum SLIs/SLOs are met over the defined observation window.
- [ ] Component and service RTO/RPO are measured separately and compared against targets.
- [ ] Recovery level, remaining degraded features, and residual risks are explicitly documented.
- [ ] Evidence is sufficient to repeat the drill and update the runbook.

Component recovery proves individual resources are operating again; full-service restoration proves that components, data, and processes collaborate so users can complete their work. By measuring the two milestones separately, inspecting the dependency graph, verifying consistency, and setting business-flow acceptance criteria, teams can accurately evaluate RTO/RPO and avoid declaring recovery prematurely.
