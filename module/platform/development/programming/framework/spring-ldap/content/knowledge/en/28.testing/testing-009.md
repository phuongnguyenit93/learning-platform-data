# Testing TLS, Timeouts, Referrals, and Network Failures

A **SPRING_LDAP** application can get DNs, schemas, and filters completely right and still fail when connecting over **LDAPS/StartTLS**, waiting too long for a response, receiving referrals to another directory, or losing the network mid-write. These failures affect more than availability: if an application treats "unable to read LDAP" as "user does not exist" or treats an incomplete search result as complete, the system can make wrong synchronization and authorization decisions.

This lesson in the **Testing** chapter of the Spring LDAP module focuses on **practical test design** for `ContextSource`, `LdapTemplate`, `LdapClient`, and the ODM/repository layer. The goal is not merely to exercise `catch` blocks, but to verify critical guarantees: **credentials stay protected, timeouts are bounded, referrals do not leak data, network failures are not disguised as empty results, and write operations are not retried blindly**.

The examples use Java and JUnit 5. Some tests require a test LDAP server, test certificates, and a fault-injecting proxy. **Never run fault injection against production LDAP**, never use real accounts, and never write passwords into source code, logs, or test reports.

## 1. Learning Outcomes of These Tests

After this lesson, you will be able to:

1. Design a **test matrix** covering success and failure across every layer: DNS → TCP → TLS → LDAP bind → Search/Modify → response.
2. Write unit tests distinguishing `CommunicationException`, `PartialResultException`, `TimeLimitExceededException`, `NameNotFoundException`, and valid empty search results.
3. Test TLS with a trusted CA, untrusted CA, hostname mismatch, expired certificate, and mandatory StartTLS, **without using trust-all**.
4. Separately test **connect timeout**, **read timeout**, **search time limit**, and **overall deadline**, avoiding brittle tests tied to exact wall-clock timings.
5. Test referrals in `ignore`, `follow`, and `throw` modes, evaluating result completeness and referral target safety.
6. Simulate connection drops before and after sending Add/Modify/Delete, ensuring writes are not retried when the outcome is unknown.
7. Structure reproducible integration/CI environments with isolated secrets, diagnostic evidence, and clear PASS/FAIL criteria.

## 2. Test Layering: Which Test Proves What?

No single test type can validate the entire LDAP chain.

| Test Level | Real Components | What It Can Prove | What It Must Not Claim |
| --- | --- | --- | --- |
| **Unit test** | Service/repository + mocked `LdapTemplate` | Exception classification logic, error mapping, retry policy, empty-result handling | TLS handshake, real LDAP codes, socket latency, real schemas and ACLs |
| **Integration test with embedded LDAP** | `LdapTemplate` + `ContextSource` + test LDAP server | DNs, filters, searches, CRUD, schema, and some server-supported LDAP errors | All Active Directory behaviors, cross-domain referrals, production proxy/TLS faults |
| **TLS integration test** | LDAP server with controlled certs + JSSE truststore | Trust chain, hostname verification, encryption requirements, handshake failures | Automatically proving security for servers outside the test setup |
| **Referral integration test** | Two test naming contexts/servers + referral config | `ignore`/`follow`/`throw`, multi-source coverage, mid-operation failures | Every vendor-specific referral quirk |
| **Network fault-injection test** | Application + proxy able to block/delay/reset TCP | Connect/read timeouts, stale connections, failover, retry storms, unknown write outcome | Exact millisecond latency on every CI runner |
| **Acceptance/contract test** | Service/HTTP + test doubles/dependencies | Does not return `404`/`[]` on outage, never grants permissions from partial data, API includes correlation ID | Forest-wide completeness if only one domain was tested |

Spring LDAP provides `spring-ldap-test`, which supports embedded LDAP via **UnboundID** or ApacheDS. Current documentation notes compatibility limitations for embedded ApacheDS; projects should pick versions compatible with their Spring LDAP version. **Embedded LDAP is well suited for CRUD/queries, but for TLS, referrals, or fault injection you must verify that the test server supports the exact feature under test.**

### 2.1. Splitting the Test Suite

```text
                 JUnit 5 / build pipeline
                           │
             ┌─────────────┼─────────────┐
             ▼             ▼             ▼
          Unit          LDAP IT       Fault / TLS IT
         (mock)        (embedded)      (server + proxy)
             │             │             │
       milliseconds     real LDAP      slower, isolated
             └─────────────┼─────────────┘
                           ▼
              Report: correctness + safety
```

Tag or group integration and fault tests separately because they depend on sockets, certificates, proxies, and environment state. Nevertheless, run them regularly in pipelines touching LDAP/network configuration—not only manually right before release.

## 3. Define the "Right Contract" Before Writing Tests

First decide how a system **should** behave when LDAP fails.

| Scenario | Correct Behavior to Test |
| --- | --- |
| `lookup` on non-existent DN | May return `Optional.empty()` if permitted by the API contract |
| `search` with valid base, non-matching filter | May return `List.of()`; do not treat as a network error |
| DNS/TCP/TLS connection unreachable | Report infrastructure failure; **do not** return "user does not exist" |
| Service account bind fails | Report internal config/credential failure; do not blame end user for wrong password |
| User password verification bind fails | Authentication rejected with a neutral external message |
| LDAP search exceeds time/size limit | Surface error or bounded result per contract; do not claim completeness |
| `PartialResultException` from unhandled referral | Do not treat received results as covering the entire scope |
| Referral points to an untrusted target | Do not automatically forward credentials or sensitive queries there |
| Lost response after Add/Modify/Delete | Do not unconditionally resend the write; verify outcome/idempotency |
| Many requests hit an outage concurrently | Bounded retries; do not trigger a retry storm against LDAP |

