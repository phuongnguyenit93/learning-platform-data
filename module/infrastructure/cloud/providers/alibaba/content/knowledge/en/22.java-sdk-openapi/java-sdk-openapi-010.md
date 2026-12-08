# Asynchronous APIs, Polling, and Checking Resource Status with Alibaba Cloud Java SDK/OpenAPI

> **Chapter:** SDK and OpenAPI for Java
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Context:** Building and operating applications on Alibaba Cloud—from accounts/RAM, VPC, ECS, OSS, and databases to ACK, containers, serverless, and event integration—while practicing security, scalability, monitoring, and cost control.

An online learning platform uses Spring Boot on ACK to orchestrate ECS workers that generate reports or transcode videos stored in OSS. The application calls ECS OpenAPI `RunInstances`, receives an `InstanceId`, yet an immediate follow-up query may find no instance or see `Pending`. Even after the VM reports `Running`, cloud-init may still be installing the Java worker. Treating an HTTP 200 or a completed `CompletableFuture` as "the resource is ready" leads to broken workflows or extra costs from duplicate creation retries.

This lesson builds a sound workflow: **submit → persist correlation IDs → observe resource/task status → deadline/backoff → success/failure/reconcile → next workflow step**, using Alibaba Cloud Java SDK V2, ECS, Function Compute, CloudMonitor/EventBridge, RDS, and Spring Boot. Requests that create resources **may incur charges**; lab exercises use dry-run, read-only calls, or mocks unless specifically authorized.

**Documentation baseline: 29/11/2026.** IP addresses, Regions, deadlines, thresholds, and IDs in examples are hypothetical. APIs, status names, SDK packages, and error codes must be verified against the exact service version.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Java Async SDK I/O**, **asynchronous Alibaba Cloud control-plane OpenAPIs**, and **Function Compute async invocations**.
2. Explain the roles of `HTTP 200/202`, `RequestId`, `TaskId`, `InvocationId`, `ResourceId`, and `ClientToken`.
3. Explain why ECS `RunInstances` returns IDs before instances become `Running` and the impact of **eventual consistency**.
4. Use SDK for Java V2 and Java Async SDK V2 with the right SDK family, builders, credentials, and endpoints.
5. Call `DescribeInstanceStatus`, `DescribeInstances`, or the proper resource status API to verify state.
6. Implement a waiter with deadlines, exponential backoff, jitter, cancellation, and terminal predicates.
7. Distinguish **submission** retries from **status read** retries and enforce idempotency with `ClientToken`.
8. Handle temporary 404s, `AccessDenied`, `IncorrectInstanceStatus`, throttling, unexpected deletion, and exhausted quotas.
9. Avoid blocking HTTP request threads for multi-minute cloud jobs; design a Spring Boot operation API returning `202`.
10. Persist operation state in RDS to recover across JVM/ACK restarts.
11. Choose among polling, CloudMonitor/EventBridge status events, or hybrid event + reconciliation architectures.
12. Separate technical call success from **business readiness** (e.g., ECS `Running` differs from application health `UP`).
13. Bound pollers, QPS, retries, and budgets while preventing thundering herds.
14. Protect RAM credentials, STS refreshes, tenant isolation, network endpoints, and secrets.
15. Apply similar patterns to ECS images/snapshots, Function Compute stateful invocations, and RDS/ACK tasks.
16. Practice scenarios for success, eventual-not-found, terminal failures, timeouts, duplicate submits, and cost safety.

## 2. Three Asynchronous Concepts That Must Not Be Confused

| Category | Mechanism | When does it complete? | What it does NOT mean |
|---|---|---|---|
| **Java async I/O** | `AsyncClient.describeInstances(req)` returning `CompletableFuture<Response>` | OpenAPI call receives response or exception | That the resource finished its state transition |
| **Cloud resource async** | ECS `RunInstances`, `CreateImage`, etc. | Resource reaches target cloud state | That software inside is deployed and ready |
| **Service async execution** | Function Compute async invocation returns accepted | Invocation execution finishes or fails | That HTTP 202 guarantees business success |
| **Business workflow async** | App API returns operation ID then runs long tasks | All business conditions pass | That state can stay only inside JVM RAM |

```mermaid
sequenceDiagram
    participant U as User/API caller
    participant J as Spring Boot / Java AsyncClient
    participant E as ECS Control Plane
    participant P as ECS Instance
    U->>J: Submit job
    J->>E: RunInstances(ClientToken)
    E-->>J: HTTP success, InstanceId
    Note over J: CompletableFuture complete (network call)
    J-->>U: 202 + application operationId
    loop Poll with deadline/backoff or event
      J->>E: DescribeInstanceStatus(instanceId)
      E-->>J: Not visible / Pending / Starting
    end
    E-->>J: Running
    J->>P: App health / Cloud Assistant check
    P-->>J: Worker ready
    J-->>U: GET operation = SUCCEEDED
```

This is an **illustrative timeline**, not a timing guarantee. Newly returned IDs may not yet be visible on read replicas; even after `Running`, workers may still be installing dependencies or registering services.

### 2.1. Future, `requestId`, `resourceId`, and `invocationId`

- `CompletableFuture`: an in-memory Java process object. Restarting the JVM destroys the future **without canceling the cloud job**.
- `RequestId`: correlation ID for supporting/tracing one OpenAPI call; **there is no universal API** `GetStatusByRequestId`.
- `ResourceId` (`InstanceId`, `ImageId`, `SnapshotId`): queried via `Describe…` per product and Region.
- `ClientToken`: application-supplied token used to safely retry **the exact same logical mutating request**, not a login secret.
- `InvocationId`: identifier of a Function Compute stateful async invocation when enabled.
- `operationId`: application-generated ID returned to clients for workflow tracking—**distinct** from cloud IDs.
- `traceId`: traces requests across gateway/app/SDK/events; does not replace business IDs.

### 2.2. Never Block Request Threads Waiting on Cloud Workflows

Wrong: a controller executes `runInstances(req).join()` and spins in `while(!Running) Thread.sleep(1000)` on an HTTP thread. A 10-minute workflow pins connections and threads for 10 minutes, causing caller timeouts, duplicate retries, and high resource usage. Right: persist the operation, return `202 + Location`, and let dedicated schedulers/workers track status.

## 3. Application State Machine vs. Resource Lifecycle

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> SUBMITTING
    SUBMITTING --> ACCEPTED: ID returned
    SUBMITTING --> UNKNOWN: response timeout
    SUBMITTING --> FAILED: permanent auth/validation failure
    UNKNOWN --> ACCEPTED: reconcile same token/IDs
    UNKNOWN --> FAILED: confirmed terminal/no effect
    ACCEPTED --> WAITING
    WAITING --> WAITING: transitional or not-yet-visible
    WAITING --> SUCCEEDED: desired status + business readiness
    WAITING --> FAILED: terminal failure event
    WAITING --> TIMED_OUT: deadline reached
    TIMED_OUT --> WAITING: reconciler resumes (policy)
    SUCCEEDED --> [*]
    FAILED --> [*]
```

Labels `NEW/SUBMITTING/WAITING/TIMED_OUT` represent **learning-platform application states**, not native ECS statuses. `TIMED_OUT` means "no conclusion within the allotted window"; provisioning may still finish in the background. Never retry with a fresh `ClientToken` or delete resources before reconciling.

### 3.1. ECS Resource Statuses When Targeting `Running`

| ECS status / observation | Interpretation | Action |
|---|---|---|
| `Pending` | Initial provisioning in progress | Wait and poll again |
| `Starting` | Booting up | Wait and poll again |
| `Running` | Control plane reports VM running | Verify worker, cloud-init, and app health |
| `Stopping` / `Stopped` | Stop/terminate occurred or operator race | Do not assume it is progressing toward `Running`; investigate |
| Empty query right after submit | Eventual consistency, wrong Region, or permissions | Short bounded retries within grace window; verify IDs |
| Resource seen then disappeared | Possible release or system failure | Inspect history/events and follow policy |
| `OperationLocks` | Instance carries restrictions | Check lock reason before running dependent operations |

**Important:** `RunInstances` auto-starts instances; `CreateInstance` normally leaves the VM in `Pending`/`Stopped` and requires `StartInstance` depending on workflow. Never apply a blanket rule that "every create waits for `Running`" across all OpenAPIs.

### 3.2. Readiness at the Business Layer

- ECS: `Running` + OS/cloud-init complete + worker `/health/readiness` passes.
- Image: `CreateImage` returns `ImageId`, then poll `DescribeImages` until `Available`.
- Snapshot: wait for completion via snapshot APIs, verifying consistency/backup policy.
- RDS: "instance running" does not prove schemas, users, or network endpoints are provisioned.
- ACK: cluster provisioning completion does not prove workloads, ingress, CRDs, or apps are ready.
- FC: HTTP 202 confirms acceptance only; query stateful invocation status/outputs when enabled.

## 4. Eventual Consistency in ECS OpenAPI

Per ECS documentation updated **09/10/2026**, OpenAPI resource mutations flow through distributed systems and **read-after-write does not guarantee strong consistency**.

### 4.1. Inconsistency Windows

1. **Create → read:** `RunInstances` returns an ID, yet `DescribeInstances`/`DescribeInstanceStatus` may momentarily return empty or `InvalidInstance.NotFound`. Dependent calls like `AttachDisk` or `RunCommand` may also fail temporarily.
2. **Delete → read:** Right after `DeleteInstances`, queries may continue returning the instance briefly; do not conclude deletion failed from an immediate read.
3. **Modify → read:** After `DetachDisk`, reads may still show the disk attached briefly.
4. **List totals/paging:** Total counts may fluctuate inconsistently during concurrent mutations.

Source: [ECS OpenAPI eventual consistency](https://www.alibabacloud.com/help/en/ecs/developer-reference/final-consistency-of-alibaba-cloud-ecs-openapi-resources).

### 4.2. Rules for Handling `NotFound`

- Classify as `NOT_VISIBLE_YET` only when you hold persisted evidence of **accepted submission with that resource ID**, matching account/Region, inside the grace window.
- A `404` the next day cannot be retried indefinitely as "eventual consistency."
- `AccessDenied`, wrong resource owner, or wrong Region are not eventual consistency—fix IAM or configuration.
- If a resource appeared once and later vanished, query release/system events instead of looping in `NOT_VISIBLE_YET`.
- If `SystemFailure.Delete` appears after `RunInstances` due to capacity exhaustion, treat provisioning as failed per event records.
- Once the deadline expires, move to `TIMED_OUT`/`UNKNOWN` and trigger reconciliation rather than resetting the ID.
- Paginate completely before concluding a resource is absent based solely on page 1.

### 4.3. No Universal Consistency TTL

Documentation suggests exponential backoff polling up to **e.g. 5 minutes** for certain scenarios—this is illustrative guidance, not an SLA guaranteeing every VM or image completes in 5 minutes. Base deadlines on product behavior, workflows, and SLOs, measuring completion histograms in practice.

## 5. Polling, Events, and Reconciliation

```mermaid
flowchart TB
    SUB["Submit mutating OpenAPI"] --> DB[("Durable operation state: RDS")]
    DB --> P["Poll resource status with backoff"]
    DB --> EV["CloudMonitor / EventBridge events"]
    DB --> RE["Periodic reconciliation scan"]
    P --> DEC["Conditional state transition"]
    EV --> DEC
    RE --> DEC
    DEC --> NEXT["Next step: configure app / notify"]
