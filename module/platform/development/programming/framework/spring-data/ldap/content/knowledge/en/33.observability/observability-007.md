# Tracking TLS, Referral, and Server Failover Errors

A Spring Boot application reading a directory via Spring Data LDAP may work fine on a developer workstation, only to hit `SSLHandshakeException` in staging. Another day, a query searching employees under a child OU returns only partial results because the directory sends a **referral** to another server. When the primary domain controller disconnects, the application switches to a fallback endpoint, yet the old paging cookie no longer works. If logs only say "LDAP search failed," operations teams will struggle to tell whether the problem lies in certificates, referrals, permissions, replicas, or retry policies.

In the **Observability** chapter of the **SPRING_DATA_LDAP** module, this lesson covers monitoring and diagnosing three closely related LDAP connectivity failure groups: **TLS**, **referrals**, and **server switching/failover**. Spring Data LDAP maps hierarchical entries by DN, `objectClass`, and schema; `LdapTemplate`/repositories execute operations on `ContextSource`. To operate reliably, you must observe bind, search, referrals, paging, server errors, response times, and final outcomes.

**Key distinction:** a referral redirects part of a namespace to another naming context/server; failover switches to an alternative endpoint to keep serving the same directory service. Both can occur within a single query yet carry different semantics and risks.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish TLS handshake errors, bind errors, LDAP search errors, and referral errors.
2. Verify certificate chains, hostnames/SANs, certificate expiration, and JVM truststores.
3. Understand the three JNDI referral policies: `follow`, `ignore`, and `throw`.
4. Design a safe referral policy that avoids automatically sending credentials to untrusted servers.
5. Distinguish referrals from failover and understand the limitations of multiple LDAP URLs in `ContextSource`/JNDI.
6. Design bounded retries for read-only searches, handle paging cookies across connection/server changes, and avoid blind retries on write operations.
7. Emit useful metrics/logs/traces without exposing passwords, sensitive DNs, filters containing PII, or cookies.
8. Build health checks and a test matrix for TLS, referrals, replicas, and failover.

## 2. Connection Diagram and Observation Points

A request passes through several components before returning a result:

~~~mermaid
flowchart TD
    A["Spring Boot Application"] --> B["Spring Security / authorization"]
    B --> C["LdapTemplate / Repository"]
    C --> D["ContextSource / JNDI"]
    D --> E["TLS handshake + hostname verification"]
    E --> F["LDAP bind"]
    F --> G["LDAP server / replica A"]
    G --> H{"Referral?"}
    H -- "No" --> I["Search result / response control"]
    H -- "Yes" --> J["Referral target B"]
    J --> K["TLS + trust + credential policy"]
    K --> I
    G -- "Endpoint failure" --> L["Reconnect / failover policy"]
    L --> M["Replica or fallback endpoint"]
    M --> E
    I --> N["Mapper + result processing"]
    N --> O["Metrics, logs, trace, HTTP response"]
~~~

Observation points to keep separate:

| Stage | Common Symptoms | Operational Question |
| --- | --- | --- |
| DNS/TCP | Unresolved host, connection refused, timeout. | Is the endpoint reachable from the exact pod/host? |
| TLS handshake | `SSLHandshakeException`, `PKIX path building failed`, hostname mismatch. | Does the JVM trust the certificate chain and hostname? |
| LDAP bind | LDAP result code 49, invalid credentials. | Are the bind DN, secret, and account state valid? |
| Authorization/ACL | LDAP code 50 or missing entries/attributes. | Does the service account have search/read rights on the target scope? |
| Search | `timeLimitExceeded`, `sizeLimitExceeded`, `adminLimitExceeded`. | Are the filter/base/scope and server policies aligned? |
| Referral | `ReferralException`, `PartialResultException`, or incomplete results. | Which referral target was returned and is following it allowed? |
| Failover | Primary fails, another endpoint is tried. | Does the fallback replica share the same naming context/schema/ACLs? |
| Paging | Cookie rejected after connection change. | Did the paging sequence switch context/server between pages? |
| Mapping/downstream | Mapper error, database timeout. | Did LDAP return full data while failure happened after search? |

Never lump all cases into a single `LDAP_UNAVAILABLE` state. Proper categorization tells you whether to fix truststores, credentials, ACLs, referral topology, queries, or retry code.

## 3. TLS with LDAP: Verifying Server Identity Before Binding

LDAP can use TLS in two common ways:

| Connection Mode | Description | Common Endpoint |
| --- | --- | --- |
| **LDAPS** | TLS is established immediately when opening the LDAP socket. | `ldaps://ldap.example.org:636`. |
| **StartTLS** | The LDAP connection is upgraded via the LDAP StartTLS extended operation before exchanging sensitive data. | `ldap://ldap.example.org:389` followed by StartTLS. |

