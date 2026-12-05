# Verifying Connectivity and Detecting Misconfiguration at Startup

A Spring service can start up successfully even when its LDAP configuration contains a wrong URL, a nonexistent base DN, an expired service account password, or an untrusted TLS certificate. When an application only creates the `LdapContextSource` bean without executing an LDAP operation, many errors remain **undetected**. They only surface when a user logs in or when the first API call invokes `LdapTemplate.search(...)`.

This lesson belongs to the **ContextSource Configuration** chapter of the **SPRING_LDAP** module. The goal is to determine what can be verified **at startup**, what requires an **actual connection** to verify, and how to feed the results into a startup or readiness policy. Examples use `LdapContextSource`, `LdapTemplate`, JNDI, and Spring Boot; the principles also apply when accessing entries through `LdapClient` or LDAP ODM.

> **Core principle:** Valid bean configuration does not mean LDAP is ready. To catch network, TLS, bind, or read-permission errors up front, you must execute **a real LDAP operation** using the identity and base the application will use.

## 1. Errors to detect before serving requests

Suppose an HR API needs to search users under `ou=people,dc=example,dc=org`. It uses a service account for searching and may later use a separate authentication flow to verify user passwords.

| Mistake | Common symptom | Appropriate check step |
| --- | --- | --- |
| Missing URL, base DN, or bind DN | Bean missing parameters, blank config | **Local configuration validation** before creating `ContextSource` |
| URL uses disallowed scheme | Accidentally using `ldap://` instead of `ldaps://` per policy | **URL validation** with parser/allowlist |
| Invalid base DN syntax | `dc=example,dc=` or unparseable name | **Parse DN** with `LdapName` |
| Wrong host, unresolved DNS, closed port | Cannot establish connection | **Connection attempt** with timeout |
| Expired/untrusted certificate or wrong hostname | TLS handshake/identity verification failure | **LDAPS/StartTLS connection and TLS verification** |
| Wrong bind DN or password, locked account | LDAP rejects service account authentication | **Real operation via context with bind identity** |
| Base/OU does not exist | `NameNotFoundException` on lookup | **Lookup an entry known to exist** |
| Account can bind but cannot read OU | Permission denied or missing attributes | **Lookup/search with the read permissions the app needs** |
| Mismatched filter, schema, or attribute name | Search returns no match, missing attributes | **Verify a representative query**, separate integration tests |
| Stale pool, network change after startup | Errors appear while app is running | **Readiness/health and runtime monitoring**, not just startup probes |

**Splitting checks into two layers** saves time and prevents false conclusions: local validation catches obvious configuration errors without needing the network; remote checks verify that the LDAP service actually processes requests.

## 2. What happens when `LdapContextSource` is initialized?

`ContextSource` is the provider of LDAP contexts. A common implementation is `org.springframework.ldap.core.support.LdapContextSource`, configured with settings such as:

~~~text
directory.url           = ldaps://directory.example.org:636
directory.base          = dc=example,dc=org
directory.bind-dn       = cn=app-reader,ou=service,dc=example,dc=org
directory.bind-password = [read from secret store]
~~~

Conceptual flow:

~~~mermaid
flowchart TD
    A["Load application configuration"] --> B["Run local validation"]
    B --> C["Create and initialize LdapContextSource"]
    C --> D{"Run LDAP probe?"}
    D -- "No" --> E["May start up even if LDAP is unreachable"]
    D -- "Yes" --> F["TLS + bind + lookup/search"]
    F --> G{"Representative operation succeeds?"}
    G -- "Yes" --> H["Meets initial LDAP readiness criteria"]
    G -- "No" --> I["Report startup or readiness failure per policy"]
~~~

Spring manages the bean lifecycle and invokes appropriate initialization steps, including `afterPropertiesSet()` on relevant beans. **Never assume simply calling `afterPropertiesSet()` verifies the LDAP connection, bind, TLS, and read permissions.** Context source initialization primarily prepares configuration. Some providers may defer physical connections until an operation runs.

Even acquiring a `DirContext` must be evaluated carefully: depending on the provider, when connections are opened and binds are performed can vary. For an unambiguous check, **read a known entry/attribute via LDAP** to force real interaction with the server.

