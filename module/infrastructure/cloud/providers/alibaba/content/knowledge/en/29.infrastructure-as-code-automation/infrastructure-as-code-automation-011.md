# Designing Idempotent Automation Resilient to API Throttling

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate Alibaba Cloud applications spanning accounts and RAM, VPC, ECS, OSS, and RDS through ACK/containers, serverless, and event integration. When infrastructure is managed via Infrastructure as Code (IaC), a single deployment can invoke dozens or thousands of API calls. If an ECS creation request times out after the server already accepted it, retrying unconditionally can spin up **two instances and double the bill**. If multiple pipelines run concurrently, API **throttling** can fail both status queries and configuration changes.

Reliable automation requires two properties:

1. **Idempotency:** re-running the same *intent* (desired state) creates no unintended extra side effects. For example, requesting “one ECS managed by service A” multiple times still converges on that single desired resource.
2. **Resilience to API throttling:** recognizing API rate limits, proactively pacing call rates, retrying with bounded backoff when appropriate, and halting cleanly instead of amplifying load on Alibaba Cloud.

These properties reinforce each other without being identical. Retries with backoff handle transient failures; **idempotency and reconciliation** eliminate duplicate side effects after timeouts, retries, or pipeline reruns. This lesson applies to pipelines using **Alibaba Cloud Resource Orchestration Service (ROS)**, Terraform/Ansible, Alibaba Cloud SDKs, and custom automation tools.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish idempotency at the **API request**, **workflow**, and **desired state** levels, and determine when an operation can be safely retried.
- Differentiate transient errors, quota/throttling errors, invalid-parameter/permission errors, and **uncertain execution outcomes**.
- Use `ClientToken` properly on supported Alibaba Cloud APIs alongside resource lookup and checkpoint persistence to prevent duplicates.
- Implement exponential backoff with full jitter, time budgets, adaptive rate limiting, and concurrency controls.
- Combine ROS/Terraform with state, change sets, drift detection, multi-region operations, and cost governance.
- Design fault-injection tests simulating timeouts, HTTP 429, ECS API `Throttling`, partial failures, eventual consistency, and concurrent workers.

## 1. Real-World Scenario: Alibaba Cloud Scaling Pipeline

An e-commerce platform runs a VPC and vSwitch, ECS worker instances, OSS for artifacts, ApsaraDB RDS for transactions, and ACK for Spring Boot microservices. An IaC pipeline provisions extra worker capacity when demand spikes.

~~~mermaid
flowchart LR
    A[Git / Merge Request] --> B[CI pipeline]
    B --> C[ROS / Terraform]
    C --> D[Alibaba Cloud OpenAPI]
    D --> E[VPC, ECS, RDS, OSS, ACK]
    C --> F[(State / Operation Journal)]
    D -. Throttling / Timeout .-> C
    C --> G[Monitoring: logs, metrics,<br/>and alerts]
~~~

A single workflow might inspect the VPC, verify the vSwitch, create a Security Group, launch an ECS instance, wait for it to enter the expected state, attach tags, and register it with the system. At least four failure modes arise:

| Scenario | What automation observes | Risk of blind retries |
|---|---|---|
| **Failure before request arrives** | Cannot reach endpoint; no response received. | Likely no side effect yet, though without knowing exact disconnect point you cannot be certain. |
| **Timeout after server receives request** | No response; ECS creation may already be underway. | Retrying with a new token can launch a second instance. |
| **HTTP 429 or `Throttling` code** | API rate limit exhausted in current window. | Immediate concurrent retries trigger retry storms, worsening failures across pipelines. |
| **Success response while resource transitions** | API returns `InstanceId`, yet instance is `Pending` / `Starting`. | Re-invoking creation instead of polling status causes conflicts or wastes quota. |

Because many infrastructure mutations are **asynchronous**, “API returned success” often means only **request accepted**. Automation must follow up by verifying actual final state.

## 2. Idempotency: From Math to Resource Management

Mathematically, an operation $f$ is idempotent when:

\[
f(f(x)) = f(x)
\]

In IaC, $x$ is infrastructure state and $f$ converges infrastructure toward the desired configuration. Running the same configuration repeatedly under equivalent conditions should yield consistent observable infrastructure state, even if each run generates fresh read calls, timestamps, or log entries.

### 2.1. Three Necessary Layers of Idempotency

| Layer | Goal | Typical mechanisms |
|---|---|---|
| **Request/API** | Re-sending the same request creates no extra resources. | `ClientToken` on supported APIs while keeping business parameters identical. |
| **Workflow** | Restarted jobs resume the exact step without duplicating actions. | Job IDs, persistent operation journals/checkpoints, resource locks, state machines. |
| **Desired state / IaC** | Re-applying config converges on the same target resources. | ROS stacks / Terraform state, plan and apply, state lookup, and drift detection. |

**Request idempotency does not replace workflow idempotency.** A VM creation API may safely handle retries with the same `ClientToken`, yet a workflow still creates two VMs if a restarted worker forgets the prior token and starts a fresh operation. Conversely, Terraform with clean state still breaks if state is lost, two pipelines apply concurrently, or an underlying API operation lacks idempotency.

### 2.2. Classifying Operations Before Designing Retries

| Operation class | Examples | Safe to repeat unconditionally? | Handling strategy |
|---|---|---|---|
| Read state | `DescribeInstances`, `ListStacks` | Usually side-effect-safe, yet consumes API quota. | Rate limits, caching, backoff. |
| “Set state” | Sync tags to desired map, reconcile policy to desired state | Can converge, though sensitive to semantics and concurrent edits. | Read current state, compute diff, apply conditionally. |
| Create new resource | `RunInstances`, `CreateStack` | **No** without explicit protection. | `ClientToken`, stable resource identity, persistent journal. |
| Lifecycle actions | Reboot VM, rotate secret, resize disk, send SMS | Usually **no**; repeats side effects. | Retry only if API guarantees safety; track per operation. |
| Delete resource | `DeleteInstance`, `DeleteStack` | Depends on preconditions and already-deleted status. | Verify ID/owner, distinguish `NotFound` from permission errors, check final state. |
| Billable transactions | Buy reservations, renewals, billing changes | Never assume harmless on repeat. | API-backed idempotency, approvals, budget controls. |

