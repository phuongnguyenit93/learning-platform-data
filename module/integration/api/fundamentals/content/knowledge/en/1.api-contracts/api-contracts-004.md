# Distinguishing APIs from Libraries, SDKs, User Interfaces, and Database Connections

> **Chapter:** APIs as Communication Contracts Between Systems  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

When an organization says "we need to integrate with another system," technical teams may propose calling an API, installing a library, using a partner SDK, automating via a web UI, or connecting directly to a database. These options can coexist within one solution, yet **they do not share the same responsibility boundaries, deployment models, change costs, or risks**.

After this lesson, you will be able to:

1. Explain an API as a **communication contract** and recognize that an API is not synonymous with an HTTP URL.
2. Distinguish an API from a library, a software development kit (SDK), a user interface (UI), and a database connection (DB connection).
3. Describe how libraries and SDKs can **expose or consume an API** without replacing the remote system's own contract.
4. Analyze dependencies, data, security, reliability, performance, and compatibility when selecting an integration mechanism.
5. Choose an interaction approach suited to a use case and justify the decision using verifiable criteria.

## 1. What Is an API from a Contract Perspective?

An **API (Application Programming Interface)** is a set of rules and interaction points that a software component publishes so another component can use its capabilities or data. An API can consist of functions, classes, methods, operating system calls, messages, events, or network-accessible resources.

In lessons on **cross-system integration**, an API is typically viewed as a **communication contract across a boundary**. That contract answers:

- **Who** may call or receive events; how are identity and access rights verified?
- **What can be done**: which lookups, change requests, notification subscriptions, or events are supported?
- **What data is sent and received**: structure, types, meaning, valid values, units, and identifiers?
- **What is guaranteed**: when does work complete, which states are valid, what are the deduplication rules, and what are the failure conditions?
- **How are errors expressed**: error codes, retryability, recovery information, and investigation support?
- **How does the contract evolve**: versioning, compatibility, deprecation policies, and transition timelines?

For example, a shipping API might commit that a valid shipment creation request is accepted under a reference ID, supports status lookup, and will not create duplicate shipments when the caller resends the same request under an agreed idempotency mechanism. Those commitments matter more than whether the path happens to be `/shipments` or `/labels`.

### 1.1. An API Is Not Necessarily REST or HTTP

| API Form | Typical Interaction | Example |
| --- | --- | --- |
| Library API | Function calls within a program or same runtime | `calculateShippingFee(weight, zone)`. |
| Operating system API | Invoking platform capabilities | Reading/writing files, opening sockets. |
| HTTP API | Request–response over HTTP | `GET /v1/shipments/{id}`. |
| RPC API | Calling methods on another service via a defined protocol | `ShippingService.GetShipment(...)` over gRPC. |
| Event-driven API | Publishing/consuming messages per schema | `ShipmentDelivered` event. |

What they share is **an interface and conventions for consumers**. What differs is the deployment boundary, protocol, error-control model, and coupling. Because this module focuses on designing APIs for system integration, later examples mostly use HTTP, though contract principles apply equally to RPC and events.

### 1.2. An API Differs from Its Internal Implementation

An API describes observable behavior at the boundary, while the implementation may use relational databases, queues, caches, or various algorithms. Once both sides agree that `GET /v1/shipments/{id}` returns shipment status under a defined schema, the consumer does not need to know which table the provider stores data in.

Separating the **public interface** from the **implementation** allows the provider to optimize or restructure internals without forcing consumers to adapt, provided compatibility commitments are upheld.

## 2. Five Concepts Often Lumped Together

| Concept | Essence | Direct Consumer | Boundary and Dependency |
| --- | --- | --- | --- |
| **API** | Contract for published operations, data, and behavior | Other software, integrating developers | May be in-process or over a network; depends on the contract. |
| **Library** | Source/binary code included in a program to reuse functionality | Application code | Typically runs in-process; depends on library version and language/runtime. |
| **SDK** | Toolkit supporting development against a platform/service | Developers and their applications | May include client libraries, data types, utilities, docs, samples, tools; often wraps one or more APIs. |
| **User Interface (UI)** | How humans observe and interact with a system | End users or operations staff | Optimized for human interaction; frequently changes with product UX. |
| **Database connection** | Connection channel to execute data queries/commands per granted privileges | Applications, analytics tools, services | Depends on data model, DB permissions, protocol/driver, and transaction rules. |

