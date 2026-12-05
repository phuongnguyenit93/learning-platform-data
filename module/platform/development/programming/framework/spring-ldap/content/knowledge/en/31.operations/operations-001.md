# LDAP Connection Health Check and Least-Privilege Verification

## 1. Why Does a Spring LDAP Application Need a Dedicated Health Check?

An application using Spring LDAP may depend on LDAP to find accounts, look up groups, authenticate users, or update entries. When a login feature fails, the root cause could be DNS, TCP connectivity, TLS certificates, bind credentials, an incorrect DN query, a schema change, or revoked access permissions. A check that merely opens port 389/636 is not enough to confirm that the LDAP path is actually usable.

In operations, you must distinguish **availability** from **scoped access permissions**:

| Check Layer | Question to Answer | Sign of Success | What Remains Unproven |
| --- | --- | --- | --- |
| DNS/TCP | Can the application host resolve and connect to the LDAP server? | Connects to target host and port | Does not verify TLS, account, or ACLs |
| TLS | Is the channel encrypted and verifying the correct server? | TLS handshake succeeds, certificate is valid | Does not verify bind credentials |
| Bind | Can the service identity log in? | Server accepts authentication credentials | Does not prove read permission for required entries |
| Sample Entry Read | Can the application read the required data? | Small query to a known DN returns expected attributes | Does not prove absence of excessive permissions |
| ACL Verification | Does the identity have strictly the granted permissions? | Allows valid operations; denies out-of-scope operations | Cannot be concluded from a single successful health check |

**Learning objectives:** design a low-overhead health check, configure an identity with only the necessary read permissions, analyze failures by layer, and verify least privilege in a test environment. The examples use Spring LDAP with `ContextSource`, `LdapTemplate`, and Spring Boot Actuator; the same verification approach applies when application code uses `LdapClient` or ODM.

## 2. Choosing a Probe That Is Deep Enough Yet Low-Impact

A suitable LDAP probe typically executes in the following order:

1. Connect to the LDAP endpoint over **LDAPS** or **mandatory StartTLS**, verifying the server certificate.
2. Bind using an identity dedicated to the check or the service identity being monitored.
3. Perform **a single read** against a known stable entry, such as `ou=health,dc=example,dc=org`, requesting only the `ou` attribute.
4. Return `UP` when the read succeeds as expected; return `DOWN` and record the error category on failure.

~~~mermaid
flowchart TD
    A["Health endpoint is called"] --> B["Open TLS connection and bind"]
    B -->|Error| X["DOWN: connection, TLS, or bind error"]
    B -->|Success| C["Read probe entry by specific DN"]
    C -->|Entry or attribute unreadable| Y["DOWN: query or read-permission error"]
    C -->|Read succeeds| D["UP: LDAP path verified"]
    D --> E["Periodically test ACLs with a separate test suite"]
~~~

Do not use full-tree scans, unbounded searches, or data writes for a health check. The probe should run with bounded connect and read timeouts, a moderate frequency, and a stable DN. For example, you can initially set a 2-second connect timeout and a 3-second read timeout, then tune them based on actual latency and system SLOs.

**Limitation to understand:** a probe using a dedicated account only proves that *that account* can access LDAP. It does not guarantee that the application's primary account still has sufficient permissions, or that data update operations still work. Those business permissions must be verified through appropriate controlled tests.

## 3. Designing Identities and ACLs Under the Principle of Least Privilege

Assume the base DN is `dc=example,dc=org`, the probe entry is `ou=health,dc=example,dc=org`, and the account is `uid=svc-ldap-probe,ou=service,dc=example,dc=org`. Administrators create these entries and assign ACLs on the LDAP server before deploying the application.

| Target or Operation | Desired Permission for `svc-ldap-probe` | Reason |
| --- | --- | --- |
| Bind with its own password over TLS | Allowed | Verifies the service authentication path |
| Read the `ou` attribute of entry `ou=health` | Allowed | Verifies application-level access |
| Read passwords, secret keys, or sensitive attributes | Denied | Serves no monitoring purpose |
| List all of `ou=people` or sensitive branches | Denied | Prevents data exposure and overly broad search scope |
| Add, modify, delete, modDN in any branch | Denied | Health checks only need read access |
| Administer ACLs or change other accounts' passwords | Denied | Prevents privilege escalation |

Specific ACL rules differ across OpenLDAP, Active Directory, and other LDAP products. On some servers, querying a restricted entry returns `insufficientAccessRights`; others hide the entry and return an empty result or `noSuchObject`. Therefore, **never treat an empty search result as sufficient proof that an ACL is correct**, unless you are certain the target entry exists.