**“HTTP PUT is idempotent” is insufficient proof that a cloud API is idempotent.** Read each API's docs to verify token support, parameter matching, scope, accepted states, and side effects. Never invent a `ClientToken` on an unsupported API and assume the server honors it.

### 2.3. “Exactly Once” Is Rarely Guaranteed at the Network Layer

A timed-out API client cannot distinguish two cases: the server never received the request, or the server executed it and the response got lost. In distributed systems, **at-least-once delivery + idempotent processing + postcondition verification** is far more practical than pretending the network delivers “exactly once.”

Designs must withstand:
- **Replay:** the same job restarts after a CI runner crash.
- **At-least-once delivery:** an event message fires multiple times.
- **Concurrent execution:** two workers pick up the same infrastructure target.
- **Partial completion:** ECS launched, yet tagging, logging, or state persistence failed.
- **Eventual consistency:** creation returned success, yet read APIs do not immediately list the new resource.

## 3. Alibaba Cloud `ClientToken`: Preventing Duplicates on Retry

Alibaba Cloud **ECS** and **ROS** offer APIs supporting `ClientToken`. Per ECS docs updated April 2026, the token is a case-sensitive ASCII string of up to 64 characters. Retrying with **the exact same token and identical business parameters** returns the original request's result instead of launching another ECS instance. Reusing the same token with altered parameters causes ECS to reject the call with `IdempotentParameterMismatch`.

Example launching an ECS instance (illustrative parameters and IDs):

~~~text
RunInstances:
  RegionId: cn-hangzhou
  ImageId: <approved-image-id>
  InstanceType: <approved-instance-type>
  VSwitchId: <approved-vswitch-id>
  SecurityGroupId: <approved-security-group-id>
  Amount: 1
  ClientToken: "d4911a60-6d13-42ba-9987-d9d1a5290d27"
~~~

If the initial call returns no response, retry with **that exact token and exact business values**. Never generate a fresh UUID on every retry; changing the token turns a retry into a **new creation intent**. If you change instance type, image, or vSwitch, treat it as a new intent: inspect prior outcomes first, then issue a new operation/token if needed.

Do not reuse request-signing `SignatureNonce` and `Timestamp` values across retries. ECS docs require **fresh nonce, timestamp, and signature** per HTTP attempt; official SDKs handle signing automatically on each call. `ClientToken` guards business idempotency, not signature replay protection.

### 3.1. Token Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> PLANNED: Create logical operation
    PLANNED --> SUBMITTING: Persist token + params hash
    SUBMITTING --> UNCERTAIN: Timeout / lost response
    SUBMITTING --> ACCEPTED: API succeeded
    UNCERTAIN --> SUBMITTING: Retry with same token
    UNCERTAIN --> RECONCILING: Query resource/job
    ACCEPTED --> WAITING: Poll status
    WAITING --> COMPLETED: Postconditions met
    WAITING --> RECONCILING: Job restart / error
    RECONCILING --> WAITING: Target resource already exists
    RECONCILING --> FAILED: Mismatch or budget exhausted
    FAILED --> [*]
    COMPLETED --> [*]
~~~

**Execution rules:**

1. Generate the token **once per logical operation** and persist it before calling the API.
2. Persist `operation_id`, account/region, API operation, normalized parameters or hash, resource ID once known, desired state version, and status.
3. On retries or worker restarts, reload that record rather than minting a new token.
4. Once a success response arrives, save the resource ID and move to **wait/reconcile** instead of repeating creation.
5. If request parameters change, halt and investigate `IdempotentParameterMismatch`. Never quietly swap tokens for the same job without confirming whether the earlier resource exists.
6. When a user genuinely requests another resource, start a new operation with a fresh token and config version.

**Note:** tokens protect only APIs that implement server-side idempotency. Never assume infinite token retention or uniform scoping across all APIs; inspect individual operation docs when designing journal lifecycles.

### 3.2. Why Lookup by Name or Tag Alone Is Not Enough

Suppose automation queries `DescribeInstances`, sees no `shop-worker-3`, and calls `CreateInstance`. Two concurrent workers can both observe “not found” and launch two VMs simultaneously—a classic **check-then-act race**. Furthermore, newly created resources may lag briefly behind read APIs due to eventual consistency.

Where supported, use `ClientToken` as the first line of defense. Automation still needs **locking per logical resource**, compare-and-swap/transactional state storage, or pipeline orchestration guaranteeing one writer per state. Tags and names help discovery and verification, never replacing locks or tokens.

## 4. API Throttling on Alibaba Cloud: Causes and Detection

**Throttling** is Alibaba Cloud limiting API call rates to protect service stability and fair sharing. It differs from **resource quotas** (such as running out of ECS vCPUs or IP allocations). Throttling can trigger even when your account has ample balance and resource quota.

Per ECS documentation updated June 2026:

- Limits vary by **API operation and region** and accumulate across the **Alibaba Cloud account**—calls from the console, RAM users, Terraform, and Ansible all count toward the shared limit.
- Throttling on one API does not necessarily throttle other APIs or the same API in another region.
- Some limits appear under **Quota Center → API Rate Limits**, though not all thresholds are published; never guess fixed QPS across every service.

