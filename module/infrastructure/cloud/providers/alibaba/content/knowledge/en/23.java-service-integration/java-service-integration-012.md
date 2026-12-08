# Integration Testing with Isolated Environments and Resource Cleanup

A Java feature can pass every unit test and still fail on Alibaba Cloud: misconfigured RAM permissions, wrong OSS region, RDS connections blocked by a security group, an ACK Pod unable to reach an endpoint, or a message processed twice. Integration testing catches these issues by exercising real components together. Whenever tests create buckets, objects, ECS instances, databases, queues, or network resources, the harder challenge is **testing without impacting customer-facing environments and cleaning up every provisioned resource afterward**.

This lesson belongs to the **Service Integration in Java** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Within the module's scope across accounts, RAM, VPC, ECS, OSS, databases, containers, serverless, and events on Alibaba Cloud, it guides you through designing isolated test environments, structuring Java/Spring Boot tests, tracking created resources, and building reliable cleanup mechanisms. These practices keep systems safe and scalable while bounding test infrastructure costs.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish unit tests, contract tests, local integration tests, Alibaba Cloud integration tests, and end-to-end tests, choosing the right verification layer.
2. Design an **isolated sandbox** across account, RAM, VPC, Region, data, and budget boundaries rather than letting tests touch production resources.
3. Generate a **test run ID** and attach tags/prefixes to track ownership, expiration times, and dependencies accurately.
4. Write JUnit 5 Java tests against a shared private sandbox OSS bucket and **delete only the objects created by that test run**.
5. Evaluate Testcontainers for RDS/Redis alongside live tests against ECS/OSS/ACK/Function Compute/RocketMQ/EventBridge.
6. Implement cleanup via `try/finally` and `@AfterEach`, paired with an independent sweeper to handle abruptly killed test runners.
7. Establish completion gates: tests verified, teardown executed in dependency order, zero billable residuals confirmed, and verifiable test reports generated.

## 2. Why Integration Tests Need an Isolated Environment

Consider a Spring Boot app accepting a PDF upload from a user, storing it in OSS, writing metadata to RDS, and publishing an event for a worker. Unit tests typically mock OSS and repositories, missing all of the following:

- Whether workload credentials actually resolve from a RAM role or STS.
- Whether the Java SDK signs requests with the right endpoint, Region, and signature version.
- Whether the bucket policy allows `PutObject` and `GetObject` under the granted prefix while blocking unauthorized paths.
- Whether ACK Pods or ECS instances reach RDS across VPC/security group rules.
- How metadata transactions and event publishing behave when one step fails.
- Whether workers absorb duplicates and retries without double-writing records or objects.
- Whether test teardown truly deletes objects, queue subscriptions, test schemas, and spawned cloud resources.

Conversely, pointing a "quick test" at production risks overwriting live data, firing real notifications, running up bills, or disrupting traffic. A **sandbox** is an isolated slice with dedicated identities, networking, data, quotas, and operational ownership. Setting `TEST=true` alone is insufficient if the SDK can still resolve credentials pointing to production.

### 2.1. Combining Testing Layers Appropriately

| Testing Layer | Dependencies | What It Verifies Best | Limitations |
|---|---|---|---|
| **Unit test** | Mockito/stubs, zero cloud access | Business rules, auth checks, error mapping, retry decisions | Does not test real SDK contracts or networking |
| **Contract test** | Fake HTTP / WireMock or API contracts | Request/response format, headers, serialization, error codes | Stubs can drift from live service updates |
| **Local integration** | Testcontainers PostgreSQL/MySQL/Redis, Spring context | Repositories, migrations, transactions, cache, local lifecycles | Containers do not replicate managed RDS, OSS, RAM, or VPC |
| **Cloud sandbox integration** | Dedicated Alibaba Cloud test resources | Credentials, RAM policies, endpoints, networking, SDK behavior, live failures | Costs money, adds latency, hits quotas, risks orphaned resources |
| **Staging end-to-end** | Full staging topology | User flows, service-to-service paths, async events | Harder root-cause isolation; complex state/resource cleanup |

**Rule of thumb:** run cheap, fast, deterministic tests on every commit; run live cloud tests on schedules, before releases, or when verifying integration boundaries. Never hit cloud APIs inside unit tests, and never assume an S3 emulator or HTTP stub proves compatibility with **Alibaba Cloud OSS** RAM policies and signatures.

## 3. Designing Isolation Boundaries

A reliable test environment enforces defense in depth:

| Boundary | Implementation | Risk If Omitted |
|---|---|---|
| **Account** | Dedicated sandbox account/subaccount or admin scope | Accidental permission leaks or touching production |
| **RAM/STS** | CI role with least-privilege policies, short-lived tokens, env conditions | Tests could delete or read live customer data |
| **Network/VPC** | Dedicated VPC, vSwitch, security groups; approved routes/endpoints | Tests accidentally reach internal/production databases |
| **Namespace/prefix** | Unique `runId`, OSS prefix, ACK namespace, per-run DB schema | Parallel runs overwrite each other's data |
| **Data** | Synthetic fixtures, anonymized data, test tenant names | Customer PII leaks and compliance violations |
| **Budgets/quotas** | Resource quotas, small instance sizes, budget alerts, TTL/leases | Leftover ECS/EIP/NAT/RDS instances accrue ongoing charges |
| **Observability** | Per-run tags, logs, traces, and resource ledger | No way to attribute resources to a specific test run |
| **Cleanup** | In-test teardown + independent scheduled sweeper + post-delete checks | Killed runners leave billable cloud infrastructure behind |

**Prefer a separate Alibaba Cloud account for sandboxes** whenever feasible. Within a shared account, isolate at minimum projects/resource groups, VPCs, identities, buckets, namespaces, and data sources. Resource groups aid organization, yet **do not act as a security boundary on their own**—RAM and network policies enforce true isolation.

### 3.1. End-to-End CI to Cleanup Flow

~~~mermaid
flowchart TD
    A["CI / Test Runner"] --> B["Generate runId + verify sandbox"]
    B --> C["Obtain scoped STS / RAM role"]
    C --> D["Provision baseline test resources if needed"]
    D --> E["Record resource ledger"]
    E --> F["Run Java JUnit / Spring Boot integration tests"]
    F --> G["Collect test results + traces + estimated cost"]
    G --> H["Teardown in dependency order"]
    H --> I["Verify resources gone / non-billable"]
    I --> J{"Any residuals?"}
    J -- "No" --> K["Finish PASS/CLEAN"]
    J -- "Yes" --> L["Alert residual + run controlled sweeper"]
    L --> I
    F -. "Runner killed / timed out" .-> M["Independent TTL sweeper"]
    E -. "Ledger + tags" .-> M
    M --> H