With LDAPS, the JVM must verify the endpoint's certificate chain and hostname. With StartTLS, the client must complete the upgrade **before sending bind credentials**; if policy mandates TLS, never proceed with a plaintext bind when StartTLS fails.

### 3.1. Certificate Chain and Truststore

Suppose an endpoint is:

~~~text
ldaps://ldap01.corp.example:636
Certificate:
  Subject CN = ldap01.corp.example
  SAN DNS = ldap01.corp.example
  Issuer = Corp Directory Issuing CA
~~~

The JVM must build a trust chain from the server certificate to a trusted CA. If an internal CA is missing from the JVM's truststore, connections can fail even if a browser on your laptop trusts it.

Verification steps:

1. Identify the exact hostname the application connects to, not just the alias operators commonly type.
2. Check certificate expiration, full chain completeness, and matching hostname in SAN.
3. Check root/intermediate CAs inside the truststore actually used by **the application's exact JVM**.
4. Check TLS protocols/ciphers supported by both JVM and server.
5. Verify certificates on every failover endpoint and every allowed referral target.
6. Test certificate renewal/rotation procedures ahead of expiration dates.

Example checking LDAPS from a terminal with OpenSSL:

~~~bash
openssl s_client \
  -connect ldap01.corp.example:636 \
  -servername ldap01.corp.example \
  -showcerts \
  -verify_return_error
~~~

To check LDAP StartTLS:

~~~bash
openssl s_client \
  -connect ldap01.corp.example:389 \
  -starttls ldap \
  -servername ldap01.corp.example \
  -showcerts \
  -verify_return_error
~~~

These commands let you inspect handshakes/certificates from the shell environment; results can still differ inside the JVM due to different truststores, DNS, proxies, containers, and Java settings.

### 3.2. Configuring the JVM Truststore

If your organization uses an internal CA, import the verified CA into a securely managed truststore. Example JVM options:

~~~text
-Djavax.net.ssl.trustStore=/run/secrets/directory-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

Any truststore password should come from your deployment platform's secret manager, never committed to repositories or printed in logs. The path above is illustrative; containers/VMs must mount the right file with least-privilege read permissions.

**Never disable hostname verification or install an accept-all `TrustManager`** just to make a connection "work." Doing so lets clients connect to spoofed servers and exposes bind credentials and directory data.

### 3.3. Common TLS Errors

| Message / Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| `PKIX path building failed` | JVM cannot build a trusted certificate chain. | Check CA/intermediate certs and the exact process's truststore. |
| `No subject alternative DNS name matching ...` | URL hostname missing from certificate SAN. | Use the matching DNS name from SAN or issue a cert for the hostname. |
| `certificate expired` / validity error | Certificate expired or system clock skewed. | Check system clock, certificate validity, and rotation workflow. |
| `handshake_failure` | Incompatible protocol/cipher/client cert/policy. | Inspect TLS version/ciphers and server settings. |
| LDAPS timeout before bind | Firewall, routing, DNS, endpoint, or stalled TLS handshake. | Probe TCP/TLS from the exact runtime; inspect timeouts and network policy. |
| OpenSSL succeeds yet Java fails | Different JVM truststore/hostname/protocol settings. | Run diagnostics from the exact container/JVM and read the cause chain. |
| Primary TLS succeeds, referral TLS fails | Referral target uses a different CA/certificate/hostname. | Verify each referral hostname and certificate chain. |

TLS failures happen before or during context creation/bind; **do not treat them as LDAP filter errors**. Conversely, LDAP code 49 is normally an authentication failure after TLS is already established; editing the truststore will not fix a wrong bind DN or password.

## 4. Spring Boot Connection Configuration and TLS Observability

Gradle Kotlin DSL dependencies:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

Example `application.yml`:

~~~yaml
spring:
  ldap:
    urls:
      - ldaps://ldap01.corp.example:636
      - ldaps://ldap02.corp.example:636
    base: dc=corp,dc=example
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
    base-environment:
      java.naming.referral: throw
      com.sun.jndi.ldap.connect.timeout: "3000"
      com.sun.jndi.ldap.read.timeout: "5000"

management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
~~~

Notes:

- `spring.ldap.urls` illustrates configuring multiple endpoints. How the JNDI provider picks URLs and behaves on failures depends on provider/version; **do not assume** it provides transparent mid-search failover.
- `java.naming.referral: throw` instructs JNDI to surface referrals so the application/provider handles them per chosen policy; verify this setting against your actual server.
- Connect/read timeouts are JVM JNDI LDAP provider properties. They do not replace search time limits, HTTP deadlines, or downstream database timeouts.
- Restrict `management.endpoints.web.exposure` via Spring Security/network policy; never expose all Actuator endpoints to the Internet.
- Configure TLS truststores at the JVM/container level per platform policy, never by disabling certificate validation in `application.yml`.

