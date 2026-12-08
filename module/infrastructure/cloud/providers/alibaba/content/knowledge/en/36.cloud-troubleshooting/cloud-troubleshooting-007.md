# Java SDK Experiencing Throttling, Timeouts, or Endpoint Errors on Alibaba Cloud

## 1. Context: One API Call, Three Very Different Failure Modes

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud, spanning accounts, authorization, VPC, ECS, OSS, and databases through containers, serverless, event integration, security, monitoring, and cost. When a Spring Boot app uses the **Alibaba Cloud Java SDK** to call ECS, OSS, RDS, or other services, errors that look alike in the UI can originate from three completely distinct layers:

1. **Throttling:** the API received too much traffic within its rate window; the provider rejects requests or asks the caller to slow down.
2. **Timeout:** the client did not finish a network phase or receive a response within its configured window; the server may still have executed the operation.
3. **Endpoint error:** calling the wrong service, region, network address, DNS, or unsupported connectivity path; requests might never reach the target API.

For example, a Java app provisions ECS instances for lab environments. At peak load, 30 workers concurrently call **RunInstances**. Some calls return **Throttling**, some throw **Read timed out**, while a group of ACK Pods throws **InvalidOperation.NotSupportedEndpoint**. Raising every timeout to 60 seconds or retrying every exception fixes none of these three—and can incur extra cost and duplicate instances.

After this lesson, learners can:

- Read **error codes, HTTP status, RequestId, and exception chains** without exposing credentials.
- Separate API rate limits from resource quotas, permission errors, and transient service errors.
- Properly configure **`connectTimeout`, `readTimeout`, `RuntimeOptions`, and retries** for Java SDK V2.
- Verify **endpoints, regions, VPC/public networking, DNS, TLS, proxies, and routing**.
- Design **rate limiting, exponential backoff, jitter, idempotency**, and overall deadlines.
- Build reproducible runbooks, dashboards, fault tests, and escalation procedures.

Code examples focus on **Alibaba Cloud SDK V2.0 for Java** using the **Tea / Darabonba OpenAPI** ecosystem. Do not copy class names or settings verbatim onto **Classic Java SDK V1** or the newer **Java asynchronous SDK**; each SDK generation has its own APIs, defaults, and exception model. Always check Maven coordinates, versions, and operations for the target service.

## 2. Failure Layer Map Before Editing Configs

### 2.1. Journey of an OpenAPI Call

~~~mermaid
flowchart LR
    A["Spring Boot service"] --> B["Alibaba Cloud Java SDK"]
    B --> C["Credential provider + signing"]
    C --> D["Endpoint resolution + DNS"]
    D --> E["Proxy / VPC routing / NAT"]
    E --> F["TCP + TLS"]
    F --> G["Alibaba Cloud OpenAPI gateway"]
    G --> H["Service API: ECS / RDS / OSS ..."]
    H --> I["Response: status / code / RequestId"]
    I --> B
~~~

Every layer can fail:

| Layer | Symptom | First Question |
| --- | --- | --- |
| Dependency/SDK | `NoSuchMethodError`, `ClassNotFoundException` | Are SDK V1 and V2 mixed, or are Tea versions skewed? |
| Credential | `CredentialException`, expired token | Which provider supplies the SDK identity? |
| Region/endpoint | Wrong host, API not found, `NotSupportedEndpoint` | Right product, region, and public/VPC endpoint? |
| DNS | `UnknownHostException` | Can the Pod/ECS resolve the hostname? |
| TCP/routing | Connect timed out, No route to host | Egress/NAT/security group/ACL/network policy blockers? |
| TLS/proxy | `SSLHandshakeException`, certificate error | Truststore, hostname, CA, or proxy interception issue? |
| API gateway/service | Throttling, 400, 403, 404, 5xx | Exact error code and RequestId? |
| Application | Thread pool wait, retry storm, invalid params | Too many calls, pool exhaustion, or exceeded deadline? |

**Never infer root cause from HTTP status alone.** A 404 can mean a missing resource, wrong API operation, or wrong endpoint/region. HTTP 403 can mean missing RAM permissions or product policies rather than a network error. Requests that never receive a response usually lack a reliable server-side RequestId.

### 2.2. First-Few-Minutes Triage Flow

~~~mermaid
flowchart TD
    E["Java SDK call fails"] --> L["Record timestamp, operation,\nregion, endpoint, code,\nRequestId, latency"]
    L --> T{"HTTP response and API code present?"}
    T -->|Yes| C{"Classify code"}
    C -->|Throttling / API 429| Q["Rate-limit + backoff + queue"]
    C -->|Auth / InvalidParameter| V["Check RAM / request params"]
    C -->|Endpoint / region| R["Fix host, region, service support"]
    C -->|Transient 5xx| S["Bounded retry + check operation state"]
    T -->|No| N{"Where did it fail?"}
    N -->|DNS/TLS/connect| P["Check network, proxy, truststore"]
    N -->|Read timeout| U["Check latency, server state,\nidempotency, deadline"]
    Q --> Z["Re-measure and verify"]
    V --> Z
    R --> Z
    S --> Z
    P --> Z
    U --> Z
~~~

Before editing code, capture one **representative failing request** and one **passing request for the same API/region** to compare differences in host, identity, timing, call frequency, and runtime environment.

## 3. Diagnosing via Exceptions, Error Codes, and RequestId

### 3.1. Two Key Exception Classes in Java SDK V2

Per Alibaba Cloud SDK V2 docs:

- **`TeaException`**: represents API/business errors carrying fields like **code, message, data**, and allows retrieving **`RequestId`** from the exception/response.
- **`TeaUnretryableException`**: typically indicates network/transport failure after retries exhaust or cannot complete; exposes the last request via **`getLastRequest`** for internal diagnostics.

Underlying Java exceptions such as **`UnknownHostException`**, **`SocketTimeoutException`**, and **`SSLHandshakeException`** may sit in the cause chain. An SDK exception alone does not prove final root cause; inspect underlying details.

In particular, **`getLastRequest`** may contain sensitive URLs, headers, or request payloads. In production, log only **redacted** required fields rather than dumping raw requests and exception data into centralized logs.

### 3.2. Fields to Record When a Call Fails