~~~

This architecture establishes two cleanup paths: **in-run teardown** and an **independent scheduled sweeper**. Relying solely on `finally` blocks fails whenever processes get `SIGKILL`ed, CI agents crash, sessions expire, or delete calls fail partway through.

## 4. Shared Baseline Resources vs. Per-Run Ephemeral Resources

Not every test should spin up everything from scratch. Separate:

- **Long-lived sandbox baseline:** test account, base VPC, controlled security groups, private OSS bucket, one small test RDS instance, monitoring/alerts. Has an owner and steady baseline cost.
- **Per-run resources:** objects under a run prefix, dedicated DB schema, synthetic tenants, temporary ECS instances or Function Compute deployments, dedicated test message groups/subscriptions where needed.
- **Per-case resources:** individual objects, DB records, idempotency tokens, uniquely keyed messages.

Example naming convention:

~~~text
Environment: sandbox-java-integration
Region:      cn-hangzhou
Run ID:      it-20261129-build172-8f4d
OSS bucket:  myapp-integration-sandbox
OSS keys:    integration-tests/it-20261129-build172-8f4d/<case>/<uuid>
DB schema:   it_20261129_172_8f4d
ACK NS:      it-build172-8f4d
ECS name:    it-build172-8f4d-demo
Tag owner:   learning-platform-java
Tag purpose: integration-test
Tag run-id:  it-20261129-build172-8f4d
Tag expires-at: 2026-11-29T09:00:00Z
~~~

This is an **illustrative internal convention**, not universal field names accepted by every Alibaba Cloud API. Since products differ in tag/metadata support, pair naming/prefixes with a **resource ledger**.

### 4.1. Identifiers and Guardrails

`runId` must stay unique across parallel runs (e.g., build number + UUID), restricted to service-safe characters and bounded length. Never reuse bare `test` or `latest`, or concurrent builds will clobber one another.

Every test-created resource record should capture:

1. **Cloud identifier** returned by the SDK (`instanceId`, `objectKey`, etc.).
2. **Owner / `runId`** and test purpose.
3. **Creation and expiration timestamps** in an explicit format.
4. **Dependency edges** determining deletion order.
5. **Cleanup state** (`pending`, `requested`, `verified`, `failed`) and last retry timestamp.

Never write cleanup like "delete everything starting with `temp` in the account" or "delete all stopped ECS instances"—that signals broken ownership tracking.

## 5. Preparing an Alibaba Cloud Sandbox Safely

### 5.1. Pre-Flight Checklist Before Running Cloud Tests

1. Confirm account, resource group, Region, and endpoints match an **approved sandbox**, reachable from the runner.
2. Load dedicated test config; never reuse `application-prod.yml`, production JDBC URLs, or admin credentials.
3. Require a **private** bucket, allowing writes strictly under `integration-tests/*`.
4. Authenticate CI via RAM roles/STS, secrets managers, or trusted OIDC providers. Never hardcode AccessKeys in test code or print tokens in logs.
5. Restrict ECS instance families, vCPUs, and counts; block public IPs/EIPs and NAT gateways unless required by the test.
6. Set hard run timeouts, budget alerts, and automated termination when quotas are exceeded.
7. Define a manual escalation path for failed cleanups: responsible owner/team, `runId`, leftover inventory, and reconciliation steps.
8. Use synthetic fixtures; never mirror raw customer production dumps into test RDS or OSS.

### 5.2. Sample RAM Policy for OSS Testing

A role creating objects strictly within **one test prefix** needs minimal permissions per test contract:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:PutObject",
        "oss:GetObject",
        "oss:DeleteObject"
      ],
      "Resource": [
        "acs:oss:*:*:myapp-integration-sandbox/integration-tests/*"
      ]
    }
  ]
}
~~~

This sample denies `oss:ListBucket`, bucket administration, ACL edits, or reading sibling prefixes. If a test requires listing, add narrowly scoped actions and prefix conditions per OSS documentation, and evaluate bucket Deny rules, KMS keys, versioning, and organization policies. RAM permissions **never replace** programmatic sandbox account/Region guards.

Never widen permissions to `oss:*` or `*:*` just to make a test green. Keep normal test roles narrow, and use a **separate identity** for negative tests verifying access denial.

### 5.3. VPC and Connectivity

For RDS, Redis, ACK, and ECS:

- Identify whether the runner runs off-cloud, on a VPC ECS host, or in an ACK Pod, selecting public vs. internal endpoints accordingly.
- Open security groups/whitelists **strictly to the test runner's source CIDRs**—never `0.0.0.0/0` on test DBs.
- Isolate sandbox subnets and routing; never peer into production to "fix" a test timeout.
- When using internal OSS endpoints, remember external browsers/runners outside the VPC cannot resolve them while in-VPC backends can.
- Verify ACK `NetworkPolicy`, secrets, and `ServiceAccount` isolation independently—a Kubernetes namespace alone is only a logical grouping, not a network or IAM boundary.

## 6. Designing Tests: Explicit Data and Ownership

Each integration test should specify at least:

| Element | Example Content |
|---|---|
| **Given** | Private sandbox bucket, least-privilege RAM role, per-run unique object key |
| **When** | Java SDK calls `putObject` followed by `getObject` |
| **Then** | Returned bytes match expectations and metadata/signing succeed |
| **Cleanup** | Deletes only the created `objectKey` and verifies no stray object/version remains |
| **Failure modes** | Missing permissions, wrong endpoint, network timeout, SDK 403/404/5xx errors |
| **Time limit** | Dedicated connect/read timeouts and suite-level deadline |
| **Observation** | `runId`, operation, region, `requestId`/`correlationId`, elapsed time; zero secrets logged |

Separate **system-under-test bugs** from **test-infrastructure failures**. If quota exhaustion from uncleaned prior runs breaks a test, flag the broken sandbox rather than filing a bug against the application's upload service.

### 6.1. Deterministic Data Fixtures

Tests should synthesize their own fixtures instead of expecting a random pre-existing record in the sandbox:

~~~json
{
  "tenantId": "tenant-it-8f4d",
  "objectKey": "integration-tests/it-20261129-build172-8f4d/report/report-a.pdf",
  "contentType": "application/pdf",
  "expectedChecksum": "fixture-sha256-in-test-code",
  "createdBy": "java-integration-suite",
  "purpose": "verify upload-read"
}
~~~

The checksum string above is placeholder prose, not a real file digest. In test code, compute the SHA-256 checksum from the fixture bytes to verify downloaded content accurately. Never treat OSS `ETag` as an automatic SHA-256 hash—`ETag` semantics vary by upload method, especially multipart uploads.

## 7. Preparing the Java / Spring Boot Project and Test Tooling

Typical stack:

| Component | Purpose | Notes |
|---|---|---|
| JUnit Jupiter 5 | Test cases and lifecycle hooks | `@Test`, `@BeforeEach`, `@AfterEach`, `@Tag` |
| AssertJ / JUnit Assertions | Payload and exception assertions | Pick one consistent style |
| Spring Boot Test | Load app context, test repositories/controllers | Can swap in mocked cloud adapters locally |
| Testcontainers | Self-hosted Postgres/MySQL/Redis containers | Does not emulate managed RAM, OSS, or RDS semantics |
| Mockito / WireMock | Stub SDK boundaries and HTTP errors | Ideal for rare failures and negative flows |
| OSS SDK for Java V1 | Live integration with OSS | Example below uses `com.aliyun.oss:aliyun-sdk-oss` |
| Docker / CI agent | Run containers and integration suites | Runner needs Docker daemon for Testcontainers |
| Observability | Logs, traces, metrics, and CI artifacts | Never emit raw credentials, signed URLs, or DB passwords |

Minimal Maven dependencies (versions are **illustrative**; synchronize with your tested project BOM):

~~~xml
<dependencies>
  <dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.3</version>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>com.aliyun.oss</groupId>
    <artifactId>aliyun-sdk-oss</artifactId>
    <version>3.18.4</version>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

In Spring Boot projects, let Boot's BOM manage JUnit Jupiter versions without explicit overrides. Configure Maven Surefire/Failsafe and naming rules (`*Test` vs. `*IT`) consistently so cloud integration tests **never run accidentally** during fast unit-test builds. OSS SDK V1 differs from OSS SDK Java V2 and the V2.0 OpenAPI SDKs (ECS/RDS)—never mix APIs or exception hierarchies across them.

## 8. Real Sandbox Integration Test Example with OSS

### 8.1. Design Decisions in This Example

- Targets a **pre-provisioned, separately managed sandbox bucket**; the test **never** creates or deletes buckets.
- Places objects under `integration-tests/<runId>/<uuid>/`, isolating each case in a unique prefix.
- Registers keys for cleanup **before issuing `PUT`**, so cleanup still knows the key if the SDK times out after OSS stored the object.
- Uses OSS Signature V4 in Java SDK V1.
- Runs strictly when `ALI_OSS_IT_ENABLED=true`; otherwise JUnit skips the class cleanly.
- Requires explicit **sandbox** endpoint, region, bucket, and credentials before execution.
- Verifies downloaded bytes match uploaded bytes; `@AfterEach` deletes all registered keys and shuts down the OSS client.
- Never calls `deleteBucket` or lists/wipes the entire bucket.
- Tests **non-versioned single-part** objects; bucket versioning and multipart uploads require dedicated cleanup logic.

### 8.2. Environment Configuration

~~~text
ALI_OSS_IT_ENABLED=true
ALI_OSS_TEST_REGION=cn-hangzhou
ALI_OSS_TEST_ENDPOINT=https://oss-cn-hangzhou.aliyuncs.com
ALI_OSS_TEST_BUCKET=myapp-integration-sandbox
ALI_TEST_RUN_ID=build172-8f4d

# If using the OSS SDK V1 environment variable provider for a local demo:
OSS_ACCESS_KEY_ID=<sandbox-temporary-access-key-id>
OSS_ACCESS_KEY_SECRET=<sandbox-temporary-access-key-secret>
OSS_SESSION_TOKEN=<sandbox-sts-session-token-if-used>
~~~

Secret variables belong strictly in secret stores or runtime environments, **never committed to Git**. On CI with STS/RAM roles, pick the credential provider matching your identity type and SDK docs rather than assuming every SDK reads identical environment variables or auto-refreshes tokens. Keep STS lifetimes long enough for the suite without making them overly broad.

### 8.3. Illustrative JUnit 5 Test

~~~java
package example.integration;

import com.aliyun.oss.ClientBuilderConfiguration;
import com.aliyun.oss.OSS;
import com.aliyun.oss.OSSClientBuilder;
import com.aliyun.oss.common.auth.CredentialsProviderFactory;
import com.aliyun.oss.common.comm.SignVersion;
import com.aliyun.oss.model.OSSObject;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;

import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;

@Tag("cloud-integration")
@EnabledIfEnvironmentVariable(
        named = "ALI_OSS_IT_ENABLED", matches = "true")
class OssSandboxIT {

    private OSS oss;
    private String bucket;
    private String prefix;

    // Track ONLY keys created by this test run; NEVER list the whole bucket to delete.
    private final List<String> createdKeys = new ArrayList<>();

    @BeforeEach
    void setUp() {
        String region = required("ALI_OSS_TEST_REGION");
        String endpoint = required("ALI_OSS_TEST_ENDPOINT");
        bucket = required("ALI_OSS_TEST_BUCKET");

        // Extra safeguard: never rely on the ENABLED flag alone.
        if (!bucket.endsWith("-sandbox")) {
            throw new IllegalStateException(
                    "Bucket name is not approved for sandbox testing");
        }

        String runId = required("ALI_TEST_RUN_ID")
                .replaceAll("[^A-Za-z0-9_-]", "-");

        prefix = "integration-tests/"
                + runId + "/" + UUID.randomUUID() + "/";

        ClientBuilderConfiguration configuration =
                new ClientBuilderConfiguration();
        configuration.setSignatureVersion(SignVersion.V4);

        oss = OSSClientBuilder.create()
                .endpoint(endpoint)
                .region(region)
                .credentialsProvider(
                        CredentialsProviderFactory
                                .newEnvironmentVariableCredentialsProvider())
                .clientConfiguration(configuration)
                .build();
    }