```

| Strategy | Pros | Cons |
|---|---|---|
| Polling | Simple; pulls current status directly | Consumes API QPS/cost; delay bounded by poll interval |
| Event-driven | Eliminates redundant reads; fast reaction | Events can repeat or arrive late; separate retry/DLQ policies |
| Hybrid | Events trigger `Describe`, polling acts as safety net | Two pipelines requiring deduplication |
| Reconciliation | Recovers missed events and stuck jobs | Costs list queries; higher detection latency |
| Managed workflow | Built-in step orchestration, timeouts, branching | Product lock-in, added complexity/cost |

ECS recommends **event-driven** patterns where appropriate status events exist; CloudMonitor/EventBridge emits `Instance:StateChange`. Never rely solely on an event payload if state might have transitioned again—run `Describe` before critical downstream actions.

Sources: [ECS status event subscription](https://www.alibabacloud.com/help/en/ecs/user-guide/configure-event-notifications), [ECS system events](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-of-ecs-system-events).

## 6. What Should an Operation Record Store?

```json
{
  "operationId": "op-demo-201",
  "tenantId": "tenant-lab",
  "product": "ECS",
  "regionId": "cn-hangzhou",
  "action": "RunInstances",
  "clientToken": "op-demo-201",
  "requestId": "REQ-LAB-01",
  "resourceIds": ["i-demo-001"],
  "desiredState": "Running",
  "state": "WAITING",
  "lastObservedStatus": "Starting",
  "attempts": 3,
  "nextCheckAt": "2026-11-29T07:11:00Z",
  "deadlineAt": "2026-11-29T07:15:00Z",
  "lastErrorCode": null
}
```

This is **illustrative application JSON**, not native ECS output. Scope `operationId` by tenant/owner so users cannot guess another tenant's ID to read state. Never store AccessKeys, SecretKeys, passwords, or session tokens in ledger rows.

## 7. Java SDK V2 Sync vs. Java Async SDK V2

| Feature | Java SDK V2 sync (Tea) | Java Async SDK V2 |
|---|---|---|
| API call | Blocks until response arrives | Returns `CompletableFuture<Response>` |
| Typical package | `com.aliyun.ecs20140526`, `TeaException` | `com.aliyun.sdk.service.ecs20140526.AsyncClient` |
| Client config | `com.aliyun.teaopenapi.models.Config` | `ClientOverrideConfiguration` |
| Timeout | Tea sync `RuntimeOptions` | `RequestConfiguration`/`ClientOverrideConfiguration`/HttpClient |
| Retry | Sync SDK `RuntimeOptions`/Tea | Async SDK `RetryPolicy`/override |
| Credentials | V2 credential providers | `DefaultCredentialProvider`/RAM role/OIDC/STS |
| Resource ready? | Still needs `Describe`/events | Still needs `Describe`/events |
| Limitations | Follows product SDK | Async does not support OpenAPI file upload/file-URL parameters |

Docs dated 20/09/2026 confirm the Java Async SDK targets V2 SDKs exclusively, requires **JDK 8 minimum**, and omits support for OpenAPI operations requiring file uploads or file URLs—use the sync SDK for those cases.

Sources: [Java Async SDK V2 integrate](https://help.aliyun.com/en/sdk/developer-reference/v2-java-async-integrated-sdk), [SDK version support matrix](https://www.alibabacloud.com/help/en/sdk/product-overview/alibaba-cloud-sdk-version-matrix).

### 7.1. Use Matching Dependencies and Generated Clients

Alibaba Cloud SDK Center for ECS Java asynchronous generates `com.aliyun.sdk.service.ecs20140526.AsyncClient`. Generic async POP calls without product SDKs use `com.aliyun:aliyun-gateway-pop` and `CommonAsyncClient`. Generated sync Java V2 uses `tea-openapi`/`com.aliyun.ecs20140526.Client`. **Never mix** model types or exception classes across the two families.

### 7.2. `AsyncClient` Lives Across Requests

`AsyncClient` is thread-safe and manages a connection pool; create **a singleton per credential+endpoint pair** and close it on shutdown rather than creating and closing per poll. A one-shot CLI tool must wait for futures to complete before closing the client so in-flight requests are not aborted. Never call `.join()` on an event-loop thread, nor wait inside a Spring MVC controller thread for multi-minute cloud provisioning.

## 8. RAM, Endpoints, and Networking

- Apps on ECS should use **instance RAM roles**; apps on ACK can use **RRSA/OIDC roles**—avoid root AccessKeys.
- `DefaultCredentialProvider` checks system properties, env vars, OIDC roles, CLI profiles, ECS instance roles, etc., with caching; temporary tokens refresh automatically.
- Separate `ecs:RunInstances` (submit) from `ecs:DescribeInstanceStatus` (read) under least privilege; verify dependent actions in RAM authorization docs.
- For status queries, always target the **resource's Region** and valid endpoint (e.g., `ecs.cn-hangzhou.aliyuncs.com` for ECS `cn-hangzhou`).
- Prefer VPC endpoints when supported by the product/Region for VPC workloads, enforcing TLS verification and endpoint allowlists.
- Never accept arbitrary endpoint hosts, regions, or actions from end-user API requests (prevents SSRF, info disclosure, and cross-tenant access).
- Never log raw request bodies containing SSH keys, passwords, or STS credentials.

Sources: [Async SDK credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-manage-access-credentials), [Async SDK endpoint config](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-endpoint-configuration).

## 9. Maven Setup and `AsyncClient` Configuration

### 9.1. Approved Dependency Versions

```xml
<!-- Use SDK Center -> ECS -> Java (asynchronous)
     to fetch exact coordinates and version; do not run literal placeholders. -->
<dependencies>
  <dependency>
    <groupId>com.aliyun</groupId>
    <artifactId>alibabacloud-ecs20140526</artifactId>
    <version>REPLACE_WITH_APPROVED_ASYNC_VERSION</version>
  </dependency>
</dependencies>
```

Check artifact names and versions in **SDK Center at build time**; async generated artifacts differ from sync `com.aliyun:ecs20140526`. This snippet merely illustrates dependency layout and has not been compiled here. Run vulnerability scans and pin approved versions.

### 9.2. Creating a Client With `DefaultCredentialProvider`

```java
import com.aliyun.auth.credentials.provider.DefaultCredentialProvider;
import com.aliyun.sdk.service.ecs20140526.AsyncClient;
import darabonba.core.client.ClientOverrideConfiguration;

// Application singleton: close on lifecycle shutdown, not after every async call.
DefaultCredentialProvider provider = DefaultCredentialProvider.builder().build();

AsyncClient client = AsyncClient.builder()
    .credentialsProvider(provider)
    .overrideConfiguration(
        ClientOverrideConfiguration.create()
            .setEndpointOverride("ecs.cn-hangzhou.aliyuncs.com"))
    .build();
```

Async SDK docs use `.credentialsProvider(…)` and `.overrideConfiguration(…)`. If a generated SDK patch conflicts with another dependency version, align coordinates via SDK Center—**never hardcode AccessKeys** to bypass dependency issues.

### 9.3. SDK Timeouts Are HTTP Timeouts, Not Waiter Deadlines

Async SDK docs dated 17/06/2026 specify default connect timeout **10,000 ms** and response timeout **20,000 ms** (overridable in order: `RequestConfiguration` > `ClientOverrideConfiguration` > `HttpClient`). These bound **individual HTTP calls**, not "ECS must reach `Running` within 20 seconds."

Source: [Async SDK Timeout configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-async-sdk-timeout-configuration).

## 10. Java `AsyncClient`: Single ECS Status Read

```java
import com.aliyun.sdk.service.ecs20140526.AsyncClient;
import com.aliyun.sdk.service.ecs20140526.models.DescribeInstanceStatusRequest;
import com.aliyun.sdk.service.ecs20140526.models.DescribeInstanceStatusResponse;
import java.util.List;
import java.util.concurrent.CompletableFuture;

public final class EcsStatusProbe {
    private final AsyncClient client;

    public EcsStatusProbe(AsyncClient client) { this.client = client; }

    public CompletableFuture<DescribeInstanceStatusResponse>
    describe(String regionId, String instanceId) {
        DescribeInstanceStatusRequest req =
            DescribeInstanceStatusRequest.builder()
                .regionId(regionId)
                .instanceId(List.of(instanceId))
                .pageNumber(1)
                .pageSize(10)
                .build();

        // Future complete = Describe call complete; resource may still be Starting.
        return client.describeInstanceStatus(req);
    }
}
```

Generated Javadoc [DescribeInstanceStatusRequest.Builder](https://aliyunsdk-pages.alicdn.com/apidocs/Ecs/2014-05-26/java-async-tea/8.0.65/com/aliyun/sdk/service/ecs20140526/models/DescribeInstanceStatusRequest.Builder.html) confirms `instanceId(List<String>)` and `regionId(String)`. `getBody()` exposes nested fields matching the generated release. When parsing, **match the exact `InstanceId` in the list** rather than grabbing the first record.

This performs **one read**, not a waiter loop. A typical JSON payload includes `RequestId` and `InstanceStatuses.InstanceStatus`:

```json
{
  "RequestId": "REQ-LAB-02",
  "InstanceStatuses": {
    "InstanceStatus": [
      {"InstanceId": "i-demo-001", "Status": "Starting"}
    ]
  }
}
```

Map `Starting` to `WAITING` instead of throwing an error. Map an empty list inside the grace window to `NOT_VISIBLE_YET`; outside the grace window, investigate IAM, Region, or resource failure. When querying multiple IDs, match status per ID and handle pagination.

## 11. Submitting an ECS Creation Request and Interpreting the Response

### 11.1. `RunInstances` Is an Asynchronous Resource Creation

Per [ECS RunInstances — updated 22/10/2026](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runinstances), batch creation requests can **return `InstanceIds` before instances finish provisioning and booting**. Always call `DescribeInstanceStatus` and wait for `Running` before dependent actions.

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant API as ECS RunInstances
    participant EC as ECS Resource
    O->>O: Persist logical op + ClientToken
    O->>API: RunInstances (same token on retry)
    alt Response accepted
      API-->>O: Resource InstanceIds + RequestId
      O->>O: Persist IDs + WAITING
    else Network timeout / uncertain response
      O->>O: UNKNOWN; do not create new token
      O->>API: Retry same operation parameters & ClientToken
      API-->>O: Original IDs or error classification
    end
    loop Poll with bounded deadline
      O->>API: DescribeInstanceStatus(ids)
      API-->>O: Pending / Starting / Running / absent
    end
    EC-->>O: Running from ECS control plane
    O->>EC: Check application readiness if needed
    O->>O: Mark workflow SUCCEEDED once ready
```

### 11.2. Java Generated Request Skeleton — Creates **Billable** VMs

```java
import com.aliyun.sdk.service.ecs20140526.AsyncClient;
import com.aliyun.sdk.service.ecs20140526.models.RunInstancesRequest;
import com.aliyun.sdk.service.ecs20140526.models.RunInstancesResponse;
import java.util.concurrent.CompletableFuture;

// Invoke only with budget/resource approval and verified quotas.
public CompletableFuture<RunInstancesResponse> submitEcs(
        AsyncClient ecs, EcsProvisionPlan plan, String stableClientToken) {
    RunInstancesRequest req = RunInstancesRequest.builder()
        .regionId(plan.regionId())
        .imageId(plan.imageId())
        .instanceType(plan.instanceType())
        .securityGroupId(plan.securityGroupId())
        .vSwitchId(plan.vSwitchId())
        .amount(1)
        .clientToken(stableClientToken)
        .dryRun(false) // LIVE ACTION: may incur charges!
        .build();

    return ecs.runInstances(req);
}
```