### 2.1. Three levels of checks often conflated

| Level | What it does | What can be concluded |
| --- | --- | --- |
| **Local validation** | Check non-empty properties, URL, DN, secret | Configuration is syntactically valid per application policy |
| **Connectivity and authentication probe** | Connect, TLS, bind with configured account | Server is reachable and accepted the identity at probe time |
| **Functional LDAP probe** | Lookup or search a required entry/attribute | Actual path including base, permissions, and read API works at probe time |

A successful probe **does not prove** all data, schemas, ACLs across every OU, or every replica server are correct. Nor does it guarantee the service will still be available an hour later. Therefore, combine it with integration tests and operational monitoring.

## 3. Local configuration checks before opening a connection

Check everything that does not require an LDAP server first:

1. **Required properties** must exist and be non-blank: URL, base DN, bind DN, and corresponding secret if the app uses password bind.
2. **Protocol policy:** enforce `ldaps://` or properly configured StartTLS; never silently downgrade to unencrypted connections.
3. **URL syntax:** valid scheme and host; reject URLs with embedded credentials or unsupported query/fragment components in the current config.
4. **DN syntax:** base and bind DN must parse according to LDAP DN rules; do not split manually on commas.
5. **Time limits:** valid non-negative timeout values; provider settings are usually in milliseconds.
6. **Configuration boundaries:** test, staging, and production environments must have distinct endpoints/bases; never silently fall back to another server on misconfiguration.

### 3.1. Spring configuration example using `Environment`

The Java snippet below focuses on **pre-bean-creation validation** and setting connect/read timeouts for the JDK's common JNDI LDAP provider.

~~~java
import java.net.URI;
import java.util.HashMap;
import java.util.Map;

import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapConfiguration {

    @Bean
    public LdapContextSource ldapContextSource(Environment environment)
            throws InvalidNameException {
        String url = required(environment.getProperty("directory.url"), "directory.url");
        String base = required(environment.getProperty("directory.base"), "directory.base");
        String bindDn = required(environment.getProperty("directory.bind-dn"), "directory.bind-dn");
        String password = required(
                environment.getProperty("directory.bind-password"),
                "directory.bind-password");

        URI parsed = URI.create(url);
        if (!"ldaps".equalsIgnoreCase(parsed.getScheme())
                || parsed.getHost() == null
                || parsed.getRawUserInfo() != null
                || parsed.getRawQuery() != null
                || parsed.getRawFragment() != null) {
            throw new IllegalArgumentException("LDAP URL is invalid per policy");
        }

        // Parse to catch syntax errors; does not check whether the entry exists.
        new LdapName(base);
        new LdapName(bindDn);

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);

        Map<String, Object> options = new HashMap<>();
        options.put("com.sun.jndi.ldap.connect.timeout", "2000");
        options.put("com.sun.jndi.ldap.read.timeout", "4000");
        source.setBaseEnvironmentProperties(options);
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(ContextSource source) {
        return new LdapTemplate(source);
    }

    private static String required(String value, String property) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing configuration: " + property);
        }
        return value;
    }
}
~~~

For a Spring-managed bean, the framework runs `LdapContextSource` lifecycle initialization; you do not need to call `afterPropertiesSet()` manually inside this bean. The example uses **one LDAPS endpoint** and one service account; if deploying multiple URLs or StartTLS, design validation matching that configuration structure.

`com.sun.jndi.ldap.connect.timeout` and `com.sun.jndi.ldap.read.timeout` are **JDK JNDI LDAP provider properties**, not standard LDAP protocol fields. With other providers, verify support and property semantics. **Read timeout is not a hard cap for an entire HTTP request.**

The code above **does not expose the password in error messages**. In real applications, avoid printing the full `Environment` or secret properties. You must also configure the truststore/CA and TLS server identity verification per deployment policy; the `ldaps://` prefix alone does not prove trust is configured properly.

### 3.2. Limitations of parsing a DN alone

~~~java
new LdapName("ou=people,dc=example,dc=org");
~~~

This statement verifies that the DN has parseable syntax, but **sends no LDAP request**. It does not say `ou=people` exists, that the server allows reading that OU, or that the schema contains the attributes the app needs. Those belong to the **functional probe** in the next step.

