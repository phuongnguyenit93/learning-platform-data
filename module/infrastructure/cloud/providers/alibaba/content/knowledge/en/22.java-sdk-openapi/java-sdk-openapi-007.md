# Pagination, Rate Limiting, and Controlling API Request Volume on Alibaba Cloud in Java

## 1. Context: A Single Resource Read Can Turn into Thousands of Requests

A learning platform deploys **Spring Boot** applications across **ECS**, **ACK**, and **SAE** on Alibaba Cloud. Every few minutes, an operations service collects ECS instances across approved regions, syncs infrastructure metadata into RDS, and builds a cost dashboard. Initially, the account had only 18 instances, so one `DescribeInstances` call seemed enough. As resources scale into the thousands, the application runs into three error groups:

1. **Missing data due to forgotten pagination.** The API returns a subset by default; the dashboard mistakenly believes only 10 instances exist.
2. **Quota exhaustion from over-calling.** Every ACK Pod runs its own schedule, hitting the same OpenAPI in the same account and region. Combined with Terraform, CLI, and console traffic, ECS returns `Throttling`.
3. **Retries make matters worse.** On every timeout or throttle, workers retry immediately—and restart from page one—multiplying total requests far beyond what is needed.

This lesson, **"Pagination, Rate Limiting, and Controlling API Request Volume"**, belongs to the **Java SDK and OpenAPI** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The broader module covers building and operating Alibaba Cloud apps from RAM/VPC/ECS/OSS/RDS to containers, serverless, and event integration with security, scalability, observability, and cost control. This topic solves **how to read complete datasets without overloading services or burning quotas**.

### 1.1. Learning Objectives

After this lesson, you can:

1. Identify **cursor pagination** (`NextToken/MaxResults`) and **page-number pagination** (`PageNumber/PageSize`).
2. Use the pagination style **recommended in 2026** by ECS `DescribeInstances` documentation.
3. Write Java SDK V2.0 loops with clear termination conditions, guarding against repeated tokens, duplicate records, and infinite loops.
4. Explain why `TotalCount` can be **invalid** in token mode and why it must not serve as a universal stop condition.
5. Distinguish API **rate limits/quotas**, request concurrency, network timeouts, and pagination bugs.
6. Look up **Quota Center → API Rate Limits** instead of guessing one fixed QPS across every account/region.
7. Design **client-side pacing**, bounded retries, exponential backoff + jitter, and shared budgets across multiple workers/Pods.
8. Calculate a **request budget** from resource counts, page size, region count, refresh intervals, and retry attempts.
9. Optimize with **filters, batching, caching, event-driven inventory**, checkpoints, and bounded scanning.
10. Measure `request_count`, `throttled_count`, `page_count`, latency, cursor failures, cache freshness, and cost/egress.
11. Classify `TeaException`/`TeaUnretryableException`, avoiding retries on IAM, parameter, endpoint, or pagination-mode errors.
12. Complete three labs: token pagination, pure-Java quota simulation, and safe multi-replica Spring Boot coordination.

### 1.2. Scope and Conventions

- Uses **Java 17**, **Alibaba Cloud Java SDK V2.0 (Darabonba/Tea)**, centered on **ECS OpenAPI 2014-05-26**, method `DescribeInstances`.
- All resource IDs and account/region names are learning examples, not tested live environments.
- Limits, APIs, and error codes reflect Alibaba Cloud documentation as of **29/11/2026**. Verify **region, product, API version, SDK artifact, and Quota Center** before deploying.
- Code snippets are clearly marked as **illustrative code**, **integration-ready**, or **pseudocode**; Java V2.0 examples use the exact `com.aliyun.ecs20140526.models.*` models.
- Never submit AccessKeys/STS tokens, never use root accounts, and never run commands creating/deleting ECS or scanning entire production accounts just for labs.
- **Never treat one region's default quota as universal across all regions**; ECS rate limits vary by API, region, account, and active policies.

## 2. Request Management Pipeline: Three Different Limits

### 2.1. Diagram from Scheduler to OpenAPI

~~~mermaid
flowchart LR
    S["Spring Boot scheduled inventory<br/>ECS/ACK/SAE"] --> B["Request budget<br/>deadline, max pages, max records"]
    B --> Q["Rate limiter<br/>account + region + operation"]
    Q --> C["Concurrency cap<br/>in-flight requests"]
    C --> SDK["Alibaba Cloud Java SDK V2.0"]
    ID["RAM role / OIDC / STS"] --> SDK
    SDK --> API["ECS OpenAPI<br/>DescribeInstances"]
    API --> RESP["Instances + NextToken<br/>or TeaException"]
    RESP --> P["Cursor + de-dup + checkpoints"]
    P --> B
    P --> CACHE["Cache / RDS inventory<br/>with freshness stamp"]
    OBS["Metrics / logs / alerting"] -.-> Q
    OBS -.-> API
    OBS -.-> CACHE
~~~

| Concept | Unit | Question to Answer |
| --- | --- | --- |
| **Pagination** | Records/page, pages | How many items does one call fetch, and when is data exhausted? |
| **API rate limit** | Calls per time window | How many calls are allowed for this account/region/API? |
| **Concurrency** | In-flight requests | How many HTTP calls are waiting concurrently? |
| **Retry budget** | Attempts / duration | How many times may a failure retry before giving up? |
| **Scan budget** | Max pages, max records, deadline | Maximum resources one sync run may consume? |
| **Freshness SLA** | Data staleness | How old can the cached snapshot displayed on the dashboard be? |
| **Cloud resource quota** | Count of ECS/vCPU/disks | Can more resources be created? **Not synonymous** with API request quota. |

**Reducing concurrency does not automatically cap QPS**: one fast thread can issue 100 requests/s. Conversely, capping at 5 QPS does not guarantee only one in-flight request if each call takes 10 seconds.

### 2.2. Four Similar-Looking Failures Requiring Different Actions

| Symptom | Failure Layer | Remediation |
| --- | --- | --- |
| Only 10 items returned each time | Pagination/default page size | Read `NextToken`/next page |
| `Throttling` | ECS API quota | Slow down, backoff, coordinate callers |
| `Throttling.PageNumberLimited` | `PageNumber` mode restricted | Switch to `NextToken/MaxResults` |
| HTTP timeout/TLS/DNS | Network/client deadline | Check endpoint, timeouts, network path; controlled retry |

Never fix `Throttling.PageNumberLimited` by incrementing `PageNumber` or granting `AliyunECSFullAccess`. Never fix timeouts by raising page size without measuring response latency.

## 3. 2026 ECS Pagination API: Token Mode Is Preferred

### 3.1. Two Query Modes

Official **`DescribeInstances`** docs updated **10/09/2026** state:

| Mode | Request Fields | Continuation Criteria | Recommendation |
| --- | --- | --- | --- |
| **Cursor/token** | `MaxResults`, then `NextToken` | Pass `NextToken` returned from previous call | **Preferred** |
| **Offset/page number** | `PageNumber`, `PageSize` | Relies on page index/`TotalCount` per API | **Being deprecated** for `DescribeInstances` |

Within **a single request**, use **only one pagination style**. In `DescribeInstances`, once `MaxResults` or `NextToken` is specified, `PageNumber`/`PageSize` no longer behave as expected; per API docs, **`TotalCount` becomes invalid** in token mode. This is crucial when writing loop termination logic.

**Older ECS FAQs still mention `PageNumber/PageSize`**, because not every operation has migrated to tokens. Never generalize from one API across the entire product portfolio.

### 3.2. How Cursors Work

~~~mermaid
sequenceDiagram
    participant C as Java inventory worker
    participant ECS as ECS DescribeInstances
    C->>ECS: MaxResults=100, RegionId=ap-southeast-1
    ECS-->>C: Instances page 1, NextToken=t1
    C->>C: Store/dedup page 1
    C->>ECS: MaxResults=100, NextToken=t1
    ECS-->>C: Instances page 2, NextToken=t2
    C->>C: Store/dedup page 2
    C->>ECS: MaxResults=100, NextToken=t2
    ECS-->>C: Instances page 3, NextToken absent/empty
    C->>C: Complete scan, publish snapshot
~~~

- **First call:** pass `MaxResults`, **do not pass `NextToken`**.
- **Subsequent calls:** pass the exact token returned previously; never compute tokens yourself.
- **When `NextToken` is absent/blank:** no more pages exist.
- **If a token repeats or requests exceed `maxPages`:** abort **with an alert/exception** instead of looping forever.
- **If a page is empty yet `NextToken` is present:** do not stop automatically; APIs may return empty filtered pages due to filtering/consistency. Follow the cursor contract.
- **If the API reports an invalid/expired token:** follow retry/rescan policy; never alter the token string.

### 3.3. Page Size Limits for `DescribeInstances`

Per 2026 `DescribeInstances`:

- `MaxResults` **maximum 100**.
- If omitted or below 10: **defaults to 10** per docs.
- If greater than 100: normalized to 100 per docs.
- Legacy `PageSize` also has caps, but never mix it with `MaxResults`.
- Pick explicit values like 10, 20, 50, 100 **based on latency/response size**, not blindly maximizing every API.

**Do not assume `pageSize=500` returns 500 instances.** When the API cap is 100, sending 500 gets clamped to 100 or errors depending on the service.

### 3.4. Key Response Fields

~~~json
{
  "RequestId": "req-example",
  "Instances": {
    "Instance": [
      {"InstanceId": "i-demo-001"},
      {"InstanceId": "i-demo-002"}
    ]
  },
  "NextToken": "opaque-cursor-example"
}
~~~

This is a **condensed response structure** for clarity, not live data or full ECS metadata. **The token is an opaque string**; never parse it as an offset, assign meaning to its bytes/format, or expose it in public URLs.

### 3.5. The `TotalCount` Trap

Do not write:

~~~java
// WRONG in token mode for DescribeInstances:
if (receivedItems >= response.getBody().getTotalCount()) {
    break;
}
~~~

Because `TotalCount` can be invalid when using `NextToken/MaxResults`. Right way:

~~~java
String token = response.getBody().getNextToken();
if (token == null || token.isBlank()) {
    // End of cursor scan.
    break;
}
~~~

**`getNextToken()` is an accessor on SDK models supporting token pagination**, not a method on every Alibaba Cloud API. For APIs supporting only page numbers, use their respective stop logic.

### 3.6. Pagination Tokens Are Not Auth Tokens

| String | Source | Nature |
| --- | --- | --- |
| `NextToken` | API listing response | Opaque pagination cursor |
| STS security token | RAM/STS credentials provider | Secret used to sign OpenAPI requests |
| OAuth access token | External identity provider | AuthN/AuthZ for corresponding APIs |
| Application resume token | Job checkpoint store | Internal metadata for resuming jobs |

Never pass `NextToken` as an AccessKey or put an STS token into `setNextToken`. Although a cursor is not a login credential, it **can reveal query state**, so log it hashed/redacted and apply least privilege.

## 4. Calculate Request Counts Before Writing Loops

### 4.1. Basic Formula

For a listing API with `N` total items and `P` items per page:

\[
\text{Ideal pages} = \left\lceil \frac{N}{P} \right\rceil
\]

Suppose there are **2,450 ECS instances**:

| `MaxResults` P | Ideal Minimum Requests | Compared to P=10 |
| ---: | ---: | ---: |
| 10 | 245 | 1× |
| 20 | 123 | ~2× fewer |
| 50 | 49 | 5× fewer |
| 100 | 25 | 9.8× fewer |

**This is a mathematical example**, not an ECS benchmark. Actual requests can be higher due to retries, filters, instance churn, or partially filled pages.

### 4.2. Total Multi-Region API Workload

Suppose three regions each hold 2,450 items and use `MaxResults=100`:

~~~text
Per-region full scan = ceil(2450 / 100) = 25 requests
Three regions        = 3 × 25 = 75 requests / scan
Every minute         = 75 requests/minute
Every 10 seconds     = 450 requests/minute

If 8 replicas independently scan:
Every minute         = 8 × 75 = 600 requests/minute
Every 10 seconds     = 8 × 450 = 3,600 requests/minute
~~~

**Note:** ECS quotas are tracked per **API action + account + region**, so three regions do not necessarily share the same bucket; however, eight replicas reading the same region compete directly with one another and with all other callers.

### 4.3. Request Amplification from Retries

Suppose 25 pages normally take 1 request each; 5 pages fail and each retries twice more:

~~~text
Base requests             = 25
Extra retries             = 5 × 2 = 10
Actual attempts           = 35
Retry amplification factor = 35 / 25 = 1.4
~~~

With multiple layers (SDK retry + Spring Retry + scheduled-job retry), attempts multiply. **A retry budget must account for all layers**, preventing unexpected 3×3×3 attempts.

### 4.4. Bound Every Scan

Beyond page size caps, enforce:

- `maxPages` (e.g., 100 for labs).
- `maxItems` (e.g., 5,000 for labs).
- `deadline` (e.g., 2 minutes).
- `maxAttemptsPerPage` (e.g., 3).
- `minIntervalBetweenCalls` (based on observed quota).
- `maxConcurrentCalls` per account/region/action.
- `cacheTTL` and `staleWhileRevalidate` per business SLA.
- `scanId`, `startedAt`, and `completedAt` to distinguish complete snapshots from partial runs.