**Skeleton illustrating generated SDK V2 async builders**: supply `EcsProvisionPlan`, imports, credentials, Region endpoint, VPC/security group prerequisites, charge/disk settings, and version-specific exception handling. Do not execute against real accounts without budget approval.

In **labs**, set `dryRun(true)`: ECS performs preflight validation **without launching VMs or returning `InstanceId`s to poll**. Many inventory, quota, and permission errors still surface during dry run, letting you test negative paths without allocating resources.

### 11.3. HTTP Success Alone Is Not Enough

After `RunInstances`:
- Save `RequestId` to trace the submit call.
- Save **all** returned `InstanceIds`; never assume batch calls always provision the full `Amount` when `MinAmount` allows partial allocation.
- Poll `DescribeInstanceStatus` for **every ID** or batch within the same Region.
- Inspect `SystemFailure.Delete`/`DescribeInstanceHistoryEvents` if an instance is reclaimed post-submit due to inventory shortages.
- Apply `owner=lab` and `operationId=...` tags where supported for reconciliation and cleanup.
- **Never auto-retry resource creation with a new token** simply because a request timed out.

### 11.4. `CreateInstance` vs. `RunInstances`

`CreateInstance` typically provisions a stopped instance requiring a subsequent `StartInstance` call depending on workflow. Your state machine must know the starting action to pick the target predicate:
- `CreateInstance`: poll until visible, issue `StartInstance` once preconditions pass, then wait for `Running`.
- `RunInstances`: combines create + start, wait for `Running`.
- `StopInstances`: wait for `Stopped` per API docs.
- `DeleteInstances`: wait until absent beyond grace/reconciliation windows—never use a `Running` predicate.

## 12. `ClientToken` and Unknown Outcomes: Preventing Duplicate Resources

### 12.1. Dual Uncertainty Scenario

```text
POST logical create /operations/{op} with token T
  |
  +-- ECS receives RunInstances(T) and provisions i-001
  |
  +-- HTTP response times out before Java receives InstanceId
  |
  +-- Java does not know if ECS received it
       -> retry with new token T': risks creating i-002 and extra billing
       -> retry with same token T: ECS idempotency returns same logical result
          (per API/retention/parameters) and recovers i-001
```

ECS `ClientToken` on supported mutating APIs accepts up to **64 case-sensitive ASCII characters**, and altering parameters while keeping the same token triggers `IdempotentParameterMismatch`. Replay with **identical token and parameters**.