Similarly, `URI.create(url)` checks URL syntax, not DNS, firewalls, certificates, or service health.

## 4. Verifying real LDAP connectivity at startup

Consider a concrete business case: an application strictly depends on an employee directory. After creating `LdapTemplate`, the system must prove that the `app-reader` account can **read the `ou=people` branch**. Instead of checking only a TCP socket, look up a stable entry and attribute that this account must be permitted to read.

### 4.1. Using `ApplicationRunner` in Spring Boot

Spring Boot provides `ApplicationRunner`, which executes during application startup. For example:

~~~java
import javax.naming.directory.Attribute;

import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

@Configuration
public class LdapStartupProbe {

    @Bean
    public ApplicationRunner verifyDirectoryAtStartup(LdapTemplate ldapTemplate) {
        return arguments -> {
            String ou = ldapTemplate.lookup(
                    "ou=people",
                    (AttributesMapper<String>) attributes -> {
                        Attribute name = attributes.get("ou");
                        return name == null ? null : (String) name.get();
                    });

            if (!"people".equalsIgnoreCase(ou)) {
                throw new IllegalStateException(
                        "LDAP responded, but required OU or ou attribute is missing");
            }
        };
    }
}
~~~

Test preconditions: `LdapContextSource` has base `dc=example,dc=org`; the entry `ou=people,dc=example,dc=org` must exist on the server, and the service account must have permission to read the `ou` attribute. `lookup("ou=people", ...)` uses a DN **relative to the base**; passing the full DN here would fail when the context already applies the base.

When executed, this operation traverses the real interaction chain: acquiring a context, opening a connection if needed, verifying TLS, using the bind identity, and requesting LDAP to read the entry. If connection or execution fails, the exception thrown by the runner causes **Spring Boot startup to fail** per the example's fail-fast policy.

**Do not probe a random user entry.** A user entry could be deleted or moved, causing false alarms. Choose a **stable** OU or system entry managed under clear procedures with least-privilege read access. If business requirements only require connectivity without reading that OU, define another probe matching that exact assurance level.

### 4.2. Why a lookup is more valuable than just opening a socket

| Probe | What it detects | What it does NOT prove |
| --- | --- | --- |
| TCP connect to host:port | DNS and network port respond | TLS, LDAP protocol, password, base/ACLs |
| Verified TLS handshake | Endpoint identity and transport layer at check time | Bind DN, password, read permissions |
| Bind with service account | Server accepts the identity | Whether branch/entry exists and is readable |
| Lookup `ou=people` via `LdapTemplate` | Connection path, bind, relative DN, read permission, and requested attribute work | All OUs, all write permissions, all replicas, or future state |
| Search with a sample business filter | One representative query works | Correctness of all filters, performance under high load |

For read-only directory applications, the probe **does not need to create or delete entries**. Avoid write checks during startup unless there is a very specific requirement and a dedicated test region, because write operations can cause business side effects during frequent restarts.

## 5. Distinguishing fail-fast, startup probes, and readiness

Not every system should fail startup when LDAP is temporarily unreachable. The policy depends on how **mandatory** LDAP is for the service's core functionality.

| Policy | Implementation | Suitable when | Risks to consider |
| --- | --- | --- | --- |
| **Fail-fast** | Runner performs lookup; throws exception on failure | Service cannot function validly without LDAP | An LDAP outage can prevent all replicas from starting |
| **Start up but not ready** | App starts; readiness reports down until LDAP stabilizes | Orchestrator needs to stop routing traffic proactively | Must ensure LDAP-dependent endpoints do not receive traffic early |
| **Degraded mode** | Non-LDAP endpoints stay operational; LDAP parts return clear errors | LDAP is only an optional dependency | Easy to mask errors if turning all exceptions into empty results |
| **Local checks only at startup** | Validate properties and let runtime handle connection errors | Startup must remain independent of LDAP | First LDAP error may surface while serving a user |

`ApplicationRunner` runs before Spring Boot signals that the application has completed the ready phase, yet an embedded web server may already bind its port before runners execute. If you require **receiving zero traffic before the probe finishes**, coordinate readiness probes, routing, and deployment platform policies; do not assume a runner alone blocks all HTTP connections.