**Never publish an incomplete inventory as a complete snapshot.** When halted by `maxPages`/deadline/quota, mark `PARTIAL` or retain the last successful snapshot.

## 5. Preparing Java SDK V2.0 and ECS Read Permissions

### 5.1. Why Choose SDK V2.0?

Alibaba Cloud has multiple Java SDK generations:

| Generation | Common Artifact/Client | Code Pagination API |
| --- | --- | --- |
| **Classic Java SDK V1.0** | `aliyun-java-sdk-core`, `DefaultAcsClient` | Legacy request/response, separate core retry policy |
| **Java SDK V2.0 sync** | `com.aliyun:ecs20140526`, `com.aliyun.ecs20140526.Client` | `DescribeInstancesRequest.setMaxResults`/`setNextToken` |
| **Java Async SDK** | `com.aliyun:alibabacloud-ecs20140526`, `AsyncClient` | Builder/`CompletableFuture` and separate retry config |

This lesson uses **synchronous V2.0** to keep request ordering and request budgets explicit. Never copy `RetryPolicy` from Classic V1.0 or Async SDK assuming it affects V2.0 Tea `RuntimeOptions`.

### 5.2. Pinned Maven Dependencies

Example Java 17 Maven project:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.learning</groupId>
  <artifactId>alibaba-openapi-pagination-lab</artifactId>
  <version>1.0.0-SNAPSHOT</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>com.aliyun</groupId>
      <artifactId>ecs20140526</artifactId>
      <version>8.11.5</version>
    </dependency>
    <dependency>
      <groupId>com.aliyun</groupId>
      <artifactId>credentials-java</artifactId>
      <version>1.0.8</version>
    </dependency>
  </dependencies>
</project>
~~~

**Both versions were published in 2026** and serve as pinned build examples, not assertions of "latest" at all times. Check artifact availability, CVEs, Java compatibility, and the dependency tree when integrating a Spring Boot BOM. Tea dependencies are usually pulled transitively by product SDKs; avoid injecting incompatible overrides.

### 5.3. Identity and Networking

Initialize the Credentials Client with the **default credential provider chain**:

~~~java
com.aliyun.credentials.Client credentials =
        new com.aliyun.credentials.Client();

com.aliyun.teaopenapi.models.Config config =
        new com.aliyun.teaopenapi.models.Config()
            .setCredential(credentials)
            .setRegionId("ap-southeast-1")
            .setEndpoint("ecs.ap-southeast-1.aliyuncs.com")
            .setProtocol("HTTPS");

com.aliyun.ecs20140526.Client client =
        new com.aliyun.ecs20140526.Client(config);
~~~

- On **ECS**, prefer an instance RAM role with auto-refreshing STS credentials.
- On **ACK**, prefer OIDC/RRSA/workload identity where supported rather than using the node RAM role as cluster-wide default permissions.
- In local labs, use a RAM principal/temporary credentials per organizational policy; **never hardcode AccessKeys** into Java/Git.
- Requires RAM action **`ecs:DescribeInstances`** with applicable resource/region restrictions and network reachability to public or VPC endpoints.
- **Public ECS Singapore**: `ecs.ap-southeast-1.aliyuncs.com`. **VPC**: `ecs-vpc.ap-southeast-1.aliyuncs.com`, after verifying private DNS/routing from the runtime.
- Data-plane SDKs for OSS, Kafka/RocketMQ brokers, and ECS OpenAPI **do not share endpoints/protocols**.

### 5.4. Default Retries in Java SDK V2.0

Per Java SDK V2.0 **Retry mechanism** docs:

- `RuntimeOptions.autoretry` defaults to **false**.
- When enabled, `maxAttempts` limits maximum attempts per version/docs.
- Built-in retry primarily handles **network exceptions**; business errors like invalid parameters or RAM denies will not "fix themselves."
- **Application-level throttling** needs **explicit handling**; do not rely on `autoretry=true` to handle every `TeaException` properly.
- `RuntimeOptions` applies per request and takes precedence over certain `Config` fields like timeouts.

In examples implementing **application-level retries for 429/throttling**, intentionally set `runtime.autoretry=false` so **two retry layers do not stack unpredictably**. If using SDK retries for network errors, include actual attempts in quota metrics.

## 6. Standard Java `NextToken` Loop: No Lost Pages, No Infinite Loops

### 6.1. Invariants

A safe pagination loop must guarantee:

1. Identical **region, filters, `MaxResults`, identity/endpoint** throughout one scan.
2. **Each API call constructs a new request object**, never mutating a shared request across threads.
3. First page **omits `NextToken`**.
4. Subsequent pages pass the exact token returned by the server.
5. Never stop merely because a page returned fewer than `MaxResults` or based on `TotalCount`.
6. Never accumulate unbounded lists in memory at large scale; stream/commit per page.
7. Never repeat the same token outside a deliberate retry policy.
8. Enforce `maxPages`, deadline, `maxItems`, and cancellation.
9. Mark `COMPLETE` only when the server returns **no next token**.
10. On error, **retain the incomplete page's token**, never advancing artificially.

### 6.2. Java Implementation: Bounded Read-Only Scan

Below is a **complete educational Java class**. It pages via `NextToken`, extracts `InstanceId`, guards against repeated tokens, and enforces `maxPages`/`maxItems`/deadline. Real integration requires the `ecs20140526`/`credentials-java` dependencies from section 5 and appropriate permissions.

~~~java
package com.example.learning.alibaba;

import com.aliyun.ecs20140526.Client;
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;
import com.aliyun.ecs20140526.models.DescribeInstancesResponseBody;
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.teautil.models.RuntimeOptions;

import java.time.Duration;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class EcsTokenPaginationExample {
    private static final String REGION = "ap-southeast-1";
    private static final int PAGE_SIZE = 100;
    private static final int MAX_PAGES = 100;
    private static final int MAX_UNIQUE_IDS = 5_000;

    public static void main(String[] args) throws Exception {
        com.aliyun.credentials.Client credentials =
                new com.aliyun.credentials.Client();

        Config config = new Config()
                .setCredential(credentials)
                .setRegionId(REGION)
                .setEndpoint("ecs.ap-southeast-1.aliyuncs.com")
                .setProtocol("HTTPS");

        Client ecs = new Client(config);
        List<String> ids = scan(ecs, Duration.ofMinutes(2));

        // Print count only; never dump private/public IP metadata.
        System.out.println("Complete ECS scan. Unique instances=" + ids.size());
    }

    static List<String> scan(Client ecs, Duration maxDuration)
            throws Exception {
        if (maxDuration.isNegative() || maxDuration.isZero()) {
            throw new IllegalArgumentException("deadline must be positive");
        }
        long start = System.nanoTime();
        long budgetNanos = maxDuration.toNanos();

        String nextToken = null;
        Set<String> visitedTokens = new HashSet<>();
        Set<String> seenIds = new HashSet<>();
        List<String> ids = new ArrayList<>();

        RuntimeOptions runtime = new RuntimeOptions();
        runtime.autoretry = false; // One attempt per page; outer retry later.
        runtime.connectTimeout = 5_000;
        runtime.readTimeout = 10_000;

        for (int page = 1; page <= MAX_PAGES; page++) {
            if (System.nanoTime() - start >= budgetNanos) {
                throw new IllegalStateException("Scan deadline reached");
            }

            DescribeInstancesRequest request = new DescribeInstancesRequest()
                    .setRegionId(REGION)
                    .setMaxResults(PAGE_SIZE);
            // Do NOT mix PageNumber/PageSize with token fields.
            if (nextToken != null && !nextToken.isBlank()) {
                if (!visitedTokens.add(nextToken)) {
                    throw new IllegalStateException("Repeated request token");
                }
                request.setNextToken(nextToken);
            }

            DescribeInstancesResponse response =
                    ecs.describeInstancesWithOptions(request, runtime);
            DescribeInstancesResponseBody body = response.getBody();
            if (body == null) {
                throw new IllegalStateException("Missing ECS response body");
            }

            var group = body.getInstances();
            var items = group == null ? null : group.getInstance();
            if (items != null) {
                for (var instance : items) {
                    if (instance == null || instance.getInstanceId() == null) {
                        continue;
                    }
                    if (seenIds.add(instance.getInstanceId())) {
                        ids.add(instance.getInstanceId());
                        if (ids.size() > MAX_UNIQUE_IDS) {
                            throw new IllegalStateException(
                                    "Too many records for one lab scan");
                        }
                    }
                }
            }

            String returnedToken = body.getNextToken();
            // TotalCount is not reliable for token mode: do NOT use it.
            if (returnedToken == null || returnedToken.isBlank()) {
                return List.copyOf(ids); // Only this is COMPLETE.
            }
            if (returnedToken.equals(nextToken)
                    || visitedTokens.contains(returnedToken)) {
                throw new IllegalStateException("Stuck pagination cursor");
            }
            nextToken = returnedToken;
        }
        // Never present truncated data as a complete inventory snapshot.
        throw new IllegalStateException("MAX_PAGES reached: scan incomplete");
    }
}
~~~

### 6.3. Code Analysis

- `getInstances().getInstance()` reflects the nested list structure of the **Java V2.0** ECS response model; do not mix with **Classic SDK V1.0** response styles.
- `getNextToken()` drives iteration. Partial/short pages do not terminate the loop.
- `HashSet visitedTokens` catches repeated-token bugs; tracking tokens issued in the current scan prevents infinite loops.
- `seenIds` prevents duplicate entries when inventory changes or pages overlap.
- `maxPages` and deadline guard against runaway loops or stalled jobs.
- `List.copyOf(ids)` is returned only when **no token remains**. Mid-scan errors must not be swallowed to return partial data.
- `PAGE_SIZE=100` is the ECS `MaxResults` cap, not universal across all APIs.
- `RuntimeOptions.autoretry=false` means the demo does not auto-retry; production adds caller-level throttle-aware retries + pacing covered next.

### 6.4. Improvements Needed for Production

The example above **collects all IDs in RAM** and lacks rate limiting; that simplification isolates cursor mechanics. For production:

1. Apply a **rate limiter/call budget** before each API invocation.
2. Persist each page to a staging inventory table tagged with `scanId` instead of holding millions of rows in RAM.
3. Configure `maxAttempts` and dedicated retry classifications.
4. Save checkpoints **after committing each page**; on resume from a stored token, deduplicate by instance ID.
5. Verify source/region filters remain unchanged throughout a scan.
6. Use a **single coordinator** or global distributed limiter so multiple Pods do not scan redundantly.
7. Record `RUNNING/COMPLETE/PARTIAL/FAILED` status and timestamps; promote snapshots only when complete.
8. Test high record counts, duplicate IDs, empty pages, token loops, timeouts, and invalid tokens.

### 6.5. When `NextToken` Expires or Becomes Invalid

There is no guarantee that every Alibaba Cloud API cursor acts as a permanent snapshot token. **Do not assume tokens are safe to store in RDS and resume weeks later.** Design:

~~~mermaid
flowchart TD
    START["Load approved scan checkpoint"] --> EXPIRE{"Cursor valid and same query context?"}
    EXPIRE -->|"Yes"| PAGE["Fetch next page with same token"]
    EXPIRE -->|"No"| RESTART["Start new scan from first page<br/>new scanId"]
    PAGE --> COMMIT["Upsert page idempotently into scan staging"]
    COMMIT --> TOKEN{"NextToken present?"}
    TOKEN -->|"Yes"| CP["Commit checkpoint and continue"]
    CP --> PAGE
    TOKEN -->|"No"| DONE["Mark scan COMPLETE<br/>atomic snapshot promotion"]
    RESTART --> PAGE0["First page: MaxResults only"]
    PAGE0 --> COMMIT
~~~

Before resuming a checkpoint, verify **account, region, action, filters, `MaxResults`, and identity scope**. If any changed, **never reuse the old query's `NextToken`**. When an API does not support long-lived resume, prefer **restart + idempotent upsert + reconciliation**.

## 7. `PageNumber/PageSize`: Legacy APIs and Migrating to Tokens

### 7.1. When Is Page Numbering Still Needed?

Some Alibaba Cloud APIs do not yet support `NextToken`, or legacy systems still rely on `PageNumber/PageSize`. ECS FAQ docs note:

- First page uses `PageNumber=1`.
- `PageSize` typically defaults to 10 and caps at 100 for many ECS Describe operations.
- `TotalCount` may be used on certain responses to compute page counts when **confirmed valid by the API contract**.
- **Specifically for `DescribeInstances` in 2026**, `NextToken/MaxResults` is recommended, and legacy usage can trigger `Throttling.PageNumberLimited`.

**Do not build new batch scans using `PageNumber`** for `DescribeInstances` just because an older blog post used it.

### 7.2. Legacy Style Example (For Reading and Maintenance Only)

~~~java
// LEGACY example only; prefer token mode for DescribeInstances 2026.
int pageNumber = 1;
int pageSize = 50;