Distinguish **correctness** from **usability**: a dashboard showing local entries might accept partial results with a warning, whereas an account-deprovisioning job triggered by "entry missing from search" must never accept incomplete data.

## 4. Isolated Test Environment and Sample Data

A minimal useful topology:

```text
Test application ──── network proxy ──── LDAP-A (dc=example,dc=test)
       │                    │                 │
       │                    ├─ latency/reset  └─ ou=people, ou=groups
       │                    └─ packet drop
       │
       └──────── referral test ───────── LDAP-B (dc=branch,dc=test)

LDAP-A/B: dummy data only, least-privilege accounts
TLS test: dedicated CA + server certificates for test env
```

**Preparation rules:**

- Use a test namespace such as `dc=example,dc=test`, synthetic entries, and least-privilege bind accounts.
- Initialize LDIF/schemas via controlled fixtures; reset each test or use dedicated containers/servers to avoid order dependence.
- Assign server/proxy ports dynamically or lock exclusively; avoid hardcoded ports that collide under parallel CI runs.
- Separate **service accounts** (search/modify) from **user accounts** (authentication checks) instead of binding as admin for every scenario.
- Generate dedicated test CAs, certificates, truststores, and credentials; pull secrets from CI secret stores or non-sensitive fixtures, and never print them to logs.
- Run tests needing different TLS truststores in **separate JVMs/processes** if configured via `javax.net.ssl.*` system properties; mutating global properties across parallel tests causes cross-test interference and false results.
- For referrals, only point to hosts within the permitted test network; never let a test server refer arbitrarily to the public Internet or real corporate LDAP.

### 4.1. Test Dependencies

Example Gradle Kotlin DSL (versions governed by your project's BOM/dependency management):

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.mockito:mockito-junit-jupiter")
    testImplementation("org.springframework.ldap:spring-ldap-test")
    // Choose an embedded LDAP runtime (e.g. UnboundID) compatible with
    // the spring-ldap-test version in use.
}

tasks.test {
    useJUnitPlatform()
}
```

This is illustrative, not a requirement to add every dependency to a single unit test. Consult the Spring LDAP Testing documentation to choose `EmbeddedLdapServer` or `TestContextSourceFactoryBean` and the **exact compatible versions**. For mTLS, AD referrals, TCP resets, and DNS tests, use dedicated test servers/proxies; **do not assume embedded LDAP supports everything**.

### 4.2. Baseline Fixture Data

Example LDIF for search tests:

```ldif
dn: dc=example,dc=test
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=test
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=an,ou=people,dc=example,dc=test
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Test
sn: Test
```

For a "no results" test, search `(uid=absent)` under the existing `ou=people`. For a "missing search base" test, search under `ou=missing`. These two cases mean different things and must be written as two separate assertions.

## 5. Configuring `ContextSource` for the Test Environment

Example configuring `LdapContextSource` from test environment parameters. `ldapUrl` may be `ldaps://ldap.test.internal:1636` or a StartTLS-enabled LDAP endpoint per your test harness.

```java
import java.util.HashMap;
import java.util.Map;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

public final class TestDirectoryClients {
    private TestDirectoryClients() {}

    public static LdapTemplate strictTemplate(
            String ldapUrl,
            String baseDn,
            String serviceDn,
            String servicePassword) throws Exception {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(ldapUrl);
        source.setBase(baseDn);
        source.setUserDn(serviceDn);
        source.setPassword(servicePassword);
        source.setReferral("ignore");

        Map<String, Object> environment = new HashMap<>();
        // For the Oracle/OpenJDK JNDI LDAP provider:
        environment.put("com.sun.jndi.ldap.connect.timeout", "800");
        environment.put("com.sun.jndi.ldap.read.timeout", "1200");
        source.setBaseEnvironmentProperties(environment);

        // When instantiated manually rather than managed by Spring IoC:
        source.afterPropertiesSet();

        LdapTemplate template = new LdapTemplate(source);
        template.setIgnorePartialResultException(false);
        template.setIgnoreNameNotFoundException(false);
        template.setIgnoreSizeLimitExceededException(false);
        return template;
    }
}
```

Notes:

1. `com.sun.jndi.ldap.connect.timeout` and `com.sun.jndi.ldap.read.timeout` are **JNDI LDAP provider-specific properties** in milliseconds; they are not overall HTTP request timeouts.
2. If your application uses another provider, a custom socket factory, StartTLS, or a pooling mechanism, verify how these properties are actually applied.
3. `setIgnorePartialResultException(false)` is the current default on `LdapTemplate`, ensuring search exceptions are surfaced rather than ignored.
4. `setIgnoreSizeLimitExceededException(false)` is an intentional change: by default, Spring LDAP allows **ignoring** `SizeLimitExceededException`. Tests should detect the difference between intentionally reading a capped list and requiring complete results.
5. Use these short timeouts for **test clients**, not copied verbatim into production; production values must reflect SLAs, network topology, and real server characteristics.
6. With base `dc=example,dc=test`, DNs passed to `LdapTemplate` are typically relative to the base, such as `uid=an,ou=people`.