Beyond the probe, each business identity needs its own permission matrix. For example, a service that only looks up users can search `ou=people` for the attribute set `uid`, `cn`, `mail`, without needing `userPassword`, modify rights, or administrative permissions. A service that updates groups must restrict modify rights strictly to the DNs and attributes that feature actually uses.

Store service passwords in a secret manager or environment variables; never put passwords into source code, committed files, URLs, or logs. Use separate accounts per application and per environment so they can be revoked, rotated, and audited independently.

## 4. Health Check Example with Spring LDAP and Spring Boot Actuator

This example assumes a Spring Boot 3.x project on Java 17+, with `spring-ldap-core` and `spring-boot-starter-actuator` managed by Spring Boot. The probe uses a separate `LdapContextSource` so it does not accidentally borrow privileges from an administrative account used elsewhere in the application.

### 4.1. Configuration

~~~yaml
# application.yml
app:
  ldap:
    probe:
      url: ldaps://ldap.example.org:636
      base: dc=example,dc=org
      user-dn: uid=svc-ldap-probe,ou=service,dc=example,dc=org
      password: ${LDAP_PROBE_PASSWORD}
      entry-dn: ou=health   # Relative DN to base

management:
  health:
    ldap:
      enabled: false       # Disable the default LDAP indicator if using a custom probe
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,ldapProbe
  endpoints:
    web:
      exposure:
        include: health
~~~

`ou=health` is a **relative** DN because `LdapContextSource` already sets the base `dc=example,dc=org`. This entry must exist, have the `ou` attribute, and grant read access to the probe account. In practice, the server certificate must be trusted by the JVM via an appropriate truststore; do not disable certificate verification just to make the probe turn green.

### 4.2. Creating ContextSource, LdapTemplate, and HealthIndicator

~~~java
import java.util.Map;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.core.ContextSource;

@Configuration
public class LdapProbeConfiguration {