var request = new DescribeInstancesRequest()
    .setRegionId("ap-southeast-1")
    .setPageNumber(pageNumber)
    .setPageSize(pageSize);

// Do NOT set MaxResults or NextToken on this legacy request.
var response = ecs.describeInstancesWithOptions(
    request, new RuntimeOptions());

// Only if this operation/mode documents TotalCount as valid:
var count = response.getBody().getTotalCount();
~~~

This is **a single-call illustration** to contrast request models. Do not turn it into a full scan if the API restricts this mode.

### 7.3. Drawbacks of Offset/Page-Number Pagination

Suppose each page holds 3 entries:

~~~text
At T1: [A, B, C | D, E, F | G, H, I]
Read page 1 → A,B,C

Then a new item X is inserted at the front:
At T2: [X, A, B | C, D, E | F, G, H | I]
Read page 2 → C,D,E (C repeated)

Then B is deleted:
At T3: [X, A, C | D, E, F | G, H, I]
Read page 3 → G,H,I (F was skipped)
~~~

This illustrates **shifting datasets**, not a claim about exact ECS internal sorting/consistency. It shows why page-number queries over changing sets can **duplicate or skip records**, especially without stable sort guarantees.

### 7.4. Does Token Mode Guarantee Snapshot Consistency?

**Not by default.** A cursor is just a traversal method. Unless API docs promise snapshot isolation, resource changes between pages can still produce duplicates/gaps, expired tokens, or shifting totals.

When business logic needs accurate inventory:

- Key records uniquely on `(account, region, instanceId)`.
- Stamp rows with `scanId` and `observedAt`.
- Never immediately delete instances missing from an errored/partial scan.
- Before deleting/cleaning up based on inventory, require **at least one complete scan plus re-verification**.
- Cross-check with event-driven resource change tracking/ActionTrail where coverage is supported.
- If an operation documents update-time filters or stable sorting, rely strictly on documented semantics rather than assuming them.

### 7.5. Migration Checklist

1. Locate code calling `setPageNumber`/`setPageSize`.
2. Check whether the API operation supports `NextToken`/`MaxResults`.
3. Ensure no request mixes both modes simultaneously.
4. Replace `pageNumber++` loops with `nextToken = response.nextToken`.
5. Remove `TotalCount`-based termination logic in token mode.
6. Add `maxPages`/deadline/dedup/checkpoint tests.
7. Test `Throttling.PageNumberLimited`, invalid cursors, and empty pages.
8. Reduce request counts by picking an appropriate `MaxResults`.
9. Measure actual `requests_per_scan` before and after migration.
10. Roll out via canary without running two parallel full scans in the same account/region.

## 8. ECS API Rate Limits: Account + Region + Operation

### 8.1. How Limits Work in Practice

Per **ECS API call throttling** docs updated **25/06/2026**:

- Each ECS API operation has its own limit, which can differ by **region**.
- Total calls for an action/region are counted across the **Alibaba Cloud account**, not per individual RAM user or Pod.
- ECS Console, RAM users, SDK/CLI, and Terraform/Ansible all share the same consumption pool.
- Throttling an action in region A does not necessarily affect other actions or the same action in region B.
- Docs describe minute-based windows: if a limit is hit during minute **T**, the operation cannot be called again until minute **T+1**. Do not expect an immediate retry 100 ms later to succeed.

**Crucial note:** 10 ACK Pods using 10 different RAM roles can still exhaust the same `DescribeInstances` quota in an account/region.

### 8.2. Looking Up Limits in Quota Center

1. Sign in to **Quota Center**.
2. Select **API Rate Limits** → **Elastic Compute Service**.
3. Choose the target **region**, e.g., Singapore.
4. Search **API Name = DescribeInstances**.
5. Record the quota and time window (e.g., formatted like `200/60(s)` or `5/1(s)`, **merely illustrating how to read it**).
6. Check whether a quota increase can be requested.
7. Reserve headroom for console, CI/CD, and other callers.

**Never treat `200/60(s)` as the official default quota for `DescribeInstances`.** Read actual limits from the console/API docs for the exact region.

### 8.3. Rate Limits Differ from Resource Quotas

| Limit | What It Controls | Example Consequence |
| --- | --- | --- |
| API rate limit | Calls within a window | `Throttling`, request rejected |
| ECS vCPU quota | Total vCPUs within scope | Cannot create instances |
| Security group quota | Number of security groups | Cannot create more SGs |
| EBS API rate limit | Separate block-storage API | EBS operations throttled |
| SDK `maxAttempts` | Client retry cap | Single invocation stops retrying beyond budget |
| Scan `maxPages` | App work budget | Scan marked partial/incomplete |

**Manage ECS quotas** docs updated **20/08/2026** state that **ECS API rate limits v2014-05-26 currently do not support quota increase requests**, whereas **EBS rate limits v2021-07-30** do have an increase process where supported. Optimizing request volume is the first line of defense.

### 8.4. `Throttling` Errors Are Not Just About QPS

- `Throttling`: slow down, back off, and check Quota Center.
- `Throttling.PageNumberLimited`: switch from `PageNumber/PageSize` to `NextToken/MaxResults`.
- `UnauthorizedOperation`/`InvalidParameter`: fix permissions/requests; never keep retrying.
- `SSLHandshakeException`/DNS/timeouts: investigate networking, endpoints, TLS.
- `QuotaExceeded` on ECS creation: likely a **resource quota**, not an OpenAPI call-rate quota.

### 8.5. Recovering from Throttling

ECS API throttling docs advise **not flooding** while throttled; you may probe cautiously, such as **1 request/second**, to test recovery over time. That is recovery guidance, **not a universal QPS quota**. If blocked for a minute window, account for window resets, add jitter, and avoid all workers retrying simultaneously at the top of the minute.

### 8.6. Fixed Windows, Bursts, and Client-Side Pacing

Suppose a **hypothetical** limit is 120 calls/60 seconds: blasting 120 requests in the first second still stays under the 60s total yet can trigger burst throttles. You should:

- Smooth out call rates.
- Add jitter when schedulers fire.
- Bound concurrency.
- Reserve 20–40% headroom as a **hypothetical risk/capacity margin**, not an Alibaba-guaranteed threshold.
- Use server quota headers/debug only if supported by the operation and verified in the SDK.

## 9. Java Client-Side Rate Limiting

### 9.1. Choosing an Algorithm

| Algorithm | Strength | Use When |
| --- | --- | --- |
| Fixed-interval pacing | Zero bursts, simple | Sequential scans |
| Token bucket | Allows small controlled bursts | Uneven workloads |
| Sliding window | Tracks calls over a rolling window | Requests/time quotas |
| Distributed limiter | Shares one budget across Pods/apps | Multi-replica production |
| Semaphore | Caps in-flight requests | Network/connection pools |
| Retry budget | Caps retry attempts | Transient errors and throttling |

**A concurrency-limiting semaphore does not cap QPS.** One thread finishing quickly can still make 100 calls/s at concurrency 1.

### 9.2. Pure Java 17 `RequestPacer`

This is **pure Java**, using `System.nanoTime()` to reserve a slot per request. It regulates only **a single JVM** and cannot enforce server-wide quotas across multiple Pods.

~~~java
package com.example.learning.rate;

import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;

public final class RequestPacer {
    private final long spacingNanos;
    private final long maxWaitNanos;
    private long nextSlotNanos;
    private boolean started;

    public RequestPacer(double requestsPerSecond, long maxWaitMillis) {
        if (!(requestsPerSecond > 0.0)
                || !Double.isFinite(requestsPerSecond)
                || requestsPerSecond > 1_000_000.0) {
            throw new IllegalArgumentException("Invalid QPS");
        }
        if (maxWaitMillis < 0) {
            throw new IllegalArgumentException("Invalid maxWait");
        }
        this.spacingNanos = Math.max(1L,
            (long) Math.ceil(1_000_000_000.0 / requestsPerSecond));
        this.maxWaitNanos = TimeUnit.MILLISECONDS.toNanos(maxWaitMillis);
    }

    private synchronized long reserveDelayNanos() {
        long now = System.nanoTime();
        long slot = started ? Math.max(nextSlotNanos, now) : now;
        long wait = Math.max(0L, slot - now);
        if (wait > maxWaitNanos) {
            throw new RejectedExecutionException(
                "Local OpenAPI request budget exceeded");
        }
        nextSlotNanos = slot + spacingNanos;
        started = true;
        return wait;
    }

    public void acquire() throws InterruptedException {
        long waitNanos = reserveDelayNanos();
        if (waitNanos > 0) {
            TimeUnit.NANOSECONDS.sleep(waitNanos);
        }
    }
}
~~~

**Notes:** `synchronized` keeps slot reservation thread-safe while sleeping happens **outside the lock**. A thread interrupted after reserving wastes a slot safely (never exceeding rate). Avoid unbounded waiting threads by enforcing `maxWait` and bounded queues. `nanoTime` measures elapsed duration, not wall-clock timestamps for RDS.

### 9.3. Integrating into the Pagination Loop

In `EcsTokenPaginationExample.scan(...)` from section 6, replace:

~~~java
DescribeInstancesResponse response =
    ecs.describeInstancesWithOptions(request, runtime);
~~~

with:

~~~java
// Created once for the account/region/API coordinator.
RequestPacer limiter = new RequestPacer(2.0, 5_000);

// Inside the loop, before EACH actual call:
limiter.acquire();
DescribeInstancesResponse response =
    ecs.describeInstancesWithOptions(request, runtime);
~~~

**2 QPS is a lab example**, not a real quota. In production, `limiter` must be shared across callers targeting the same account/region/action; never instantiate a fresh limiter inside each loop or HTTP request, or you reset the budget.

### 9.4. Capping Concurrency with a Semaphore

~~~java
import java.util.concurrent.Semaphore;

Semaphore maxInFlight = new Semaphore(3, true);

maxInFlight.acquire();
try {
    limiter.acquire();
    var response = ecs.describeInstancesWithOptions(request, runtime);
    // Process response...
} finally {
    maxInFlight.release();
}
~~~

At most three requests run concurrently, while QPS is governed by **`RequestPacer`**. When using a singleton ECS client in Spring Boot, apply both guardrails before every call.

### 9.5. Retries Also Consume Quota

Anti-pattern:

~~~text
Acquire one limiter permit
  → OpenAPI attempt #1 failed
  → Retry #2 immediately, without permit
  → Retry #3 immediately, without permit

Observed calls = 3; limiter counted = 1.
~~~

The right pattern is to **acquire a permit before every actual API attempt**. If SDK `autoretry=true` is enabled, the SDK can issue internal network retries invisible to the application limiter. When custom quota-aware retry logic is needed, set `runtime.autoretry=false` and retry at **one layer** with explicit attempt accounting.

### 9.6. Rate Limiting Does Not Fix Logic Bugs

A rate limiter reduces `Throttling` **but does not fix**:

- Infinite loops when `NextToken` stops advancing.
- Using `PageNumber` on a restricted/deprecated API.
- 403 errors from RAM policies.
- Querying the wrong region/endpoint.
- Multi-account scans lacking privacy controls.
- Reading all ECS instances when you only need a single instance ID or a tag filter.

## 10. Multiple Pods Calling the Same API: Local Limiters Are Not Global Quotas

### 10.1. Wrong Model When ACK Scales Out

Suppose **purely for calculation** an account has a quota of 60 requests/minute for an action in Singapore. Each Pod caps itself at 1 QPS, but 8 Pods are deployed:

~~~text
One Pod        = 1 QPS  = 60 requests/minute
Eight Pods     = 8 QPS  = 480 requests/minute
Account quota  = 60 requests/minute (HYPOTHETICAL)
Outcome        = Potential Throttling
~~~

When HPA scales from 2 to 8 replicas, total requests jump without changing per-Pod configs. Callers from Terraform/console consume further budget.

### 10.2. Three Control Models

**Model A: Single inventory coordinator; other services read cache.**

~~~mermaid
flowchart LR
    CRON["Approved scheduled scan"] --> LEADER["Leader / single coordinator"]
    LEADER --> LIMIT["Rate limit + retry budget"]
    LIMIT --> API["ECS DescribeInstances"]
    API --> STAGE["Staging snapshot in RDS"]
    STAGE --> PROMOTE["Promote when COMPLETE"]
    PROMOTE --> READ["Read-only API / cache"]
    READ --> APPS["Many Spring Boot Pods"]
~~~

Pros: eliminates duplicate scans, simplifies accounting. Requires a leader lease preventing two workers from overwriting if a leader stalls/restarts.

**Model B: Distributed limiter per account/region/action.**

~~~text
ACK Pod A ─┐
ACK Pod B ─┼─> Central quota service / Redis atomic limiter
SAE App C ─┘         |
                     +--> permits for (account, region, ECS, DescribeInstances)
                                     |
                                     +--> ECS OpenAPI
~~~

Pros: multiple services can call directly. Requires an **atomic** quota service with failover, TTL, clock sync, and isolation; two-step Redis `GET` then `SET` fails under races. Even with Redis Lua/transactions, validate operational latency rather than assuming a central limiter is infallible.