**These are not five mutually exclusive choices.** A web app has a UI; the UI calls an HTTP API; the API-calling code uses an SDK; the SDK contains an HTTP library; on the provider side, internal business libraries and a DB connection persist the data.

```mermaid
flowchart LR
    U[User] --> UI[Web or Mobile UI]
    UI --> A[Calling app / service]
    A --> SDK[SDK or HTTP client library]
    SDK -->|HTTP / RPC: API contract| P[Shipping system API]
    P --> BL[Business logic / internal libraries]
    BL --> DB[(Shipping database)]
```

In this diagram, the SDK and HTTP library are **consumer-side implementation choices**; the API contract is the **boundary** between consumer and provider; the DB is how the provider manages data. The UI does not necessarily call the API directly: many systems place an intermediary backend layer to handle authentication, aggregation, and business logic.

## 3. APIs and Libraries: Both Have Interfaces, Different Ways of Sharing Capabilities

A **library** is a collection of code providing capabilities an application can invoke. A library also has a *library API*: the functions, classes, parameters, return types, and errors it exposes. Thus, framing "API vs. library" as total opposites is inaccurate.

### 3.1. Example: Calculating Volumetric Weight of a Package

A pure calculation rule can be implemented in a TypeScript library:

```ts
// Internal library example: invoked within the same application
export function volumetricWeightKg(
  lengthCm: number,
  widthCm: number,
  heightCm: number,
  divisor: number
): number {
  if (![lengthCm, widthCm, heightCm, divisor].every(Number.isFinite)) {
    throw new Error("Values must be finite numbers");
  }
  if (lengthCm <= 0 || widthCm <= 0 || heightCm <= 0 || divisor <= 0) {
    throw new Error("Dimensions and divisor must be greater than 0");
  }
  return (lengthCm * widthCm * heightCm) / divisor;
}

const weightKg = volumetricWeightKg(30, 20, 15, 5000);
// weightKg = 1.8 (divisor and units are illustrative only)
```

The application must **bundle the library into its runtime environment**; each place using the library may need to update to a new release when the rule changes. The function requires no network call because both input data and logic live locally at runtime.

By contrast, **creating a real shipment** usually requires an authoritative system to issue tracking numbers, manage state, and enforce deduplication. Copying a calculation library into every application cannot produce a shared shipping source of truth. In that case, a remote service API is a better boundary.

### 3.2. Comparison by Technical Characteristics

| Criterion | Calling a Local Library | Calling a Service API Over the Network |
| --- | --- | --- |
| How it is used | Add dependency and call function/method. | Send requests per protocol/contract. |
| Latency | Typically no network overhead for the call itself. | Incurs network, serialization, service processing, and possible queuing overhead. |
| Common failures | Parameter errors, exceptions, runtime/dependency incompatibility. | Adds timeouts, dropped connections, auth failures, overload, ambiguous outcome on lost responses. |
| Updates | Application must update or redeploy dependency, depending on distribution. | Provider can update internals, yet must maintain contract and manage compatibility. |
| Data and state | Uses local data or resources accessible to the library. | Provider can centrally manage data and consistency rules. |
| Security | Dependency supply-chain risk, process privileges, in-app data exposure. | Adds authentication and authorization at system boundary plus transport protection. |

"Calling a library" is not inherently fast, secure, or network-independent: a library may internally call external services. Nor is "calling a remote API" inherently too slow to use: performance depends on requirements, infrastructure, and design. Always inspect **what the library actually does**.

### 3.3. When Should You Consider a Library?

A library is often suitable for processing with complete local inputs and stable application-side logic, such as format validation, pure calculations, standardized encoding, or tightly managed shared components. If the task depends on constantly changing central state, requires provider-specific access privileges, or spans a multi-party transaction, a service API is often a more natural boundary.

## 4. APIs and SDKs: The Contract vs. the Toolkit to Use the Contract

An **SDK (Software Development Kit)** is typically a toolkit helping developers build integrations with a platform or service. Depending on the vendor, an SDK may include:

- Client libraries and business-level methods.
- Data types/models, request/response serialization, and authentication helpers.
- Configuration utilities, error handling, contract-aligned retries, and tracing.
- Documentation, samples, test suites, code generators, or command-line tools.