Source: [ECS ensure idempotence — 10/04/2026](https://www.alibabacloud.com/help/en/ecs/developer-reference/how-to-ensure-idempotence).

### 12.2. One Operation ID → One Stable `ClientToken`

- Generate `operationId` (UUID or ULID) server-side before any cloud call.
- Derive/assign a stable `clientToken` from the operation ID and persist it **before sending**.
- Persist canonical request parameters/hash so retries stay true to original intent.
- If the user retries `POST` with the same idempotency key, return the **same operation ID** instead of creating a new row.
- If parameters change under an existing token, **never blindly retry** on `IdempotentParameterMismatch`—treat it as a business conflict.
- If creation fails for capacity shortage and you decide to try another `InstanceType` or Zone, create a **new logical attempt** with its own token and audit trail after confirming the prior attempt left no resources.
- Let the SDK generate fresh signature/nonce/timestamp headers on retries; never cache raw signed HTTP requests.

### 12.3. Request Fingerprint Example

```json
{
  "operationId": "op-demo-201",
  "clientToken": "op-demo-201",
  "requestFingerprint": "sha256:<redacted-hash>",
  "requestType": "RunInstances",
  "regionId": "cn-hangzhou",
  "desiredCount": 1,
  "lastSubmitOutcome": "UNKNOWN",
  "resourceIds": [],
  "submitRetries": 1
}
```

`requestFingerprint` is a **hash of canonical parameters** defined by the application—not an ECS field. Never persist plaintext request bodies containing bootstrap passwords or cloud-init secrets.

## 13. Polling State Machine: Stop Conditions, Deadlines, and Jitter

### 13.1. Why Polling Every 1 Second Forever Is Wrong

- Drives excessive QPS when thousands of instances stay pending.
- Trips OpenAPI rate quotas/`Throttling` → retries amplify congestion.
- Keeps scanning stuck resources for days after operations expired.
- Causes synchronized bursts whenever pods start or redeploy.
- Increases latency/cost while blurring genuinely stuck jobs vs. normal long runs.

### 13.2. Exponential Backoff + Full Jitter

Application-defined policy example (**not an Alibaba Cloud default waiter**):

```text
baseDelay = 2 seconds
capDelay  = 30 seconds
deadline  = 5 minutes
attempt   = 0..N
maxDelay  = min(capDelay, baseDelay * (2^attempt))
sleep     = uniformRandom(0, maxDelay)

Before each poll:
  if monotonicNow >= deadline: TIMED_OUT / reconciliation
  else fetch exact resource status with read-only API
```

Full jitter stops workers from firing synchronously every 2, 4, and 8 seconds. **Never call `Thread.sleep` inside SDK async callbacks or event loops**; schedule asynchronously via `ScheduledExecutorService`, Reactor, or durable job schedulers. Prevent integer overflow when computing powers and enforce a ceiling.

### 13.3. Monotonic Deadlines vs. Persisted Wall-Clock Deadlines

- Inside a single JVM process, use `System.nanoTime()` for monotonic elapsed checks (immune to NTP wall-clock jumps).
- In RDS, store `deadline_at` in UTC to survive crashes and restarts; compute remaining budget from trusted wall clock upon resuming.
- Enforce an **overall hard deadline** covering network calls, retries, poll delays, and app readiness checks.
- `CompletableFuture.orTimeout` bounds only the **in-JVM future/network stage**; it neither cancels cloud tasks nor reconciles state.
- If a user cancels an operation, never assume `future.cancel(true)` terminated an ECS VM or FC invocation.

### 13.4. Terminal Conditions

| Observation | Classification | Action |
|---|---|---|
| Target status + business readiness OK | `SUCCESS` | Persist state, advance workflow |
| Transitional status | `WAIT` | Schedule next poll |
| Temporary not found inside grace window | `WAIT` | Retry read with jitter |
| Terminal failure / system delete | `FAIL` | Persist cause, run optional compensation |
| Permission denied / invalid parameters | `FAIL` (config/security) | Stop retrying, alert |
| 429 / 5xx / transient network fault | `RETRY_READ` | Bounded backoff, alert if prolonged |
| Deadline reached | `TIMED_OUT` | Persist, stop active polling, reconcile |
| Resource vanished after once appearing | `SUSPECT_FAILURE` | Query events/history; never recreate automatically |
| Unrecognized status string from SDK | `UNKNOWN_STATE` | Audit; **never** default to success |

**Never treat "anything other than `Failed`" as `Success`.** Match explicit desired-state predicates and failure classifications; flag unknown states for inspection.

## 14. Java Polling Engine: `CompletableFuture` + `ScheduledExecutorService`

### 14.1. Framework-Agnostic Waiter Pattern

Decouple the `StatusReader` adapter (calling the ECS SDK) from `StatusWaiter` (timer and state transitions) to isolate generated response types. Java 17 sketch:

```java
import java.time.Duration;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.Supplier;

enum CloudCheckState { WAIT, SUCCEEDED, FAILED, NOT_VISIBLE_YET }

record Observation(CloudCheckState state, String detail) {}

// Adapter interface: converts generated ECS response -> Observation.
// Never call creation APIs here.
@FunctionalInterface
interface StatusReader {
    CompletionStage<Observation> read();
}

final class StatusWaiter {
    private final ScheduledExecutorService timer;
    private final StatusReader reader;

    StatusWaiter(ScheduledExecutorService timer, StatusReader reader) {
        this.timer = timer;
        this.reader = reader;
    }

    CompletionStage<Observation> await(Duration deadline) {
        CompletableFuture<Observation> result = new CompletableFuture<>();
        long until = System.nanoTime() + deadline.toNanos();
        step(result, until, 0);
        return result;
    }

    private void step(CompletableFuture<Observation> result,
                      long until, int attempt) {
        if (result.isDone()) return;
        long remaining = until - System.nanoTime();
        if (remaining <= 0) {
            result.completeExceptionally(new TimeoutException("waiter deadline"));
            return;
        }

        reader.read().whenComplete((obs, error) -> {
            if (result.isDone()) return;
            if (error != null) {
                // Adapter/classifier MUST distinguish transient vs. permanent errors.
                result.completeExceptionally(error);
                return;
            }
            if (obs.state() == CloudCheckState.SUCCEEDED ||
                obs.state() == CloudCheckState.FAILED) {
                result.complete(obs);
                return;
            }
            long capMillis = Math.min(30_000L, 2_000L << Math.min(attempt, 4));
            long jitterMillis = ThreadLocalRandom.current()
                .nextLong(1L, capMillis + 1L);
            long delayNanos = Math.min(
                TimeUnit.MILLISECONDS.toNanos(jitterMillis),
                Math.max(0L, until - System.nanoTime()));
            timer.schedule(() -> step(result, until, attempt + 1),
                delayNanos, TimeUnit.NANOSECONDS);
        });
    }
}
```

**Important scope limitations:** this snippet demonstrates only **non-blocking scheduling + terminal predicates** within a *single JVM process*. It omits cancellation wiring, SDK retry classification, per-read timeouts, RDS persistence, and thread-pool backpressure—all of which must be added before production.

### 14.2. Risk of Hanging Stages

If `reader.read()` stalls indefinitely due to a client bug, scheduling halts without finishing. Always configure **SDK connect/response timeouts** and per-read timeouts; use `CompletableFuture.orTimeout` when supported by the returned stage, keeping in mind local cancellation never aborts cloud work.

### 14.3. Production Enhancements

- Bound scheduler pools and use semaphores to limit in-flight reads.
- Retry transient read errors with backoff while failing fast on permanent errors.
- Persist `attempts`/`last_status`/`next_check_at` on each observation.
- Use optimistic locking/versioning when both event handlers and pollers update operations.
- Halt polling on user cancellation or workflow expiration; call a separate **cloud stop API** if supported.
- Never park `CompletableFuture` instances in RAM for hundreds of thousands of multi-day jobs—use durable queues and DB-backed schedulers.
- Export metrics for outcomes, read latency, throttling, and oldest pending age.

## 15. SDK Retries Differ From Polling Retries

### 15.1. Async SDK Retry Policy (2026)

Docs [Async Java SDK retry policy — 04/06/2026](https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy) specify default retries up to **3 times**, exponential **full jitter** (base 100 ms, cap 20,000 ms), matching HTTP **408, 429, 500, 502, 503, 504** or specific `AliyunException`/`IOException` types.

**Key difference:** Java **sync SDK** documentation lists different defaults (including retry off by default). Never assume sync and async settings are interchangeable just because both carry the V2 label.

Illustrative configuration:

```java
AsyncClient ecs = AsyncClient.builder()
    .credentialsProvider(provider)
    .overrideConfiguration(
        ClientOverrideConfiguration.create()
            .setEndpointOverride("ecs.cn-hangzhou.aliyuncs.com")
            .setRetryPolicy(
                darabonba.core.policy.retry.RetryPolicy.builder()
                    .backoffStrategy(
                        darabonba.core.policy.retry.backoff.BackoffStrategy
                            .defaultStrategy())
                    .retryCondition(
                        darabonba.core.policy.retry.conditions.RetryCondition
                            .defaultRetryCondition())
                    .numRetries(2)
                    .build()))
    .build();
```

`numRetries(2)` is an **illustrative application choice**, not the current SDK default. Check your generated SDK version and whether retries replay mutations; **require `ClientToken`/idempotency** whenever mutating outcomes can become ambiguous. For read-only `Describe` calls, transient retries are safer yet still require deadlines.

### 15.2. Multiplicative Stacking Across Layers Is Dangerous

Suppose:
- The SDK retries up to 3 times.
- The orchestrator retries submission 2 times.
- The external caller retries `POST` 3 times on HTTP timeouts.

Without idempotency, one logical request turns into many cloud dispatches, spawning duplicate resources and spend. Even with `ClientToken`, high attempt counts inflate throttling, costs, and tail latency. Enforce **one total retry budget** instead of independent retry loops at every tier.

### 15.3. Error Classification

| Code / error type | Example | Remediation |
| --- | --- | --- |
| Transport timeout, unknown submit | Request may have reached cloud | Retry with identical `ClientToken`, reconcile |
| Transient 408 / 429 / 5xx | Throttling, overloaded server | Backoff + jitter, cap concurrency |
| `InvalidInstance.NotFound` right after accepted create | Eventual read lag | Retry **read** within grace window |
| `InvalidInstance.NotFound` later | Wrong Region, released resource, wrong credentials | Investigate; never loop endlessly |
| `IncorrectInstanceStatus` on dependent call | Precondition unmet | Wait for target state, retry only once eligible |
| `IdempotentParameterMismatch` | Token reused with different params | Halt/reconcile, fix logical request |
| Invalid image / instance type / quota | Invalid request/config | Fail fast or request approval/plan change |
| `AccessDenied` / security lock | IAM/policy/resource lock | Fail and alert—never escalate to root |
| `SystemFailure.Delete` | ECS creation failed post-accept | Mark `FAILED`, roll back/alert |
| 200 with temporarily empty list | Read replica lag | Wait bounded time for the exact ID |

Never retry all `4xx` blindly; while a few status codes can be transient, classify by **exact code semantics** rather than blanket rules.

## 16. Single-Resource Reads vs. Batch Queries and Pagination

### 16.1. Batch `DescribeInstanceStatus`

`DescribeInstanceStatus` accepts a list of Instance IDs (per async Javadoc 8.0.65, up to **100 IDs** per request) alongside `pageNumber`/`pageSize` pagination (max page size **50**); verify pagination when requesting large batches.

```java
DescribeInstanceStatusRequest req =
    DescribeInstanceStatusRequest.builder()
        .regionId("cn-hangzhou")
        .instanceId(List.of("i-demo-001", "i-demo-002"))
        .pageNumber(1)
        .pageSize(50)
        .build();
CompletableFuture<DescribeInstanceStatusResponse> stage =
    client.describeInstanceStatus(req);
```

**When processing batches:** map statuses by `InstanceId`; a missing ID could stem from read lag, region mismatch, or page truncation—never assume missing implies `Running`. With 100 IDs and `pageSize=50`, loop through pages until reaching the end per the API contract.

### 16.2. `DescribeInstances` for Larger Lists

`DescribeInstances` paginates via `MaxResults`/`NextToken`; pass each returned token until empty rather than assuming one page holds all resources. Resource totals may drift during concurrent creates/deletes; a single full scan **does not form a strongly consistent snapshot** under churn.

Source: [ECS DescribeInstances](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describeinstances).

### 16.3. Batch Polling by Region and Deadline

Instead of 10,000 jobs individually invoking `DescribeInstances`:
1. Group pending operations by Region, account, and resource type.
2. Fetch only jobs where `next_check_at <= now`.
3. Batch IDs up to API/SDK limits and paginate properly.
4. Apply per-Region rate limiters and in-flight semaphores.
5. Recompute individual `next_check_at` timestamps from attempts, deadline, and jitter.
6. Remove terminal operations from active polling; let a periodic reconciler handle unknowns/timeouts.
7. Measure QPS, p95 batch latency, and error/throttling rates.
8. When items target different desired states, evaluate predicates independently.

### 16.4. Polling Every 30 Seconds vs. 1 Second

With 10,000 in-flight jobs:

```text
Every 1s:  10,000 / 1s  ~= 10,000 status checks/s
Every 30s: 10,000 / 30s ~=    333 status checks/s

Batched 50 IDs/request (theoretical):
10,000 / 50 / 30s ~= 6.67 API requests/s
```

These are **theoretical estimates** excluding retries, pagination, jitter, API quotas, and overhead. Never pick `30s` without checking detection latency SLOs and cost. Event-driven updates plus periodic reconciliation dramatically cut polling QPS when completion events arrive reliably.

## 17. EventBridge/CloudMonitor for ECS State Changes

### 17.1. Practical Event Subscriptions

Alibaba Cloud ECS emits `Instance:StateChange` through CloudMonitor, deliverable to Simple Message Queue (SMQ, formerly MNS), Function Compute, webhooks, or EventBridge depending on service and Region. Docs dated 15/05/2026 note that state-change events can fire even when absent from the console's system maintenance events tab.

Sources: [Subscribe to ECS events](https://www.alibabacloud.com/help/en/ecs/user-guide/configure-event-notifications), [CloudMonitor system events](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-of-ecs-system-events), [Event notification overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-35).

```mermaid
flowchart LR
    ECS["ECS state change"] --> CM["CloudMonitor / EventBridge"]
    CM --> RULE["Filter event type + Region/resource"]
    RULE --> Q[("SMQ queue")]
    Q --> W["Spring Boot event consumer"]
    W --> RE[("RDS operation state")]
    W --> D["DescribeInstanceStatus verify current state"]
    D --> RE
    RE --> NEXT["Continue orchestration"]
```

### 17.2. Event Payloads Are Signals, Not Authoritative State Commands

Sample `Instance:StateChange` event:

```json
{
  "product": "ECS",
  "name": "Instance:StateChange",
  "regionId": "cn-hangzhou",
  "resourceId": "acs:ecs:cn-hangzhou:1234567890:instance/i-demo-001",
  "content": {
    "resourceId": "i-demo-001",
    "state": "Running"
  }
}
```

Exact schema depends on product, subscription, and transform rules. **Validate event source, type, Region, account/owner, `resourceId`, and signature/trusted delivery**—never blindly let unauthenticated public webhooks transition jobs to `SUCCEEDED`.

### 17.3. Guarding Against Duplicate, Delayed, and Out-of-Order Events

A delayed `Running` event arriving after an instance already transitioned to `Stopped` must never flip the operation to success. Better:
1. Resolve `operationId` using `resourceId` + Region + account.
2. Deduplicate by `eventId` (if present) or enforce idempotent state transitions.
3. Call `DescribeInstanceStatus` to confirm **current** state before advancing workflows.
4. Run conditional DB updates only from eligible non-terminal states.
5. If both event consumer and poller report success simultaneously, one transaction wins and the other becomes a no-op.
6. Run periodic reconciliation for jobs whose events hit DLQs or dropped subscriptions.

### 17.4. DLQs and Event Subscriber Retries

SMQ subscriptions and EventBridge targets follow component-specific retry/DLQ rules. Never treat a cloud event bus as an infinite durable audit log. For critical workloads, store durable operation ledgers and system traces, alert on DLQ age, and verify idempotency before re-driving dead letters.

## 18. Function Compute Async Invocations: A Different Async Boundary

### 18.1. Async Invokes Return Accepted, Not Execution Output

Function Compute quick-start docs state that asynchronous invocations (async invocation type) return **HTTP 202** with a request ID once queued, while execution runs asynchronously afterward. Business APIs needing outputs require an explicit status/output tracking flow.

Source: [FC Java quick start](https://www.alibabacloud.com/help/en/functioncompute/quick-start-java).

### 18.2. Stateful Asynchronous Invocations

Per FC docs updated **01/04/2026**, stateful async invocations support a **unique invocation ID**, enabling/disabling, submitting, querying/listing, and stopping invocations:

1. Enable `statefulInvocation` in the function's async configuration per product/version.
2. Submit the async invoke with a unique invocation ID (per SDK/API contract).
3. Persist `invocationId`, function identifier, Region, deadline, and tenant.
4. Query stateful invocation status by ID until terminal success or failure.
5. To cancel, call the **FC stop invocation API** where authorized and applicable—never rely solely on canceling a Java `CompletableFuture`.
6. Reconcile output OSS artifacts or business transactions upon completion.

Source: [Manage stateful async invocations](https://www.alibabacloud.com/help/en/functioncompute/manage-stateful-asynchronous-invocations-1).

### 18.3. Illustrative Snippet From FC Java Docs

```java
// Sketch from the corresponding FC Java SDK line; distinct from ECS AsyncClient V2.
String invocationId = "fc-invocation-unique-id";
InvokeFunctionRequest req =
    new InvokeFunctionRequest(serviceName, functionName);
req.setHeader("x-fc-invocation-type", Const.INVOCATION_TYPE_ASYNC);
req.setStatefulAsyncInvocationId(invocationId);
InvokeFunctionResponse response = fcClient.invokeFunction(req);

// This confirms invocation acceptance, NOT function execution SUCCEEDED.
// Query status using FC's stateful invocation API with this ID.
```

**Never copy `FunctionComputeClient` classes from a specific FC SDK product/version into `com.aliyun.sdk.service.ecs20140526.AsyncClient` code.** They belong to different SDK families. Verify **FC 2.x/3.x API semantics, functions/versions/aliases, invocation IDs/async configs, retries, and quotas** for production use.

## 19. Hybrid Polling + Events: Races and Sources of Truth

### 19.1. Common Race Condition

```text
Poller sees Starting at t1
ECS transitions to Running at t2
Event consumer writes SUCCEEDED at t3
Poller writes WAITING based on stale t1 observation at t4
=> state regression if UPDATE lacks version/state guards
```

Prevent this with conditional transitions:

```sql
-- Example SQL; wrap in transactions/locking appropriate to your DB schema.
UPDATE cloud_operation
SET state = 'SUCCEEDED',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE operation_id = ?
  AND state IN ('ACCEPTED','WAITING','UNKNOWN','TIMED_OUT')
  AND version = ?;
```

If `rows affected == 0`, re-read current state rather than overwriting terminal `SUCCEEDED` or `FAILED`. Similarly, pollers must never issue unconditional `UPDATE state='WAITING'` statements.

### 19.2. Source of Truth by Layer

- Cloud resource state: authoritative source is the **product `Describe` API / system events**; events act as hints that can lag.
- Business operation status: authoritative source is the **RDS ledger / orchestrator state**, updated from verified evidence.
- Application readiness: health endpoints, Cloud Assistant, or synthetic probes with independent retries and deadlines.
- Billing/cost: live cloud resources and billing systems—**never** trust a ledger row marked `TIMED_OUT` as proof zero costs exist.
- User-facing APIs: return **observed** state plus `data_as_of` without hiding pending phases.

## 20. Spring Boot API Returning `202` and a Polling URI

### 20.1. API Contract

`POST /v1/cloud-operations` accepts a request only after persisting it durably:

```http
HTTP/1.1 202 Accepted
Location: /v1/cloud-operations/op-demo-201
Retry-After: 5
Content-Type: application/json

{"operationId":"op-demo-201","state":"ACCEPTED"}
```

HTTP `202` tells callers the application **durably recorded the operation**—not that the ECS instance exists or is `Running`. Return the same `operationId` when clients retry with identical `Idempotency-Key` and request hash. Never return `202` before committing the job to the DB, otherwise callers receive an ID for work lost in a JVM crash.

### 20.2. `GET` Operation Status

```http
GET /v1/cloud-operations/op-demo-201 HTTP/1.1
Authorization: Bearer <tenant-demo-token>

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"operationId":"op-demo-201","state":"WAITING",
 "resourceIds":["i-demo-001"],"observedStatus":"Starting",
 "lastCheckedAt":"2026-11-29T07:10:32Z",
 "retryAfterSeconds":10}
```

Clients poll this URI honoring `Retry-After` or exponential backoff. The backend reads **local RDS state** rather than calling Alibaba Cloud `Describe` on every incoming `GET`, avoiding 1:N fan-out amplification. Enforce tenant/owner authorization on `GET` so callers cannot enumerate other tenants' operation IDs.

### 20.3. HTTP Status Codes and State Semantics

| App endpoint | Outcome | Meaning |
|---|---|---|
| `POST` 202 | `ACCEPTED` | Durable job persisted |
| `POST` 200/202 (same idempotency key) | Existing operation | Zero duplicate cloud resources |
| `POST` 409 | Key reused with different payload | Conflict |
| `GET` 200 `WAITING` | Still in progress | Keep polling |
| `GET` 200 `SUCCEEDED` | Ready | Safe to use `result` |
| `GET` 200 `FAILED` | Business operation failed | Inspect error code/policy |
| `GET` 200 `TIMED_OUT` | Waiter deadline expired | Does not prove cloud job failed |
| `GET` 404 | No authorized operation with ID | Avoid leaking cross-tenant existence |
| `GET` 429 | Client polling too aggressively | Honor `Retry-After`/backoff |
| `POST` 503 | Job store unavailable | Refuse acceptance when persistence fails |

### 20.4. Spring MVC Controller Skeleton

```java
@RestController
@RequestMapping("/v1/cloud-operations")
final class CloudOperationController {
    private final OperationService service;

    CloudOperationController(OperationService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<OperationView> submit(
            @RequestBody @Valid ProvisionRequest request,
            @RequestHeader("Idempotency-Key") String key,
            Authentication principal) {
        OperationView view = service.acceptDurably(principal, key, request);
        URI location = URI.create("/v1/cloud-operations/" + view.operationId());
        return ResponseEntity.accepted()
            .location(location)
            .header("Retry-After", "5")
            .body(view);
    }

    @GetMapping("/{id}")
    OperationView get(@PathVariable String id, Authentication principal) {
        // Service enforces tenant/owner on every query.
        return service.getAuthorized(principal, id);
    }
}
```

This skeleton requires `OperationService`, DTOs, validation, Spring Security, and imports; no background work runs inline inside the controller. Avoid `@Async void` fire-and-forget calls lacking a durable job store for critical cloud provisioning.

## 21. RDS Job Ledger and Worker Scheduling

### 21.1. Lab MySQL Schema

```sql
-- MySQL InnoDB LAB example schema; requires migration/review before production.
CREATE TABLE cloud_operation (
  operation_id VARCHAR(64) PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  resource_type VARCHAR(40) NOT NULL,
  region_id VARCHAR(40) NOT NULL,
  action VARCHAR(64) NOT NULL,
  request_hash VARCHAR(128) NOT NULL,
  client_token VARCHAR(64) NOT NULL,
  resource_ids_json JSON NULL,
  state VARCHAR(32) NOT NULL,
  desired_state VARCHAR(40) NOT NULL,
  last_status VARCHAR(40) NULL,
  attempts INT NOT NULL DEFAULT 0,
  version BIGINT NOT NULL DEFAULT 0,
  deadline_at DATETIME(6) NOT NULL,
  next_check_at DATETIME(6) NOT NULL,
  last_error_code VARCHAR(128) NULL,
  request_id VARCHAR(128) NULL,
  lease_owner VARCHAR(128) NULL,
  lease_until DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX idx_due (state, next_check_at),
  UNIQUE KEY uk_token (client_token)
) ENGINE=InnoDB;

CREATE TABLE cloud_operation_idempotency (
  tenant_id VARCHAR(64) NOT NULL,
  idempotency_key VARCHAR(128) NOT NULL,
  operation_id VARCHAR(64) NOT NULL,
  request_hash VARCHAR(128) NOT NULL,
  PRIMARY KEY(tenant_id, idempotency_key)
) ENGINE=InnoDB;
```

- When publishing downstream events on state transitions, add a **transactional outbox** with consumer deduplication.
- `lease_owner`/`lease_until` coordinate job claims across ACK replicas; since expired leases can allow concurrent execution, state guards, version checks, and idempotency remain mandatory.
- Standardize timestamps in UTC across both app and DB session timezones to avoid overdue bursts.
- Enforce unique `client_token` per logical mutation; give each independent step of a multi-step workflow its own token.
- Avoid storing raw sensitive payloads or credentials in DB columns when request hashes or config references suffice.

### 21.2. Scheduler Polling Due Jobs

Each worker loop:
1. Claims a batch of jobs where `state IN ('ACCEPTED','WAITING','UNKNOWN')` and `next_check_at <= now` using a short transaction/lease.
2. Issues status queries bounded by concurrency limits and per-Region rate quotas.
3. Conditionally updates `last_status`/`attempts`/`next_check_at`/`version` matching the claimed lease/version.
4. On terminal transition, writes `SUCCEEDED`/`FAILED` alongside outbox events atomically.
5. On crash, expired leases let peer workers resume safely without dropping jobs.
6. A background reconciler scans `TIMED_OUT`/`UNKNOWN`, discovers orphans, and inspects system events.
7. Archives/purges records per retention/audit policy only after verified cleanup.

**Running `@Scheduled(fixedRate=1000)` across Pods does not guarantee single execution.** Ten Pods without DB leases will poll the exact same jobs concurrently.

## 22. Multi-Step Workflow: ECS → App Ready → OSS/RDS

Suppose we provision an ECS worker and admit it into a video-processing pool:

```mermaid
flowchart TD
    A["Validate request / RAM / budget / idempotency"] --> B["RunInstances + persist instance IDs"]
    B --> C{"DescribeInstanceStatus Running?"}
    C -->|"Pending/Starting"| W["Schedule poll with jitter"]
    W --> C
    C -->|"Failure/deadline"| X["FAILED / TIMED_OUT + reconcile"]
    C -->|"Running"| D["Cloud Assistant / SSH-free bootstrap monitor"]
    D --> E{"App readiness / agent registered?"}
    E -->|"Not ready"| H["Backoff with second deadline"]
    H --> E
    E -->|"Ready"| F["Verify OSS access and RDS identity"]
    F --> G["Mark SUCCEEDED + emit worker available"]
```

### 22.1. Enforcing Preconditions Between Dependent Steps

- Never invoke `RunCommand` immediately after `RunInstances` returns an ID—ECS docs warn follow-up calls may fail with temporary `NotFound`.
- Wait for both `Running` and Cloud Assistant availability before sending bootstrap commands or health probes, enforcing a second bounded timeout.
- Verify real application version, health, and worker handshake—not just an open TCP port.
- Scope the ECS instance RAM role / OSS policy to exact prefixes, distributing DB secrets securely.
- If bootstrap fails after ECS reaches `Running`, **the billable VM remains alive**; trigger cleanup, owner approval, and reconciliation.
- When rolling back via deletion, wait for deletion consistency rather than trusting a single `200` or empty read as proof zero billable assets remain.

## 23. Cancellation, Timeouts, Compensation, and Cleanup

### 23.1. Actions That Do Not Mean the Same Thing

| Action | Example | Cancels the cloud resource? |
|---|---|---|
| Cancel Java Future | `future.cancel(true)` | Not guaranteed; request may already have reached ECS |
| Stop waiter | Mark job `TIMED_OUT` | No—stops application observation only |
| Stop cloud task | FC stateful invocation stop API | Possibly, if supported by the product and current state |
| Delete cloud resource | ECS `DeleteInstance` | Per API rules; still verify deletion completes |
| Compensation | Terminating worker after failed bootstrap | Governed by approval, billing, and data retention policy |

**Waiter timeout is not a terminal cloud failure.** ECS may finish booting and charge the account long after Spring Boot stops polling. Never mint a new token to re-create on timeout, and never delete unverified resources belonging to other jobs or tenants.

### 23.2. Deadline-Exceeded Runbook

1. Persist `TIMED_OUT`, `lastObservedStatus`, attempts, `requestId`, and `resourceIds`.
2. Stop active high-frequency polling to conserve QPS while scheduling lower-frequency reconciliation.
3. Query the right Region/account via `DescribeInstanceStatus` and instance event history.
4. If the VM reached `Running` yet the app is not `Ready`, enter a readiness sub-workflow with its own budget.
5. On confirmed resource failure, record the failure reason and decide on compensation.
6. If an orphaned VM risks recurring charges, verify tags, ownership, and approval before deleting.
7. After deletion, check for lingering EBS disks, EIPs, or snapshots.
8. Log the full audit trail and notify owners.

Per [ECS DeleteInstance](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-deleteinstance), terminating instances can permanently destroy data while **manual snapshots, EIPs, and retained disks** may keep accruing charges. Never delete resources blindly across tenants. Multi-service workflows require **saga/compensation patterns**, as no single ACID transaction spans ECS, RDS, OSS, and FC.

## 24. Security and Least Privilege

### 24.1. Separating Permissions by Component

| Component | Required permissions | Withhold |
|---|---|---|
| Submit worker | `ecs:RunInstances` and documented dependent actions | Root AccessKeys |
| Poller | `ecs:DescribeInstanceStatus`, optional `DescribeInstances`/`DescribeInstanceHistoryEvents` | `ecs:DeleteInstance` |
| Event consumer | SMQ/EventBridge consumer + ECS status read | Account-wide admin |
| Cleanup worker | Approved deletes scoped by resource/tag | Arbitrary delete on user-supplied IDs |
| HTTP API | RDS operations table + tenant/user validation | User-supplied Alibaba API credentials |
| Operator | RAM/IaC/logging/approvals | Shared permanent secrets |

Some ECS `Describe` APIs require wildcard `*` resource scope in RAM policies depending on authorization metadata; verify supported resource-level ARNs and tag/Region/account conditions per operation rather than inventing unsupported ARNs.

### 24.2. Workload Identity and Tenant Isolation

- ECS workers use ECS RAM roles; ACK uses RRSA/OIDC assume-role; STS credentials rotate via TTL/refresh.
- Spring Security verifies the caller principal and validates plan, budget, Region, instance type, VPC, and SG rules.
- Bind `operationId` to `tenantId`; `GET /operations/{id}` must prevent User A from inspecting Tenant B's IDs or `InstanceIds`.
- Never ship STS tokens or Aliyun AccessKeys down to browsers for client-side polling.
- Never allow requests to dictate arbitrary endpoint hosts (SSRF and credential exfiltration risk).
- Enforce TLS CA/hostname validation and private VPC endpoints where supported.
- Scrub `UserData`/cloud-init secrets, SSH keys, AccessKeys, SecretKeys, session tokens, and raw JWTs from logs.
- Event consumers must verify trusted origin, account, Region, schema, and replay resistance.

### 24.3. Handling `AccessDenied`

`AccessDenied` is not a transient glitch. Never temporarily swap in root credentials to force retries through; check effective RAM policies, resource ownership, account Region, action conditions, and credential refresh state. Return a safe user error without exposing internal cloud account details.

## 25. Polling QPS, Capacity, and FinOps

### 25.1. Estimating Status Read Load

Suppose 3,600 resources are provisioning concurrently:

```text
Every 3s:  3600/3  = 1200 status checks/s
Every 20s: 3600/20 =  180 status checks/s
Batched 20 IDs/request, 20s interval:
  3600/20/20 = 9 API calls/s (theoretical)
```

These figures are **neither Alibaba Cloud quotas nor pricing**—real rates must factor in retries, pagination, limits, Regions, and SDK overhead. Wider intervals trade higher detection latency for lower load. Tune intervals and deadlines from SLOs, actual quotas, and supported batch sizes.

### 25.2. Thundering Herd

If 100 ACK Pods restart simultaneously and each starts polling 20 jobs at second 00, the API absorbs 2,000 concurrent requests. Prevent this by:
- Persisting jittered `next_check_at` timestamps so restarts do not realign schedules.
- Using distributed DB leases so multiple Pods never poll identical jobs.
- Grouping IDs by Region/resource type and batching up to API limits.
- Enforcing semaphores and rate limiters per account/Region/API action.
- Applying backoff on 429 rather than spinning tight retry loops.
- Removing terminal operations from active polling and offloading exceptions to periodic reconciliation.
- Capping concurrent outstanding operations per tenant.

### 25.3. TCO

```text
Monthly automation TCO =
    ECS runtime + EBS disks/EIP/network + OSS/RDS/ACK
  + Java poll worker CPU/connection pool
  + RDS operation state/leases/transactions
  + EventBridge/CloudMonitor/SMQ deliveries
  + SLS/tracing/metrics retention and alerting
  + retried/failed resource allocations
  + orphan resource cleanup and SRE incident time
```

A `TIMED_OUT` operation can still accrue full cloud spend if the ECS VM remains alive. Check real SKU rates per Region and billing mode at [Alibaba Cloud pricing](https://www.alibabacloud.com/pricing); never treat HTTP `200` or local timeouts as the end of billing.

## 26. Observability and Auditing

### 26.1. Key Metrics

| Metric (illustrative names, not built-in defaults) | Meaning |
|---|---|
| `cloud_submit_total{action,outcome}` | Submissions accepted/failed/unknown |
| `cloud_status_poll_total{action,region}` | Read QPS and batch efficiency |
| `cloud_status_poll_latency_seconds` | SDK/network/query latency |
| `cloud_poll_throttled_total` | 429s and retry storms |
| `cloud_operation_age_seconds` | Age of non-terminal operations |
| `cloud_operation_wait_duration_seconds` | End-to-end time until resource ready |
| `cloud_operation_timeout_total` | Waiter deadline expirations |
| `cloud_operation_unknown_total` | Inconclusive submission outcomes |
| `cloud_reconciliation_orphans_total` | Cloud resources lacking owner jobs |
| `cloud_event_lag_seconds` | Event delivery delay |
| `cloud_duplicate_events_total` | At-least-once event deduplications |
| `cloud_worker_lease_expired_total` | Process restarts / crashed workers |
| `cloud_cleanup_pending_total` | Remaining billable assets |

### 26.2. End-to-End Correlation

```text
userRequestId -> operationId -> ClientToken
 -> cloud RequestId -> InstanceId/ImageId/InvocationId
 -> poll RequestIds and statuses -> eventId
 -> app readiness -> next job / final outcome
```

Logs capture `operationId`, action, Region, `errorCode`, and elapsed durations without raw credentials. Keep high-cardinality values (`InstanceId`, `RequestId`) out of Prometheus labels; persist them in access-controlled SLS/RDS stores. Separate dashboards for **OpenAPI HTTP success** vs. **business resource readiness**, because 99.9% of SDK calls can return 2xx while provisioning workflows fail downstream.

## 27. Lab A — Read-Only Status Query With the Java Async SDK

**Goal:** run generated async `DescribeInstanceStatus` against an existing ECS instance without creating or deleting resources.

### 27.1. Preparation

- Read-only RAM role granted `ecs:DescribeInstanceStatus` in a lab account/Region using short-lived credentials.
- JDK 17/21, matching ECS Java asynchronous SDK from SDK Center, HTTPS/VPC endpoint.
- Approved test `InstanceId` belonging to the lab—never production.
- No SSH or public ports needed; fetch accurate endpoint/Region from the console.

### 27.2. Steps

1. Initialize a singleton `AsyncClient` with `DefaultCredentialProvider`.
2. Build `DescribeInstanceStatusRequest.builder().regionId(...).instanceId(List.of(id))`.
3. Handle `CompletableFuture<DescribeInstanceStatusResponse>` via `thenApply`/`handle`, or `.get()` with a brief HTTP timeout in a CLI runner.
4. Log masked `RequestId`/status/resource ID, **never** treating future completion as VM `Running`.
5. Query the lab ID in the wrong Region; observe empty/not-found behavior without concluding deleted.
6. Query a nonexistent ID and verify empty-response handling.
7. Simulate `AccessDenied` using a mock; verify fast failure without credential escalation.
8. Close the client **only after awaited futures finish** in one-shot CLIs; Spring singletons close on shutdown.

```java
CompletableFuture<DescribeInstanceStatusResponse> f =
    client.describeInstanceStatus(
        DescribeInstanceStatusRequest.builder()
            .regionId(regionId)
            .instanceId(List.of(instanceId))
            .build());

try {
    DescribeInstanceStatusResponse response = f.get(15, TimeUnit.SECONDS);
    System.out.println("Describe HTTP status " + response.getStatusCode());
    // Parse response.getBody() per generated SDK version;
    // locate exact instance ID and evaluate state separately.
} finally {
    client.close(); // ONLY one-shot CLI after the awaited future is done.
}
```

**15 seconds here is solely an HTTP stage deadline for the lab**, not an ECS provisioning deadline. On `.get()` timeout, clean up/cancel locally without asserting the cloud resource failed.

## 28. Lab B — Simulated Waiter: No Alibaba Cloud Account Required

**Goal:** validate state transitions, backoff, and deadlines offline before making cloud calls.

### 28.1. Simulated Status Sequence

```json
{
  "operationId": "op-sim-01",
  "observations": [
    {"offsetMs": 0, "state": "NOT_VISIBLE_YET"},
    {"offsetMs": 200, "state": "Pending"},
    {"offsetMs": 1500, "state": "Starting"},
    {"offsetMs": 5000, "state": "Running"},
    {"offsetMs": 8000, "state": "APP_READY"}
  ],
  "deadlineMs": 10000
}
```

### 28.2. Exercises

1. Implement a fake `StatusReader` yielding `NOT_VISIBLE_YET`, `Pending`, `Starting`, `Running`, and app readiness sequentially.
2. Wire `StatusWaiter` from section 14 requiring terminal predicate `Running` (plus optional app readiness).
3. Assert the waiter does not resolve on mere read-future completion.
4. Record actual poll timestamps, jittered delays, and attempt counts.
5. Stub explicit `FAILED` on attempt 2 → halt immediately.
6. Stub continuous `Pending` → hit deadline and exit polling cleanly.
7. Stub transient `429` → integrate classifier/backoff for bounded read retries.
8. Stub `AccessDenied` → fail fast with zero retries.
9. Inject an unknown state like `ProvisioningDelayed` → verify it does not default to success.
10. Stub an incomplete future → verify stage timeouts and overall deadlines trigger.
11. Test process restart: confirm in-memory waiters lose state, proving the need for DB persistence.
12. Use a virtual clock / fake scheduler to simulate thousands of operations rapidly without spawning thousands of threads.

**Code sample limits:** section 14's `StatusWaiter` omits full retry classification, persistence, and cancellation wiring; learners must implement those pieces rather than treating the skeleton as automatically passing.

## 29. Lab C — ECS `RunInstances` `DryRun` and Idempotency

**Goal:** verify request schemas and RAM permissions without launching real ECS instances.

1. Prepare **lab-owned** VPC, vSwitch, security group, image, instance type, Region, and IAM permissions.
2. Build `RunInstancesRequest` per section 11 with `dryRun(true)`.
3. Inspect precheck responses per ECS docs, separating validation, permission, and inventory errors.
4. **Do not** expect an `InstanceId` during `DryRun`—no VM is created.
5. Persist a ≤64-ASCII `ClientToken` derived from `operationId` before submit.
6. Against a mock API, simulate timeout followed by **same-token, same-parameter** retry.
7. Against the mock, test same token with altered parameters → `IdempotentParameterMismatch`.
8. Against the mock, return an accepted ID followed by temporary `NotFound` reads to test eventual consistency.
9. Verify DB ledger stores one logical operation even if clients replay `POST` with the same `Idempotency-Key`.
10. Confirm zero live VMs exist during dry run via read-only console/billing inspection.

**Setting `dryRun(false)` is not required to complete this lab.** Any live provisioning requires cost caps, TTL/tags, approvals, teardown plans, and explicit authorization.

## 30. Lab D — CloudMonitor State Events and SMQ Queue

**Goal:** use cloud events to trigger state checks rather than relying purely on frequent polling.

### 30.1. Architecture

```text
ECS Instance:StateChange
  -> CloudMonitor Event Subscription / EventBridge route
  -> SMQ Queue (test)
  -> Java consumer validates source + event
  -> Lookup operationId by Region/account/InstanceId
  -> DescribeInstanceStatus (read-only current state)
  -> Conditional DB state update, ACK after commit
```

### 30.2. Steps

1. Configure subscriptions **only in an owner-approved lab environment**.
2. Subscribe to ECS `Instance:StateChange` targeting a test SMQ queue, FC function, or webhook.
3. If live events are unavailable, use CloudMonitor **Debug Event Subscription** or mock JSON payloads.
4. Validate source, event name, Region, account, resource ID, and schema.
5. Never trust unverified public webhook traffic.
6. Look up the RDS operation and validate tenant/resource ownership.
7. Invoke `Describe` to verify authoritative current state.
8. Inject duplicate delivery of the same event: confirm consumer deduplicates without double-transitioning.
9. Inject an out-of-order `Running` event arriving after `Stopped`: confirm current `Describe` state governs.
10. Crash consumer after DB commit yet prior to queue ACK: verify idempotent handling upon redelivery.
11. Drop an event completely: confirm the periodic reconciler recovers state after deadline.
12. Monitor DLQ age/retention and tear down lab CloudMonitor/SMQ configs afterward.

**A `Running` event never proves application readiness**, and neither SMQ nor EventBridge serves as an infinite audit store. Combine events with a confirmation `Describe` read.

## 31. Lab E — Spring Boot `202` API + Restart-Resilient Ledger

**Goal:** demonstrate workflows surviving beyond a single JVM's in-memory `CompletableFuture`.

1. Provision a **sandbox** MySQL/RDS instance using section 21's schema.
2. Wire a fake ECS `AsyncClient` returning `InstanceId=i-demo-001` without touching real cloud APIs.
3. Send `POST /v1/cloud-operations` with a fixed `Idempotency-Key` → row commits, returning `202 + Location`.
4. Replay `POST` with same key and payload → returns same `operationId` with zero duplicate rows.
5. Replay `POST` with same key and altered payload → returns `409 Conflict`.
6. Simulate poller stepping `Pending` → `Starting` → `Running`, followed by a readiness health check.
7. Verify `GET /v1/cloud-operations/{id}` reads RDS only, firing zero ECS calls per client poll.
8. Kill the worker mid-`WAITING`; restart/reclaim lease and resume polling seamlessly.
9. Race the event handler writing `SUCCEEDED` against a stale poller writing `WAITING`; confirm optimistic versioning blocks regression.
10. Have Tenant B query Tenant A's operation → `403`/`404` without exposing `InstanceId`.
11. Hammer `GET` from a test client → app-layer rate limiting stops abuse without amplifying ECS `Describe` QPS.
12. Expire the deadline while the fake cloud remains pending → transition to `TIMED_OUT` and reconcile.
13. Clean up sandbox DB tables and verify zero cloud billing.

**Passing criteria:** job state survives JVM restarts, idempotency blocks duplicate creates, and late pollers/events never overwrite terminal states.

## 32. Lab F — Function Compute Stateful Asynchronous Invocation

**Goal:** learn invocation tracking distinct from the ECS Java `AsyncClient`.

1. Deploy a **sandbox-approved** function processing zero personal data.
2. Enable stateful async invocations matching your SDK and FC version.
3. Submit an async invocation with a unique `invocationId`.
4. Verify HTTP 202 / request ID reflects acceptance only, not execution output.
5. Poll stateful invocation status by ID until terminal success, failure, or cancellation.
6. Confirm failed executions never promote the initial `202 Accepted` to `SUCCEEDED`.
7. Test invocation ID deduplication/retries **per FC docs**, never assuming ECS `ClientToken` semantics.
8. Test stopping an invocation with the authorized FC stop API—**never** equating Java `future.cancel` with cloud stop.
9. If the function writes to OSS, verify object presence, checksum, and permissions before declaring business success.
10. Monitor FC retries, DLQs, max attempts, and retention windows per function config.
11. Delete functions, triggers, log stores, and billable lab resources after finishing.
12. Without an FC sandbox, mock stateful invocation transitions instead of hitting live endpoints.

Source: [Function Compute stateful async invocation management](https://www.alibabacloud.com/help/en/functioncompute/manage-stateful-asynchronous-invocations-1).

## 33. Troubleshooting and Runbooks

| Symptom | Possible cause | Action |
|---|---|---|
| Java future completes yet ECS not `Running` | Confused HTTP response with cloud lifecycle | Poll `DescribeInstanceStatus` |
| `RunInstances` returns ID, `Describe` returns empty | Eventual consistency | Retry read within bounded grace window |
| Resource appeared then vanished | `SystemFailure.Delete`/release | Inspect `InstanceHistoryEvents` |
| `CreateInstance` stays `Pending` indefinitely | Needs `StartInstance` | Verify intended workflow |
| ECS `Running` yet worker inactive | Cloud-init/app still starting | Check health/Cloud Assistant |
| Submit request timed out | Outcome unknown | Keep `ClientToken`, reconcile |
| Two ECS instances launched for one job | Retry generated a fresh token | Persist stable tokens pre-submit |
| `IdempotentParameterMismatch` | Same token reused with different params | Diff fingerprints, halt |
| `AccessDenied` | Wrong RAM role/STS/owner | Fix IAM; never escalate to root |
| Prolonged `NotFound` | Wrong Region/owner or already deleted | Inspect events, Region, and inventory |
| `IncorrectInstanceStatus` on dependent call | Unmet precondition | Wait for required state |
| Continuous SDK 429s | Over-frequent polling / too many workers | Add jitter, rate limiters, batching |
| Future never completes | Missing network/SDK timeout | Enforce stage and overall deadlines |
| Poller runs forever | Missing deadline/terminal predicate | Bound with clock and reconciler |
| Operation timed out yet ECS still billed | Timeout != deletion | Request approval for orphan cleanup |
| FC 202 returns empty execution result | Invocation still running | Query stateful invocation status |
| Local future canceled yet FC runs on | Cancel doesn't propagate to cloud | Call FC stop API if supported |
| Worker crash loses job | In-memory-only state | Move to durable RDS ledger |
| Multiple Pods poll same job | Missing lease claim | Use DB leases and optimistic versioning |
| `Running` event arrives after `Stopped` | Stale / out-of-order event | Verify current state with `Describe` |
| Event processed twice | At-least-once delivery / redelivery | Enforce idempotency, ACK after commit |
| EventBridge fails to trigger | Bad rule/filter/target/IAM | Check errors and DLQ |
| List of 100 IDs misses 50 | `pageSize`/pagination truncation | Paginate completely and map by ID |
| SDK closed prematurely | Closed while futures remained in flight | Keep singleton open until shutdown |
| Throttling spikes after ACK rollout | Synchronized pod schedulers | Persist jittered `next_check_at` |
| `CreateImage` returns ID yet unusable | Image not yet `Available` | Poll image status |
| Charges continue post-cleanup | Leftover disks, EIPs, or snapshots | Audit full asset inventory |
| Job `SUCCEEDED` yet unusable by callers | Missing app readiness check | Add second-level readiness probes |
| Cross-tenant access to operation ID | Missing tenant filter in AuthZ | Enforce tenant-scoped RDS queries |
| AccessKeys appear in SLS logs | Secret exposure in logs | Redact, rotate keys, treat as incident |
| Dashboards show high SDK 2xx despite broken jobs | Tracking HTTP instead of business completion | Add resource-level readiness SLOs |
| Wrong endpoint | Mismatched Region/hostname/VPC rule | Configure official endpoints + TLS |
| Retrying every 4xx | Flawed error classifier | Separate permanent vs. transient errors |
| Duplicate `POST` operations | Missing `Idempotency-Key` / DB unique key | Enforce durable request deduplication |

### 33.1. 12-Step Diagnostic Runbook

1. Retrieve `operationId`, current state, owner, deadline, and request fingerprint.
2. Identify action, Region, account, `ClientToken`, `RequestId`, and `ResourceId`.
3. Separate accepted submission, definitive failure, and unknown outcome.
4. For unknown outcomes, reconcile with the same token/params—never mint a new token.
5. Inspect SDK family, version, endpoint/TLS settings, and credential provider.
6. Inspect RAM permissions, STS refreshes, and network routes.
7. Query status APIs matching the exact resource type, pagination, and exact IDs.
8. Distinguish eventual-consistency grace windows from permanent `NotFound`.
9. Inspect system events, failure notices, and CloudMonitor/EventBridge/DLQ queues.
10. Inspect retries, 429s, batch QPS, worker leases, timers, and queue lag.
11. Inspect orphan resources, EBS disks, EIPs, snapshots, and costs prior to deletion.
12. Validate fixes in lab/canary, run regression tests, and record audit evidence.

**Never "fix" issues by swapping `ClientToken`s recklessly, disabling IAM checks, setting infinite retries, or deleting unverified resources.**

## 34. 60-Scenario Test Matrix

| Test | Scenario | Expected outcome |
|---|---|---|
| T1 | Describe future completes | Indicates OpenAPI HTTP call finished only |
| T2 | `RunInstances` accepted with IDs | Transition to `WAITING`, not `SUCCEEDED` |
| T3 | ECS `Pending` | Continue polling |
| T4 | ECS `Starting` | Continue polling |
| T5 | ECS `Running`, app not ready | Not business-ready yet |
| T6 | ECS `Running` + app ready | `SUCCEEDED` |
| T7 | ECS `Stopped` during create-and-start flow | Do not treat as `Starting` |
| T8 | `Describe` empty immediately post-create | Bounded `NOT_VISIBLE_YET` |
| T9 | ID visible then disappears | Query events/history |
| T10 | Wrong Region | Inspect endpoint/owner |
| T11 | Batch response order differs from request | Match by `InstanceId` |
| T12 | 100 IDs with `pageSize` 50 | Handle pagination completely |
| T13 | `DescribeInstances` `NextToken` | Loop until exhausted |
| T14 | Stale resource totals | Do not assume strong consistency |
| T15 | `CreateInstance` prior to `StartInstance` | Follow correct workflow |
| T16 | `RunInstances` auto-starts | Wait for `Running` |
| T17 | `CreateImage` accepted | Wait for `Available` |
| T18 | `CreateSnapshot` accepted | Wait for snapshot completion |
| T19 | `SystemFailure.Delete` post-accept | Mark `FAILED` |
| T20 | `RequestId` misused as `InstanceId` | Fail test |
| T21 | Same `ClientToken` / same parameters | Zero duplicate logical creates |
| T22 | Fresh token minted on uncertain outcome | Fail design |
| T23 | Same token / altered parameters | `IdempotentParameterMismatch` |
| T24 | `ClientToken` > 64 ASCII chars | Rejected by validation |
| T25 | Network timeout submitting create | `UNKNOWN`, reconcile |
| T26 | SDK 429 during read | Bounded jittered retry |
| T27 | `InvalidParameter` | Fail fast |
| T28 | `AccessDenied` | Fail and alert IAM |
| T29 | `IncorrectInstanceStatus` on dependent op | Wait for precondition |
| T30 | Retrying all 4xx infinitely | Fail design |
| T31 | Poller lacks deadline | Fail design |
| T32 | Timeout followed by resource reaching `Running` later | Reconcile rather than auto-deleting |
| T33 | Unrecognized new status string | Never default to success |
| T34 | 100 pollers due in same second | Apply jitter and rate caps |
| T35 | Multiple workers claim one job | Enforce lease/locking |
| T36 | Worker restarts while `WAITING` | Resume from DB |
| T37 | Poller writes `WAITING` after success event | Versioning blocks regression |
| T38 | Duplicate EventBridge event | Idempotent no-op |
| T39 | Delayed `Running` event after `Stopped` | Confirm via `Describe` |
| T40 | Lost event | Periodic reconciler recovers |
| T41 | ACK event before DB commit | Fail design |
| T42 | FC async HTTP 202 | Not final execution outcome |
| T43 | FC stateful invocation ID | Query exact FC status API |
| T44 | Java future cancel | Does not stop cloud execution |
| T45 | Supported FC stop API | Verify post-stop state |
| T46 | HTTP 202 before RDS commit | Fail design |
| T47 | `POST` identical idempotency key and body | Returns same operation ID |
| T48 | `POST` same key with different body | `409 Conflict` |
| T49 | `GET` another tenant's operation | `403`/`404` |
| T50 | Client polls `GET` status rapidly | Never amplifies ECS `Describe` QPS |
| T51 | `AsyncClient` closed with futures in flight | Fail lifecycle test |
| T52 | Creating new `AsyncClient` per poll | Fail cost/performance check |
| T53 | Expired STS token | Refresh via provider |
| T54 | Wrong service endpoint Region | Correct target endpoint |
| T55 | Timed-out job needs cleanup | Obtain owner approval first |
| T56 | Deleted ECS leaves lingering disks/EIPs | Detect remaining billable assets |
| T57 | Polling 10k resources every second | Enforce batching/throttling/backoff |
| T58 | Resource missing ownership tags | Never blindly auto-delete |
| T59 | Raw secret logged | Security failure; rotate keys |
| T60 | High SDK 2xx rate with low job success rate | Alert readiness SLO |

**Run all chaos/fault injection, cancellation, deletion, and load tests exclusively inside approved lab environments.** Prefer mock SDKs and stubbed readers over live ECS instances or real user data.

## 35. Case Study: Provisioning ECS Workers for OSS Videos in Spring Boot

**Scenario:** a learning platform ingests 2,000 new videos daily. Short clips run on ACK, while long videos require dedicated ECS workers. Spring Boot writes jobs to RDS, calls the Alibaba Cloud Java Async SDK, and dispatches video jobs only once the VM reaches `Running` **and** the worker app reports ready; CloudMonitor/SMQ reduces polling overhead.

### 35.1. Architectural Comparison

| Approach | Advantages | Drawbacks |
|---|---|---|
| A. HTTP controller blocks waiting for ECS `Running` | Minimal code | Thread exhaustion, timeouts, duplicate creates, high cost; not recommended |
| B. In-JVM `CompletableFuture` chains | Quick POC | Loses state on Pod restarts |
| C. RDS ledger + status polling workers | Durable, strict deadline enforcement | Higher read QPS, requires leases/locking and cleanup |
| D. RDS ledger + CloudMonitor/EventBridge + reconciler | Event-driven, resilient, minimal polling | Needs event infra, permissions, DLQ monitoring, and ops |
| E. Managed workflow state machine | Handles long multi-step flows natively | Product integration overhead and service fees |

### 35.2. Reference Architecture

```mermaid
flowchart LR
    U["Client uploads video"] --> API["Spring Boot POST /operations"]
    API --> RDS[("RDS job/idempotency")]
    RDS --> SCH["ACK job scheduler/worker"]
    SCH --> EC["ECS AsyncClient RunInstances"]
    EC --> EV["ECS state changes / CloudMonitor"]
    EV --> Q[("SMQ Queue")]
    Q --> SCH
    SCH --> D["DescribeInstanceStatus"]
    D --> SCH
    SCH --> READY["ECS worker readiness"]
    READY --> OSS[("Private OSS video")]
    SCH --> RDS
    API --> LOG["SLS/OTel audit"]
```

### 35.3. Deliverable Checklist

1. Explain why specific jobs run on ECS instead of ACK Jobs or Function Compute.
2. Select matching Async Java SDK versions without mixing sync Tea classes.
3. Separate future completion from ECS resource lifecycle state.
4. Define `operationId`, `ClientToken`, `RequestId`, `ResourceId`, and tenant boundaries.
5. Validate RAM, VPC, SG, Region, and instance cost caps prior to submit.
6. Persist jobs and idempotency keys in RDS before making cloud calls.
7. Retry with identical token/params on unknown outcomes.
8. Use batched `Describe`, pagination, and strict `ResourceId` matching.
9. Enforce deadlines, jittered backoff, and explicit terminal predicates.
10. Combine event notifications with periodic reconciliation for missed events.
11. Gate dispatching on app readiness after ECS `Running`—never dispatch prematurely.
12. Enforce business-level idempotency on video jobs to avoid double processing.
13. Clean up ECS, EIPs, disks, and snapshots under approval policies.
14. Scope `GET` operation endpoints strictly to authenticated tenants.
15. Measure p95 wait latency, 429 counts, orphan counts, and total spend.
16. Pass T1–T60 via mocks before running live POCs.
17. Document rollback/canary plans, owners, RTOs, and billing accountability.

### 35.4. Sample ADR Template

```text
Decision ID / Review date:
Business task and resource type:
Why ECS vs ACK vs FC:
SDK family / version / endpoint / Region:
RAM role / tenant boundary:
OperationId / ClientToken policy:
Resource ID / Request ID correlation:
Submit retry / unknown outcome:
Desired status and application readiness:
Poll interval, deadline and jitter:
Batch size and API QPS budget:
Events, SMQ, DLQ and reconciliation:
RDS state, leases, schema and retention:
Failure/timeout/cancel/compensation:
Resource cost and cleanup verification:
Metrics, SLO, audit/security:
Canary tests and owner approval:
```

## 36. Self-Check Questions

1. **Does Java Async SDK future completion mean ECS is `Running`?** No.
2. **What does `RunInstances` return upon acceptance?** `InstanceIds`, before VMs are necessarily `Ready`.
3. **Are `RequestId` and `InstanceId` interchangeable?** No.
4. **What is `ClientToken` for?** Idempotency when retrying mutating OpenAPIs.
5. **Same `ClientToken` + changed parameters?** `IdempotentParameterMismatch`.
6. **Does a timeout submitting `RunInstances` guarantee zero ECS VMs were created?** No, the outcome is `UNKNOWN`.
7. **Why persist tokens prior to submission?** To retry the exact logical operation safely across crashes.
8. **What do ECS `Pending`/`Starting`/`Running` reflect?** Infrastructure resource lifecycle, not application readiness.
9. **Does `CreateInstance` always auto-start?** No; distinguish it from `RunInstances`.
10. **Can an empty `Describe` result right after acceptance be valid?** Yes, due to eventual consistency.
11. **What should you do when `NotFound` persists past the grace window?** Investigate Region, owner, and system events.
12. **Are list totals strongly consistent immediately?** No.
13. **Is polling 10k instances every second sensible?** No; it invites throttling.
14. **What does jitter prevent?** Thundering herds.
15. **How do you implement monotonic deadlines in the JVM?** `System.nanoTime()`.
16. **How do deadlines survive restarts?** Persist UTC `deadline_at` in RDS.
17. **Does a waiter timeout automatically terminate the ECS VM?** No.
18. **Does `future.cancel()` in Java stop a Function Compute execution?** Not by default.
19. **Why is reconciliation still necessary?** Covers missed events, unknown outcomes, and orphans.
20. **What is CloudMonitor's ECS state-change event called?** `Instance:StateChange`.
21. **Does an older `Running` event prove current state?** No; confirm via `Describe`.
22. **Do event consumers need idempotency?** Yes.
23. **What should the operation ledger store?** IDs, Region, status, deadlines, retries, and lease metadata.
24. **Should AccessKey secrets ever be stored in RDS operation tables?** No.
25. **What type does `DescribeInstanceStatusRequest` take for IDs?** `List<String>` (per Javadoc).
26. **Can one 50-record page cover 100 IDs?** No; paginate.
27. **Do Java SDK V2 sync and async share packages?** No.
28. **Should you instantiate a new `AsyncClient` on every poll?** No; reuse connection pools.
29. **Is SDK connect timeout equal to resource deadline?** No.
30. **Does FC async HTTP 202 guarantee function execution succeeded?** No.
31. **How is an FC stateful invocation ID used?** To query or stop execution via the FC API.
32. **Is sleeping inside HTTP controllers waiting for cloud tasks safe?** No.
33. **How should read-only `Describe` 429s be handled?** Jittered backoff and rate limits.
34. **Should `AccessDenied` be retried continuously?** No.
35. **Why do orphaned resources continue accruing bills?** Client timeouts never delete provisioned cloud assets.
36. **Can deleting an ECS instance leave lingering EIPs or disks?** Yes.
37. **When should the application return HTTP `202`?** Only after committing the durable DB operation.
38. **Should users be allowed to `GET` another tenant's operations?** No.
39. **Does SDK HTTP 2xx suffice to prove business success?** No.
40. **What are three core pillars of async orchestration?** Idempotency, observation, and reconciliation.

## 37. Official References (Verified 29/11/2026)

1. [Alibaba Cloud Java Async SDK V2 integration](https://help.aliyun.com/en/sdk/developer-reference/v2-java-async-integrated-sdk): `AsyncClient`, `CompletableFuture`, credentials.
2. [SDK version support matrix — 09/2026](https://www.alibabacloud.com/help/en/sdk/product-overview/alibaba-cloud-sdk-version-matrix): sync/async lifecycle.
3. [Java asynchronous generic OpenAPI](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-generalization-invocation): `CommonAsyncClient`.
4. [Java SDK V2 synchronous integration](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-integrated-sdk): Tea/client distinctions.
5. [Java Async SDK credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-manage-access-credentials): `DefaultCredentialProvider`, STS, roles.
6. [Java Async SDK endpoint configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-endpoint-configuration): Region/VPC endpoints.
7. [Java Async SDK timeout](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-async-sdk-timeout-configuration): timeout hierarchy.
8. [Java Async SDK retry policy — 06/2026](https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy): jitter, conditions, retry counts.
9. [Java Async SDK advanced configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-advanced-configuration/): connection pooling.
10. [ECS Java AsyncClient generated Javadoc](https://aliyunsdk-pages.alicdn.com/apidocs/Ecs/2014-05-26/java-async-tea/8.0.65/com/aliyun/sdk/service/ecs20140526/AsyncClient.html): `runInstances`/`describeInstanceStatus`.
11. [DescribeInstanceStatusRequest.Builder](https://aliyunsdk-pages.alicdn.com/apidocs/Ecs/2014-05-26/java-async-tea/8.0.65/com/aliyun/sdk/service/ecs20140526/models/DescribeInstanceStatusRequest.Builder.html): `instanceId` list, `RegionId`, pagination.
12. [ECS RunInstances — 10/2026](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runinstances): asynchronous creation, IDs, `DryRun`.
13. [ECS DescribeInstanceStatus](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describeinstancestatus): lifecycle statuses.
14. [ECS DescribeInstances](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describeinstances): `NextToken` pagination.
15. [ECS OpenAPI eventual consistency — 10/2026](https://www.alibabacloud.com/help/en/ecs/developer-reference/final-consistency-of-alibaba-cloud-ecs-openapi-resources): read-after-write lag.
16. [ECS ClientToken idempotency — 04/2026](https://www.alibabacloud.com/help/en/ecs/developer-reference/how-to-ensure-idempotence): 64 ASCII, identical parameters.
17. [ECS CreateImage — 10/2026](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-createimage): `ImageId`/`Available`.
18. [ECS DescribeInstanceHistoryEvents — 06/2026](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describeinstancehistoryevents): `SystemFailure.Delete`.
19. [ECS system event overview — 05/2026](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-of-ecs-system-events): lifecycle events.
20. [CloudMonitor ECS state event subscription](https://www.alibabacloud.com/help/en/ecs/user-guide/configure-event-notifications): `Instance:StateChange`.
21. [Function Compute stateful async invocation](https://www.alibabacloud.com/help/en/functioncompute/manage-stateful-asynchronous-invocations-1): invocation ID/status/stop.
22. [Function Compute Java quick start](https://www.alibabacloud.com/help/en/functioncompute/quick-start-java): async HTTP 202.
23. [ECS DeleteInstance](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-deleteinstance): data loss/disks/EIPs.
24. [Alibaba Cloud pricing](https://www.alibabacloud.com/pricing): Region/SKU/usage.

**Conclusion:** `CompletableFuture` tracks only a **single OpenAPI request**, never the full cloud resource lifecycle. Reliable Java orchestration on Alibaba Cloud demands **`ClientToken`/idempotency, resource-specific status APIs, bounded polling deadlines with jittered backoff, terminal error classification, a durable operation ledger, event-driven notifications, and periodic reconciliation**. Report success only once **both resource status and business readiness hold**, auditing IAM/tenant isolation, orphans, and spend beyond a simple HTTP 200.