**Model C: Static budget allocation.**

~~~text
Quota Q measured from Quota Center
Minus reserve for console/IaC/unknown clients R
Approved app budget B = Q - R
  Inventory service       40% of B
  Deployment controller   30% of B
  Operational probes      30% of B
~~~

Works when replicas are few and predictable. Unreliable when HPA scales Pods dynamically or CI/CD bursts unpredictably.

### 10.3. Global Quota Key

~~~text
alibaba:openapi:quota:<account-scope>:<region-id>:<product>:<api-action>
~~~

Example:

~~~text
alibaba:openapi:quota:account-demo:ap-southeast-1:ECS:DescribeInstances
~~~

**Never use AccessKey Secrets, STS tokens, or Pod UIDs in quota keys.** Different principals can still share **the same account quota**. If a real quota has a different scope, match the key to the **service documentation** rather than guessing.

### 10.4. Leader Election and Scan Fencing

If two ACK jobs overlap due to deploys/crashes:

- Scanning the same resources twice wastes QPS and money.
- A lease keeps only one coordinator active, yet a lease can **expire while the old worker is still running**.
- Use a **fencing token/`scanId`** so a deposed worker cannot promote an obsolete snapshot.
- Checkpoint by `scanId`, `regionId`, and `queryFingerprint`.
- On failover, apply backoff instead of firing immediate back-to-back full scans.

### 10.5. The Quota Owner Is Not a Single Client Owner

Having each microservice team pick 5 QPS independently is not enough. Organizations need an **API budget registry**:

| Dimension | Example | Owner |
| --- | --- | --- |
| Alibaba account | `account-demo` | Cloud platform |
| Region | `ap-southeast-1` | Regional ops |
| Product / Action | ECS / `DescribeInstances` | Infra inventory |
| Quota window | Value from Quota Center | Platform |
| Reserved share | Console + Terraform + DR | Platform |
| Workload budget | Inventory/CI/CD | Service owners |
| Alert threshold | 70%/90% of allowed share (example) | SRE |
| Escalation | Throttling across all callers | Incident owner |

Percentage thresholds above are **illustrative suggestions**, not Alibaba Cloud defaults.

### 10.6. Reading Multiple Regions

Since `DescribeInstances` quotas are per-region, **Singapore, Jakarta, and Tokyo** can reasonably be read in parallel, each with its own limiter. However, if data residency or identity restricts a region, never "fail over" to another region to evade rate limits; Singapore resources live in Singapore.

## 11. Retries, Backoff, Jitter, and Error Classification in Tea SDK V2.0

### 11.1. SDK Retries Differ from Application-Managed Retries

In Java SDK V2.0:

~~~java
import com.aliyun.teautil.models.RuntimeOptions;

RuntimeOptions runtime = new RuntimeOptions();
runtime.autoretry = false; // Default: false in Java SDK V2.0.
runtime.connectTimeout = 3_000;
runtime.readTimeout = 8_000;
~~~

With `autoretry=true` and `maxAttempts=3`, the SDK may retry **network failures**. That **does not guarantee** service errors like `Throttling`, `UnauthorizedOperation`, or `InvalidParameter` follow an "advanced throttling policy" retry mechanism.

**Watch out for SDK generation differences:** the **Advanced backoff mechanism based on throttling policy** doc dated **09/09/2026** covers `aliyun-java-sdk-core` **Classic Java SDK V1.0**, using `RetryPolicy`, `X-RateLimit-Mode`, and headers supported by certain APIs. Never import that verbatim into V2.0's `com.aliyun.ecs20140526.Client`.

### 11.2. Retry Taxonomy

| Error | Retryable? | Condition |
| --- | --- | --- |
| Network reset / timeout | Yes for `DescribeInstances` | Bounded retry; valid endpoint/route |
| `Throttling` | Yes after backoff | Budget left, not exceeding server window |
| `Throttling.PageNumberLimited` | Not with the old request | **Switch to cursor mode** |
| `InvalidRegionId` | No | Fix region/endpoint |
| `UnauthorizedOperation` / 403 | No | Fix RAM policy/role/identity |
| `SignatureDoesNotMatch` | Never blindly | Check credentials/time/host |
| `InvalidParameter` | No | Fix request |
| TLS verification error | No | Fix CA/cert/hostname; keep TLS enabled |
| Unexpected 5xx | Cautiously | Idempotent read-only, overall deadline |
| `RunInstances` / side-effecting ops | Only if API supports idempotency | `ClientToken`, reconcile resource state |

For a **read-only listing**, retrying after a transient error is normally safe regarding side effects. Still, every retry consumes quota and adds latency.

### 11.3. Exponential Backoff and Full Jitter

If attempt $k$ fails, pick delay:

\[
d_k = \operatorname{Uniform}\left(0,\min(d_{\max},d_0 2^{k-1})\right)
\]

Example **application policy** with $d_0=500\ \text{ms}$, $d_{\max}=15\ \text{s}$:

| Retry # | Exponential Cap | Full-Jitter Range |
| ---: | ---: | --- |
| 1 | 500 ms | 0–500 ms |
| 2 | 1,000 ms | 0–1,000 ms |
| 3 | 2,000 ms | 0–2,000 ms |
| 4 | 4,000 ms | 0–4,000 ms |
| 5 | 8,000 ms | 0–8,000 ms |
| 6 | 15,000 ms (capped) | 0–15,000 ms |

**Note:** this is an app-owned formula. When the server returns **`Retry-After`/quota reset hints** supported by the API/SDK, honor server timing instead of short random delays. With minute-window ECS throttling, retrying after 100ms only causes more errors; consider an account+region+action **cooldown** before letting callers resume.

### 11.4. Java Delay Helper

~~~java
package com.example.learning.rate;

import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class RetryBackoff {
    private RetryBackoff() {}

    public static Duration fullJitter(int retryNumber) {
        if (retryNumber < 1) {
            throw new IllegalArgumentException("retryNumber starts at 1");
        }
        int exp = Math.min(retryNumber - 1, 16);
        long capMs = Math.min(15_000L, 500L * (1L << exp));
        return Duration.ofMillis(
            ThreadLocalRandom.current().nextLong(capMs + 1));
    }
}
~~~

Never run unbounded `Thread.sleep` inside web request threads; if a scan takes minutes, move it to a job/scheduler with deadlines, cancellation, and checkpoints. Workers can use `TimeUnit.MILLISECONDS.sleep(...)` and propagate `InterruptedException`.

### 11.5. Wrapper Retrying Only Network/Throttle Within Budgets

This is a Java 17 helper for **a single call**. It requires `RuntimeOptions.autoretry=false` on the SDK request so the application counts **every actual attempt**.

~~~java
package com.example.learning.rate;

import com.aliyun.tea.TeaException;
import com.aliyun.tea.TeaUnretryableException;

import java.util.concurrent.Callable;
import java.util.concurrent.TimeUnit;

public final class OpenApiCallGate {
    private OpenApiCallGate() {}

    public static <T> T call(
            Callable<T> action,
            RequestPacer pacer,
            int maxAttempts) throws Exception {
        if (maxAttempts < 1 || maxAttempts > 5) {
            throw new IllegalArgumentException("Invalid retry budget");
        }

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            pacer.acquire();  // Count EACH real attempted API call.
            try {
                return action.call();
            } catch (TeaUnretryableException network) {
                if (attempt == maxAttempts) throw network;
            } catch (TeaException service) {
                String code = service.getCode();
                if (code == null || !code.startsWith("Throttling")
                        || "Throttling.PageNumberLimited".equals(code)
                        || attempt == maxAttempts) {
                    throw service; // Fail fast on non-retryable error.
                }
                // At this point a throttle cooldown may also be applied.
            }
            var delay = RetryBackoff.fullJitter(attempt);
            TimeUnit.MILLISECONDS.sleep(delay.toMillis());
        }
        throw new IllegalStateException("Unreachable: retry loop exhausted");
    }
}
~~~

**This is an illustrative model**; it does not handle all SDK exceptions, `Retry-After` response headers, global cooldowns, or cross-layer deadlines. Production code must classify **exact ECS error codes**, track retry budgets/metrics, and **never blindly retry side-effecting actions**. `TeaUnretryableException`/`TeaException` are distinguished in Java V2.0 docs; verify exception inheritance against your pinned Tea version and run compile/integration tests.

### 11.6. Wiring into `NextToken` Requests

~~~java
// Assume ecs, request, runtime and limiter already configured.
runtime.autoretry = false;

DescribeInstancesResponse response = OpenApiCallGate.call(
    () -> ecs.describeInstancesWithOptions(request, runtime),
    limiter,
    3
);

// Only process this page AFTER call returned successfully.
// If call fails, retry the SAME request token, not the next one.
~~~

Never invent a new `nextToken` in the `catch` block. If an attempt fails, no valid response exists to supply the next cursor.

### 11.7. Overall Deadline Matters More Than Attempt Count

Example:

~~~text
HTTP/Scheduled job deadline: 15 seconds
Per attempt connect timeout: 3 seconds
Per attempt read timeout: 8 seconds
Max attempts: 3
Backoff total: up to several seconds

Potential total > 15 seconds if not enforced globally.
~~~

Therefore:

- Enforce a scan-wide deadline.
- Abort/cancel jobs when the deadline expires.
- Before retrying, check remaining time budget.
- Avoid client blocking pool exhaustion.
- Block new retries if the user request cancelled or the job lost its leader lease.
- Log retry counts and reasons without logging raw signed requests.

### 11.8. "Advanced Throttling" Does Not Work by Default

**Classic Java SDK V1.0** (`aliyun-java-sdk-core >=4.6.0`) offers advanced throttling/`RetryPolicy` that can inspect server throttling headers on supported APIs. **Java SDK V2.0 Tea** here uses `RuntimeOptions`; if equivalent behavior is desired, implement it at the application layer or use an officially supporting SDK—never assume legacy `RetryPolicy.builder()` plugs into Tea `Config`.

## 12. Reduce Request Volume Before Hitting the Rate Limiter

### 12.1. Ask the API Only for What the Business Needs

If you need the state of **one ECS instance** and the operation supports filtering by instance ID, never scan 2,450 instances and filter in Java:

~~~text
BAD:   Fetch all 25 pages to find one instance.
GOOD:  Use supported InstanceIds filter / per-instance API.
~~~

`DescribeInstances` supports multiple filters (instance IDs, VPC, status, tags per docs). However:

- Check filter formatting (some parameters expect JSON array strings or nested lists).
- Never invent filters unsupported by the API.
- Verify the filter actually reduces rows/pages.
- In multi-tenant apps, enforce filter scopes and business authorization rather than loading all metadata and filtering in app memory.

### 12.2. Batch Instead of Issuing Single Calls Where Valid

If an API accepts an `InstanceIds` list, fetch many IDs in one call rather than 100 individual calls. Check docs for batch-size limits. Keep in mind:

- Overly large batches can hit request-size or parameter-count limits.
- Partial batch failures may require retrying failed items individually.
- For write APIs, batching is not atomic.
- Never combine requests spanning multiple regions into one call unless supported by the API.

### 12.3. Cache Inventory

A dashboard rarely needs a live ECS OpenAPI call on every page load. Design:

~~~mermaid
flowchart TD
    USERS["1,000 dashboard page views/min"] --> CACHE["Spring Boot RDS/Redis cache"]
    CACHE --> FRESH{"Snapshot fresh enough?"}
    FRESH -->|"Yes"| RESULT["Serve cached inventory"]
    FRESH -->|"No"| JOB["Enqueue one refresh job"]
    JOB --> RATE["Global rate limiter"]
    RATE --> ECS["ECS DescribeInstances pagination"]
    ECS --> COMPLETE["Promote complete snapshot"]
    COMPLETE --> CACHE
    CACHE --> RESULT
~~~

**Cache-aside** or **stale-while-revalidate** cuts requests at the cost of staleness. Display `lastSyncedAt`, `scanStatus`, and `region` in the UI, warning when a snapshot is stale. Never present stale data as live realtime state.

### 12.4. Avoid Aggressive Polling

When an ECS resource is `Starting`/`Stopping`, ECS docs suggest polling at controlled intervals—often **1–2 seconds for status checks** depending on operation. Never extrapolate that to full-inventory polling every second. Use:

- Targeted polling for a **specific instance ID** rather than full scans.
- Backoff after create/modify operations; tighten intervals only when business needs demand it.
- Deadlines, max attempts, and event subscriptions where supported.
- Never deploy `@Scheduled(fixedRate=1000)` across 20 replicas doing full multi-region scans.

### 12.5. Event-Driven Change Tracking Where Applicable

Use **ActionTrail/EventBridge/Cloud Config** or supported service events to detect which resources changed, then issue **targeted Describes**. Caveats:

- Event coverage and latency have limits; **do not assume every change emits an event**.
- Delivery may duplicate/drop per contract; reconciliation is still required.
- Low-frequency periodic full scans remain useful to repair drift.
- Event source/target permissions differ from OpenAPI read permissions.