| Field | Illustrative Example | Meaning |
| --- | --- | --- |
| `service` | `ECS` | Target service API |
| `operation` | `DescribeInstances` | Determines specific rate limit rules |
| `region_id` | `cn-hangzhou` | Identifies resource region |
| `endpoint_host` | Verified ECS host | Separates public/VPC and wrong host |
| `sdk_family/version` | V2 + dependency tree version | Spots version behavioral differences |
| `request_id` | ID from OpenAPI if present | Look up in OpenAPI Troubleshoot |
| `error_code` | `Throttling` or specific code | Classify against API docs |
| `http_status` | 4xx/5xx if present | Supplemental signal |
| `exception_type` | `TeaException`, `SocketTimeoutException`... | Separates failure layer |
| `attempt_count` | 1, 2, 3... | Spots retry storms |
| `duration_ms` | 12250 | Reveals timeouts or service latency |
| `business_correlation_id` | Non-sensitive internal ID | Links to business workflow |

**Never log:** AccessKey Secret, security tokens, Authorization headers, cookies, raw passwords, full signed URLs, private keys, personal data, or full payloads. Mask resource IDs and account identifiers when using unauthorized external channels.

### 3.3. Illustrative Java V2 Exception-Handling Code

The snippet below uses ECS **`DescribeRegions`**, chosen because it is a read operation. Projects must declare compatible ECS V2, Darabonba OpenAPI, Tea Util, and credentials dependencies per official docs. Never run against accounts lacking permission or guess Maven artifact versions.

~~~java
import com.aliyun.ecs20140526.Client;
import com.aliyun.ecs20140526.models.DescribeRegionsRequest;
import com.aliyun.tea.TeaException;
import com.aliyun.tea.TeaUnretryableException;
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.teautil.models.RuntimeOptions;

public class EcsSdkDiagnostic {
    public static void main(String[] args) throws Exception {
        // Credentials from default provider chain:
        // ECS RAM Role, OIDC, profile, or approved source.
        Config config = new Config()
                .setCredential(new com.aliyun.credentials.Client())
                .setRegionId("cn-hangzhou");

        config.setConnectTimeout(5000);
        config.setReadTimeout(10000);
        Client client = new Client(config);

        RuntimeOptions runtime = new RuntimeOptions();
        runtime.connectTimeout = 5000; // milliseconds
        runtime.readTimeout = 12000;   // milliseconds
        runtime.autoretry = false;      // inspect errors before enabling retry

        try {
            client.describeRegionsWithOptions(
                    new DescribeRegionsRequest(), runtime);
            System.out.println("DescribeRegions succeeded");
        } catch (TeaUnretryableException e) {
            System.err.println("Network/SDK failure: "
                    + e.getClass().getSimpleName());
            // Log safe metadata only; DO NOT print raw getLastRequest().
            throw e;
        } catch (TeaException e) {
            System.err.println("OpenAPI code=" + e.getCode()
                    + ", requestId=" + e.getRequestId());
            // e.getData()/getMessage() may contain sensitive details.
            throw e;
        }
    }
}
~~~

**Note:** this is a learning example for calling/observing SDK V2.0; verify SDK versions, read permissions, endpoints, and package names in your project. Never hardcode keys in source. In Spring Boot, translate exceptions into domain errors with correlation IDs and safe user messages—never return raw Java stack traces publicly.

### 3.4. Using `RequestId` for Server-Side Correlation

When a **`RequestId`** is returned:

1. Record product, API operation, region, endpoint, UTC timestamp, HTTP status, and error code.
2. Open **Alibaba Cloud OpenAPI Troubleshoot** and look up the RequestId/error code where supported.
3. Review permission details, cause, resource hints, and service recommendations.
4. If opening a support ticket, attach the RequestId, reproduction steps, and secret-redacted description.
5. For resource management actions, correlate with **ActionTrail** audit logs where enabled and permitted.

On network timeouts before receiving a response, there may be **no RequestId**. Never fabricate a RequestId, and never assume the server failed to act; check resource state via a safe read operation or **`ClientToken`** where supported.

## 4. Throttling: Causes and Limit Scopes

### 4.1. API Rate Limits Differ from Resource Quotas

**API rate limits** cap call frequency in a time window; **resource quotas** cap how many resources or capacity an account may hold.

Examples:

- Calling **`DescribeInstances`** too frequently hits throttling even if the account has plenty of ECS quota left.
- Calling **`RunInstances`** at a gentle rate can still fail if instance/vCPU quota is full or zone capacity is exhausted.
- An API call lacking permissions returns an authorization error; lowering QPS will not help.

**ECS API throttling** docs (updated June 2026) note limits are enforced per **operation, region, and Alibaba Cloud account**, meaning console actions, RAM users, Terraform/Ansible, and custom platforms all share the same bucket.

Thus, 10 Java workers each making 5 calls/sec is not "just 5 QPS per worker"; total account/region/operation load is **50 QPS**, before counting other tools.

### 4.2. Do Not Assume a Universal QPS Threshold

Alibaba Cloud publishes per-product/API limits in **Quota Center > API Rate Limits**, API references, and service docs. ECS throttles by operation and region.

Limits vary by plan, region, and time. Never hardcode assumptions like "all ECS APIs allow 100 QPS" or "wait 1 second on any 429" without checking the actual operation's rules.

### 4.3. Common Burst Sources

| Cause | Signal | Mitigation |
| --- | --- | --- |
| Per-instance polling | Tight-loop `Describe*` calls | Batch/list APIs, lengthen polling intervals, cache |
| Multi-Pod/worker fan-out | Every replica polls the same API | Shared rate limiter, leader election/scheduler |
| Synchronized retries | QPS spikes right after 429/5xx | Backoff + full jitter, bounded retries |
| Concurrent Terraform/CLI/console runs | SDK fails even while app traffic is flat | Aggregate account/region usage |
| Top-of-minute crons | Periodic throttling spikes | Stagger schedules and queue work |
| Post-Create status polling | Polling too aggressively/immediately | Event-driven flows or reasonable poll intervals |
| Thundering cache misses | Duplicate resource lookups | Coalescing/single-flight, TTLs |

### 4.4. Why Immediate Retries Make Things Worse

Suppose an operation caps at **20 requests/second** (hypothetical number) and 40 requests fire simultaneously. If 20 get rejected and immediately retry 3 times each, clients inject 60 more requests into the congested window, spiking failure rates.

**Retry storms** also clog thread pools, connection pools, and networks. A stack retrying independently at SDK, HTTP client, service mesh, and app layers can **multiply attempts** geometrically. Know exactly which layer owns retries.

## 5. Designing Rate Limiters and Retries for Throttling