If constructing `LdapContextSource` in Java instead of auto-configuration, ensure URLs, base, bind DN, secret, and base environment properties are all applied before initialization. Never open an unencrypted context and switch to LDAPS only on a later search.

## 5. What Is a Referral and How Does It Differ from Failover?

A directory can split its namespace across multiple naming contexts/servers. When a client searches a branch that the current server does not serve directly, the server can return a **referral** pointing to where that data lives.

Example:

~~~text
dc=corp,dc=example
├── ou=employees
│   └── ldap01.corp.example
└── ou=partners
    └── ldap-partners.corp.example

Client runs subtree search from dc=corp,dc=example
ldap01 returns a referral to ou=partners on ldap-partners
~~~

**Failover**, by contrast, happens when the current endpoint cannot serve requests and the application switches to an alternative endpoint for the same logical service/data:

~~~text
Primary ldap01.corp.example  -- connection error
             |
             v
Secondary ldap02.corp.example -- serves the same directory/replica
~~~

| Aspect | Referral | Failover |
| --- | --- | --- |
| Purpose | Directs client to a different naming context/partition. | Preserves availability when current endpoint fails. |
| Typical cause | Data resides on another server/partition. | Server unreachable, stopped, connection error, or unhealthy. |
| Destination | May be a different naming context. | Usually an alternative endpoint/replica of the same logical service. |
| Credentials | Must decide whether credentials may be sent to the target and whether it is trusted. | Uses credentials for the backup endpoint under the same identity policy. |
| TLS | Must verify the referral host's certificate/hostname. | Must verify the backup endpoint's certificate/hostname. |
| Data scope | May cover a different slice of the namespace. | May show replication lag or state differences if unsynced. |
| Paging cookie | May not be shared across naming contexts/servers. | Cookies from a lost connection/server cannot be assumed valid. |

A single request can encounter a referral whose target then fails; in that case diagnose both referral policy and failover. **Do not call every hostname change a referral**, nor call a referral "switching to a backup server."

## 6. Referral Policies in JNDI

The JNDI LDAP provider uses `java.naming.referral` with common values:

| Value | General Behavior | When to Consider |
| --- | --- | --- |
| `follow` | Provider automatically follows referrals. | Only when referral targets are managed/trusted, TLS/credential policies are clear, and behavior is tested. |
| `ignore` | Provider does not follow referrals. | When the app only queries the local naming context; must understand results can omit part of the data. |
| `throw` | Provider throws a referral exception so the caller decides. | When you need target allowlisting, credential control, and explicit referral logging. |

The Section 4 example uses `throw` to prioritize visibility and explicit decisions. Exact behavior of the provider, Spring LDAP, and partial result handling must be verified for your version.

### 6.1. Why Does `follow` Carry Security Risks?

A referral URL can point to another hostname/port. If the provider follows referrals automatically, the client may connect to an unexpected host. Questions to answer before enabling `follow`:

1. Is the referral target on the organization's DNS/domain/port allowlist?
2. Are the target's certificate chain and hostname verified?
3. Could a referral downgrade from LDAPS to plaintext LDAP?
4. Does the provider resend bind identity/credentials to the target? Behavior depends on provider and config; verify docs and trace tests.
5. Does the target share the same ACLs, schema, logging, and data sensitivity policies?
6. Are referral loop/depth limits and timeouts enforced?
7. If the target requires different credentials, does the app have an approved auth flow?

**Never forward a bind password to a referral host merely because the first server returned that URL.** Treat referrals as untrusted topology inputs; follow only authenticated, authorized targets.

### 6.2. When Choosing `throw`, What Should the Application Do?

Upon catching a referral exception:

- Log the operation, source endpoint, referral count, and appropriately **sanitized/anonymized** target hostname.
- Check the referral URL scheme/host/port against an allowlist.
- Verify target TLS, naming context, and credential policy.
- Proceed only if the application has a clear, safe mechanism to open a new context.
- Cap referral hop counts and detect loops.
- If the referral cannot be followed, return an explicit error or partial state; never silently treat current results as complete.

Not every app needs custom referral client logic. If the business only needs one OU in a local naming context, choosing not to follow referrals and scoping base/searches accordingly is fine, provided the API accurately communicates scope.

### 6.3. Referrals and Partial Results

A search may stream entries before the provider encounters a referral or partial result. Spring LDAP/JNDI may surface `ReferralException` or `PartialResultException` depending on the situation/provider.

Distinguish clearly:

- **COMPLETE:** all required branches were queried successfully per policy.
- **PARTIAL:** some entries were returned, yet one or more referrals/partitions were not processed.
- **FAILED:** the query could not run or results cannot be trusted.

If configured to ignore partial exceptions, know precisely which branch was skipped. **Never use a partial list to drive user deletions** or display "all employees loaded."