    @Test
    void uploadThenDownloadPreservesBytes() throws Exception {
        String key = prefix + "hello.txt";

        // Register BEFORE PUT: even on timeout the object may exist.
        createdKeys.add(key);

        byte[] expected =
                "Integration test on Alibaba Cloud OSS!"
                        .getBytes(StandardCharsets.UTF_8);

        oss.putObject(
                bucket, key, new ByteArrayInputStream(expected));

        OSSObject downloaded = oss.getObject(bucket, key);
        try (InputStream in = downloaded.getObjectContent()) {
            byte[] actual = in.readAllBytes();
            assertArrayEquals(expected, actual);
        }
    }

    @AfterEach
    void deleteOwnedObjectsAndCloseClient() {
        RuntimeException cleanupProblem = null;

        try {
            if (oss != null) {
                for (String key : createdKeys) {
                    try {
                        oss.deleteObject(bucket, key);
                    } catch (Exception ex) {
                        if (cleanupProblem == null) {
                            cleanupProblem = new IllegalStateException(
                                    "Failed to delete test object: " + key, ex);
                        } else {
                            cleanupProblem.addSuppressed(ex);
                        }
                    }
                }
            }
        } finally {
            createdKeys.clear();
            if (oss != null) {
                oss.shutdown();
                oss = null;
            }
        }

        if (cleanupProblem != null) {
            throw cleanupProblem; // CI must surface cleanup failures visibly.
        }
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing sandbox configuration: " + key);
        }
        return value.trim();
    }
}
~~~

**Assumptions to keep in mind:**

- Checking `-sandbox` on the bucket name is an **illustrative guard**, not cryptographic proof the account is a sandbox. Verify **account ID, resource group, and STS role** via trusted pipeline config or identity verification APIs rather than trusting bucket names alone.
- This snippet tests **single-part objects** without bucket versioning. With versioning on, `deleteObject` inserts a delete marker rather than deleting all versions; cleaning versioned objects requires iterating `versionId`s with matching permissions.
- Multipart upload tests can leave **incomplete multipart uploads**; invoke abort-multipart cleanup and configure lifecycle expiration rules.
- `@AfterEach` runs only if the JVM survives to teardown. If the runner is killed mid-run, only an independent sweeper backed by a durable ledger reclaims orphans.
- `oss.shutdown()` closes the test client; in Spring Boot production code, manage a singleton client bean tied to application shutdown. Never delete the baseline test bucket during teardown.
- This test verifies the happy upload/download/cleanup path; test 403 denials or network timeouts in dedicated negative tests without sabotaging production networking.

### 8.4. Why Register Resources Before Creation?

A `putObject` call can time out in Java after OSS already committed the upload. Adding the key to the cleanup list only after a 200 OK leaves **orphaned objects missing from teardown**. Registering beforehand ensures reliable cleanup.

Apply the same rule to ECS `RunInstances`, database provisioning, or Function Compute deploys: record the **creation intent** in a ledger first, attach a client/idempotency token where supported, and update with the returned resource ID afterward. If the response drops, reconcile using the token/tags/prefix within test scope before retrying creation.

## 9. Testing Spring Boot and Databases with Testcontainers

You do not need a fresh RDS instance per commit. At the repository/transaction layer, Testcontainers spins up containerized PostgreSQL or MySQL matching your target engine version:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
@Testcontainers
class DatabaseLocalIntegrationTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    javax.sql.DataSource dataSource;

    @Test
    void canConnectAndApplyMigrations() throws Exception {
        try (var connection = dataSource.getConnection()) {
            assertTrue(connection.isValid(3));
        }
        // Production suites assert schema/migrations and repository logic.
    }
}
~~~

Include `spring-boot-testcontainers`, `testcontainers-junit-jupiter`, the JDBC driver, and migration tools per your build config. This is a **local test**—it does not verify **Alibaba Cloud RDS** private endpoints, security whitelists, TLS certs, HA failover, or backups.

To test against real sandbox RDS:

- Use a **dedicated test RDS instance** with a per-run schema, database, and scoped test user.
- Run migrations inside that schema, load synthetic fixtures, and test TLS/timeouts, queries, transactions, isolation levels, and rollback/compensation.
- Drop the per-run schema/database only after workers disconnect, verifying no dependent objects linger.
- Never rely solely on `@Transactional` test rollback when code commits on separate threads/connections, `@TransactionalEventListener`s, queue consumers, or async jobs.
- Isolate RDS provisioning tests in a dedicated suite with explicit budgets and tear down dependent resources **before** deleting the instance.

### 9.1. RDS Test Data Isolation Strategies

| Isolation Level | Pros | Risks / Prerequisites |
|---|---|---|
| Per-test transaction rollback | Fast, minimal cleanup | Misses multi-connection/process commits and external side effects |
| Per-run schema | Parallel runs rarely collide | Must drop schemas cleanly after active connections/jobs drain |
| Per-run database in shared test RDS | Clearer separation | Requires managing per-DB users/grants and DB cleanup |
| Dedicated RDS instance per suite | Tests provisioning and instance settings | High cost, slow startup/teardown, leftover dependent resources |
| Snapshot/restore fixture | Consistent baseline dataset | Slow, incurs storage cost; guard against PII in snapshots |

In all cases, **never run `DROP DATABASE` or broad wipes solely because an env var says "test."** Verify account identity, `runId`-scoped names, allowlists, and least-privilege grants.

## 10. Event, Cache, and Async Integration Testing

Workflows touching Redis/Tair, RocketMQ, EventBridge, Function Compute, or webhooks can leave behind messages, cache keys, subscriptions, or triggers—and can suffer cross-talk from stale messages left by earlier runs.

### 10.1. ID Isolation and Termination Criteria

- Embed `runId` inside `correlationId`, message keys, idempotency keys, or business payloads.
- Create per-run consumer groups where supported; never share production consumer groups.
- Use pre-allocated test topics/queues; check each product's docs to decide whether per-run groups, consumers, or subscriptions are required.
- Poll for **final state** up to a bounded deadline instead of blind `Thread.sleep` calls to handle eventual consistency cleanly.
- Prove *idempotency* by publishing the same `eventId` twice and asserting only one business outcome occurs.
- At teardown, disable publishers/triggers, wait for consumers to drain, delete temporary subscriptions/groups/queues, and remove objects, DB rows, and cache keys.

Test-layer polling example:

~~~java
long deadline = System.nanoTime()
        + java.util.concurrent.TimeUnit.SECONDS.toNanos(30);