| Signal | Common meaning | Required handling |
|---|---|---|
| HTTP 429 | Too many requests to an endpoint/service. | Slow down; inspect server headers if present; bounded retry. |
| Alibaba Cloud codes `Throttling`, `Throttling.Api`, `Throttling.User` | Caller or API rate cap exceeded per service policy. | Rate limit and back off per operation, account, and region; check Quota Center. |
| HTTP 500/502/503/504 | Potentially transient gateway or backend error. | Conditional retry with idempotency and bounded budget. |
| Timeout, I/O exception | Unclear whether server received/executed the call. | Keep the same token and reconcile; avoid blind non-idempotent retries. |
| `InvalidParameter`, `Forbidden`, `NoPermission` | Invalid inputs or missing authorization. | Halt and fix configuration/RAM; do not retry in loops. |
| `QuotaExceeded` / insufficient capacity | Resource quota limit or stock shortage. | Change design/region/instance type or request quota; do not hammer retries. |
| `IdempotentParameterMismatch` | Old token sent with altered parameters. | Halt and inspect operation journal; never rotate token casually. |

**Inspect both HTTP status codes and exact error codes.** Never treat every `4xx` as non-retryable: HTTP `429` signals backpressure. Conversely, never blindly retry `5xx` on side-effecting calls without idempotency or reconciliation.

### 4.1. Common Sources of QPS Spikes

Even a small IaC edit can trigger hundreds of API calls:

- Multiple `terraform plan`/`refresh` jobs running concurrently against the same service.
- Inventory scanners polling `DescribeInstances`, `DescribeVpcs`, and `ListStacks` across accounts continuously.
- Tight polling loops on ECS/ROS status, or polling all resources simultaneously.
- CI workflows retrying immediately on `429`, or workers sharing identical fixed delays.
- Excessive concurrency on create/update/delete batches.
- Stacked retries: SDK retries internally, wrapper retries around SDK, and outer orchestrator retries around wrapper ⇒ exponential call amplification.

If each of three layers retries 3 times **beyond the initial call**, one logical operation can emit up to $4^3 = 64$ requests in the worst case. Consolidate **retries at one controlled layer** or share a single overall retry budget.

## 5. Backoff, Jitter, Deadlines, and Rate Limiting

When throttled, retrying immediately worsens congestion. Systems need **two complementary control layers**:

1. **Pre-request rate limiting:** lowers the odds of hitting limits and shares budgets across workers hitting the same account/region/API.
2. **Post-failure backoff:** spaces retries out so the service can recover.

### 5.1. Exponential Backoff with Jitter

With base delay $b = 200\text{ ms}$ and cap $c = 20{,}000\text{ ms}$, the maximum delay before retry $k$ (starting at 1) is:

\[
d_k = \min(c,\ b \cdot 2^{k-1})
\]

To prevent workers from retrying in lockstep, apply **full jitter**:

\[
\operatorname{sleep}_k \sim \mathrm{Uniform}(0,d_k)
\]

Example with $b = 200\text{ ms}$:

| Retry attempt | Exponential ceiling | Full jitter range |
|---|---:|---:|
| 1 | 200 ms | 0–200 ms |
| 2 | 400 ms | 0–400 ms |
| 3 | 800 ms | 0–800 ms |
| 4 | 1,600 ms | 0–1,600 ms |
| 5 | 3,200 ms | 0–3,200 ms |
| 6 | 6,400 ms | 0–6,400 ms |
| 7 | 12,800 ms | 0–12,800 ms |
| 8+ | 20,000 ms | 0–20,000 ms |

These are **illustrative numbers**, not Alibaba Cloud quotas. Never wait indefinitely: enforce **max attempts**, **max elapsed time/deadline**, and failure policies when the budget expires.

Honor server-supplied hints when present, such as `Retry-After` or SDK-parsed rate headers. If the server asks to wait longer than your jittered sleep, respect the valid server delay within your overall deadline. Never assume every Alibaba Cloud API returns identical headers or units.

### 5.2. ECS Throttling and Rate-Limit Headers

Official **ECS API throttling** docs explain that limits apply per `(API operation, account, region)` tuple. Terraform, SDK scripts, and console calls to `DescribeInstances` share one bucket—explaining why an isolated pipeline can hit throttling despite low standalone volume.

For the **legacy Alibaba Cloud Java SDK** (`aliyun-java-sdk-core` **4.6.0+**), docs updated September 2026 describe policy-driven backoff. Enabling `enableAliyunThrottlingControl(true)` on supported APIs lets the SDK read response rate headers, compute **EqualJitter** delays, and temporarily gate calls during throttled windows. Documented headers include `X-RateLimit-User-API` and `X-RateLimit-User`, conveying remaining quota and window duration.

Notes:

- **Not every API supports** advanced throttling policies; check each API's *Quotas Info* first.
- This behavior belongs to the **legacy Java SDK and core version noted above**; never assume identical defaults in SDK V2.0, Terraform providers, or custom HTTP clients.
- Retry only appropriate transient failures and monitor failed calls even when SDK backoff is enabled.
- For APIs without rate headers, rely on client-side rate limiters and jittered backoff.

### 5.3. Retry Configuration Examples Across Both Java SDK Branches

**Example A — Legacy Alibaba Cloud Java SDK (core 4.6.0+):** per-request configuration fragment (excludes full client setup):

~~~java
// Illustrative configuration per aliyun-java-sdk-core >= 4.6.0 docs.
// Imports and concrete request types depend on the service SDK in use.
RetryPolicy policy = RetryPolicy.builder()
    .maxNumberOfRetries(3)
    .maxDelayTimeMillis(20_000)
    .enableAliyunThrottlingControl(true)
    .build();

request.setSysRetryPolicy(policy);
~~~

On APIs returning throttling headers, the SDK calculates **EqualJitter** delays from window metadata. Always inspect actual errors and check asynchronous resource state; retry policies never make a non-idempotent business action safe.

**Example B — Alibaba Cloud SDK V2.0 for Java (`RuntimeOptions`):** documents retrying network exceptions via runtime options:

~~~java
com.aliyun.teautil.models.RuntimeOptions runtimeOptions =
    new com.aliyun.teautil.models.RuntimeOptions();
runtimeOptions.autoretry = true;
runtimeOptions.maxAttempts = 3;

