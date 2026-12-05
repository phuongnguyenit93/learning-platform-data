# Checking Readiness Without Creating Excessive Binds or Queries

## 1. Scenario: A Health Endpoint Can Overload LDAP

In the **SPRING_DATA_LDAP** module, Java applications connect to a directory using Spring Data LDAP (`LdapRepository`, Object-Directory Mapping) or Spring LDAP (`LdapTemplate`, `ContextSource`). Common operations include DN lookups, LDAP filter searches, reading attributes per `objectClass`/schema, adding/modifying/deleting entries, and authenticating users.

When deploying Spring Boot on Kubernetes, operators need to know **whether a pod is ready to receive new requests**. A thoughtless approach is letting every HTTP `/actuator/health/readiness` call open a new LDAP connection, bind with the service account, and run an `(objectClass=*)` search across the entire directory.

For example, suppose a system has **120 pods** and kubelet probes readiness every **10 seconds**. If every health request touches LDAP once, the extra load is roughly:

```text
120 pods / 10 seconds = 12 readiness HTTP requests/second

Each readiness request:
  create LDAP context -> TLS/Bind (depends on pooling)
                      -> LDAP Search
                      -> close/return context

=> Can add roughly 12 LDAP check cycles/second,
   not counting checks from load balancers, monitoring, or humans.
```

Note that **12 requests/second is an illustrative average**, not a strict measurement: probes can arrive in bursts, multiple endpoints may run checks, and connection reuse varies. During an LDAP incident, timing-out health requests simultaneously hold threads, trigger retries, and worsen overload.

**The real problem:** verify the application's serving readiness and detect when LDAP is unusable, yet **avoid turning the monitoring system into a significant source of LDAP traffic**.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **liveness**, **readiness**, **startup**, and **dependency health**.
2. Understand Spring Boot Actuator `LdapHealthIndicator` and why default readiness should not call every external dependency.
3. Choose between readiness **based solely on application state** and readiness **depending on periodically refreshed LDAP signals**.
4. Implement a `HealthIndicator` reading a **cached snapshot**, generating zero Bind/Search calls per HTTP request.
5. Design a minimal LDAP check: fixed DN, narrow scope, a couple of attributes, least-privilege identity, bounded timeouts.
6. Budget probes by pod count, interval, and pooling; monitor actual cost with metrics.
7. Test outages, timeouts, stale samples, high concurrency, ACL/TLS failures, and recovery.

## 2. Four Commonly Confused Signal Types

| Signal | Question to Answer | Typical Action | Should It Query LDAP Every Time? |
| --- | --- | --- | --- |
| **Liveness** | Is this process still running properly or does it need a restart? | Kubelet restarts the container after threshold failures. | **No.** LDAP is an external dependency; mass restarts rarely fix LDAP. |
| **Readiness** | Should this instance receive new traffic right now? | Kubernetes removes the pod from serving endpoints. | **Not by default.** Add an LDAP signal only if it truly determines serving capability. |
| **Startup** | Has the application finished initializing? | Gives the app extra startup time before liveness checks begin. | Usually no need to poll the directory on every startup probe. |
| **Dependency health** | Are the LDAP endpoint, bind, a stable entry, or a business query working? | Alerts, dashboards, investigation, and policy-driven readiness impact. | May require I/O, but **frequency and size must be bounded**. |

### 2.1. Liveness Should Not Depend on LDAP

Suppose the organization's LDAP server loses network connectivity for a few minutes while the web application is otherwise healthy. If `/actuator/health/liveness` runs an LDAP lookup and returns `DOWN`, Kubernetes may restart **all pods simultaneously**. Those new pods then re-initialize TLS, contexts, and connection pools, putting extra load on the LDAP backend right during an outage.

Spring Boot recommends **keeping external systems out of liveness**. Liveness should reflect JVM/application process health, not every dependency.

### 2.2. Readiness Does Not Mean "Every Backend Is UP"

There are two distinct cases:

- The application is an **authentication API that can only respond when LDAP works**: a prolonged LDAP failure leaves the instance unable to fulfill its primary purpose. Gating readiness with a **load-bounded LDAP signal** can make sense.
- The application is a **portal with caching, fallbacks, and most APIs not needing LDAP**: marking all pods `unready` when LDAP fails cuts off features that still work. Here, keep readiness tied to core serving health and report LDAP via **dedicated dependency health/metrics**.

Even when LDAP is mandatory, if **all instances share one directory** and you mark every pod unready during an LDAP outage, the Kubernetes Service may end up with zero endpoints. That does not solve a shared dependency outage; evaluate error-response policy, circuit breakers, fallbacks, and product availability targets.

## 3. Spring Boot Actuator: Defaults to Remember

Spring Boot Actuator provides health contributors, including **`LdapHealthIndicator`** to check the configured LDAP server when auto-configuration conditions match. The global `/actuator/health` endpoint can aggregate this contributor alongside others.

For Kubernetes probes, however, Spring Boot provides **dedicated health groups**:

```text
/actuator/health
    |
    +-- contributors configured for global health
    |     (may include ldap, db, diskSpace, ...)
    |
    +-- /actuator/health/liveness
    |     typically based on livenessState
    |
    +-- /actuator/health/readiness
          typically based on readinessState
```

**Per Spring Boot documentation, external dependency health checks are not automatically included in the default readiness group.** Therefore, you should not claim that every default Spring Boot readiness probe binds to LDAP. Risk arises when:

- Kubernetes mistakenly calls **`/actuator/health`** instead of the dedicated readiness endpoint.
- Configuration sets `readiness.include` to include `ldap` or a custom indicator doing direct LDAP I/O.
- A reverse proxy/monitoring tool polls global health too frequently.
- A custom readiness controller calls `LdapRepository.findByUid` or `ldapTemplate.search` on every HTTP request.