boolean completed = false;
while (System.nanoTime() < deadline) {
    if (repository.hasProcessedEvent(testEventId)) {
        completed = true;
        break;
    }
    Thread.sleep(250);
}

org.junit.jupiter.api.Assertions.assertTrue(
        completed, "Event processing did not complete within 30 seconds");
~~~

Tune polling intervals and deadlines to real SLOs. Receiving one message never proves all downstream side effects finished. When testing retries, duplicates, or DLQs, verify queued tasks drained and clean the test namespace afterward.

### 10.2. Preventing Side Effects Outside the Sandbox

Guard strictly against:

- Emails, SMS, push notifications, or webhooks reaching real users.
- Paid third-party payment/external API calls.
- EventBridge rules or Function Compute triggers pointing at production endpoints.
- Callback URLs in test config containing production hostnames.
- Production cache key prefixes or shared Redis/Tair clusters.

Route tests to sandbox sinks, mock email providers, test endpoints, and egress-restricted policies. Carrying an `isTest=true` payload flag still causes real harm if a consumer ignores it—**infrastructure and permission boundaries** beat relying solely on application flags.

## 11. Temporary Infrastructure on ECS, ACK, and Networking

Infrastructure-provisioning tests differ from data-only tests. Whenever tests create ECS instances, VPCs/vSwitches, security groups, EIPs, SLBs/ALBs, ACK namespaces, disks, snapshots, or RDS instances, model them as a **dependency graph**:

~~~mermaid
flowchart LR
    VPC["VPC / vSwitch (sandbox)"] --> SG["Security group"]
    SG --> ECS["Test ECS instance"]
    ECS --> DISK["Data disk / snapshot (config-dependent)"]
    ECS --> EIP["EIP / public IP (config-dependent)"]
    ACK["Sandbox ACK cluster"] --> NS["Per-run Namespace"]
    NS --> POD["Workloads/Jobs"]
    NS --> LB["LoadBalancer Service / ALB resources"]
    RDS["Sandbox RDS"] --> SCHEMA["Per-run Database/schema"]
    OSS["Sandbox OSS bucket"] --> PREFIX["Per-run Object prefix"]
~~~

This diagram illustrates example dependencies, **not** every Alibaba Cloud ownership/deletion rule. Tear down **children before parents** and wait for actual deletion state transitions.

| Resource | Per-Run Naming | Scoped Cleanup | Common Pitfalls |
|---|---|---|---|
| OSS objects | Prefix + UUID | Delete keys/versions created by run; abort multiparts | Versioning/delete markers; lifecycle rules are not instant |
| RDS schema/DB | `it_<runId>` | Close connections/jobs, drop exact schema/DB | Leftover threads, lingering users/grants |
| ECS instance | Tag/`runId` + `instanceId` | Release instance after workload stops | **Stopping ≠ releasing**; disks/EIPs/snapshots keep billing |
| EIP/NAT/LB | ID + run tag | Unbind and release in order | Network resources can outlive ECS instances |
| ACK namespace | Namespace + label | Delete workloads/Services/PVCs per reclaim policy, then namespace | Cloud LBs/PVs linger; stuck Kubernetes finalizers |
| Function Compute | Isolated service/function/alias | Disable triggers first, then delete test functions | Active triggers keep firing until disabled |
| RocketMQ/EventBridge | Isolated consumer/subscription/rule | Stop producers/triggers, drain consumers, delete rules | Queued retries continue after test exits |
| Logs/monitoring | Run resource/tag | Short retention and capped ingestion | Logs/traces keep billing after compute dies |

On ECS, `StopInstance` is not `DeleteInstance`. Watch out for deletion protection on managed resources—**never strip deletion protection off shared/non-run resources** to force cleanup through. On shared baseline ACK clusters, create and delete temporary namespaces/workloads rather than deleting the cluster after every test run.

## 12. Resource Ledger: Recording Everything That Must Be Cleaned Up

`@AfterEach` handles a single object nicely, but multi-resource workflows need a **resource ledger** persisted in a test control-plane database, dedicated object store, or CI metadata service with appropriate retention and access controls.

Sample ledger manifest:

~~~json
{
  "runId": "it-20261129-build172-8f4d",
  "environment": "sandbox-java-integration",
  "accountAlias": "sandbox-account",
  "region": "cn-hangzhou",
  "startedAt": "2026-11-29T08:00:00Z",
  "expiresAt": "2026-11-29T10:00:00Z",
  "status": "TEARDOWN_PENDING",
  "resources": [
    {
      "type": "OSS_OBJECT",
      "resourceId": "myapp-integration-sandbox/integration-tests/it-20261129-build172-8f4d/report-a.pdf",
      "createdByRun": true,
      "cleanupState": "PENDING"
    },
    {
      "type": "ECS_INSTANCE",
      "resourceId": "i-example-only-abc123",
      "createdByRun": true,
      "cleanupState": "PENDING"
    }
  ]
}
~~~

This is a **suggested internal schema**, not an official Alibaba Cloud API payload (`i-example-only-abc123` is illustrative).

**Key rule:** record **creation intent** and `runId` before invoking the cloud API, then attach the returned `resourceId`. When a create call drops its response, reconcile via idempotency token, tags, prefix, and timestamps. Coordinate concurrent sweeper updates to the ledger with state checks so two workers do not race deletions or prematurely mark resources gone.

### 12.1. Cleanup State Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> CREATED
    PLANNED --> UNCERTAIN: Timeout after create
    UNCERTAIN --> CREATED: Reconciled existing resource
    UNCERTAIN --> VERIFIED_GONE: Reconciled absent resource
    CREATED --> DELETE_REQUESTED
    DELETE_REQUESTED --> VERIFYING
    VERIFYING --> VERIFIED_GONE: API confirms resource gone
    VERIFYING --> RETRYABLE_FAILURE: Still exists / transient error
    RETRYABLE_FAILURE --> DELETE_REQUESTED: Bounded backoff
    RETRYABLE_FAILURE --> NEEDS_OPERATOR: Retries exhausted / permission denied
    VERIFIED_GONE --> [*]
    NEEDS_OPERATOR --> [*]
~~~

Separate `DELETE_REQUESTED` from `VERIFIED_GONE`. Asynchronous delete APIs on ECS, RDS, and ACK often return success once deletion is **accepted**; poll describe APIs until the resource disappears, reaches a terminal state, or exceeds the deadline.