// Pass runtimeOptions into the corresponding ...WithOptions method
// on a client initialized with a credential provider.
~~~

**Important note:** `maxAttempts` in SDK V2.0 and `maxNumberOfRetries` in the legacy SDK **do not necessarily count identically** (total attempts vs. retries). Verify exact docs before setting retry budgets, and never stack independent retry layers blindly.

### 5.4. Rate Limiters and Concurrency Budgets

Multi-worker architectures should key limits across three dimensions:

~~~text
rate_key = <account-id> + <region-id> + <api-operation>
concurrency_key = <account-id> + <region-id> + <resource-kind>
logical_lock_key = <environment> + <resource-logical-id>
~~~

- **Token bucket / leaky bucket:** pace requests smoothly; consider separate read/write buckets and reserving headroom for incident-recovery queries.
- **Global concurrency:** cap simultaneous create/modify/delete calls rather than averaging QPS alone; share semaphores/queues across pipelines sharing an account.
- **Adaptive throttling:** slow down on repeated `429`/`Throttling` responses and ramp back up gradually—never spike immediately after one success.
- **Coalescing and caching:** share short-lived `Describe` results across consumers, and use pagination/batch APIs to reduce calls.
- **Scheduled polling:** pause before the first poll; for async operations, back off polling intervals per API recommendations instead of polling thousands of VMs every 100 ms.
- **Fairness:** partition rate budgets across workloads so low-priority batch jobs never starve urgent incident recovery.

If throttling persists after pacing and batching, check **Quota Center → API Rate Limits** and follow official limit-increase processes—only after eliminating wasteful calls.

## 6. Java 17 Pattern: Bounded Retries for Idempotency-Protected Requests

This **pure-Java** helper is independent of any specific Alibaba Cloud SDK version. In real apps, `callAlibabaApi` translates SDK exceptions into `ApiFailure`; **callers enable retries only when the operation is idempotency-protected** (e.g., via `ClientToken`) or purely read-only.

~~~java
import java.time.Duration;
import java.util.Set;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class CloudRetry {
    private static final int MAX_ATTEMPTS = 4; // Total calls including the first attempt.
    private static final long BASE_MS = 200;
    private static final long CAP_MS = 20_000;

    @FunctionalInterface
    public interface ApiCall<T> {
        T invoke() throws ApiFailure;
    }

    public static final class ApiFailure extends Exception {
        public final int httpStatus;
        public final String code;
        public final Long retryAfterMillis;
        public final String requestId;

        public ApiFailure(
                int httpStatus,
                String code,
                Long retryAfterMillis,
                String requestId) {
            super(code);
            this.httpStatus = httpStatus;
            this.code = code;
            this.retryAfterMillis = retryAfterMillis;
            this.requestId = requestId;
        }
    }

    private static boolean transientError(ApiFailure e) {
        if (e.httpStatus == 408 || e.httpStatus == 429
                || e.httpStatus == 500 || e.httpStatus == 502
                || e.httpStatus == 503 || e.httpStatus == 504) {
            return true;
        }
        return e.code != null && Set.of("Throttling", "Throttling.Api", "Throttling.User",
                "ServiceUnavailable", "InternalError", "NetworkTimeout")
                .contains(e.code);
    }

    public static <T> T execute(
            ApiCall<T> request,
            boolean safeToRetry,
            Duration deadline) throws ApiFailure, InterruptedException {

        if (!safeToRetry) {
            return request.invoke();
        }

        long expiresAtNanos =
                System.nanoTime() + deadline.toNanos();

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            if (System.nanoTime() >= expiresAtNanos) {
                throw new IllegalStateException("Operation deadline exhausted");
            }

            try {
                return request.invoke();
            } catch (ApiFailure error) {
                if (!transientError(error) || attempt == MAX_ATTEMPTS) {
                    throw error;
                }

                long maxDelay = Math.min(
                        CAP_MS, BASE_MS << Math.min(attempt - 1, 10));
                long jitter = ThreadLocalRandom.current()
                        .nextLong(maxDelay + 1);
                long serverDelay = error.retryAfterMillis == null
                        ? 0 : Math.max(0, error.retryAfterMillis);
                long delay = Math.max(jitter, serverDelay);

                long remaining = TimeUnit.NANOSECONDS.toMillis(
                        expiresAtNanos - System.nanoTime());
                if (remaining <= delay) {
                    throw error; // Remaining deadline insufficient for another retry.
                }
                Thread.sleep(delay);
            }
        }

        throw new IllegalStateException("Unreachable");
    }

    private CloudRetry() {}
}
~~~

Usage (pseudocode illustrating SDK adapter and persistent journal):

~~~java
// Token must be persisted in the operation journal BEFORE the first call.
// Request parameters remain fixed (aside from per-request signing fields).
String clientToken = operationJournal.loadOrCreateToken(operationId);

var created = CloudRetry.execute(
    () -> callAlibabaCreateInstanceWithToken(clientToken, fixedParams),
    true,                       // Only because this API supports ClientToken!
    Duration.ofSeconds(60));

operationJournal.recordInstanceId(operationId, created.instanceId());
waitForExpectedInstanceState(created.instanceId());
~~~

**Limitations of this pattern:**

1. This is an **illustrative utility**; `callAlibabaCreateInstanceWithToken` and `operationJournal` represent application components, not built-in Alibaba Cloud SDK methods.
2. The adapter must surface **ambiguous network errors**; for APIs without idempotency tokens, enter `UNCERTAIN` and reconcile before deciding whether to resubmit.
3. `deadline` bounds the retry loop only; production also needs **per-request connect/read timeouts**, SDK settings, and end-to-end deadlines.
4. On thread interruption, the method propagates `InterruptedException` so callers cancel cleanly—never swallow interrupts.
5. Do not let an outer orchestrator retry the whole function with a new token; the journal must survive restarts.
6. In async/reactive services, replace `Thread.sleep` with non-blocking schedulers and backpressure.
7. Add safe structured logging/tracing: operation ID, Alibaba Cloud request ID, error code, attempt count, and delay—**never** AccessKey Secrets or auth tokens.