Not every SDK includes all of these components. Sometimes an SDK is simply a client library with usage guides. **The API describes how systems communicate; the SDK helps developers execute that communication.**

### 4.1. Two Ways to Call the Same Hypothetical API

**Approach A — Calling HTTP directly:**

```ts
const response = await fetch("https://api.example.test/v1/shipments", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${accessToken}`,
    "Content-Type": "application/json",
    "Idempotency-Key": "delivery-order-9841"
  },
  body: JSON.stringify({
    shipmentRequestId: "delivery-order-9841",
    orderId: "order-9841",
    packageWeightGrams: 850
  })
});

if (!response.ok) {
  // Application needs to classify errors per the contract's schema and retry rules.
  throw new Error(`API returned HTTP ${response.status}`);
}

const result = await response.json();
```

`response.ok` only indicates an HTTP status in the 2xx range; the application still needs to distinguish `201 Created` from `202 Accepted` and inspect the business status in the body. The snippet above is simplified to highlight the difference and **omits** timeouts, input validation, retries, and schema verification.

**Approach B — Using an illustrative SDK from the same provider:**

```ts
// Pseudocode: package, class, and method names are hypothetical examples.
const shipping = new ShippingClient({ accessToken });

const result = await shipping.createShipment({
  shipmentRequestId: "delivery-order-9841",
  orderId: "order-9841",
  packageWeightGrams: 850,
  idempotencyKey: "delivery-order-9841"
});
```

In Approach B, the SDK can automatically serialize objects to JSON, attach headers, and classify errors. However, **an SDK does not make timeouts, rate limits, or API idempotency requirements disappear**. If an SDK performs retries, you must verify that it only retries operations that are safe per the contract and lets you configure appropriate limits.

### 4.2. Benefits and Trade-offs of Choosing an SDK

| Potential Benefit | What to Verify Before Adopting |
| --- | --- |
| Less boilerplate HTTP code | Does the SDK cover all endpoints, statuses, and fields the project needs? |
| Typed models and helpers | Do the data types match the deployed API version? |
| Built-in auth, retry, pagination | Do defaults match your business security and idempotency requirements? |
| Less duplicated code across consumers | Are the SDK version, runtime support, and release cadence actively maintained? |
| Faster start with ready samples | Does the SDK obscure error codes, important headers, or impede tracing? |

**APIs and SDKs can have different versioning lifecycles.** A `/v1` API can have multiple SDK versions due to language support updates, bug fixes, or dependency upgrades. Conversely, one SDK might target multiple API versions. Never equate `SDK 3.2` with `API v3.2` unless the provider explicitly defines that mapping.

## 5. APIs and User Interfaces (UIs): Software Calls Machines, Humans Operate Screens

A **UI (User Interface)** is the interaction layer built for people: screens, forms, buttons, messages, drag-and-drop workflows, or interactive CLIs. A UI may use APIs behind the scenes, yet **UI behavior is not automatically a stable contract for other software**.

Consider a shipping carrier's website:

- A staff member types parcel details, clicks "Create Shipment," and reads the result on screen. This is a **human-facing** flow.
- An order management system needs to automatically generate thousands of shipments upon packing events, bind results to `orderId`, and recover from network errors. This is a **system integration** need.

The UI may change layout, button labels, DOM structure, login flows, extra verification steps, or JavaScript logic without maintaining compatibility with automation scripts. Auto-filling forms or extracting data from screens (**UI automation/screen scraping**) can help with legacy systems, yet typically demands specialized operations and testing.

### 5.1. Differences Across a Workflow

| Aspect | UI for Humans | API for Software |
| --- | --- | --- |
| Entry point | Screens, buttons, navigation, user accounts. | Published endpoints/methods/event topics. |
| Data | Presentation and input assistance; may evolve with UX. | Machine-readable schema, type constraints, and field semantics. |
| Errors | Readable messages guiding human users. | Stable error codes, error types, statuses, retry conditions. |
| Automation | Fragile to visual elements, UI changes, browser state. | Designed for software to integrate by contract. |
| Access control | Suited to the acting human user's identity. | Can use service identities or delegated user permissions. |
| Change cadence | Frequently tuned for user experience. | Compatibility must be managed for consumers. |

This does not mean a UI has no programming interface. A UI application may expose a public API or extension API, and many UI apps invoke internal APIs. What matters is **which interface the owner commits to supporting for external integration**, not whether a screen happens to fire network requests.

### 5.2. When UI Automation Still Has a Place

If a legacy system provides no supported API or data interface, an organization may use RPA/UI automation within a narrow scope, after assessing access legitimacy, change frequency, and recoverability. This requires a process owner, alerts when the UI changes, and result reconciliation. It is a **specialized integration workaround**, not "using an API" if it actually just drives screens.

## 6. APIs and Database Connections: Data Access Differs from Business Operations

A **database connection** allows an application to send queries or commands to a database management system using a protocol, driver, account, and granted privileges. For example:

```sql
-- Example of querying a system's data model directly.
-- Table/column names are hypothetical, not a real service schema.
SELECT shipment_id, status, updated_at
FROM shipments
WHERE order_id = 'order-9841';
```

That `SELECT` retrieves the status, yet it also creates **direct coupling to the `shipments` table, the `status` column, status value meanings, DB permissions, and internal storage layout**. If the provider splits one table into several, moves data to another service, or adds authorization rules, the consumer may break even though the goal "look up shipment status" has not changed.

A business API can hide those details:

```http
GET /v1/shipments/by-order/order-9841 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "order-9841",
  "shipmentId": "ship-5521",
  "status": "IN_TRANSIT",
  "statusUpdatedAt": "2026-11-27T08:10:00Z"
}
```

This is a **contract illustration**. The provider retains the freedom to change how status is computed and how data is stored internally, as long as it satisfies the semantics and schema committed to the consumer.

### 6.1. Direct Data Queries Are Not Business Operations

For example, a shipment creation request may simultaneously need to verify partner permissions, validate the address, assign a carrier, issue a tracking code, dispatch a command to an intermediary system, and emit an event. A SQL statement like `INSERT INTO shipments (...)` **does not automatically execute all those rules**. Writing directly to the DB can bypass validation, invariants, audits, and events enforced by the business application.

In other words:

- A **DB interface** primarily exposes data structures and storage/query operations allowed by connection privileges.
- A **business API** exposes capabilities with business semantics, access controls, and observable side effects.

Databases still expose a **programming interface**, such as SQL or stored procedures; hence DB connections are not outside the broad concept of an API. The difference in integration architecture lies in **abstraction level and published contract**: raw DB schemas rarely carry the same stability guarantees as a separately governed business API.

### 6.2. When a DB Connection Can Be Appropriate

There is no absolute ban on applications using databases. Within the **same ownership and operational boundary**, a backend application accessing its own DB is standard design. In certain reporting or batch transfer scenarios, an organization may expose a read replica, view, stored procedure, or CDC (**Change Data Capture**) stream as a governed data interface.

However, integrating across systems via a DB requires explicit agreements on:

1. Least-privilege access and data scope, especially for sensitive data.
2. Supported schemas/views, field meanings, stability guarantees, and compatible changes.
3. Impact on DB load, running transactions, locks, and source system performance.
4. Data freshness, replication lag, and detection of missed events.
5. Operational ownership, auditing, backups, recovery, and connection termination procedures.

For **analytical data**, connecting to a dedicated data model or data pipeline usually makes more sense than letting every app query live transactional tables. For **state-changing operations with business rules**, evaluate an API at the boundary of the authoritative system first.

## 7. One Use Case, Multiple Implementation Options: Shipment Tracking

**Problem:** An e-commerce platform wants customer support agents opening an order to see current shipment status. Once the warehouse finishes packing, the system must create a shipment without creating duplicates if the request is resent due to network interruption.

### 7.1. What Happens with Each Choice?

| Approach | What Part Can It Help Solve? | Limitations or Questions to Resolve |
| --- | --- | --- |
| Using a data-processing **library** | Format validation, field normalization, payload construction, local calculations. | Cannot grant authority to create shipments in the partner system or fetch authoritative status without communicating with the partner. |
| Using a **shipping SDK** | Invoke shipment creation/lookup capabilities via a ready client library. | SDK still depends on the remote API, version, tokens, timeouts, and provider limits. |
| Calling the **HTTP API directly** | Create/look up shipments over a JSON/HTTP contract. | Consumer writes more networking, error-code, schema, and retry handling itself. |
| Using the **carrier UI** | Staff manually create/look up shipments. | Does not scale well for high-volume automated integration; UI automation breaks on interface changes. |
| Connecting to the **partner's DB** | May read data if granted privileges and a published schema. | Couples to internal structure; cannot assume SQL alone holds authority or proper creation rules. |

For a sales system that must automatically create shipments, a partner-supported API is usually a **sensible boundary**, and the implementation team can choose between **calling HTTP directly or through an SDK**. Internally, each side still uses libraries for validation; the provider still accesses its own DB. The UI continues serving shoppers and support agents.

### 7.2. Responsibility and Data Diagram

```mermaid
sequenceDiagram
    autonumber
    actor Staff as Support Agent
    participant UI as Sales UI
    participant Order as Order Service
    participant Client as SDK / HTTP client
    participant Shipping as Shipping API
    participant DB as Shipping DB
    Staff->>UI: Open order to inspect
    UI->>Order: Request order details
    Order->>Client: Look up shipment by order ID
    Client->>Shipping: GET per API contract
    Shipping->>DB: Read authorized data
    DB-->>Shipping: Current status
    Shipping-->>Client: Tracking number and status
    Client-->>Order: Result as model / JSON
    Order-->>UI: Order data and shipping status
    UI-->>Staff: Display status