    @Bean("ldapProbeContextSource")
    LdapContextSource ldapProbeContextSource(
            @Value("${app.ldap.probe.url}") String url,
            @Value("${app.ldap.probe.base}") String base,
            @Value("${app.ldap.probe.user-dn}") String userDn,
            @Value("${app.ldap.probe.password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(userDn);
        source.setPassword(password);
        source.setPooled(false);
        source.setBaseEnvironmentProperties(Map.of(
                "com.sun.jndi.ldap.connect.timeout", "2000",
                "com.sun.jndi.ldap.read.timeout", "3000"));
        return source;
    }

    @Bean("ldapProbeTemplate")
    LdapTemplate ldapProbeTemplate(
            @Qualifier("ldapProbeContextSource") ContextSource source) {
        return new LdapTemplate(source);
    }

    @Bean("ldapProbe")
    HealthIndicator ldapProbe(
            @Qualifier("ldapProbeTemplate") LdapTemplate template,
            @Value("${app.ldap.probe.entry-dn}") String entryDn) {

        return () -> {
            try {
                Boolean readable = template.lookup(
                        entryDn,
                        new String[] {"ou"},
                        (AttributesMapper<Boolean>) attrs ->
                                attrs.get("ou") != null);

                if (!Boolean.TRUE.equals(readable)) {
                    return Health.down()
                            .withDetail("reason", "probe_attribute_unavailable")
                            .build();
                }
                return Health.up().withDetail("check", "bind-and-read").build();
            } catch (Exception ex) {
                return Health.down()
                        .withDetail("reason", "ldap_probe_failed")
                        .withDetail("errorType", ex.getClass().getSimpleName())
                        .build();
            }
        };
    }
}
~~~

**Points to observe in the code:**

- `LdapContextSource` holds the endpoint configuration, base DN, and bind identity; `LdapTemplate` manages the context lifecycle during the `lookup` operation.
- `lookup` targeting a known DN with the attribute list `{"ou"}` avoids full-tree searches and prevents fetching unnecessary attributes.
- A `DOWN` status does not solely mean the LDAP server is shut down: a wrong password, invalid certificate, missing probe entry, or revoked read permission can also cause failure.
- `setPooled(false)` keeps the example independent of reused JNDI connections. If the application uses connection pooling, also monitor connection borrowing errors, stale connections, and broken connection eviction mechanisms.
- Expose only a generic error type; never print passwords, sensitive LDAP attributes, or stack traces through a public health endpoint.

When using `@Bean("ldapProbe")` of type `HealthIndicator`, Actuator registers the `ldapProbe` contributor. Once the readiness group is enabled, verify via `GET /actuator/health/readiness`. The liveness group should reflect only the health of the process itself; do **not** tie transient LDAP outages to liveness, because repeatedly restarting instances usually does not fix an external LDAP issue.

If the project already uses `spring.ldap.*` and auto-configuration creates another `ContextSource`, the probe bean above requires explicit qualifiers as shown in the example. Adding a second bean may also require explicit configuration on injection points that previously relied on a single bean.

## 5. Distinguishing Connection, Authentication, Query, and Authorization Errors

You can use OpenLDAP command-line tools to test independently of Java code. The commands below prompt for the password via `-W` instead of passing it on the command line:

~~~bash
# 1. Verify bind over LDAPS. The server certificate must be trusted by the client.
ldapwhoami -x -H ldaps://ldap.example.org:636 \
  -D "uid=svc-ldap-probe,ou=service,dc=example,dc=org" -W

# 2. Verify the exact entry and attribute granted read permission.
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "uid=svc-ldap-probe,ou=service,dc=example,dc=org" -W \
  -b "ou=health,dc=example,dc=org" -s base \
  "(objectClass=*)" ou

# If the infrastructure uses StartTLS instead of LDAPS, require mandatory TLS:
ldapwhoami -x -ZZ -H ldap://ldap.example.org:389 \
  -D "uid=svc-ldap-probe,ou=service,dc=example,dc=org" -W
~~~

With the OpenLDAP client, configure the appropriate trusted CA (for example, `TLS_CACERT` in the client configuration); with Java, configure the corresponding truststore. Never use `LDAPTLS_REQCERT=never` or a trust-all trust manager as a "fix" for TLS errors.

| Symptom | Common Cause | Recommended Verification Step |
| --- | --- | --- |
| Timeout, connection refused, DNS resolution failure | Network, firewall, host/port, overloaded LDAP server | Check DNS, network route, endpoint, and timeouts |
| TLS/PKIX error, hostname mismatch | Untrusted CA, expired certificate, wrong hostname | Inspect certificate chain, SAN, truststore, and expiration |
| `invalidCredentials` (LDAP result code 49) | Wrong bind DN/password, locked account, or expired password | Verify DN and secret management mechanism with LDAP admin |
| `insufficientAccessRights` (code 50) | Missing permission on entry or attribute | Check ACLs and actual DN of the bind account |
| `noSuchObject`, empty result | Wrong DN/base, deleted entry, or ACL hiding the entry | Cross-check entry existence using an admin account in a controlled environment |
| `sizeLimitExceeded`, very slow response | Unsuitable search scope, filter, or missing index | Restrict base/scope/size limit, inspect filter and indexes |
| Only probe succeeds, business APIs fail | Probe identity has different permissions from business identity | Test the required permissions of the business identity as well |

The indicator's `errorType` field is a clue for investigation, not a substitute for server logs, LDAP result codes, or distributed tracing. During incident analysis, correlate timestamps, host, redacted/anonymized DNs if needed, operation type, and outcome; protect logs because they may contain directory paths or account details.

## 6. Verifying Least Privilege in a Testable Way

ACLs should be tested in both the **allow** and **deny** directions. Tests should run against a staging/test LDAP environment with dummy data, or a dedicated test scope created by administrators; strictly avoid testing writes/deletes against production data to "see if the ACL blocks it."

### 6.1. Preparing Fixtures and the Test Matrix

Pre-create or verify dummy entries, for example:

- `ou=health,dc=example,dc=org`: entry that the probe account must be able to read.
- `uid=acl-hidden,ou=restricted,dc=example,dc=org`: entry that **definitely exists** but the probe must not read.
- `uid=acl-mutable,ou=fixtures,dc=example,dc=org`: entry used to test write denial **only in an isolated environment**.

| Test Case | Executing Identity | Operation | Expected Result |
| --- | --- | --- | --- |
| P1 | `svc-ldap-probe` | Bind over TLS | Succeeds |
| P2 | `svc-ldap-probe` | Read `ou` at `ou=health` | Succeeds, valid value |
| N1 | `svc-ldap-probe` | Read entry `uid=acl-hidden` | Does not expose entry/attributes |
| N2 | `svc-ldap-probe` | Search entire sensitive branch | Returns no out-of-scope data |
| N3 | `svc-ldap-probe` | Attempt to modify dummy entry `uid=acl-mutable` | Denied, data unchanged |
| C1 | Admin account of the **test environment** | Verify fixtures exist | Baseline to distinguish ACLs from nonexistent DNs |

For N1 and N2, some servers return an empty list under a policy of hiding entry existence; others raise an access rights error. Tests should accept the specified security behavior for that server, but **must** verify via the test admin baseline that the fixture actually exists. For N3, re-check before/after values using a readable account to detect unintended changes. Do not run N3 on production LDAP.

### 6.2. Verification Workflow After ACL Changes

1. Build a matrix of DNs, attributes, operations, and expected permitted identities.
2. Verify fixtures using a test account with appropriate privileges; record the initial state.
3. Run positive cases with the **actual service identity** used by the application.
4. Run negative cases against dummy sensitive fixtures, recording errors or actual returned data.
5. Inspect LDAP server audit logs; verify the bound DN matches the expected identity and catch accidental admin account usage.
6. Apply the same ACL configuration through a controlled deployment process; monitor latency and errors after the change.

When an application must modify entries, add **positive** cases for the exact attributes allowed to be modified and **negative** cases for forbidden attributes, executing only on dummy data with a rollback/restore mechanism. A successful `read` operation does not prove `write` permission; conversely, a rejected `write` is the expected outcome for a read-only account.

## 7. Monitoring, Deployment, and Incident Response

A health endpoint returning `UP` or `DOWN` is not sufficient for operational investigation. You should also observe **probe latency** (p50/p95/p99), error counts by category (connection, TLS, bind, lookup, ACL), failure rates of LDAP-dependent business operations, and state transitions across endpoints/instances. Limit probe frequency and apply alert thresholds with a sustained duration window to reduce noisy alerts from transient network blips.

| Situation | Priority Response |
| --- | --- |
| Readiness `DOWN` due to unreachable LDAP | Investigate network/LDAP; pause receiving LDAP-requiring traffic per application policy |
| Liveness `UP`, readiness `DOWN` | Keep the process running so it can recover when LDAP returns |
| Probe `UP`, user login fails | Check user authentication path, search filters, groups, and application account ACLs |
| Errors appear after secret rotation | Verify the secret was updated for the right identity and all instances picked up the new config |
| Errors occur on only one instance | Compare DNS, truststore, secret, network, and configuration of that instance |
| LDAP queries growing progressively slower | Check timeouts, query scope, LDAP indexes, and server load |

In Kubernetes deployments, include `ldapProbe` in **readiness** only if an LDAP outage prevents the instance from serving its core functionality. If LDAP serves only an optional feature, consider monitoring it via a separate health group and keeping the service ready for its remaining features.

For connection pools, add connection validation when borrowing or reusing contexts according to your library's capabilities and configuration; a new health check does not guarantee every context in the pool is healthy. When encountering sporadic errors after idle periods, investigate firewall/load balancer idle timeouts and broken-connection eviction mechanisms.

## 8. Hands-On Exercise: Verifying the Probe and ACLs

**Scenario:** A Spring Boot service looks up users via Spring LDAP. The operations team has just rotated the TLS certificate and narrowed the LDAP account permissions.

**Requirements:**

1. Create the probe entry and read-only account as designed in Section 3 in a test environment.
2. Run `ldapwhoami` over LDAPS and `ldapsearch` with scope `base` to verify bind and minimal read access.
3. Enable the `ldapProbe` indicator, call `/actuator/health/readiness`, and verify the `UP` status.
4. In the test environment, test in turn with a wrong password, wrong endpoint, untrusted CA, and an ACL blocking the `ou` attribute. Record the status, error type, and which check detected each failure.
5. Run test suite N1–N3 against dummy fixtures; compare before/after states using the test admin account.
6. Restore configuration, rotate the secret properly, and re-run the positive test cases.

**Completion criteria:** the probe uses verified TLS; reads only the designated DN/attribute; readiness detects observable failures; out-of-scope permissions do not leak data or allow writes; logs and endpoints do not expose secrets. Produce a results table containing *test case, DN/attribute, identity, expected result, actual result, assessment*.

## 9. Common Pitfalls to Avoid

- **Using an admin account for the probe:** health stays `UP` even when the business account's permissions are revoked. Test using an identity whose permissions match the check's purpose.
- **Measuring "health" with broad queries:** increases load and causes runtime to fluctuate with directory size. Use a fixed DN, a short attribute list, and explicit timeouts.
- **Using an empty search result as proof of ACLs:** that outcome could also mean a wrong DN or deleted data. Use fixtures verified to exist.
- **Allowing TLS fallback to unencrypted connections:** checks may pass while sending credentials over an insecure channel. Enforce LDAPS or mandatory StartTLS and verify certificates.
- **Putting LDAP into liveness:** losing LDAP could trigger cascading pod restarts. Choose readiness or a separate health group based on actual dependency severity.
- **Testing modify/delete in production to prove it is denied:** an ACL misconfiguration could let the operation succeed. Run mutation tests only against isolated fixtures.

Reliable operational outcomes require **two complementary mechanisms**: a lightweight, frequently run health check to detect access disruptions; and a fixture-backed ACL test suite, run on configuration changes or audit schedules to prove least privilege is maintained.