## 7. Tracking Failover and Multiple Endpoints

### 7.1. Multiple URLs Do Not Guarantee Mid-Operation Failover

Spring LDAP lets you configure multiple URLs on a context source. The JNDI LDAP provider may use the URL list during context creation, but URL selection and retry details depend on implementation and configuration. A list of two endpoints **does not automatically guarantee**:

- Automatic detection of every error mid-search.
- Seamless transfer of an in-flight request to another endpoint without losing results.
- Resuming an old paging cookie on the new endpoint.
- That the secondary replica already received every primary write.
- That referrals and failover share identical credentials/ACLs.

### 7.2. Conditions for a Backup Endpoint to Substitute Safely

Before configuring failover, verify:

| Condition | Question to Answer |
| --- | --- |
| Naming context | Are the same base DN and required partitions present? |
| Schema | Are attributes, `objectClass`, matching rules, and operational attributes compatible? |
| ACLs | Does the bind account have identical required permissions on the backup? |
| TLS | Is the certificate valid for the backup endpoint's hostname? |
| Referral topology | Does the backup emit different referrals? Are targets allowlisted? |
| Replication | What is replica lag? Is there any read-after-write guarantee? |
| Search policy | Are size/time/admin limits identical? |
| Paging | Cookies belong to one connection; a new scan needs a fresh cookie. |
| Write semantics | Does secondary accept writes, or is it read-only? |

An endpoint whose "TCP port opens" is not necessarily a valid business substitute replica.

### 7.3. Application-Layer Failover Policy

An observable strategy:

1. Pick an endpoint from the configured list.
2. Perform connect/TLS/bind and an appropriate lightweight check.
3. On transient connection errors, record the attempt and switch endpoints within a retry budget.
4. For read-only searches, start **a fresh search sequence** on the new endpoint; never reuse a paging cookie from the old endpoint.
5. Reconcile results by stable ID where possible; record which endpoint/replica served the call.
6. Once the retry budget is spent, open a circuit breaker or return a dependency error rather than hammering a failing endpoint.

Do not fail over blindly on every exception. For example:

- `invalidCredentials`: trying another endpoint rarely fixes a bad secret; report a config/authentication error.
- `insufficientAccessRights`: another endpoint might mask inconsistent ACLs; investigate policy.
- `SSLHandshakeException`: switching endpoints can help if one endpoint's cert broke, yet never bypass TLS verification.
- `timeLimitExceeded`: often indicates heavy queries or server overload; immediate repeated retries can worsen the outage.
- `CommunicationException`/connection reset: may be transient infrastructure trouble, suited for bounded retries if the operation is safe.

### 7.4. Read Retries Differ from Write Retries

| Operation | When Connection Drops Mid-Flight | Action |
| --- | --- | --- |
| Search/lookup | Client does not know whether the full response arrived. | Bounded retries allowed; for paging, start a fresh sequence and deduplicate/reconcile. |
| Add/bind entry | Server may already have created the entry while response was lost. | Look up by DN/stable ID and reconcile before retrying. |
| Modify attributes | Server may have applied part/all of the change. | Re-read state and compare against desired values; conditional retry only. |
| Delete | Entry may already be deleted despite client timeout. | Look up to verify state; distinguish nonexistent from insufficient rights. |
| Rename/move | Old DN may already have moved to the new DN. | Query both expected locations and stable ID; never blindly resend rename. |

**A timeout does not prove a write failed.** If the server committed before the response vanished, retrying can create duplicates or unintended mutations. Nor do LDAP and a relational database share an atomic transaction merely because a service uses `@Transactional`.

## 8. Paging Cookies When Referrals or Failover Occur

This is a common source of data bugs during large directory scans:

~~~text
Page 1: ldap01 -> 250 entries + cookie A
Page 2: ldap01 -> connection reset
Failover: app opens context to ldap02
Page 3: sends cookie A to ldap02  (DO NOT assume valid)
~~~

An RFC 2696 cookie is opaque server-issued state for one search sequence, not a global offset. When the connection drops, a referral shifts naming contexts, or the app fails over to another backend, treat the old paging sequence as **interrupted** unless the provider/server explicitly guarantees otherwise.

Safe procedure:

1. Mark the old scan `FAILED/PARTIAL` and save processed stats; never mark it a full scan.
2. Open a fresh context to a valid endpoint, complete TLS/bind, and verify scope.
3. Start a new paging sequence with an empty cookie.
4. Use stable IDs and idempotent upserts to reprocess previously seen entries.
5. Mark the new scan complete only when the returned cookie is empty with zero referral/partial/timeout errors and all pages processed.
6. Never delete local records simply because they were absent from an interrupted scan.

**Paged searches do not guarantee a consistent snapshot.** With replica lag, restarting a scan on another endpoint can see different state. For critical sync pipelines, implement reconciliation/change tracking and authoritative-source rules.