### 3.1. Recommended Configuration for Purely Internal Readiness

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
      show-details: never
  endpoints:
    web:
      exposure:
        include: health
```

Meaning:

- `management.endpoint.health.probes.enabled=true` explicitly enables probe groups, even outside Kubernetes when needed.
- `add-additional-paths=true` exposes `/livez` and `/readyz` on the **main application HTTP port**, useful when the management server runs on a separate port.
- `show-details=never` avoids exposing diagnostic details publicly; configure group-specific visibility or authorization when details are genuinely needed.
- `readiness.include: ldap` is omitted, so the readiness endpoint **does not actively hit LDAP** just to answer probes.

If `/actuator/health` still includes the LDAP indicator, a monitoring system polling global health frequently can still cause I/O. Audit **all consumers of health endpoints**, not only kubelet.

### 3.2. Explicitly Enabling/Disabling Built-in LDAP Health

```yaml
management:
  health:
    ldap:
      enabled: false
```

The configuration above **disables Actuator's built-in LDAP health contributor** when you do not want it in global health. It **does not disable business LDAP connections**, nor does it remove custom health indicators declared by the application.

If operations needs a deeper LDAP health check, you can place that contributor in **a separate health group** polled at low frequency by authorized monitoring; never use it as liveness or default readiness without budgeting traffic. Verify API and property details against **your project's Spring Boot version**.

## 4. Choosing a Readiness Strategy Based on LDAP Dependency

| Business Scenario | Recommended Readiness | LDAP Monitoring |
| --- | --- | --- |
| API has fallback/cache; core endpoints still work when LDAP disconnects. | `readinessState` or other internal signals; **do not gate on LDAP**. | Dedicated health group/metrics/alerts at low frequency. |
| Directory lookup API required for **every** served request. | Consider gating readiness with a **cached LDAP status with TTL**. | Bounded polling alongside real request error tracking. |
| Some endpoints need LDAP while others do not. | Hard to collapse into one Boolean readiness; prefer keeping instances up and handling errors per route. | Per-dependency/route metrics; consider splitting services if requirements diverge sharply. |
| Many pods share one LDAP server. | Be cautious with policies that remove **all pods** from the Service. | Central alerts, circuit breakers, rate limits, recovery checks. |
| Each pod has its own LDAP sidecar/endpoint where failures are pod-local. | Gating readiness on local signals can help. | Lightweight polling, distinguishing local vs shared errors. |

This is a **serving capability** decision, not a decision about making a directory look "green" on a dashboard.

### 4.1. Two Reference Architectures

**Pattern A — Completely lightweight readiness:**

```text
kubelet --GET /readyz--> Spring Boot readinessState -> HTTP 200/503
                                  |
                                  +-- creates no LDAP connections

monitoring --periodically--> check LDAP / business metrics
```

**Pattern B — Readiness reading a background probe snapshot:**

```text
                                  +-------------------------+
                                  | background LDAP poll    |
                                  | every 30s (example)     |
                                  | 1 base-object lookup    |
                                  +-----------+-------------+
                                              |
                                              v
                                       AtomicReference
                                     {UP/DOWN,checkedAt}
                                              ^
                                              |
kubelet --GET /readyz--> readinessState + cached ldapReadiness
                             |
                             +-- no bind/search per GET
```

In Pattern B, **the number of HTTP readiness probes no longer directly drives the number of LDAP operations**. However, every pod still runs a poller; LDAP calls still scale with replica count. When pod count is very high, consider a shared dependency monitor, combining real-request error signals, or a readiness policy that avoids per-pod LDAP polling.

## 5. True Cost of an LDAP Readiness Check

Never mechanically treat `number of HTTP requests` as the number of LDAP Binds. A single health check can trigger multiple layers of work:

```text
HealthIndicator.health()
   |
   +-- create or borrow DirContext
   |      +-- DNS / TCP connection (if new connection)
   |      +-- TLS handshake        (if new connection)
   |      +-- LDAP Bind            (depends on provider/credentials/pooling)
   |
   +-- LDAP Search / getAttributes / lookup
   |
   +-- close context or return to pool
          +-- validation query (if configured to validate on return)
```

With Spring LDAP `LdapContextSource`, acquiring a context may open a new connection. Spring LDAP also offers `PoolingContextSource` to reduce connection creation cost, yet **pooling does not eliminate the search**; conversely, `testOnBorrow`, `testOnReturn`, or `testWhileIdle` can issue additional validation requests. Hence "enable pooling and probe aggressively" is not an adequate strategy.

### 5.1. Budgeting Formula

If:

- `N` = number of running pods;
- `T` = seconds between each pod's LDAP checks;
- each check sends only `Q` active LDAP operations;

then active LDAP traffic from scheduled probes is **approximately**:

```text
LDAP operations/second ~= (N / T) * Q

Example N=120 pods, T=30 seconds, Q=1:
    120 / 30 * 1 = 4 LDAP operations/second (average)