## 6. Testing TLS/LDAPS and StartTLS

A minimal TLS test suite must include both **positive tests** and **negative tests**. Seeing port `636` open or a successful LDAP bind **does not prove** that hostnames and certificates are properly verified.

### 6.1. Certificate and Connection Matrix

| Test | Configuration | Expected Result |
| --- | --- | --- |
| TLS-01 | Server uses a valid certificate issued by a test CA trusted by client; hostname matches SAN | TLS handshake and LDAP bind succeed |
| TLS-02 | Same server, client does not trust that CA | Handshake fails; **never** bypass truststore |
| TLS-03 | Trusted CA, but client connects with hostname **not matching SAN** | Must not be accepted if hostname verification is properly enabled |
| TLS-04 | Expired or not-yet-valid certificate | Connection rejected per validation policy |
| TLS-05 | Missing intermediate certificate in chain (when client cannot build chain) | TLS validation fails |
| TLS-06 | Server only permits TLS version/cipher disabled by client | Handshake fails; reports config/policy failure |
| TLS-07 | Valid TLS, wrong bind credentials | **Authentication failure**, not confused with handshake failure |
| TLS-08 | Plain LDAP attempted when policy mandates TLS before bind | Never sends credentials via simple bind over an unprotected channel |
| TLS-09 | StartTLS upgrade fails | Does not continue with simple bind credentials over an unencrypted channel |
| TLS-10 | LDAP proxy/server closes socket mid-handshake | Reports connection/TLS error; never returns "entry not found" |

**Hostname verification** can depend on JDK/provider behavior and StartTLS setup; tests must verify the **actual client/configuration used by the application**, rather than assuming calling an `ldaps://` API is automatically safe. Never use an accept-all `TrustManager`, disable endpoint identification, or toggle equivalent flags just to make tests pass.

### 6.2. Testing with Two Separate Truststores

The test harness should generate:

```text
test-ca.pem
server-valid.crt + server-valid.key
server-wrong-host.crt + server-wrong-host.key
client-trust-valid.p12   (contains test CA)
client-trust-empty.p12   (does not trust test CA)
```

**These filenames describe fixtures**, not pre-existing files in the project. Never commit real private keys or expose truststores containing secrets in public logs/artifacts. When testing via `javax.net.ssl.trustStore`, pass the properties at test JVM startup or via a provider-supported custom SSL context; do not mutate global JSSE properties across parallel tests.

Example setup for an isolated test JVM:

```text
-Djavax.net.ssl.trustStore=/path/to/client-trust-valid.p12
-Djavax.net.ssl.trustStoreType=PKCS12
-Djavax.net.ssl.trustStorePassword=<test-secret-from-CI>
```

This is a **configuration example**; never write passwords in shell commands logged by CI. Supply secrets via runner secret mechanisms, a keystore credential provider, or an isolated test process.

Assertions to check: **with the valid truststore**, a small LDAP read succeeds; **with the untrusted truststore or wrong hostname**, the operation fails and the exception preserves the underlying TLS/SSL cause for diagnostics. Do not rely on the exact `SSLHandshakeException` message string, as it varies across JDKs, providers, and runtime locales.

### 6.3. Dedicated StartTLS Testing

StartTLS **begins over a plain LDAP connection and upgrades to TLS before transmitting sensitive credentials**. Tests must verify the exact sequence:

```text
Open TCP/LDAP connection
    │
    ▼
StartTLS extended operation
    │
    ├── Upgrade succeeds → authenticate, search, modify
    └── Upgrade fails    → abort / close connection, no simple bind
```

Do not treat LDAPS tests as proof that StartTLS has been tested: they have different lifecycles and configuration mechanics. If production does not use StartTLS, you may omit this group; if it does, cover handshake failure, close/reopen, context reuse, and pooling policies accordingly.

## 7. Distinguishing Four Timeout Types with Tests

### 7.1. Four Kinds of Limits

| Limit | Config/Source | Simulation | What Must Be Proven |
| --- | --- | --- | --- |
| **Connect timeout** | `com.sun.jndi.ldap.connect.timeout` | Block connections to the test IP/port so TCP connect never completes | Client stops waiting within a reasonable budget and does not treat it as a wrong password |
| **Read timeout** | `com.sun.jndi.ldap.read.timeout` | Allow TCP handshake, accept request, then delay/withhold LDAP response | Client reports a response timeout error, distinct from connect failure |
| **Search time limit** | `SearchControls.setTimeLimit` or `LdapTemplate.setDefaultTimeLimit`; server limit | Run a time-limited query | Can receive `TimeLimitExceededException`/LDAP `3`; not confused with socket timeout |
| **Overall deadline** | Service/gateway/test harness | Multiple connect/search/retry steps all stall | Entire request stops within budget, not just a single socket call |

JNDI properties are provider-specific. **Connect timeout is not equivalent to TLS handshake timeout**, and **read timeout does not replace an overall deadline**. In multi-URL/failover configurations, wait times can accumulate across endpoints.

### 7.2. Designing a Connect Timeout Test