### 5.1. Classify Errors Before Retrying

| Scenario | Retry? | Notes |
| --- | --- | --- |
| Documented API throttling code | **Yes, conditionally** | Backoff, jitter, deadline; check operation docs |
| Transient 500/503 | **Yes, conditionally** | Enforce idempotency and state checks |
| Brief DNS/TCP timeout | **Yes, bounded** | Egress/network may still be recovering |
| Read timeout on resource creation | **Never retry blindly** | Server may have already created the resource |
| `InvalidParameter` | **No** | Fix inputs/request |
| `Forbidden.RAM`, missing credentials | **No** | Fix identity and policy |
| Resource quota exceeded | **Do not loop retries** | Lower usage / request quota increase |
| Wrong endpoint/region | **No** | Select valid host and region |

Classify using **documented product error codes**, not HTTP status alone or free-text message strings. Nor are all 4xx non-retryable: several services emit custom codes or statuses for throttling.

### 5.2. Exponential Backoff with Full Jitter

Illustrative formula:

~~~text
attempt_index = 0, 1, 2, ...
cap = min(max_backoff, base_delay * 2^attempt_index)
sleep = random_between(0, cap)
~~~

Example with **`base_delay = 500 ms`**, **`max_backoff = 10 s`**:

| Retry | Theoretical Cap | Actual Jittered Sleep Range |
| --- | --- | --- |
| 1 | 500 ms | 0–500 ms |
| 2 | 1,000 ms | 0–1,000 ms |
| 3 | 2,000 ms | 0–2,000 ms |
| 4 | 4,000 ms | 0–4,000 ms |

Enforce **max attempts** and an **overall deadline**: if a request has an 8-second deadline, do not stack five 10-second read timeouts. When a meaningful **`Retry-After`** header is returned and supported, honor it within the remaining deadline—do not assume every Alibaba Cloud API emits it.

### 5.3. SDK V2 Default Retries and Configuration

Per Alibaba Cloud Java SDK V2 docs:

- **Automatic retries for network errors** are **disabled** by default.
- Enable them on **`RuntimeOptions`** via **`autoretry=true`**.
- **`maxAttempts`** bounds attempt count per version docs.
- The SDK does not automatically retry business errors like bad parameters or missing resources.

~~~java
import com.aliyun.teautil.models.RuntimeOptions;

RuntimeOptions runtime = new RuntimeOptions();
runtime.connectTimeout = 5000;  // ms
runtime.readTimeout = 10000;    // ms
runtime.autoretry = true;
runtime.maxAttempts = 3;        // check exact SDK version semantics
~~~

**Do not mistake `autoretry=true` for automatic handling of every product's `Throttling`.** Business throttling codes may still require application-level retries per documented error policy. Avoid enabling **both SDK automatic retries and custom retries** without bounding total attempts.

### 5.4. Shared Rate Limiters

For multi-Pod applications:

- Use a **token bucket** or queue scoped by **service + operation + account + region**.
- Allocate API call budgets per worker so one workload cannot starve others.
- Enforce concurrency limits on expensive APIs, not just requests/second.
- Prefer batch describe APIs and reasonable caching.
- Cap queue length/deadlines to prevent piling up millions of stale jobs.
- Account for external callers sharing the same account: crons, Terraform, other services.

A per-Pod in-memory rate limiter **does not enforce a cluster-wide cap**. Allowing 10 QPS per Pod across 20 Pods sends up to 200 QPS. For account-wide control, use centralized/distributed rate limiting or managed fixed allocations.

### 5.5. Application-Level Retry Pattern

Pseudocode below is intentionally **decoupled from any single SDK operation**:

~~~text
max_attempts = 3
overall_deadline = now + 8 seconds
idempotency_key = stable_key_for_one_logical_operation

for attempt in 1..max_attempts:
    if now >= overall_deadline:
        fail_with_deadline_exceeded()

    try:
        response = call_api_with_idempotency_if_supported(
            idempotency_key,
            remaining_deadline
        )
        return response
    catch api_error:
        if api_error.is_auth_or_bad_parameters_or_wrong_endpoint:
            fail_fast()
        if api_error.is_resource_quota_exceeded:
            fail_and_open_capacity_workflow()
        if not is_allowlisted_transient_or_throttling(api_error):
            fail_and_escalate()
        if attempt == max_attempts:
            fail_with_original_context()

        sleep = jittered_exponential_backoff(attempt)
        sleep = bound_by_retry_after_and_remaining_deadline(sleep)
        wait_or_reschedule(sleep)
~~~

In synchronous Java servlet code, **`Thread.sleep`** ties up threads; under high load, prefer properly designed schedulers/queues or non-blocking retries. For fast-response user flows, avoid retrying across both web and worker layers; return pending status and process asynchronously when safe.

## 6. Idempotency: Mandatory for Write Operations

### 6.1. Timeout Does Not Mean the Server Ignored the Request

Example:

1. Client sends **`RunInstances`** at 10:00:00.
2. Server receives the call and starts provisioning the ECS.
3. Client hits **`readTimeout`** at 10:00:10 and gets no response.
4. App blindly retries as a fresh request at 10:00:11.

Without deduplication, you can provision **two ECS instances**, incurring extra cost and broken state. The same applies to disks, snapshots, network resources, and other mutating operations.

### 6.2. `ClientToken` on Supported ECS APIs

Alibaba Cloud ECS supports **`ClientToken`** on operations such as **`RunInstances`, `CreateInstance`, `CreateDisk`, and `CreateSnapshot`**, per API reference.

Rules:

- Generate **one `ClientToken` per logical operation**—never mint a new token on retries of the same operation.
- Keep business parameters **identical** when reusing a token.
- Never reuse the same token for a different request; the server can reject with **`IdempotentParameterMismatch`**.
- Check length/format constraints in the operation reference.
- After a timeout, prefer **querying resource state** if server outcome is uncertain.
- For APIs lacking `ClientToken`, reconcile using resource IDs/tags, workflow state, and internal business locks.

Structural example:

~~~text
logical_job_id = "provision-dev-user-123-20261129"
client_token = stable_UUID_for_job(logical_job_id)

RunInstances:
    RegionId = region_from_configuration
    InstanceType = approved_instance_type
    Amount = 1
    ClientToken = client_token

On timeout:
    query job/resource state
    only retry same request parameters and same ClientToken
~~~

Switching from a retry to changing instance type/zone due to capacity shortage is a **new business decision**—check token semantics in the API docs. Never reuse an old token with modified parameters expecting the server to accept it as a new request.