In multi-replica systems, simultaneous startup can cause all instances to hit LDAP at once. Probes should be **lightweight, timed out, non-mutating**, and avoid repeatedly scanning the entire tree. Never build unbounded retry loops that hang startup or amplify load during an LDAP outage.

## 6. TLS, authentication, and timeouts in startup checks

### 6.1. TLS must be genuinely verified

When using `ldaps://directory.example.org:636`, configure the JDK truststore or appropriate runtime certificate trust mechanism; verify the certificate chain, hostname, and validity period. With StartTLS, upgrade the channel **before sending sensitive authentication credentials**. A check that only calls `InetAddress.getByName` or opens a TCP socket **is insufficient** to confirm a secure LDAP channel.

Never disable certificate verification or install a trust-all `TrustManager` just to “make the probe pass”. The right fix is installing the proper trust chain, hostname, and endpoint matching the real environment.

### 6.2. Service account authentication differs from user authentication

`LdapContextSource.setUserDn(...)` and `setPassword(...)` usually describe the lookup account's identity. The probe above verifies **the service account can read the OU**. That **does not prove** all user passwords are valid, that their accounts are unlocked, or that the Spring Security LDAP/OIDC login flow works properly.

To test user login, design separate integration tests using test accounts and proper security policies. Avoid running test logins with real user passwords at startup. In particular, validate input data so an unauthenticated simple bind with a non-empty name and empty password is never mistaken for successful authentication.

### 6.3. Connect timeout, read timeout, and search time limit

| Timeout / Limit | Common configuration | Effect |
| --- | --- | --- |
| Connect timeout | `com.sun.jndi.ldap.connect.timeout` | Caps connection setup wait in the provider |
| Read timeout | `com.sun.jndi.ldap.read.timeout` | Caps waiting for a response in the provider |
| LDAP search time limit | `LdapQueryBuilder.timeLimit(...)` or `SearchControls.setTimeLimit(...)` | Asks server to cap search duration; Java API uses milliseconds |
| Startup deadline | App/container/orchestrator policy | Caps total time the application is allowed to start |

Do not confuse a **search time limit** with the overall startup deadline. A `lookup` probe may not use the same time-limit mechanism as a search. A single lookup can also wait on DNS, TLS, or result processing; set provider timeouts and startup limits at the deployment layer.

When pooling is enabled, some context acquisitions may reuse previously opened connections. A startup probe with a fresh pool usually checks at least one connection path, but **does not guarantee every idle connection in the pool stays alive**. Add eviction/reconnection policies, runtime checks, and never mix connections carrying different user identities.


## 7. Maintaining readiness after startup

A single successful probe only confirms state **at the moment it ran**. The LDAP server can drop connections, rotate certificates, lock the service account, or change ACLs later. For LDAP-dependent services, have a runtime check reflecting actual usage health.

In an application with **Spring Boot Actuator**, you can write a custom `HealthIndicator` for LDAP:

~~~java
import javax.naming.directory.Attribute;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Component;

@Component("directoryLdap")
public class DirectoryLdapHealthIndicator implements HealthIndicator {
    private final LdapTemplate template;

    public DirectoryLdapHealthIndicator(LdapTemplate template) {
        this.template = template;
    }

    @Override
    public Health health() {
        try {
            String ou = template.lookup(
                    "ou=people",
                    (AttributesMapper<String>) attrs -> {
                        Attribute name = attrs.get("ou");
                        return name == null ? null : (String) name.get();
                    });
            return "people".equalsIgnoreCase(ou)
                    ? Health.up().build()
                    : Health.down().build();
        } catch (RuntimeException failure) {
            // Do not expose secrets, sensitive DNs, or error details to the endpoint.
            return Health.down().build();
        }
    }
}
~~~

This bean reports the status of **one selected LDAP read path**. To use it as a readiness condition, you must **configure Spring Boot's health groups/readiness probes and external routing** so that signal takes effect. Simply defining a `HealthIndicator` bean does not automatically make a load balancer stop sending traffic when LDAP breaks.