To test a true **timeout** (rather than an immediate "connection refused"), the test proxy must accept the route without **completing the connect** at the appropriate layer, or the environment must drop TCP SYN packets without replying. If the proxy simply returns RST, the client usually gets `ConnectException` immediately; that tests connection refusal, **not connect timeout**.

Example test spec:

```text
Given: JNDI provider connect timeout = 800 ms
And:   target is simulated never to complete TCP connect
When:  create LDAP context / perform a lookup
Then:  receive connection failure within a reasonable test budget
And:   do not proceed to authentication or search
And:   do not turn exception into Optional.empty()/false
```

In CI, use a reasonably wide tolerance window (for example, "does not hang beyond a test-harness deadline"); **never write assertions like `800 ms ± 1 ms`**. OS scheduling, DNS, JVM warmup, TLS, and endpoint selection introduce variance.

### 7.3. Designing a Read Timeout Test

A proxy or mock server must **accept the TCP connection** but delay the LDAP response past the read timeout:

```text
Given: LDAP TCP connection established
And:   provider read timeout = 1200 ms
And:   backend holds the request without responding for > 1200 ms
When:  client executes an LDAP operation
Then:  operation fails within a bounded time
And:   failure is reported under the right communication/timeout category
And:   service does NOT return an empty list as if search succeeded
```

Your `assert` block should check **observable behavior** and error category/type; `SocketTimeoutException` may sit deep in the `cause` chain or the provider may use a different wrapper. Do not depend on an exact stack trace across all JDKs.

### 7.4. Search Time Limit Is Not Read Timeout

`LdapTemplate.setDefaultTimeLimit(int)` configures the default search time limit in **milliseconds** for searches without an explicit limit. In the JNDI API, `SearchControls.setTimeLimit(int)` also accepts milliseconds:

```java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setTimeLimit(1500); // search time limit, ms
controls.setCountLimit(100);
```

Tests must distinguish whether **the server returned `timeLimitExceeded (3)`** or the socket waited too long and **the client hit read timeout**. If the server returns the time-limit code just before the socket times out, the test can throw a different exception type than when the server hangs; you cannot use one assertion to conclude both mechanisms work.

A tiny query on embedded LDAP may finish too fast to trigger `timeLimitExceeded`. When testing the exception-handling path, unit tests can **simulate `TimeLimitExceededException`**, while integration tests should use a server or fault harness that can control limit responses. Never create huge datasets or abusive queries on production LDAP just to force a timeout.

## 8. Unit Testing: Service Must Classify Failures Clearly

Suppose an application has a service looking up an entry by DN. Define the contract:

- Non-existent DN → `Optional.empty()`.
- Network/LDAP unavailable → domain exception `DirectoryUnavailableException`.
- Unresolved referral → domain exception `IncompleteDirectoryResultException`.
- Search time limit exceeded → domain exception `DirectoryTimeoutException`.

Example:

```java
import java.util.Optional;
import javax.naming.Name;
import javax.naming.directory.Attribute;

import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.PartialResultException;
import org.springframework.ldap.ServiceUnavailableException;
import org.springframework.ldap.TimeLimitExceededException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class SafeDirectoryReader {
    private final LdapTemplate ldapTemplate;

    public SafeDirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Optional<String> findCnByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        try {
            String cn = ldapTemplate.lookup(
                    dn,
                    (AttributesMapper<String>) attrs -> {
                        Attribute attribute = attrs.get("cn");
                        if (attribute == null || attribute.size() == 0) {
                            throw new IllegalStateException(
                                    "Entry exists but is missing cn");
                        }
                        return attribute.get().toString();
                    });
            return Optional.ofNullable(cn);
        } catch (NameNotFoundException ex) {
            return Optional.empty();
        } catch (PartialResultException ex) {
            throw new IncompleteDirectoryResultException(ex);
        } catch (TimeLimitExceededException ex) {
            throw new DirectoryTimeoutException(ex);
        } catch (CommunicationException | ServiceUnavailableException ex) {
            throw new DirectoryUnavailableException(ex);
        }
    }

    public static final class DirectoryUnavailableException
            extends RuntimeException {
        public DirectoryUnavailableException(Throwable cause) {
            super("LDAP unavailable", cause);
        }
    }

    public static final class DirectoryTimeoutException
            extends RuntimeException {
        public DirectoryTimeoutException(Throwable cause) {
            super("LDAP search exceeded time limit", cause);
        }
    }

    public static final class IncompleteDirectoryResultException
            extends RuntimeException {
        public IncompleteDirectoryResultException(Throwable cause) {
            super("Unable to verify complete LDAP results", cause);
        }
    }
}
```

In practice, `PartialResultException` typically arises during **searches with referrals**, whereas `lookup` does not usually stream a multi-entry enumeration in the same way. This sample service centralizes the exception policy in one place for testability, **without claiming `lookup` always throws every one of these exceptions**. To test referrals meaningfully, also use **search** as shown in the next section.

### 8.1. JUnit 5 + Mockito: Network Failure Is Not "Not Found"

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