### 6.3. Asynchronous Operations and Polling

Several provisioning APIs return success once the **request is accepted**, before the instance reaches **Running** or dependencies are ready. For example, **`RunInstances`** can return instance IDs before the ECS finishes booting.

Sound workflow:

1. Send create command with an idempotency key where supported.
2. Persist the operation ID / instance ID.
3. Poll status via Describe APIs at reasonable intervals—never hammer dozens of polls/sec.
4. Enforce an overall timeout and explicit **pending/failed/needs-reconciliation** states.
5. If a response is lost, look up saved identifiers and reconcile state instead of blindly recreating resources.

## 7. Timeouts: Connect, Read, and Overall Deadlines

### 7.1. Connect Timeout

**Connect timeout** caps how long the HTTP stack waits to establish the TCP handshake. Causes usually include:

- Security group, firewall/NACL, or Kubernetes network policy blocking egress.
- Missing NAT/public path when calling a public endpoint from a private subnet.
- Wrong proxy host/port or dead proxy.
- DNS resolving an IP unreachable from the source network.
- Network path packet loss or severe congestion.

**Connect timeouts are never fixed by increasing `readTimeout`.** First verify the client can reach the target `host:port`.

### 7.2. Read Timeout

**Read timeout** caps how long the HTTP client waits for response bytes after sending the request. Causes include:

- Target API takes longer than the budget to process.
- Slow network or packet loss mid-response.
- Stale connection or proxy/NAT drop.
- Client overload/pool starvation skewing measured latency.
- Write completed server-side while the response was lost or delayed.

**Never increase `readTimeout` arbitrarily.** Measure p95/p99 first and inspect the operation; holding sockets too long starves threads/connections app-wide. For long asynchronous operations, submit the command and poll status per docs rather than holding one HTTP socket open indefinitely.

### 7.3. Java SDK V2 Defaults

Per Java SDK V2.0 **Timeout mechanism** documentation:

| Property | Documented Default | Unit |
| --- | ---: | --- |
| `connectTimeout` | 5,000 | ms |
| `readTimeout` | 10,000 | ms |

Precedence order:

1. **`RuntimeOptions`** on a specific call.
2. **`Config`** when initializing the client.
3. SDK **Defaults**.

~~~java
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.teautil.models.RuntimeOptions;

Config config = new Config();
config.setConnectTimeout(5000);
config.setReadTimeout(10000);

RuntimeOptions runtime = new RuntimeOptions();
runtime.connectTimeout = 3000; // overrides Config for this call
runtime.readTimeout = 15000;
~~~

This shows timeout wiring only; it is **incomplete for initializing a client** without credentials/endpoint. Choose values matching service SLOs and operations. The **Java asynchronous SDK** uses different classes and defaults (e.g., `RequestConfiguration`/`ClientOverrideConfiguration`); do not generalize this table across all Java SDKs.

### 7.4. Overall Deadlines and Multi-Layer Timeouts

A request often crosses:

~~~text
API Gateway / ingress timeout
  -> Spring Boot server timeout
    -> business workflow deadline
      -> Java SDK connect/read timeout
        -> proxy / network / OpenAPI service
~~~

If the business deadline is 3 seconds yet the SDK read timeout is 20 seconds, the servlet keeps waiting long after the caller gave up. With 3 retries at 15 seconds each, total elapsed time far exceeds SLO.

Design:

- Enforce an **overall deadline** per business operation.
- Cap each attempt's timeout to the **remaining deadline**.
- Subtract backoff sleeps from the total budget.
- Separate user-facing synchronous flows from long background operations.
- Avoid running slow cloud resource provisioning synchronously inside user request threads when queues/job statuses work better.

### 7.5. Client Pool Timeouts

Sometimes what looks like a read timeout actually stems from pools/threads:

- Too many tasks waiting for HTTP connections from the client pool.
- Failing to close response streams per SDK/client API rules.
- HTTP keep-alive mismatching NAT/proxy idle timeouts.
- Thread pools or event loops blocked by synchronous retries/sleeps.
- GC pauses or CPU saturation delaying processing.

Collect active/idle connections, pending borrows, thread counts, latencies, and CPU/GC for the active HTTP stack. Never create a **brand-new SDK client per request** when the SDK client is designed for thread-safe reuse per version docs.

## 8. Endpoints: Service, Region, Public, and VPC

### 8.1. An Endpoint Is Not a ResourceId

An endpoint is the host used to invoke a service's OpenAPI. Resources in **Region A** generally require calling the API endpoint supporting that region; targeting another region's host causes resource-not-found, unsupported-endpoint, or routing failures.

Java SDK V2 **Configure endpoints** docs (updated **2026-08-29**) describe two ways:

1. **Set an explicit endpoint:** suited for public or VPC endpoints; recommended when deterministic addressing is required.
2. **Set `regionId`:** when endpoint is unset, the SDK can resolve the product's endpoint by region.

**Never assemble VPC hostnames by guessing one naming pattern.** Formats vary by product; retrieve exact hosts from the **OpenAPI Developer Portal / service endpoint list**.

### 8.2. Example `Config` Using `regionId`

~~~java
import com.aliyun.teaopenapi.models.Config;

Config config = new Config();
config.setRegionId("cn-hangzhou");

// For public endpoints, SDK V2 can resolve
// the endpoint from regionId where supported by the product.
~~~

### 8.3. Example `Config` Using Explicit `endpoint`

~~~java
import com.aliyun.teaopenapi.models.Config;

Config config = new Config();
config.setRegionId("cn-hangzhou");
config.setEndpoint("ecs.cn-hangzhou.aliyuncs.com");

// If using a VPC endpoint, substitute the official VPC host
// published in the product docs; DO NOT guess the host.
~~~

**Endpoints are normally hostnames, not full URLs**; configure HTTPS via the SDK's protocol setting. Never prepend schemes or append ports/paths arbitrarily to the endpoint field when it expects a host.

### 8.4. Typical Endpoint Errors