## 9. Designing Observability: Metrics, Logs, and Traces

A dashboard with only `ldap_requests_total` is inadequate for diagnosis. Break down by operation and outcome using low-cardinality labels.

### 9.1. Recommended Metrics

| Metric | Type | Suggested Safe Labels | Purpose |
| --- | --- | --- | --- |
| `ldap.operation.duration` | Timer | `operation`, `endpoint_alias`, `outcome`. | Search/lookup/bind/modify latency. |
| `ldap.operation.failures` | Counter | `operation`, `error_category`. | Track errors by category. |
| `ldap.tls.handshake.failures` | Counter | `endpoint_alias`, `error_category`. | Detect certificate/protocol issues. |
| `ldap.referral.count` | Counter | `source_alias`, `target_alias` (allowlist). | How often referrals occur. |
| `ldap.referral.partial` | Counter | `operation`, `outcome`. | Track partial results caused by referrals. |
| `ldap.failover.attempts` | Counter | `from_alias`, `to_alias`, `outcome`. | Count endpoint switches. |
| `ldap.paging.pages` | Counter | `endpoint_alias`, `outcome`. | Pages read during scans. |
| `ldap.paging.entries` | Counter | `endpoint_alias`. | Entries processed (not exact directory total). |
| `ldap.paging.incomplete` | Counter | `reason`. | Interrupted scans, timeouts, missed referrals. |
| `ldap.connection.active` | Gauge | `endpoint_alias`. | Active contexts/connections if measurable. |
| `ldap.replica.lag` | Gauge | `replica_alias`. | Replication lag when a reliable source exists. |

Never use DNs, usernames, emails, full filters, cookies, or bind passwords as metric labels. They create huge cardinality and can leak personal data or internal structure.

### 9.2. Example Service Instrumentation with Micrometer

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Service;

@Service
public class ObservedDirectoryReader {

    private final DirectoryReader delegate;
    private final MeterRegistry registry;

    public ObservedDirectoryReader(
            DirectoryReader delegate,
            MeterRegistry registry) {
        this.delegate = delegate;
        this.registry = registry;
    }

    public DirectoryResult search(String uid) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return delegate.search(uid);
        } catch (DataAccessException ex) {
            outcome = classify(ex);
            throw ex;
        } finally {
            sample.stop(Timer.builder("ldap.operation.duration")
                    .description("Duration of an LDAP search operation")
                    .tag("operation", "search")
                    .tag("endpoint_alias", "directory-primary")
                    .tag("outcome", outcome)
                    .register(registry));
        }
    }

    private static String classify(DataAccessException ex) {
        // Classify the cause chain in real code; return low-cardinality enum values only.
        String type = ex.getMostSpecificCause().getClass().getSimpleName();
        if (type.contains("Communication")) return "communication_error";
        if (type.contains("Authentication")) return "authentication_error";
        if (type.contains("PartialResult")) return "partial_result";
        if (type.contains("Referral")) return "referral_error";
        return "directory_error";
    }
}
~~~

`DirectoryReader` and `DirectoryResult` are application-specific interfaces/DTOs to be defined by your service. The example illustrates measuring duration and tagging outcome. In production, do not classify errors solely by class name string matching in case exception translation shifts; inspect the JNDI/Spring LDAP cause chain and map to a clear enum.

To measure TLS handshakes separately, instrument at the connection/transport layer or observe JSSE logs/platform metrics. A timer around `LdapTemplate.search` measures only total operation time and cannot isolate handshakes when connections are reused.

### 9.3. Useful Structured Logs

An incident log might contain:

~~~json
{
  "event": "ldap_operation_failed",
  "operation": "search",
  "endpoint_alias": "directory-primary",
  "error_category": "tls_certificate_validation",
  "exception_type": "SSLHandshakeException",
  "elapsed_ms": 184,
  "correlation_id": "req-7f3a",
  "retryable": false
}
~~~

All fields above are synthetic. Never log:

- Passwords, bind secrets, or authentication tokens.
- Raw paging cookies or reusable application tokens.
- Full DNs, filters containing names/emails, or entry contents.
- Certificate private keys or truststore contents.
- Unsanitized referral URLs if they contain credentials or sensitive queries.

Logs should carry endpoint **aliases** rather than scattering internal hostnames everywhere; real hostnames can live in access-controlled audit logs when needed for investigation. If logging exceptions, verify messages/causes contain no credentials or sensitive directory data.

### 9.4. Traces and Correlation

With distributed tracing, a request trace can look like:

~~~text
HTTP GET /directory/search
  └── authorization.check
      └── ldap.search
          ├── ldap.connect-or-borrow
          ├── tls.handshake (if creating new connection)
          ├── ldap.bind (if fresh bind)
          ├── ldap.referral.follow (if policy allows)
          └── ldap.map-results