class SafeDirectoryReaderTest {
    @Test
    @SuppressWarnings("unchecked")
    void communicationFailureMustNotBecomeEmptyResult() {
        LdapTemplate template = mock(LdapTemplate.class);

        when(template.lookup(
                any(Name.class), any(AttributesMapper.class)))
                .thenThrow(new CommunicationException(
                        new javax.naming.CommunicationException(
                                "Simulated connection drop")));

        SafeDirectoryReader reader = new SafeDirectoryReader(template);

        assertThrows(
                SafeDirectoryReader.DirectoryUnavailableException.class,
                () -> reader.findCnByUid("an"));
    }
}
```

This unit test proves the **handling branch**: it does not equate a communication exception with `Optional.empty()`. It does **not measure** real read timeouts or verify server certificates; those goals require integration/fault tests.

### 8.2. Tabular Exception Classification Testing

The unit test suite should systematically simulate each Spring LDAP exception translated from JNDI:

| Mock Throws | Expected Service Outcome |
| --- | --- |
| `org.springframework.ldap.NameNotFoundException` | `Optional.empty()` for single-DN `lookup` |
| `org.springframework.ldap.CommunicationException` | `DirectoryUnavailableException` |
| `org.springframework.ldap.ServiceUnavailableException` | `DirectoryUnavailableException` |
| `org.springframework.ldap.TimeLimitExceededException` | `DirectoryTimeoutException` |
| `org.springframework.ldap.PartialResultException` | `IncompleteDirectoryResultException` |
| `org.springframework.ldap.NoPermissionException` | Not translated to "entry not found"; handle authorization separately |
| `org.springframework.ldap.AuthenticationException` | Not translated to wrong end-user password when using a service account |

**Catch the right package:** catch `org.springframework.ldap.*` around `LdapTemplate`; JNDI throws checked `javax.naming.*` exceptions that Spring LDAP normally translates. Never write `catch (Exception)` to return empty results for every failure.

## 9. Testing Referrals and Incomplete Results

An LDAP referral occurs when a server indicates that requested data resides in another naming context. A search may receive some entries from server A plus a `SearchResultReference` pointing to server B. If the client cannot follow the reference, JNDI/Spring LDAP may report `PartialResultException`.

### 9.1. Referral Matrix

| Case | `ContextSource` Referral Mode | Configuration | Outcome to Verify |
| --- | --- | --- | --- |
| REF-01 | `ignore` | Local search with no referral | Returns expected list within queried scope |
| REF-02 | `ignore` | Continuation reference to B exists; B is not followed | May throw `PartialResultException`; do not claim directory-wide coverage |
| REF-03 | `follow` | B is valid, reachable, and permitted | Client follows referral; verify entries from expected source and security |
| REF-04 | `follow` | B is unreachable | Produces timeout/error; do not treat A's data as the full result |
| REF-05 | `follow` | Referral points to a host outside the allowlist | Never sends credentials or sensitive data to untrusted hosts |
| REF-06 | `throw` | Server returns a referral | JNDI may throw `ReferralException` for manual handling; test at the right layer |
| REF-07 | `ignore` + Spring `ignorePartialResultException=true` | Referral is suppressed | Search may return local data; caller must know results **may be incomplete** |
| REF-08 | B returns size/time limit | Aggregated A+B results | Never report `complete=true` if source B was not fully processed |

**Note:** `ignore` mode can cause JNDI to send the **ManageDsaIT control** in LDAPv3; how the server handles that control/referral determines whether `PartialResultException` is raised. **Do not assert "ignore must always throw an exception"** across every server. Document the topology and expected behavior of the provider under test.

### 9.2. Dedicated Unit Test for Search

Use the query builder rather than concatenating filters from raw input:

```java
import java.util.List;
import org.springframework.ldap.PartialResultException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class StrictPeopleSearch {
    private final LdapTemplate ldapTemplate;

    public StrictPeopleSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> searchByUid(String uid) {
        try {
            return ldapTemplate.search(
                    query().base("ou=people").where("uid").is(uid),
                    (AttributesMapper<String>) attrs ->
                            String.valueOf(attrs.get("uid").get()));
        } catch (PartialResultException ex) {
            throw new IllegalStateException(
                    "Unable to verify that LDAP search returned complete results", ex);
        }
    }
}
```

Mock test:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.PartialResultException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

class StrictPeopleSearchTest {
    @Test
    @SuppressWarnings("unchecked")
    void partialResultMustNotBeTreatedAsComplete() {
        LdapTemplate template = mock(LdapTemplate.class);

        when(template.search(
                any(LdapQuery.class), any(AttributesMapper.class)))
                .thenThrow(new PartialResultException(
                        new javax.naming.PartialResultException(
                                "Simulated continuation reference failure")));

        StrictPeopleSearch service = new StrictPeopleSearch(template);

        assertThrows(IllegalStateException.class,
                () -> service.searchByUid("an"));
    }
}
```

**Test limitation:** when `LdapTemplate.setIgnorePartialResultException(true)` is enabled, the exception is swallowed **inside the template**, leaving the service **without any automatic flag indicating results were skipped**. For APIs requiring complete results, configure strict policies and control source scope up front; service mocks do not prove all domains were searched.

### 9.3. Testing True "Incomplete Data" Scenarios

In an A/B environment, create:

```text
LDAP-A: uid=an,ou=people,dc=example,dc=test
LDAP-B: uid=binh,ou=people,dc=branch,dc=test
```

Execute a business query requiring **both domains** and check:

- Both A and B succeed → returns both An and Binh, with `complete=true` only after completeness criteria are verified.
- A succeeds while B times out or has an unresolved referral → **do not** publish "all employees" containing only An.
- If the API explicitly specifies "domain A only," returning An is accurate **within scope A**, making no claim about B.
- Referral to server B without valid TLS → refuse the connection; never send passwords to B over an untrusted channel.
- Multiple sources return the same entity via different paths → define deduplication rules to avoid double-counting or identity collisions.

Completeness must be defined by **business scope**, not merely by whether `LdapTemplate.search(...)` returned a non-empty `List`.

## 10. Fault Injection for Network Failures

Inject controlled faults using a test network proxy or a mock/programmable server. Tools such as Toxiproxy, a custom TCP proxy, or a system test harness can introduce latency, drop connections, and block responses. **Do not rely on specific tool names**: what matters is injecting the fault at the exact protocol phase.

### 10.1. Network Fault Matrix

| Case | Fault Injected | What to Verify |
| --- | --- | --- |
| NET-01 | Unresolvable hostname | Root cause reflects DNS/name resolution; no infinite retries |
| NET-02 | TCP port refused (RST/refused) | Fast connection error; do not label as connect timeout if it did not wait |
| NET-03 | Unanswered SYN / connect stalls | Connect timeout is bounded |
| NET-04 | TCP connected, no LDAP response sent | Read timeout is bounded; never returns empty results |
| NET-05 | TCP reset mid-search | Availability failure; never treats partially read list as complete |
| NET-06 | TLS handshake hangs or closes mid-way | Never sends simple-bind credentials after failed handshake |
| NET-07 | Idle pooled connection closed by server/load balancer | Does not endlessly reuse broken connections; evicts or recreates them |
| NET-08 | Server A down, Server B up | Failover follows policy; B's TLS/ACL/replication verified |
| NET-09 | Concurrent requests all timing out | No retry storm; respects concurrency limits and deadlines |
| NET-10 | Add/Modify/Delete response lost **after server processed it** | Write outcome is unknown; does not auto-retry write |

If a mock test simply throws an exception before calling LDAP, it cannot prove how the client behaves when a socket drops mid-flight. Therefore, you need **at least one real integration/fault test** for "request sent, response lost," using a test server or proxy with precise timing control.

### 10.2. Testing Retries: Measure Attempts, Not Only Final Outcomes

A sound retry strategy must:

- Distinguish **potentially transient errors** from persistent configuration errors (wrong DNS, wrong truststore, wrong bind credentials, missing ACLs).
- Cap retry attempts and enforce an **overall deadline**, instead of blindly waiting a full `read.timeout` on every attempt.
- Use backoff and jitter, plus concurrency limits or circuit breakers to avoid overloading a struggling LDAP server.
- Separate **reads** from **side-effecting writes**; never blindly enable retries for `bind`/`modifyAttributes`/`unbind`.

In unit tests, use mocks/spies to count how many times `lookup`/`search` is invoked. In fault tests, record requests **actually arriving at the server**; the number of client attempts does not necessarily match the number of requests received by the server during connection failures.

### 10.3. Lost Response After Write: Unknown Outcome

```text
Client                     Network proxy                     LDAP
  │                             │                             │
  ├───────────── Add ───────────>│───────────── Add ───────────>│
  │                             │                             ├─ Entry created
  │                             X<──── response success ──────┤
  │
  ├─ timeout / CommunicationException
  │
  └─ DO NOT automatically re-send Add
      └─ Reconcile entry / idempotency / whether source received request
```

PASS criteria for the write-outcome-unknown test:

1. The test server **actually created the entry** during the injected fault.
2. The client still receives a timeout or communication error because the response was blocked.
3. Application logic **does not automatically re-issue Add** just because it caught `CommunicationException`.
4. When appropriate, the service reports an unknown/reconciliation-needed state or safely reads back state.
5. If intentional retries exist, they must rely on an idempotent contract and data verification, never treating `NameAlreadyBoundException` alone as proof that the earlier request succeeded.

With LDAP replication, immediately reading from another replica may not yet reflect the newly created entry. Failover tests must account for that consistency window.

## 11. Unit Test Preventing Uncontrolled Write Retries

Example of a service with a single-attempt entry-creation contract. When the response is lost, it **does not re-send** within the same call:

```java
import javax.naming.Name;
import javax.naming.directory.Attributes;

import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.core.LdapTemplate;

public final class OneShotEntryWriter {
    private final LdapTemplate ldapTemplate;

    public OneShotEntryWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void add(Name relativeDn, Attributes attributes) {
        try {
            ldapTemplate.bind(relativeDn, null, attributes);
        } catch (CommunicationException ex) {
            // Do not assume the server failed to create the entry.
            throw new WriteOutcomeUnknownException(ex);
        }
    }

    public static final class WriteOutcomeUnknownException
            extends RuntimeException {
        public WriteOutcomeUnknownException(Throwable cause) {
            super("LDAP write outcome is unknown", cause);
        }
    }
}
```

Unit test with Mockito:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttributes;
import javax.naming.ldap.LdapName;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.core.LdapTemplate;