```

The diagram depicts a **synchronous** lookup flow. Another design might receive webhook status updates beforehand and read a local copy inside the sales system. Which approach fits better depends on required data freshness, traffic volume, availability, and partner API limits.

### 7.3. Distinguishing What Users See from What the API Commits

An agent might see the label "In Delivery" in the UI. Yet in the API, the provider might return `IN_TRANSIT`, `OUT_FOR_DELIVERY`, `DELIVERED`, `RETURNING`, and an update timestamp. **Status mapping rules** must be defined clearly so the UI does not oversimplify with the wrong meaning. If the sales system caches a local status copy, it must clarify update timestamps and recovery procedures when webhooks are lost or arrive out of order.

## 8. Evaluating Security, Reliability, and Performance Boundaries

The five concepts differ in more than programming style. They establish distinct **trust boundaries** and **failure modes**.

### 8.1. Security and Access Control

| Mechanism | Control Points Needed |
| --- | --- |
| Library | Dependency provenance and integrity, OS privileges of the process, data the library can read, untrusted code risks. |
| SDK | All library dependency risks; plus how the SDK stores and uses credentials, which endpoints it calls, whether it sends telemetry or logs sensitive data. |
| Remote API | Consumer authentication, resource/scope authorization, TLS, data protection, load limits, and boundary auditing. |
| UI | User authentication, login sessions, feature authorization, protection against web/mobile application attack vectors. |
| DB connection | DB accounts, table/view/procedure grants, connection encryption, query controls, connection secret protection, and auditing. |

For example: **do not embed API secrets, long-lived service tokens, or privileged DB credentials in browser/mobile JavaScript**. If a privileged action is required, place the logic and appropriate credentials in a controlled backend. When an API acts on behalf of a human user, verify user identity, delegation, and access scope rather than assuming a service identity grants access to all data.

### 8.2. Reliability and Error Semantics

Library errors may surface as in-process exceptions; the application must manage blast radius and appropriate rollback. With networked APIs, **a timeout does not tell you whether the server executed the operation**. Retries must account for operation idempotency, request keys, correlation IDs, and outcome lookup capabilities.

An SDK can handle many transport details, yet cannot guarantee **exactly one shipment per intent** if the provider API lacks corresponding deduplication rules. With DB connections, transactions ensure consistency within that DB's scope, but do not automatically span external services and communication steps.

### 8.3. Performance and Scaling

Simple computations should avoid incurring network calls when centralized data is unnecessary. Conversely, using a local library to decide inventory or shipping state can be fast yet **data-incorrect** because it lacks authoritative state.

When comparing solutions, measure or estimate from actual requirements: operation volume, peak load, acceptable user response time, business processing duration, data freshness, network latency, and operational budget. Optimizations like caching, bulk APIs, webhooks, batching, or queues trade off freshness and complexity; they must stem from concrete needs.

## 9. Compatibility and Change Lifecycle: Each Layer Has Its Own Contract

Sometimes integrations break even though "the API did not change." The cause may be a new SDK version renaming a method, a library upgrade shifting runtime behavior, a UI modifying DOM layout, or a DB table altering its schema. You must distinguish **each layer's contract**.

| Layer | Examples of Consumer-Impacting Changes | How to Manage |
| --- | --- | --- |
| Service API | Renaming required fields, changing status meanings, removing endpoints, altering error rules | Versioning, backward compatibility, notices, provider/consumer contract testing. |
| Library | Changing function signatures, return types, exceptions, dependencies, or runtime | Library versioning, migration guides, application testing. |
| SDK | Changing client configuration, default retries, model names, supported API versions | Controlled version pinning/upgrades, integration testing, reviewing release notes. |
| UI | Changing DOM, form structure, auth flows, or displayed text | UI-appropriate E2E tests; automation maintenance process on UI changes. |
| DB interface | Altering tables/columns, data types, views, permissions, or query meaning | Schema governance, migrations, stable view/procedure layers, impact testing. |

Not every additive change is safe: adding a new value to an API status enum can hit unhandled branches in older consumers. An SDK may mask schema quirks on the client side, yet **cannot replace** the provider's compatibility plan. The goal is to let each layer evolve internally while honoring promises to dependents, or orchestrating a clear transition when promises must change.

## 10. Decision Matrix: What Should You Use in Each Scenario?

Do not ask "API or SDK?" as if only one may be chosen. Determine **whether you need another system's capability**, then choose how the consumer invokes it.

| Scenario | Typically Appropriate Choice | Rationale and Conditions |
| --- | --- | --- |
| Normalize phone numbers before sending | Application-side library | Local calculation/validation; rules and input data still need alignment. |
| Create shipments with a carrier | Service API; optionally using the carrier's SDK | Partner holds authority to issue codes and statuses; contract needs errors, idempotency, and versioning. |
| Support staff occasionally edit order details | Authorized UI or UI calling an appropriate API | Goal centers on human workflow; business rules still apply. |
| System reconciles shipments hourly | Lookup/bulk API or supported data feed | Needs automation; load and freshness must be agreed. |
| Internal dashboard analyzes historical shipping volume | Data warehouse, reporting DB/view, or reporting API | Avoid heavy analytical load on transactional DB; use a data source with clear permissions and lifecycle. |
| Backend application updates a DB it owns | DB driver/ORM or data-access library | Lies within the application's own ownership boundary and business rules. |
| External system wants to write directly to the shipments table | Evaluate the provider's business API first | Direct table writes risk bypassing validation, audits, events, and invariants. |
| Vendor only offers a legacy web UI | Controlled UI automation if no supported channel exists | Assess authorization, stability, change monitoring, and reconciliation. |

### 10.1. Decision Checklist Questions

1. **Who owns the outcome?** Does our system hold sufficient data and authority to act, or must it ask another system?
2. **Is authoritative real-time state needed?** If so, should we call the owning service rather than duplicating logic or reading internal tables?
3. **Is the consumer human or machine?** If machine, what programmatic interface is supported and carries compatibility commitments?
4. **Is there a suitable official SDK?** If yes, does it support the exact runtime, API version, auth, error handling, and retries the project needs?
5. **What is the integrator authorized to do?** Are the selected endpoints, data, credentials, and resource scopes permitted?
6. **What is the coupling cost?** If the schema, SDK, UI, or DB changes, who must make edits; are changes announced in advance?
7. **How are incidents investigated?** Are there correlation IDs, logs, queryable states, accountable owners, and recovery paths?
8. **Does capacity meet load, latency, and security needs?** Evaluate with real figures and constraints rather than assumptions.

No single mechanism fits every case. A sound design typically **combines** multiple mechanisms while keeping responsibility boundaries clear: UI for humans, libraries for local logic, SDKs for convenient API consumption, APIs for cross-system contracts, and DBs for managing data within an ownership boundary.

## 11. Common Misconceptions

| Misconception | More Accurate Explanation |
| --- | --- |
| "An API is an HTTP URL." | An HTTP endpoint is one form; APIs can also be library functions, RPCs, or event interfaces. |
| "Libraries and APIs are opposites." | Libraries **expose their own APIs**, yet in-process library calls differ operationally from remote service API calls. |
| "Using an SDK means no need to understand the API." | An SDK helps call the API; consumers still must understand states, errors, security, limits, and business semantics. |
| "SDKs handle all retries safely on their own." | Retries are safe only when matched to operation characteristics and idempotency contracts; SDK defaults may be unsuitable. |
| "Having a website means there is a stable API for integration." | A web page may call internal APIs, yet those endpoints are not necessarily published or supported externally. |
| "UI automation is equivalent to using an API." | Screen automation depends on UI and user sessions, carrying a different change lifecycle from machine-to-machine contracts. |
| "DB connections are faster so they are always better than APIs." | Direct queries may skip a layer yet increase schema coupling, privilege scope, DB load, and risk of bypassing rules. |
| "Writing SQL into a table executes the business operation." | Business processes may involve validations, transactions, policies, and external events that the authoritative system must enforce. |
| "No response means the operation did not run." | Over a network call, the operation may have completed before the response was lost; safe lookup or retry mechanisms are needed. |
| "An API just returning the right data is enough." | Contracts also cover permissions, data meaning, states, errors, performance, reliability, and compatibility. |

## 12. Practical Exercise: Choosing Integration Boundaries for a Training System

An enterprise has its own online learning platform and a partner HR service. The business sets four requirements:

- Learners enter an employee ID to verify they belong to the organization.
- The learning platform automatically reports course completion results to the HR system.
- HR staff need to view completion history when handling appeals.
- The analytics team needs a monthly completion report, refreshed on an agreed schedule.

**Tasks:**

1. For each requirement, identify the consumer, authoritative system, and required data.
2. Propose an integration mechanism: remote API, SDK if available, local validation library, staff UI, or reporting data channel. Explain why.
3. List at least two risks if the learning platform writes directly to the training results table in the partner's DB.
4. Name two failure scenarios the API contract must address, including one duplicate send and one lost response.
5. Identify which changes require compatibility testing: API schema, SDK version, HR UI, or reporting data structure.

### Suggested Solution

| Need | Design to Consider | Explanation |
| --- | --- | --- |
| Verify employee ID | Authorized lookup API; library only checks input format | Authoritative HR data lives in the partner system; local format checks cannot prove an employee exists. |
| Submit completion result | Partner-supported API or message; optional SDK | Requires completion-recording semantics, enrollment/attempt ID, deduplication, and outcome verification. |
| HR views history | HR system's UI backed by authorized APIs | Human-operated workflow; screens require access control and explanatory details. |
| Monthly report | Reporting/bulk API, data warehouse, or governed data interface | Evaluates load, data freshness, privacy, and sync cadence. |

For example, when the same completion event is resent, the HR system must know whether it belongs to the **same attempt** or a valid retake. When a response is lost, the learning platform cannot assume the partner failed to record it; a reference ID and result lookup mechanism are required. Writing SQL directly could bypass certification evaluation rules and corrupt audits if internal tables are not published as an integration contract.

No single option is automatically right for every case. An answer should state **promises, access rights, responsibilities, and recovery mechanisms**, along with assumptions to be confirmed by system owners.

## 13. Pre-Selection Checklist for Integration Approaches

- [ ] Business goal and system owning the authoritative outcome are identified.
- [ ] Programming interfaces (APIs) are distinguished from reusable code (libraries), integration toolkits (SDKs), and human UIs.
- [ ] Whether the needed API is in-process, HTTP, RPC, or event-based is clear; APIs are not assumed to be REST-only.
- [ ] For SDKs, which API it calls, supported versions, error/retry behavior, and credential handling are known.
- [ ] For UI automation, whether the interface is owner-supported and how maintenance is handled on UI changes are established.
- [ ] For DB connections, privileges, supported schemas/views, load impact, and risks of bypassing business rules are understood.
- [ ] Each boundary has appropriate authentication, authorization, data protection, and monitoring accountability.
- [ ] Timeouts, duplicate requests, lost responses, delayed states, and reconciliation are accounted for over network calls.
- [ ] Required latency, throughput, data freshness, and consistency for the journey have been evaluated.
- [ ] An update, compatibility testing, and migration plan exists when APIs, SDKs, libraries, UIs, or data schemas change.

**Key takeaway:** **An API is a contract for capabilities usable by other software**; a **library** is code included in an application and usually has its own API; an **SDK** is a toolkit for working with a platform or API; a **UI** is optimized for humans; a **DB connection** grants data access per privileges and storage models. In system integration, choosing the right boundary and governing promises around request–response, data, HTTP, errors, versioning, security, reliability, performance, and compatibility matters more than picking a technology out of habit.