~~~

It is not always possible to emit separate spans for every sub-step, especially when the JNDI provider handles referrals/failover internally. When internal handshake/follow steps are opaque, document instrumentation limits clearly; never assume a successful `ldap.search` span proves no referral occurred.

## 10. Health Checks and Operational Alerts

### 10.1. Readiness vs. Liveness

| Check | Question | Appropriate Design |
| --- | --- | --- |
| **Liveness** | Is the process alive and able to continue running? | Normally independent of expensive LDAP searches; avoid restart loops during brief directory blips. |
| **Readiness** | Can the instance serve features requiring LDAP? | Can run a lightweight bind/search on a test base/entry permitted by ACLs. |
| **Endpoint health** | Which LDAP endpoints are reachable? | Short probe, explicit timeout, split TLS/bind/search errors. |
| **Referral health** | Are required referral targets operational? | Check per allowlist/required partition; do not constantly crawl all referrals. |
| **Replication health** | Is replica data fresh enough? | Use replication/provider indicators if available; do not rely solely on TCP connect. |

If LDAP is a hard dependency for every request, readiness can mark an instance unready when all valid endpoints fail. If only one feature depends on LDAP, evaluate per feature so the whole application does not go out of service.

### 10.2. Lightweight Health Checks

An appropriate probe typically:

- Connects to the target endpoint alias with full TLS verification.
- Binds with a least-privilege service account.
- Runs a tiny lookup/base-object search, avoiding wide subtree scans.
- Uses short timeouts and does not follow referrals outside the allowlist.
- Emits success/failure metrics and error categories.
- Never logs passwords, full user DNs, or entry payloads.

Never use `findAll()` or full-OU scans as a liveness probe. Heavy probes generate self-inflicted load and further destabilize slow LDAP servers.

### 10.3. Recommended Alerts

| Alert | Illustrative Condition | Action |
| --- | --- | --- |
| TLS certificate expiring soon | Certificate below operational threshold. | Schedule rotation and test all endpoints/referrals. |
| TLS handshake failures rising | Abnormal spike in short window. | Check CA, SAN, protocols, endpoints, and truststore rollout. |
| LDAP bind failures | Rise in LDAP code 49 or auth errors. | Check secret rotation / account lockouts. |
| Referral partial results | Scans/searches ending partial. | Inspect referral targets, policies, and ACLs. |
| Frequent failover | Repeated endpoint switches in short interval. | Investigate health/replication/network; prevent flapping. |
| Paging incomplete | Scans hitting timeout/lost cookie/partial. | Block data-deletion reconciliation; restart safely. |
| High replica lag | Exceeds business freshness threshold. | Route reads to fresher source or pause sensitive tasks. |
| Connection pool exhausted | High active/borrowed contexts and rising borrow wait. | Reduce concurrency, check context closing / referral loops. |

Base alert thresholds on real SLOs and operational baselines—do not copy example numbers blindly.

## 11. Symptom-Based Diagnostic Playbooks

### 11.1. `SSLHandshakeException` Only on Newly Deployed Pods

1. Identify the exact pod/JVM, container image, and mounted truststore.
2. Diff CA bundles/truststores between new pods and old pods.
3. Verify DNS resolution and the hostname inside certificate SANs.
4. Check certificate chain and system clock.
5. Run OpenSSL from the exact network namespace if possible.
6. Check JVM TLS protocol/cipher policies.
7. After updating the truststore, restart/reload according to how the app manages SSL contexts; do not assume existing contexts automatically pick up new CAs.

### 11.2. Search Returns Partial Results When Querying Root DN

1. Check whether the root base and scope traverse partitions/OUs returning referrals.
2. Configure an explicit referral policy; with `throw`, log the referral exception/target.
3. Verify the target is allowlisted with valid TLS and credential policies.
4. Check ACLs on the target and referred base DN.
5. Check whether Spring LDAP is ignoring `PartialResultException`.
6. If only a local OU is needed, narrow the base instead of scanning root.
7. Mark scans PARTIAL whenever required branches were skipped.

### 11.3. After Failover, the Next Page Fails

1. Identify which pages completed and which endpoint served them.
2. Confirm the old context/connection was lost; never send the old cookie to the new endpoint.
3. Verify the fallback replica has matching base/schema/ACLs.
4. Mark the old scan sequence FAILED/PARTIAL.
5. Start a new paging sequence with an empty cookie.
6. Deduplicate/upsert by stable ID with idempotent reconciliation.
7. Declare a full scan only after the new sequence completes without errors.

### 11.4. Switched to Replica and Saw Stale Data

This may be **replication lag**, not a failover logic bug. Identify the business's read-after-write requirements, measure replica lag via authoritative metrics, and route to an appropriate endpoint. Never assume every replica is instantaneously consistent. When a freshly written entry must be read back immediately, read from an authoritative source or use a provider-supported consistency mechanism.