```

This number **excludes** Binds, connection validation, DNS, retries, real business traffic, other monitoring, and post-recovery request bursts. Watch metrics on both **client and LDAP server** to tune `T`, timeouts, and pooling.

### 5.2. Why Thundering Herds Happen

When many pods deploy simultaneously, schedulers may start polling at almost the same instant. Even if the average is 4 operations/second, a single moment can receive dozens or hundreds of concurrent requests.

Mitigate the risk by:

1. Initializing poll schedules with different **jitter** across pods.
2. Using `fixedDelay` or single-flight guards so checks never overlap on the same pod.
3. Bounding concurrency and timeouts; never retry indefinitely.
4. Never letting incoming HTTP readiness requests trigger a synchronous refresh when the cache expires.
5. Budgeting for autoscaling and startup bursts, not just steady-state pod counts.

## 6. Designing a Minimal LDAP Check

A readiness check should **not**:

- Run a subtree search on `dc=example,dc=org` with `(objectClass=*)` and map every entry.
- Call `findAll()` on an `LdapRepository` or load all users.
- Use wildcard filters built from user data just to "guarantee results."
- Perform `bind`/`unbind` creating and deleting test entries.
- Change passwords, edit group members, or write operational attributes.
- Follow referrals outside an allowlist, try fallback LDAP URLs, or switch to admin credentials on errors.
- Authenticate a real user on every probe.

### 6.1. Three Check Levels

| Check | Example | What It Proves | What It Does Not Prove |
| --- | --- | --- | --- |
| TCP connect to host/port | Open socket to `ldap.example.org:636`. | Port accepts connections. | Bind, ACL, DN/search, schema, or LDAP functionality. |
| Acquire LDAP context | `ContextSource.getReadOnlyContext()`. | Can create/acquire context with current config; may connect lazily depending on provider. | Does not guarantee target entry lookup or read permissions work. |
| **Small base-object read** | Read `objectClass` on a fixed known DN. | TLS/Bind/reading the probe entry works under current permissions. | Does not guarantee every query or every server replica succeeds. |

Reading a **stable entry** is usually a sensible option if the system must verify end-to-end. For example:

```text
ContextSource base: dc=example,dc=org
Probe DN relative:  ou=people
Attribute requested: objectClass
Expected:           entry exists and is readable
```

`ou=people` is a fixed OU in the test directory. If the bind account is permitted to read it, a single `getAttributes` call for that exact DN and attribute suffices to verify the technical path. In other environments, create a **dedicated probe entry** or use a stable pre-authorized entry rather than depending on real users/people.

**Note:** if the server uses ACLs that hide the OU entry itself while still allowing searches of its children, probing `ou=people` directly can yield a false failure. Choose DN, attributes, and identity according to real policy; never widen ACLs just to turn a health check "green."

### 6.2. JNDI Does Not Guarantee One `getAttributes` Equals One LDAP Packet

On the client side, `DirContext.getAttributes(dn, names)` expresses **reading one entry and a few attributes**. An LDAP provider may execute it as a base-scoped LDAP Search or equivalent mechanism; do not guess exact wire-level packet counts without observing server metrics/tracing. The design goal is **bounded work**, not asserting a Java method always emits one packet.

## 7. Implementation Pattern: Readiness Reading Periodically Refreshed Results

This section illustrates **Spring Boot 3.x, Java 17, Actuator, and Spring LDAP**. The idea applies across other versions, though Spring Boot 4.x packages and SPIs may differ; consult documentation for your active version.

### 7.1. Dependencies

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-ldap</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

### 7.2. Enabling Scheduling

```java
package com.example.directory;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication
@EnableScheduling
public class DirectoryApplication {
    public static void main(String[] args) {
        SpringApplication.run(DirectoryApplication.class, args);
    }
}
```

Note that `@EnableScheduling` only activates the scheduler in the application; by itself it does not trigger LDAP queries on HTTP health requests.

### 7.3. Custom `HealthIndicator` with Thread-Safe Snapshot

```java
package com.example.directory.health;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import javax.naming.NamingException;
import javax.naming.directory.Attributes;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component("ldapReadiness")
public final class CachedLdapReadiness implements HealthIndicator {

    private record Sample(boolean ok, long completedAtNanos) {}

    private final LdapTemplate ldap;
    private final long maxAgeNanos;
    private final AtomicReference<Sample> latest =
        new AtomicReference<>();

    public CachedLdapReadiness(
            LdapTemplate ldap,
            @Value("${directory.readiness.max-age-ms:90000}")
            long maxAgeMillis) {
        if (maxAgeMillis <= 0) {
            throw new IllegalArgumentException("maxAge must be positive");
        }
        this.ldap = ldap;
        this.maxAgeNanos = TimeUnit.MILLISECONDS.toNanos(maxAgeMillis);
    }

    // fixedDelay: measures interval after the previous check finishes.
    // Runs on a background scheduler, NOT inside health().
    @Scheduled(
        fixedDelayString = "${directory.readiness.interval-ms:30000}",
        initialDelayString = "${directory.readiness.initial-delay-ms:0}"
    )
    public void refresh() {
        boolean ok;
        try {
            ldap.executeReadOnly(ctx -> {
                // DN relative to ContextSource.base.
                // No subtree search, no loading user lists.
                Attributes attrs = ctx.getAttributes(
                    "ou=people", new String[] {"objectClass"});
                if (attrs.get("objectClass") == null) {
                    throw new NamingException(
                        "Probe attribute is not readable");
                }
                return null;
            });
            ok = true;
        } catch (RuntimeException ex) {
            // Emit bounded metrics/logs and NEVER expose secrets or sensitive DNs.
            ok = false;
        }

        latest.set(new Sample(ok, System.nanoTime()));
    }