| Scenario | Likely Symptom | Fix |
| --- | --- | --- |
| Wrong product endpoint | API/action not found | Verify product code and API version |
| Wrong Region ID | `InvalidOperation.NotSupportedEndpoint` or resource not found | Match exact service endpoint/region |
| Service unsupported in region | Operation unavailable | Check supported region list |
| VPC endpoint called from unrouted network | Connect timeout/DNS failure | Verify VPC route/DNS/PrivateLink per product |
| Public endpoint called from private ACK/ECS lacking egress | Connect timeout | Configure NAT/egress gateway/routes per design |
| Using HTTP for HTTPS-only API | SSL/security error | Enable HTTPS with valid TLS certs |
| Hardcoded legacy host | Wrong API route or cert mismatch | Fetch updated endpoint from OpenAPI Portal |
| Proxy rewrites Host/SNI | Unexpected TLS/404/403 | Inspect proxy config and trust |

Some APIs use global endpoints, some regional endpoints, and some VPC/private endpoints. **Never force one DNS template onto every Alibaba Cloud service.**

### 8.5. Verify Endpoints Before Editing the App

1. Record **service code, operation, API version, and target resource region**.
2. Check the product's OpenAPI Portal and supported region list.
3. Confirm whether the client sets **`config.endpoint`** or **`config.regionId`**.
4. Verify whether calls target a public or VPC hostname.
5. From the actual runtime (ECS host, ACK Pod, CI runner), test DNS/TCP/TLS to that host.
6. Edit the endpoint only after confirming requests go to the wrong target.

For **`Specified API is not found`** or **`InvalidOperation.NotSupportedEndpoint`**, raising `readTimeout` or retrying achieves nothing because the target **does not support the operation**.

## 9. Testing DNS, TCP, TLS, and Proxy from the Real Environment

### 9.1. Do Not Test Only from a Laptop

A developer's laptop reaches the Internet, whereas a Java app may run inside a private ACK subnet without NAT. Run checks from the **exact Pod/node/VM or an authorized debug container**, not solely a personal laptop.

Example once a valid ECS endpoint is confirmed:

~~~bash
# Read-only DNS resolution check.
nslookup ecs.cn-hangzhou.aliyuncs.com

# Check HTTPS/TLS path. 400/403 indicates reaching the
# service without sending a signed API request.
curl -v --connect-timeout 5 --max-time 15 \
  https://ecs.cn-hangzhou.aliyuncs.com/

# If OpenSSL is available, inspect TLS handshake/cert chain.
openssl s_client \
  -connect ecs.cn-hangzhou.aliyuncs.com:443 \
  -servername ecs.cn-hangzhou.aliyuncs.com \
  -brief
~~~

Never paste Authorization headers, tokens, or signed URLs into commands shared in chats/logs. **A TLS-level `curl` success does not prove the SDK API call has valid RAM permissions or signatures.**

On Windows:

~~~powershell
Resolve-DnsName ecs.cn-hangzhou.aliyuncs.com
Test-NetConnection ecs.cn-hangzhou.aliyuncs.com -Port 443
~~~

PowerShell cmdlet availability depends on OS/version. In ACK, if containers lack DNS/`curl` binaries, use an **operations-approved debug Pod/container** rather than installing tools directly into production images.

### 9.2. Interpreting Results

| Output | Preliminary Conclusion | Next Investigation |
| --- | --- | --- |
| DNS NXDOMAIN/`UnknownHost` | Wrong host or broken DNS resolver | Endpoint, DNS config, CoreDNS |
| DNS OK, TCP 443 timeout | Routing/egress/firewall | VPC routes, NAT, SG, NetworkPolicy, proxy |
| TCP OK, TLS certificate error | Trust/SNI/CA/proxy TLS inspection | JVM truststore, chain, clock, proxy |
| TLS OK, bare `curl` returns 400/403 | Transport path to API works | Request signing, credentials, operation |
| SDK 403 `Forbidden.RAM` | API denied authorization | RAM policy, role, resource scope |
| SDK 404/unsupported endpoint | Endpoint/region mismatch | Product/region/API reference |
| Fails only under load | Rate limits/pool/NAT/CPU saturation | Metrics, QPS, retries, connection pool |

**Never treat ping failure as proof an endpoint is dead.** Many endpoints drop ICMP while serving HTTPS normally.

### 9.3. Java TLS and System Clocks

Errors like **`SSLHandshakeException`** and **`PKIX path building failed`** can stem from:

- JDK truststore missing needed root/intermediate CAs.
- Corporate proxy performing TLS inspection with a private CA.
- Hostname/SNI mismatching the certificate.
- Host clock skew making certs appear expired or not yet valid.
- TLS policy/ciphers incompatible with an outdated JDK.

Fix via **verified truststores and certificate chains**, supported JDKs, NTP sync, and exact endpoints. **Never enable `ignoreSSL=true` in production** to bypass cert validation; it strips server identity checks and opens MITM risks.

### 9.4. Proxies and `NO_PROXY`

Java SDK V2 supports **`httpProxy`, `httpsProxy`, and `noProxy`** on `Config` or `RuntimeOptions` per SDK docs. `RuntimeOptions` generally takes higher precedence for the given request.

~~~java
import com.aliyun.teautil.models.RuntimeOptions;

RuntimeOptions runtime = new RuntimeOptions();
runtime.httpsProxy = "http://proxy.example.internal:8080";
runtime.noProxy = "127.0.0.1,localhost";
~~~

**`proxy.example.internal`** is a placeholder. If the proxy requires auth, use a secret store—never embed `user:password` in source or logs. Check the exact URL format accepted by the SDK and proxy. Private/VPC endpoints may need to bypass proxies unable to route to VPC networks; never widen `NO_PROXY` recklessly and lose egress controls.

### 9.5. Network Specifics for ECS and ACK

For **ECS**:

- Check VPC routes, vSwitch, SG egress, NACLs, and NAT Gateway.
- Confirm public egress exists when targeting public endpoints.
- Check OS-level DNS resolvers and proxy configurations.
- Monitor SNAT port usage, connection counts, and NAT throughput under load.

For **ACK**:

- Check Pod, node pool, CNI, and Kubernetes NetworkPolicies.
- Check CoreDNS, service mesh/egress gateways, and sidecars.
- Diff a passing Pod against a failing Pod: namespace, node, identity, env vars, routes.
- Verify outbound paths and NAT/egress policies; never assume private Pods have Internet access.

Never leave `0.0.0.0/0` egress open long-term just to "get tests passing." Scope exact hosts, ports, and destinations per approved architecture.

## 10. Credentials and IAM: Errors Easily Mistaken for Endpoint Bugs

### 10.1. Default Credential Chain

Per **Configure credentials for OpenAPI calls (Java SDK)** docs, the default provider chain checks sources such as:

- Java system properties.
- Environment variables.
- OIDC RAM role (when configured).
- Shared credentials profile.
- ECS instance RAM role via instance metadata.
- Credential URI or other SDK-supported providers.

**Precedence matters:** a stale AccessKey in environment variables can win over an attached ECS RAM role, authenticating as an unintended account/role. When failures happen only in production, verify the **actual active identity**, not just the ECS RAM role shown in the console.

### 10.2. Common Signals

| Error | Likely Cause | Check |
| --- | --- | --- |
| `Unable to get credentials from providers` | No valid credential source found | Provider chain and env/profile/role |
| `InvalidAccessKeyId` | Wrong or disabled AccessKey | Account, credential source |
| `SecurityTokenExpired` | Expired STS token | Refresh mechanism, role/OIDC/clock |
| `Forbidden.RAM` | Missing action/resource permission | RAM policy and scope |
| `SignatureDoesNotMatch` | Signature/credential/clock/endpoint mismatch | Signing, proxy rewrite, system time |
| Service-specific 403 | Product policy or resource ACL | Full error code; do not guess from status |

In production ECS, prefer **instance RAM roles and short-lived STS credentials**. On ACK, prefer **OIDC workload RAM roles** per supported deployment patterns. Never hardcode AccessKey Secrets or fall back to root accounts just to resolve errors.

### 10.3. Safe Credential Debugging

1. Confirm which **credential provider** initializes SDK V2/client.
2. Record **identity type** (RAM role, OIDC, env) without logging secrets or tokens.
3. Verify the role/policy grants required actions and resource scope.
4. Check STS expiration and refresh behavior.
5. For 403s, check OpenAPI Troubleshoot/RequestId to identify the denied action.
6. After fixing permissions, verify with **one authorized read-only API** before running mutating calls.

## 11. SDK Versions and Dependency Conflicts

Errors like **`NoSuchMethodError`**, **`NoSuchFieldError`**, and **`ClassNotFoundException`** stem from **dependencies/classpath**, not throttling or endpoints. Mixing multiple Alibaba Cloud SDK modules in Java can introduce conflicting versions of Tea, Darabonba OpenAPI, credentials, or HTTP transports.

Workflow:

~~~bash
# Run in an authorized Java project; dependency inspection only.
mvn dependency:tree

# Verify JDK and Maven versions.
java -version
mvn -version
~~~

Next:

1. Confirm whether the project targets **SDK V2**, **Classic SDK V1**, or the Java async SDK.
2. Check groupId/artifactId/version against official service and SDK docs.
3. Spot duplicate Tea/OpenAPI/httpclient versions on the classpath.
4. Use `dependencyManagement`/BOM if provided and verified compatible.
5. Rebuild with a clean dependency tree; never ignore compile/linkage warnings.
6. Do not tweak endpoints/timeouts when execution fails before making any HTTP call.

**Warning:** Java SDK V2, Classic V1, and async SDKs have **different default timeouts, exception types, and class names**. Code catching **`TeaException`** will not catch Classic V1's **`com.aliyuncs.exceptions.ClientException`**.

## 12. Observability and Operational Metrics for Java SDK Calls

### 12.1. Metrics to Collect

| Conceptual Metric | Minimum Labels | Meaning |
| --- | --- | --- |
| `openapi_requests_total` | `service`, `operation`, `region`, `result` | Calls per operation |
| `openapi_errors_total` | `service`, `operation`, `error_class` | Error breakdown |
| `openapi_throttling_total` | `service`, `operation`, `region` | Detects API rate limits |
| `openapi_latency_ms` | `service`, `operation`, `percentile` | Tunes timeouts, tracks SLO |
| `openapi_retry_attempts` | `service`, `operation`, `attempt` | Catches retry amplification |
| `openapi_connect_errors` | `endpoint_class`/`region` | Connectivity failures |
| `sdk_pool_pending` | `client`/`transport` | Pool contention |
| `pending_cloud_operations` | `operation`/`job_type` | Unfinished workflows |
| `api_quota_headroom` | account-safe label, `operation`, `region` | Remaining headroom when data exists |

**The metric names above are suggested custom instrumentation**, not claims that the Alibaba Cloud SDK emits them natively under those names. Never attach **`RequestId`, raw account IDs, client IPs, tokens, or resource IDs** as high-cardinality Prometheus labels; keep `RequestId` securely in logs/traces instead.

### 12.2. Dashboards and Alerts

Monitor:

- RPS/QPS and throttling ratios per operation–region.
- p50/p95/p99 latency and timeout rates.
- DNS/connect/TLS failures across ECS/ACK environments.
- Retry counts per logical request and actual total attempts.
- Grouped 4xx/5xx error rates.
- Concurrency, queue depth, pending connections, and NAT utilization.
- Count of resource operations stuck in pending state.
- User-facing errors and impacted revenue/business flows.

Alibaba Cloud supports observability via **CloudMonitor, Managed Service for Prometheus, Application Real-Time Monitoring Service (ARMS), SLS, and ActionTrail** when integrated. Instrument the app to emit Java SDK telemetry; never assume service logs capture every client-side timeout.

### 12.3. Illustrative Alert Thresholds

| Condition | Alert Level | Action |
| --- | --- | --- |
| Throttling ratio > 2% for 5 min | Warning | Inspect QPS, rate limits, recent deploys |
| Throttling ratio > 10% with failing requests | Critical | Throttle concurrency, engage queueing |
| Timeout p95 breaches SLO | Warning | Inspect latency, egress, pool, server |
| DNS/connect errors spike on one node | Warning | Inspect network path/node |
| Endpoint/region error post-release | Critical per impact | Pause rollout, check config |
| Retry attempts/request double | Warning | Check double-retries and deadlines |

Thresholds vary by system and are not Alibaba Cloud defaults. For provisioning flows, even small failure rates can be severe if they block autoscaling or incident recovery.

## 13. Runbook A — Throttling After Scaling Up ACK Pods

### 13.1. Symptom

A Spring Boot app on ACK scales from **4 to 20 Pods**. Each Pod polls ECS **`DescribeInstances`** five times/second. Theoretical rate jumps from **20 to 100 requests/second** for the same account/region/operation, excluding console or Terraform usage.

These are illustrative numbers, **not actual limits** of `DescribeInstances`.

### 13.2. Resolution Steps