## 12. Integration Testing Pattern

Create a test profile with:

- Two LDAP endpoints in a **test environment**: primary and secondary.
- Test CA/truststore with valid hostname certs; plus a separate test endpoint with an untrusted cert to test failures.
- A dedicated OU, e.g., `ou=observability-test`, with synthetic entries.
- A reader account whose ACLs are scoped to the test OU.
- An allowlisted test referral target; plus an unallowlisted referral target to verify non-following.

### 12.1. TLS Matrix

| Case | Expected Outcome |
| --- | --- |
| Valid cert, trusted chain, SAN matches hostname. | TLS handshake succeeds, followed by bind/search per ACL. |
| CA missing from truststore. | Handshake fails; no plaintext fallback. |
| SAN does not match URL hostname. | Hostname verification fails. |
| Expired certificate. | Connection rejected; TLS failure metric increments. |
| Rotated new certificate. | All pods/endpoints trust the new chain before the old cert expires. |
| Incompatible TLS protocol/cipher. | Handshake failure categorized; never downgrade to weak TLS outside policy. |
| Primary cert valid, secondary cert invalid. | Failover must not succeed silently; failing endpoint is recorded. |

### 12.2. Referral Matrix

| Case | Policy / Setup | Expected Outcome |
| --- | --- | --- |
| Trusted referral target, valid TLS. | `follow` in test env. | Client follows referral per provider behavior; target metric recorded. |
| Referral target outside allowlist. | `throw` and host check. | Credentials are never sent automatically to the target. |
| Referral ignored. | `ignore`. | Results may be partial; app must not report a full scan if that partition is required. |
| Referral thrown to caller. | `throw`. | `ReferralException` classified and handled in a controlled way. |
| Referral loop or overly deep chain. | Test topology with loop. | Hop count/depth bounded; scan fails cleanly. |
| Referral target uses a different CA. | Truststore missing target CA. | TLS failure recorded distinctly from generic referral errors. |
| Target requires different credentials. | Controlled referral test. | Credentials not forwarded arbitrarily; approved policy enforced. |

### 12.3. Failover and Paging Matrix

| Case | Operation | Expected Outcome |
| --- | --- | --- |
| Primary healthy. | Search a test entry. | Uses primary; endpoint metrics accurate. |
| Primary down before connect. | Trigger read-only search. | Tries secondary per retry/failover policy. |
| Primary lost mid-paged scan. | Disconnect after page 2. | Old scan marked PARTIAL; cookie not reused on secondary. |
| Secondary has replication lag. | Add entry on primary then read secondary. | Staleness detected; no false instant-consistency claim. |
| Both endpoints down. | Stop both primary and secondary. | Retry budget exhausted; circuit breaker / HTTP dependency error. |
| Invalid credentials. | Bad test bind DN/secret. | Does not retry endlessly across endpoints; categorized as authentication. |
| Differing ACLs. | Secondary lacks read permission on an attribute. | Not treated as equivalent substitute; config/authorization issue surfaced. |
| Lost write response. | Drop network after sending test Add/Modify. | Reads back to reconcile state before retrying. |
| Referral occurs on secondary. | Secondary returns referral target. | Enforces the same referral allowlist/TLS policy. |
| Mapper/downstream error. | Consumer throws mid-scan. | Scan marked FAILED; not marked complete just because LDAP connection stayed alive. |

### 12.4. Verifying Metrics and Logs

Every test should verify:

- Corresponding operation duration and outcome exist.
- TLS errors are classified separately from bind/search/ACL errors.
- Referral/failover counters and endpoint aliases are accurate.
- Partial scans increment `ldap.paging.incomplete`.
- No passwords, raw cookies, DNs/PII, or sensitive filters appear in logs/metric labels.
- Correlation IDs link HTTP requests to LDAP logs without logging full entry payloads.

## 13. Operational Checklist

Before releasing to production:

- [ ] Every LDAP endpoint uses policy-compliant TLS with certificate/hostname verification.
- [ ] Each runtime/pod truststore includes required CAs; certificate rotation schedule exists.
- [ ] Referral policy is explicitly configured rather than relying on untested defaults.
- [ ] Referral targets are allowlisted; bind secrets are never forwarded to arbitrary hosts.
- [ ] Multi-URL/failover behavior is tested under your exact JNDI provider/Spring LDAP version.
- [ ] Replicas share required naming contexts/schema/ACLs; replication lag is understood.
- [ ] Paging never carries old cookies across connection/server changes.
- [ ] Retries apply only to safe error classes; write timeouts have reconciliation steps.
- [ ] Metrics/logs/traces include endpoint alias, operation, error category, and latency.
- [ ] No credentials, cookies, or sensitive directory data are logged.
- [ ] Readiness probes stay lightweight without wide subtree scans or adding load during outages.
- [ ] Partial/referral/timeout scans are clearly distinguished from COMPLETE scans.
- [ ] Reconciliation jobs never delete data based on an incomplete scan.