    @Override
    public Health health() {
        Sample sample = latest.get();
        if (sample == null) {
            return Health.down()
                .withDetail("reason", "notCheckedYet")
                .build();
        }

        long age = System.nanoTime() - sample.completedAtNanos();
        if (age < 0 || age > maxAgeNanos) {
            return Health.down()
                .withDetail("reason", "stale")
                .build();
        }

        return sample.ok()
            ? Health.up().build()
            : Health.down()
                .withDetail("reason", "lastCheckFailed")
                .build();
    }
}
```

Explanation:

1. `@Component("ldapReadiness")` names the `HealthContributor` `ldapReadiness` so it can be included in the readiness group.
2. `@Scheduled(fixedDelayString=...)` periodically executes the LDAP operation independently of HTTP requests. Using `fixedDelay` prevents overlapping runs from this scheduler itself; still inspect if an application has multiple schedulers/beans performing the same work.
3. `executeReadOnly` obtains the configured context, reads a **fixed DN** with one attribute, and closes/returns the context per Spring LDAP. It does not call `LdapRepository.findAll()`.
4. `AtomicReference` lets Actuator threads read a consistent sample without blocking on LDAP I/O.
5. `System.nanoTime()` is a monotonic clock suited for measuring **sample age**; do not use `LocalDateTime.now()` for TTL checks because system clocks can be adjusted.
6. Before the first check, or when the sample is too old, the indicator returns `DOWN`: **fail-closed** per the sample policy. This is a choice for systems that strictly depend on LDAP, not a universal rule for every app.
7. A single failed check immediately records `ok=false`. Brief flapping can be smoothed using Kubernetes `failureThreshold`; if application-level hysteresis is needed, design and test it separately.

**Do not assume a "read-only" context always binds with the configured principal:** Spring LDAP has an `anonymousReadOnly` option. If enabled in your app, the test may use an anonymous identity and fail to verify service-account bind validity. Check the exact `ContextSource`/`AuthenticationSource` in use.

### 7.4. Freshness and Failure Timing

Suppose:

```text
interval = 30 seconds
maxAge   = 90 seconds

t=0s     LDAP OK;  sample=UP
t=10s    HTTP GET /readyz -> reads cached UP
t=20s    HTTP GET /readyz -> reads cached UP
t=30s    LDAP poll fails  -> sample=DOWN
t=40s    HTTP GET /readyz -> reads cached DOWN
```

Parameters should not be chosen in isolation:

- `maxAge` must be long enough to accommodate a slow poll and scheduler contention, yet not so long that the app keeps serving stale "green" samples.
- `interval` should not be shorter than the probe's average or tail latency, or probe overhead will climb sharply.
- **Finite timeouts are mandatory** on the LDAP client; if a poll hangs indefinitely, the scheduler stops refreshing samples and TTL must mark it stale.
- If this is a shared dependency that flaps often, consider **excluding** it from the readiness group; alert and handle failures in business logic instead.

## 8. Configuring Actuator So Readiness GETs Do Not Touch LDAP

When intentionally choosing **Pattern B** (readiness with cached LDAP sample), configure:

```yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}

directory:
  readiness:
    interval-ms: 30000
    initial-delay-ms: 0
    max-age-ms: 90000

management:
  health:
    ldap:
      enabled: false   # Disable synchronous built-in check; use custom snapshot.
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
      group:
        readiness:
          include: "readinessState,ldapReadiness"
      show-details: never
  endpoints:
    web:
      exposure:
        include: health
```

With this illustrative configuration:

| Endpoint | Data Source | Performs LDAP I/O During HTTP Request? |
| --- | --- | --- |
| `/livez` or `/actuator/health/liveness` | `livenessState`. | **No**. |
| `/readyz` or `/actuator/health/readiness` | `readinessState` + `ldapReadiness` **reading sample**. | **No**, because `health()` only reads `AtomicReference`. |
| `/actuator/health` | Enabled contributors, including `ldapReadiness` and excluding built-in `ldap`. | No from the custom cached indicator; other contributors may perform their own I/O. |
| 30-second scheduler | `CachedLdapReadiness.refresh()`. | **Yes**, one small check per interval. |

If the application **does not want LDAP to gate readiness**, remove `ldapReadiness` from `readiness.include` and use default readiness; you can still emit metrics from the background poll without gating traffic. Never include both `ldap` and `ldapReadiness` in the same group, because the built-in check would make readiness requests perform synchronous LDAP I/O again.

### 8.1. Management Port Considerations

If Actuator runs on a separate port, Kubernetes probing only the management port might receive 200 even when the application port is failing. `add-additional-paths=true` exposes `/readyz` and `/livez` on the main application port; kubelet should target **the application's actual HTTP port** according to your deployment architecture.

Never expose other management endpoints (`/env`, `/beans`, `/configprops`, etc.) to the Internet just to support health probes. Restrict network exposure and apply proper authentication/authorization.

## 9. Kubernetes `readinessProbe`: HTTP Cadence vs. LDAP Cadence

Example excerpt of a Kubernetes Deployment (container web port `8080`):

```yaml
containers:
  - name: directory-api
    image: example/directory-api:demo
    ports:
      - containerPort: 8080
    livenessProbe:
      httpGet:
        path: /livez
        port: 8080
      periodSeconds: 15
      timeoutSeconds: 2
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /readyz
        port: 8080
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
    startupProbe:
      httpGet:
        path: /livez
        port: 8080
      periodSeconds: 5
      failureThreshold: 30
```

This is a **fragment example**, not a complete Deployment manifest. Tune intervals and thresholds to actual startup time, p95 latency, and SLOs.

With the cached indicator:

- `periodSeconds: 10` triggers an HTTP readiness request roughly every 10 seconds per pod.
- `directory.readiness.interval-ms: 30000` governs the **LDAP poll** cadence per pod.
- `timeoutSeconds: 2` bounds Kubernetes's HTTP probe, not the LDAP/JNDI timeout inside the scheduled worker.
- `failureThreshold: 3` reduces flapping on consecutive failed readiness checks; it does not limit LDAP call counts.
- `startupProbe` gives slow-starting pods time without premature liveness restarts; it does not replace cached dependency sampling.

**Never set a short HTTP readiness interval and configure `health()` to poll synchronously on stale cache.** That ties LDAP traffic back to HTTP probe rate and invites a stampede whenever the cache expires.

## 10. Timeouts: Ensuring Checks Are Bounded

A cache is safe only if background polls **cannot hang forever**. The LDAP client must manage:

- **Connect timeout**: cap on waiting to open a connection.
- **Read timeout**: cap on waiting for an LDAP response.
- **Borrow wait timeout** when using a context pool.
- **Retry rules**: never retry indefinitely on LDAP errors.
- **Resource cleanup**: close/return `DirContext` and `NamingEnumeration` when searching.

The JNDI LDAP provider typically uses environment properties:

```text
com.sun.jndi.ldap.connect.timeout = milliseconds
com.sun.jndi.ldap.read.timeout    = milliseconds
```

### 10.1. Example Configuring `LdapContextSource` with Timeouts

When manually constructing a `ContextSource` instead of using an auto-configured bean, you can configure:

```java
package com.example.directory.config;