### 12.6. Delta Sync Pattern

An approach:

~~~text
Every minute:
  Process verified ECS resource-change events.
  Refresh only affected instance IDs.

Every hour:
  Perform bounded full regional reconciliation.
  Compare counts/IDs and mark drift.

On-demand:
  Admin-triggered forced refresh with dedicated budget/approval.
~~~

Cadences are illustrative; tune to your quotas and SLAs. Never assume `DescribeInstances` supports an `UpdatedAfter` filter unless explicitly documented.

## 13. Spring Boot Coordinator: Snapshots Instead of Per-Request OpenAPI Calls

### 13.1. Why Not Scan Inside Controllers?

With **100 dashboard loads** each scanning **25 pages**, a REST controller can trigger **2,500 requests** just to render the same inventory. Offload ECS scanning to a **background job** updating snapshots while API servers read from cache/RDS.

~~~mermaid
flowchart LR
    CRON["Approved inventory schedule"] --> SINGLE["One coordinator / leader lease"]
    SINGLE --> LIMIT["Rate limiter + retry budget"]
    LIMIT --> ECS["ECS DescribeInstances with NextToken"]
    ECS --> STAGING["Staging snapshot in RDS"]
    STAGING --> COMPLETE{"All pages complete?"}
    COMPLETE -->|"Yes"| PROMOTE["Atomic promote complete snapshot"]
    COMPLETE -->|"No"| ALERT["Mark PARTIAL/FAILED; alert"]
    PROMOTE --> DASH["Spring Boot dashboard reads cached snapshot"]
~~~

### 13.2. Application Properties

~~~yaml
app:
  ecs:
    region: ap-southeast-1
    endpoint: ecs-vpc.ap-southeast-1.aliyuncs.com
    scan:
      enabled: false # Enable only on authorized coordinator.
      fixed-delay-ms: 300000
      page-size: 100
      max-pages: 100
      max-unique-records: 5000
      deadline-seconds: 120
      local-qps: 2.0 # LAB example, not official quota.
      max-attempts-per-page: 3
~~~

**Never enable the scheduler on all ACK Pods** expecting `@Scheduled` to coordinate cluster-wide. `@Scheduled` runs independently inside every JVM replica.

### 13.3. Spring Boot Singleton ECS Client

~~~java
package com.example.learning.alibaba;

import com.aliyun.teaopenapi.models.Config;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EcsBeans {
    @Bean
    com.aliyun.credentials.Client credentialClient() throws Exception {
        return new com.aliyun.credentials.Client();
    }

    @Bean
    com.aliyun.ecs20140526.Client ecsClient(
            com.aliyun.credentials.Client credentials,
            @Value("${app.ecs.region}") String region,
            @Value("${app.ecs.endpoint}") String endpoint)
            throws Exception {
        // Production: validate exact product+region endpoint against allowlist.
        Config cfg = new Config()
                .setCredential(credentials)
                .setRegionId(region)
                .setEndpoint(endpoint)
                .setProtocol("HTTPS");
        return new com.aliyun.ecs20140526.Client(cfg);
    }
}
~~~

Spring manages beans as singletons **within a single app instance**. Sharing the ECS client/credentials provider benefits connection pooling and STS refreshes; never do `new Client` on every page of pagination.

### 13.4. Scheduler Skeleton Guarding Against In-JVM Overlap

~~~java
package com.example.learning.alibaba;

import com.aliyun.ecs20140526.Client;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    prefix="app.ecs.scan", name="enabled", havingValue="true")
public class EcsInventorySchedule {
    private final Client ecs;
    private final AtomicBoolean running = new AtomicBoolean(false);

    public EcsInventorySchedule(Client ecs) {
        this.ecs = ecs;
    }

    @Scheduled(fixedDelayString="${app.ecs.scan.fixed-delay-ms:300000}")
    public void refresh() {
        if (!running.compareAndSet(false, true)) return;
        try {
            // Same package as example in section 6.
            List<String> ids = EcsTokenPaginationExample.scan(
                ecs, Duration.ofMinutes(2));

            // LAB only: prints count.
            // PROD: commit staging and promote COMPLETE snapshot atomically.
            System.out.println("Complete inventory IDs=" + ids.size());
        } catch (Exception failure) {
            // Mark PARTIAL/FAILED; do not publish incomplete results.
            System.err.println("Scan failure type="
                + failure.getClass().getSimpleName());
        } finally {
            running.set(false);
        }
    }
}
~~~

This is a **scheduler skeleton** requiring `@EnableScheduling` in your Spring Boot config. `AtomicBoolean` only prevents overlap within this JVM; **it does not stop other replicas**. Attach the `RequestPacer`/gate from sections 9–11 into the scan or API adapter before production, and implement database checkpoints, metrics, and leases.

### 13.5. Coordination Mechanisms

| Mechanism | Protection Scope | Notes |
| --- | --- | --- |
| `AtomicBoolean` in component | Single JVM | Not multi-Pod safe |
| Kubernetes CronJob `concurrencyPolicy=Forbid` | Jobs of that CronJob | Does not block a different CronJob |
| Redis/RDS leader lease | Workers sharing the lock | Needs TTL, owner, fencing |
| Single queue consumer | Work dispatched to one worker | At-least-once and lease recovery |
| Distributed limiter | Global API call budget | Does not replace leader election/snapshot ownership |

### 13.6. Freshness Over Unconditional Real-Time

If users accept inventory up to 10 minutes stale, scan every 5 minutes with jitter and expose `lastSyncedAt`. When a scan fails, serve the last good snapshot flagged `STALE` instead of returning a partial 300/2,450 list as authoritative.

## 14. Checkpoints and Cross-Page Data Consistency

### 14.1. Scan State Machine

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING
    RUNNING --> RUNNING: Page committed + cursor advanced
    RUNNING --> COMPLETE: No NextToken and validation OK
    RUNNING --> PARTIAL: Deadline, maxPages or quota
    RUNNING --> FAILED: Invalid cursor or permanent error
    PARTIAL --> RUNNING: Resume valid cursor in same query
    PARTIAL --> FAILED: Expired cursor, restart scan
    COMPLETE --> [*]
    FAILED --> [*]
~~~

### 14.2. RDS Staging and Scan Ownership

~~~sql
-- MySQL lab only; run on isolated database.
CREATE TABLE ecs_inventory_scan (
    scan_id VARCHAR(80) NOT NULL PRIMARY KEY,
    region_id VARCHAR(32) NOT NULL,
    account_scope VARCHAR(80) NOT NULL,
    query_fingerprint CHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL,
    next_token_enc TEXT NULL,
    pages_done INT NOT NULL DEFAULT 0,
    records_seen INT NOT NULL DEFAULT 0,
    started_at DATETIME(6) NOT NULL,
    completed_at DATETIME(6)
) ENGINE=InnoDB;

CREATE TABLE ecs_inventory_item (
    scan_id VARCHAR(80) NOT NULL,
    region_id VARCHAR(32) NOT NULL,
    account_scope VARCHAR(80) NOT NULL,
    instance_id VARCHAR(128) NOT NULL,
    observed_at DATETIME(6) NOT NULL,
    PRIMARY KEY (scan_id, region_id, account_scope, instance_id)
) ENGINE=InnoDB;
~~~

`next_token_enc` is just a **column name**; actual security requires encrypting and restricting access at rest. Never log tokens/STS keys; pagination cursors are not guaranteed to survive long periods.

### 14.3. Committing Pages and Checkpoints Transactionally

~~~text
BEGIN:
  INSERT/UPSERT instances from current page into staging scan_id
  UPDATE scan checkpoint with returned NextToken, pages_done, records_seen
COMMIT

If worker crashes before COMMIT:
  same page can be fetched again; unique key prevents duplicates.

If worker crashes after COMMIT:
  resume from committed checkpoint, if cursor is still valid.
~~~

If a resume token expires, generate a new `scanId` from page one and reconcile. **Never publish a `COMPLETE` snapshot for an interrupted scan.** Never infer end-of-data from an empty page if `NextToken` is still returned.

### 14.4. Query Fingerprint

A checkpoint remains valid only while these parameters stay identical:

~~~text
product = ECS
action = DescribeInstances
apiVersion = 2014-05-26
accountScope = approved-account
regionId = ap-southeast-1
MaxResults = 100
filters = canonical stable set
endpointNetwork = vpc
~~~

Compute a hashed fingerprint (e.g., SHA-256) over a canonical representation. **Never include AccessKey Secrets in hash metadata**, and never reuse a `NextToken` across different regions/filters.

### 14.5. Preventing Accidental Resource Deletion

A failed scan seeing only 900/1,000 items can trick a dashboard into thinking 100 instances vanished. Never trigger cleanup/destructive automation from a `PARTIAL` scan. Actual ECS/disk deletions require direct revalidation, approvals, and runbooks.

## 15. Observability: Measuring Volume, Quota Pressure, and Staleness

### 15.1. Distinguishing Logical Work from Actual Attempts

| Signal | Meaning | Clarify |
| --- | --- | --- |
| `openapi_requests_total` | Actual attempts hitting gateway | Does it include SDK internal retries? |
| `openapi_throttled_total` | `Throttling` errors | Account/region/action |
| `openapi_retries_total` | Retried requests | Reason and retry layer |
| `openapi_pages_fetched_total` | Pages received | `scanId` as log attribute, not metric label |
| `openapi_items_seen_total` | Items from responses | May include duplicate IDs |
| `openapi_unique_items_total` | Distinct committed IDs | Does not imply snapshot consistency |
| `openapi_cursor_errors_total` | Missing/invalid/repeated tokens | Response/API metadata |
| `openapi_request_duration_seconds` | SDK call latency | p50/p95/p99 |
| `openapi_limiter_wait_seconds` | Time waiting for permits | Load/queuing pressure |
| `openapi_scan_duration_seconds` | Scan start to finish | By region/result |
| `openapi_scan_partial_total` | Incomplete scans | Cause: deadline/maxPages/throttling |
| `openapi_inventory_age_seconds` | Age of latest `COMPLETE` snapshot | Freshness SLA |
| `openapi_cached_reads_total` | Dashboard cache hits | Call-reduction effectiveness |

A 100% `OpenAPI success rate` does not prove the dashboard is accurate if it only read **page one** or dropped `NextToken`.

### 15.2. Keep Metric Labels Moderate Cardinality

**Do:** `product=ecs`, `action=DescribeInstances`, `region=ap-southeast-1`, `result=throttled`.

**Do not:** put `nextToken`, `AccessKeyId`, `instanceId`, or `requestId` as metric labels—high cardinality inflates observability bills and leaks infrastructure details.

### 15.3. Structured Logging for a Single Page

~~~json
{
  "time": "2026-11-29T07:00:00Z",
  "app": "learning-ecs-inventory",
  "api": "ECS.DescribeInstances",
  "region": "ap-southeast-1",
  "endpointType": "vpc",
  "scanId": "lab-scan-007",
  "pageIndex": 8,
  "requestedMaxResults": 100,
  "receivedItems": 92,
  "hasNextToken": true,
  "uniqueItemsSoFar": 780,
  "actualAttempts": 1,
  "result": "SUCCESS",
  "latencyMs": 160,
  "requestId": "<sanitized-openapi-request-id>"
}
~~~

Log `hasNextToken` as a boolean; **never print raw tokens**. Never log ECS metadata containing sensitive IPs/Security Groups/Tags or STS tokens.

### 15.4. Sample SLO Alerts

| Alert | Explanation |
| --- | --- |
| Unexpected `Throttling` in previously stable scan | Quota pressure or growing external callers |
| Requests/scan tripled | Page size shrunk, filters dropped, retries |
| Consecutive `PARTIAL` or `FAILED` scans | Stale snapshot; requires incident |
| Cache age > SLA | Current data no longer fresh enough |
| Repeated cursor token | Bug/API issue; must fail fast |
| Permit wait time > threshold | Workload demand exceeds allocated budget |
| Spike in 403/Unauthorized | RAM role/identity drift |
| Spike in SDK 5xx/timeouts | Network/service health investigation |
| Rising duplicate ID rate | Scan consistency/resource churn |
| SDK retry amplification > budget | Transient errors or SDK internal retries |

SREs must calibrate thresholds to actual quotas, workloads, and error budgets rather than using one fixed number across accounts.

### 15.5. Choosing Observability Sources

- **Client application metrics:** count pages, instances, limiter permits, business freshness, exceptions.
- **Quota Center:** inspect granted API limits; cannot replace application telemetry.
- **ActionTrail:** audit supported control-plane calls; coverage, retention, and collection have limits.
- **OpenAPI usage/log query:** cross-check request patterns per product where available.
- **SLS/ARMS/CloudMonitor:** logs/traces, alerts, and retention per deployment.

**Do not assume ActionTrail records every internal SDK retry**, or provides real-time completeness for all API actions. Instrument the HTTP transport/SDK layer directly where possible to count exact attempts.

### 15.6. Retry Amplification Math

