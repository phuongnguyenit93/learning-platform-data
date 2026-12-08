# CloudFlow and Multi-Step Task Orchestration on Alibaba Cloud

A customer places an order in a Spring Boot application. The system must validate the order, reserve inventory, capture payment, create a shipment, and send a notification. These steps may run across **Function Compute (FC)**, ECS/ACK, RDS, ApsaraMQ, and partner APIs. Keeping a single HTTP request open while waiting for every system to finish is prone to timeouts, whereas manually chaining callbacks and status tables is difficult to audit and recover when failures occur.

**Alibaba Cloud CloudFlow (also called Serverless Workflow in some docs/APIs)** is a managed distributed task orchestration service. Rather than having one function directly invoke multiple services and manage every retry itself, you define a **state machine** composed of steps, conditional branches, parallel execution, waits, error handling, and termination states. CloudFlow tracks execution progress and coordinates steps per the workflow definition; business logic and database mutations remain the responsibility of your applications or target services.

This lesson belongs to the **API and Workflow Orchestration** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, connecting ECS, ACK, FC, RDS, RAM, VPC, EventBridge, OSS, API Gateway, observability, and cost control. The focus is on **designing safe, recoverable, measurable multi-step flows with controlled side effects**, not merely dragging boxes on a visual canvas.

> **Scope as of 11/2026:** Prefer the **new CloudFlow version** and YAML FDL in the form **Type: StateMachine / SpecVersion: v1 / StartAt / States**. Some older lessons still use lowercase FDL **version: v1 / type: flow / steps**; do not mix two generations of syntax in the same flow. Examples use **ap-southeast-1 (Singapore)** for illustration, but always verify availability of CloudFlow/FC/EventBridge and each integration in your account/region before creating resources. Example ARNs, roles, workflows, payloads, durations, and fees are neither real resources nor actual SLAs.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **orchestration** from **choreography**, API request chains, event routing, and database transactions.
2. Choose between **Standard mode** and **Express mode** based on duration, callbacks, latency, throughput, and execution observability.
3. Read and write **FDL StateMachine** definitions with **Task, Pass, Choice, Parallel, Map, Wait, Succeed, Fail**, StartAt/Next/End.
4. Design **input/output propagation**, JSONPath, InputConstructor/OutputConstructor, while keeping payloads compact and reducing PII exposure risks.
5. Connect **FC:InvokeFunction**, Alibaba Cloud OpenAPI, HTTP:Request, EventBridge:PutEvents, and appropriate service integration modes.
6. Use **Retry, Catch, and timeouts**, distinguishing transient errors, permanent errors, and the impact of retrying after a target service has already committed.
7. Design **Saga compensation**, idempotency, business state guards, and transactional outboxes for payment-and-inventory workflows.
8. Invoke **StartExecution/StartSyncExecution**, inspect **DescribeExecution/GetExecutionHistory**, and design API status polling and event-driven schedules.
9. Configure **RAM execution roles, FC invocation permissions, TLS/secret management, and VPC/private endpoints** following least privilege.
10. Measure **state transitions, error rates, latency, Map fan-out, downstream quotas, and costs**, and build runbooks and fault-injection labs.

## 2. When Is Workflow Orchestration Needed?

### 2.1 Three Ways to Structure Flows

| Style | Idea | Strengths | Weaknesses |
| --- | --- | --- | --- |
| **Synchronous call chain** | HTTP API calls Service A → B → C | Simple for 2–3 short operations | Request timeouts, unclear retries, hard recovery |
| **Event choreography** | A emits event; B/C react via MQ/EventBridge | Loosely coupled; independent service scaling | Hard to observe end-to-end state; scattered dependencies and compensation |
| **Central orchestration (CloudFlow)** | State machine owns next step, retry/catch, and history | Visualized flow, auditing, callback and automation support | Adds orchestrator dependency, step transitions/cost; still requires idempotency design |

**You do not have to pick only one style for the entire system.** An application can use CloudFlow to orchestrate **critical business steps**, EventBridge to fan out **non-blocking notifications**, ApsaraMQ to handle **streaming events**, and RDS to maintain the **transactional source of truth**.

### 2.2 Use Cases Where CloudFlow Fits Well

- **Order fulfillment:** validate → reserve inventory → check payment → create shipment → notify, with rollback/compensation if a step fails.
- **Media pipeline:** OSS upload → validate → generate thumbnails → run OCR or AI → write metadata → publish.
- **Lightweight data pipeline:** EventBridge schedule → call FC to extract data → transform → export to OSS → send results.
- **Human approval:** wait for a reviewer to approve a high-value order via a **custom callback**.
- **Cloud resource automation:** inspect ECS instances, invoke OpenAPI/FC per policy, and wait for asynchronous tasks.
- **Batch fan-out:** Map over a list of object keys via FC with explicit concurrency limits and fault tolerance.

**Do not use CloudFlow to replace** ultra-high-throughput streaming processors, RDS ACID transactions, MQs providing strict per-key ordering, or batch compute engines like Spark; CloudFlow coordinates **when** to invoke and **how** to react, rather than acting as a big-data compute engine.

## 3. CloudFlow Architecture in the Alibaba Cloud Ecosystem

~~~mermaid
flowchart TB
  CLIENT["Mobile/Web client"] --> GW["API Gateway / ALB / Spring Boot API"]
  OSS["OSS ObjectCreated"] --> EBR["EventBridge event rule"]
  TIMER["Scheduled trigger"] --> EBR
  EBR --> START["CloudFlow StartExecution"]
  GW --> START
  subgraph CLOUD["CloudFlow: persisted workflow state"]
    START --> VALID["Task: Validate order"]
    VALID --> CHOOSE{"Choice: available?"}
    CHOOSE -->|Yes| RES["Task: Reserve inventory"]
    RES --> PAY["Task: Charge or verify payment"]
    PAY --> SHIP["Task: Create shipment"]
    SHIP --> DONE["Succeed"]
    CHOOSE -->|No| FAIL["Fail or business rejection"]
  end
  VALID -. "Invoke" .-> FC["Function Compute"]
  RES -. "Invoke" .-> FC
  PAY -. "Invoke" .-> FC
  SHIP -. "Invoke" .-> FC
  FC --> DB["RDS: business state + dedup"]
  FC --> MQ["EventBridge / ApsaraMQ"]
  CLOUD --> OBS["Execution history / ActionTrail / SLS"]
~~~

**Each run** is an **Execution** with its own input, state, output/error, and sequence of state transitions. The **Workflow definition** is the reusable blueprint; every new customer order starts a new Execution rather than creating a new flow.

### 3.1 Components and Responsibility Boundaries

| Component | What CloudFlow Handles | What Apps / Ops Still Must Handle |
| --- | --- | --- |
| Definition/state machine | Steps, state transitions, branching, state persistence per mode | Business rules and correctness |
| Task integration | Invokes FC/OpenAPI/HTTP per config | Endpoint existence, permissions, input/output contracts |
| Retry/Catch | Retries or branches on failure | Side-effect idempotency and compensation |
| Wait/callback | Holds execution waiting within mode limits | Caller authentication, timeouts, token security |
| Map/Parallel | Spawns branches and merges outputs | Downstream capacity, conflict-free writes, rate limiting |
| Logs/history | Records execution and step events | Audit retention, traces, PII minimization, alerts |
| Billing | Billed per step transitions per product policy | Separate fees for FC/RDS/OSS/EventBridge/API Gateway |

**CloudFlow does not create a distributed ACID transaction** across payment providers, RDS, and partner APIs. If one step charges money and the next fails, CloudFlow can invoke compensation, yet it cannot guarantee the refund completed unless downstream systems support idempotency and business reconciliation.

## 4. CloudFlow Standard vs. Express: Choose Before Deploying