## 14. Case-Study Exercise

A Spring Boot application reads employees from two domain controllers:

~~~text
Primary:   ldaps://dc01.corp.example:636
Secondary: ldaps://dc02.corp.example:636
Base:      dc=corp,dc=example
Bind DN:   cn=app-reader,ou=services,dc=corp,dc=example
~~~

The app scans the directory via RFC 2696 with page size 250. Root searches occasionally return a referral to `ldaps://partners.corp.example:636/ou=partners,dc=corp,dc=example`. One morning, the primary rotates its certificate; a newly launched pod fails with `PKIX path building failed`. Later, the primary restarts mid-page 3; the app switches to the secondary and gets an invalid-cookie error. Some employees in the partners OU are missing from the sync.

**Questions:**

1. Why might the new pod fail with PKIX while older pods keep connecting?
2. List the steps to verify the certificate chain, SAN, and JVM truststore.
3. Should referrals use `follow`, `ignore`, or `throw`? State the conditions for each choice.
4. If using `follow`, what must be verified before credentials are used on `partners.corp.example`?
5. Contrast the referral to OU partners with failover from dc01 to dc02.
6. Can dc01's page-3 cookie be sent to dc02? Why or why not?
7. When the scan breaks after page 3, what should the job status be and how do you rerun safely?
8. If the secondary has replication lag, how can the restarted scan's results differ?
9. If the app uses `ignore` and skips referrals, why must the directory sync not be marked complete?
10. If a Modify/Add times out, why should it not be retried blindly like a search?
11. Propose at least six metrics/log fields to identify endpoint, TLS, referral, and paging outcomes without exposing PII.
12. Design a lightweight health check separating app liveness, LDAP readiness, and referral target health.

**Suggested Solutions:**

- New pods may lack the CA/intermediate in their truststore, use a different image/JVM, or hit a hostname missing from SAN.
- Verify certificate chain, hostname, expiration, TLS protocols, and truststore from inside the actual pod.
- `throw` fits when explicit target/credential control is needed; `follow` only when all targets are trusted and policy is clear; `ignore` only when excluding referral branches is acceptable and marked partial.
- Referral targets require an allowlist, valid TLS/hostname, compatible ACL/schema, and approved credential policy.
- Referrals route to a different naming context; failover switches to an alternative endpoint for the same service/replica.
- Never assume cookies are portable; on connection loss, start a fresh sequence on the secondary.
- Mark the old scan PARTIAL/FAILED; start the new scan with an empty cookie and upsert/deduplicate by stable ID.
- Replica lag may omit recent entries or return stale data; measure freshness and select an authoritative source.
- Ignoring referrals can skip the partners partition, so a full scan cannot be claimed.
- Write timeouts can occur after the server already committed; read and reconcile state before retrying.
- Metrics: duration, error category, endpoint alias, TLS failure count, referral count, failover attempts, pages/entries, incomplete scans.
- Liveness checks the process; readiness runs a tiny bind/search; referral health checks required allowlisted targets.

## 15. Takeaways

**TLS, referrals, and failover are three distinct operational layers that can all affect a single LDAP request.** TLS verifies server identity and encrypts transport; referrals route to another naming context; failover switches to an alternative endpoint when the current service fails. Configure TLS/truststores/hostnames for **every endpoint and referral target**, pick an explicit referral policy, and never send bind credentials to untrusted servers.

When switching servers mid-paged search, **never assume the old cookie remains valid**. Mark the interrupted scan partial, open a new connection, and restart with an empty cookie; handle results idempotently by stable ID and declare COMPLETE only when all required pages/partitions succeed. Metrics, logs, traces, and health checks must distinguish TLS, bind, ACL, referral, replica lag, paging, and downstream errors without leaking sensitive data.

### References

- [Spring LDAP Reference — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring LDAP Reference — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html)
- [Spring LDAP API — AbstractContextSource](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AbstractContextSource.html)
- [Spring LDAP API — SingleContextSource](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/SingleContextSource.html)
- [Java SE 17 — JNDI Context and Referral](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/Context.html)
- [Java SE 17 — ReferralException](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ReferralException.html)
- [Java SE 17 — SSLHandshakeException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SSLHandshakeException.html)
- [Java SE 17 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/17/security/java-secure-socket-extension-jsse-reference-guide.html)
- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696)
- [Spring Boot Actuator Reference](https://docs.spring.io/spring-boot/reference/actuator/index.html)
- [Micrometer Documentation](https://docs.micrometer.io/micrometer/reference/)
