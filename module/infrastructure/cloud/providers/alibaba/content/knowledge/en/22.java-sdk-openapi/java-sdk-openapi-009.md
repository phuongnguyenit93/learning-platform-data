# Idempotency Tokens and Handling Unknown Request Outcomes with Alibaba Cloud Java SDK/OpenAPI

A Spring Boot application managing infrastructure on Alibaba Cloud calls **ECS RunInstances** to create a virtual machine. Alibaba Cloud receives and processes the request, yet right before the response reaches the application, the TCP connection drops. The Java SDK sees a **read timeout**, leaving operators unsure whether the ECS instance was created and already accruing charges. If the application immediately submits a new request with identical parameters but a **new `ClientToken`**, it may create **two virtual machines**. If it marks the request FAILED and drops it, the created VM can become an **orphan resource**.

An **idempotency token** solves part of this problem: the same logical operation is retried with the **same token and the same parameters** so the service can recognize repeated requests. Still, a token **does not automatically make every OpenAPI operation execute exactly once forever**, does not replace checking actual resource state, and does not create an atomic transaction across your application, Alibaba Cloud, and your database.

This lesson belongs to the **SDK and OpenAPI for Java** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Learners build and operate Spring Boot applications on ECS/ACK using the Java SDK to manage VPC, ECS, OSS, RAM, databases, and service integrations while practicing **safety, resilience, cost visibility, and traceability**. The focus is on **`ClientToken` for supported APIs, unknown outcomes after timeouts, retry policies, state machines, and reconciliation**.

> **Reference baseline: 29/11/2026.** This lesson focuses on **Alibaba Cloud Java SDK V2 (Darabonba/Tea)** with examples such as **ECS `RunInstances` and VPC `CreateVpc`**. Every OpenAPI has its own parameters, idempotency scope, error codes, quotas, timeouts, and states; **never assume every API supports `ClientToken`**. IDs, accounts, regions, roles, and costs shown are examples, not existing resources. Actions that **create, purchase, modify, or delete real resources** must only run in an approved, budgeted lab account.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **request attempt**, **logical operation**, **`ClientToken`**, **`RequestId`**, **resource ID**, **signature nonce**, and **business idempotency key**.
2. Explain why timeouts, TCP resets, HTTP 500/503, or SDK exceptions **do not always prove the server-side operation failed**.
3. Check whether an API **supports `ClientToken`** and verify its guarantee boundaries in that API's documentation.
4. Understand the rule of **preserving `ClientToken` + semantic parameters**, the **`IdempotentParameterMismatch`** error, and how to handle in-flight prior requests.
5. Safely use **Java SDK V2**, `DefaultCredentialProvider`, ECS request builders, **`RuntimeOptions`**, `TeaException`, and `TeaUnretryableException`.
6. Design a **durable operation ledger** in RDS with states `REQUESTED`, `IN_FLIGHT`, `UNKNOWN`, `ACKNOWLEDGED`, `SUCCEEDED`, `FAILED`, and `RECONCILE_REQUIRED`.
7. Build an **observe → retry safely or reconcile → verify convergence** workflow rather than blind retries or speculative resource deletion.
8. Distinguish **OpenAPI accepting a request** from an asynchronous resource actually reaching **`Ready`/`Running`**.
9. Build a **Spring Boot idempotent API endpoint/outbox worker** with concurrency limits, retry budgets, auditing, IAM, and cost tracking.
10. Test **lost responses, concurrent duplicates, parameter drift, delayed completion, insufficient capacity, and token reuse** in labs/mocks prior to production.

## 2. Origins of Unknown Request Outcomes

### 2.1 Typical Sequence of Events

~~~mermaid
sequenceDiagram
  participant App as Spring Boot / SDK V2
  participant Net as Network / proxy
  participant API as Alibaba Cloud OpenAPI
  participant CP as ECS control plane
  App->>Net: RunInstances(token=T1)
  Net->>API: HTTPS request T1
  API->>CP: Accept provision job
  CP-->>API: Instance IDs prepared
  API--xNet: HTTP response lost
  Note over App: TeaUnretryableException / read timeout
  Note over API,CP: Operation may have been accepted
  App->>App: Mark outcome UNKNOWN
  App->>API: Reconcile or retry same T1 + same parameters
~~~

**The local observation** is that the SDK never received a response. **The cloud outcome** may be that the request was accepted, is still running, already created resources, or truly never arrived. These two perspectives must be bridged through **idempotent retries and resource state reads**.

### 2.2 Where Failures Happen and What Can Be Known

| Failure point | SDK observation | What the cloud might have done | Safe action |
| --- | --- | --- | --- |
| Local failure before building request | `ValidateException` / invalid input | No call sent if verified before dispatch | Fix input, preserve operation record; do not blindly retry |
| DNS/connect failure before handshake | Connect error | Usually did not reach API; do not assert absolutely if multi-hop proxies/retries exist | Inspect logs/attempts; preserve token |
| Network loss after request left host | Timeout/reset | API may have received, processed, and created resources | Mark `UNKNOWN`, keep token, reconcile |
| API returns 200/2xx and resource IDs | Response received | API accepted or started processing | Persist IDs then poll status; do not assert `Ready` yet |
| API returns HTTP 500/503 | Server error | May have failed before or after side effects | Per API docs, safe retry with same token |
| API returns 429 / Throttling | Rate limit | API-dependent; avoid hammering | Backoff, retry budget, keep token |
| API returns 400 `InvalidParameter` | Invalid input | Retrying identical params is usually pointless | Fix input after evaluating the logical operation |
| API returns `IdempotentParameterMismatch` | Old token, different parameters | Earlier request already used that token | **Stop and investigate**; never casually swap tokens |
| API returns request still processing | Request token in progress | Earlier attempt has not finished | Wait/backoff, check status; do not change token |
| Instance IDs already returned | ECS creation accepted | Instances may still be `Pending`/`Starting` | `DescribeInstanceStatus`/`DescribeInstances` |

Error codes and HTTP statuses **vary by service and operation**. For example, VPC `CreateVpc` lists **`TOKEN_PROCESSING`** in its error table; ECS uses **`IdempotentParameterMismatch`** across many APIs. Never write a blanket `if` covering all 4xx responses as if they meant the same business state.

### 2.3 Three Distinct States

- **Transport success:** a response was received from the API endpoint.
- **Operation accepted:** OpenAPI validated parameters/quotas and accepted the request, potentially returning a `RequestId` and resource IDs.
- **Business resource ready:** the resource is completely provisioned, reached the desired state, and satisfies postconditions.