Do not poll the health endpoint so frequently that hundreds of instances query the OU concurrently, especially when the LDAP server is overloaded. Choose an appropriate check cadence, timeout, or short-lived cache, and avoid mutating operations. Readiness can stop incoming traffic when a mandatory dependency is unavailable. **Liveness** should reflect whether the process itself can still function; a brief LDAP outage is usually not a reason to keep restarting the application.

| Signal | What can be concluded | What is NOT guaranteed |
| --- | --- | --- |
| `LdapContextSource` bean created | Properties were valid to instantiate the bean | Server is reachable or authenticated |
| Startup lookup succeeded | One LDAP read path worked at startup | Every OU, every replica, and subsequent calls |
| Health indicator UP | Current probe satisfied the application's condition | All LDAP business operations succeed |
| Readiness UP | Per orchestration policy, instance may receive traffic | Connections will never drop mid-request |
| Liveness UP | Process is healthy enough to continue running | LDAP server is currently operational |

## 8. Diagnosing misconfiguration by layer

When a startup check fails, preserve enough signal for operators to pinpoint the cause **without putting credentials into logs or HTTP responses**.

| Error layer | Symptom | Recommended check |
| --- | --- | --- |
| Missing config | Blank `directory.url`, `directory.base`, `directory.bind-dn`, or secret | Verify property sources and secrets |
| Invalid DN syntax | `LdapName` parse failure | Check RDN and DN escaping |
| Wrong network address | DNS failure, closed port, connect timeout | Verify host, DNS, firewall, and timeout |
| Invalid TLS certificate | Handshake failure, untrusted CA, hostname mismatch | Check truststore, CA, certificate SANs, and expiration |
| Service account bind failed | LDAP rejects bind | Check bind DN, password, account status |
| Wrong base or OU | Lookup cannot find required entry | Check `ContextSource.base` and relative name |
| Insufficient ACL | Bind succeeds, but cannot read OU/attribute | Grant least-privilege read access to the right branch |
| Slow server | Read timeout or search time limit | Inspect server load, filters, indexes, and network |
| Referral/partial result | Query does not complete in current naming context | Clarify scope and referral policy |
| Transient fault | Intermittent failures, common on replicas/networks | Monitor, bounded retry, and readiness |

Spring LDAP usually translates JNDI exceptions into Spring LDAP access exceptions. Exact exception classes may vary by version; applications should distinguish **configuration**, **authentication**, **communication**, **name not found**, **access denied**, and **partial result** rather than catching everything and claiming “LDAP has no data”.

**Do not mask errors by:** silently downgrading from LDAPS to unencrypted LDAP; trusting all certificates; trying an admin account when the service account lacks permissions; returning empty lists for all LDAP errors; automatically following referrals to untrusted hosts; or retrying infinitely so startup hangs.

### 8.1. Startup retry policy

For **definitely invalid configuration** (malformed base DN syntax, missing secret, invalid URL), retrying brings no benefit unless configuration changes. For **transient errors** (LDAP not yet ready right as the app deploys), a few retries with exponential backoff and a total time cap can help. Once the cap expires, trigger fail-fast or readiness DOWN per defined policy.

Multi-instance systems must avoid all instances retrying aggressively at once and overloading the LDAP server. If retrying, cap attempts, apply jitter/backoff, and monitor errors; never lump wrong-password authentication errors with network outages and retry endlessly.

## 9. Deployment workflow from configuration to readiness

A practical workflow:

1. **Identify dependency criticality:** is LDAP mandatory for the entire service or only specific features?
2. **Define configuration:** URL, base DN, bind DN, password source, CA/truststore, timeouts, and pooling per environment.
3. **Validate locally:** check non-blank values, URL scheme, and DN syntax before creating beans.
4. **Create `LdapContextSource`:** initialize the bean via Spring, keeping secrets protected and service account privileges minimal.
5. **Run a real probe:** look up a stable OU or run a small search under the right base using the account the service uses.
6. **Choose failure behavior:** fail-fast, readiness DOWN, or degraded mode; distinguish recoverable faults.
7. **Configure runtime monitoring:** record metrics for probe duration, error categories, and state transitions; never include personal DNs or secrets in metric labels.
8. **Test recovery:** simulate LDAP outages, certificate changes, and ACL changes, verifying the application behaves properly.