import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapClientConfig {

    @Bean
    LdapContextSource ldapContextSource(
            @Value("${spring.ldap.urls}") String ldapUrl,
            @Value("${spring.ldap.base}") String baseDn,
            @Value("${spring.ldap.username}") String bindDn,
            @Value("${spring.ldap.password}") String secret) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(ldapUrl);
        source.setBase(baseDn);
        source.setUserDn(bindDn);
        source.setPassword(secret);
        source.setBaseEnvironmentProperties(Map.of(
            "com.sun.jndi.ldap.connect.timeout", "1500",
            "com.sun.jndi.ldap.read.timeout", "2000"
        ));
        return source; // Spring manages the @Bean lifecycle.
    }
}
```

**This is a manual configuration option to illustrate timeouts**; do not add a duplicate bean if your project already has a properly configured `ContextSource`. If the project uses multiple `LdapTemplate` beans, verify that the health-poll template and business template point to the intended source/identity; avoid ambiguity from competing beans.

**JNDI timeouts are not strictly hard caps on the whole Java method**: DNS, TLS, connection pool borrowing, referral following, and other steps may take separate time. Measure **actual wall-clock duration** and add explicit deadlines/cancellation if your SLO demands strict bounds.

### 10.2. Which Exceptions to Catch?

`LdapTemplate` normally translates JNDI's `javax.naming.NamingException` into runtime exceptions under `org.springframework.ldap`. For example:

```text
org.springframework.ldap.CommunicationException
org.springframework.ldap.NameNotFoundException
org.springframework.ldap.NoPermissionException
org.springframework.ldap.AuthenticationException
```

For readiness, all of these can fail the **specific probe**, yet their causes differ:

- `CommunicationException`: network/TLS/slow or unavailable server.
- `AuthenticationException`: issue with bind identity/secret.
- `NoPermissionException`: bind succeeded, but lacks permission to read the probe DN/attribute.
- `NameNotFoundException`: probe DN does not exist or base DN is misconfigured.

Do not label every failure "system-wide LDAP down." For troubleshooting, track **coarse error categories** in internal metrics/logs without printing bind passwords, raw LDAP diagnostic messages, or user data in HTTP health responses.

## 11. Pooling Does Not Replace Probe Rate Limiting

Spring LDAP supports **`PoolingContextSource`** to reuse connections/contexts and manage validation/eviction. While pooling cuts TCP/TLS/Bind cost for new connections, every health check can still execute an LDAP request.

### 11.1. Three Common Myths

| Myth | Reality |
| --- | --- |
| "With pooling, readiness checks cost zero LDAP work." | Pools reuse connections, yet `getAttributes`/Search still hits the server. |
| "`testOnBorrow=true` only checks local memory." | Pool validators can execute an LDAP Search to confirm the context is alive. |
| "Enabling native JNDI pooling solves everything." | Native pooling has validation/config limitations and TLS/auth caveats; evaluate per Spring LDAP docs. |

Per Spring LDAP, the default validator may perform a small Search at the base to validate a context. If you enable `testOnBorrow`, `testOnReturn`, and `testWhileIdle` aggressively together, **a single health poll can generate extra LDAP operations** beyond the primary check.

### 11.2. Special Caution with Dynamic Principals

If `ContextSource` changes credentials per HTTP user via `AuthenticationSource`, pooling can cause identity-isolation problems unless configured compatibly. Spring LDAP warns about `PoolingContextSource` with per-thread changing authentication sources. Readiness should use **a single least-privilege read-only service account**, never real user accounts.

### 11.3. Should Health Checks Keep a Dedicated Connection?

Not by default. A dedicated pool/connection offers isolation, yet increases open LDAP sessions, credential management, and complexity. Split it out only when measured and justified (e.g., the business pool occasionally exhausts and policy requires distinguishing "directory healthy" from "app pool exhausted").

If readiness uses an entirely different context from business logic, it can produce a **false green**: health binds cleanly while real queries' credentials/ACLs/pool fail. Define the probe's **exact coverage** and never label a narrow ping "application fully healthy."

## 12. Securing Readiness and LDAP Accounts

### 12.1. Use Least Privilege

If the check reads `objectClass` on `ou=people`, the bind account only needs permission to:

- Open a TLS connection and authenticate;
- Locate/read the probe entry per ACLs;
- Read `objectClass`, if required by server policy;
- No `ADD_ATTRIBUTE`/`REPLACE_ATTRIBUTE`/`REMOVE_ATTRIBUTE` or delete permissions.

Never use a schema administrator account, test changing passwords, or call `ldapTemplate.bind` creating a "test" user every 10 seconds.

### 12.2. Never Bypass TLS or Hostname Verification

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
```

Always verify the certificate chain, truststore, and hostname/SAN. Quick-fixing `PKIX path building failed` with an "accept-all" trust manager strips critical TLS protection from both health checks and business requests.

When using StartTLS, ensure TLS negotiation and verification succeed **before** simple Bind sends credentials. Never fall back to plaintext `ldap://` on untrusted networks just to make health checks cheaper.