This pattern underscores a key boundary: **bounded retries are necessary yet never guarantee final state**. Even after a success response, poll until the resource enters the desired operational state.

## 7. Reconciliation and Checkpoints: Crash-Resilient Automation

A *reconciler* continuously compares **desired state** against **observed state** and applies only the delta needed—the foundation of IaC engines and Kubernetes controllers.

~~~mermaid
flowchart TD
    A[Receive desired state + version] --> B[Read operation journal and logical lock]
    B --> C[Query resource state]
    C --> D{Desired state reached?}
    D -->|Yes| E[Record COMPLETED and release lock]
    D -->|No| F{Operation already in flight?}
    F -->|Yes| G[Wait / query job ID]
    F -->|No| H[Plan change]
    H --> I[Persist token + parameters hash]
    I --> J[Rate limit + call API]
    J --> K{Response}
    K -->|OK| G
    K -->|Throttling| L[Backoff + jitter + budget]
    K -->|Timeout / uncertain outcome| M[Reconcile and retry with same token if safe]
    L --> J
    M --> C
    G --> C
~~~

### 7.1. Minimal Operation Journal

Conceptual schema (not tied to a specific DB):

~~~yaml
operation_id: "shop-prod:ecs-worker-03:v17"
resource_key: "shop-prod/ecs-worker-03"
account: "<trusted-account-id>"
region: "cn-hangzhou"
api_operation: "RunInstances"
desired_version: "v17"
client_token: "d4911a60-6d13-42ba-9987-d9d1a5290d27"
parameters_sha256: "<canonical-request-hash>"
status: "UNCERTAIN"
instance_id: null
attempt_count: 2
last_error_code: "NetworkTimeout"
lease_owner: "pipeline-run-815"
lease_expires_at: "2026-11-29T08:15:00Z"
~~~

Persist `ClientToken`, `parameters_sha256`, and `operation_id` atomically prior to calling the API whenever possible. If the process crashes after calling the API but before saving the response, the restarted worker loads the exact same token. Never embed “current wall-clock time” as a business parameter that shifts inadvertently across retries.

**Journal concurrency note:** persistent storage must support conditional updates/transactions or reliable leases. An expired lease alone does not prove the prior worker stopped; to avoid **split brain**, pair fencing/version checks on commits with server-side API idempotency.

### 7.2. Reconciling After an Ambiguous Response

1. Load the journal record and prior operation's token.
2. If the resource ID is known, query it directly; otherwise check whether the API supports replaying the same token, querying an operation ID, or matching distinctive tags/metadata.
3. If the resource is still provisioning, wait. If it already matches desired state, mark success without creating another.
4. If the resource is temporarily invisible due to eventual consistency, wait and re-check over a sensible window. **Never treat an immediate `NotFound` as proof no resource was created.**
5. Resubmit only proven-safe requests keeping the exact `ClientToken` and parameters; halt in `UNCERTAIN` for human triage when verification is impossible.
6. If duplicates are ever found, verify resource owners and billing impact before deleting—never blindly delete assets that could belong to another workload.

### 7.3. Multi-Step Workflows Lack Cross-Service Transactions

Alibaba Cloud OpenAPI does not provide a distributed atomic transaction spanning ECS, VPC, OSS, RDS, and other services. Completing 4 of 5 steps cannot automatically roll back the earlier 4.

Use **state machines or controlled sagas/compensation**:

| Step | Desired state | If a later step fails |
|---|---|---|
| Create Security Group | Approved group and rules exist | Verify nothing else uses the group before considering deletion. |
| Create ECS | Exact instance count with standard tags, vSwitch, image | Do not carelessly retry creation; reuse ID/token and wait. |
| Attach tags | Instances carry owner/cost-center tags | Retry tag updates cleanly; never spawn a new VM. |
| Register backend | Instance sits in target pool | Re-check health checks and LB state; avoid duplicate registration. |
| Record completion | Journal marked `COMPLETED` with resource IDs | On crash, reconcile from cloud state and journal instead of rerunning everything. |

Avoid automatic deletion compensation on stateful or high-cost resources without explicit approval policies—dropping RDS, OSS, or ECS can be irreversible.

## 8. Converging to Desired State with ROS, Terraform, and CI/CD

Custom scripts must maintain their own journals, idempotency tokens, and state. Whenever infrastructure fits standard IaC, use **ROS or Terraform** to minimize custom orchestration code.

### 8.1. Alibaba Cloud Resource Orchestration Service (ROS)

ROS manages a **stack** of resources under one template. When templates or parameters change, ROS computes dependency-ordered updates. CI/CD pipelines should follow “**one managed stack, repeated reconciliations**” instead of spawning a newly named stack per run.

Minimal ROS YAML example:

~~~yaml
ROSTemplateFormatVersion: '2015-09-01'
Description: 'Managed security group for shop workers'
Parameters:
  VpcId:
    Type: String
Resources:
  WorkerSecurityGroup:
    Type: ALIYUN::ECS::SecurityGroup
    Properties:
      VpcId:
        Ref: VpcId
      SecurityGroupName: shop-worker-sg
Outputs:
  SecurityGroupId:
    Value:
      Fn::GetAtt:
        - WorkerSecurityGroup
        - SecurityGroupId
~~~

This assumes the VPC already exists; real deployments must pass a valid `VpcId` in the target region plus complete security rules and tags, with zero embedded AccessKeys. When the stack already exists, pipelines must **update/plan against the existing stack ID** rather than calling `CreateStack` again with a new token.

Mechanisms to leverage:

- **`ClientToken` on supported ROS APIs:** ROS docs note `CreateStack` can be retried with the same token and parameters to prevent duplicate stacks after timeouts; persist that token per stack creation instead of rotating it per retry.
- **Change sets:** preview additions, modifications, deletions, and replacements before execution, gating destructive updates on human review.
- **Drift detection:** detect live divergence from templates, remembering **only documented resource types and stack states are supported**. Read “no drift” strictly within supported coverage.
- **Events and resource lists:** on update failures, inspect stack events and individual resource states rather than assuming everything rolled back cleanly.
- **Stack policies / guardrails:** restrict updates/deletes on critical resources alongside organizational RBAC.
- **Cleanup:** verify deletion policies, snapshots, backups, and owners before deleting stateful stacks.

**Rollback caveat:** `UPDATE_FAILED` in ROS does not automatically mean “every resource reverted to its exact prior state.” Inspect stack events and published states. ROS change-set docs (updated September 2026) also note that executing one change set invalidates other change sets on that stack; failed updates require creating a new change set.

### 8.2. Terraform with the Alibaba Cloud Provider

Terraform tracks HCL-to-cloud mappings in **state**. Workflow idempotency relies on accurate state and **at most one active writer per state**.

Minimal HCL example:

~~~hcl
terraform {
  required_providers {
    alicloud = {
      source = "aliyun/alicloud"
    }
  }
}

variable "vpc_id" {
  type = string
}

provider "alicloud" {
  region = "cn-hangzhou"
}

resource "alicloud_security_group" "worker" {
  name   = "shop-worker-sg"
  vpc_id = var.vpc_id

  tags = {
    owner       = "platform-team"
    environment = "lab"
    managed_by  = "terraform"
  }
}
~~~

Never hardcode AccessKeys in HCL: use standard credential chains and **RAM roles/STS** for runners. Pin Terraform and provider versions per project standards and inspect plans after upgrades to catch semantic shifts.

**Recommended CI/CD flow:**

~~~text
1. Validate IaC and run policy/security scans.
2. Acquire deployment lock for environment + state.
3. Refresh/read observed state and inspect drift.
4. Generate plan with consistent inputs, region, and provider version.
5. Require review/approval for delete/replace or IAM/VPC edits.
6. Apply the exact approved plan with controlled parallelism.
7. Verify postconditions, publish resource IDs, and monitor costs.
8. Release lock in finally; archive state and evidence.
~~~

Illustrative commands once backend and permissions are configured:

~~~bash
terraform init
terraform validate
terraform plan -out=approved.tfplan -parallelism=4
terraform apply approved.tfplan
terraform plan -detailed-exitcode
~~~

The last command checks post-apply diffs: exit code **`0`** means no changes, **`2`** means pending changes exist, and **`1`** indicates an error. Scripts/CI must branch on all three rather than treating `2` as a failure. Saved plans can hold sensitive values even when masked in UI; store `approved.tfplan` securely and never commit it publicly.

**Practical notes:**

- Use a **remote backend with verified state locking** (encryption and tight read/write access); never assume all OSS setups or Terraform versions enforce identical locking out of the box.
- `-parallelism=4` caps concurrent graph nodes in one Terraform invocation, **not aggregate QPS** across multiple runners, consoles, or apps. Enforce environment- and API-level concurrency limits at scale.
- **State drift / state loss:** if resources live in the cloud yet vanished from state, never “just re-apply.” Investigate and **`import`/adopt** with owner approval where supported.
- **Partial apply:** on provider failure, inspect updated state, live resources, journals, and API errors—never delete state files “for a clean start.”
- **Credentials and policies:** keep runner RAM roles least-privilege and exclude secrets from CLI arguments and debug logs.

### 8.3. Never Let Multiple Pipelines Mutate the Same Resource Set

If two Merge Requests edit the Security Group in `shop-prod` simultaneously, both can plan against stale state and apply conflicting changes. Locking must protect **the entire critical section from trusted plan through apply** per tool and pipeline capabilities so stale plans are never applied.

Common patterns:

- **CI concurrency groups:** permit only one `apply` job per environment/state.
- **State locks:** rely on ROS/Terraform/backend locking with sensible timeouts and stuck-lock alerts.
- **Deployment queues:** serialize network, IAM, or database updates per project/account.
- **Optimistic version checks:** detect changed resource or desired-state versions and require re-planning.
- **Emergency changes:** record console hotfixes immediately and reconcile drift back into IaC afterward.

Never **force-unlock** without verifying the lock owner and confirming the old process terminated; a timed-out runner may still be issuing live API calls.

## 9. Testing Fault Tolerance and Idempotency

Before production rollout, build sandbox or unit tests injecting faults into a **mock API adapter**. Never deliberately trigger throttling on production accounts for testing.

### 9.1. Failure Matrix to Verify

| Scenario | How to simulate | Required postcondition |
|---|---|---|
| **Retry with same token** | First instance create succeeds on mock server, response dropped. | Retry keeps exact `ClientToken` and parameters; **one** instance exists. |
| **Parameter mismatch** | Same token, different `InstanceType`. | Halts with mismatch error; never silently swaps tokens inside old operation. |
| **Short-lived throttling** | Adapter returns `429`/`Throttling.User` 2–3 times then succeeds. | Jittered delays, bounded attempts, operation completes once. |
| **Sustained throttling** | All calls return `429`. | Stops cleanly at deadline/budget with diagnostic error; no infinite retries. |
| **Non-retryable errors** | Returns `InvalidParameter` or `Forbidden`. | Zero retries; surfaces actionable config/permission error. |
| **Lost journal state** | Runner crashes right after sending request, before saving response. | Restart reloads persisted token, reconciles, creates no duplicates. |
| **Two concurrent workers** | Workers A and B pick up the same `resource_key`. | Only one submits; the other waits or reads the result. |
| **Eventual consistency** | Create succeeds, yet `DescribeInstances` returns `NotFound` initially. | Waits/reconciles within budget; never spawns a second VM. |
| **Slow async provisioning** | API returns accepted, ECS not yet `Running`. | Does not treat accepted as ready; polls within separate timeout. |
| **Mid-workflow failure** | SG and ECS succeed, tagging fails. | Retries tagging per policy without re-running ECS creation. |
| **Expired credentials / lost rights** | SDK returns `Forbidden` or expired credentials. | No retry storm; refreshes STS cleanly or halts within boundary. |
| **Cost canary** | Request tries to spawn VMs exceeding lab budget. | Preflight/approval gate blocks prior to creation APIs. |