~~~text
Logical scans per hour         = 20
Pages per complete scan        = 25
Baseline requests per hour     = 500
Additional retries             = 125
Actual attempted calls         = 625
Amplification factor           = 625 / 500 = 1.25
~~~

**Hypothetical figures.** If the SDK runs internal `autoretry` while metrics only count app-level `describeInstancesWithOptions` calls, 625 actual network requests may look like 500 logical SDK calls. Always document which layer is measured.

## 16. Layered Troubleshooting Without Blindly Raising Privileges or Retries

### 16.1. Decision Tree

~~~mermaid
flowchart TD
    START["Scan incomplete / OpenAPI error"] --> VALID{"Request pagination fields valid?"}
    VALID -->|"No"| FIX["Use MaxResults + NextToken; no mixed mode"]
    VALID -->|"Yes"| DNS{"DNS/TLS/connection healthy?"}
    DNS -->|"No"| NET["Endpoint region/VPC path, SG, proxy, TLS"]
    DNS -->|"Yes"| IAM{"RAM authorized?"}
    IAM -->|"No"| PERM["Verify provider chain, identity, policy"]
    IAM -->|"Yes"| THROT{"Throttling error?"}
    THROT -->|"Yes"| RATE["Quota Center, global rate, backoff, callers"]
    THROT -->|"No"| TOKEN{"NextToken valid/non-repeating?"}
    TOKEN -->|"No"| CUR["Reset failed scan, new scanId, no partial promote"]
    TOKEN -->|"Yes"| DATA{"Items and completion correct?"}
    DATA -->|"No"| CONS["Filters, query drift, duplicate IDs, deadlines"]
    DATA -->|"Yes"| DONE["Promote COMPLETE snapshot and record metrics"]
~~~

### 16.2. Common Failures

| Error/Symptom | Cause | Remediation |
| --- | --- | --- |
| Only 10 instances seen | Default pagination | Use `MaxResults`/`NextToken` |
| `Throttling.PageNumberLimited` | Using deprecated `PageNumber` API | Migrate to tokens |
| `Throttling` | QPS/window exceeded | Reduce jobs/replicas, global limiter, backoff |
| `InvalidParameter.MaxResults` or equivalent | `MaxResults` out of API range | Per docs, ≤100 for `DescribeInstances` |
| `InvalidRegionId` | Wrong region or product endpoint mismatch | Validate region/endpoint |
| `UnauthorizedOperation` | Missing RAM actions/resource permissions | Least-privilege policy review |
| `InvalidAccessKeyId` | Wrong/expired credential source | Default provider chain, role/STS |
| `SignatureDoesNotMatch` | Clock, token, endpoint, signature | Credentials, system time, host |
| `UnknownHostException` | Bad DNS/hostname | Endpoint table, DNS/route |
| TCP/HTTP timeout | VPC route, proxy, SG, congestion | Network checks and deadlines |
| `SSLHandshakeException` | TLS hostname/truststore | Fix CA/hostname; don't disable verify |
| `TeaUnretryableException` | Network failures exhausted | Bounded retry or fix connectivity |
| Duplicate instance IDs across pages | Data mutations/snapshot contract | Deduplicate, record scan status |
| Empty page yet `NextToken` present | API returned zero items on a page | Continue following token within budget |
| `NextToken` repeats | Bug/data/API issue | Fail fast, never loop infinitely |
| Invalid/expired cursor | Token no longer valid | Restart scan, reconcile |
| Unique ID total differs from console | Account/region/filters/timing differ | Compare query context and eventual consistency |
| `TotalCount` wrong/null in token mode | Invalid field in token mode | Never use as stop condition |
| Multiple Pods scanning simultaneously | Scheduler active in every replica | Leader/coordinator/global limiter |
| Stale cache | Failing job/unrecovered quota | Display stale flag, raise incident |
| Frequent `DescribeInstances` from healthchecks | Healthcheck creating API load | Cache/slow-cadence probe |
| More CPU still gets throttled | API quota, not CPU | Reduce requests; don't just scale pods |

### 16.3. Handling Production Throttling

1. Confirm `TeaException.code` and action/region.
2. Stop increasing concurrency/retries on affected jobs.
3. Inspect ECS Quota Center, quota window, and external callers.
4. Throttle the shared account/region/action; space out full scans.
5. Never fall back to `PageNumber` on cursor errors, since `PageNumber` may be independently throttled.
6. Serve cached snapshots marked with their timestamp rather than hammering scans.
7. Check IAM/endpoint errors independently before restarting jobs.
8. Monitor quota recovery and dial down retry attempt rates.
9. Resume via a valid checkpoint or start a fresh scan.
10. Promote `COMPLETE` only once all pages finish; reconcile inventory and close the incident.

### 16.4. When a Token Is Invalid

Never guess that a token is a base64 offset you can increment by 100. Tokens are **opaque**:

- Check whether `MaxResults`/filters/account/region/API version changed.
- Check recent SDK versions and API docs.
- Mark the scan incomplete.
- Restart a fresh scan from page one with idempotent upserts.
- Report to support with redacted `requestId`/region/action/timestamp, never sending credentials.

### 16.5. When the Limiter Queue Grows Too Long

`RejectedExecutionException` from `RequestPacer` is **application admission rejection**, not necessarily Alibaba Cloud `Throttling`. When the local limiter rejects on `maxWait`:

- Defer/requeue the scan job to the next window.
- Never spawn 100 extra threads.
- Never bypass the limiter to call the SDK directly.
- Extend cache TTLs, stagger schedules, or narrow filters.
- Only raise QPS after confirming real quota/headroom.

### 16.6. Why Not Set `maxAttempts` to a Huge Number?

If 20 ACK Pods each allow 100 max attempts, a single network/permission flaw unleashes a massive request flood, worsening throttling and risking security credential lockouts. **Retries recover transient glitches—they do not fix bugs or over-polling.**

## 17. Lab A: ECS `DescribeInstances` with `NextToken` and Request Budgets

### 17.1. Objective

From a Java 17 project using the `ecs20140526` SDK V2.0, read ECS instances in **one lab region** using `NextToken/MaxResults`; verify clean termination when the token runs out and confirm `TotalCount` is not relied upon.

| Attribute | Lab Value |
| --- | --- |
| Alibaba Cloud product | ECS |
| API version | `2014-05-26` |
| Operation | `DescribeInstances` (read-only) |
| Region | `ap-southeast-1` (Singapore) |
| Endpoint | `ecs.ap-southeast-1.aliyuncs.com` or verified VPC endpoint |
| Pagination | `MaxResults=10` to observe paging if enough instances exist |
| Identity | Read-only test RAM role/user |
| SDK | Java SDK V2.0, pinned artifacts from section 5 |
| Limits | Max pages 5, max duration 60 seconds, local ≤1 QPS |
| Safety | No ECS creation, never print credentials/private metadata |
| Success | Cursor completes cleanly, no repeated tokens, complete marker recorded |

### 17.2. Step A1 — Prerequisites

1. Pick a **test account** with RAM role/user permission `ecs:DescribeInstances`.
2. Use the default Credentials Client/STS/RAM role; never use a root AccessKey.
3. Confirm region and endpoint in OpenAPI Developer Portal.
4. Select the public/VPC endpoint matching your **runtime network path**.
5. Check Quota Center first for real API limits.
6. Set a small deadline and page cap; never run infinite full-scan loops.
7. Do not spin up extra ECS instances just to test paging; if fewer than 10 exist, test multi-page logic with the fake pager in Lab B.

### 17.3. Step A2 — Review `DescribeInstances` Code

Using `EcsTokenPaginationExample` (section 6), adjust:

~~~java
private static final int PAGE_SIZE = 10;
private static final int MAX_PAGES = 5;
private static final int MAX_UNIQUE_IDS = 100;
~~~

Running `main()` finishes when no token remains or fails if `maxPages`/deadline is exceeded. In an authorized test environment, insert `RequestPacer(1.0, 5000)` before each actual call to enforce pacing.

### 17.4. Step A3 — Inspect Per-Page Request/Response

On each call, record:

~~~text
scanId = lab-scan-a1
action = ECS.DescribeInstances
region = ap-southeast-1
MaxResults = 10
requestHasNextToken = true/false
responseHasNextToken = true/false
itemsReceived = <count>
uniqueItemsSoFar = <count>
requestId = <redacted-id>
latencyMs = <duration>
~~~

**Never log raw tokens**, AKs, STS tokens, or the full `DescribeInstancesResponse.body`. `RequestId` is not a cursor token for the next page.

### 17.5. Step A4 — Valid Outcomes

- **0 instances:** API succeeds, `Instances.Instance` empty, no token.
- **Fewer than 10:** one page and terminates.
- **More than 10:** multiple pages while `NextToken` is returned; continues until no token remains.
- **Throttling:** possibly caused by other callers or quota; do not spin in a tight loop.
- **`MaxPages` reached:** report `PARTIAL` or exception; never present as complete inventory.
- **`TotalCount` invalid in token mode:** never use it to stop the loop.

### 17.6. Step A5 — Negative Tests

| Test | Adjustment | Expected Outcome |
| --- | --- | --- |
| A1 | `MaxResults=10` and valid identity | API succeeds |
| A2 | Zero ECS instances in account | Success + 0 items |
| A3 | Test RAM role missing `DescribeInstances` | 403 AuthZ |
| A4 | Unresolvable endpoint | DNS error |
| A5 | VPC endpoint from outside VPC, no route | Network/DNS error |
| A6 | Set `maxPages=1` when >1 page exists | Fail incomplete, do not publish |
| A7 | Use `PageNumber` on restricted API | `Throttling.PageNumberLimited` may occur |
| A8 | Fake response repeating a token | Fail fast (Lab B, no cloud needed) |
| A9 | Empty page with token present | Loop continues per contract |
| A10 | Deadline exceeded | Stop/`PARTIAL`, no infinite calls |

**Never alter production service permissions for test A3.** For A7, do not try to induce real throttling; treat as a desk check against API docs or test via a fake server.

### 17.7. Worksheet

~~~yaml
# Evidence worksheet only.
labA:
  accountScope: "<approved-test-account>"
  regionId: ap-southeast-1
  api: ECS.DescribeInstances
  sdkVersion: "8.11.5"
  maxResults: 10
  maxPages: 5
  observed:
    pageCount: "<measured>"
    uniqueItems: "<measured>"
    completedFromNoNextToken: "<true/false>"
    requestAttempts: "<measured>"
    throttlingErrors: "<measured>"
    elapsedMs: "<measured>"
  security:
    credentialsLogged: false
    metadataRedacted: "<reviewer-evidence>"
~~~

This worksheet holds no live results yet. Mark PASS only after saving redacted logs and verifying `COMPLETED`.

## 18. Lab B: Fully Offline Cursor and Rate-Limit Simulation

### 18.1. Why Use a Fake API?

Never create 500 ECS instances or blast 5,000 requests at production to test pagination/throttling. A **fake page provider** tests:

- Last page with empty token.
- Empty page that still carries a token.
- Repeated/cyclic tokens.
- Duplicate resource IDs across pages.
- Paced rate limiting.
- `maxPages`/deadline cutoffs.
- Zero cloud credentials or Alibaba Cloud network required.

### 18.2. Pure-Java Fake Cursor Scanner Without Cloud Dependencies

~~~java
package com.example.learning.lab;

import java.util.*;

public final class FakeCursorScan {
    record Page(List<String> ids, String nextToken) {}

    interface PageSource {
        Page fetch(String incomingToken);
    }

    static List<String> scan(PageSource src, int maxPages) {
        Set<String> seenIds = new LinkedHashSet<>();
        Set<String> seenCursors = new HashSet<>();
        String cursor = null;

        for (int page = 0; page < maxPages; page++) {
            if (cursor != null && !seenCursors.add(cursor)) {
                throw new IllegalStateException("Repeated cursor");
            }
            Page result = Objects.requireNonNull(src.fetch(cursor));
            for (String id : result.ids()) {
                if (id != null) seenIds.add(id);
            }
            String next = result.nextToken();
            if (next == null || next.isBlank()) {
                return List.copyOf(seenIds);
            }
            if (next.equals(cursor) || seenCursors.contains(next)) {
                throw new IllegalStateException("Cursor cycle");
            }
            cursor = next;
        }
        throw new IllegalStateException("Partial scan; page limit reached");
    }

    public static void main(String[] args) {
        Map<String, Page> data = new HashMap<>();
        data.put("FIRST", new Page(List.of("i-A", "i-B"), "t1"));
        data.put("t1", new Page(List.of(), "t2")); // empty but has cursor!
        data.put("t2", new Page(List.of("i-B", "i-C"), ""));

        PageSource provider = token ->
            data.get(token == null ? "FIRST" : token);

        List<String> result = scan(provider, 5);
        if (!result.equals(List.of("i-A", "i-B", "i-C"))) {
            throw new AssertionError("Unexpected IDs: " + result);
        }

        PageSource looping = token -> new Page(
            List.of("i-A"), "stuck");
        try {
            scan(looping, 5);
            throw new AssertionError("Cycle was not detected");
        } catch (IllegalStateException expected) {
            System.out.println("Correctly rejected cursor cycle");
        }
        System.out.println("Fake pagination OK: " + result.size());
    }
}
~~~