## 13. Safe, Idempotent, Re-Runnable Cleanup Algorithm

Reliable cleanup must be **idempotent**, crash-recoverable, and strictly bounded by ownership:

1. **Seal the run:** block test workers from spawning new resources once the run finishes or its lease expires; disable publishers, triggers, and background jobs first.
2. **Load ledger + verify sandbox:** confirm account, Region, resource group, owner/`runId`, and tracked resources; abort immediately on any mismatch.
3. **Reconcile:** locate live resources by recorded ID (or tightly scoped tag/prefix after prior timeouts); never scan and wipe account-wide.
4. **Order deletions:** children before parents per service dependencies (e.g., delete LoadBalancer/PVCs in a namespace before tearing down a suite-created VPC).
5. **Call delete idempotently:** treat "not found" as `VERIFIED_GONE`; apply jittered backoff and bounded retries on throttling or 5xx errors.
6. **Verify completion:** poll status APIs up to a deadline, separating "deleting" from real failures.
7. **Persist status:** record `VERIFIED_GONE`, `RETRYABLE_FAILURE`, or `NEEDS_OPERATOR`, attempt counts, and secret-redacted messages.
8. **Report residuals:** fail CI or alert if any billable resource remains; never report `CLEAN` unverified.
9. **Retain ledger/cleanup logs** for auditing even after cloud resources are gone.

### 13.1. Sweeper Pseudocode

~~~text
function sweep(expiredRuns):
    for run in expiredRuns:
        if run.environment != ALLOWLISTED_SANDBOX:
            report_blocked(run, "wrong environment")
            continue

        if run.owner != EXPECTED_TEST_OWNER:
            report_blocked(run, "wrong owner")
            continue

        if not verifyAccountAndRegion(run):
            report_blocked(run, "account/region mismatch")
            continue

        stopBackgroundWritersAndTriggers(run)

        for resource in reverseDependencyOrder(run.resources):
            if not matchesExplicitOwnedIdOrPrefix(resource, run):
                report_blocked(resource, "ownership uncertain")
                continue

            if resource.protected or resource.sharedBaseline:
                report_blocked(resource, "protected/shared")
                continue

            deleteWithBoundedRetryAndBackoff(resource)
            verifyDeletionWithDeadline(resource)
            persistCleanupState(resource)

        reportResiduals(run)
~~~

This pseudocode models **algorithmic flow**, not an API-ready script. Implement it with real service SDKs (ECS, OSS, RDS, SLB, Function Compute, etc.), explicit account validation, and resource-specific state mapping.

### 13.2. Two Cleanup Layers Are Mandatory

| Layer | Trigger | Strengths | Blind Spots |
|---|---|---|---|
| In-test / CI teardown | End of test (including normal assertion failures) | Exact in-memory context and created-key list | Runner `SIGKILL`, network drop, crash, expired credentials |
| Independent TTL sweeper | Periodic cron scanning ledger/leases | Reclaims orphans and drives retries | Cannot prove ownership if ledgers/tags were never recorded |

Expiration timestamps in ledgers/tags feed the sweeper, while OSS **lifecycle rules** add a backup safety net. Lifecycle rules expire objects by prefix/tags over days per product rules, yet rarely provide immediate post-test cleanup and need extra rules for noncurrent versions and incomplete multipart uploads.

## 14. Cleanup Ordering Across Multi-Service Workflows

Suppose a test executes:

1. Upload report PDF to OSS.
2. Insert metadata row into RDS.
3. Publish event to RocketMQ/EventBridge.
4. Trigger Function Compute or an ACK worker.
5. Worker generates a thumbnail in OSS.
6. Updates status to `COMPLETED`.

During teardown, deleting the report while the worker is still active risks the worker recreating objects or throwing noisy errors afterward.

Example cleanup order:

~~~mermaid
flowchart TD
    A["Stop job-creating APIs and test producers"] --> B["Disable triggers / consumers / crons"]
    B --> C["Wait for in-flight jobs to finish or time out"]
    C --> D["Delete child artifacts: thumbnails, temp objects, cache keys"]
    D --> E["Delete test metadata and event/outbox rows"]
    E --> F["Delete source objects / versions / multiparts"]
    F --> G["Delete test groups/namespaces/functions once safe"]
    G --> H["Verify zero residuals across DB/OSS/queues/network"]
    H --> I["Close ledger + report costs"]
~~~

This order reflects one **illustrative workflow** and adapts to data ownership. Sometimes metadata must be deleted **after** objects so workers do not regenerate state; base the sequence on real side effects and stop producers/consumers first.

Never declare "cleanup succeeded" simply because DB rows are gone—OSS objects, log streams, event subscriptions, ECS instances, EIPs, snapshots, and temporary RDS schemas each have independent lifecycles.

## 15. Testing the Failure Paths of Cleanup Itself

A cleanup pipeline tested only on happy runs leaks orphans in production. Test at least:

| Simulated Failure | What Must Hold |
|---|---|
| Unit/integration assertion fails mid-test | `@AfterEach` still runs and deletes registered objects |
| `PUT` OSS times out after server stored object | Ledger recorded key pre-`PUT`; cleanup still deletes it |
| `DELETE` OSS returns throttling / 5xx | Bounded retries execute, logging attempts and final state |
| Resource already deleted externally | Cleanup stays idempotent; treats "not found" as clean |
| One resource returns `403` during delete | Does not swallow error; flags residual for permission/operator action |
| Runner killed before teardown | TTL sweeper picks up expired run and cleans resources |
| Connection drops mid-ECS release | Reconciles `instanceId` and status instead of blind create/delete |
| ACK namespace stuck on finalizer/PV/LB | Reports lingering dependencies instead of marking `CLEAN` |
| OSS versioning enabled | Exercises delete markers, noncurrent versions, and version-delete perms |
| Aborted multipart upload | Aborts multipart uploads or enforces incomplete-multipart lifecycle |
| Two CI runs execute in parallel | Distinct prefixes/`runId`s; Run A teardown never touches Run B |
| Wrong account/Region config | Gate aborts before creating or deleting anything |
| Job overruns budget or time limit | Runner aborts cleanly while independent sweeper finishes teardown |
| Test emits duplicate event | Produces at most one business outcome per idempotency rules |

**Note on fault injection:** never run destructive fault tests that affect production networks or spike costs. Use fake adapters/WireMock for retry logic and controlled sandbox runs for live verification.