Never run full-directory searches or write/delete operations just for health checks. A good probe is a small, stable, ACL-permitted read that accurately reflects the conditions required by the business logic.

## 10. Testing with intentional faults

### 10.1. Sample data

Assume the test LDAP server has these entries:

~~~ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
~~~

The root entry `dc=example,dc=org` is assumed to exist. The service account `cn=app-reader,ou=service,dc=example,dc=org` is a test account permitted to read only the `ou` attribute of `ou=people`, with no write/delete rights.

### 10.2. Test matrix

| Case | Change in test environment | Expected result |
| --- | --- | --- |
| A | Valid LDAPS URL, CA, bind DN/secret, and OU | Probe succeeds |
| B | Missing `directory.url` | Fail-fast during local validation |
| C | Using `ldap://` when app allows only LDAPS | Configuration rejected |
| D | Invalid base DN syntax | Validation error before network attempt |
| E | Unreachable host/port | Timeout or connection error at the right layer |
| F | Truststore does not trust CA | TLS validation fails |
| G | Certificate hostname mismatch | Rejected per TLS policy |
| H | Wrong service account password | LDAP bind rejected |
| I | `ou=people` does not exist under base | Lookup reports not found |
| J | Bind succeeds, but lacks ACL to read `ou` | Functional probe fails |
| K | LDAP responds slowly | Timeout recorded; startup does not hang forever |
| L | LDAP stops after startup | Readiness and LDAP APIs reflect runtime error |
| M | Multiple instances start concurrently | Lightweight, read-only probe without request storms |

Local configuration tests can run without an LDAP server. Tests for TLS, bind, read permissions, schema, pooling, timeouts, and referrals must run against a **test LDAP server matching production behavior**. Mocking `LdapTemplate` cannot prove the server accepted the bind or permitted reads. Never change passwords, cut networks, or alter certificates on production systems to manufacture test errors.

### 10.3. Observing results

When running the cases above, record error type, occurrence phase (validation / bean creation / startup probe / runtime), latency, and readiness state. Confirm the application **does not declare LDAP ready** when the service account lacks permission to read the mandatory OU. Also confirm LDAP errors are not turned into “no users found” messages.

Never log passwords, tokens, sensitive entry contents, or full configuration dumps. Log only error codes/component names at the level operators need.

## 11. Self-assessment

**Q1.** Spring successfully creates `LdapContextSource`. Can we conclude the LDAP server is reachable and the bind DN is valid?

**Answer:** Not yet. Bean creation may only complete configuration setup; a real LDAP operation is required to verify TLS, bind, and required permissions.

**Q2.** Why is looking up a stable OU more reliable than just opening a TCP socket?

**Answer:** A lookup tests the LDAP execution path with base, account, TLS, and read permissions; TCP only checks network reachability.

**Q3.** Does `ApplicationRunner` succeeding once guarantee LDAP will always remain available?

**Answer:** No. LDAP, the network, certificates, ACLs, and pooled connections can change. Runtime monitoring and readiness policies are required.

**Q4.** Should a temporary LDAP outage always force liveness DOWN?

**Answer:** Usually no. Liveness evaluates whether the process itself is still healthy; readiness is better suited to temporarily stop traffic when a mandatory LDAP dependency fails.

**Q5.** When TLS does not trust the server certificate, should you switch to an unencrypted connection so startup succeeds?

**Answer:** No. Fix the truststore, CA, hostname, or endpoint; never downgrade security.

**Q6.** The service account bind succeeds, yet looking up `ou=people` is denied. Should the app report ready?

**Answer:** No, if reading that OU is a mandatory capability. Re-check ACLs or define a probe matching the permissions actually needed.

**Q7.** If LDAP only serves a secondary feature, must the entire application fail-fast?

**Answer:** No. Degraded mode can be used, returning an error state for the affected feature if business policy permits.

**Takeaway:** Distinguish **configuration validation**, **connection/TLS and bind verification**, **representative LDAP operation probes**, and **post-startup readiness**. Choose fail-fast or degraded mode according to LDAP's role, rather than letting misconfigurations appear only when the first user sends a request.