1. Record **operation, account scope, region, error code, and RequestId** from sample errors.
2. Check Quota Center / API Rate Limits for the operation.
3. Sum QPS across all Pods and external tools, not just one instance.
4. Immediately cut polling frequency if causing failures: widen intervals, batch calls, or cache.
5. Enforce a global rate limiter or split token budgets across replicas.
6. Keep retries bounded with full jitter and realistic deadlines.
7. Review how status polling works after asynchronous operations.
8. Monitor throttling ratio, queue backlog, and business latency post-fix.
9. If legitimate demand still exceeds limits, check whether the API supports quota adjustments and prepare evidence for Alibaba Cloud.

**Avoid:** raising timeouts to hide throttling, adding 10 retries without backoff, scaling up more replicas to "fix it," or using another account's AccessKey to bypass governance.

## 14. Runbook B — Timeouts Occurring Only on ACK or ECS

### 14.1. Symptom

Java SDK OpenAPI calls work from a laptop, yet ACK Pods throw **`SocketTimeoutException: connect timed out`** or **`TeaUnretryableException`**. Sometimes one node succeeds while another fails.

### 14.2. Diagnosis

1. Identify exact host/port the SDK calls and environment differences.
2. From the failing Pod/node, test DNS lookup and HTTPS `curl` to the endpoint **without sending credentials**.
3. If DNS fails: inspect CoreDNS/resolvers, network policies, endpoint hostname.
4. If DNS succeeds yet TCP times out: check NAT Gateway, routes, security groups, NACLs, egress policies, proxies, and SNAT port exhaustion.
5. If TLS handshake fails: check SNI, JVM truststore, JDK version, and proxy TLS inspection.
6. If TCP/TLS passes: check credentials, RAM, service error code, latency, and client connection pools.
7. Compare against a passing Pod: namespace, node, ServiceAccount/OIDC, env vars, proxy, routes, and Java runtime.
8. Fix layer by layer; increase `readTimeout` only with proof a valid operation genuinely needs more time.

### 14.3. When Only `Read timed out` Occurs

Do not confuse read timeouts with connect timeouts. Check:

- Is the API operation a long-running command?
- Did p95 latency rise by time of day or QPS?
- Are proxies resetting idle connections or is NAT overloaded?
- Are thread/connection pools saturated?
- Could the server have already executed the write operation?

For timeouts on **`CreateInstance`**, always **check resource state and `ClientToken`** before retrying to avoid duplicate instances.

## 15. Runbook C — Endpoint/Region Failure After Rollout

### 15.1. Symptom

Post-deploy, the app throws **`InvalidOperation.NotSupportedEndpoint`**, **`Specified API is not found`**, or **`resource not found`** in one region.

### 15.2. Procedure

1. Diff pre/post-deploy configs: `regionId`, `config.endpoint`, service API version.
2. Verify which region actually holds the target resources via authorized inventory.
3. Open the product's OpenAPI Developer Portal and verify supported regions and exact endpoints.
4. Check whether code hardcodes a global host or another region's host.
5. For VPC endpoints, verify exact hostname per official docs and VPC network path.
6. If endpoint is right yet 403 occurs, switch to IAM branch; if timeout occurs, switch to network branch.
7. Deploy the config fix to canary and verify with a read-only operation.
8. Confirm create/update/delete calls target only authorized regions and accounts.

**Avoid:** guessing endpoints via string concatenation or trial-and-error region edits in production. Mutating APIs sent to the wrong region can create real resources and billable usage.

## 16. Hands-On Lab: Classifying Three Failure Groups in Java SDK V2

### 16.1. Safe Setup

Use an approved account/region, Java SDK V2, and **read operations** (e.g., `DescribeRegions`/`DescribeInstances` with permission) or a **mock HTTP server**. Never try to trigger real 429s by spamming live APIs, never spawn duplicate instances, and never disable production egress.

### 16.2. Step 1 — Establish a Passing Baseline

1. Set up JDK and Maven versions matching SDK V2.
2. Configure the default credential chain with an appropriate RAM role/profile or OIDC.
3. Select region and endpoint per product docs.
4. Call one permitted read operation; log latency, RequestId (if present), endpoint host, and SDK version.
5. Verify logs contain **no AccessKeys, tokens, Authorization headers, or sensitive payloads**.

### 16.3. Step 2 — Simulate Throttling at Zero Cost

Use a mock server/test double returning JSON errors shaped like **`Code=Throttling`** with a test-configured HTTP status and fake RequestId. Write tests verifying:

- Client classifies the code correctly without confusing it with ECS quota errors.
- Retries enforce max attempts and jitter—never infinite loops.
- For idempotent write mocks, `ClientToken` remains unchanged across retries.
- Metrics count attempts without logging sensitive fields.
- Once the overall deadline expires, the app returns a controlled failure.

Do not assume every live Alibaba Cloud API returns identical HTTP statuses or mock schemas; align test doubles with the target operation.

### 16.4. Step 3 — Simulate Timeouts

Mock an endpoint that completes TCP yet delays the response past `readTimeout`. Verify:

1. Read timeout triggers at the expected duration.
2. Retries do not blow past the overall request deadline.
3. Duplicate operations are avoided when the server already accepted the request.
4. Connect timeouts log exact exception chains and endpoints.
5. `RuntimeOptions` overrides `Config` as documented.

Never block production networks to induce timeouts; use an authorized mock server or chaos lab.

### 16.5. Step 4 — Verify Endpoints

In the lab:

1. Inspect how the SDK resolves endpoints from `regionId`.
2. For valid hosts, verify DNS/TCP/TLS from the actual runtime environment.
3. Use a nonexistent mock hostname to exercise **`UnknownHostException`**—never send real signed requests to untrusted domains.
4. Cross-check against product endpoints published in OpenAPI Portal.
5. For VPC endpoints, test only official product hosts inside authorized VPCs.

### 16.6. Step 5 — Record an Investigation Table

| Test | Input Signal | Correct Classification | Expected Action |
| --- | --- | --- | --- |
| Throttling | Simulated `Throttling` code | API rate limit | Backoff/rate limiter |
| Read timeout | Server delay > `readTimeout` | Slow response wait | Deadline, check operation state |
| Connect timeout | Unreachable network path | TCP/egress | Check routes/SG/proxy |
| `UnknownHost` | Host fails resolution | DNS/endpoint | Fix host/resolver |
| `NotSupportedEndpoint` | API code from mock/test service | Endpoint/region | Verify product/region |
| `Forbidden.RAM` | Permission-denied code | IAM | Check identity/policy |
| `InvalidParameter` | Validation error | Request | Fix parameters, do not retry |