**This is pure Java 17 and runs offline.** It models the pagination contract; it does not prove ECS guarantees snapshot isolation. `maxPages=5` acts as a guardrail.

### 18.3. Test Cases to Expand

| Case | Fake Response Sequence | Expected |
| --- | --- | --- |
| B1 | Page A → no token | Complete |
| B2 | A → empty page + token → C | Does not stop prematurely |
| B3 | A → B (one duplicate ID) → complete | Unique IDs |
| B4 | A → A same `NextToken` | Cursor error |
| B5 | A → B → A cycle | Cursor error |
| B6 | `>maxPages` | Incomplete exception |
| B7 | Network error on page B | Retry same cursor B |
| B8 | Filters changed across pages | Reject via query fingerprint |
| B9 | Token expired | Restart a NEW scan |
| B10 | Item count smaller than requested size | Stop only when no token remains |

### 18.4. Measuring `RequestPacer` Offline

~~~java
package com.example.learning.lab;

import com.example.learning.rate.RequestPacer;
import java.util.concurrent.TimeUnit;

public class PacerLab {
    public static void main(String[] args) throws Exception {
        RequestPacer pacer = new RequestPacer(5.0, 5_000);
        long start = System.nanoTime();

        for (int i = 0; i < 10; i++) {
            pacer.acquire();
            System.out.println("Request permit #" + (i + 1));
        }

        long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - start);
        System.out.println("Elapsed milliseconds=" + elapsedMs);
    }
}
~~~

At 5 QPS and 10 permits, **theoretically** 9 intervals × 200 ms ≈ 1,800 ms; real thread scheduling adds jitter. This measures local pacing only, **making zero cloud calls** and asserting no Alibaba quota.

### 18.5. Offline Throttle/Error Simulation

No live 429 required:

~~~text
Fake API page request:
  Attempt 1: throw Throttling-like exception
  Attempt 2: success with same cursor
  Next page: run once

Assert:
  2 attempted calls counted
  2 limiter permits consumed
  no duplicate side effects
  same token passed to both attempts
  no partial snapshot published during failure
~~~

Implement a `PageSource` throwing controlled exceptions to test the wrapper. Never attempt to trigger real rate limits by flooding an account.

### 18.6. Sample Result B

~~~yaml
labB:
  environment: OFFLINE
  cases:
    emptyPageWithTokenContinued: "<pass/fail>"
    tokenCycleRejected: "<pass/fail>"
    duplicateIdsDeduplicated: "<pass/fail>"
    maxPagesGuardWorked: "<pass/fail>"
    retryPreservedCursor: "<pass/fail>"
    localPacerElapsedMs: "<measured>"
  networkCallsToAlibabaCloud: 0
~~~

**Offline labs do not validate credentials, API permissions, or VPC endpoints.** Lab A is still required for live integration testing.

## 19. Lab C: Controlling Quota as Applications Scale on ACK

### 19.1. Scenario

The learning platform runs 6 Spring Boot ACK Pods. Each Pod independently scans **Singapore** and **Tokyo** every minute. Each region has **1,800 ECS instances**, `MaxResults=100`. Numbers are **hypothetical for practice**, not Alibaba Cloud quota limits.

~~~text
Pages per region                 = ceil(1,800 / 100) = 18
Pages per two-region scan        = 18 × 2 = 36
Requests/min with 6 Pods         = 36 × 6 = 216
Requests/hour (every minute)     = 216 × 60 = 12,960
Requests/region/min              = 18 × 6 = 108
~~~

Although total volume is 216 calls/minute, ECS quotas apply **per account + API action + region**, so each region receives 108 calls/minute from the six Pods alone, excluding console/CI/CD traffic.

### 19.2. Switching to One Coordinator and Caching

Keep one background coordinator scanning both regions every **5 minutes**, while six application Pods read from an RDS/Redis snapshot:

~~~text
Calls per complete scan          = 18 × 2 = 36
Scans per hour                   = 60 / 5 = 12
Optimized calls/hour             = 1 × 36 × 12 = 432

Baseline calls/hour              = 12,960
Reduction                        = (12,960 - 432)/12,960
                                 ≈ 96.67%
~~~

**96.67% is the combined reduction** of using a single coordinator and stretching the cadence from 1 minute to 5 minutes. Do not attribute the entire 96.67% reduction to token pagination alone.

### 19.3. Proposed Architecture

~~~mermaid
flowchart LR
    APPS["6 Spring Boot ACK Pods"] --> CACHE["RDS/Redis COMPLETE snapshot"]
    JOB["Single inventory coordinator"] --> RATE["Approved API quota budget"]
    RATE --> SG["Singapore NextToken scanner"]
    RATE --> JP["Tokyo NextToken scanner"]
    SG --> STAGE["Versioned staging"]
    JP --> STAGE
    STAGE --> CHECK["Validate COMPLETE"]
    CHECK --> CACHE
    ALERT["Metrics + quota alerts"] -.-> RATE
    ALERT -.-> CHECK
~~~

### 19.4. Offline Lab on Shared Limiters

Using `RequestPacer` from section 9 in a Java test:

- Create **one pacer** `RequestPacer(5.0, 5000)` shared across five threads.
- Each thread requests four permits; 20 permits total.
- Record monotonic timestamps; verify average rate and zero bursts.
- Create five separate pacers and compare total permits: five local limiters do not enforce a global budget.
- Make zero real ECS calls and never induce cloud `Throttling` to test.

**A single-JVM test does not prove a distributed limiter works across multiple ACK Pods.** Verify distributed limiting in a dedicated test environment with a shared quota service/atomic Redis script, testing races, TTL, failover, and clock skew.

### 19.5. Controlled Negative Tests

| Scenario | Expected |
| --- | --- |
| Two schedulers request scan lock concurrently | Only one coordinator runs, or scopes are disjoint |
| Redis limiter loses connection | Defer/fail closed; never bypass indefinitely |
| One Pod restarts | Does not cause all 6 Pods to restart scans |
| Throttling in Singapore | Singapore cools down; Tokyo follows its own quota |
| Retry of page 3 | Reuses page 3's exact token |
| Token expired | New `scanId` and restart |
| Worker crashes mid-page/checkpoint | Idempotent upsert, zero lost pages |
| Scan deadline exceeded | `PARTIAL`/`FAILED`, never promoted |
| Quota consumed by Terraform | Global throttle/budget alert |
| Dashboard gets 1,000 requests/minute | Still reads cache, zero 1,000 ECS scans |

### 19.6. Lab C Report

~~~yaml
# Worksheet only, not cloud configuration.
labC:
  assumptions:
    ecsPerRegion: 1800
    regions: 2
    pageSize: 100
    replicasBefore: 6
    scanEveryMinutesBefore: 1
    scanEveryMinutesAfter: 5
  estimated:
    callsBeforePerHour: 12960
    callsAfterPerHour: 432
    reductionPercent: 96.67
  validations:
    singleCoordinator: "<pass/fail>"
    crossPodBudgetVerified: "<pass/fail>"
    tokenModeUsed: "<pass/fail>"
    partialSnapshotNotPromoted: "<pass/fail>"
    cacheStalenessVisible: "<pass/fail>"
    retryBudgetRecorded: "<pass/fail>"
  owner: "<required>"
~~~

Fill in `pass` only from actual lab/test evidence; never treat a worksheet as automatic proof of quota safety.

## 20. Common Mistakes

**"ECS returned 10 instances, so the account has exactly 10."** No. The API uses pagination/default limits.

**"2026 `DescribeInstances` should use `PageNumber` because incrementing pages is simple."** No. Current docs recommend `NextToken/MaxResults`, and `PageNumber` is being deprecated.

**"Every Alibaba API uses tokens."** No. Each operation defines its own contract.

**"You can combine `PageNumber` and `NextToken`."** Do not; token fields take precedence differently.

**"`TotalCount` is always valid with `NextToken`."** Not in `DescribeInstances` token mode per docs.

**"An empty page always means no data remains."** Not while a token is still returned.

**"`MaxResults=1000` returns 1,000 ECS instances."** No. `DescribeInstances` caps at 100.

**"`NextToken` is an offset you can increment by 100."** No. Tokens are opaque.

**"Cursors guarantee strict snapshot isolation."** Not by default.

**"A token can be reused a month later."** Never assume that; tokens can expire.

**"Duplicate data across two pages means two ECS instances exist."** No. Deduplicate by `instanceId` and resource scope.

**"An incomplete scan can determine which ECS instances were deleted."** No, that is dangerous.

**"API quotas are isolated per RAM user."** Not for ECS quotas scoped by account/region/action.

**"ECS Console/Terraform traffic doesn't affect Java SDK quotas."** False; they share the quota domain.

**"Scaling up ACK Pods increases the OpenAPI quota."** No.

**"`Semaphore(1)` equals 1 QPS."** No. Concurrency differs from throughput.

**"`maxIdleConns` is an API rate limit."** No, that is a connection pool setting.

**"Instantiating a new `RequestPacer` per HTTP request enforces the quota."** No, each instance resets the budget.

**"A local limiter in one Pod acts as a cluster-wide global limiter."** No. You need a coordinator or distributed budget.

**"`Throttling.PageNumberLimited` will resolve if I retry enough times."** Switch pagination modes instead.

**"SDK V2.0 retries all errors by default."** No. `autoretry` defaults to false.

**"Classic V1.0 advanced `RetryPolicy` applies directly to V2.0 Tea."** No, they are different SDK generations.

**"An application gate only needs to count 1 invocation even when the SDK auto-retries 3 times."** No, measure actual network requests.

**"A timeout proves the API never processed the request."** No; outcomes can be ambiguous, especially for write APIs.

**"Seeing 403 means increase retries."** No. Inspect RAM/identity.

**"Retries only need `maxAttempts`, not a deadline."** Insufficient; total time budgets matter too.

**"A new `NextToken` can be generated when the prior page failed."** No; use tokens only from valid responses.

**"Checkpoints should advance before persisting the page to save time."** Crashes can lose data.

**"Caching guarantees data is always real-time."** No. Display `lastSyncedAt` and `stale` indicators.

**"Finishing a scan lets you auto-delete all unseen resources."** Not unless consistency and scope are verified.

**"Different pages always reflect a single consistent point in time."** Not unless the API guarantees snapshots.

**"Dashboards should call `DescribeInstances` on every page load."** Usually no; caching and background scans reduce load.

**"To test a limiter, flood 10,000 requests at the account."** No; use fake APIs/offline tests.

**"Forgetting to log `requestCount` is fine because read APIs are free."** Quotas, egress, SLOs, and operations still apply.

**"Having a `RequestId` means all SDK internal retries were counted."** Not necessarily; instrument at the right layer.

**"When Singapore is throttled, call Tokyo's endpoint to read Singapore data."** No. Endpoint and region resource scopes must match.

## 21. Production Checklist: Go/No-Go Before Enabling Inventory Scans

### 21.1. API Contract and Pagination

- [ ] Verified exact product, API version, region, and operation.
- [ ] `DescribeInstances` uses `MaxResults/NextToken`, never accidentally `PageNumber`.
- [ ] Never mixes `MaxResults/NextToken` with `PageNumber/PageSize` in one request.
- [ ] `MaxResults` stays within API bounds (max 100 for `DescribeInstances`).
- [ ] First call omits `NextToken`; subsequent calls pass the exact received token.
- [ ] Loop terminates when response token is null/blank.
- [ ] `TotalCount` is never used as the token-mode stop condition.
- [ ] Repeated/cyclic tokens are detected.
- [ ] `maxPages`/`maxItems`/deadlines prevent infinite loops.
- [ ] Handles empty pages with `NextToken`, duplicate IDs, and cursor expiration.
- [ ] Filters/account/region/`MaxResults` stay constant across a single scan.
- [ ] APIs lacking token support use separate page-number code per contract.
- [ ] Integration tests cover few, many, and zero ECS instances.
- [ ] Never promotes `PARTIAL` or `FAILED` snapshots.

### 21.2. Rate Limiting, Retries, and Concurrency

- [ ] Checked **Quota Center → API Rate Limits** for the exact account/region/action.
- [ ] Distinguished API rate limits from ECS vCPU/SG/EBS resource quotas.
- [ ] Reserved budget for ECS console, Terraform, and other callers.
- [ ] Dedicated per-account+region+action pacing and concurrency caps.
- [ ] Multiple ACK Pods/SAE instances share a coordinator or distributed limiter.
- [ ] Limiters are never re-instantiated inside HTTP requests.
- [ ] Bounded queues, max wait, and backpressure configured.
- [ ] Retries apply only to properly classified transient/throttle errors.
- [ ] `Throttling.PageNumberLimited` resolved via pagination migration, not blind retries.
- [ ] SDK `autoretry` and app retries do not stack beyond budget.
- [ ] Every actual attempt is metered and acquires a limiter permit.
- [ ] Retries enforce `maxAttempts`, full-jitter backoff, and total deadlines.
- [ ] Cooldown/recovery policy exists for minute-window ECS throttling.
- [ ] IAM 403/invalid parameter/TLS errors fail fast and alert.
- [ ] Write APIs like `RunInstances` never retry blindly; use idempotency tokens where supported.