## 16. Layered CI/CD Organization

Suggested pipeline:

~~~mermaid
flowchart LR
    A["Commit/PR"] --> B["Unit + contract tests"]
    B --> C["Local integration: Testcontainers"]
    C --> D{"Merge / Release / Schedule?"}
    D -- "Yes" --> E["Cloud sandbox IT"]
    D -- "No" --> J["Fast check feedback"]
    E --> F["Collect logs + test report"]
    F --> G["Teardown + verify"]
    G --> H{"Residual = 0?"}
    H -- "Yes" --> I["Verified test pass"]
    H -- "No" --> K["Block / alert + sweeper"]
~~~

Group pipeline variables cleanly:

| Category | Examples | Source |
|---|---|---|
| Gate | `ALI_OSS_IT_ENABLED`, `CI_ENV=sandbox` | Protected CI settings |
| Identity | Workload role / STS / OIDC integration | CI platform identity, never repo secrets |
| Location | `ALI_OSS_TEST_REGION`, `ALI_OSS_TEST_ENDPOINT` | Approved sandbox config |
| Resource | `ALI_OSS_TEST_BUCKET`, `ALI_TEST_RUN_ID` | Sandbox inventory and run ID |
| Limits | `MAX_TEST_MINUTES`, `MAX_ECS_INSTANCES` | Quota/FinOps policies |
| Tracing | `CI_BUILD_ID`, `CORRELATION_ID` | Pipeline metadata |
| Cleanup | `RESOURCE_LEDGER_URI`, `LEASE_EXPIRES_AT` | Test run control plane |

Never pass read/write/delete cloud credentials to untrusted public PR runners. Gate cloud integration jobs behind protected branches/approvals and sandbox boundaries; even test accounts must be shielded from billing abuse.

### 16.1. What Must the Test Report Show?

Illustrative report:

~~~text
Suite: AlibabaCloudJavaIntegration
Run: it-20261129-build172-8f4d
Account: sandbox-account (alias)
Region: cn-hangzhou
Tests: 18 pass / 1 fail / 1 skipped
Cloud resources created: 7
Cloud resources deletion requested: 7
Cloud resources verified gone: 6
Residual: 1 (EIP eip-example, cleanup status=NEEDS_OPERATOR)
Exit: FAILED_CLEANUP
Evidence: JUnit XML + sanitized trace + resource ledger
~~~

Never report this run green merely because tests passed. Teardown integrity directly governs operational quality and cost, so residuals must surface in CI and dashboards.

Track **`TEST_RESULT`** and **`CLEANUP_RESULT`** separately: report `PASS_CLEAN` only when both succeed, and `FAIL_CLEAN` when tests fail yet cleanup leaves zero residuals.

## 17. Observability, Cost, and Operational Ownership

### 17.1. Logs and Traces

Tag every significant cloud call with `runId`, `testCase`, `operation`, `product`, `region`, safe `resourceId`, HTTP status/error code/`RequestId`, latency, and retry count. Track lifecycle transitions (`PLANNED`, `CREATED`, `DELETE_REQUESTED`, `VERIFIED_GONE`).

Never log AccessKeys, STS tokens, presigned URLs, credential headers, sensitive test payloads, or DB connection strings with passwords. Keep high-cardinality `runId` and `resourceId` values in indexed logs/traces rather than Prometheus metric labels unless your metrics backend is explicitly sized for them.

### 17.2. Costs Do Not Drop to Zero When Tests Stop

Watch ongoing charges from:

- **ECS/RDS/ACK:** compute, disks, cluster control planes, reserved or minimum instances.
- **OSS:** stored bytes, `PUT`/`GET`/`LIST` requests, Internet egress, noncurrent versions, incomplete multipart parts.
- **VPC/networking:** EIPs, NAT Gateways, ALB/SLB, cross-zone transfer (stopping an ECS instance rarely frees EIPs or disks).
- **Events/logging:** RocketMQ/SMQ, FC invocations, EventBridge rules, SLS ingestion/retention, CloudMonitor calls.
- **Backups/snapshots:** snapshots outliving deleted source instances.

Combine budget alerts, quotas, and scheduled TTL sweepers. **Budget alerts do not automatically stop charges.** For hourly-billed instances or slow-provisioning tests, run suites on schedules rather than on every commit.

### 17.3. Residual Triage Priorities

| Severity | Examples | Action |
|---|---|---|
| P0 | Test resource has production access or credential leak | Halt tests, isolate identity/network, trigger security incident |
| P1 | Billable ECS/EIP/RDS/ALB alive past deadline | Notify owner immediately; run controlled deletion |
| P2 | Non-sensitive leftover OSS objects, DB schemas, or messages | Let TTL sweeper clean; alert on repeated delete failures |
| P3 | Logs, traces, or metadata past retention | Adjust lifecycle retention and review storage cost |

Never manually delete resources based on vague name similarity; cross-check account, `runId`, tags/prefixes, dependencies, and ownership first.

## 18. Complete Practical Lab

**Scenario:** A Java team builds an invoice-PDF upload service backed by OSS, RDS metadata, and a thumbnail worker triggered via events. They need CI integration tests that cannot affect customers.

### Task A — Build a Safe Environment

1. Provision a sandbox account/Region, a private OSS bucket, and least-privilege credentials scoped strictly to `integration-tests/*`.
2. Define synthetic test data, RAM policies, private networking, deadlines, quotas, and cleanup owners.
3. Standardize `runId`, fake tenant names, and prefixes for OSS keys, DB schemas, and message keys.
4. Set up a per-run resource ledger and an independent TTL sweeper.

### Task B — Write Java Integration Tests

1. Write a JUnit 5 test using the OSS SDK to upload a small text file, download it, verify exact bytes, and clean up in `@AfterEach`.
2. Write a Spring Boot + Testcontainers test launching PostgreSQL and verifying a repository transaction.
3. Add a cloud integration test in staging verifying real RDS connectivity, RAM role resolution, and internal endpoints.
4. Publish the same `eventId` twice and assert the worker handles duplicates idempotently.
5. Add negative tests: credentials lacking read rights, bad bucket name, missing key, and keys outside the allowed prefix.

### Task C — Intentionally Break Cleanup Paths