### 9.2. Example Operation Test Logic

Pseudocode asserting a logical request creates at most one resource:

~~~text
given:
  operation = "shop-prod/worker-3/version-17"
  persisted_client_token = "abc-123"
  cloud_mock = stateful_api()
  first_response = lost_after_server_commits

when:
  run_automation(operation)
  kill_worker_after_first_create()
  restart_worker()
  run_automation(operation)

then:
  cloud_mock.created_instances_count == 1
  journal.status == COMPLETED
  journal.client_token == "abc-123"
  count_distinct_client_tokens(operation) == 1
  request_attempts <= configured_budget
~~~

In real test suites, also assert **no duplicate billing records**, no expanded RAM scope, matching resource IDs after retries, and logged request IDs/error codes for tracing. Request count may exceed one while resource-creation side effects remain strictly one.

### 9.3. Evaluating Rate-Limiting Efficiency

Suppose an API allows $q = 10$ requests/second (purely illustrative—**not** an ECS default) and 100 workers each need 1 call. If a rate limiter paces traffic to 8 requests/second without excess bursts, minimum completion time is roughly $100 / 8 = 12.5$ seconds before latency and queuing.

**Trade-off:** lowering concurrency can lengthen best-case duration while eliminating retry storms, failed calls, and quota breaches. Optimize **successful end-to-end completion time**, not raw requests/second.

Key metrics to watch:

- `api_requests_total{service,operation,region,result}` and `api_throttled_total`.
- `api_retry_attempts_total`, `retry_delay_seconds`, and `retry_budget_exhausted_total`.
- `automation_inflight_operations`, `queue_depth`, and `operation_duration_seconds`.
- `journal_uncertain_operations`, `reconciliation_failures_total`, and `duplicate_resource_detected_total`.
- `resource_drift_detected_total`, plan vs. actual durations, tag-based costs, and budget alerts.

Never put `ClientToken`, sensitive raw resource IDs, or AccessKey Secrets into high-cardinality metric labels; log diagnostic identifiers securely with controlled retention.

## 10. Operations, Security, and Cost Control

Fault-tolerant code is trustworthy only alongside disciplined operations and blast-radius limits.

| Aspect | Control | Rationale |
|---|---|---|
| **RAM / Identity** | Pipeline RAM roles/STS scoped minimally by API, resource, and region. | Shrinks exposure if a runner or token leaks. |
| **Credentials** | Never hardcode AccessKeys in HCL, YAML, source, or logs; use secret managers. | Prevents repository, state, and artifact leaks. |
| **Network** | Allow only approved endpoints/regions; prefer private endpoints where supported. | Reduces cross-region mistakes and exposure. |
| **Change review** | Preview plans/change sets; require approvals for IAM, public access, delete/replace, DBs. | Stops accidental destructive edits. |
| **Backups** | Verify snapshots/backups and restore paths prior to data changes or deletes. | Retrying automation cannot restore deleted data. |
| **State** | Durable, backed-up, least-privilege, encrypted, locked state and journals. | Prevents lost mappings from spawning duplicates. |
| **Observability** | Trace/job IDs, API error codes, request IDs, throttling ratios, costs, drift. | Speeds root-cause analysis and rate tuning. |
| **Cost guardrails** | Cap VM counts, instance types, regions, owner/cost-center tags, and budgets. | Prevents buggy loops from racking up bills. |
| **Quota guardrails** | Alert on quotas and API limits; allocate global rate budgets. | Preserves headroom during peak deployments. |
| **Incident response** | Runbooks for `UNCERTAIN`, stuck state, sustained throttling, provider outages. | Ensures safe stops and evidence-backed recovery. |

**Throttling incident response:** determine whether throttling hits one operation or many APIs, check Quota Center, tally requests across all active runners, lower concurrency and stop runaway retries—only then consider limit increases. Never restart all failed pipelines simultaneously.

**Duplicate resource incident response:** freeze all pipelines targeting that resource key; snapshot journal/state, verify owners, account/region, and request IDs; before deleting duplicates, evaluate active billing and data-loss risks.

## 11. Lab: Timeout- and Throttling-Resilient ECS Worker & ROS Stack

**Context:** An Alibaba Cloud e-commerce platform needs `shop-worker` instances inside one VPC with Security Groups and tags. The pipeline must remain safe across reruns and API rate limits.

### Requirements

1. **Design desired state:** write a ROS stack or Terraform configuration for a Security Group and one lab ECS resource specifying approved region, network, tags, image, and budget.
2. **Classify APIs:** tabulate create, describe, modify, and delete calls, noting `ClientToken` support, postconditions, and retryable errors.
3. **Design journal:** model `operation_id`, `resource_key`, `ClientToken`, params hash, status, instance ID, and lease expiration, ensuring restarts reuse the original token.
4. **Handle timeouts:** simulate a dropped creation response after server commit; rerun the workflow and prove only one resource exists.
5. **Handle throttling:** mock sequential `Throttling.User` errors followed by success; implement exponential backoff with jitter, deadline, and retry metrics.
6. **Test concurrency:** point two workers at the same resource key; demonstrate locking/leases or IaC state locking prevents competing writes.
7. **Run plan/change set:** clearly present added/modified/deleted resources on desired-state updates; require approval for replace/destroy.
8. **Verify postconditions:** confirm resource type, tags, SG, and vSwitch match, check stack events/Terraform state, and leave zero `UNCERTAIN` operations.
9. **Monitor cost:** summarize resources, QPS, throttling, retries, and lab cost, deleting test resources once confirmed free of needed data.