class OneShotEntryWriterTest {
    @Test
    void lostResponseMustNotTriggerAnAutomaticSecondAdd() throws Exception {
        LdapTemplate template = mock(LdapTemplate.class);
        doThrow(new CommunicationException(
                new javax.naming.CommunicationException(
                        "Response lost after Add")))
                .when(template)
                .bind(any(Name.class), isNull(), any(Attributes.class));

        OneShotEntryWriter writer = new OneShotEntryWriter(template);
        Name dn = new LdapName("uid=an,ou=people");
        Attributes attrs = new BasicAttributes(true);

        assertThrows(
                OneShotEntryWriter.WriteOutcomeUnknownException.class,
                () -> writer.add(dn, attrs));

        verify(template, times(1)).bind(dn, null, attrs);
    }
}
```

The unit test proves that the service does not invoke the create command a second time **within a single execution**. It does not guarantee that automatic retries in an outer HTTP client, message broker, or proxy are disabled; test the outer system layers and observe the actual number of Add requests reaching the LDAP server.

## 12. Testing Pooling, Failover, and Identity Switching

With pooling, network failures may only surface **after an idle period**:

```text
Context borrowed from pool
    ├── Connection alive  → Search succeeds
    └── Connection stale  → reset / timeout
                                  │
                                  ▼
                     Pool discards / recreates context as configured
```

Critical test cases:

1. Test server closes an idle connection while the pool still holds a reference → client detects the stale connection instead of failing forever on the same broken socket.
2. Pool reaches max connections → requests honor the wait deadline rather than hanging indefinitely.
3. Pool closed/recreated during application shutdown/restart → no leaked threads, sockets, or contexts.
4. Bind as user A and user B in two separate requests → never reuse A's state for B; never mix permissions across identities.
5. Failover from A to B → verify B has valid TLS, matching ACLs, and sufficiently consistent data for queries.

Never blindly enable pooling on every context created during user authentication, especially with StartTLS; verify provider support and guidelines. If the application uses `PoolingContextSource` or JNDI pooling, stale-connection validation options may vary by version; tests must match the configuration in use.

## 13. Security Hygiene in Test Outputs

LDAP tests frequently handle credentials, DNs, group memberships, and sensitive attributes. A passing pipeline that **leaks passwords into build logs** is still a security failure.

### 13.1. Never Use Shortcuts That Falsely Turn TLS Tests Green

- No `TrustManager` that trusts every certificate.
- Never disable hostname verification or accept expired certificates.
- Never downgrade from `ldaps://` to `ldap://` when tests fail, unless testing a properly secured StartTLS upgrade flow.
- Never catch and ignore `SSLHandshakeException` to fall back to plaintext simple bind.
- Never forward credentials to referral hosts outside the allowlist.
- Never print truststore passwords, private keys, or bind secrets in assertion messages or logs.

### 13.2. Keep Logs Useful Without Leaking Data

Example sanitized log record:

```json
{
  "event": "ldap_operation_failed",
  "case": "NET-04",
  "operation": "search",
  "directoryAlias": "test-ldap-a",
  "exception": "org.springframework.ldap.CommunicationException",
  "rootCauseType": "java.net.SocketTimeoutException",
  "timeoutCategory": "read",
  "attempt": 1,
  "requestId": "test-2f91"
}
```

The names and IDs above are **illustrative data**, not real measurements. Log the operation type, endpoint alias, timing, attempt count, root-cause *type*, correlation ID, and completeness status. Avoid logging full DNs, passwords, tokens, filters containing PII, raw diagnostic messages, or unvalidated referral URLs.

### 13.3. Never Make Authorization Decisions from Partial Data

If membership searches drive access-control decisions:

- Never convert `PartialResultException` into `List.of()` and infer "no groups" as a verified result.
- When permissions cannot be verified, apply the application's fail-safe policy (typically granting no new access from incomplete data) **and report an authorization-check failure** rather than issuing a false conclusion.
- Include a test scenario where membership exists only in domain B while B is unreachable, ensuring the service **never grants unauthorized access** and never claims complete lookup coverage.

## 14. Stability in CI and PASS/FAIL Criteria

Fault tests carry higher flakiness risk than unit tests. To keep results trustworthy:

| CI Risk | Mitigation |
| --- | --- |
| Port collisions under parallel runs | Use dynamic ports; isolate test networks/containers |
| JVM DNS caching | Use clear topologies/hostnames and isolated environments; never rely on cache expiration timing |
| Scheduler-dependent timing | Assert behavior within generous deadline bounds, not exact milliseconds |
| Proxy not yet ready | Health-check test server/proxy before injecting faults |
| Test server retains data from earlier suite | Dedicated fixtures/reset/isolated containers per suite |
| Global truststore shared across parallel tests | Separate JVMs/processes or per-client SSL contexts |
| Fault injected at the wrong phase | Record whether the server received the request; distinguish refused / connect timeout / read timeout |
| Referrals silently ignored | Audit `ignorePartialResultException` config and real coverage |
| Retries from outer layers missed | Observe application, HTTP client, message broker, and actual LDAP requests |
| Only happy-path tests run | Always include negative tests for TLS, ACLs, timeouts, referrals, and network faults |

A test **PASSES** not merely because "it did not hang" or "an exception was thrown"; it must prove the outcome satisfies the contract:

- No credential leaks.
- Network errors are never treated as "entry does not exist."
- Partial data is never treated as complete when business rules require completeness.
- Writes are never re-sent when it is unknown whether the server applied them.
- Retries stay within budget and never generate unbounded load.
- No leftover side effects pollute subsequent tests.

## 15. Step-by-Step Hands-On Exercises