### 16.7. Step 6 — Completion Evidence

Submission package should contain:

- SDK family/version and minimal dependency tree.
- Credential provider description (no secrets).
- Verified public or VPC region/endpoint.
- Redacted sample logs showing code, RequestId, duration, and attempts.
- Error/operation classification and retry policy table.
- Test results for timeout overrides, retry budgets, and idempotency.
- Dashboard/alert rules per operation and region.
- Escalation runbook and config rollback plan.

## 17. Common Handling Mistakes

1. **Retrying every exception:** repeats 400/403/endpoint errors needlessly.
2. **Enabling retries at multiple layers:** total attempts explode even with small per-layer caps.
3. **Retrying write operations after read timeout without idempotency:** creates duplicate ECS/disks/snapshots.
4. **Only raising timeouts:** hides broken VPC routes or proxies without fixing them.
5. **Confusing resource quotas with API throttling:** requesting resource quota while still breaching QPS.
6. **Testing only from a laptop:** misses ACK Pod DNS/NAT/NetworkPolicy realities.
7. **Guessing VPC hostnames:** service endpoints follow different conventions.
8. **Assuming every HTTP 404 means missing resource:** could be wrong endpoint/region.
9. **Using `ignoreSSL` in production:** drops certificate and server identity checks.
10. **Logging `getLastRequest` verbatim:** risks leaking signed headers, tokens, or payloads.
11. **Hardcoding AccessKeys to fix 403:** creates a security hole instead of fixing RAM roles.
12. **Ignoring credential provider precedence:** stale env AKs shadow attached RAM roles.
13. **Ignoring async operation states:** API success does not mean the resource is Ready.
14. **Skipping RequestId tracking:** blocks OpenAPI Troubleshoot and provider support.
15. **High-cardinality metric labels:** putting RequestId/resource IDs into Prometheus labels.
16. **Mixing Classic SDK and V2 code:** mismatched classes, timeouts, exceptions, and retry semantics.
17. **Failing to check billing/resource state post-retry:** surprises on the invoice.
18. **Unbounded polling:** `Describe*` loops become the throttling cause themselves.

## 18. Pre-Production Checklist for Java SDK Error Handling

- [ ] Identified SDK family (V2, Classic V1, or async), version, and dependency tree.
- [ ] Using default credential chain/RAM roles properly; zero hardcoded AccessKeys.
- [ ] Safe logging in place: service, operation, region, endpoint class, code, RequestId, duration, attempts.
- [ ] Error classification driven by **product API codes**, not HTTP status alone.
- [ ] Rate limits checked per operation/region/account, including multi-Pod traffic and external tools.
- [ ] Batching/caching/rate limiters/queues used to tame polling and bursts.
- [ ] Retrying only allowed transient/throttling errors, with max attempts, full jitter, and deadlines.
- [ ] Avoiding uncoordinated multi-layer retries.
- [ ] Using `ClientToken` or reconciliation on supported write APIs.
- [ ] Connect/read timeouts configured cleanly with `RuntimeOptions` > `Config` > defaults.
- [ ] Enforced overall deadlines and bounded thread/connection pools.
- [ ] Endpoints and regions verified against OpenAPI Portal—no guessed VPC hosts.
- [ ] DNS, TCP, TLS, proxies, NAT, SG, NACL, and NetworkPolicies verified from the real runtime environment.
- [ ] TLS certificate verification strictly enabled in production—no `ignoreSSL`.
- [ ] Dashboards and alerts covering throttling, latency, retries, and connect/TLS errors.
- [ ] Mock/fault-injection tests covering 429, 5xx, timeouts, and endpoint errors.
- [ ] Runbook covers triage, RequestId lookup, escalation, config rollback, and post-incident cost checks.

**Conclusion:** When the Alibaba Cloud Java SDK hits **throttling, timeouts, or endpoint errors**, no single "bump retries" or "bump timeout" knob solves all three. The sound workflow is **gather evidence → classify failing layer → check API code/RequestId → fix rate limits, networking, or endpoints → enforce idempotency → verify with metrics and tests**. Following this approach lets Spring Boot apps on ECS/ACK handle transient faults gracefully without amplifying API load, creating duplicate resources, or compromising security.

## Official References

- [Alibaba Cloud SDK — Java SDK V2.0](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/) — `Config`/`RuntimeOptions` classes and default parameters.
- [Alibaba Cloud SDK — Timeout mechanism for Java V2](https://www.alibabacloud.com/help/en/sdk/developer-reference/timeout-configuration) — Connect/read timeouts and configuration precedence.
- [Alibaba Cloud SDK — Retry mechanism for Java V2](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries) — Default automatic retries and `RuntimeOptions`.
- [Alibaba Cloud SDK — Exception handling in Java V2](https://www.alibabacloud.com/help/en/sdk/developer-reference/exception-handling) — `TeaException`, `TeaUnretryableException`, and `RequestId`.
- [Alibaba Cloud SDK — Configure endpoints](https://www.alibabacloud.com/help/en/sdk/developer-reference/endpoint-configuration) — Region, public/VPC endpoints, and host selection.
- [Alibaba Cloud SDK — Java FAQ](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq) — Common Java failures and troubleshooting.
- [Alibaba Cloud SDK — Credentials for Java](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) — Default provider chain, ECS RAM Role/OIDC.
- [Alibaba Cloud SDK — Proxy configuration Java V2](https://www.alibabacloud.com/help/en/sdk/developer-reference/proxy) — `Config`, `RuntimeOptions`, `noProxy`.
- [Alibaba Cloud ECS — API throttling](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-throttling) — Per-operation and per-region rate limits.
- [Alibaba Cloud ECS — Idempotency](https://www.alibabacloud.com/help/en/ecs/developer-reference/how-to-ensure-idempotence) — `ClientToken` and safe retries.
- [OpenAPI Explorer — Get RequestId](https://www.alibabacloud.com/help/en/openapi/support/how-to-get-requestid) — Diagnostics and tracing.
- [OpenAPI Explorer — Troubleshooting](https://www.alibabacloud.com/help/en/openapi/troubleshooting) — Looking up error codes and RequestId.

**Applicability limits:** Class names, parameters, defaults, API statuses, and limits here must be cross-checked against your active **Java SDK family/version, product, API operation, region, and environment**. Example QPS thresholds and timeout numbers are for instruction, not universal SLAs or Alibaba Cloud limits.