**HTTP 200 does not mean ECS `Running` or VPC `Created`.** Per [ECS RunInstances](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runinstances) (10/2026) and [VPC CreateVpc](https://www.alibabacloud.com/help/en/vpc/developer-reference/api-vpc-2016-04-28-createvpc) (07/2026), both perform **asynchronous processing**. After receiving resource IDs, invoke the corresponding `Describe` API to confirm state.

## 3. Idempotency: One Logical Operation Across Multiple Attempts

### 3.1 Easily Confused Identifiers

| Identifier | Who generates it? | Purpose | Scope and lifetime |
| --- | --- | --- | --- |
| **Business operation ID** | Spring Boot/backend | One business intent such as creating an environment | Persists in DB per business retention policy |
| **`ClientToken`** | Client, before calling API | Prevent duplicate processing on supported APIs | Governed **per individual API** |
| **`RequestId`** | Alibaba Cloud API | Trace a single attempt/response | May differ across resends |
| **`SignatureNonce`** | RPC/SDK request signing | Prevent replay at the auth layer | Must change on every HTTP attempt |
| **Resource ID** | Cloud service | Specific resource: instance ID, `VpcId` | Sometimes obtained only from response or reconciliation |
| **Trace ID** | App/OTel | Link spans/logs across retries | Does not replace `ClientToken` |
| **Job/Order ID** | Cloud API per operation | Track a task or order | Not always the final resource ID |

**Never use `RequestId` as your `ClientToken` across retries.** `RequestId` comes back from the server and may be absent entirely on timeouts. **`SignatureNonce`** must change on each HTTP request for signing, while **`ClientToken`** remains fixed for the same logical operation.

### 3.2 Mental Model

~~~text
Logical operation:
  operationId = provision-stage-order-1001
  intended action = ECS.RunInstances
  intended parameters = frozen specification S1
  clientToken = stable token T1

Attempt 1:
  token T1 + spec S1 + new signature nonce N1
  → read timeout

Attempt 2:
  token T1 + spec S1 + new signature nonce N2
  → existing operation/result observed

New independent logical operation:
  operationId = provision-stage-order-1002
  token T2 (not T1)
~~~

**`ClientToken` should be issued and persisted before the first dispatch.** If a worker crashes and generates a different UUID on restart, the same business request can spawn an extra resource even while the app believes it is retrying.

### 3.3 Idempotent Retry Is Not an "Undo" Command

Documentation [ECS How to ensure idempotence](https://www.alibabacloud.com/help/en/ecs/developer-reference/how-to-ensure-idempotence), updated 10/04/2026, confirms:

- ECS `ClientToken` is a **case-sensitive string** of up to **64 ASCII characters**.
- Given the same token and **identical remaining parameters**, ECS can return the original result without launching a new instance.
- Same token with altered parameters can return **`IdempotentParameterMismatch`**.
- RPC retries require a **new `SignatureNonce`, `Timestamp`, and `Signature`**; the SDK generates signatures while the application keeps the logical `ClientToken`.
- If a request failed due to **insufficient capacity** and did not execute, initiating **a new operation** after addressing capacity may use a new token—provided you first confirm no prior resource/order exists.

**Never copy ECS's 64-ASCII rule, mismatch error name, or retention window verbatim onto OSS, RAM, RDS, SMS, RocketMQ, or APIs lacking `ClientToken`.** Before using any API, verify the operation reference and its **`ClientToken`** parameter documentation.

### 3.4 Token Scope Depends on the API

An implementation may scope tokens by **account, region, API/action, resource, or deduplication window**. Exact scope and retention are defined by each service; **never assume global cloud-wide uniqueness or permanent lifetime**. Applications must enforce uniqueness internally, such as a unique key:

~~~text
(tenantId, businessOperationId, actionType, targetRegion)
~~~

This is an application DB key, **not the official specification of server `ClientToken` scope**. Verify server rules in API references, and never reuse an old token for a different operation simply because you purged old logs.

## 4. APIs With and Without `ClientToken`

### 4.1 Published Examples Supporting `ClientToken`

| Service/API | Meaning | Postconditions to verify |
| --- | --- | --- |
| **ECS `RunInstances`** | Create one or more ECS instances | Instance IDs, `Pending` → `Running`/failed |
| **ECS `CreateDisk`** | Create ESSD/disk | Disk ID, status, ownership |
| **ECS `CreateSnapshot`** | Take snapshot | Snapshot ID, progress/availability |
| **ECS `CreateSecurityGroup`** | Create SG | SG ID and membership/rules |
| **ECS `DeleteInstances`** | Delete ECS instances | Resource released, billing, and dependencies |
| **VPC `CreateVpc`** | Create VPC | `VpcId`, `Creating` → `Created` |
| **ECS `RenewInstance`** | Renew instance | Order ID, payment/billing state |

These examples come from ECS/VPC references (2026) and **do not imply every other list/create/delete operation has a token**. Even tokenized APIs carry **distinct postconditions**. Deletion operations, for example, require checking whether **the resource is actually gone**, not just receiving an "accepted" response.

### 4.2 When an API Does Not Publish `ClientToken`

Do not arbitrarily inject a `ClientToken` field into an OpenAPI model hoping the server deduplicates it. For APIs lacking an idempotency contract:

1. Classify the action: **read-only, set desired state, append, create, delete, or charge/payment**.
2. Use a **business operation ledger** so two workers never submit simultaneously.
3. Use a **natural unique key** or resource tags/names only if the server enforces atomic uniqueness.
4. After a timeout, **query/reconcile** via read APIs and audit logs.
5. If outcomes remain ambiguous and side effects are irreversible, require **manual review**—never retry blindly.
6. If duplicates could occur, define a cleanup procedure with ownership verification and approval.

**Resource names or Tags are not cloud API idempotency tokens** unless the API documentation explicitly guarantees uniqueness/atomicity. Two concurrent create calls can spawn two distinct resources sharing the same Name/Tag.

### 4.3 Finding the `ClientToken` Field Properly

In **Alibaba Cloud OpenAPI Explorer**, select Product → API operation → Request parameters:

- Check **`ClientToken`**, data type, max length, case sensitivity, and required/optional status.
- Read the **Operation description, error codes, concurrency quotas, and asynchronous behavior**.
- Read the documented handling for **same token + same params** and **same token + different params**.
- Identify the API for **Describe/List resource or operation history**.
- Generate Java SDK V2 samples for your exact **API version** and region rather than copying SDK packages from another product.

**The API version documentation and generated SDK artifact** are the authoritative contract—more accurate than any generic snippet in a tutorial.

## 5. Why `ClientToken` Must Never Be Generated Inside a Retry Loop

~~~java
// WRONG: each attempt sends a different ClientToken.
for (int attempt = 0; attempt < 3; attempt++) {
    String token = java.util.UUID.randomUUID().toString();
    // client.runInstances(request.withClientToken(token)) ...
}
~~~

Suppose attempt 1 created an ECS instance before the response dropped. Attempt 2 sends a new token, which the cloud treats as **an independent creation**, producing duplicates and extra charges.

~~~java
// BETTER: token is allocated once and persisted durably.
String clientToken = operationRepository.loadOrCreateToken(operationId);
for (int attempt = 0; attempt < maxAttempts; attempt++) {
    // Reuse exact clientToken and immutable request specification.
    // SDK re-signs each HTTP attempt with a fresh nonce/timestamp.
}
~~~

`loadOrCreateToken` here is an **application abstraction**; implement it with a **durable RDS transaction** or an atomic compare-and-insert store. Storing the token only in JVM memory loses it on Pod restart and still risks duplicates.

## 6. Java SDK V2: Credentials, Generated Client, and Timeouts

### 6.1 Dependencies

Java SDK V2 uses OpenAPI-generated **product SDKs** and **Tea/Darabonba** models. For ECS API version `2014-05-26`, documentation dated 10/04/2026 specifies the Maven artifact:

~~~xml
<!-- Excerpt from pom.xml: pin versions per SDK Center and security review. -->
<dependencies>
  <dependency>
    <groupId>com.aliyun</groupId>
    <artifactId>ecs20140526</artifactId>
    <version>5.3.0</version>
  </dependency>
  <dependency>
    <groupId>com.aliyun</groupId>
    <artifactId>credentials-java</artifactId>
    <version>YOUR_APPROVED_COMPATIBLE_VERSION</version>
  </dependency>
</dependencies>
~~~

This is a **snippet**, not a directly buildable POM because the credentials version placeholder must be filled in. SDK Center may offer newer patches; **never pull `latest` dynamically** in production. See [ECS Java SDK V2 example](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java) and [Java SDK V2 common dependencies](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/).

### 6.2 Using the Default Credential Chain

~~~java
import com.aliyun.ecs20140526.Client;
import com.aliyun.teaopenapi.models.Config;

public final class AlibabaEcsClientFactory {
    public static Client newClient() throws Exception {
        // Default credential provider chain.
        // On ECS/ACK prefer supported RAM role / STS mechanisms.
        com.aliyun.credentials.Client credentials =
            new com.aliyun.credentials.Client();
        Config config = new Config()
            .setCredential(credentials)
            .setRegionId("ap-southeast-1")
            .setEndpoint("ecs.ap-southeast-1.aliyuncs.com");
        return new Client(config);
    }
}
~~~

**Never embed AccessKey ID/Secrets in source code, images, workflow inputs, or Git.** The default credential chain resolves multiple mechanisms depending on environment; ensure it resolves an approved **instance RAM role / STS / Workload Identity** rather than silently picking up a developer's long-lived secret. See [Java SDK FAQ – default credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq) (10/2026).

The Java SDK V2 **`Client` can be reused across threads**—never construct `new Client()` per request without good reason. Manage client lifecycle, HTTP connection pooling, timeouts, thread safety, and credential rotation according to SDK version. See [Integrate Java SDK V2](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-integrated-sdk) (09/2026).

### 6.3 `RuntimeOptions` and Precedence

~~~java
import com.aliyun.teautil.models.RuntimeOptions;

RuntimeOptions runtime = new RuntimeOptions();
runtime.connectTimeout = 3000;  // Milliseconds: TCP/TLS connect phase.
runtime.readTimeout = 8000;     // Milliseconds: response wait.
runtime.autoretry = false;      // Example: application coordinates its own retries.
// Enable auto retry only when requests have proper idempotency protection.
// runtime.autoretry = true;
// runtime.maxAttempts = 3;
~~~

Per [Java SDK V2 retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries) (10/2025), **auto-retry is disabled by default**; when enabled without specifying a limit, docs mention **up to three retries**, though you should verify **`maxAttempts`** in your exact SDK and instrument physical attempts separately. **`RuntimeOptions`** overrides client `Config` defaults. Per [Java SDK V2 timeout mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/timeout-configuration), default connect timeout is **5,000 ms** and read timeout is **10,000 ms**; `RuntimeOptions` has highest precedence.

### 6.4 Timeouts Are Not Operation Deadlines

- **Connect timeout:** waiting to establish TCP/TLS; does not prove whether an adapter/proxy already forwarded a call in multi-layer setups.
- **Read timeout:** response did not arrive in time; the request **may already have been processed**.
- **Client business deadline:** total time budget covering API attempts, retries, backoff, and reconciliation for a logical operation—**not merely** `connectTimeout + readTimeout`.
- **Provisioning deadline:** expected duration until ECS `Running` or VPC `Created`; usually **much longer** than one HTTP request timeout.

If ECS provisioning takes 90 seconds while client `readTimeout` is 8 seconds, **do not raise `readTimeout` to 2 minutes expecting ambiguity to vanish**. Receive resource IDs or recover via token, then **poll `Describe`** under a bounded deadline.

## 7. Java SDK V2: `RunInstances` with `ClientToken`

### 7.1 Request Builder

~~~java
import com.aliyun.ecs20140526.Client;
import com.aliyun.ecs20140526.models.RunInstancesRequest;
import com.aliyun.ecs20140526.models.RunInstancesResponse;
import com.aliyun.teautil.models.RuntimeOptions;

public final class EcsProvisionGateway {
    private final Client ecs;

    public EcsProvisionGateway(Client ecs) {
        this.ecs = ecs;
    }

    public RunInstancesResponse submitOneInstance(
            String token,
            String imageId,
            String instanceType,
            String vSwitchId,
            String securityGroupId) throws Exception {

        // Token was already persisted before calling this method.
        RunInstancesRequest request = new RunInstancesRequest()
            .setRegionId("ap-southeast-1")
            .setImageId(imageId)
            .setInstanceType(instanceType)
            .setVSwitchId(vSwitchId)
            .setSecurityGroupId(securityGroupId)
            .setAmount(1)
            .setInstanceChargeType("PostPaid")
            .setClientToken(token);

        RuntimeOptions runtime = new RuntimeOptions();
        runtime.connectTimeout = 3000;
        runtime.readTimeout = 8000;
        runtime.autoretry = false;

        // CREATING AN ECS INSTANCE MAY INCUR CHARGES.
        // Only invoke on an authorized lab account and region.
        return ecs.runInstancesWithOptions(request, runtime);
    }
}
~~~

**Fields to replace** include `imageId`, `instanceType`, `vSwitchId`, `securityGroupId`, billing/spot configuration, tags, and region-specific requirements. This example demonstrates a **pay-as-you-go** ECS instance that **may incur charges if executed**; never run it by default in unit tests. Match the product SDK to the exact API version, and ensure RAM grants **`ecs:RunInstances`** plus dependent permissions listed in the operation docs. See [RunInstances API reference](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runinstances).

### 7.2 Reading the Response Properly

~~~java
RunInstancesResponse response = gateway.submitOneInstance(
    persistedToken, imageId, instanceType, vSwitchId, sgId);

// V2 generated responses expose a typed body. Extract required fields
// from response.body and immediately update the persisted operation record.
System.out.println(response.body.toMap()); // Print only in redacted lab tests.

// Production:
// 1. Persist ECS InstanceIdSet/RequestId + operationId in RDS.
// 2. Mark ACKNOWLEDGED, DO NOT mark RUNNING yet.
// 3. Poll DescribeInstanceStatus / DescribeInstances until desired state.
~~~

Depending on generated SDK version, response body accessors may vary. Use **OpenAPI Explorer / SDK Center generated models** to map `InstanceIdSets`/`RequestId` safely; never parse JSON via regex, and never log full responses if they include sensitive metadata.

### 7.3 `DryRun` Does Not Create Instances

**ECS `RunInstances`** supports **`DryRun=true`** to validate a request. Per the API reference, when `DryRun` checks pass, it returns **`DryRunOperation`** as an intentional error and **creates no instances**. `DryRun` is great for verifying RAM, limits, and parameters, yet:

- **`DryRunOperation` is not runtime success for creating an ECS instance**.
- Not every API supports `DryRun`; verify in the reference.
- `DryRun` does not guarantee capacity remains available during actual execution later.
- Never update the operation ledger state to indicate a resource was created.

~~~java
RunInstancesRequest dryRunRequest = new RunInstancesRequest()
    .setRegionId("ap-southeast-1")
    .setImageId("IMAGE_ID_PLACEHOLDER")
    .setInstanceType("INSTANCE_TYPE_PLACEHOLDER")
    .setVSwitchId("VSWITCH_ID_PLACEHOLDER")
    .setSecurityGroupId("SG_ID_PLACEHOLDER")
    .setAmount(1)
    .setClientToken("lab-dryrun-001")
    .setDryRun(true);

// In lab: call ecs.runInstancesWithOptions(dryRunRequest, runtime),
// check TeaException.code == DryRunOperation for validation pass.
// Do not call the real API if placeholders have not been replaced.
~~~

## 8. Java SDK V2 Exception Classification

### 8.1 Two Crucial Exception Types

Documentation [Java SDK V2 Exception handling](https://www.alibabacloud.com/help/en/sdk/developer-reference/exception-handling), updated 04/06/2026:

| Exception | Description | Action |
| --- | --- | --- |
| **`TeaException`** | Server returned an OpenAPI/business error; carries **code, message, data** | Classify by operation and error code |
| **`TeaUnretryableException`** | Network-related failure after retry policy exhausted | Mark `UNKNOWN` if request may have reached server; reconcile |
| **`ValidateException`** | SDK input validation failure | Fix request/fields; do not treat as accepted if verified unsent |
| Other exceptions | Config, credentials, serialization, runtime | Investigate before retrying to avoid orphaned side effects |

**Do not infer from the name `TeaUnretryableException` that the API cannot be retried safely.** The class name reflects SDK transport/retry state, whereas **whether resending is safe** depends on `ClientToken`/idempotency guarantees and reconciliation results.

### 8.2 Error Classification by Client Error Code

~~~java
import com.aliyun.tea.TeaException;
import com.aliyun.tea.TeaUnretryableException;

public final class OpenApiFailureClassifier {
    enum Decision {
        UNKNOWN_RECONCILE,
        WAIT_SAME_TOKEN,
        REJECT_INVALID,
        INVESTIGATE_TOKEN_MISMATCH,
        REVIEW_AUTH,
        REVIEW_CAPACITY,
        INVESTIGATE
    }

    public static Decision fromTeaException(TeaException ex) {
        String code = ex.getCode();
        if (code == null) return Decision.INVESTIGATE;
        switch (code) {
            case "IdempotentParameterMismatch":
                return Decision.INVESTIGATE_TOKEN_MISMATCH;
            case "IdempotentProcessing":
            case "TOKEN_PROCESSING":
                return Decision.WAIT_SAME_TOKEN;
            case "InvalidParameter":
                return Decision.REJECT_INVALID;
            case "Forbidden":
            case "NoPermission":
                return Decision.REVIEW_AUTH;
            case "InsufficientResource":
                return Decision.REVIEW_CAPACITY;
            case "InternalError":
            case "ServiceUnavailable":
                return Decision.UNKNOWN_RECONCILE;
            default:
                return Decision.INVESTIGATE;
        }
    }

    public static Decision fromNetworkFailure(
            TeaUnretryableException ex) {
        return Decision.UNKNOWN_RECONCILE;
    }
}
~~~

**This is an illustrative policy classifier, not an exhaustive Alibaba Cloud error-code table.** Error codes (especially capacity/permission codes) vary across ECS, VPC, and individual APIs, and HTTP status alone is insufficient. Production policies must inspect each **operation's error code list**; unknown codes must be **quarantined/investigated**, never retried with a different token.

### 8.3 Do Not Print Full Exception Request Details

`TeaUnretryableException` exposes **`getLastRequest()`** for debugging, which can contain **headers, endpoints, queries/bodies, and sensitive metadata**. Never write the raw object into SLS or issue trackers; log only controlled fields: **`operationId`, action, region, `ClientToken` fingerprint, error class, code, and `RequestId` if present**, alongside the time window.

### 8.4 `RequestId` Does Not Replace the Response Outcome

If `TeaException` carries a `RequestId`, look it up via **OpenAPI Diagnostics** and Alibaba Cloud Support. When network failures lack a `RequestId`, supply **`ClientToken` fingerprint + timestamp + account/region/action + SDK version + `traceId`**—never conclude the request never reached the server. `RequestId` can vary between attempts; never use it as the business deduplication key.

## 9. Retry Policy: When to Retry Automatically vs. Reconcile

### 9.1 Decision Matrix

| Operation | Failure | Recommended decision |
| --- | --- | --- |
| GET `DescribeInstances` | Timeout / 503 | Bounded retry, backoff, deadline |
| ECS `RunInstances` with `ClientToken` | Read timeout | Keep token/spec, reconcile or retry same token |
| ECS `RunInstances` with `ClientToken` | 500/503 | Bounded retry with same token or query state |
| ECS `RunInstances` | `IdempotentParameterMismatch` | STOP, inspect persisted payload; never change token |
| VPC `CreateVpc` | `TOKEN_PROCESSING` | Wait/backoff/poll; do not generate a new token |
| Create API without `ClientToken` | Read timeout | `UNKNOWN` + query/audit/manual review; no blind retry |
| `DeleteInstances` with `ClientToken` | Read timeout | Reconcile resource/termination state; avoid assuming completion |
| Billable payment/renewal | API timeout | Inspect order/billing state and idempotency semantics before retrying |
| Any write | Validation 400 | Fix input in a new logical operation only if prior action is terminal/verified |
| Any API | 401/403 | Fix RAM/STS/region/endpoint; do not spam retries |

### 9.2 End-to-End Retry Budget

~~~text
Business operation budget: 120 seconds
  - Attempt 1: API call timeout 8s
  - Observe/read state: 2s
  - Backoff: random 0.5-2s
  - Attempt 2: same token + same spec, 8s max
  - Observe again
  - Poll async status every 2-5s with jitter
  - If still unresolved at deadline: RECONCILE_REQUIRED

No need to burn the entire budget on permanent failures.
Never retry infinitely just because the server keeps returning 503.
~~~

**Planning example only**; 120 seconds is not an ECS SLA, and real provisioning can take longer. Your business API can return **`202 Accepted` + `operationId`** early and let workers reconcile after the HTTP client disconnects.

### 9.3 SDK Retries and Application Retries Can Multiply

~~~text
SDK:        auto retry maxAttempts=3
App worker: outer retry loop 4 times
Queue:      redelivers job 3 times due to lost ACK

If every layer retries independently:
  up to 3 × 4 × 3 = 36 API attempts
  for 1 logical operation.
~~~

These numbers show **an illustrative worst case**, and not all SDK versions interpret `maxAttempts` identically. A safer policy is to **disable SDK auto-retry on side-effecting creates/writes lacking protection**, assign **a single retry owner** driven by the durable operation ledger, or enable bounded SDK retries only once **`ClientToken` + immutable spec** are persisted and actual attempt counts are monitored.

### 9.4 Backoff and Throttling

~~~text
attempt 1: immediately
attempt 2: after ~500 ms + jitter
attempt 3: after ~1000 ms + jitter
attempt 4: after ~2000 ms + jitter
cap:      overall retry/deadline budget
~~~

When an API returns **Throttling/429**, reduce concurrency and honor `Retry-After` if returned by the operation. Never ramp up ECS creation requests when capacity or quotas are exhausted. When an API lacks client token support, the conservative rule is **never retry writes after an ambiguous response** without trustworthy reconciliation.

## 10. Operation Ledger: Source of Truth for OpenAPI Intent

**`ClientToken` must outlive the Java process.** Web APIs with multiple Pods, outbox workers, and schedulers can receive identical business requests from client retries, gateway timeouts, or MQ redeliveries. Never use **`ConcurrentHashMap`**, local caches, or non-durable Redis keys as the authoritative deduplication store for billable resources.

### 10.1 State Machine for a Logical Operation

~~~mermaid
stateDiagram-v2
  [*] --> REQUESTED: Persist token + frozen spec
  REQUESTED --> IN_FLIGHT: Worker acquires lease
  IN_FLIGHT --> ACKNOWLEDGED: OpenAPI returned resource IDs
  IN_FLIGHT --> UNKNOWN: Transport failure or ambiguous 5xx
  IN_FLIGHT --> FAILED: Verified permanent rejection
  UNKNOWN --> ACKNOWLEDGED: Same-token replay yields response
  UNKNOWN --> RECONCILE_REQUIRED: Deadline / no positive evidence
  RECONCILE_REQUIRED --> ACKNOWLEDGED: Resource IDs found
  RECONCILE_REQUIRED --> FAILED: Confirmed no side effect
  ACKNOWLEDGED --> SUCCEEDED: Desired resource state verified
  ACKNOWLEDGED --> RECONCILE_REQUIRED: Async creation failure
  FAILED --> [*]
  SUCCEEDED --> [*]
~~~

**`UNKNOWN` is a first-class business state**, not a sub-flag under `FAILED`. Workers must recover state across restarts, and operators must recognize that the request **may have created a resource and incurred billing**.

### 10.2 State Table

| State | What is known | Permitted actions | Forbidden actions |
| --- | --- | --- | --- |
| `REQUESTED` | Intent + token/spec persisted | Worker sends first attempt | Generating a new token for the same intent |
| `IN_FLIGHT` | Worker holds lease and is dispatching | Track attempt, honor deadline | Another worker minting a new token |
| `UNKNOWN` | No definitive response received | Reconcile, same-token retry if supported | Marking `FAILED` immediately |
| `ACKNOWLEDGED` | API accepted / resource IDs returned | Persist IDs, `Describe`/poll | Returning business `READY` before verification |
| `RECONCILE_REQUIRED` | Insufficient evidence so far | Scheduled query, review/escalation | Automatically creating a replacement resource |
| `SUCCEEDED` | Postconditions verified | Return result, release lock/clean metadata | Re-running creation |
| `FAILED` | Permanent failure proven or approved | Return error, start new operation if needed | Speculatively deleting unverified resources |

**A retryable error is a property of an attempt**, not necessarily a terminal state of the logical operation.

### 10.3 MySQL Schema on RDS

~~~sql
-- Run only on lab RDS MySQL.
CREATE TABLE cloud_api_operations_demo (
  id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  account_id VARCHAR(32) NOT NULL,
  business_operation_id VARCHAR(128) NOT NULL,
  action_name VARCHAR(128) NOT NULL,
  region_id VARCHAR(64) NOT NULL,
  client_token VARCHAR(64) COLLATE utf8mb4_bin NOT NULL,
  spec_sha256 CHAR(64) NOT NULL,
  request_spec_json JSON NOT NULL,
  status VARCHAR(32) NOT NULL,
  resource_ids_json JSON NULL,
  provider_request_id VARCHAR(128) NULL,
  attempt_count INT NOT NULL DEFAULT 0,
  next_retry_at TIMESTAMP(6) NULL,
  lease_owner VARCHAR(128) NULL,
  lease_until TIMESTAMP(6) NULL,
  fencing_version BIGINT NOT NULL DEFAULT 0,
  last_error_code VARCHAR(128) NULL,
  last_error_summary VARCHAR(512) NULL,
  created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
    ON UPDATE CURRENT_TIMESTAMP(6),
  UNIQUE KEY uq_business_intent (tenant_id, business_operation_id),
  UNIQUE KEY uq_client_token (client_token),
  KEY idx_status_retry (status, next_retry_at),
  KEY idx_lease (lease_until)
);
~~~

This is a **learning schema**, omitting partitioning, history/retention archival tables, multi-tenant row-level security, or enum check constraints. **`account_id`** locks the immutable target account; **`utf8mb4_bin`** ensures case-sensitive token comparison matching ECS `ClientToken`. **`request_spec_json`** must exclude secrets, passwords, or sensitive user data—storing only a **canonical request specification** sufficient to replay identical signed parameters. **`client_token`** acts as a secret-like correlation identifier and requires access control and masking if logged.

### 10.4 Why `request_spec_sha256` Is Needed

Two requests sharing an operation ID but carrying different parameters (`imageId`, `instanceType`, `VSwitchId`, region, amount, tags, billing mode) must be blocked **in RDS before ever reaching the Cloud API**.

~~~text
Operation ID: deploy-stage-1001
Original spec:
  region=ap-southeast-1
  image=img-v1
  instanceType=ecs.g6.large
  amount=1
  billing=PostPaid

Retry with same operation ID but image=img-v2:
  Hash mismatch → HTTP 409 Conflict
  NO new ClientToken
  NO new OpenAPI attempt
~~~

Build **canonical JSON** with a versioned serializer and deterministic key sorting; hash **account, action, region, and all semantic parameters** to prevent target drift across attempts. Never hash arbitrarily ordered JSON strings. If server-side defaults change over time, **explicitly materialize key defaults** upon receiving the intent so retries stay consistent. A hash **does not replace storing the immutable spec**, nor should a raw hash serve directly as `ClientToken` without verifying length, encoding, collision, and privacy constraints.

### 10.5 Atomic First-Create and Duplicate Requests

~~~text
BEGIN TRANSACTION
  INSERT tenant_id + operation_id + action + region
         + UUID clientToken + canonicalSpec + hash
  ON CONFLICT:
     SELECT original row FOR UPDATE
     if original.specHash != incoming.specHash:
         reject 409 mismatch
     else:
         return existing operationId and state
COMMIT

Only the worker with a valid lease can dispatch.
~~~

MySQL lacks PostgreSQL's `ON CONFLICT` syntax; the block above is **algorithmic pseudocode**. Implement it using `INSERT` handling duplicate-key exceptions followed by `SELECT ... FOR UPDATE` comparison, or reviewed `UPSERT` semantics. **Never overwrite token/spec on duplicate.** Concurrent threads must converge on **one row and one `ClientToken`**.

## 11. Leases, Fencing, and Multiple Workers

### 11.1 Never Hold a DB Transaction Open Across an HTTP Call

Anti-pattern:

~~~text
BEGIN TRANSACTION
 SELECT operation FOR UPDATE
 CALL Alibaba Cloud OpenAPI (may take 8 seconds or timeout)
 UPDATE row
COMMIT
~~~

This holds row locks and DB connections across slow network calls, causing lock contention and cascading failures.

**Better design:**

1. In a brief transaction, **claim a lease** recording owner, `lease_until`, and an incremented `fencing_version`.
2. Commit and release DB locks before invoking the API.
3. Call OpenAPI with the **persisted token + frozen spec**—never mint another UUID.
4. When recording the outcome, run a conditional update **`WHERE fencing_version = claimedVersion`** so a stalled worker cannot overwrite a newer worker's result.
5. If a lease expires after a crash, another worker **claims the same operation/token** and executes recovery/reconciliation.

### 11.2 Lease Expiration While the Request Is Still on the Wire

~~~mermaid
sequenceDiagram
  participant A as Worker A
  participant DB as RDS Ledger
  participant API as ECS OpenAPI
  participant B as Worker B
  A->>DB: Claim lease v7 / token T1
  A->>API: RunInstances(T1, spec S1)
  Note over A: Network hangs
  B->>DB: Lease expired; claim v8 (same T1/S1)
  B->>API: Reconcile or retry(T1, S1)
  API-->>B: Existing operation response
  B->>DB: Commit result WHERE fence=v8
  API-->>A: Late response
  A->>DB: UPDATE WHERE fence=v7
  Note over DB: Reject stale update
~~~

**Fencing protects RDS state transitions**, not canceling an HTTP request that already left Worker A. To avoid duplicate cloud resources, both A and B must use the **same `ClientToken`** on an idempotent API. If the API lacks tokens, **do not let lease takeover fire another create** after `UNKNOWN`; takeover must query or trigger manual reconciliation.

### 11.3 Parallel Callers from API Gateway

Suppose a client clicks Create repeatedly and 10 HTTP requests hit 10 Pods. No Pod may invent its own UUID:

~~~text
POST /environments with Idempotency-Key: env-request-1001
  → unique (tenant, businessOperationId)
  → first request inserts operation row with UUID T1
  → other requests read row and return same operationId/status
  → exactly one active lease worker dispatches T1
~~~

**Responses** to duplicate requests should return the same **`operationId`** rather than queuing 10 jobs; if parameters differ for the same idempotency key, return **`409 Conflict`** at the application API rather than waiting for ECS to reject a mismatch.

### 11.4 Never Use a TTL Shorter Than Execution Lifetime

If business operation/ledger rows are purged after 10 minutes while ECS creation takes 30 minutes, a client retry at minute 11 could allocate a brand-new token. **Business ledger retention** must span **client retries, worker recovery, async provisioning, delayed callbacks, billing reconciliation, and audits**; never delete rows early based on assumed cloud token expiration.

## 12. Reconciliation: Knowing Less Than What the Cloud Already Did

### 12.1 Order of Evidence

1. **Durable operation ledger:** are token, spec, action, and region intact?
2. **Saved responses or resource IDs anywhere:** traces, RDS, approved logs?
3. **Same-token, same-spec retry**, if supported by the operation and within the guarantee window—may return the prior response.
4. **Describe/List resources** by ID or initial correlation tags if attached at creation.
5. **Cloud resource lifecycle / ActionTrail / OpenAPI Diagnostics** to inspect creation events and `RequestId` if present.
6. **Cloud Billing / resource inventory** to uncover unattributed billable resources.
7. If evidence remains inconclusive, keep **`RECONCILE_REQUIRED`**, escalate, and perform manual review.

Never treat **"not found in a single `Describe` call"** as proof that nothing was created—**eventual consistency**, resource zoning, missing RAM permissions, pagination, tag/filter mismatches, or pre-Ready states can hide existing resources.

### 12.2 Polling Asynchronous State With a Deadline

~~~text
After RunInstances accepted:
  received instance IDs: [i-demo-001]
  operation status = ACKNOWLEDGED

Every 2-5 seconds with jitter:
  DescribeInstanceStatus/DescribeInstances(region, instance IDs)
    Pending/Starting → wait and retry READ
    Running → record SUCCEEDED after all postconditions
    terminal creation failure → record FAILED or review
    not found → retry READ within consistency/creation window
    permission denied → fix RAM; do not create another ECS

After deadline:
  RECONCILE_REQUIRED, not "definitely not created".
~~~

**Instance `Running`** is not always sufficient to mark a business operation finished: you may also require **cloud-init, security group/ENI attachment, OS agent registration, application health, and owner tags**. Document postconditions explicitly in the contract.

### 12.3 VPC `CreateVpc`: `Creating` / `Created` States

Per [VPC CreateVpc API](https://www.alibabacloud.com/help/en/vpc/developer-reference/api-vpc-2016-04-28-createvpc) (17/07/2026), `CreateVpc` returns **`VpcId`** while the cloud task runs asynchronously. Check **`DescribeVpcAttribute`**:

~~~text
CreateVpc(T1)
  ├─ VpcId returned → ACKNOWLEDGED
  ├─ DescribeVpcAttribute:
  │    Creating → still in progress
  │    Created  → desired state reached
  │    error / unexpected → investigate
  └─ No VpcId because HTTP read timeout:
       retry same ClientToken/spec if supported
       or reconcile by approved resource inventory
~~~

For `CreateVpc`, **if `ClientToken` is omitted**, documentation notes the server may use **each API call's `RequestId`** as the token; since `RequestId` changes across attempts, it **provides no stable deduplication across retries**. Clients should always supply an explicit stable token. The `CreateVpc` error table also includes **`TOKEN_PROCESSING`**; on that error, wait per guidance rather than generating a new token to bypass it.

### 12.4 When Neither Resource ID Nor Token Is Available

If the application invoked a write API **without `ClientToken`**, lost the response, and lacks an identifier:

- Halt automated create retries.
- Query inventory using the time window, owner tags, name, and parameter signature.
- Compare against pre-incident resource inventory, API diagnostics, and ActionTrail.
- If multiple matching resources exist, **never guess which one belongs to the operation** without solid evidence.
- Escalate to an operator to review billing and tag ownership metadata where possible.
- Redesign the workflow to **reserve a unique application-level ID** prior to dispatch next time.

**Never mark `FAILED` merely because an immediate lookup found no resource.** Especially for **security group rules, quota updates, renewals, or payments**, duplicate side effects do not always look like "two resources with matching names."

## 13. API Response Success Differs from Postconditions

### 13.1 HTTP Status and Operation State

~~~mermaid
flowchart TD
  A["Submit API request token T1"] --> B{"Response received?"}
  B -->|No| U["UNKNOWN: retry same token / reconcile"]
  B -->|Definitive error| ERR["Classify product error"]
  B -->|2xx accepted| C["ACKNOWLEDGED + persist IDs"]
  C --> D{"Describe desired resource state"}
  D -->|Pending/Creating| W["Wait with bounded backoff"]
  W --> D
  D -->|Running/Created + postconditions| S["SUCCEEDED"]
  D -->|Terminal failure| F["FAILED or MANUAL_REVIEW"]
  D -->|Deadline / ambiguous| R["RECONCILE_REQUIRED"]
  U --> D
~~~

### 13.2 Why Seeing Resources Is Still Not Enough

Consider ECS `RunInstances` with **`Amount=3, MinAmount=2`**: depending on inventory, the API may provision fewer than `Amount` instances when `MinAmount` allows it, per the API reference. Never mark an operation as **having created all 3** just because the API returned HTTP 200; compare **returned instance ID count, desired count, statuses, and business contract**.

### 13.3 Rules Across Create, Update, and Delete

| Action | Postcondition | When HTTP outcome is `UNKNOWN` |
| --- | --- | --- |
| Create ECS | Expected count/type/zone and `Running` | Query IDs, tags, and instance inventory |
| Create VPC | `VpcId` exists and `Created` | `DescribeVpcAttribute` |
| Modify security group | Rule reaches desired state on port/source | `DescribeSecurityGroupAttribute`, verify effective rules |
| Delete ECS | Instance released, no longer running/billed per state | `DescribeInstances`/history + billing |
| Renew ECS | Order/billing entitlement updated | Query instance subscription/renewal orders |
| `CreateSnapshot` | Snapshot exists and is usable | `DescribeSnapshots`/progress |
| Custom application webhook | Downstream recorded `operationId` | Backend status/audit and idempotency ledger |

**Request acceptance must declare clear postconditions.** Treating every `200` as "Completed" can let provisioning workflows declare success before a VPC/vSwitch/ENI is ready, breaking downstream steps.

## 14. Putting It Together: Retry + Polling + Concurrency

### 14.1 Worker Algorithm

~~~text
process(operationId):
  op = db.load(operationId)
  assert immutable clientToken, action, region, requestSpec

  if op.status in [SUCCEEDED, FAILED]:
      return stored result

  claim lease/fencing; if another worker owns lease: return

  if op.resourceIds known:
      perform read-only reconciliation by IDs
      verify postconditions and update state
      return

  if op.status == UNKNOWN or RECONCILE_REQUIRED:
      look for resource via supported read APIs/audit
      if found: persist IDs, verify postconditions
      else if operation supports ClientToken:
          consider same-token/same-spec retry within policy
      else:
          queue manual review; do not blindly create
      return

  if op.status == REQUESTED:
      send one API attempt with persisted ClientToken and exact requestSpec
      on response:
          persist returned IDs and RequestId; mark ACKNOWLEDGED
      on network failure / ambiguous 5xx:
          mark UNKNOWN; schedule reconcile
      on definite permanent rejection:
          mark FAILED with evidence
~~~

### 14.2 Two Rules to Never Lose Track of Resources

**Before calling OpenAPI:** commit the operation row, token, and immutable specification. **As soon as a response arrives:** persist resource IDs and `RequestId` in a short transaction before ACKing the queue message or HTTP worker. If a crash occurs after API success but before IDs are persisted, a same-token retry or reconciliation recovers them.

### 14.3 Why Concurrency Must Be Bounded

If 1,000 workers simultaneously transition to `UNKNOWN` and retry every second, the system triggers **429 throttling, retry storms, and elevated tail latency**. Enforce:

- Worker concurrency caps aligned with region/action/account quotas.
- Exponential backoff + jitter while **counting every attempt**.
- Retry budgets and token deduplication per logical operation.
- Jittered scheduled polling with a maximum observation window.
- A **circuit/open gate** during Alibaba Cloud API outages so new creates are paused.
- Independent resource/billing inventory reconciliation.

Never share **one global lock across all operations**, which bottlenecks an entire region; partition rate limits by account/region/action while serializing each individual logical operation.

## 15. Spring Boot API for Asynchronous Provisioning

### 15.1 Never Hold HTTP Clients Waiting for Cloud Provisioning

An environment management API typically exposes a contract like:

~~~http
POST /api/v1/environments HTTP/1.1
Content-Type: application/json
Idempotency-Key: env-create-20261129-1001
Authorization: Bearer <CLIENT_ACCESS_TOKEN>

{
  "environmentName": "staging-orders",
  "region": "ap-southeast-1",
  "instanceType": "ecs.g6.large",
  "imageId": "IMAGE_ID_PLACEHOLDER"
}
~~~

**The application must verify tenant/user auth, quotas, budgets, and creation policies before accepting the request.** Never hand raw operator `ecs:RunInstances` permissions directly to browsers. Return **`202 Accepted`** with a status URL:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/operations/op-demo-1001

{
  "operationId": "op-demo-1001",
  "status": "REQUESTED",
  "statusUrl": "/api/v1/operations/op-demo-1001"
}
~~~

This is a **Spring Boot-defined API**, not an Alibaba ECS OpenAPI response. **`202`** means the platform durably accepted responsibility for processing—it does not promise the ECS instance is `Running`. Clients poll status via `GET`:

~~~http
GET /api/v1/operations/op-demo-1001 HTTP/1.1
Authorization: Bearer <CLIENT_ACCESS_TOKEN>
~~~

~~~json
{
  "operationId": "op-demo-1001",
  "status": "UNKNOWN",
  "message": "Cloud API outcome is being reconciled",
  "retryAfterSeconds": 5,
  "resourceIds": [],
  "updatedAt": "2026-11-29T06:00:00Z"
}
~~~

Never return `ClientToken`, RAM credentials, full cloud error stacks, or serialized secrets to end users; expose a safe status/category telling the caller the request is **still undetermined**, instructing them to wait instead of clicking Create again.

### 15.2 Illustrative Controller With a Service Abstraction

~~~java
// Spring Boot skeleton illustrating API contract; real business service/repository
// must be implemented and tested for transactions and concurrency.
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import java.net.URI;

@RestController
@RequestMapping("/api/v1")
public class ProvisionController {
    private final ProvisionService service;

    public ProvisionController(ProvisionService service) {
        this.service = service;
    }

    @PostMapping("/environments")
    public ResponseEntity<OperationView> create(
        @RequestHeader("Idempotency-Key") String key,
        @RequestBody ProvisionSpec input) {

        // Tenant identity must come from authenticated SecurityContext,
        // never from an unchecked JSON field.
        String tenant = service.authenticatedTenant();
        OperationView op = service.createOrReturnExisting(
            tenant, key, input);
        return ResponseEntity.accepted()
            .location(URI.create("/api/v1/operations/" + op.operationId()))
            .body(op);
    }

    @GetMapping("/operations/{id}")
    public OperationView status(@PathVariable String id) {
        return service.getForAuthenticatedTenant(id);
    }

    public record ProvisionSpec(
        String environmentName, String region,
        String instanceType, String imageId) {}

    public record OperationView(
        String operationId, String status,
        String message) {}

    interface ProvisionService {
        String authenticatedTenant();
        OperationView createOrReturnExisting(
            String tenant, String key, ProvisionSpec spec);
        OperationView getForAuthenticatedTenant(String operationId);
    }
}
~~~

**Important:** Spring Security auth, request validation, permissions, quotas, spec canonicalization, RDS transactions, and worker dispatch **are omitted from this skeleton** and must be implemented. When the same `Idempotency-Key` is reused with a different spec, the service should return **`409 Conflict`** and **never fire a new request**.

### 15.3 Transaction + Message Boundary

~~~mermaid
sequenceDiagram
  participant U as Client
  participant API as Spring Boot API
  participant DB as RDS
  participant W as Worker
  participant C as ECS OpenAPI
  U->>API: POST with Idempotency-Key
  API->>DB: BEGIN + insert operation/token/spec + outbox
  DB-->>API: Commit
  API-->>U: 202 + operationId
  W->>DB: Claim operation lease
  W->>C: RunInstances(stable token T1)
  C--xW: Response lost
  W->>DB: Mark UNKNOWN + backoff
  U->>API: GET operation status
  API->>DB: Read UNKNOWN
  API-->>U: 202/200 status UNKNOWN, not FAILED
  W->>C: Reconcile / retry T1 same spec
  C-->>W: Existing IDs
  W->>DB: Store IDs + ACKNOWLEDGED
  W->>C: Describe instance until Running
  W->>DB: SUCCEEDED after verified postconditions
~~~

A **transactional outbox** helps when the API persists an operation and wakes workers via ApsaraMQ/RocketMQ. The RDS transaction stores both the operation row and the outbox event atomically, and a relay publishes after commit. Brokers may redeliver messages, but every worker loads the same `operationId`/token and acquires lease/fencing so no second logical dispatch occurs.

### 15.4 Mapping `UNKNOWN` to User-Facing Responses

| Internal operation | Suggested HTTP status contract | Client action |
| --- | --- | --- |
| `REQUESTED`/`IN_FLIGHT` | `202 Accepted` | Poll with backoff |
| `UNKNOWN`/`RECONCILE_REQUIRED` | `202` or `200` per status endpoint contract | Do not submit a new create request |
| `ACKNOWLEDGED` | `202` | Wait for resource readiness |
| `SUCCEEDED` | `200 OK` | Inspect authorized resource IDs |
| Definitive `FAILED` | `4xx`/`5xx` or status payload per contract | Fix root cause, start a new operation if permitted |
| `PARAMETER_CONFLICT` | `409 Conflict` | Keep original intent or issue a new key for a distinct request |

**A status endpoint may return HTTP 200 on `GET` even when the internal status is `FAILED`**, because the status fetch itself succeeded at the transport level. What matters is a **clear JSON business status**—never confuse HTTP 200 on a status poll with operation `SUCCEEDED`.

## 16. Handling APIs Without `ClientToken` and Irreversible Operations

### 16.1 High-Risk Operation Group

- SMS/email APIs may deliver a real message with no reliable way to query recipient-side outcome.
- Payment or renewal order APIs may post a financial charge even when the HTTP call times out.
- Policy or security group APIs may apply changes without returning confirmation to the caller.
- Resource creation APIs with **non-unique names** can duplicate resources on retry.
- Deletion APIs carry irreversible data loss, particularly for disks/storage.

**Never leave SDK auto-retry enabled on writes by default** without verifying deduplication support. Built-in SDK retries improve transport resilience, yet the application remains responsible for evaluating business safety first.

### 16.2 Rely on Natural Keys Only When Enforced Server-Side

If an API accepts a `ResourceName` while allowing duplicate names, querying by name after a timeout cannot prove which resource came from which request. Only when an API accepts a **caller-provided external ID guarded by a server-side unique constraint** does that act as a reliable idempotency key. **Tags and Names are correlation clues**, not atomic uniqueness guarantees.

### 16.3 Aging Operations and Manual Review

~~~text
State UNKNOWN, 30 minutes after request:
  - no definitive API response
  - no reliable ClientToken
  - inventory finds one resource with similar name/tag
  - resource may belong to another user/workflow

Decision:
  RECONCILE_REQUIRED
  - do not delete or claim unknown resource automatically
  - do not replay create blindly
  - send evidence to owner
  - trace request logs / billing / ActionTrail
~~~

Manual review costs operator time, yet it is far safer than accidentally creating or deleting live production resources.

### 16.4 Wrapping Non-Idempotent APIs in a Controlled Workflow

When forced to invoke an API lacking `ClientToken`:

1. **Preflight:** verify resource state, permissions, and budget.
2. **Persist intent:** store the operation ledger row and immutable parameters.
3. **Single dispatch:** acquire an exclusive worker lease and record attempt metadata.
4. **Postflight:** run read-only `Describe`/`List`/audit checks to confirm postconditions.
5. **Unknown handling:** never replay the write if the outcome cannot be proven.
6. **Compensate:** delete or roll back only once ownership is confirmed and approved.
7. **Long-term design:** switch to an API supporting idempotency or a server-enforced domain unique key if the product offers one.

## 17. Security: Tokens Do Not Replace RAM or Request Signing

### 17.1 Separating Two Distinct Concerns

**`ClientToken`** detects duplicate requests; it **grants no permission** to launch ECS instances, proves nothing about caller identity, and is not a signature. **RAM roles/STS/credentials** handle authentication and authorization, while **TLS + request signing** protect OpenAPI communication. A caller lacking **`ecs:RunInstances`** is still rejected even with a valid token.

### 17.2 RAM Least Privilege

| Actor | Required permissions | Permissions to withhold |
| --- | --- | --- |
| Spring API frontend | RDS access / queue publish matching schema | Direct browser-triggered cloud RAM mutations |
| Provision worker | `ecs:RunInstances`/`Describe` and API-documented dependencies | Broad `*FullAccess` across cloud services |
| Reconciliation worker | `Describe`/`List`/Diagnostics for scoped account/region | `Create`/`Delete` when read-only suffices |
| Human approver | Read intent/status, approve resource spend | Raw AccessKey secrets or broad RAM admin |
| Auditor | Read-only operation ledger, ActionTrail, billing inventory | Mutating tokens/specs or deleting resources |
| Cleanup operator | Specific approved deletes per runbook/ticket | `Delete *` across all regions |

Some **create actions require wildcard resource scope or dependent permissions** because the target resource does not exist before creation; avoid inventing overly restrictive invalid ARNs that cause `Forbidden` failures. Validate policies with the **RAM policy simulator, condition keys, resource groups, tags, approval gates**, and each operation's authorization reference. See [ECS RunInstances RAM authorization](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runinstances).

### 17.3 Credentials on ECS, ACK, and FC

- **ECS:** prefer **instance RAM roles** with short-lived STS credentials; keep long-lived AccessKeys out of environment variables and images.
- **ACK:** use workload identity / RAM Roles for Service Accounts where supported in your cluster/region rather than giving every Pod an admin role.
- **Function Compute:** bind a dedicated function execution role scoped to the required cloud APIs.
- **Local dev:** use the credential provider chain and org-approved STS/profiles; never commit local profiles.
- **CI/CD:** use short-lived federation/STS where possible and audit who triggers provisioning.

**Never log raw `Authorization` headers, AccessKey ID/Secrets, `SecurityToken` values, request signatures, or STS credentials.** Business tokens can be logged as **hashes/fingerprints** for correlation; when filing support tickets, share **`RequestId` and sanitized metadata**.

### 17.4 Token Formatting and Predictability

UUID v4 generated via **`SecureRandom`** in the JDK is a common choice for ECS unique tokens (36 ASCII characters). **`ClientToken` need not serve as an auth secret**, yet you should still avoid putting order names containing PII or usernames inside the token. Avoid bare timestamps, which collide across concurrent Pods.

~~~java
import java.util.UUID;

String clientToken = UUID.randomUUID().toString();
// Example: 123e4567-e89b-12d3-a456-426655440000
// Persist before first call, never regenerate on retry.
~~~

For tokens reused after crashes, **durable DB transactions matter far more than the UUID generator**; an unpersisted token vanishes on Pod restart.

### 17.5 Never Leak `RequestId` or `ClientToken` Unchecked to Public Clients

Even when `ClientToken` is not an auth secret, internal identifiers can leak topology or allow enumeration. Separate **user-facing `operationId`** from **provider tokens**, enforce tenant authorization on `GET status`, and enforce TTL/retention controls. Tenant A must never inspect Tenant B's operations by guessing an `operationId`.

## 18. Logs, Tracing, and Metrics for `UNKNOWN` Request Outcomes

### 18.1 Structured Log Event Example

~~~json
{
  "timestamp": "2026-11-29T06:40:00Z",
  "service": "cloud-provision-worker",
  "operationId": "op-demo-1001",
  "action": "ECS.RunInstances",
  "region": "ap-southeast-1",
  "clientTokenFingerprint": "sha256-prefix-demo",
  "specHashFingerprint": "hash-prefix-demo",
  "attempt": 2,
  "sdkVersion": "ecs20140526-5.3.0",
  "providerRequestId": null,
  "errorClass": "TeaUnretryableException",
  "outcome": "UNKNOWN",
  "nextAction": "RECONCILE",
  "traceId": "trace-demo-001"
}
~~~

**Never write full credentials or request bodies** into logs. Keep exact `RequestId` values when available for support alongside **masked account ID, action, region, UTC timestamp, and error code**. Network failures may produce attempts lacking server-side spans; an application-level `operationId` ties them together.

### 18.2 Minimum Metrics

| Metric | Meaning | Suggested alert |
| --- | --- | --- |
| **`cloud_api_requests_total`** | API attempts by action/status/error class | Unexpected spike in throttling/errors |
| **`cloud_api_unknown_total`** | Outcomes transitioning to `UNKNOWN` | Surge during network instability |
| **`cloud_api_unknown_age_seconds`** | Age of oldest `UNKNOWN` operation | Exceeds reconciliation SLO |
| **`cloud_api_retries_total`** | Actual retries emitted | Retry amplification |
| **`cloud_api_idempotency_mismatch_total`** | Parameter drift with existing token | **Immediate alert**—severe bug risk |
| **`cloud_api_token_reuse_conflict_total`** | Two business ops colliding on one token | **Immediate alert**—uniqueness violation |
| **`cloud_api_operations_by_state`** | Count grouped by `REQUESTED`/`IN_FLIGHT`/... | Stuck operations, lease expirations |
| **`cloud_api_provision_seconds`** | API submit → desired resource `Ready` | p95/p99 SLO |
| **`cloud_api_orphan_resources`** | Inventory items with no ledger owner | Resource leak / unbilled drift |
| **`cloud_api_reconciliation_actions_total`** | Query/replay/manual recovery actions | Recovery volume and cost |
| **`cloud_api_billing_unattributed`** | Billable resources unmapped to operations | Escalate |

These names are **application custom metrics** (Micrometer/OpenTelemetry), **not built-in ARMS/CloudMonitor metrics**. Never attach raw `ClientToken`, resource ID, or business operation ID as Prometheus labels; **high cardinality** inflates storage cost and query pressure.

### 18.3 Investigation Timeline

~~~text
10:00:00.000 RDS operation row created, token T1/spec S1
10:00:00.005 Worker claimed lease, attempt=1
10:00:00.035 HTTP request sent
10:00:08.035 Read timeout → UNKNOWN
10:00:10.500 Read-only inventory query temporarily empty
10:00:13.200 Same-token retry returns instance ID i-demo-001
10:00:13.250 ACKNOWLEDGED persisted
10:00:53.000 DescribeInstances reports Running
10:00:55.000 App-level postconditions PASS → SUCCEEDED
~~~

**Illustrative timeline only**, not ECS SLA guarantees. Never take an empty inventory lookup at 10:00:10 as proof that the operation failed.

### 18.4 Connecting ARMS, SLS, and ActionTrail

- **ARMS/OTel:** client spans per ECS API call, duration, exception class, and per-attempt trace links.
- **Simple Log Service (SLS):** structured logs keyed by `operationId`, region, action, and token fingerprint.
- **ActionTrail:** audits API events recorded for supported services/regions; account for ingestion delay.
- **CloudMonitor:** quota, instance health, and billing-related metrics where available.
- **Billing Center:** reconciles provisioned resources against actual charges across ECS, VPC, EIP, OSS, and RDS.

Never equate **a missing ActionTrail event** with zero side effects; ingestion lag, retention, action coverage, and read permissions can limit audit visibility.

## 19. Cost of Retries and Orphan Resources

### 19.1 Duplicate Provisioning Is a Financial Bug, Not Just Logic

Suppose a request spawns **3 ECS instances**; the SDK hits a read timeout, and the worker generates a new token and issues another `Amount=3` call. If both execute, **6 ECS instances** run simultaneously, doubling spend. **`ClientToken` reduces this risk without eliminating the need for quota and billing controls.**

~~~text
Illustrative example, not a price quote:
  3 ECS × $0.20 USD/hour × 24 hours = $14.40 USD/day

Duplicate request adds 3 more ECS:
  3 ECS × $0.20 USD/hour × 24 hours = $14.40 USD/day extra

Over 30 days assuming continuous runtime:
  $14.40 × 30 = $432 USD in wasted ECS compute

Excluding disks, EIPs, outbound traffic, snapshots,
images, monitoring, and associated services.
~~~

The **$0.20/hour unit price is an illustrative assumption**, not a real ECS SKU rate. Consult the Alibaba Cloud Pricing Calculator by **region, instance family, charge type, spot/subscription, disks, EIP, and usage**.

### 19.2 TCO of a Logical Operation

~~~text
Operation TCO =
    Successful cloud resource runtime/storage charges
  + Duplicate/orphan resources not yet cleaned up
  + API requests and throttling recovery (where billable)
  + ECS/ACK worker compute and RDS operation ledger
  + ARMS/SLS telemetry and retention
  + Reconciliation/ActionTrail/Billing audit
  + Human incident response and remediation
~~~

Many OpenAPIs **do not charge per request**, yet created resources **begin accruing charges immediately**. Never claim all Alibaba Cloud APIs bill per request—verify each product. A single retry creating duplicate resources **can cost far more than thousands of read-only calls**.

### 19.3 Governance Before Calling `RunInstances`

- **Budget gates:** cap ECS/vCPU/EIP/disk counts per tenant/environment.
- **Preflight quota/capacity:** inspect quotas and availability without treating preflight checks as reservations.
- **Approval workflows:** require owner approval for prepaid/long-lived instances and charge modes.
- **Tags:** attach `operationId`, environment, `costCenter`, and expiry for reconciliation—never PII.
- **Auto-release/lifecycle:** configure `AutoReleaseTime` for lab resources when supported by the API and billing mode.
- **Orphan scans:** periodically cross-check live cloud inventory against the operation ledger.
- **Cleanup approval:** never delete by tag automatically without verifying ownership and dependencies.

### 19.4 Idempotency KPIs

| KPI | Purpose |
| --- | --- |
| Logical operations succeeded / attempted | Track overall reliability |
| Aging `UNKNOWN` operations | Detect prolonged ambiguity |
| Duplicate creates detected | Target **0** |
| Unattributed billable resources | Target **0** |
| Median/p99 time to verified `Ready` | Track provisioning SLO |
| Error budget consumed by OpenAPI call failures | Separate cloud faults from app bugs |
| Manual reconciliation hours/month | Quantify automation ROI |
| Resource cost per verified environment | Track true unit economics |

## 20. Lab A — ECS `DryRun` With and Without `ClientToken`

**Goal:** learn request fields, error classification, and how the SDK handles `DryRun` **without provisioning billable resources**.

### 20.1 Preparation

1. Lab account, ECS-enabled region, and a RAM role granted ECS read permissions plus `RunInstances` for `DryRun` (note `DryRun` checks may still require create permissions).
2. Valid **real lab** VPC, vSwitch, security group, and image IDs; do not send raw placeholders.
3. Install JDK and SDK V2 per [ECS Java SDK sample](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java).
4. Use the default credential provider chain with a role/STS—never a root AccessKey.
5. Set `DryRun=true` and **do not execute `RunInstances` with `DryRun=false`** in this lab.

### 20.2 Test Scenarios

| Case | Request | Expected result |
| --- | --- | --- |
| A1 | Valid, `DryRun=true`, `ClientToken=T1` | **`DryRunOperation`** confirms precheck passed; no ECS created |
| A2 | Invalid vSwitch ID, `DryRun=true` | Appropriate parameter/resource error |
| A3 | Role lacking `RunInstances` permission | Authorization error, no ECS created |
| A4 | Retry after simulated network timeout | Keep token `T1`; `DryRun` never signals actual create completion |
| A5 | Same token with altered image/instance type | App detects parameter drift; never executes write |

**Do not assume `IdempotentParameterMismatch` will trigger on `DryRun` calls**; preflight validation can handle tokens differently than real creates. The key check in A5 is that the **application ledger catches spec mismatch** before calling the API.

### 20.3 Evidence to Submit

~~~yaml
lab: ecs-openapi-dryrun
region: ap-southeast-1
sdk: Alibaba Cloud Java SDK V2
checks:
  used_ram_role_or_sts: true
  create_api_client_token_present: true
  dry_run_enabled: true
  no_billable_ecs_created: true
  invalid_spec_rejected: true
evidence:
  - sanitized-operation-log
  - dryrun-error-code
  - resource-inventory-before-after
~~~

This is a **lab submission template**, not an Alibaba Cloud OpenAPI JSON payload. Verify final counts in ECS Console, resource inventory, and Billing.

## 21. Lab B — Simulating Lost ACKs After Server Processing

**Goal:** without launching real cloud resources, build a **fake OpenAPI server/adapter** in unit/integration tests that processes requests server-side yet drops the HTTP response.

### 21.1 Scenario

~~~mermaid
sequenceDiagram
  participant W as Spring Worker
  participant Fake as Fake OpenAPI Server
  participant DB as RDS/Testcontainers DB
  W->>DB: Save opId=O1, token=T1, spec=S1
  W->>Fake: POST create T1,S1
  Fake->>Fake: Persist fake resource R1
  Fake--xW: Drop response / timeout
  W->>DB: UNKNOWN
  W->>Fake: Retry create T1,S1
  Fake-->>W: Return existing R1
  W->>DB: ACKNOWLEDGED R1
  W->>Fake: GET R1 until Ready
  W->>DB: SUCCEEDED
~~~

### 21.2 Fake Server Behavior

Implement a stub with an in-memory/durable fake store keyed by token:

~~~text
POST /fake/create
  key = (account, region, action, clientToken)
  if key unknown:
      store specification hash and resourceId R1
      on first call, optionally drop HTTP response
      return accepted R1
  if key known and hash equal:
      return existing R1
  if key known and hash differs:
      return IdempotentParameterMismatch

GET /fake/resources/R1
  first calls: Creating
  after programmed delay: Running
~~~

**These are lab-designed mock semantics**, not an official spec for all Alibaba Cloud services. They demonstrate that the client state machine avoids duplicates under transport failures.

### 21.3 Expected Checks

| Input | Expected behavior |
| --- | --- |
| First call dropped response | Operation → `UNKNOWN`; fake resource `R1` exists on fake server |
| Same token / same spec retry | Returns `R1`; never creates `R2` |
| Same token / different spec | Client rejects with `409` or fake server returns mismatch; never creates `R2` |
| Worker crashes after dispatch | Restarted worker loads `T1`/`S1` from DB and recovers |
| Worker crashes after response before persist | Same-token retry recovers `R1` |
| Two workers race for lease | Share the same operation row/token; stale fence fails update |
| Initial `GET` returns `NotFound` | Bounded observation window; does not prematurely mark `FAILED` |
| `Ready` postcondition delayed | Never returns `SUCCEEDED` before `R1` reaches `Ready` |
| `UNKNOWN` deadline expires | Transitions to `RECONCILE_REQUIRED` + alerts; never mints a new token |

### 21.4 Where to Inject Faults?

- Inside the **test proxy or mock adapter**, never by injecting faults into production NAT/VPC paths.
- Use an HTTP client test double that throws `SocketTimeoutException` right after the fake server commits.
- Use JUnit/Mockito/WireMock/Testcontainers or your existing test framework.
- Inject crashes before and after DB commits and API calls to verify unique constraints.
- Test retry jitter using a fake clock rather than long `Thread.sleep` pauses.

**Never treat mock tests as proof that a specific Alibaba Cloud service honors tokens forever.** Always verify official API documentation and staging behavior.

## 22. Lab C — Provisioning a Small VPC and Reconciling State (With Approval)

**Goal:** in an approved lab account, invoke **`CreateVpc(ClientToken=T1)`**, then poll **`DescribeVpcAttribute`** to distinguish API acceptance from VPC `Created`. Substitute `DryRun` if resource creation is not permitted.

### 22.1 Prerequisites

- Region, namespace/tags, and CIDR approved by networking team without overlapping existing VPCs or hybrid links.
- RAM role granted **`vpc:CreateVpc`**, **`vpc:DescribeVpcAttribute`**, and required dependent permissions.
- Reviewers have checked **quotas/costs for VPC, NAT, EIP, vSwitch, and routes**; do not spin up NAT/EIPs unnecessarily.
- `OperationId`/`T1` and immutable `CidrBlock`/`VpcName` persisted in RDS before the call.
- Defined **cleanup plan** verifying dependencies before deletion.

### 22.2 Illustrative Java Request Object

~~~java
import com.aliyun.vpc20160428.models.CreateVpcRequest;

CreateVpcRequest req = new CreateVpcRequest()
    .setRegionId("ap-southeast-1")
    .setCidrBlock("10.250.0.0/16")
    .setVpcName("vpc-idempotency-lab")
    .setClientToken(persistedClientToken);

// Creating a real VPC may incur quota/cost impact.
// Configure VPC client with proper region/endpoint/RAM role.
// vpcClient.createVpcWithOptions(req, runtime);
// Persist VpcId from response before polling DescribeVpcAttribute.
~~~

**This snippet requires the VPC SDK module and client setup**, omitting full credentials wiring. Once `VpcId` arrives, set operation status to `ACKNOWLEDGED`; only transition to `SUCCEEDED` after `DescribeVpcAttribute` reports **`Created`** and postconditions pass. On timeout before response, **preserve the token**; never rely on identical `VpcName` strings as proof of uniqueness.

### 22.3 Specific Edge Cases

- **Omitting `ClientToken`:** VPC docs note each request defaults to using its own `RequestId` as token; retries risk provisioning a second VPC.
- **`TOKEN_PROCESSING`:** the prior request with that token is still in progress—back off and wait.
- **Same token + altered spec:** investigate mismatch; never swap tokens to work around it.
- **VPC stays `Creating` for a while:** never create an alternate VPC merely because it is not `Created` yet.
- **VPC created yet backend DB write fails:** same-token retry or `Describe` recovers `VpcId` into the ledger.
- **Quota denied:** fix quotas/capacity first, then start a new logical operation only after confirming prior state.

### 22.4 Cleanup

Delete the lab VPC **only after verifying no vSwitches, ENIs, NAT gateways, EIPs, routes, or dependent resources remain** and obtaining approval. Log `VpcId`, `operationId`, owner, creation/deletion timestamps, and reconcile billing/inventory. **Never run blind mass deletes** solely by name prefix.

## 23. SDK V1, SDK V2, and Async SDK: Never Mix Retry Semantics

Alibaba Cloud maintains multiple Java SDK generations. **V2 Darabonba/Tea** used in this lesson differs from **SDK V1** (`DefaultAcsClient`/`IAcsClient`), and also differs in default retry policy from the **Java asynchronous SDK**.

| SDK | Typical call style | Retry/timeout policy | Key note |
| --- | --- | --- | --- |
| **SDK V1 (legacy)** | `DefaultAcsClient` + product request models | `RetryPolicy` in core V4.6.x or request overrides | Does not use V2 `RuntimeOptions` |
| **Java SDK V2 (Tea/Darabonba)** | Product `Client` + `*WithOptions` | `RuntimeOptions`/`autoretry`/`maxAttempts` | Primary focus of this lesson |
| **Java Async SDK (Darabonba core)** | `AsyncClient` + `overrideConfiguration` | `RetryPolicy`/`RequestConfiguration` | Default retries/timeouts can differ from V2 sync |
| **Handwritten HTTP/OpenAPI** | Raw HTTP requests + manual signing | Team-defined | Must sign accurately and guard nonce/clock/auth |

Per [V1 Java retry configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries-1), V1 supports policies driven by exceptions, status codes, and response headers in compatible core versions. Per [Java Async SDK retry](https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy) (06/2026), `AsyncClient` uses its own **`RetryPolicy`**. Never port `RuntimeOptions.autoretry` assumptions blindly to `AsyncClient` without inspecting that SDK's API.

### 23.1 Client Asynchrony Differs From Cloud Resource Asynchrony

~~~text
Java async client:
  CompletableFuture<RunInstancesResponse> future
  Future may complete when OpenAPI HTTP response arrives.

ECS control plane:
  RunInstances response may be accepted while instance is Pending.
  Instance becomes Running later.

These are TWO different async boundaries.
~~~

**`CompletableFuture` completion does not mean ECS is `Running`**, just as a `CompletableFuture` timeout does not prove the cloud operation canceled. Canceling the future leaves any outbound request free to complete server-side.

### 23.2 When Upgrading SDK Versions

1. Pin product SDK artifacts alongside Tea runtime and credential dependencies using compatible BOMs/versions.
2. Check **request models** for changes to `ClientToken`, field defaults, serialization, or naming.
3. Check **`RetryPolicy` defaults**: `maxAttempts`, retry conditions, backoff formulas, and error mapping.
4. Verify connect/read timeout precedence, proxy/TLS settings, and the credential chain.
5. Re-run tests for **timeout after server commit, duplicate requests, and parameter drift**.
6. Canary in staging while monitoring actual attempt counts, error classification, and billing.

## 24. Multi-Region, Cross-Account, and Token Lifecycle

### 24.1 One Business Operation Calling Multiple APIs

Provisioning an environment may involve:

~~~text
O1: CreateVpc in region A
O2: CreateVSwitch in region A
O3: CreateSecurityGroup in region A
O4: RunInstances in region A
O5: Attach security rules and tag resources
~~~

**Never reuse a single `ClientToken` across all five independent OpenAPI calls as though they formed one atomic transaction.** Each step/action needs **its own logical operation record and token** where supported, tracking resource IDs and parent dependencies. An orchestrator (CloudFlow or custom Spring Boot workflow) coordinates subsequent steps, retries, rollbacks, and compensation.

### 24.2 Switching Regions Changes the Logical Operation

If initial configuration targeted region A and a retry routes to region B because a default `Config` shifted, that is **not retrying the same parameters**. Lock **region, account, action, and spec** in the application ledger; deploy to region B only via an approved failover plan, never silently through DNS/router fallbacks. Separate regions maintain independent inventories, billing, and token scopes.

### 24.3 Cross-Account Roles and Authorization

**Reusing a token never transfers authorization across accounts.** Use `AssumeRole`/STS matched to the right account owner, action, and region, verifying destination account and role before dispatching. Replaying a token that succeeded in Account A against Account B can spin up a duplicate environment. **`Account ID` must be an immutable field** on the operation record.

### 24.4 Never Guess Token Retention Windows

Some products define an idempotency retention window, yet **no single hour/day rule applies universally** across ECS, VPC, RDS, and all APIs. If a worker pauses longer than the server deduplication window, **reusing `ClientToken` may no longer stop duplicates**. Once an `UNKNOWN` operation exceeds the product's published window, prioritize **resource/audit/billing reconciliation** and manual review rather than replaying create calls. Retain ledger records until verification finishes, even after cloud tokens expire.

### 24.5 Reusing Signed Requests vs. Preserving Business Parameters

On RPC calls, keep **`ClientToken` and business parameters fixed**, while regenerating `SignatureNonce`, `Timestamp`, and `Signature` on every retry. Never cache a raw signed URL from attempt 1 and replay it hours later—it will fail timestamp and replay checks. **Pass an immutable request model/spec to Java SDK V2 and let it generate fresh signatures.**

## 25. Runbook for Handling `UNKNOWN` Request Outcomes

### 25.1 Symptom – Evidence – Action Matrix

| Symptom | Evidence needed | Action |
| --- | --- | --- |
| **`TeaUnretryableException` timeout** after `RunInstances` | `operationId`, token/spec, timestamp, attempts | Mark `UNKNOWN`; reconcile or same-token retry |
| **`IdempotentParameterMismatch`** | Original spec hash vs. current requested fields | Halt, locate parameter drift or token collision |
| **`IdempotentProcessing`** / **`TOKEN_PROCESSING`** | API/action/region/token, time window | Backoff + observe; never alter token |
| HTTP 200 yet instance not `Running` | Instance IDs + `Describe` status | Mark `ACKNOWLEDGED`, poll/alert |
| Insufficient ECS capacity | API error, quotas, chosen instance family | Evaluate terminal failure, inventory, and new plan |
| VPC `CreateVpc` response lost | `ClientToken`, region, CIDR, create timeline | Same-token recovery or inventory check |
| SDK 403 on retry | RAM role, endpoint/region, STS expiry | Fix auth while preserving logical operation |
| Duplicate resource IDs detected | Tags/owners/billing/ledger | Quarantine, pause dispatch, review cleanup |
| Worker lease expired | Lease/fence, SDK attempts, token | Reclaim same operation, never mint new token |
| Operation stuck `ACKNOWLEDGED` indefinitely | `Describe`, system history events, quotas | Reconcile lifecycle, check async failures |
| Missing `RequestId` after timeout | `TraceId`, account, time, token fingerprint | `RequestId` can be missing; never assume request never sent |
| Inventory query finds no resource | Pagination/permissions/eventual consistency | Retry query with bounds; manual review past window |
| Billing increases while app shows `FAILED` | Cloud inventory vs. op ledger | Run orphan scan incident, stop unneeded resources with approval |

### 25.2 Step-by-Step Runbook

~~~text
Step 1  Find tenant/operationId, immutable action/region/account/spec/token.
Step 2  Freeze additional creates for the same business intent.
Step 3  Collect SDK attempts, exceptions, HTTP RequestIds if available.
Step 4  Check RDS ledger lease/fence and prior resource IDs.
Step 5  Read cloud resource inventory / API diagnostics / ActionTrail.
Step 6  If supported + safe: retry same ClientToken and EXACT spec.
Step 7  Poll resource state; distinguish accepted from ready.
Step 8  Verify count, owner, tags, billing and app-specific postconditions.
Step 9  Update SUCCEEDED / definitive FAILED / RECONCILE_REQUIRED.
Step 10 Close ticket after reconciliation and controlled cleanup.
~~~

**Never execute `DeleteInstances` or `DeleteVpc` merely because a create call timed out.** Deletion requires verifying ownership, dependencies, and obtaining approval—the resource might already serve a real environment.

### 25.3 When to Escalate

- `IdempotentParameterMismatch` occurs repeatedly despite an immutable spec hash in the ledger.
- Two distinct resource IDs appear from the same token/spec within the documented guarantee window.
- SDK retry behavior contradicts product/version documentation.
- OpenAPI returns no `RequestId`, inventory/audit lack evidence, and charges are accruing.
- A resource exists whose owner/account/region mismatches intent.
- Same-token retry exceeded the documented window and deduplication validity is uncertain.
- Multiple business operations collide (concurrent create/delete/modify) on one resource.

Send Alibaba Cloud Support **sanitized diagnostics**: account/region/action, approximate UTC timestamp, `RequestId` values if present, error codes, SDK version, masked caller RAM role ARN, affected resource IDs, and token fingerprint. Never transmit raw AccessKeys, STS session tokens, full signed requests, private keys, or sensitive payloads.

### 25.4 Halt Operations Upon Duplicate Spend Risk

If a client creates 2 ECS instances or renews twice:

1. Pause **new create/renew dispatching** for the affected workflow.
2. Preserve the operation ledger, logs, and cloud resource inventory.
3. Map each resource to its logical operation via IDs, timeline, tags, `RequestId` values, and billing.
4. Check whether live workloads are already running on the extra resource.
5. Propose cleanup, credit/refund requests, or reconciliation with owner approval.
6. Fix the root cause: regenerated token, lost row, stacked retries, spec drift, or racing workers.
7. Re-run the fault-injection regression suite before re-enabling dispatch.

## 26. Case Exercises and Guided Solutions

### Case A — Timeout Creating an ECS Instance

The Java SDK calls `RunInstances` with **`ClientToken=T1`** and `Amount=1`, hitting a read timeout. One minute later, `DescribeInstances` does not return the instance yet.

1. Should operation state be `FAILED` or `UNKNOWN`?
2. Should you mint `T2` to try faster?
3. If a same-token retry returns `InstanceId=i-1`, what is the next step?
4. While `i-1` stays `Pending`, what status should the API return to callers?
5. If `Describe` fails to show `i-1` within 5 seconds, does that prove no ECS was launched?

**Guidance:** Mark `UNKNOWN`, never mint a new token; run a same-token/same-spec retry, persist the resource ID, poll `DescribeInstanceStatus` until `Running`, and verify postconditions.

### Case B — `IdempotentParameterMismatch` After a Rollout

Worker A saved token `T1` with `instanceType=g6.large`. After deployment, Worker B defaults `instanceType` to `g7.large` while reusing token `T1`.

1. Which error does Alibaba Cloud return per ECS idempotency docs?
2. Why shouldn't you swap the token to push the request through?
3. How should the immutable request spec/hash be structured?
4. When should default fields be materialized?
5. If the business genuinely wants `g7.large`, what operation should be created?

**Guidance:** halt and report **parameter drift**, keeping original spec `S1`. Launch a brand-new approved operation only after verifying the resource state tied to `T1`.

### Case C — `SignatureNonce` vs. `ClientToken`

A developer saves the raw signed URL of `RunInstances` and replays the exact URL on read timeout without changing nonce or timestamp.

1. Which `ClientToken` must stay identical?
2. Which RPC signing parameters must change?
3. How does replay prevention differ from business idempotency?
4. Which part does SDK V2 automate?
5. What is the risk if that raw URL is printed to public SLS logs?

**Guidance:** preserve the token and business params while re-signing with a fresh nonce, timestamp, and signature. Never log raw signed URLs.

### Case D — `CreateVpc` Without Passing a Token

An app invokes `CreateVpc` without specifying `ClientToken`, loses the HTTP response, and replays the identical call.

1. Per 2026 VPC docs, what does the server default the token to?
2. Why can the second request be treated as a separate operation?
3. If both VPCs share the same name, are they guaranteed to be the same VPC?
4. How should `Creating`/`Created` states be checked?
5. Which fields should the ledger store?

**Guidance:** `RequestId` differs per attempt; explicitly supply `T1`, persist `VpcId`, and poll `DescribeVpcAttribute`; names are not atomic unique keys.

### Case E — Two Pods Processing the Same Message

While Worker A calls ECS, its JVM pauses for GC. The lease expires, Worker B claims the job, and invokes create.

1. If both send `T1`/`S1`, why is that safer?
2. If Worker B generates `T2`, what happens?
3. Where does `fencing_version` prevent bugs?
4. Does fencing cancel Worker A's cloud request?
5. How should the database handle Worker A's late response?

**Guidance:** a stable token protects the cloud operation while fencing protects RDS from stale writes; both are required. Never mint a new token during lease takeover.

### Case F — SDK Retries Combined With Job Queue Retries

SDK V2 sets `autoretry=true, maxAttempts=3`; the worker loops 4 times, and the MQ job redelivers 3 times.

1. What is the worst-case attempt multiplication?
2. Why does that drive throttling and cost?
3. Even if `ClientToken` prevents duplicate resources, what problems remain?
4. How should the retry owner be bounded?
5. Which metrics reveal retry storms?

**Guidance:** roughly 36 attempts under those assumptions; even if server deduplication prevents duplicate resources, traffic, latency, and quota consumption soar. Enforce a single retry owner and clear backoff.

### Case G — `RunInstances` With `Amount=3, MinAmount=2`

The app requests 3 ECS instances with `MinAmount=2`. Cloud returns success with only 2 instances provisioned due to inventory.

1. Did the operation succeed at transport level or business level?
2. Should you replay `RunInstances` with the same token and `Amount=1`?
3. If exactly 3 instances are mandatory, how should you handle it?
4. How are billing and ownership tracked for the 2 created instances?
5. What status should the application API surface?

**Guidance:** the API accepted creation of 2 instances per contract, while business demand remains 1 short. Never alter parameters under the same token; save the 2 IDs, verify them, and issue a separate approved operation for the remaining 1 instance if allowed by policy.

### Case H — OpenAPI Lacking `ClientToken`

A partner API issues vouchers without an idempotency key and without reliable lookup. The request times out after sending.

1. Can you safely auto-send a second request?
2. Are natural names or identical payloads enough to block duplicates?
3. Which evidence should be preserved?
4. When is manual review warranted?
5. How would you redesign the API adapter?

**Guidance:** mark `UNKNOWN` and require manual review—never blindly retry; search external IDs/audits/lookups if available and enforce domain-level unique operations on the owning side.

### Case I — API Succeeded Yet Resource Deleted Due to Provisioning Fault

`RunInstances` returns an `InstanceId`, yet **`SystemFailure.Delete`** later cleans up the instance because backend provisioning failed.

1. Why does `ACKNOWLEDGED` not imply `SUCCEEDED`?
2. Which API inspects instance system events?
3. Should you immediately launch a replacement before recording the prior outcome?
4. How do you confirm the terminal failure state?
5. What must be communicated regarding resources and billing?

**Guidance:** call `DescribeInstanceHistoryEvents` to inspect `SystemFailure.Delete` per [RunInstances](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runinstances); record the outcome and trigger an approved retry or new operation plan.

### Case J — Orphan Resources After a Rolling Deployment

Following a Spring Boot rollout, billing reveals 20 new ECS instances while the DB logs 10 operations as `FAILED` due to timeouts.

1. What suggests the root cause lies in result classification?
2. Which feature should be paused first?
3. How do you reconcile tags, resource IDs, ledger entries, and API records?
4. Is deleting extra ECS instances by name prefix safe?
5. Which regression tests must be added?

**Guidance:** isolate token regeneration or retry amplification and freeze creates; reconcile every instance with owners, workloads, and billing before approved cleanup; add tests for lost responses and crash-before-persist.

## 27. Misconceptions That Cause Duplicate or Lost Resources

| Misconception | Reality |
| --- | --- |
| "Timeout means the server never received the request." | Request may have succeeded while the response was lost |
| "HTTP 500 proves zero side effects occurred." | Failures can happen after committing side effects |
| "`TeaUnretryableException` means never retry." | Describes SDK transport state; check the idempotency contract |
| "`ClientToken` works like an auth token." | Used purely for dedup on supported APIs; never replaces RAM/STS |
| "`RequestId` works as a retry `ClientToken`." | `RequestId` changes per attempt and disappears on lost responses |
| "`SignatureNonce` must stay constant with `ClientToken`." | RPC `SignatureNonce` and timestamp must refresh per attempt |
| "Generating a fresh UUID each retry is safer." | Creates distinct logical operations and duplicate resources |
| "Tweak parameters slightly under the same token and retry." | ECS rejects with `IdempotentParameterMismatch` |
| "On mismatch, just swap the token." | Risks creating a second resource or order |
| "`ClientToken` guarantees global exactly-once across all OpenAPIs." | Applies only to supporting APIs within their scope/window |
| "One token spans all actions, regions, and accounts." | No cross-API atomic transaction exists; isolate context |
| "Resource Names or Tags guarantee uniqueness." | Usually plain metadata, not server-side idempotency keys |
| "Java SDK V2 auto-retries by default." | Per V2 docs, auto-retry defaults to off |
| "Enabling auto-retry is always harmless." | Non-idempotent writes can spawn duplicates |
| "SDK and worker retries don't add up." | Retries across layers multiply attempt counts |
| "Cloud API returning 200 means the resource is `Running`." | Creation/modification is often async; poll `Describe` |
| "One `Describe NotFound` proves creation failed." | Eventual consistency, wrong region, or RAM issues can hide resources |
| "Having an `InstanceId` means ECS provisioning is done." | Verify count, status, and postconditions |
| "`ClientToken` solves races between two Pods alone." | App still needs durable intent, leases, and fencing |
| "RDS fencing cancels an in-flight network request." | Only stops stale DB writes—never undoes cloud side effects |
| "A Java static map suffices since the broker is durable." | Pod restarts and multi-replica scaling lose local memory state |
| "Persist only the token, not the request spec." | Parameter drift triggers mismatches or wrong operations |
| "Retrying after token expiration still blocks duplicates." | Retention depends on the API; reconcile instead |
| "For APIs without `ClientToken`, just add the field manually." | Generated SDK/server enforces no dedup contract for it |
| "`DryRunOperation` means an instance launched successfully." | `DryRun` provisions zero resources |
| "Async future completion means the resource is `Ready`." | Client I/O futures and cloud provisioning follow separate boundaries |
| "Canceling a workflow/future aborts cloud provisioning." | Requests already on the wire keep running on the server |
| "On `UNKNOWN`, return 500 and delete the job." | Persist state for reconciliation and billing tracking |
| "Exhausting retries means `FAILED`." | Side effects may still exist; use `RECONCILE_REQUIRED` |
| "Auto-delete duplicate resources matching a name prefix." | Ownership, dependencies, or live traffic may differ |
| "Dumping full SDK requests to SLS is safe for debugging." | Leaks signatures, credentials, and PII |
| "Adding 1,000 workers always speeds up provisioning." | Triggers throttling, quota hits, and retry storms |

## 28. Pre-Production Design Checklist

**API contract and idempotency**

- [ ] Defined clear **logical business operations** with stable `operationId`/idempotency keys.
- [ ] Reviewed exact product/API version docs for **`ClientToken` support, length, scope, errors, and retention**.
- [ ] `ClientToken` allocated **before the first dispatch** and persisted durably in RDS.
- [ ] Retries for the same operation reuse the **same token, action, account, region, and frozen spec**.
- [ ] Only genuinely new independent operations receive a **new token**.
- [ ] App rejects **same key + altered spec** before touching Cloud APIs.
- [ ] Parameter canonicalization/hashing remains deterministic across SDK upgrades, defaults, and replicas.
- [ ] Roles of `ClientToken`, `RequestId`, resource ID, `SignatureNonce`, and `traceId` clearly separated.
- [ ] APIs lacking tokens have **read-only reconciliation / manual review** for lost responses.
- [ ] Names and tags are never treated as atomic uniqueness keys.

**Java SDK and errors**

- [ ] Product SDK V2 artifacts and Tea/credentials dependencies are pinned and compatibility-tested.
- [ ] Credential provider chain resolves environment-appropriate RAM roles/STS/OIDC—no hardcoded AccessKeys.
- [ ] Client reuse, thread safety, HTTP pools, endpoints/regions, and HTTPS/TLS verification are verified.
- [ ] `RuntimeOptions` `connectTimeout`/`readTimeout` and overall business deadlines are budgeted.
- [ ] Auto-retry is **deliberately** toggled per API idempotency without multiplying across worker/MQ layers.
- [ ] `TeaException` codes are classified **per API**; `TeaUnretryableException` transitions to `UNKNOWN` when side effects are possible.
- [ ] Never blindly retry 401/403/`InvalidParameter`/mismatch errors.
- [ ] Backoff/jitter, `maxAttempts`, throttling, and concurrency limits are enforced.
- [ ] On RPC retries, SDK generates fresh nonce/timestamp/signature—never replays raw signed URLs.

**State, database, and workers**

- [ ] RDS operation ledger enforces unique `(tenant, operationId)`, unique token, and immutable spec hash.
- [ ] Workers claim short leases with `fencing_version` and never hold DB row locks across HTTP calls.
- [ ] Worker crashes or multi-Pod takeovers never allocate new tokens.
- [ ] `UNKNOWN` and `RECONCILE_REQUIRED` exist as distinct alerted/reconciled states.
- [ ] Resource IDs and `RequestId` values persist immediately upon response, prior to queue ACK.
- [ ] `Describe`/`List` calls implement pagination, bounded retries, and eventual consistency handling.
- [ ] `ACKNOWLEDGED` stays distinct from `SUCCEEDED` until readiness and business postconditions pass.
- [ ] Partial fulfillment when `Amount`/`MinAmount` yields fewer instances is handled cleanly.
- [ ] Periodic reconciler sweeps expired leases, aged `UNKNOWN` rows, and orphan resources.
- [ ] Ledger retention spans server dedup windows, delayed completions, billing, and audits.
- [ ] Operation outbox coordinates durable MQ wakeups from API endpoints.

**Security, FinOps, and operations**

- [ ] RAM roles enforce minimal operation/dependency permissions; root/admin secrets stay isolated.
- [ ] Frontends/users only see `operationId`/status authorized for their tenant.
- [ ] Logs exclude raw AKs, STS tokens, signed URLs, and sensitive request bodies.
- [ ] Metrics track unknown age, retries, mismatches, token collisions, provision duration, and orphan counts.
- [ ] Cost governance enforces budgets, quotas, tags, expiry, inventory scans, and approved cleanups.
- [ ] Immediate alerts trigger on token collisions, duplicate creates, and unmapped billable resources.
- [ ] Tested read timeouts post-commit, lost responses, two-worker races, lease expirations, and crashes post-ACK.
- [ ] Tested parameter mismatches, omitted tokens, and async cloud delays.
- [ ] Tested failure modes for **APIs lacking `ClientToken`**: zero blind retries.
- [ ] Runbooks exist for OpenAPI Diagnostics, ActionTrail, and Support with redacted evidence.
- [ ] Staging/`DryRun`/mock suites passed before enabling live create/delete/renew calls.
- [ ] Every ECS/VPC/OSS cleanup checks ownership/dependencies and secures approval.

## 29. Decision Tree for OpenAPI Failures

~~~mermaid
flowchart TD
  START["Write OpenAPI result not received or error"] --> READ{"Is operation read-only?"}
  READ -->|Yes| RETRYGET["Bounded retry with backoff/deadline"]
  READ -->|No| TOKEN{"Operation officially supports ClientToken?"}
  TOKEN -->|Yes| HAVE{"Token persisted before first send?"}
  HAVE -->|Yes| PARAM{"Same account/region/action/frozen params?"}
  PARAM -->|Yes| OBS["Observe resource/order status"]
  OBS --> FOUND{"Resource/result verified?"}
  FOUND -->|Yes| WAIT["Persist IDs and verify desired state"]
  FOUND -->|No| RETRY["Backoff + same-token/same-spec retry if within policy"]
  RETRY --> OBS
  PARAM -->|No| STOP["STOP: parameter mismatch or changed intent"]
  HAVE -->|No| MANUAL["UNKNOWN: inventory/audit/manual reconcile"]
  TOKEN -->|No| MANUAL
  WAIT --> GOOD{"Postconditions PASS?"}
  GOOD -->|Yes| OK["SUCCEEDED"]
  GOOD -->|No| ASYNC["Observe async job, terminal errors, or manual review"]
~~~

**All observe/retry loops must enforce deadlines** to prevent infinite polling. From the `UNKNOWN`/manual branch, transition to **definitive failure** only with clear API/lifecycle evidence; otherwise hold `RECONCILE_REQUIRED`. For Delete, Refund, or Renew actions, enforce tailored **postconditions and approvals** rather than reusing creation logic.

### 29.1 Formula to Remember

~~~text
Safe write retries require:
  D = durable intent + immutable parameters
  T = stable ClientToken (when API supports it)
  L = bounded leases / fenced workers
  R = read-back reconciliation
  P = verified postconditions

  D + T + L + R + P
    → duplicate risk reduced + ambiguity recoverable

  But NOT a global distributed exactly-once transaction.
~~~

A logical operation with a **valid `ClientToken`** yet missing **R** can stay stuck in `UNKNOWN`; read-back without **D/T** risks duplicating resources on retry. **This is an end-to-end systems problem**, not a single Java SDK setter.

## 30. Official Alibaba Cloud Documentation

Links verified as of **29/11/2026**. In real deployments, verify the **exact operation, API version, endpoint/region, generated Java SDK artifact, RAM authorization, quotas, billing, and account idempotency policies**. Never extrapolate ECS behavior onto unrelated services.

### Idempotency and ECS APIs

- [ECS – How to ensure idempotence](https://www.alibabacloud.com/help/en/ecs/developer-reference/how-to-ensure-idempotence) — `ClientToken` 64 ASCII/case-sensitive, same token + same params, `IdempotentParameterMismatch`, signature nonce/timestamp/signature (04/2026).
- [ECS – RunInstances](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runinstances) — batch creation, `ClientToken`, `DryRun`, `Amount`/`MinAmount`, asynchronous creation, status/quotas (10/2026).
- [ECS – CreateDisk](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-createdisk) — `ClientToken` and disk postconditions.
- [ECS – CreateSnapshot](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-createsnapshot) — snapshot operations and `ClientToken`.
- [ECS – CreateSecurityGroup](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-createsecuritygroup) — idempotent creation and group ownership.
- [ECS – DeleteInstances](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-deleteinstances) — `ClientToken` for deletion, lifecycle/charge types (2026).
- [ECS – RenewInstance](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-renewinstance) — renewal order ID and `ClientToken`.
- [ECS – DescribeInstances](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describeinstances) — listing/querying, pagination, and tags (09/2026).
- [ECS – DescribeInstanceStatus](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describeinstancestatus) — checking asynchronous ECS status.
- [ECS – DescribeInstanceHistoryEvents](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describeinstancehistoryevents) — `SystemFailure.Delete` and system event history (06/2026).
- [ECS – ecctl manage ECS instances](https://www.alibabacloud.com/help/en/ecs/developer-reference/ecctl-manage-ecs-instance) — CLI handling `ClientToken`, dry runs, and status polling (10/2026).

### VPC `ClientToken` and Asynchronous State

- [VPC – CreateVpc](https://www.alibabacloud.com/help/en/vpc/developer-reference/api-vpc-2016-04-28-createvpc) — `ClientToken`, default `RequestId` fallback when omitted, `TOKEN_PROCESSING`, `VpcId`, `Creating`/`Created`, and `DryRun` (07/2026).
- [VPC – DescribeVpcAttribute](https://www.alibabacloud.com/help/en/vpc/developer-reference/api-vpc-2016-04-28-describevpcattribute) — inspecting VPC status and metadata.
- [VPC – API error codes](https://www.alibabacloud.com/help/en/vpc/developer-reference/api-vpc-2016-04-28-errorcodes) — `Duplicated.ClientToken` and product-specific codes (10/2026).

### Java SDK V2, Exceptions, Timeouts, and Retries

- [Alibaba Cloud SDK – Integrate an SDK (Java V2)](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-integrated-sdk) — product SDK, client reuse, request/response/`WithOptions`, exception handling (09/2026).
- [ECS – Java SDK V2 example](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java) — `ecs20140526` dependency, client, `RuntimeOptions`, `DescribeInstances` (04/2026).
- [Java SDK V2 common dependencies/configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/) — `Config`/`RuntimeOptions`, connection pools, TLS.
- [Java SDK V2 retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries) — `autoretry` disabled by default, `maxAttempts`, `RuntimeOptions` (10/2025).
- [Java SDK V2 timeout mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/timeout-configuration) — `RuntimeOptions` > `Config` > default precedence, 5s connect / 10s read (10/2025).
- [Java SDK V2 exception handling](https://www.alibabacloud.com/help/en/sdk/developer-reference/exception-handling) — `TeaException`, `TeaUnretryableException`, `RequestId`, OpenAPI Diagnostics (06/2026).
- [Java SDK FAQ](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq) — default credentials, connectivity/timeouts, authorization, Maven issues (10/2026).
- [Java SDK V2 credential management](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) — RAM roles/STS/OIDC, provider chain, IMDSv2 (2026).
- [Java SDK V1 retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries-1) — legacy `RetryPolicy`, not `RuntimeOptions` (06/2026).
- [Java asynchronous SDK retry policy](https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy) — `AsyncClient` `RetryPolicy` and backoff (06/2026).
- [Java asynchronous SDK timeout configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-async-sdk-timeout-configuration) — separate `RequestConfiguration`/response timeouts (06/2026).
- [Alibaba Cloud SDK overview](https://www.alibabacloud.com/help/en/openapi/alibaba-cloud-sdks) — OpenAPI Explorer and SDK Center.

### Observability and Security

- [OpenAPI Explorer](https://api.alibabacloud.com/) — look up operation-specific API docs, SDK samples, and Diagnostics.
- [ActionTrail documentation](https://www.alibabacloud.com/help/en/actiontrail/) — audit cloud API events for reconciliation.
- [Resource Access Management](https://www.alibabacloud.com/help/en/ram/) — least-privilege policies, STS, role trust, and resource access.
- [Alibaba Cloud Pricing Calculator](https://www.alibabacloud.com/pricing-calculator) — estimate ECS/VPC-related resource costs by region and billing mode.