### Exercise 1 — Negative TLS Test

Set up a test LDAP server with a certificate signed by a test CA. Run the exact same `lookup` command in two JVMs using truststores that **trust** and **do not trust** that CA.

**Goal:** The trusted case succeeds; the untrusted-CA case fails before any LDAP operation runs; neither test disables certificate validation.

### Exercise 2 — Distinguish Refused from Read Timeout

Inject two faults:

1. A closed port returning a fast TCP RST.
2. A proxy accepting TCP and withholding the LDAP response longer than the read timeout.

**Goal:** Both are handled as infrastructure errors, yet **failure category and timing** are recorded differently; do not report "connect timeout" for both.

### Exercise 3 — Referrals and Completeness

Prepare two sources A and B, each holding one user. Define an API requiring results from **both**. Make B unavailable.

**Goal:** The API must not return a list containing only A as if it represented the whole directory. If a local-only fallback mode exists, the API must explicitly communicate scope and potential incompleteness.

### Exercise 4 — Timeout After Add

Have the proxy forward an Add request to the LDAP server, let the server process it, and intentionally block the response. Inspect the real entry afterward.

**Goal:** The client sees an unknown-outcome error; the system does not unconditionally re-send Add; reconciliation or idempotency handles the case where the first attempt succeeded.

### Exercise 5 — Retry Storm

Simulate multiple concurrent read requests while the server responds slowly. Count actual requests reaching LDAP and measure total API latency.

**Goal:** Each request has bounded retries and a deadline; total request volume does not exceed configured limits; circuit breakers/concurrency limits engage if configured.

## 16. Self-Assessment Questions

**Question 1.** Does a unit test mocking `CommunicationException` prove that JNDI's `read.timeout` configuration works?

**Answer:** No. It only tests the exception-handling policy. Real network fault-injection or integration tests are needed to evaluate actual socket timeouts.

**Question 2.** Why is a "TCP refused" test insufficient to verify connect timeout?

**Answer:** Connection refusal can fail immediately. Connect timeout requires a scenario where opening the connection does not complete within the configured deadline.

**Question 3.** Does a passing LDAPS test prove StartTLS is secure?

**Answer:** No. They are two different TLS initialization paths; StartTLS must be tested to verify the upgrade happens before binding and aborts if the upgrade fails.

**Question 4.** Does `LdapTemplate.setIgnorePartialResultException(true)` make cross-domain searches complete?

**Answer:** No. It suppresses exceptions on relevant search paths; callers can lose the signal that referrals went unresolved.

**Question 5.** In a network failure test after Add, the server created the entry while the client timed out. Should the client automatically retry Add?

**Answer:** No. State or idempotency must be verified, or an unknown outcome reported; retrying Add can trigger `NameAlreadyBoundException` or unexpected side effects.

**Question 6.** When a referral points to an untrusted host, what must the test prove?

**Answer:** The client does not automatically send credentials or sensitive data to that host; clear target validation, TLS, and referral limits are enforced.

**Question 7.** Why is embedded LDAP insufficient to test every Active Directory failure?

**Answer:** Schemas, forest referrals, Global Catalog behavior, certificate policies, and vendor-specific network error behaviors may differ; test environments must match the feature being verified.

**Question 8.** When testing timeouts, should you assert `elapsed == 1200ms` exactly?

**Answer:** No. Measure latency against a budget with generous bounds combined with proof of which stage faulted; avoid flaky tests caused by the JVM, OS scheduler, or multiple endpoints.

## 17. References

- [Spring LDAP — Testing](https://docs.spring.io/spring-ldap/reference/testing.html): `spring-ldap-test`, embedded LDAP based on UnboundID/ApacheDS, and fixture configuration.
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource`, referrals, and `LdapTemplate` options.
- [Spring LDAP API — `LdapTemplate`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `setIgnorePartialResultException`, `setIgnoreSizeLimitExceededException`, search time limits, and LDAP operations.
- [Spring LDAP API — `LdapContextSource`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/LdapContextSource.html): context configuration and lifecycle.
- [Java SE — JNDI `java.naming` module](https://docs.oracle.com/en/java/javase/26/docs/api/java.naming/module-summary.html): `com.sun.jndi.ldap.connect.timeout` and `read.timeout` for the JDK LDAP provider.
- [Oracle JNDI — Setting Timeout for LDAP Operations](https://docs.oracle.com/javase/tutorial/jndi/newstuff/readtimeout.html): `read.timeout` behavior.
- [Oracle JNDI — Referrals in the JNDI](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/jndi.html): `ignore`/`follow`/`throw` and ManageDsaIT.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): Search, referrals, time/size limits, and result codes.
- [RFC 4513 — LDAP Authentication and Security](https://www.rfc-editor.org/rfc/rfc4513): LDAP authentication and protecting credentials.
- [RFC 2696 — LDAP Simple Paged Results](https://www.rfc-editor.org/rfc/rfc2696): paging cookies when retrieving multi-page result sets.

**Takeaway:** A trustworthy Spring LDAP test suite must prove **correct behavior when dependencies are unhealthy**, not only when everything succeeds. Test TLS, connect/read/search timeouts, referral completeness, and network faults layer by layer; verify exception types from the right packages; never swallow errors to return empty results; keep credentials safe; and tightly control all retries—especially after write operations whose outcome is unknown.