### 12.3. Keep Health Responses Minimal

`Health.down().withDetail("reason","stale")` helps operations, yet HTTP detail exposure must be controlled. Never return:

- Full LDAP bind DNs in sensitive environments;
- LDAP passwords or JVM properties containing secrets;
- LDAP filters, user DNs, emails, or search results;
- `SSLHandshakeException` stack traces or raw server diagnostic text.

Set `management.endpoint.health.show-details=never` on probes polled by kubelet; if deeper dashboards are needed, use authenticated internal endpoints/metrics.

## 13. Observability: Measure Probe Quality, Not Just UP/DOWN

A readiness check can be too slow, too frequent, or stale while still occasionally returning `UP`. Track:

| Metric / Signal | Meaning | Notes |
| --- | --- | --- |
| LDAP poll count by `success/failure` | Load level and failure rate. | Never attach DN, UID, or usernames as labels. |
| Single poll duration | Shows p50/p95/p99 and timeouts. | Break down network/TLS/Bind/Search where instrumentable. |
| Age of most recent successful sample | Measures staleness and scheduling gaps. | Do not confuse with HTTP request timestamp. |
| Count of readiness `DOWN` responses | Traffic/rolling deployment impact. | Compare against real LDAP errors and app uptime. |
| Active LDAP Binds/Searches/connections | Detects probes creating abnormal load. | Collect from client + server/pool if available. |
| Pool borrowed/idle/wait/rejected | Separates pool exhaustion from server down. | Read exact exporter and pool version metrics. |
| Business LDAP request outcomes | Catches failures missed by narrow probes. | Group by operation type, never filters with personal data. |

### 13.1. Counting Probes with Micrometer

Minimal way to instrument the scheduler:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

// Initialize once (e.g., in the probe service constructor).
Counter success = Counter.builder("directory.ldap.probe")
    .tag("outcome", "success")
    .register(meterRegistry);

Counter failure = Counter.builder("directory.ldap.probe")
    .tag("outcome", "failure")
    .register(meterRegistry);

// After each LDAP poll execution:
if (ok) {
    success.increment();
} else {
    failure.increment();
}
```

This is an **illustrative excerpt**, not a standalone Java class: `meterRegistry` is an injected bean and `ok` is the poll result. You can also use a `Timer` for duration and a `Gauge` for sample age. In metrics, avoid labels containing raw `DN`, `uid`, filters, exception messages, or dynamic hostnames because they cause **high cardinality** and risk data exposure.

### 13.2. Throttle Logging During LDAP Outages

During a 30-minute LDAP outage, a 30-second poll throws 60 errors per pod. Do not log full stack traces on every failure. Instead:

- Log **state transitions** from healthy → unhealthy and unhealthy → recovered;
- Optionally log low-frequency periodic summaries;
- Record failure-rate and error-category metrics;
- Never print credentials, attribute values, or sensitive DNs.

## 14. Testing: Proving `GET /readyz` Does Not Query LDAP

A unit test asserting only `health().getStatus()==UP` is **insufficient** for this lesson's requirement. You must prove **LDAP call count does not grow** when kubelet sends many readiness requests.

### 14.1. Unit Test with Mockito

Example using JUnit 5 and Mockito for `CachedLdapReadiness` from Section 7. Suppose `LdapTemplate.executeReadOnly` does not throw:

```java
package com.example.directory.health;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.springframework.boot.actuate.health.Status;
import org.springframework.ldap.core.LdapTemplate;

class CachedLdapReadinessTest {