### 21.3. Snapshots, Caching, and Correctness

- [ ] Full scans have one coordinator per scope with leader lease/fencing.
- [ ] Tracks `scanId` and `status=RUNNING/COMPLETE/PARTIAL/FAILED`.
- [ ] Page items and cursor checkpoints commit atomically.
- [ ] Deduplication key built from `account/region/instanceId`.
- [ ] Cursor checkpoints reset/restart when query context changes or tokens expire.
- [ ] Staging snapshots promote **only when `COMPLETE`**.
- [ ] Dashboards display `lastSyncedAt` and stale status.
- [ ] Reconciliation/expiry rules exist before marking resources deleted.
- [ ] Cache TTL and per-region freshness SLAs defined.
- [ ] Never deletes/cleans up ECS resources due to a single incomplete scan.
- [ ] Fallback to the last complete snapshot on API quota/network outages.
- [ ] Tested concurrent scans, worker crashes, and leader failovers.
- [ ] Health checks never perform full inventory scans.

### 21.4. Security and Operations

- [ ] Credentials use RAM roles/OIDC/STS or approved sources; zero root AKs.
- [ ] RAM `ecs:DescribeInstances` permissions and resource conditions reviewed.
- [ ] Public/VPC endpoints verified per region, preserving HTTPS/TLS validation.
- [ ] HTTP users cannot supply arbitrary OpenAPI endpoints.
- [ ] Zero logging of AccessKeys/STS tokens, full ECS responses, or raw `NextToken`s.
- [ ] Metric labels have bounded cardinality, excluding `instanceId`/tokens.
- [ ] Sanitized logs capture `RequestId`/region/action/error code.
- [ ] Alerts configured for `Throttling`, cursor errors, stale snapshots, and partial scans.
- [ ] SDK/Tea dependency versions pinned and scanned for CVEs.
- [ ] Quotas, read traffic, network, and SLS costs estimated.
- [ ] Offline unit tests pass before running live read-only integration tests.
- [ ] Never flood live cloud accounts to test throttling.
- [ ] Assigned owner, change ticket, rollback plan, and Go/No-Go evidence.

### 21.5. Go/No-Go Sheet

~~~yaml
# Review worksheet, NOT an Alibaba Cloud SDK configuration.
goNoGo:
  module: CLOUD_PROVIDERS_ALIBABA
  chapter: "Java SDK and OpenAPI"
  lesson: "Pagination, rate limiting, and controlling API request volume"
  product: "ECS"
  apiVersion: "2014-05-26"
  action: "DescribeInstances"
  regionId: "ap-southeast-1"
  pagination:
    mode: "NextToken/MaxResults"
    maxResults: 100
    tokenEndConditionTested: "<evidence>"
    tokenLoopDetected: "<evidence>"
    partialNotPromoted: "<evidence>"
  rateLimit:
    quotaCenterValue: "<account/region-specific>"
    globalBudgetReviewed: "<evidence>"
    requestAttemptsMeasured: "<evidence>"
    maxRetriesPerPage: 3
    maxConcurrency: "<approved>"
    retryBackoffValidated: "<evidence>"
  correctness:
    uniqueIdsReconciled: "<evidence>"
    queryFingerprintChecked: "<evidence>"
    checkpointAtomicityReviewed: "<evidence>"
    cachedSnapshotFreshnessVerified: "<evidence>"
  operations:
    RAMLeastPrivilegeReviewed: "<evidence>"
    sensitiveDataRedacted: "<evidence>"
    alertingConfigured: "<evidence>"
    owner: "<approved-owner>"
    goNoGoDecision: "<pending>"
~~~

Never mark PASS simply because code was written or a lesson was completed. Require timestamped test evidence with verified identity, region, and reviewer.

## 22. Self-Assessment Questions

1. Why might a single `DescribeInstances` call not return all ECS instances?
2. How does `PageNumber/PageSize` differ from `NextToken/MaxResults`?
3. Which pagination mode does `DescribeInstances` documentation updated 10/09/2026 recommend?
4. Why shouldn't both pagination styles be mixed in one request?
5. What is the maximum `MaxResults` for `DescribeInstances`?
6. Should `NextToken` be passed on the first token-mode API call?
7. How do you detect the last page in token mode?
8. Why might an empty page still require fetching the next page?
9. Why shouldn't `TotalCount` be used as a stop condition with `DescribeInstances` `NextToken`?
10. Is a pagination token the same as an STS token?
11. Why shouldn't you decode tokens yourself to calculate page offsets?
12. What should happen if an API returns the same token twice?
13. How do you prevent a scan from looping indefinitely?
14. Can a scan stopped by a deadline be marked `COMPLETE`?
15. What should you do if a cursor expires across a restart?
16. Why are idempotent upserts and `scanId` important?
17. If ECS resources change between pages, what anomalies can occur?
18. Why doesn't deduplicating by `instanceId` guarantee snapshot isolation?
19. Across which dimensions are ECS API rate limits typically tracked?
20. Do the Console, Terraform, and Java SDK compete for the same quota?
21. Why doesn't having multiple RAM roles in an account multiply API quotas?
22. How does an API rate limit differ from an ECS vCPU quota?
23. Where do you find actual quotas, and should you hardcode one default QPS for all regions?
24. How do `Throttling` and `Throttling.PageNumberLimited` differ in remediation?
25. Why can SDK `autoretry=true` cause an application limiter to undercount actual attempts?
26. Is `RuntimeOptions.autoretry` enabled by default in Java V2.0?
27. Can Classic Java V1.0's advanced throttling `RetryPolicy` be used directly with V2.0 Tea?
28. How do `Semaphore(3)` and 3 QPS differ?
29. With 8 ACK Pods each running at 1 QPS, what can total demand reach?
30. When is a distributed limiter or single inventory coordinator required?
31. What does `RequestPacer` use `System.nanoTime()` for?
32. Why must retries also acquire a rate-limiter permit?
33. Why does exponential backoff need jitter when thousands of clients fail together?
34. What error distinction do `TeaException` and `TeaUnretryableException` provide?
35. Should you increase retries on `UnauthorizedOperation`?
36. Why do read-only `DescribeInstances` retries differ from `RunInstances`?
37. Why commit page items and the next token checkpoint in one transaction?
38. Why shouldn't a `PARTIAL` scan be served as a complete snapshot?
39. Caching cuts OpenAPI requests, but what trade-off does it introduce?
40. When should you use targeted API filters instead of full scans?
41. Why doesn't ActionTrail replace application metrics for pages and retries?
42. Which metrics catch pagination regressions?
43. Why shouldn't `NextToken` be used as a metric label?
44. What evidence does a Go/No-Go review require?
45. Why shouldn't you flood a real account to test throttling?

**Answer hints:** (1) API paginates by default; (2) page number/offset vs. opaque cursor; (3) `NextToken/MaxResults`; (4) conflicting semantics, token mode takes precedence; (5) 100; (6) no; (7) no token remains; (8) contract may still return another token; (9) invalid in token mode; (10) no; (11) opaque; (12) fail fast; (13) `maxPages`/`maxItems`/deadline; (14) no; (15) restart scan + reconcile; (16) prevent lost pages/duplicates; (17) duplicates/gaps/staleness; (18) cursors do not promise snapshots; (19) account/region/action; (20) yes; (21) shared account quota; (22) API calls vs. cloud resources; (23) Quota Center; no; (24) backoff vs. pagination migration; (25) internal retries; (26) no; (27) no; (28) concurrency vs. rate; (29) 8 QPS; (30) multi-replica shared account; (31) monotonic duration; (32) every attempt is an API call; (33) avoid retry herds; (34) service business vs. exhausted network; (35) no; (36) write side effects/idempotency; (37) crash consistency; (38) missing resources; (39) stale data; (40) when only a subset is needed; (41) insufficient granularity/coverage; (42) calls per scan/pages/cursor errors; (43) secrets/context/cardinality; (44) live tests/quota/security/metrics/snapshots/owner; (45) disrupts account and other callers' quotas.

## 23. Official Documentation and References

Content cross-referenced against public documentation prior to **29/11/2026**. Always re-verify versions/regions/API operations and quotas on your **live account**, as product API contracts, rate limits, and SDKs can change.

### 23.1. ECS API Pagination and Quotas

- [ECS DescribeInstances — API 2014-05-26](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describeinstances) — `NextToken/MaxResults`, `PageNumber` deprecated, `MaxResults` max 100, `Throttling.PageNumberLimited`, `TotalCount` in token mode; updated 10/09/2026.
- [ECS API call throttling](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-throttling) — per account/region/action quotas, console/Terraform/SDK aggregate, minute T/T+1 windows, recovery guidance; updated 25/06/2026.
- [ECS Quota management](https://www.alibabacloud.com/help/en/ecs/user-guide/quota-management) — checking API Rate Limits in Quota Center, distinguishing ECS vs. EBS API quotas; updated 20/08/2026.
- [ECS FAQ](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-faq) — `PageNumber/PageSize` and legacy API pagination defaults.
- [ECS Limits and Quotas](https://www.alibabacloud.com/help/en/ecs/user-guide/limitations) — resource limits, API limits, and quota increase eligibility; updated 04/09/2026.
- [OpenAPI throttling and quota management](https://www.alibabacloud.com/help/en/openapi/throttling-and-quota-management) — quota format, traffic shaping, Quota Center; updated 02/06/2026.

### 23.2. Java SDK V2.0 and SDK Errors

- [ECS Java SDK V2.0 call examples](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java) — Tea Client, generated `DescribeInstancesRequest`/Response, `RuntimeOptions`; updated 10/04/2026.
- [Java SDK V2.0 common dependencies](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/) — Config/RuntimeOptions/timeout/retry/proxy.
- [Java SDK V2.0 retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries) — `autoretry=false` default, `maxAttempts`, network errors.
- [Java SDK V2.0 exception handling](https://www.alibabacloud.com/help/en/sdk/developer-reference/exception-handling) — `TeaException`, `TeaUnretryableException`, `RequestId`; updated 04/06/2026.
- [Integrate Java SDK V2.0](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-integrated-sdk) — typed requests/responses and SDK lifecycle.
- [Java SDK FAQ](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq) — throttling, 403, endpoints, invalid regions, network errors; updated 2026.
- [Classic Java V1.0 advanced backoff](https://www.alibabacloud.com/help/en/sdk/developer-reference/advanced-backoff-mechanism-based-on-the-throttling-policy) — `aliyun-java-sdk-core`, `RetryPolicy`, varying support; updated 09/09/2026. **Do not apply blindly to V2.0**.
- [Classic Java V1.0 retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries-1) — generation differences.
- [Java Async SDK retry policy](https://www.alibabacloud.com/help/en/sdk/developer-reference/configure-retry-policy) — `AsyncClient` retry config distinct from Tea sync SDK; updated 04/06/2026.

### 23.3. Generated SDK API Models and Artifacts

- [ECS 8.10.0 Java Tea DescribeInstancesRequest Javadoc](https://aliyunsdk-pages.alicdn.com/apidocs/Ecs/2014-05-26/java-tea/8.10.0/com/aliyun/ecs20140526/models/DescribeInstancesRequest.html) — setters `setNextToken`, `setMaxResults`, `setPageNumber`, `setPageSize`.
- [ECS Java Tea model package](https://aliyunsdk-pages.alicdn.com/apidocs/Ecs/2014-05-26/java-tea/8.10.0/com/aliyun/ecs20140526/models/package-summary.html) — nested `DescribeInstancesResponseBody` models.
- [Maven artifact ecs20140526](https://central.sonatype.com/artifact/com.aliyun/ecs20140526) — selecting/pinning product SDK releases.
- [Maven artifact credentials-java](https://central.sonatype.com/artifact/com.aliyun/credentials-java) — default credential provider library.

### 23.4. Advice for APIs Beyond ECS

For RDS/VPC/OSS/EventBridge, **never blindly copy `MaxResults=100` or `NextToken`** if the API does not support them. Consult the exact operation's contract. For resource create/delete APIs, **do not retry like read-only listings**; verify idempotency tokens/client tokens and reconciliation.

**Conclusion:** Controlling Alibaba Cloud OpenAPI request volume requires combining **contract-accurate pagination**, **global quota awareness**, **bounded retry/backoff**, **client-side pacing**, **a coordinator or distributed limiter**, **caching**, and **observability**. For 2026 ECS `DescribeInstances`, prefer **`NextToken/MaxResults`**, avoid `TotalCount` in token mode, guard against repeated tokens and incomplete scans, and publish snapshots only when **`COMPLETE`**. Track quotas by **account + region + API action**, remembering that Java apps, the console, and Terraform all share the same budget; isolate throttling, IAM, network, endpoint, and pagination errors. In doing so, the learning platform can manage Alibaba Cloud infrastructure efficiently, safely, and without runaway request consumption.