### Pass Criteria

- Retrying after timeout **never creates a second ECS instance or ROS stack**; tokens stay stable per logical operation.
- Changing parameters with an existing token halts for investigation rather than rotating tokens to force success.
- Throttling subsides under proper pacing with zero infinite loops or budget overruns.
- `COMPLETED` is recorded only from **observed state**, never merely HTTP `200`.
- Two workers on the same target never cause split brain or overlapping mutations.
- Submission explains unsafe rollbacks, drift, and per-API idempotency limits.
- Includes log/metric evidence plus risk, cost, and safe-stop reporting.

## 12. Common Pitfalls

**“Adding retries makes it safe.”** Retries handle transient drops, yet a creation call processed by the server can still lose its response. You need idempotency tokens, persistent state, and reconciliation.

**“Generate a new UUID on every retry.”** For APIs using `ClientToken`, this defeats duplicate protection. Mint a new token only for a genuinely new intent after reconciling the prior operation.

**“Every error can be retried.”** `Forbidden`, `InvalidParameter`, and missing permissions will not heal in a few seconds; endless retries amplify load and hide root causes. Errors like `409`/`404` depend on resource state rather than generic retry rules.

**“Shorter sleeps increase throughput.”** Fixed sleeps across hundreds of synchronized workers worsen bursts on the exact same second. Shared rate limiting and jitter yield higher effective throughput.

**“A clean Terraform plan means zero drift.”** Accuracy depends on refresh behavior, state completeness, scope, read permissions, and provider schemas. In ROS, drift detection covers only documented resource types.

**“We have state, so we do not need locks.”** Two writers can still read stale state and overwrite each other. Protect state with locking, concurrency controls, and change reviews.

**“No need to reconcile after HTTP 200.”** For async cloud APIs, `200` often means accepted—not finished.

**“Raising QPS quotas is the primary fix.”** When excess traffic stems from tight polling, stacked retries, or redundant plans, higher quotas merely postpone outages.

## 13. Production Automation Design Checklist

- [ ] Desired state has a versioned, owned source of truth.
- [ ] Every resource uses a stable logical key; state and journals are protected and backed up.
- [ ] Every API call documents side effects, token/idempotency support, and postconditions.
- [ ] Tokens are generated **once before the first request** and preserved across retries of that operation.
- [ ] Ambiguous post-timeout responses and eventual consistency are explicitly reconciled.
- [ ] Retries target only service-appropriate transient errors with jittered backoff, max attempts, and deadlines.
- [ ] Combined retry budgets across SDK, wrappers, and orchestrators are bounded and understood.
- [ ] Rate limiting per account/region/API, concurrency caps, and workload fairness are enforced.
- [ ] CI enforces plans/change sets, destructive-action approvals, and concurrency locks.
- [ ] State/drift and costs are monitored; AccessKeys are never hardcoded.
- [ ] Logs capture operation IDs, API error codes, and request IDs without credentials or secrets.
- [ ] Tests cover lost responses, duplicate triggers, throttling, partial failures, worker restarts, and competing workers.
- [ ] Runbooks exist for `UNCERTAIN` operations and safe recovery.

## Official References

Cross-check these guides against your actual SDK/provider versions and live APIs:

1. [Alibaba Cloud ECS – How to ensure idempotence](https://www.alibabacloud.com/help/en/ecs/developer-reference/how-to-ensure-idempotence), updated 2026-04-10: `ClientToken`, parameter consistency on retries, and `IdempotentParameterMismatch`.
2. [Alibaba Cloud ECS – API call throttling](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-throttling), updated 2026-06-25: limits by operation/account/region, Quota Center, batching, and polling.
3. [Alibaba Cloud SDK – Advanced backoff mechanism based on the throttling policy](https://www.alibabacloud.com/help/en/sdk/developer-reference/advanced-backoff-mechanism-based-on-the-throttling-policy), updated 2026-09-09: legacy Java SDK 4.6.0+, EqualJitter, and rate headers.
4. [Alibaba Cloud SDK – Retry mechanism for Java SDK](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries-1), updated 2026-06-16: retry conditions, policy setup, and limits.
5. [Alibaba Cloud SDK V2.0 – Retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries), updated 2025-10-14: `RuntimeOptions`, `autoretry`, `maxAttempts`.
6. [Alibaba Cloud Java asynchronous SDK – Retry policy configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy), updated 2026-06-04: full jitter and 408/429/5xx conditions.
7. [Alibaba Cloud ROS – Ensure idempotence](https://www.alibabacloud.com/help/en/ros/developer-reference/ensure-idempotence): `CreateStack` and `ClientToken` to avoid duplicate stacks.
8. [Alibaba Cloud ROS – Update stack by using a change set](https://www.alibabacloud.com/help/en/ros/user-guide/create-a-change-set), updated 2026-08-26: previewing resource changes.
9. [Alibaba Cloud ROS – Execute a change set](https://www.alibabacloud.com/help/en/ros/user-guide/execute-a-change-set), updated 2026-09-07: execution behavior and update failure handling.
10. [Alibaba Cloud ROS – Detect drift on a stack](https://www.alibabacloud.com/help/en/ros/user-guide/detect-drift-on-a-stack), updated 2026-06-04: checking drift and supported resource types.
11. [Alibaba Cloud Cloud Control API – Troubleshooting](https://www.alibabacloud.com/help/en/cloud-control-api/support/troubleshooting): interpreting `Throttling`, `Throttling.Api`, `Throttling.User`, and condition errors.
12. [HashiCorp Terraform – Apply command](https://developer.hashicorp.com/terraform/cli/commands/apply): plan, apply, state locking, and execution options.
13. [HashiCorp Terraform – State](https://developer.hashicorp.com/terraform/language/state): mapping between configured resources and live infrastructure.