1. Force a test assertion failure after upload succeeds and confirm `@AfterEach` still deletes the object.
2. Simulate a resource-creation timeout via a fake adapter and prove the pre-recorded intent/ledger still drives cleanup.
3. Inject a simulated `403` during cleanup and confirm CI reports `FAILED_CLEANUP` instead of swallowing the exception.
4. Kill a test runner mid-flight in a controlled test and confirm the independent TTL sweeper reclaims expired run resources.
5. Inspect metrics/billing and confirm zero leftover objects, DB schemas, queues/groups, or compute resources outlive their TTL.

**Pass criterion:** JUnit reports and traces attached, zero production credentials or permissions used, zero leaked secrets, zero cross-run collisions, ledger matches cloud state, and every billable resource is verified gone or flagged clearly. Passing tests with failing cleanup is **FAIL**.

## 19. Common Mistakes

1. **Swapping only an endpoint env var and calling it a sandbox.** Credentials, RAM, VPCs, and data may still hit production.
2. **Creating new resources per test with no TTL or cleanup.** Orphans pile up every build and spike bills.
3. **Deleting by wildcard `test-*`.** Clobbers shared baselines or sibling developers' environments.
4. **Running teardown only when tests pass.** Assertion failures still leave created cloud resources behind.
5. **Ignoring dropped create responses.** Cloud creation may succeed despite a client timeout—register intent beforehand.
6. **Assuming `@AfterEach` always executes.** Killed runners require an independent sweeper.
7. **Relying on DB `@Transactional` rollback for all cleanup.** OSS, queues, workers, emails, and background threads sit outside the test transaction.
8. **Treating MinIO/S3 emulators as proof of OSS RAM/V4 compatibility.** Emulators never verify Alibaba Cloud OSS policies or signing.
9. **Assuming releasing ECS deletes everything.** EIPs, data disks, snapshots, LBs, logs, and NATs can survive.
10. **Deleting parents before children.** APIs reject calls or leave dangling child resources.
11. **Swallowing cleanup exceptions in `catch (Exception ignored)`.** Pipelines must surface uncleaned billable assets.
12. **Exposing broad write/delete credentials to untrusted PR CI.** Untrusted PRs can abuse cloud access.
13. **Using real customer records as test fixtures.** Failed tests leak PII into temp logs and sandbox buckets.
14. **Treating budget alerts as automatic kill switches.** Active quotas, deadlines, and sweepers are required.

## 20. Pre-CI Gate Checklist

- [ ] Verified sandbox account, Region, RAM role, and network isolation independently.
- [ ] Zero production endpoints, secrets, or DB credentials in test configurations.
- [ ] Every per-run resource carries `runId`/owner/TTL; shared baselines are marked protected.
- [ ] Tests log creation intent in a ledger beforehand and update resource IDs/states from responses.
- [ ] JUnit/Spring tests use synthetic fixtures only and assert payloads, permissions, error handling, and final states.
- [ ] Teardown executes even on failed tests, scopes deletions to owned IDs/prefixes, and closes clients/connections.
- [ ] Cleanup implements bounded retries/backoff, deletion polling verification, and explicit residual reporting.
- [ ] An out-of-process TTL sweeper handles killed runners and expired resources.
- [ ] Concurrency/QPS limits, instance-type quotas, and budget alerts are configured.
- [ ] Logs and traces strip AccessKeys, STS tokens, signed URLs, and sensitive data.
- [ ] CI reports `TEST_RESULT` and `CLEANUP_RESULT` distinctly, requiring both for `PASS_CLEAN`.
- [ ] Assigned owners/on-call procedures handle `NEEDS_OPERATOR` billable residuals.

## 21. Self-Check Questions

1. Why does a passing Testcontainers PostgreSQL test fail to prove connectivity to Alibaba Cloud RDS?
2. Besides `ENV=TEST`, what controls prove a cloud test cannot touch production?
3. If `putObject` times out after OSS persisted the object, how do you ensure cleanup does not miss it?
4. When does `@AfterEach` fail to run, and what backup mechanism catches orphans?
5. Why does enabling bucket versioning change what `deleteObject` actually deletes?
6. Why are a stopped ECS instance and a deleted ECS instance unequal for billing?
7. What must a resource ledger record so recovery works after a runner crashes?
8. What properties make cleanup safe to re-run repeatedly?
9. When two CI jobs share one sandbox bucket, what prevents Run A from deleting Run B's objects?
10. If 100% of assertions pass yet one billable EIP remains uncleaned, how should CI report the run?

## 22. Official References

Always verify details against your **exact SDK version, API, Region, and product specs**:

- [Alibaba Cloud OSS documentation](https://www.alibabacloud.com/help/en/oss/) — bucket/object lifecycle, deletion, versioning, multipart uploads, Java SDKs, and RAM permissions.
- [Alibaba Cloud OSS SDK for Java V1 (GitHub)](https://github.com/aliyun/aliyun-oss-java-sdk) — `putObject`, `getObject`, `deleteObject`, and client lifecycles.
- [Alibaba Cloud OSS SDK for Java V2 (GitHub)](https://github.com/aliyun/alibabacloud-oss-java-sdk-v2) — V2 API and client setup distinct from V1.
- [Alibaba Cloud RAM documentation](https://www.alibabacloud.com/help/en/ram/) — identities, roles, policies, STS, and least privilege.
- [Alibaba Cloud ECS documentation](https://www.alibabacloud.com/help/en/ecs/) — instance lifecycles, stop vs. release, and network/storage dependencies.
- [Alibaba Cloud RDS documentation](https://www.alibabacloud.com/help/en/rds/) — database connectivity, whitelists, backups, deletion, and billing.
- [Alibaba Cloud Container Service for Kubernetes documentation](https://www.alibabacloud.com/help/en/ack/) — workloads, namespaces, PVCs, cluster resources, and lifecycle management.
- [Alibaba Cloud User Center documentation](https://www.alibabacloud.com/help/en/user-center/) — billing, budgets, and cost governance tools.
- [Testcontainers for Java documentation](https://java.testcontainers.org/) — PostgreSQL/MySQL containers, JUnit Jupiter integration, and container lifecycles.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/) — `@BeforeEach`, `@AfterEach`, execution conditions, and test tags.

**Remember:** an Alibaba Cloud integration test finishes only when both **application behavior** and **temporary cloud resource lifecycle** are verified. Design sandboxes, least-privilege permissions, `runId`s, resource ledgers, ordered teardown, and TTL sweepers from day one—because cloud infrastructure keeps running and billing long after the Java process exits.