    @Test
    void httpHealthReadsCachedStateInsteadOfCallingLdap() {
        LdapTemplate ldap = mock(LdapTemplate.class);
        CachedLdapReadiness indicator =
            new CachedLdapReadiness(ldap, 90_000L);

        assertThat(indicator.health().getStatus())
            .isEqualTo(Status.DOWN); // First poll has not run yet.

        indicator.refresh(); // Simulate one background poll.
        assertThat(indicator.health().getStatus())
            .isEqualTo(Status.UP);

        for (int i = 0; i < 100; i++) {
            assertThat(indicator.health().getStatus())
                .isEqualTo(Status.UP);
        }

        // LDAP called exactly once despite 101 health() calls.
        verify(ldap, times(1)).executeReadOnly(any());
    }
}
```

Note that Mockito returns `null` by default for generic calls, so here `executeReadOnly` does not throw and `refresh()` marks `UP` without executing the lambda. Unit tests **verify only caching behavior and call counts**, **not** that a real LDAP server is reachable or that the read works. Those require integration tests.

### 14.2. Additional Unit Test Cases

| Case | Expected |
| --- | --- |
| `refresh()` has never run | `health()` returns `DOWN` per fail-closed policy. |
| Poll succeeds | Snapshot `UP`; HTTP reads state only. |
| Mock LDAP throws exception | Snapshot `DOWN`; `health()` does not leak stack trace to HTTP. |
| Multiple threads call `health()` concurrently | Does not increase `executeReadOnly` calls. |
| Snapshot older than `maxAge` | `DOWN` (stale) even though last check succeeded. |
| Subsequent poll recovers | Returns to `UP` once a new sample succeeds. |
| Config `max-age-ms<=0` | Fails fast on misconfiguration, preventing eternal cache. |

To test staleness without `Thread.sleep(90_000)`, refactor the class to accept a **monotonic ticker** in a test constructor—for instance, a `LongSupplier` returning nanos controlled by a fake clock. Avoid long test sleeps that slow down CI and cause flakiness.

## 15. Integration Testing with a Test LDAP Server and Kubernetes

Integration tests need a **test directory** with:

- An LDAP server over valid LDAPS or StartTLS;
- `dc=example,dc=org` and `ou=people` present;
- Service account `svc-reader` permitted to read `objectClass` on the OU;
- Truststore and timeout settings matching the target environment;
- Ability to simulate network failure/LDAP stop/TLS failure in the lab environment.

### 15.1. Test Matrix

| Test | Approach | Expected Outcome |
| --- | --- | --- |
| Normal startup | Test LDAP up, scheduler running. | Readiness may start `DOWN` before first sample, then become `UP`. |
| Repeated readiness GETs | Call `/readyz` 100–1000 times. | LDAP poll count tracks scheduler cadence, **not** GET count. |
| Probe DN exists and readable | Valid bind identity. | Poll `UP`. |
| Probe DN missing | Intentionally misconfigure in test. | Poll `DOWN`; classify `NameNotFoundException`. |
| Wrong/expired bind secret | Invalid test secret. | Poll `DOWN`; never fall back to admin. |
| ACL blocks read | Account can bind only, cannot read OU. | Poll `DOWN`; do not treat TCP "healthy" as sufficient. |
| Invalid LDAPS certificate/SAN | Test endpoint with wrong hostname. | Poll `DOWN`; TLS must fail, never disable verification. |
| LDAP server stopped | Stop server in lab. | Sample fails or goes stale; HTTP readiness follows policy within expected window. |
| LDAP recovers | Restart server. | Next poll succeeds, readiness returns `UP`. |
| Pool exhausted | Cap pool in test and generate business load. | Bounded timeout/wait observed; pool exhaustion distinguished from LDAP outage. |
| 50 pods start simultaneously | Lab load/chaos test. | No Bind burst exceeding approved budget; apply jitter if needed. |
| Scheduler blocked by another task | Simulate blocking scheduler. | After `maxAge`, status shifts to stale/down rather than staying UP indefinitely. |
| LDAP down while app has fallback | Test **Pattern A**, un-gated on LDAP. | Readiness still reflects serving health; separate dependency alert fires. |

### 15.2. Inspecting HTTP Responses

Example using `curl`:

```bash
curl -i http://localhost:8080/livez
curl -i http://localhost:8080/readyz
curl -i http://localhost:8080/actuator/health
```

With standard Spring Boot health status mapping, `UP` maps to HTTP **200**, whereas `DOWN` or `OUT_OF_SERVICE` map to HTTP **503** by default. `UNKNOWN` can map to 200 unless customized; hence the cached indicator example intentionally returns `DOWN` for missing/stale data when policy requires fail-closed behavior.

In practice exercises, inspect **actual LDAP Bind/Search counts in server logs/metrics** at the same time. Seeing HTTP 200 or 503 alone does not prove an endpoint is not generating excessive LDAP traffic.

### 15.3. Load Tests Must Include Other Health Endpoints

Kubelet may poll only `/readyz`, while monitoring still calls `/actuator/health`, load balancers hit `/health` depending on config, or dashboards scrape detailed health continuously. Inventory **all callers**:

```text
Kubernetes readinessProbe -> /readyz
Kubernetes livenessProbe  -> /livez
Prometheus               -> /actuator/prometheus (if enabled and secured)
Monitoring               -> /actuator/health
Load balancer            -> custom configured endpoint
```

Do not assume `/actuator/prometheus`, when enabled, runs LDAP queries; inspect exporters/custom metrics and how instrumentation is written. The goal is ensuring **no health or metrics endpoint accidentally performs LDAP I/O proportional to scrape traffic**.

## 16. Risks of Caching Readiness

Caching reduces load, yet comes with explicit trade-offs:

### 16.1. False Positive: Cache Stays UP Right After LDAP Fails

If LDAP fails right after a successful poll, `health()` may keep returning `UP` until the next poll or TTL expiration. This is acceptable for many systems when business paths already have timeouts/circuit breakers and detection lag aligns with SLOs; if unacceptable, change the architecture rather than **simply cranking poll frequency arbitrarily high**.

### 16.2. False Negative: Probe Query Fails While Business Queries Succeed

For example:

- Probe reads `ou=people`, yet an ACL change hides the OU entry while user searches still succeed.
- One LDAP replica fails temporarily while other endpoints stay healthy.
- A brief network glitch fails a single poll even though business requests have sensible retries.

Know **what the probe actually measures** and avoid labeling a single failed check as "entire directory unavailable."

### 16.3. Stale Sample When the Scheduler Stalls

If the scheduler stops running, an `UP` cache without a TTL produces an indefinite false green. That is why the sample code checks `completedAtNanos` and flips to `DOWN` when stale.

### 16.4. Shared Outage and Cascading Unready

If all pods share the same LDAP server, an outage can drop every pod out of the Kubernetes Service simultaneously. Compare the two strategies:

| Gate Readiness on LDAP | Do Not Gate on LDAP |
| --- | --- |
| Pod goes `unready` when LDAP fails; fits when requests have **no way to serve**. | Pod keeps receiving traffic; fits when fallbacks or non-LDAP routes exist. |
| Can leave the whole Service with zero endpoints during a shared LDAP outage. | Clients may see business errors / HTTP 503 while other routes remain reachable. |
| Requires bounded polling, TTL, and recovery policy. | Requires alerts/circuit breakers/metrics so outages aren't masked. |

There is no single right choice for every product. Base the choice on **SLOs, API structure, and serving capability when LDAP is unavailable**.

## 17. Common Design Mistakes and Fixes

| Mistake | Consequence | Better Approach |
| --- | --- | --- |
| Calling `ldapTemplate.search` inside `HealthIndicator.health()` on every HTTP GET. | Readiness probes generate LDAP load proportional to probe rate. | Use internal state or a cached background poll. |
| Putting LDAP in **liveness**. | An LDAP outage triggers mass pod restarts. | Keep liveness scoped to JVM/app process health. |
| Using `/actuator/health` as kubelet readiness without checking contributors. | May accidentally run LDAP/DB/remote-service checks. | Use `/readyz` or `/actuator/health/readiness`. |
| Using `findAll()` as a "health check." | Broad subtree search spikes directory CPU/index/network usage. | Read one fixed DN with minimal attributes. |
| Creating and deleting a user to test writes. | Creates audit noise, replication churn, and cleanup failure risks. | Keep probes read-only; isolate write diagnostics separately. |
| Using admin bind credentials for probes. | Over-privileged credential, hard to audit, huge blast radius if leaked. | Least-privilege read-only service account. |
| Letting readiness GETs trigger queries on cache expiration. | Stampedes LDAP right when the backend is slow. | Return stale status per policy; let the scheduler refresh. |
| Omitting timeouts. | Polls hang, threads/pools exhaust, samples stop updating. | Bound connect/read/borrow timeouts and enforce TTL. |
| Turning on aggressive pool validation while ignoring query cost. | LDAP Search/Bind volume does not drop as expected. | Measure server traffic and configure validation sensibly. |
| Returning `UP` forever after the last sample. | False positive during outages. | Enforce `maxAge` and fail-closed on staleness if readiness depends on LDAP. |
| Sharing a global cache across all pods without checking local connectivity. | Misses pod-specific network or credential issues. | Separate shared dependency health from instance-local health. |
| Having all pods poll immediately at deploy time. | Thundering herd. | Add jitter and cap concurrency. |
| Logging stack traces/secrets every 10 seconds. | Data exposure and log storms. | Log state transitions and low-cardinality metrics. |

## 18. Exercises and Practical Checklist

### Exercises

1. A deployment has 80 pods with readiness probed every 5 seconds. If every readiness request runs one LDAP Search, estimate Searches/second. Then propose an independent poll interval to cut load by at least 4x.
2. Explain why `/actuator/health` and `/actuator/health/readiness` can produce **different LDAP costs** even though both come from Actuator.
3. Design readiness for two apps: (a) a service requiring LDAP authentication on every request, (b) a portal where many routes do not need LDAP. Choose whether to gate on LDAP and explain why.
4. Write a `HealthIndicator` returning snapshots via `AtomicReference`. Prove `health()` never touches `LdapTemplate`/`LdapRepository`.
5. Compare `getReadOnlyContext()` with `getAttributes("ou=people",{"objectClass"})`. Which proves more about bind status and ACLs?
6. Write a unit test calling `health()` 100 times after one `refresh()`; use Mockito to prove LDAP was called exactly once.
7. Design a cache-staleness test without long `Thread.sleep` calls. Propose injecting a fake monotonic clock into the class to control TTL.
8. An LDAP server has multiple replicas and occasionally drops requests. Analyze why a single poll failure does not prove the whole LDAP service is down, and design thresholds/metrics accordingly.
9. Identify a case where enabling both `testOnBorrow` and `testOnReturn` increases LDAP operations per health poll; explain how to measure it.
10. Configure Kubernetes readiness using `/readyz` on the main application port. Verify the readiness group does not include the synchronous built-in `ldap` health contributor.
11. Contrast `AuthenticationException`, `NameNotFoundException`, `NoPermissionException`, and `CommunicationException` in an LDAP probe. Why shouldn't every error be "fixed" with an admin account?
12. Design a dashboard showing poll count, poll duration, last-success age, real business LDAP error rate, and unready pod count. Which labels must NOT be added?

### Pre-Production Checklist

- [ ] Explicitly decided whether readiness must depend on LDAP.
- [ ] **Liveness never calls LDAP.**
- [ ] Kubernetes targets `/readyz`, not global health by mistake.
- [ ] If using a cached LDAP indicator, `health()` **performs zero LDAP I/O**.
- [ ] Scheduled polls run on a bounded cadence with no infinite retries.
- [ ] Connect/read/pool-borrow timeouts are configured and contexts are guaranteed to be released.
- [ ] Probe uses a stable DN/entry, requests minimal attributes, and avoids subtree scans.
- [ ] Probe account has least privilege, never admin.
- [ ] LDAPS/StartTLS, truststore, and hostname verification are active.
- [ ] `maxAge` prevents stale green samples; staleness behavior is tested.
- [ ] Thundering herd during autoscaling/rollouts has been accounted for.
- [ ] Measured Bind/Search counts on the LDAP server fit within budget.
- [ ] No credentials, raw DNs/UIDs, or sensitive LDAP diagnostics are logged.
- [ ] Outage, ACL, TLS, recovery, and concurrency tests exist.
- [ ] Dedicated alerts/metrics exist even if readiness is not gated on LDAP.

## 19. References

- [Spring Boot Actuator — Endpoints, Health Groups, and Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): `LdapHealthIndicator`, readiness/liveness groups, external state checks, and HTTP status mapping.
- [Spring Boot Actuator — Monitoring and Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer and operational observability.
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource`, `LdapTemplate`, base DN, pooled connections, and identity.
- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html): `PoolingContextSource`, connection validation, `testOnBorrow`/`testOnReturn`, and LDAP request cost.
- [Spring LDAP API — AbstractContextSource](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AbstractContextSource.html): `getReadOnlyContext`, `setBaseEnvironmentProperties`, and anonymous read-only.
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `executeReadOnly`, `lookup`, `search`, and context management.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories, ODM, and LDAP queries.
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): purpose of each probe type.
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): `periodSeconds`, `timeoutSeconds`, and `failureThreshold`.
- [Oracle JNDI LDAP — Connection Properties](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/config.html): timeouts and provider configuration.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): counting probe outcomes with low-cardinality labels.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): Search, Bind, and result codes; avoiding unnecessary LDAP operations.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): Bind security and TLS connections.