Per [Standard and express modes](https://www.alibabacloud.com/help/en/serverless-workflow/latest/standard-workflow-and-express-workflow) updated 03/2026:

| Criterion | **Standard mode** | **Express mode** |
| --- | --- | --- |
| Goal | Long-running orchestration with full checkpoints/history | Fast, high-throughput API orchestration |
| Documented max duration | **1 year** | **5 minutes** |
| Execution model | Asynchronous, persists progress at each step | Synchronous, returns result upon completion |
| Delivery semantics | **At-least-once**; states may re-execute | Retries system errors; requires app-level policy |
| Reference start rate | **100 QPS** | **1,000 QPS** default, quota increase available |
| Reference concurrency | **10,000** | **10,000** default, quota increase available |
| TaskMode | `RequestComplete`, `WaitForCustomCallback`, `WaitForSystemCallback` | **`RequestComplete` only** |
| Execution history | Persisted full execution history, queryable via API | Differs from Standard; verify current tools/edition |
| Use cases | Order approval, long-running jobs, Saga, human steps | Request validation / short microservices APIs |

These figures are **documented reference limits**, not guaranteed throughput for your account. Quotas depend on account/region and can change via support tickets. Downstream concurrency of FC, RDS connection pools, and HTTP APIs is often lower than Execution creation rates.

### 4.1 Mode Selection Tree

~~~mermaid
flowchart TD
  A["Could total workflow duration exceed 5 minutes?"] -->|Yes| STD["Standard"]
  A -->|No| B{"Need external/human callbacks or long durable history?"}
  B -->|Yes| STD
  B -->|No| C{"API latency-sensitive with high QPS?"}
  C -->|Yes| EXP["Express (RequestComplete only)"]
  C -->|No| D["Standard or Express: benchmark and weigh ops/cost"]
~~~

**Do not use Express to wait 30 minutes for an approval** or `WaitForCustomCallback`. Conversely, do not blindly pick Standard for an endpoint returning HTTP responses in tens of milliseconds at thousands of QPS when Express can lower latency and cost within SLO bounds.

### 4.2 Wait State Constraints

Per [Wait state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/wait-wait) in the new FDL, each **Wait** step supports roughly **1–300 seconds** in Standard mode and **1–20 seconds** in Express mode. This is a **per-Wait-state limit**, distinct from the **maximum total Execution duration**. To wait hours or days for human approval, use Standard mode with **WaitForCustomCallback** or a proper scheduling/callback pattern rather than chaining thousands of Wait steps for polling and inflating costs.

## 5. New FDL Version and Commonly Confused Syntax

The new CloudFlow version uses a state-machine **Flow Definition Language (FDL)**. A typical definition looks like:

~~~yaml
Type: StateMachine
Name: hello-cloudflow-lab
SpecVersion: v1
StartAt: SayHello
States:
  - Type: Pass
    Name: SayHello
    Next: Complete
  - Type: Succeed
    Name: Complete
~~~

Field names are **case-sensitive**, so **Type** differs from **type**. **StartAt** points to the first state name; **Next** points to another state in the same scope; **End: true** marks a terminal state in the scope, while **Succeed** terminates early with success. A full FDL schema can include **Pass**, **Task**, **Choice**, **Parallel**, **Map**, **Wait**, **Succeed**, and **Fail**.

### 5.1 Comparing Legacy and New Syntax

| Meaning | Legacy FDL | New FDL (Preferred) |
| --- | --- | --- |
| Root | **type: flow** | **Type: StateMachine** |
| Version | **version: v1/v1beta1** | **SpecVersion: v1** |
| Steps | **steps** | **States + StartAt** |
| Transition | **goto** | **Next** |
| Iteration | **foreach** | **Map** |
| Input/output | **inputMappings/outputMappings** | **InputConstructor/OutputConstructor** |
| Retry interval scaling | **multiplier** | **BackoffRate** |
| Error payload | **error/cause** | **Code/Detail** |

**Never copy lowercase examples from legacy FDL/Serverless Workflow articles and add new `States/Next` keys into the same definition.** Alibaba Cloud provides a **conversion tool** guide, but always inspect placeholders and verify behavior in **Workflow Studio** before production use. [Differences and compatibility between versions](https://www.alibabacloud.com/help/en/serverless-workflow/latest/differences-and-compatibility-between-old-and-new-versions-of-serverless).

### 5.2 Authoring Conventions

- Give every state an identifiable **Name**, such as `ReserveInventory`, `CapturePayment`, `SendReceipt`.
- Use **StartAt + Next** consistently; avoid unreachable states or infinite loops.
- Define a **contract** for each Task: input schema, output schema, success state, errors, timeout, and idempotency key.
- Never pass large blobs/images/videos in input/output payloads; pass an **OSS URI** and essential metadata.
- Store **workflow definition versions, release tags, and change tickets** in an approved repository, and pin FC aliases/versions.
- Distinguish **service API accepted** from **business operation completed**; `TaskMode` must match.

## 6. Core States: Pass, Choice, Wait, Succeed, and Fail

### 6.1 Pass Makes No External Calls

**Pass** serves as a placeholder, forwards or transforms data, and validates control flow before real FC functions exist. Without `InputConstructor`/`OutputConstructor`, Pass forwards input according to new FDL semantics. It is ideal for testing `StartAt`/`Next`/`Choice` and inspecting Execution history without touching RDS.

~~~yaml
Type: StateMachine
Name: pass-two-steps-lab
SpecVersion: v1
StartAt: NormalizeInput
States:
  - Type: Pass
    Name: NormalizeInput
    Next: MarkSuccess
  - Type: Pass
    Name: MarkSuccess
    End: true
~~~

Send input:

~~~json
{"orderId":"order-demo-1001","amount":150000,"currency":"VND"}
~~~

**Expected:** the flow completes successfully without invoking FC or external APIs, and execution history records two Pass states. Pass checks control flow; it **does not perform SQL or JSON Schema validation** on behalf of your application.

### 6.2 Choice: Selecting Exactly One Conditional Branch

**Choice** evaluates **Branches** in definition order and picks the **first matching branch**. **Default is required** in new FDL; Choice **does not take `Next`/`End` directly on the state**. Each Branch specifies its own `Condition` and `Next`. [Choice state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/select-choice).

~~~yaml
Type: StateMachine
Name: order-routing-lab
SpecVersion: v1
StartAt: CheckOrderStatus
States:
  - Type: Choice
    Name: CheckOrderStatus
    Branches:
      - Condition: $Input.status == "APPROVED"
        Next: ProcessApproved
      - Condition: $Input.status == "REJECTED"
        Next: ProcessRejected
    Default: UnknownStatus

  - Type: Pass
    Name: ProcessApproved
    End: true

  - Type: Pass
    Name: ProcessRejected
    End: true

  - Type: Fail
    Name: UnknownStatus
    Code: InvalidOrderStatus
    Detail: status was not APPROVED or REJECTED
~~~

Run three inputs:

~~~json
{"orderId":"o-1001","status":"APPROVED"}
{"orderId":"o-1002","status":"REJECTED"}
{"orderId":"o-1003","status":"UNKNOWN"}
~~~

The first two cases succeed through their respective Pass states; the third transitions to Fail. **Unknown inputs must have an explicit handling path** rather than letting an undefined state produce a "green workflow that did no business work." In production, you might route invalid inputs to an audit Task before Fail.

### 6.3 Wait: Controlled State Delay

~~~yaml
Type: StateMachine
Name: wait-and-continue-lab
SpecVersion: v1
StartAt: WaitBriefly
States:
  - Type: Wait
    Name: WaitBriefly
    Seconds: 5
    Next: Continue
  - Type: Succeed
    Name: Continue
~~~

**Wait** suits brief delays between API calls, not external callbacks, long-polling, or durable queues. When waiting for a partner job to finish, choose **WaitForCustomCallback** or **WaitForSystemCallback** in Standard mode.

### 6.4 Succeed/Fail vs. Task Errors

| State | Meaning | Example |
| --- | --- | --- |
| **Succeed** | Deliberately ends successfully | Valid business rejection after notification/response is complete |
| **Fail** | Deliberately ends in failure with `Code/Detail` | Missing required input field; broken invariant |
| **Task failure** | API/function/timeout failed | FC timeout, RDS deadlock, 429 |
| **Choice default** | Fallback route when no branch matches | Reject unknown status or route to default path |

A valid business rejection **does not necessarily mean Execution Failed**; a workflow can Succeed with output `status=REJECTED`. Success/failure conventions must stay consistent across orchestration, API responses, and business metrics.

## 7. Parallel: Running Independent Branches and Joining Results

**Parallel** executes multiple branches **concurrently**, each with its own `StartAt`/`States`. The Parallel state completes only after all branches finish per semantics, merging their outputs; branch completion order is not guaranteed. Per new FDL (03/2026), a Parallel state supports up to **50 branches**. Legacy FDL docs listed 100—**do not apply the legacy limit to new definitions**. [Parallel state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/parallel).

### 7.1 Example with Two Independent Checks

~~~yaml
Type: StateMachine
Name: parallel-checks-lab
SpecVersion: v1
StartAt: RunChecks
States:
  - Type: Parallel
    Name: RunChecks
    Next: Complete
    Branches:
      - StartAt: CheckInventory
        States:
          - Type: Pass
            Name: CheckInventory
            OutputConstructor:
              inventoryAvailable: true
            End: true
      - StartAt: CheckCustomer
        States:
          - Type: Pass
            Name: CheckCustomer
            OutputConstructor:
              customerEligible: true
            End: true

  - Type: Succeed
    Name: Complete
~~~

By default in new FDL, branch outputs merge into an object keyed by **Branch0**, **Branch1**, for example:

~~~json
{
  "Branch0": {"inventoryAvailable": true},
  "Branch1": {"customerEligible": true}
}
~~~

**Do not assume Parallel output is an array like in legacy FDL.** When feeding outputs into subsequent states, use **OutputConstructor** to build a stable schema so downstream states do not silently break if branch ordering changes.

### 7.2 When Are Two Tasks Truly Independent?

Reading inventory availability and checking customer credit score **can run in parallel** if both read against an allowed snapshot/condition. Running **capture payment** and **reserve inventory** in parallel, however, means either can succeed or fail in arbitrary order, requiring compensation for both; sequential reserve-then-charge is often simpler.

~~~text
Safe parallel candidates:
  - Fetch product metadata
  - Fetch customer eligibility
  - Fetch shipping fee options

Risky if parallel without explicit Saga:
  - Capture real payment
  - Deduct physical stock
  - Issue non-cancellable external shipment
~~~

If one branch fails, **do not assume side effects in sibling branches were rolled back**. An external FC/HTTP call may have already committed before CloudFlow reports an error; you must reconcile and execute compensation.

## 8. Map: Iterating Over Lists and Controlling Fan-Out

**Map** applies the same workflow sub-graph across many items. Distinguish:

- **Inline Map:** iterates input items within Map/FDL limits; concurrency depends on the active mode.
- **Distributed Map:** runs each item/batch as its own **sub-workflow execution** with **Processor/ProcessorConfig**, supporting `ItemReader` from OSS, `ResultWriter`, and fault-tolerance policies.
- **Parallel:** defines a static set of branches typically executing different tasks.

### 8.1 Distributed Map Example Using Pass Only

~~~yaml
Type: StateMachine
Name: map-batches-lab
SpecVersion: v1
StartAt: ProcessItems
States:
  - Type: Map
    Name: ProcessItems
    ProcessorConfig:
      ExecutionMode: Express
    ItemsPath: $Input.Items
    MaxConcurrency: 3
    Processor:
      StartAt: EchoItem
      States:
        - Type: Pass
          Name: EchoItem
          End: true
    End: true
~~~

Input:

~~~json
{
  "Items": [
    {"objectKey": "bronze/a.json"},
    {"objectKey": "bronze/b.json"},
    {"objectKey": "bronze/c.json"},
    {"objectKey": "bronze/d.json"}
  ]
}
~~~

Per [Distributed Map mode](https://www.alibabacloud.com/help/en/serverless-workflow/latest/distributed-mode), `MaxConcurrency` bounds concurrent sub-workflow executions; it **does not guarantee item A completes before item B**. If `b.json` fails, you need policies for **per-item retries, tolerated failures, and reconciliation**.

### 8.2 Use OSS for Large Inputs

Never embed 100,000 object keys or image payloads inside workflow JSON input. In Distributed Map, **ItemReader** reads OSS datasets in supported formats such as **OSS_CSV, OSS_JSON_LIST, OSS_OBJECTS, OSS_INVENTORY_FILES**, and **ResultWriter** writes outputs back to OSS. Always verify RAM OSS read/write permissions, bucket region, object sizes, schema, item quotas, and storage costs.

### 8.3 Tolerated Failures: Workflow Success ≠ All Items Succeeded

When a Map processes 10,000 objects, **ToleratedFailureCount=100** allows up to that threshold of sub-executions to fail under policy. That is **unacceptable if 10,000/10,000 invoices must succeed**. For regenerable thumbnails, tolerated failures can make sense—provided you store failed object keys and run reconciliation.

**Never treat a Map status of `SUCCEEDED` as proof that 100% of items succeeded** when a failure threshold is set. Add data-quality checks verifying `successful_count + failed_count = total_count` against a clear business deadline.

## 9. Passing Data Between States and Payload Boundaries

### 9.1 Input, Output, and Context

- **Execution input:** the JSON received by `StartExecution`, such as `orderId` and `requestId`.
- **State input:** data passed to the current state from the previous/parent state; referenced via **$Input** in new FDL.
- **Task result:** the response from FC/OpenAPI/HTTP, which may differ in shape from the API input.
- **OutputConstructor:** reshapes responses/results into the output needed by the next state.
- **Workflow context:** execution/state metadata and context variables referenced via **$Context** where supported by FDL.

Legacy FDL used **$input, $local, inputMappings/outputMappings** with different semantics; do not transfer legacy `$local` mixing directly onto new StateMachine **$Input/$Context**.

### 9.2 Illustrative Application Data Flow

~~~text
StartExecution input:
  orderId, requestId, amount
     |
     v
ValidateOrder:
  body: {orderId, requestId, amount}
  output: {validated:true, total:150000, currency:"VND"}
     |
     v
ReserveInventory:
  input requires: orderId, total, currency
  output: {reservationId, reserved:true}
     |
     v
CapturePayment:
  input requires: orderId, reservationId, amount, idempotencyKey
  output: {paymentId, status:"CAPTURED"}
     |
     v
Persist business result (RDS) and notify
~~~

If Task A returns a huge raw API response packed with metadata, downstream state mappings can break or **exceed payload size limits**.

### 9.3 Keep Large Byte Payloads Out of Workflows

Some **legacy FDL** documents list a **32 KiB** limit per step for input/output/local variables; **check exact quotas for new FDL** rather than assuming legacy limits apply identically across every mode. Regardless of exact quotas, the safe pattern is:

~~~json
{
  "requestId": "req-1001",
  "object": {
    "bucket": "orders-lab-bucket",
    "key": "jobs/req-1001/input.json",
    "versionId": "optional-object-version"
  },
  "traceId": "trace-demo-001"
}
~~~

Never put binary images, lists of PII records, or AccessKeys into Execution inputs or outputs. Persist large payloads in **OSS with SSE/KMS, access policies, TTLs, and object versioning**, passing **URI + checksum/version** so downstream steps never read an overwritten object by mistake.

### 9.4 Input Validation Belongs at Trust Boundaries

CloudFlow Choice evaluates expressions; it **does not replace JSON Schema validation, authentication, or authorization**. Validate payloads in Spring Boot/API Gateway before starting execution, and have FC `ValidateOrder` verify the **source of truth**, order ownership, amount/currency, and valid business state transitions. Never trust a client-supplied `status=APPROVED` to trigger payment capture.

## 10. Task Integration: FC, Alibaba Cloud APIs, and HTTP

**Task** executes an action outside CloudFlow. In new FDL, a Task specifies an **Action** naming the service/API operation:

| Action | Purpose | When to Use |
| --- | --- | --- |
| **FC:InvokeFunction** | Invoke a Function Compute function | Order validation, metadata transformation, DB transaction wrappers |
| **ECS:DescribeInstances** | Call Alibaba Cloud OpenAPI | Inspect ECS instance state before maintenance |
| **EventBridge:PutEvents** | Publish an event to an EventBridge bus | Notify independent downstream systems |
| **HTTP:Request** | Call an external HTTP/HTTPS endpoint | Partner APIs protected by auth/TLS |
| **CloudFlow/child workflow action** | Invoke a sub-workflow via service integration if supported | Modularize reusable sub-workflows |

New FDL integrates natively with many Alibaba Cloud APIs. However, **each API has its own request fields, permissions, limits, and async semantics**; read the target operation docs rather than guessing parameters. [Task state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/task-task).

### 10.1 FC Invocation Example

~~~yaml
Type: StateMachine
Name: fc-validation-lab
SpecVersion: v1
StartAt: ValidateOrder
States:
  - Type: Task
    Name: ValidateOrder
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      invocationType: Sync
      resourceArn: acs:fc:ap-southeast-1:ACCOUNT_ID:functions/validate-order/LATEST
      body:
        orderId: order-demo-1001
        requestId: req-demo-0001
    Timeout: "20"
    Next: Complete

  - Type: Succeed
    Name: Complete
~~~

This is an **FDL template with ARN/account ID placeholders**. Before running, create the matching FC function, configure roles, replace the ARN, and **replace static body fields with dynamic mappings from Execution input** as needed. **LATEST** works for labs, whereas production should pin controlled aliases/versions so long-running executions do not mix behavior across deployments.

### 10.2 FC `TaskMode` Is Not `invocationType`

**TaskMode** determines when **CloudFlow** marks a state finished. **invocationType** is the **Function Compute** API invocation mode (Sync/Async). They interact, yet are distinct:

| TaskMode | FC/API Behavior | When CloudFlow Advances | Supported Modes |
| --- | --- | --- | --- |
| **RequestComplete** | Sends request and receives response | After API response returns | Standard, Express |
| **WaitForSystemCallback** | Starts async job where integrated service notifies completion | After service completion callback | Standard |
| **WaitForCustomCallback** | Sends task token to external worker/human | After calling `ReportTaskSucceeded`/`ReportTaskFailed` | Standard |

**Critical pitfall:** `RequestComplete` paired with **`invocationType: Async`** may only confirm that **FC accepted the async request**, not that the business job finished. If a workflow must wait for a 20-minute video transcode or payment settlement, use an appropriate callback integration mode (when supported) or another Task pattern rather than chaining `CreateInvoice` immediately after async acceptance.

### 10.3 Cloud OpenAPI Example

~~~yaml
Type: StateMachine
Name: ecs-readonly-check-lab
SpecVersion: v1
StartAt: InspectECS
States:
  - Type: Task
    Name: InspectECS
    Action: ECS:DescribeInstances
    TaskMode: RequestComplete
    Parameters:
      RegionId: ap-southeast-1
      VpcId: vpc-placeholder
    End: true
~~~

This example is **read-only metadata inspection**, yet it still requires a **RAM role granted `ecs:DescribeInstances` under an appropriate policy and resource scope**. That is an Alibaba Cloud ECS control-plane permission, not a database permission. Replace placeholders and verify supported fields before calling.

### 10.4 HTTP Third-Party Integration

**HTTP:Request** lets CloudFlow call HTTPS endpoints. Design rules:

- Call allowlisted domains only; prevent **SSRF** if URLs come from user input.
- Enforce TLS certificate validation and avoid putting API keys in query strings.
- Store/rotate outbound auth secrets safely; never embed Bearer tokens in workflow definitions or execution logs.
- Distinguish HTTP 200 responses carrying a **business error** in the body from transport-level Task success.
- Configure rate limits, timeouts, idempotent retries, and circuit breakers/bulkheads on targets.
- Check proxy constraints, private connectivity, and how CloudFlow workers reach VPC endpoints in your integration.

An HTTP 200 **does not confirm the partner committed the side effect** if they merely returned `accepted`/`queued`; add status/callback APIs or reconciliation.

## 11. Three Integration Modes: RequestComplete and Callbacks

### 11.1 RequestComplete

~~~mermaid
sequenceDiagram
    participant F as CloudFlow
    participant FC as Function Compute
    participant DB as RDS
    F->>FC: InvokeFunction(Sync)
    FC->>DB: Validate/write transaction
    DB-->>FC: Commit result
    FC-->>F: Result
    Note over F: Advance only after API response
~~~

Best for short operations where downstream services return the **actual outcome**. Express mode supports `RequestComplete` only; if an operation can exceed 5 minutes, Express does not fit.

### 11.2 WaitForSystemCallback

~~~text
CloudFlow Task:
  Submit async operation to supported integrated service
    → Target service accepts operation
    → CloudFlow waits
    → Target service reports actual completion
    → CloudFlow advances
~~~

**Not every Alibaba Cloud API supports system callbacks.** Use this mode only where service integration docs confirm support; never set `WaitForSystemCallback` on an arbitrary `HTTP:Request` expecting CloudFlow to watch a background job automatically.

### 11.3 WaitForCustomCallback

~~~mermaid
sequenceDiagram
    participant CF as CloudFlow Standard
    participant FC as Function Compute
    participant HUM as Approval UI/partner
    participant API as CloudFlow Callback API
    CF->>FC: Invoke with short-lived task token
    FC->>HUM: Create approval request (store token securely)
    FC-->>CF: Request accepted
    Note over CF: Task remains waiting
    HUM->>API: Approved/rejected via trusted backend
    API->>CF: ReportTaskSucceeded/ReportTaskFailed
    CF->>CF: Continue workflow with callback result
~~~

With `TaskMode: WaitForCustomCallback`, CloudFlow issues a task token and pauses the state until an external worker calls **ReportTaskSucceeded** or **ReportTaskFailed** (or the step times out). The token must never be treated as a public auto-approve link; always **authenticate and authorize** the reviewer on your backend before submitting the token. [Service integration modes](https://www.alibabacloud.com/help/en/serverless-workflow/latest/service-integration-pattern).

### 11.4 Callback Security Checklist

1. Store **execution ID, task token, requestId, reviewer identity, and expiration** inside a protected backend store.
2. Bind each token to one **specific approval step**; never expose raw tokens in emails or public webhooks.
3. Enforce **idempotent decisions** and unique approval records; double-clicking Approve must never double-charge.
4. Validate **reviewer role, current business state, and deadline** prior to calling `ReportTaskSucceeded`.
5. If a webhook/approval arrives after timeout, reject the **late callback** as a conflict rather than reopening a failed execution.
6. EventBridge receiving an approval event **does not automatically have `ReportTaskSucceeded` permission** unless granted via RAM.

### 11.5 Stopping a Workflow May Not Stop Underlying Jobs

When a **WaitForSystemCallback** workflow is stopped, CloudFlow attempts a **best-effort cancel** of the integrated job, which can fail due to permissions or service outages. Underlying tasks on FC/EMR/external HTTP services may **continue running, incurring costs or creating side effects**. Maintain a runbook to verify downstream job status, enforce timeouts/idempotency, and run independent cleanup. [System callback cancellation behavior](https://www.alibabacloud.com/help/en/serverless-workflow/latest/service-integration-pattern).

## 12. Retry, Catch, and Timeouts: Classifying Before Handling

Per [CloudFlow error handling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/error-handling), **Task, Parallel, and Map** states support **Retry/Catch**. **Retry is evaluated first**; only after retry attempts are exhausted do Catch rules run.

### 12.1 Retries by Error Class

| Error | Cause | Strategy |
| --- | --- | --- |
| **FC.ResourceThrottled** | Concurrency exceeded | Retry with backoff; inspect downstream quotas |
| **FC.ResourceExhausted** | Insufficient FC capacity | Bounded retry/escalate; review capacity |
| **FC.InternalServerError** | Transient service fault | Controlled retry |
| **FnF.TaskTimeout** | Single state exceeded timeout | Investigate timeout and side-effect state |
| **FnF.Timeout** | Entire execution timed out | Workflow-level runbook; do not retry blindly |
| **Business.InvalidOrder** | Invalid order | **No technical retry**; reject with audit log |
| **Business.InsufficientStock** | Out of stock | Emit business rejection; do not loop retries |
| **HTTP 429/5xx** | HTTP throttling/outage | Backoff/jitter; honor rate limits |
| **Payment.Ambiguous** | Timeout after gateway may have charged | Query status via idempotency key before retrying |

**FnF.ALL** is a catch-all wildcard; always place it after specific error rules. Never default to retrying **FnF.ALL** on non-idempotent side-effecting states, or you risk re-charging cards, re-issuing coupons, or creating duplicate shipments after an earlier attempt already ran.

### 12.2 FDL Task with Retry and Catch

~~~yaml
Type: StateMachine
Name: task-retry-catch-lab
SpecVersion: v1
StartAt: CallValidationFunction
States:
  - Type: Task
    Name: CallValidationFunction
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      invocationType: Sync
      resourceArn: acs:fc:ap-southeast-1:ACCOUNT_ID:functions/validate-order/LATEST
      body:
        orderId: order-demo-1001
    Timeout: "20"
    Retry:
      - Errors:
          - FC.ResourceThrottled
          - FC.InternalServerError
        Description: TransientFCError
        MaxAttempts: 3
        IntervalSeconds: 2
        BackoffRate: 2.0
        MaxBackoffSeconds: 15
    Catch:
      - Errors:
          - Business.InvalidOrder
        Description: InvalidBusinessInput
        OutputConstructor:
          errorCode: InvalidOrder
          retryable: false
        Next: Rejected
      - Errors:
          - FnF.ALL
        Description: UnexpectedFailure
        OutputConstructor:
          errorCode: UnexpectedFailure
          retryable: false
        Next: Failed
    Next: Validated

  - Type: Succeed
    Name: Validated

  - Type: Succeed
    Name: Rejected

  - Type: Fail
    Name: Failed
    Code: ValidationTaskFailed
    Detail: unrecoverable task error in validation
~~~

**In Catch, `OutputConstructor` builds the payload passed to the next state.** Without it, the Catch target state may lack correlation fields required for compensation (such as `reservationId`), so persist state/outbox correlation in RDS or build deterministic error payloads. **`Business.InvalidOrder`** here is a **custom error contract**—your FC function must emit the matching error code recognized by CloudFlow, as it is not a built-in CloudFlow error.

### 12.3 Backoff and Retry Budgets

For example, a Task with 3 retries, initial interval 2s, and backoff rate 2 produces delays around **2, 4, 8 seconds** between attempts depending on engine counting rules. Total duration equals **each attempt's execution duration plus backoff intervals**; keep state timeouts, workflow timeouts, and FC timeouts consistent.

If 1,000 Executions hit FC 429 simultaneously and immediately retry in lockstep, retry storms prolong outages. Combine **bounded concurrency, jitter at downstream queues/services, and rate limits** rather than merely bumping `MaxAttempts`. CloudFlow provides `BackoffRate`/`MaxBackoffSeconds`, yet **do not assume every retry policy includes jitter automatically**.

### 12.4 Catch Does Not Perform Rollback Automatically

~~~text
ReserveInventory succeeded (RDS committed reservation)
CapturePayment failed (provider unavailable)
Catch → CompensationFunction

CompensationFunction must:
  - Locate reservation by reservationId
  - Check current state and deadline
  - Release reservation exactly once
  - Record compensation outcome in durable DB
  - Emit alert if release fails repeatedly
~~~

If one **Parallel** branch succeeds before a sibling branch fails, Catch on Parallel does not undo the already-committed branch automatically. Track **which branches committed** and coordinate reverse actions explicitly.

## 13. Saga Compensation: Coordinating Distributed Transactions

An order workflow comprises steps:

~~~text
T1: Reserve inventory
T2: Capture payment
T3: Create shipment
T4: Send confirmation
~~~

Each step may commit across **distinct databases and external providers**. CloudFlow cannot span a single RDS ACID transaction across all of them. **Saga** splits the workflow into **local transactions** paired with **compensating actions** if a later step fails.

### 13.1 Action and Compensation Table

| Forward Step | Committed Side Effect | Required Compensation | Caveat |
| --- | --- | --- | --- |
| `ReserveInventory` | Stock held for the order | `ReleaseReservation` | If already picked/shipped, simple release may be invalid |
| `CapturePayment` | Payment gateway confirmed capture | `RefundPayment` or void per state | Refunds may be async and can fail |
| `CreateShipment` | Carrier accepted dispatch request | `CancelShipment` if permitted | Carrier may already have picked up the parcel |
| `SendNotification` | Email/SMS sent | Cannot truly unsend | Send correction notice if necessary |

**Compensation is not ACID rollback.** Refunds can take days, partner APIs may forbid cancellation, or physical work may be irreversible. A Saga needs **business owners, `COMPENSATING`/`COMPENSATED`/`MANUAL_REVIEW` states**, and escalation rules.

### 13.2 Reverse-Order Compensation Flow

~~~mermaid
flowchart TD
  START["OrderCreated"] --> RES["ReserveInventory"]
  RES --> PAY["CapturePayment"]
  PAY --> SHIP["CreateShipment"]
  SHIP --> DONE["COMPLETED"]
  RES -. "Failure before reserve commit" .-> REJECT["REJECTED"]
  PAY -. "Failure after reserve" .-> REL["ReleaseReservation"]
  SHIP -. "Failure after payment" .-> REF["RefundOrVoidPayment"]
  REF --> REL
  REL --> COMP["CANCELLED/COMPENSATED"]
  REF -. "Compensation failed" .-> REVIEW["MANUAL_REVIEW + alert"]
  REL -. "Compensation failed" .-> REVIEW
~~~

When shipment creation fails, flows typically **refund/void first, then release inventory** per business policy, though ordering and conditions vary by domain. Never release inventory blindly if the warehouse has already picked/shipped the items outside a cancellation flow.

### 13.3 Three Safety Principles

1. **Every forward Task carries an idempotency key**, such as `orderId + operationType + operationVersion`; never mint a new key per retry.
2. **Every compensation Task is also idempotent** and state-checked. Calling `ReleaseReservation` twice must leave the same state as calling it once.
3. **Canonical state lives in RDS/appropriate transactional stores**, not solely in workflow JSON context. Workflow history coordinates and audits execution; it never replaces ledgers, payment records, or inventory locks.

### 13.4 Handling a Timeout Right After Charging Payment

~~~text
CloudFlow → FC CapturePayment
  FC → PaymentGateway: charge(orderId, idempotencyKey)
  Gateway commits charge
  Network response lost
  CloudFlow sees timeout
~~~

**Never blindly retry the charge** even when CloudFlow Retry is configured. FC must pass the **exact same payment idempotency key** or query transaction status first; if the outcome remains ambiguous, set business state to **`PAYMENT_RECONCILING`**. Without this guard, a single execution can double-charge a customer.

## 14. Transactional Outbox and Execution Identity

Suppose Spring Boot writes an RDS order and then calls CloudFlow `StartExecution`:

~~~text
1. INSERT order + COMMIT
2. Call StartExecution
   └── CloudFlow service unavailable
3. Order exists, yet workflow never starts
~~~

Reversing the order risks running a workflow for an **uncommitted** order. A **transactional outbox** closes the gap by persisting **Order + OutboxEvent in the same local transaction**. A relay reads the outbox and invokes `StartExecution` in a retry-safe manner.

### 14.1 Illustrative RDS Schema

~~~sql
-- MySQL lab only; never apply directly to production tables.
CREATE TABLE orders_demo (
  order_id VARCHAR(64) PRIMARY KEY,
  status VARCHAR(32) NOT NULL,
  version BIGINT NOT NULL,
  total_vnd DECIMAL(18,2) NOT NULL
);

CREATE TABLE order_workflow_outbox_demo (
  event_id VARCHAR(128) PRIMARY KEY,
  order_id VARCHAR(64) NOT NULL,
  execution_name VARCHAR(128) NOT NULL UNIQUE,
  action_type VARCHAR(64) NOT NULL,
  created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  dispatched_at TIMESTAMP(6) NULL,
  last_error VARCHAR(255) NULL
);
~~~

**Never store payment card details, approval tokens, or FC credentials inside the outbox.** Keep only business identifiers and essential metadata.

### 14.2 Commit Within One Transaction

~~~sql
START TRANSACTION;
INSERT INTO orders_demo (order_id,status,version,total_vnd)
VALUES ('order-demo-1001','PENDING',1,150000);
INSERT INTO order_workflow_outbox_demo
  (event_id,order_id,execution_name,action_type)
VALUES
  ('evt-order-demo-1001-v1','order-demo-1001',
   'exec-order-demo-1001-v1','START_ORDER_FLOW');
COMMIT;
~~~

The outbox relay requires **a lease/claim policy, retry backoff, pending-age alerts, max concurrency limits, and auditing**. When `StartExecution` hits a network error, the relay cannot tell if CloudFlow already accepted it. Use a **deterministic execution name** and status lookup before retrying.

### 14.3 Execution Name Semantics

Per [StartExecution API](https://www.alibabacloud.com/help/en/serverless-workflow/latest/api-fnf-2019-03-15-startexecution) updated 10/2026 for **Standard mode**:

- If **`ExecutionName` is omitted**, the service generates one automatically.
- If the **same `ExecutionName` is currently running**, the API returns the running execution instead of creating a new one.
- If the **same `ExecutionName` has already finished** (`Succeeded`/`Failed`), the API may return **`ExecutionAlreadyExists`**.
- If it does not exist yet, a new execution starts.

Thus, **`StartExecution` provides duplicate prevention per `ExecutionName` within documented limits**, yet **does not replace business idempotency**: one order may have multiple event versions or distinct flows, and a finished execution will not re-run simply because a client retries. Use a clear naming scheme—**`orderId + workflowAction + version`**—backed by a correlation table.

### 14.4 Idempotent FC Handler

Every side-effectful Task should enforce:

~~~text
handle(workflowExecutionId, orderId, operationId):
  authenticateCaller()
  validateBusinessState()
  BEGIN DB TRANSACTION
    SELECT operation ledger by operationId
    if applied:
       return storedResult
    validate expected orderVersion/state
    apply local transaction
    INSERT operation ledger (operationId, result, committedAt)
  COMMIT
  return result
~~~

The **operation ledger** needs a unique constraint and atomic transaction handling. If a remote payment gateway accepts an idempotency key, pass the same `operationId` on retries; if not, combine reconciliation and manual review for ambiguous responses. Workflow states can re-execute, particularly in **Standard at-least-once mode**.

## 15. Designing a Complete Order Workflow

### 15.1 Event and State Model

~~~text
Order states:
  PENDING → RESERVED → PAYMENT_CAPTURED → SHIPMENT_CREATED → COMPLETE
           └── REJECTED / CANCEL_PENDING / MANUAL_REVIEW

Workflow orchestration:
  ValidateOrder
   ↓
  ReserveInventory
   ↓
  CapturePayment
   ↓
  CreateShipment
   ↓
  SendConfirmation
   ↓
  Complete

Catch failure branches:
  ReserveInventory failure → business rejection/manual review
  CapturePayment failure → release reservation
  CreateShipment failure → refund/void payment then release reservation
  Compensation failure → MANUAL_REVIEW + alert
~~~

To ensure **multiple Executions cannot mutate the same order concurrently**, enforce aggregate versioning and unique operation records in RDS allowing only valid transitions. A unique `ExecutionName` alone cannot serialize different workflows targeting the same `orderId`.

### 15.2 FDL Skeleton for Happy Path and Compensation

~~~yaml
# SKELETON: replace Account ID, FC names, roles,
# payload mappings, error codes, and business contracts before deployment.
Type: StateMachine
Name: order-saga-lab
SpecVersion: v1
StartAt: ReserveInventory
States:
  - Type: Task
    Name: ReserveInventory
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      invocationType: Sync
      resourceArn: acs:fc:ap-southeast-1:ACCOUNT_ID:functions/reserve-inventory/LATEST
      body:
        orderId: order-demo-1001
        operationId: order-demo-1001-reserve-v1
    Retry:
      - Errors:
          - FC.ResourceThrottled
          - FC.InternalServerError
        Description: RetryInventoryTransient
        MaxAttempts: 2
        IntervalSeconds: 3
        BackoffRate: 2.0
    Catch:
      - Errors:
          - FnF.ALL
        Description: ReserveFailed
        OutputConstructor:
          reason: ReserveUnavailable
        Next: NeedManualReview
    Next: CapturePayment

  - Type: Task
    Name: CapturePayment
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      invocationType: Sync
      resourceArn: acs:fc:ap-southeast-1:ACCOUNT_ID:functions/capture-payment/LATEST
      body:
        orderId: order-demo-1001
        operationId: order-demo-1001-payment-v1
    Catch:
      - Errors:
          - FnF.ALL
        Description: PaymentFailed
        OutputConstructor:
          reason: PaymentNotConfirmed
        Next: ReleaseInventory
    Next: CreateShipment

  - Type: Task
    Name: CreateShipment
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      invocationType: Sync
      resourceArn: acs:fc:ap-southeast-1:ACCOUNT_ID:functions/create-shipment/LATEST
      body:
        orderId: order-demo-1001
    Catch:
      - Errors:
          - FnF.ALL
        Description: ShipmentFailed
        OutputConstructor:
          reason: ShipmentUnavailable
        Next: RefundPayment
    Next: Complete

  - Type: Task
    Name: RefundPayment
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      invocationType: Sync
      resourceArn: acs:fc:ap-southeast-1:ACCOUNT_ID:functions/refund-payment/LATEST
      body:
        orderId: order-demo-1001
    Catch:
      - Errors:
          - FnF.ALL
        Description: RefundFailed
        Next: NeedManualReview
    Next: ReleaseInventory

  - Type: Task
    Name: ReleaseInventory
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      invocationType: Sync
      resourceArn: acs:fc:ap-southeast-1:ACCOUNT_ID:functions/release-inventory/LATEST
      body:
        orderId: order-demo-1001
    Catch:
      - Errors:
          - FnF.ALL
        Description: ReleaseFailed
        Next: NeedManualReview
    Next: Cancelled

  - Type: Succeed
    Name: Complete

  - Type: Succeed
    Name: Cancelled

  - Type: Fail
    Name: NeedManualReview
    Code: SagaRequiresAttention
    Detail: compensation or forward task could not complete
~~~

**This skeleton illustrates routing mechanics, not a workflow ready for production without adaptation.** Request bodies use **static lab data**; multi-order workloads require **`InputConstructor`/Parameters JSONPath mappings** from execution input and prior task outputs, plus pinned FC aliases and roles. Distinguish **`PaymentNotConfirmed`** from a definitively failed payment: releasing inventory immediately after an ambiguous timeout without reconciliation can corrupt business state.

### 15.3 Gaps to Close Before Production

- `ReserveInventory` must return **`reservationId`**; `ReleaseInventory` must consume that exact `reservationId`, not merely `orderId` if an order has multiple attempts.
- `CapturePayment` must return **`paymentId`, gateway status, `idempotencyKey`**; `RefundPayment` must only execute when payment was genuinely captured.
- `CreateShipment` must verify whether a shipment was created (a timeout may have succeeded); `CancelShipment` must handle cases where creation committed.
- Catch paths must **preserve correlation IDs and step outcomes** in durable RDS or tested `OutputConstructor` mappings rather than hardcoding static reasons.
- `NeedManualReview` must write a **persisted incident record/alert**, never silently enter a Fail state unnoticed.
- Retries need business-specific errors and explicit per-task and compensation timeouts instead of catching everything with `FnF.ALL`.
- Execution/Task outputs must redact PII and payment tokens from histories and logs.

### 15.4 Choose Choreography for Notifications

**`SendConfirmation`** should not block completion of charging/shipping if it only sends marketing or confirmation emails. Emit **`OrderCompleted`** via EventBridge/ApsaraMQ once canonical state is `COMMITTED`, and let downstream notification services deliver with at-least-once/idempotent handling. Never fail the entire order flow simply because an SMTP relay had a transient blip, unless notification is a legal or mandatory business precondition.

## 16. Triggering Executions via API and API Gateway Design

CloudFlow supports manual triggers in the Console, SDK/CLI/OpenAPI calls, and schedules/events via EventBridge. API operations:

| Mechanism | Behavior | Best For |
| --- | --- | --- |
| **StartExecution** | Starts execution **asynchronously**, returning metadata tracked via `DescribeExecution`; 10/2026 docs specify **Standard** | Long orders, Sagas, approvals |
| **StartSyncExecution** | Executes **synchronously**, waiting for the workflow result; belongs to **Express** per mode docs | Short API orchestration |
| **DescribeExecution** | Retrieves execution status, output, and metadata | Status polling, recovery/reconciliation |
| **GetExecutionHistory** | Inspects step transition/event history where supported by mode | Root-cause analysis, auditing |
| **StopExecution** | Requests execution cancellation via API | Halting workflows (still inspect downstream effects) |

Never treat `StartExecution` and `StartSyncExecution` as interchangeable aliases; their supported modes **differ**. [Execute a workflow](https://www.alibabacloud.com/help/en/serverless-workflow/latest/execution-process) and [StartExecution API](https://www.alibabacloud.com/help/en/serverless-workflow/latest/api-fnf-2019-03-15-startexecution).

### 16.1 Alibaba Cloud CLI Example for Standard Mode

~~~bash
# CLI example in a lab environment using role/STS RAM credentials.
# Replace FlowName and ExecutionName with real identifiers.
# Execution names must follow CloudFlow quotas and uniqueness rules.
aliyun fnf StartExecution \
  --FlowName order-saga-lab \
  --ExecutionName exec-order-demo-1001-v1 \
  --Input '{"orderId":"order-demo-1001","requestId":"req-demo-1"}'

# Substitute real workflow/execution names to inspect.
aliyun fnf DescribeExecution \
  --FlowName order-saga-lab \
  --ExecutionName exec-order-demo-1001-v1
~~~

**Never hardcode AccessKey IDs or Secrets on the CLI.** Use CLI profiles, STS, or instance roles with scoped `fnf:StartExecution` and `fnf:DescribeExecution` permissions for allowed workflows. API calls target region-specific authenticated RPC/HTTPS endpoints such as **`{region-id}.fnf.aliyuncs.com`**, never unauthenticated browser requests. [Make CloudFlow API requests](https://www.alibabacloud.com/help/en/serverless-workflow/latest/call-method).

### 16.2 REST API Fronting a Standard Workflow

~~~mermaid
sequenceDiagram
    participant CL as Client
    participant API as Spring Boot API
    participant DB as RDS + Outbox
    participant CF as CloudFlow Standard
    participant WK as Outbox Relay
    CL->>API: POST /orders (Idempotency-Key)
    API->>DB: Insert order + outbox in one transaction
    DB-->>API: Commit
    API-->>CL: 202 Accepted + orderId + status URL
    WK->>DB: Read pending outbox
    WK->>CF: StartExecution deterministic name
    CF-->>WK: Execution info / existing execution
    CL->>API: GET /orders/{id}/status
    API->>DB: Read canonical status
    DB-->>API: PENDING / RESERVED / COMPLETE
    API-->>CL: Current business status
~~~

An HTTP **202 Accepted** from Spring Boot means **the request was accepted durably for processing**, not that CloudFlow finished; the backend must provide an outbox relay, status endpoint, and retry policy. **Never return `200 PAYMENT_CAPTURED`** immediately after `StartExecution` before payment has committed.

### 16.3 Illustrative API Contracts

~~~http
POST /orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: order-request-abc

{"items":[{"sku":"sku-demo-1","quantity":2}],"currency":"VND"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /orders/order-demo-1001/status
Content-Type: application/json

{"orderId":"order-demo-1001","status":"PENDING","requestId":"req-demo-1"}
~~~

~~~http
GET /orders/order-demo-1001/status HTTP/1.1
Authorization: Bearer <CLIENT_TOKEN>
~~~

~~~json
{
  "orderId": "order-demo-1001",
  "status": "PAYMENT_RECONCILING",
  "updatedAt": "2026-11-29T05:00:00Z",
  "retryable": false
}
~~~

**These HTTP snippets are Spring Boot API contract examples**, not automatic responses from CloudFlow. Avoid exposing **execution ARNs**, step error stacks, raw gateway payloads, or task tokens to end clients; the backend maps `orderId` to execution IDs internally.

### 16.4 Synchronous Express and API Deadlines

In Express mode, use `StartSyncExecution` via official SDKs for low-latency flows, ensuring **end-to-end timeouts** remain below API Gateway/client limits, Express limits, and downstream timeouts. If an HTTP client times out while Express is running, **never automatically retry POST without idempotency**, or duplicates can occur. For long-running tasks, use Standard mode + 202 polling or event callbacks.

## 17. Triggering via EventBridge, OSS, MQ, and Timers

### 17.1 EventBridge Scheduling Architecture

CloudFlow provides **Workflow Scheduling** built on **EventBridge rules/sources** to launch executions. Supported sources can include:

- **Scheduled triggers** (fixed cycle or cron);
- **Cloud service events** such as ECS, OSS, and supported governance events;
- **Custom events** via EventBridge event buses;
- **Event streams** such as RocketMQ, Kafka, RabbitMQ, Simple Message Queue, SLS, and DTS depending on connector/region availability;
- **HTTP/HTTPS schedules** with access controls per documentation.

**EventBridge scheduling delivery guarantees do not confer business exactly-once semantics.** Triggers can be delivered more than once; use **idempotent `StartExecution` naming** and unique RDS `requestId` checks to avoid spawning duplicate Sagas.

### 17.2 An EventBridge Schedule Is Not an In-Process Cron

~~~mermaid
flowchart LR
  TIMER["EventBridge cron"] --> EVENT["CloudEvent + UserData"]
  OSS["OSS ObjectCreated event"] --> RULE["EventBridge rule/stream"]
  EVENT --> EXEC["CloudFlow Execution"]
  RULE --> EXEC
  EXEC --> FC["Function Compute"]
  FC --> LAKE["OSS/RDS result"]
  EXEC --> OBS["Execution Records + alerts"]
~~~

Per [Time-based scheduling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/timing-scheduling) updated 09/2026, the CloudFlow console can provision a **Scheduled Trigger** backed by EventBridge. EventBridge must be enabled, proper RAM roles granted, and event bus/rule quotas respected.

### 17.3 Time-Zone-Aware Cron

Example running daily reconciliation at **02:00 Vietnam time (GMT+7)**:

~~~text
CloudFlow scheduling UI (requirements):
  ScheduleType = Scheduled Trigger
  TriggerCycle = Custom Cron
  TimeZone = GMT+7:00
  CronExpression = 0 0 2 * * ?
  UserData = {"job":"daily-reconcile","environment":"lab"}
~~~

**This is a configuration checklist, not a JSON OpenAPI payload.** Cron expressions in the new scheduler use **six fields** (`second minute hour day-of-month month day-of-week`). Verify Console timezone behavior, DST handling where relevant, delayed fires, and duplicate execution idempotency. **Never mix** legacy `@every`/`CRON_TZ` cron docs into the new scheduling UI if APIs/modes differ.

When EventBridge triggers a Schedule, **the Execution input is typically wrapped in a CloudEvents envelope**, placing custom payloads inside **`data.UserData`**. Consequently, an FDL definition expecting `job` at the top level will fail to locate it unless mapped from **`$Input.data.UserData.job`**. [Scheduling payload format](https://www.alibabacloud.com/help/en/serverless-workflow/latest/timing-scheduling).

### 17.4 OSS Event: Image Processing Workflow

1. A private OSS bucket receives `media/raw/upload-123.jpg`.
2. The OSS `ObjectCreated` event is routed through **EventBridge** matching the configured prefix/event type.
3. CloudFlow `StartExecution` passes **bucket/key/version/checksum** as input.
4. FC `ValidateObject` verifies MIME type, file size, ownership, and authorization.
5. `Parallel` or `Map` invokes FC functions for thumbnails, metadata extraction, or OCR as needed.
6. Metadata commits to RDS, and a **`MediaProcessed`** event publishes via EventBridge.
7. Downstream consumers outside the workflow update search indexes or send notifications.

**An object can be uploaded or overwritten multiple times.** Relying solely on `bucket + key` without version/checksum allows retries to process a newer file version. Anchor media pipeline idempotency on **object identity + version/checksum + processing configuration version**.

### 17.5 `EventBridge:PutEvents` Inside a Workflow

~~~yaml
Type: StateMachine
Name: eventbridge-publish-lab
SpecVersion: v1
StartAt: PublishEvent
States:
  - Type: Task
    Name: PublishEvent
    Action: EventBridge:PutEvents
    TaskMode: RequestComplete
    Parameters:
      id: evt-media-processed-demo-001
      source: demo.media-service
      type: demo.media.processed.v1
      eventBusName: media-events-lab
      subject: media/upload-123
      data:
        bucket: media-bucket-lab
        key: processed/upload-123.webp
    End: true
~~~

**Run only after provisioning the EventBridge bus and granting the execution role `Publish/PutEvents` permission.** Under `RequestComplete`, success only confirms EventBridge accepted the event; downstream targets execute **asynchronously**. For batch `PutEvents`, inspect **`FailedEntryCount` and `EntryList`** instead of treating HTTP 200 as all entries accepted. [EventBridge integration](https://www.alibabacloud.com/help/en/serverless-workflow/latest/integrated-event-bus-eventbridge).

### 17.6 HTTP Schedules and Authentication Controls

CloudFlow supports EventBridge **HTTP/HTTPS Events scheduling** per [EventBridge event schedules](https://www.alibabacloud.com/help/en/serverless-workflow/latest/eventbridge-event-scheduling). The console exposes security options such as **None**, **IP CIDR block**, or **secure domain** depending on trigger type.

**Never leave authentication as `None` on a public endpoint handling payments or resource provisioning** without compensating auth layers. Beyond CIDR/domain filters, apply API Gateway/WAF, request signatures, replay windows, secret rotation, and strict app-level validation. Treat any Internet-facing event as **untrusted input**.

## 18. RAM Execution Roles, FC Permissions, and Network Boundaries

### 18.1 Who Can Call What?

| Principal | Required Permissions | Never Grant Unnecessarily |
| --- | --- | --- |
| CloudFlow operator/CI | Create/edit/list/execute flows scoped by resource | Account-wide FullAccess unless strictly required |
| **CloudFlow execution role** | Invoke approved FC functions/APIs/`PutEvents` | `AdministratorAccess` |
| FC runtime role | RDS credentials/Secrets Manager/OSS/MQ within function scope | Permission to alter all CloudFlow definitions |
| API backend ECS/ACK role | `StartExecution`/`DescribeExecution` on allowed flows | Invoke arbitrary FC or read all executions |
| EventBridge trigger role | Start designated workflows only | Modify RAM role trusts or mutate RDS |
| Auditor | Read-only execution history and config | `StopExecution`, `UpdateFlow`, AccessKey management |

CloudFlow assumes a **RAM execution role** to call cloud services on the workflow's behalf. When configuring the role, set the trusted service to CloudFlow/Function Flow in RAM Console with the **exact trust policy** from official docs, and scope actions like **`fc:InvokeFunction`**, **`fnf:StartExecution`**, **`mns:SendMessage`** to explicit resource ARNs. [Execution role](https://www.alibabacloud.com/help/en/serverless-workflow/latest/create-exxcution-fole).

### 18.2 Two Distinct Identity Layers

~~~mermaid
flowchart TB
  USER["Authenticated API caller"] --> BACK["Spring Boot on ECS/ACK"]
  BACK --> ROLE1["App RAM role: fnf Start/Describe only"]
  ROLE1 --> CF["CloudFlow execution"]
  CF --> ROLE2["CloudFlow execution role"]
  ROLE2 --> FC["Invoke approved FC functions"]
  ROLE2 --> EB["PutEvents on approved EventBridge bus"]
  FC --> RUNTIME["FC runtime role"]
  RUNTIME --> DB["RDS credentials from approved secret source"]
  RUNTIME --> OSS["Scoped OSS prefix access"]
~~~

**The CloudFlow execution role does not replace the FC runtime role.** CloudFlow needs permission to **invoke the function**; inside FC, the function needs its own credentials and runtime role to access RDS, OSS, or MQ. FC does not inherit RDS access simply because CloudFlow was allowed to start executions.

### 18.3 Task-Scoped Least Privilege

- If a flow only calls `validate-order` and `reserve-inventory`, scope `fc:InvokeFunction` to those ARNs instead of `fc:*` on all resources.
- If a flow publishes only to the `order-events` bus, restrict `PutEvents` to that bus ARN.
- If an FC image processor reads `raw/` and writes `processed/`, scope OSS permissions to those prefixes instead of full bucket access.
- Separate **dev/staging/prod** roles, resource groups, event buses, and secret stores; never share one execution role across unrelated workflows.
- Restrict `UpdateFlow`/`StopExecution`, since altering definitions or stopping Sagas can corrupt active transactions.
- Enable **ActionTrail/RAM auditing** to track changes to roles, flow definitions, triggers, and FC aliases.

### 18.4 VPC/TLS, Secrets, and Payload Hygiene

**CloudFlow is a managed orchestrator**, not a Pod inside one of your application vSwitches. A Task invoking FC or HTTP follows its own network paths and endpoint rules. Never assume **every `HTTP:Request` can reach a private RDS IP directly**; for RDS or private dependencies, deploy FC or an ECS/ACK adapter inside the VPC and have CloudFlow invoke FC. Verify VPC connectivity for each integration and region.

- All public endpoints must use HTTPS/TLS with proper authentication.
- Store DB passwords and partner API keys in a secrets store, never in YAML definitions or Execution inputs.
- CloudFlow history can store **state inputs, outputs, and errors**; exclude PII, card numbers, access tokens, and callback task tokens.
- For sensitive records, pass **opaque IDs** and let FC fetch them from RDS using an authorized principal.
- Enforce **token/callback expiration** and verify reviewer roles to block forged approvals.
- Review **cross-region data transfer and residency** if CloudFlow, FC, RDS, and OSS sit in different regions.

## 19. Observability: Execution History vs. Business Auditing

CloudFlow tracks **workflow execution state**, while operators also need visibility into **business outcomes** and **downstream health**. Maintain three observability layers:

1. **Execution/step level:** `WorkflowName`, `ExecutionName`, Task Name, status, Start/End, transitions, retries, errors.
2. **Dependency level:** FC invocation logs/duration/throttles, HTTP status/p99, RDS SQL errors/locks, EventBridge failed entries, OSS read/write metrics.
3. **Business level:** `orderId`, canonical state/version, `paymentId`, `reservationId`, fulfilled orders, unresolved compensations.

### 19.1 `GetExecutionHistory` and Event Types

Per [Differences between old and new CloudFlow](https://www.alibabacloud.com/help/en/serverless-workflow/latest/differences-and-compatibility-between-old-and-new-versions-of-serverless), new FDL records execution events such as:

| Event | Operational Meaning |
| --- | --- |
| **StateEntered** | Input received by the state from the prior step |
| **StateStarted** | State ready to run after input processing |
| **StateSucceeded** | State finished; output passed to next step |
| **StateFailed** | Step failed; check Retry/Catch |
| **StateTimedOut** | State hit timeout |
| **StateAborted** | State aborted |
| **TaskSucceeded** | Integrated service call succeeded at Task layer |
| **TaskFailed** | Integrated service call failed |

A `TaskSucceeded` on `EventBridge:PutEvents` does not prove an email was delivered; a `StateSucceeded` from FC proves FC returned OK, whereas actual business commits must be confirmed via database records and the idempotency ledger.

### 19.2 Correlation IDs and Log Fields

~~~json
{
  "service": "order-orchestrator",
  "flow": "order-saga-v1",
  "executionName": "exec-order-demo-1001-v1",
  "orderId": "order-demo-1001",
  "requestId": "req-demo-1",
  "currentState": "CapturePayment",
  "taskAttempt": 2,
  "operationId": "order-demo-1001-payment-v1",
  "businessState": "PAYMENT_RECONCILING",
  "durationMs": 1420,
  "traceId": "trace-demo-001",
  "result": "RETRYING"
}
~~~

**Never emit raw payment gateway payloads, access tokens, PII, or task callback tokens into SLS/logs.** Protect IDs with access scoping, retention policies, and masking. Propagate `traceId` end-to-end across API Gateway → Spring Boot → Outbox Relay → CloudFlow → FC → RDS/Partner APIs.

### 19.3 Minimum Dashboards

| Dashboard | Metrics | Danger Signals |
| --- | --- | --- |
| Workflow health | Execution start rate, Running/Succeeded/Failed, timeouts | Rising Failed count, stale Running executions |
| Task transitions | Retry attempts, Catch count, top failing state | Spikes in `CapturePayment`/FC throttles |
| Latency | End-to-end p50/p95/p99, per-state durations | p99 breaching SLA or overdue approvals |
| Backlog | Pending outbox age, unstarted orders, waiting callbacks | DB orders without corresponding executions |
| FC/downstream | Invocation errors, throttling, cold-start latency | Retry storms, queue saturation |
| Saga correctness | Uncompensated reservations, ambiguous payments, stuck `MANUAL_REVIEW` | States stranded even when flow marked Failed |
| Fan-out | Map items, failed items, active concurrency | Quota exhaustion, rising partial failures |
| Cost | Step transitions, FC billed duration, HTTP/API calls, SLS ingest | Retries/Map multiplying spend |

**Available built-in metrics vary across CloudMonitor/SLS/regions and workflow modes.** If metrics such as `uncompensated_reservations_total` are not built in, **instrument them from your application or RDS reconciliation jobs**. Run business alerts independently of the workflow engine's status.

### 19.4 Runbook to Trace a Failed Execution

~~~text
OrderId / RequestId / ExecutionName
    ↓
CloudFlow Execution Records / DescribeExecution
    ↓
Last state before failure + Retry/Catch/Timeout result
    ↓
FC invocation ID / HTTP request ID / service logs
    ↓
RDS transaction log + outbox + operation ledger
    ↓
Determine whether side effects already committed
    ↓
Idempotent replay / compensation / manual review
    ↓
Business reconciliation + close incident
~~~

Never treat **`StopExecution`** as a way to erase failure evidence. Stopping a workflow neither deletes RDS effects nor guarantees cancellation of external payments, nor replaces a compensation runbook.

## 20. Concurrency, Quotas, and Backpressure

### 20.1 CloudFlow Scale-Out Does Not Auto-Scale Downstream

Per 2026 mode docs, Standard has a reference start rate of **100 QPS** and Express **1,000 QPS** default, both with concurrency caps. Yet if RDS sustains only **300 concurrent writes**, invoking FC across 1,000 executions/s causes **connection storms** and cascading timeouts.

~~~text
Example:
  200 order executions/s
  Each execution calls 3 FC tasks
  Average DB write duration/task = 100 ms

Approximate concurrent DB operations at steady state:
  200 × 3 × 0.1 = 60 in-flight writes

With 10x burst + retries:
  Potential > 600 in-flight writes before throttling;
  RDS pool/locks/IOPS may become bottleneck.
~~~

This simplified **Little's Law** example assumes steady arrivals/service times, not capacity guarantees. Map fan-out and Parallel branches multiply concurrent downstream calls; enforce bounded **`MaxConcurrency`, FC concurrency/instance limits, queue depths, retry policies, and DB connection pools**.

### 20.2 Protecting Downstream Resources

| Downstream | Control Mechanism |
| --- | --- |
| FC | Reserved/maximum concurrency, timeouts, edition rate limits |
| RDS/PolarDB | Connection pools, short transactions, proper indexes, lock wait timeouts |
| OSS | Request quotas, batch sizes, key prefixes, lifecycle rules |
| Partner APIs | Client rate limits, `Retry-After`, idempotency, circuit breakers |
| EventBridge/MQ | Source/target throughput, retries, DLQs, retention |
| CloudFlow Map | **`MaxConcurrency`**, distributed mode, fault-tolerance policies |
| Cron triggers | Prevent overlapping runs; deterministic execution names / window locks |

### 20.3 When a Cron Job Overlaps

If a **daily reconciliation** workflow triggered at 02:00 takes **3 hours**, the next schedule or a manual operator click can spawn a second execution on the same dataset. Enforce a **business-date unique run lock/lease in RDS**, deterministic `ExecutionName`, and idempotent processing. CloudFlow's start API does not automatically lock **the same business date across distinct flow versions**.

### 20.4 Backpressure via ApsaraMQ

For heavy processing steps, instead of letting every Execution invoke FC concurrently, you can:

1. Have CloudFlow enqueue a **job request** into ApsaraMQ/SMQ.
2. Run a bounded-concurrency worker pool consuming messages.
3. Have workers commit results and invoke **`ReportTaskSucceeded`/`ReportTaskFailed`** with the callback token while Standard workflow waits (where supported).
4. Let CloudFlow resume upon callback instead of polling every second.

Protect **task tokens**, build idempotent MQ consumers and DLQs, handle callback expiry, and maintain correlation. Workers crashing after DB commit but before sending the callback require **reconciliation**; callback retries must not duplicate side effects.

## 21. CloudFlow Costs: Step Transitions and Total Flow Spend

CloudFlow is billed **pay-as-you-go by step transitions**, not a flat fee per workflow definition or per idle minute waiting. [CloudFlow billing overview](https://www.alibabacloud.com/help/en/serverless-workflow/latest/billing-billing) (06/2026) cites reference numbers:

- **5,000 free step transitions per month per Alibaba Cloud account** (including RAM users).
- **0.25 USD per 10,000 step transitions**.
- These are **documentation reference rates**; commercial pricing and quotas vary by region, account, and time. Always use the official pricing calculator/console for formal estimates.

### 21.1 Counting Transitions Across Control States

| Workflow Fragment | Illustrative Transitions |
| --- | --- |
| 1 Pass → 1 Succeed | Roughly 2 executed states |
| 1 Choice with 3 branches, 1 Task branch taken | **1 Choice + 1 Task = 2** |
| 1 Parallel with 3 branches, 1 Task each | **1 Parallel + 3 Tasks = 4** |
| 1 Map/Foreach over 4 items, 1 Task per item | **1 Map + 4 Tasks = 5** |
| Retry/catch | Actual count depends on execution history and mode/version billing rules |

**Only actually executed branches are counted**, not untaken Choice branches. Nested Maps/Parallels multiply transitions; verify **exact billing semantics for your state mode** instead of simply counting boxes on the designer canvas.

### 21.2 Standalone CloudFlow Billing Example

Suppose **100,000 executions/month**, averaging **8 transitions per execution**:

~~~text
Transitions = 100,000 × 8 = 800,000
Free transitions (reference doc tier) = 5,000
Billable transitions = 795,000

Reference CloudFlow transition fee:
  795,000 / 10,000 × 0.25 USD
  = 19.875 USD/month

Not yet included:
  Function Compute invocations + billed duration
  RDS/PolarDB transactions/storage/backups
  EventBridge/API Gateway requests
  OSS IO/storage + cross-region egress
  SLS/CloudMonitor logs/traces
  Network/NAT/private connectivity fees
~~~

**19.875 USD** is an **illustrative calculation from reference pricing**, neither a commercial quote nor total application spend. Never budget using orchestrator transition fees alone, as FC, DB, and network costs often dominate.

### 21.3 Why Retries and Fan-Out Multiply Costs

A Task retrying 4 times or a Distributed Map running 10,000 items creates additional executions/steps plus separate charges in integrated services. Yet **cutting step count** by stuffing all business logic into one monolithic FC function sacrifices visibility, least-privilege boundaries, and per-step retry isolation. Optimize for **cost per business-verified outcome**, not merely cost per transition.

### 21.4 Tracking Unit Economics

~~~text
Cost_per_successful_order =
    CloudFlow step charges
  + FC / RDS / EventBridge / OSS / API Gateway / network / monitoring
  + retries / compensation / manual handling
  ---------------------------------------------------------------
  number of orders finalized and reconciled correctly
~~~

Build dashboards sliced by **flow version**, **task state**, **execution outcome**, and **business success/failure**. If a release bumps average retries from 0.1 to 3, bills and p99 latency climb even when order volume stays flat.

## 22. HA, DR, and Durability Boundaries

### 22.1 CloudFlow Standard Checkpoints Do Not Replace Backups

Standard mode persists execution/step state so workflows can resume across service checkpoints, yet that is **not a backup of RDS or partner APIs**. When a workflow fails after mutating RDS, recovery relies on canonical business state and the operation ledger—not merely starting a fresh execution.

| Layer | What Must Be Protected | Strategy |
| --- | --- | --- |
| Workflow definition | YAML, version, role, alias | Git/IaC, change approvals, rollback |
| Workflow execution | `ExecutionName`, state/history, callbacks | CloudFlow Standard, history retention, metadata export |
| Transactional DB | Orders, payments, reservations, outbox | RDS backups/PITR, restore drills, encryption |
| FC/runtime | Versions/aliases, dependencies, secrets | Immutable deploys, versioned artifacts |
| Partner side effects | Payments, shipments, refunds | Idempotency keys, reconciliation, compensation |
| Object files | Input/output payloads | OSS versioning/lifecycle/SSE, checksums |
| Schedules and events | EventBridge rules, source configs | IaC/config exports, retry/DLQ, trigger alerts |

### 22.2 Cross-Region Workflows Introduce Added Complexity

A CloudFlow execution in one region can call resources in another where integrations allow, yet **latency, data sovereignty, egress fees, IAM roles, and failure domains** require careful design. DR planning needs:

1. Replicated **workflow definitions and resource mappings** in the DR region if supported.
2. Protected **RDS canonical state/outbox, OSS objects, and secrets** meeting RPO/RTO.
3. Guarantees that only **one active sequencer/worker** mints business `operationId`/versions at a time.
4. During failover, inventory in-flight executions and open partner requests in the primary region.
5. Replay strictly via **idempotency and aggregate state**; never blindly re-run whole Sagas.
6. Test scenarios like **payment captured with unknown shipment**, pending compensation, and late callbacks.

**Two flows in two regions do not automatically share an execution-state store or distributed transaction.** Active-active requires coordination/fencing, not merely copying YAML and enabling duplicate cron triggers.

### 22.3 Updating Workflow Definitions While Executions Are Running

Before renaming states, changing task ARNs, or modifying Catch paths:

- Check in-flight `Running`/`Waiting` executions and version pinning behavior supported by docs/SDKs.
- Deploy a **new flow version or workflow name** for new traffic when making breaking changes.
- Retain prior FC aliases/versions for older executions that need to resume.
- Keep callback backends, tokens, and compensation functions live until older executions drain.
- Review schema evolution: required fields, enum transitions, and idempotency keys.
- Maintain rollback definitions/aliases and change tickets.

**Workflows can remain `Running` across application deployments**, making backward compatibility far stricter than for stateless HTTP handlers.

## 23. Runbook: Common Multi-Step Orchestration Failures

| Symptom | Suspected Layer | What to Check |
| --- | --- | --- |
| Flow creation fails with invalid YAML | Mixed legacy/new FDL, bad `StartAt`/`Next` | `Type: StateMachine`, `SpecVersion`, state names, parser errors |
| Choice routes to wrong branch | JSONPath/field types, case-sensitive enums | Execution input, `$Input`, branch priority, `Default` |
| Map runs fewer items than input | `ItemsPath`/`MaxItems`/filters | Input array, processor, tolerated failure thresholds |
| Parallel succeeds yet data missing | Branch outputs/`OutputConstructor` | `Branch0`/`Branch1` mappings, state output |
| FC `InvokeFunction` `AccessDenied` | Missing RAM permission on execution role | Role trust policy, `fc:InvokeFunction`, exact versioned ARN |
| CloudFlow reports `FnF.TaskTimeout` | Step didn't return before timeout | FC duration, HTTP latency, timeout config |
| Workflow reports `FnF.Timeout` | Total execution exceeded limit | Standard/Express limits, Wait/callback durations |
| Spike in `FC.ResourceThrottled` | Insufficient FC concurrency | Account/function quotas, Map fan-out, retry storms |
| HTTP 200 yet business operation failed | Transport success ≠ business success | Body status, partner reconciliation |
| Async FC returns accepted and flow advances | `RequestComplete` only waits for API response | Switch to supported callback mode |
| Custom callback fails to resume | Bad/expired token, missing callback RAM perms | `ReportTaskSucceeded`/`Failed`, token store, timeout |
| Callback arrives after timeout | Execution/Task already terminated | Late-callback policy, manual review |
| FC still runs after `StopExecution` | Best-effort cancel; detached external job | Underlying job status, cancel API, cleanup |
| Payment double-charged | Retried ambiguous response without idempotency | Payment `operationId`, gateway transaction lookup |
| Reservation stranded after Saga fail | Compensation didn't run or failed | RDS ledger, Catch path, release retry |
| API client timed out and resent order | Missing API idempotency/outbox | `Idempotency-Key`, unique DB constraints |
| `ExecutionAlreadyExists` on `StartExecution` | Previous execution with same name finished | Look up prior outcome; do not blindly rename |
| New Execution ID for same order | Multiple flows/versions lacked business lock | Aggregate version/fencing, outbox uniqueness |
| EventBridge schedule didn't fire | Rule/bus quotas, RAM, disabled trigger | Scheduling tab, EventBridge rules, logs |
| Scheduled flow ran at wrong hour | UTC/timezone/cron mismatch | EventBridge `TimeZone`, six-field cron, DST |
| EventBridge Task succeeded, webhook skipped | `PutEvents` ACKed before downstream ran | EventBridge target logs/retries, callbacks if needed |
| SLS/logs contain secrets | Default/custom payload or header logging | Redaction, retention, incident response |
| CloudFlow bill jumped | Excessive transitions/retries/Map fan-out | Billing dimensions, flow versions, state histories |

### 23.1 Layered Investigation Order

~~~text
Flow name + ExecutionName + mode + region
    ↓
FDL version / StartAt / current state / input mapping
    ↓
Execution history / Retry / Catch / timeout / state error
    ↓
Execution role / FC function ARN / API auth / VPC/TLS
    ↓
Downstream result: did RDS/payment/OSS/partner COMMIT?
    ↓
Business operation ledger / idempotency / outbox / gap
    ↓
Decide: safe retry, compensate, reconcile or manual review
    ↓
Verify outcome, close incident and adjust alerts
~~~

**Never blindly retry a monetary Task before knowing whether the side effect already committed.** If uncertain, hold in **`RECONCILING`**, query the payment API using the idempotency key, and escalate with audit records.

### 23.2 Handling FC Throttling

1. Identify which state/task is emitting **`FC.ResourceThrottled`**, its frequency, and timing.
2. Inspect account/function concurrency quotas, FC metrics, and competing workloads.
3. Measure **Map `MaxConcurrency`**, Parallel branches, incoming executions/s, and retries.
4. Apply backpressure/reduce fan-out, or request approved quota increases if downstream capacity allows.
5. Ensure client retries use **bounded exponential backoff** rather than amplifying total FC traffic.
6. Re-measure end-to-end latency, failed executions, and cost afterward.

### 23.3 Unsticking a `WaitForCustomCallback` Execution

1. Check execution state and elapsed wait time against **task timeout**.
2. Confirm the worker/approval service actually received the **task token** for that execution.
3. Inspect reviewer/worker auth, token storage, expiry, and RAM callback permissions.
4. Ensure raw tokens are never sent in public webhooks; audit the approval decision.
5. If timed out, **do not generate a fresh token by re-charging payment**; assess business state before resuming/restarting.
6. Alert the owner when approvals breach SLA with an escalation/manual path.

## 24. Lab A — StateMachine Without External Services

**Objective:** build a runnable workflow **without FC/RDS/OSS** to test new FDL syntax, Choice/Parallel/Map, and Execution history. Run in Standard or Express per observation needs on an approved lab account only.

### 24.1 Preflight

1. Confirm CloudFlow is activated in a supported region and your RAM user can create/run lab workflows.
2. Create via **Use Blank Canvas** in CloudFlow Console and select the mode (for example Standard to inspect full history and test Wait).
3. Paste the **`Type: StateMachine`** samples from Section 6 into the YAML editor—never lowercase legacy FDL.
4. Verify the **Workflow Studio diagram** matches `StartAt`/`Next`/`End`.
5. Name and tag the lab with an owner for cleanup; do not attach a broad execution role since no cloud APIs are called.

### 24.2 Running Scenarios

| Test | Input | Expected |
| --- | --- | --- |
| Pass-only flow | Arbitrary `orderId` and `requestId` | `Succeeded`, exactly 2 Pass states |
| Choice approved | `status=APPROVED` | `ProcessApproved` |
| Choice rejected | `status=REJECTED` | `ProcessRejected` |
| Choice unknown | `status=UNKNOWN` | `Fail` with `InvalidOrderStatus` |
| Wait 5 seconds | Empty JSON | `Wait` state ~5s, then `Succeed` |
| Parallel | Empty JSON | Both branches finish; outputs `Branch0`/`Branch1` |
| Distributed Map | `Items` with 4 objects | 4 sub-workflow results, `MaxConcurrency` ≤ 3 |

**Verify using the execution record**, not merely a green UI icon. Archive redacted screenshots/JSON outputs, error details, and transition counts.

### 24.3 FDL Modification Exercises

1. Point `StartAt` to a non-existent state: observe the validation error, then revert.
2. Remove `Default` from Choice: verify YAML validation enforces a fallback.
3. Change `Type` to `type` on one state: observe parser rejection under the new schema.
4. Set Wait=400s in Standard mode: observe the per-Wait check (1–300s) without needing to execute it.
5. Lower `MaxConcurrency` from 3 to 1 and compare relative Map duration when Processor performs a noticeable delay.
6. Compare the same flow against legacy FDL in docs: list changed fields **without mixing syntaxes**.

### 24.4 Deliverable Report

~~~yaml
lab: cloudflow-statemachine-basics
region: ap-southeast-1
mode: Standard
evidence:
  - workflow-definition-validated
  - choice-three-inputs-tested
  - parallel-output-inspected
  - map-execution-history-inspected
checks:
  uses_new_fdl: true
  unexpected_external_apis: 0
  cost_observed_in_billing: true
status: training-only
~~~

This YAML template is a **lab worksheet**, not an API payload. Verify actual transition counts and clean up the workflow after capturing evidence.

## 25. Lab B — Calling Function Compute with Retry and Catch

**Objective:** observe a Task genuinely invoking FC and reacting to transient vs. business errors while never touching production RDS.

### 25.1 Preparation

1. Create an FC function **`validate-order-lab`** accepting JSON with `orderId`/`amount` and returning a simple response.
2. Define its contract: positive amount → `valid=true`; negative amount → custom business error or invalid result per chosen error contract.
3. Create a **CloudFlow execution role** granted only **`fc:InvokeFunction`** on that exact function/version.
4. Grant zero RDS, OSS, payment gateway, or EventBridge permissions for this lab.
5. Choose **Standard** to observe full retry/timeout behavior in a supported FC/VPC region.

### 25.2 Mock FC Handler Logic

~~~python
# Illustrative Python logic for the lab FC function.
# Packaging and event shape must match the real FC runtime.
def handler(event, context):
    import json
    data = json.loads(event) if isinstance(event, str) else event
    order_id = data.get("orderId")
    amount = data.get("amount")

    if not order_id:
        raise ValueError("Business.InvalidOrder")
    if amount is None or float(amount) < 0:
        raise ValueError("Business.InvalidOrder")
    if data.get("simulateTransientError"):
        raise RuntimeError("FC demo transient failure")
    return {"valid": True, "orderId": order_id}
~~~

**This pseudocode may need wrapper/serialization adjustments for your FC runtime.** For Catch to match **`Business.InvalidOrder`**, ensure your FC SDK/runtime emits the matching custom error code rather than assuming Python's `ValueError` message string automatically becomes the CloudFlow error type. For transient errors, inject failures safely in your isolated lab and record the **observed error code**.

### 25.3 Testing and Measurement

| Case | Expected Behavior |
| --- | --- |
| Valid input | FC called once, Task succeeded, Flow completed |
| Missing `orderId` | Business rejection; does not run 3 transient retries |
| Controlled FC throttle | Retries per interval/`BackoffRate`, then succeeds or catches |
| FC function version removed | Authorization/resource error classified clearly |
| Timeout after FC wrote lab metadata | No duplicate side effect applied if Task retries |
| Swap execution role for one lacking permission | `AccessDenied` without opening `AdministratorAccess` |

Capture **`ExecutionName`, state transitions, retry attempt counts, FC invocation logs, response/error codes, and billed invocations**. If Task logs show success while the business effect is wrong, the test fails—never report CloudFlow green alone.

### 25.4 Tuning Exercises

1. Scope `Retry` strictly to `FC.ResourceThrottled` and `FC.InternalServerError`.
2. Route `Business.InvalidOrder` to `Rejected`, and `FnF.ALL` to `Failed`.
3. Align `Timeout` with FC max duration and client SLOs.
4. Switch FC aliases/versions deliberately and test backward-compatible payloads.
5. Compare costs before and after curbing retry storms.

## 26. Lab C — Approval Callback and Non-Auto-Rollback Saga

**Context:** orders above **5 million VND** require manager approval prior to payment, potentially taking up to **24 hours**. This lab uses mock payments only.

### 26.1 Design

~~~mermaid
flowchart TD
  START["Start Standard Execution"] --> CH{"Amount >= approval threshold?"}
  CH -->|No| RES["Reserve test stock"]
  CH -->|Yes| AP["Create approval request + task token"]
  AP --> WAIT["WaitForCustomCallback"]
  WAIT -->|Approved| RES
  WAIT -->|Rejected/Timeout| REJECT["Release any reservation / cancel"]
  RES --> PAY["Simulated payment"]
  PAY -->|Success| OK["COMPLETED"]
  PAY -->|Failure| COMP["Release reservation"]
  COMP --> NO["CANCELLED / MANUAL_REVIEW"]
~~~

### 26.2 Walkthrough

1. Use **Standard mode**, never Express; verify the chosen integration supports task callback mode.
2. Have FC `CreateApproval` persist `approvalRequestId` and the task token in a **protected backend store** with expiry and allowed reviewer roles.
3. Have a reviewer log into the UI and verify backend authorization for that business unit.
4. On Approve/Reject, persist the decision idempotently before calling **`ReportTaskSucceeded`** or **`ReportTaskFailed`**.
5. If the reviewer submits the callback twice, verify the second submission does not duplicate payment effects.
6. If the reviewer fails to respond, enforce a timeout policy setting **`EXPIRED`**, alerting the owner, and avoiding indefinite stock holds.
7. If mock payment succeeded before CloudFlow timed out receiving the response, query status via `operationId` rather than double-charging.
8. Test **`StopExecution`** while a mock external job is still active and verify downstream cleanup is needed separately.

### 26.3 Pass Criteria

- Approvals record **authorized reviewer identity**, timestamp, and correlation.
- Task tokens never appear in client responses, emails, browser URLs, or SLS logs.
- Rejections never charge payment; timeouts never hold reservations forever.
- Retries and duplicate callbacks never multiply business effects.
- RDS business state matches CloudFlow execution history.
- A runbook/manual review path handles late callbacks and failed compensations.

## 27. Lab D — Media Pipeline Workflow from OSS/EventBridge

**Context:** a private OSS bucket holds 100 mock images; a workflow generates thumbnails and metadata. Do not run OCR on personal data in this lab.

### 27.1 Diagram

~~~mermaid
flowchart LR
  UP["Upload object to OSS"] --> EVT["EventBridge ObjectCreated"]
  EVT --> CF["CloudFlow Standard Execution"]
  CF --> V["FC validate/checksum"]
  V --> MAP["Map: thumbnail each rendition"]
  MAP --> META["FC write metadata RDS"]
  META --> PUB["EventBridge:PutEvents"]
  PUB --> MON["Projection/search notifications"]
~~~

### 27.2 Lab Steps

1. Create a lab OSS bucket with **`raw/`**, **`processed/`**, and **`logs/`** prefixes, blocking public access.
2. Configure an EventBridge `ObjectCreated` trigger to the workflow scoped by event type/prefix where supported.
3. Grant FC validate/thumbnail functions read access only to `raw/` and write access only to `processed/`.
4. Pass **`bucket + key + object version/checksum + requestId`**, never raw file bytes inside FDL.
5. Set a small Map **`MaxConcurrency`** (e.g., 3) across renditions, benchmark, and tune.
6. Persist metadata in RDS using an idempotent operation key; prevent duplicate rows on duplicate OSS events.
7. Publish `MediaProcessed` via EventBridge, inspecting **`FailedEntryCount`** and target retries.
8. Test corrupted images, deleted objects, FC timeouts, Map partial failures, and OSS permission denials.
9. Measure duration, billed transitions, FC invocations, OSS requests, SLS logs, and successful image counts.
10. Clean up triggers, roles, FC functions, and the lab bucket per approval and retention policy.

### 27.3 Failure Scenarios

| Scenario | Required Action |
| --- | --- |
| Duplicate `ObjectCreated` | Deduplicate using object identity + processing version |
| 1/100 corrupted image | Quarantine and record in failed-key list; never claim 100/100 succeeded |
| FC concurrency exhausted | Apply bounded retry, backpressure, and Map concurrency limits |
| Output file already exists | Conditional write/version check; avoid incorrect overwrites |
| EventBridge publish OK yet target failed | Track downstream status/DLQ independently |
| Workflow stopped while FC job still running | Reconcile underlying tasks and clean up |

## 28. Scenario Exercises and Solution Hints

### A. Payment Eligibility API Requiring <300 ms Response

A Spring Boot endpoint invokes CloudFlow to validate input, check order info, and return eligibility. Both FC tasks are fast and require no callbacks.

1. Choose Standard or Express?
2. Is `StartExecution` or `StartSyncExecution` appropriate for a synchronous API response?
3. If both FCs occasionally sum to >300 ms, which layer must time out?
4. What risk arises if clients retry POST after timeout?
5. Which `Idempotency-Key` and metrics should be attached?

**Guidance:** Express/`StartSyncExecution` merits a PoC for fast APIs, provided p95/p99 and upstream/downstream limits are measured. Never retry non-idempotent POST writes safely without establishing `Idempotency-Key` from day one.

### B. Expense Approval Taking 3 Days

Managers approve creating an ECS instance for batch jobs over several days. A team plans to use Express + Wait 259,200 seconds.

1. Why is Express unsuitable?
2. How does the per-Wait-state limit differ from max workflow duration?
3. Describe `WaitForCustomCallback` + reviewer authentication.
4. What happens if a late callback arrives after expiry?
5. If ECS already provisioned and the callback retries, is duplicate resource creation a risk?

**Guidance:** Use Standard mode with custom callbacks, TTLs, and auth. After approval, call resource APIs with idempotency/unique tags and check existence before creating again.

### C. Inventory Reserved, Payment Failed

`ReserveInventory` committed; `CapturePayment` returned `FC.InternalServerError`. CloudFlow retried 3 times then entered Catch.

1. Why can Catch alone not roll back RDS?
2. Where should compensation fetch `reservationId`?
3. What state applies if `ReleaseInventory` also fails?
4. Why does retrying `ReserveInventory` require a stable `operationId`?
5. How do you distinguish definitively failed payment from an ambiguous outcome?

**Guidance:** `ReleaseReservation` compensation must be idempotent and tracked; ambiguous payments require reconciliation rather than blindly releasing inventory or double-charging.

### D. Map Over 50,000 Objects Triggers Continuous FC 429s

A team sets an extreme `MaxConcurrency` to process OSS objects faster, exceeding FC account concurrency and pinning RDS metadata writes near 100% CPU.

1. Does raising CloudFlow `MaxConcurrency` create extra FC capacity?
2. How should concurrency be lowered and backpressure added?
3. If items fail, should `ToleratedFailureCount=50,000` be set so the workflow stays green?
4. Where should large outputs/results be stored?
5. What is the formula for cost per successfully processed object?

**Guidance:** Map does not infinitely scale FC or RDS; size fan-out to the bottleneck, store results in OSS, track failed IDs, and orchestrate backfills.

### E. Outbox Committed, `StartExecution` Hit Network Failure

RDS holds the order and outbox event. The relay calls `StartExecution` and hits a TCP timeout, unsure whether CloudFlow accepted it, and retries with a brand-new `ExecutionName`.

1. Why can a different `ExecutionName` spawn a duplicate Saga?
2. How should deterministic naming and `DescribeExecution` be used?
3. When the same name already **`SUCCEEDED`**, what does `StartExecution` return per 10/2026 docs?
4. Does execution name uniqueness alone guarantee business idempotency?
5. When an order has multiple event versions, what should the naming scheme look like?

**Guidance:** Retry with the exact deterministic `ExecutionName`, look up prior executions and the RDS operation ledger, and keep one outbox record per logical workflow action.

### F. EventBridge Triggers Twice for One Object

An OSS `ObjectCreated` event is redelivered after a target timeout. CloudFlow runs two executions creating duplicate thumbnails and metadata.

1. Does EventBridge promise business exactly-once?
2. Which payload fields identify object version?
3. Should deduplication happen at `StartExecution`, RDS/OSS writes, or both?
4. How can checksum + processing config version help?
5. After handling duplicates, which metrics verify correct state?

**Guidance:** Preserve object key/version/checksum and idempotent FC metadata commits; deduplicate at both trigger and sink layers rather than relying on one layer alone.

### G. Workflow Cancelled While Payment Still Processing

An operator calls `StopExecution` during a `WaitForSystemCallback` task. CloudFlow reports Stopped, yet the payment provider keeps executing.

1. Why does stopping orchestration not equal stopping an external job?
2. What should happen if the underlying payment finishes late?
3. Should a new flow immediately launch a refund without checking status?
4. Who should hold permissions and audit trails for manual cancel/compensate?
5. How do source-data and workflow-state RPO/RTO interact?

**Guidance:** `StopExecution` is best-effort for integrated tasks; inspect provider/idempotency status, feed into reconciliation/compensation, and open an incident. Never assume side effects auto-rollback.

### H. Daily Reconciliation Cron Fires Twice on the Same Business Day

EventBridge schedule runs at 02:00 GMT+7, and an operator manually triggers Run at 02:05 while the first run is unfinished.

1. What does CloudFlow do if the two execution names differ?
2. Where should the business-date lock live?
3. Should execution names be pinned deterministically by date/job version?
4. If input is a CloudEvents envelope, where does `UserData` sit?
5. If a run fails that day, how do you backfill safely?

**Guidance:** Enforce an RDS lock/unique `runId` per business date, deterministic execution names, input mapping from `data.UserData`, and versioned checkpoint outputs so concurrent runs never overwrite the same Gold partition.

### I. Estimating a 1-Million-Execution/Month Workflow

Each execution runs 1 Choice, 1 Parallel with 2 Tasks, 1 sequential FC Task, and 1 Succeed. A team wants to estimate transitions and fees without retry data.

1. First calculate happy-path transitions for executed states.
2. Why are untaken Choice branches excluded?
3. How can Map/Retry alter real counts?
4. Beyond CloudFlow charges, which other costs must be added?
5. Should unit cost track attempted executions or successful business outcomes?

**Guidance:** Happy path = **Choice(1) + Parallel(1) + 2 branch Tasks(2) + FC Task(1) + Succeed(1) = 6 transitions/execution**, assuming no other states. At 1 million runs, that is **6 million baseline transitions before retries/edits**, with TCO driven heavily by downstream services.

## 29. Common Pitfalls to Avoid

| Misconception | Accurate Reality |
| --- | --- |
| "CloudFlow is a message queue." | CloudFlow orchestrates Task state; MQs buffer/deliver messages with distinct semantics |
| "CloudFlow gives automatic distributed transactions across all APIs." | Requires Saga compensation, idempotency, and a canonical DB |
| "Standard mode always executes every state strictly once." | Docs specify **at-least-once**; Tasks can re-run |
| "Express works for multi-day approvals." | Express caps at 5 minutes and supports `RequestComplete` only |
| "Every Wait state can wait a whole year." | Wait has per-state caps of 1–300s (Standard) and 1–20s (Express) |
| "`type: flow` and `Type: StateMachine` can be mixed." | Legacy FDL and new Spec differ in structure, variables, and mappings |
| "Choice does not need `Default`." | New FDL requires `Default` when no Branch matches |
| "Parallel guarantees branches finish in declared order." | Branches execute concurrently and finish independently |
| "Map `MaxConcurrency` scales FC/RDS automatically." | It only scales fan-out; downstream quotas and backpressure are still needed |
| "Map `SUCCEEDED` means 100% of items passed." | If tolerated failures are enabled, you must reconcile failed items |
| "`RequestComplete` + Async FC means the job finished." | It may only confirm API acceptance, not business completion |
| "Every CloudFlow API supports callbacks." | `WaitForSystemCallback` depends on each service integration |
| "`StopExecution` cancels all external side effects." | Cancellation is best-effort; external jobs may keep running |
| "Catch auto-rolls back RDS or refunds money." | Catch merely branches the workflow; compensation is app logic |
| "Retries don't affect correctness." | Retrying non-idempotent payments can double-charge |
| "`FnF.ALL` should retry every Task endlessly." | Classify transient, business, and ambiguous errors separately |
| "`EventBridge:PutEvents` success = ERP webhook succeeded." | Means only EventBridge accepted the event; downstream runs separately |
| "Unique `ExecutionName` replaces an idempotent DB." | Only prevents duplicate executions; does not protect Task side effects |
| "Flow creation success implies FC can access RDS." | CloudFlow execution role differs from FC runtime role and DB creds |
| "CloudFlow reaches private RDS IPs from any Task." | Network paths depend on integration; use FC inside VPC when needed |
| "CloudFlow schedules automatically follow local Vietnam time." | Configure and verify `TimeZone`/EventBridge schedules explicitly |
| "Workflow history is the accounting ledger." | Canonical RDS/ledgers and audit tables remain the transaction truth |
| "Zero running executions means zero cost." | CloudFlow bills transitions, while FC/OSS/SLS/EventBridge carry independent fees |
| "Minimizing step count is always optimal." | Optimize for business correctness, latency, recoverability, and total cost |

## 30. Production Readiness Checklist for CloudFlow

**Flow Design**

- [ ] Define use case, business invariants, latency SLOs, RTO/RPO, and workflow owner.
- [ ] Select **Standard/Express** by duration, callbacks, throughput, and history—not by label.
- [ ] Use FDL **`StateMachine SpecVersion v1`** without mixing lowercase legacy FDL.
- [ ] Validate `StartAt`/`Next`/`End`, include Choice `Default`, and give all branches clean exits.
- [ ] Version-control workflow definitions, FC aliases, resource ARNs, and change tickets.
- [ ] Verify input/output schemas, JSONPath/constructors, and context boundaries.
- [ ] Pass large payloads via OSS URI + version/checksum; exclude secrets/PII from execution history.
- [ ] Ensure Parallel branches are truly independent or paired with partial-effect compensation.
- [ ] Configure Map `MaxConcurrency`, tolerated failures, and failed-item reconciliation.
- [ ] Pick **`RequestComplete`/`SystemCallback`/`CustomCallback`** matching external Task semantics.

**Business Guarantees**

- [ ] Maintain a canonical RDS/DB with an operation ledger, unique `requestId`, and aggregate version guards.
- [ ] Implement a transactional outbox (or equivalent) whenever DB writes trigger workflow starts.
- [ ] Use deterministic `ExecutionName` per logical workflow action across `StartExecution` retries.
- [ ] Supply stable **idempotency keys** across all retries on FC/HTTP Tasks.
- [ ] Scope Retries to suitable error classes while balancing timeouts, backoff, and downstream limits.
- [ ] Reconcile ambiguous payment/shipment timeouts before repeating mutations.
- [ ] Define compensation rules, states, and owners for every forward step.
- [ ] Keep compensation idempotent with a **`MANUAL_REVIEW`** escalation path on failure.
- [ ] Handle duplicate EventBridge/OSS/MQ deliveries without reapplying business effects.
- [ ] Prevent `StopExecution` or late callbacks from bypassing business state transitions.

**Security and Integrations**

- [ ] Grant CloudFlow operators only needed create/execute/describe/stop permissions.
- [ ] Scope CloudFlow execution roles to exact FC functions/APIs/buses with valid trust principals.
- [ ] Scope FC runtime roles to specific RDS/OSS/Secrets Manager actions without `AdministratorAccess`.
- [ ] Verify VPC routing, TLS validation, HTTP allowlists, and callback token security.
- [ ] Keep AccessKeys, passwords, payment tokens, and task tokens out of YAML definitions, inputs, outputs, and logs.
- [ ] Protect EventBridge schedules and HTTP triggers with auth, IP restrictions, and quota awareness.
- [ ] Review cross-region data residency, egress, permissions, and compliance.
- [ ] Retain audited role/flow/schedule change logs with clear ownership.

**Operations and Cost**

- [ ] Alert on failed/timed-out executions, stuck callbacks, retry storms, and FC throttles.
- [ ] Track business metrics: pending outbox age, uncompensated reservations, ambiguous payments, late approvals.
- [ ] Use `GetExecutionHistory`, FC logs, and `traceId` to trace logical requests end-to-end.
- [ ] Maintain retry/replay/failback runbooks; never reset executions or outboxes blindly.
- [ ] Test duplicates, crashes, timeouts, partial successes, callback races, denied roles, and downstream 429s.
- [ ] Enforce concurrency budgets across Express/Standard/Map, FC, RDS, and partner APIs.
- [ ] Budget step transitions alongside FC/RDS/OSS/EventBridge/SLS/API Gateway/network charges.
- [ ] Run CI FDL checks, staging execution tests, and immutable/pinned releases.
- [ ] Establish DR/cross-region flow versioning, canonical DB recovery, and old-writer fencing drills.
- [ ] Attach tags, resource groups, owners, and budget alerts; clean up lab workflows/schedules cleanly.

## 31. Official Alibaba Cloud Documentation

References below were checked against documentation published up to **29/11/2026**. When implementing, read the **new FDL documentation**, and verify quotas, regions, SDKs, editions, and pricing in the Console; many CloudFlow doc URLs still retain the **`serverless-workflow`** slug from its former product name.

### Overview, Modes, and FDL

- [CloudFlow – What is CloudFlow](https://www.alibabacloud.com/help/en/serverless-workflow/latest/what-is-cloudflow) — orchestrator, steps, retries, checkpoints.
- [CloudFlow – Standard and Express modes](https://www.alibabacloud.com/help/en/serverless-workflow/latest/standard-workflow-and-express-workflow) — duration, concurrency, callbacks, at-least-once.
- [FDL StateMachine overview](https://www.alibabacloud.com/help/en/serverless-workflow/latest/process-definition-introduction) — `Type`/`SpecVersion`/`StartAt`/`States`, scopes, and state types.
- [Old/new CloudFlow compatibility](https://www.alibabacloud.com/help/en/serverless-workflow/latest/differences-and-compatibility-between-old-and-new-versions-of-serverless) — syntax mapping, conversion, and SDK compatibility.
- [Workflow Studio interface](https://www.alibabacloud.com/help/en/serverless-workflow/latest/interface-overview) — actions/flow nodes, visual canvas/YAML.
- [Create workflow from blank canvas](https://www.alibabacloud.com/help/en/serverless-workflow/latest/create-workflow) — creation, configuration, role, and run.

### State Types, Data Passing, and Errors

- [Choice state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/select-choice) — `Branches`/`Condition`/`Default`.
- [Parallel state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/parallel) — branches, output shape, branch limit.
- [Distributed Map mode](https://www.alibabacloud.com/help/en/serverless-workflow/latest/distributed-mode) — `Processor`/`ProcessorConfig`, `ItemsPath`, OSS `ItemReader`, `MaxConcurrency`.
- [Wait state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/wait-wait) — pause duration in Standard/Express.
- [Data passing](https://www.alibabacloud.com/help/en/serverless-workflow/latest/data-transfer) — `$Input`/`$Context`, constructors, and state propagation.
- [Inputs and outputs](https://www.alibabacloud.com/help/en/serverless-workflow/latest/inputs-and-outputs) — data mapping and legacy payload limits; note syntax version.
- [Task state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/task-task) — FC, cloud OpenAPI, HTTP, parameters, `TaskMode`, timeout.
- [Error handling – Retry/Catch](https://www.alibabacloud.com/help/en/serverless-workflow/latest/error-handling) — FnF/FC errors, `BackoffRate`, Catch `OutputConstructor`.
- [Service integration modes](https://www.alibabacloud.com/help/en/serverless-workflow/latest/service-integration-pattern) — `RequestComplete`, system/custom callbacks, and cancellation limits.
- [Integrate CloudFlow with FC](https://help.aliyun.com/en/document_detail/2400200.html) — `FC:InvokeFunction`, function ARN, and invocation modes.
- [Integrate CloudFlow with EventBridge](https://www.alibabacloud.com/help/en/serverless-workflow/latest/integrated-event-bus-eventbridge) — `EventBridge:PutEvents` and downstream acknowledgment boundary.

### Execution API, Scheduling, and Security

- [Execute and inspect workflows](https://www.alibabacloud.com/help/en/serverless-workflow/latest/execution-process) — Console, `StartExecution`/`StartSyncExecution`/`DescribeExecution`.
- [StartExecution API reference](https://www.alibabacloud.com/help/en/serverless-workflow/latest/api-fnf-2019-03-15-startexecution) — Standard-only semantics and duplicate `ExecutionName` behavior.
- [Make CloudFlow API requests](https://www.alibabacloud.com/help/en/serverless-workflow/latest/call-method) — HTTPS RPC, endpoints, and signatures.
- [Execution role](https://www.alibabacloud.com/help/en/serverless-workflow/latest/create-exxcution-fole) — RAM role trust and least-privilege policies.
- [Workflow scheduling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/introduction-to-workflow-scheduling) — event-driven and scheduled triggers.
- [Time-based scheduling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/timing-scheduling) — EventBridge cron/timezone/`UserData`.
- [EventBridge event scheduling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/eventbridge-event-scheduling) — OSS/MQ/SLS/HTTP events and rule quotas.
- [Schedule workflows using Terraform](https://www.alibabacloud.com/help/en/serverless-workflow/latest/use-terraform-to-operate-cloudflow-scheduled-scheduling) — EventBridge resources/IaC.
- [CloudFlow billing overview](https://www.alibabacloud.com/help/en/serverless-workflow/latest/billing-billing) — step transitions and 2026 reference pricing.
