# Separating Development, Testing, and Production Configuration

> **Chapter:** Deployment  
> **Scope:** Spring Data LDAP — Java applications that map LDAP entries to entities, query with repositories or `LdapTemplate`, perform CRUD operations on the directory tree, and secure connections to the directory server.

When building a Spring Data LDAP application, the same Java code typically runs across three different environments: **development (dev)**, **test**, and **production (prod)**. These environments use different directory servers, bind accounts, DN trees, data, and security policies. If the source code hardcodes `ldap://localhost:389`, an admin account, or `dc=example,dc=org`, switching environments easily leads to connection errors, writing to the wrong data, and credential leaks.

The solution is to keep **shared repository/entity logic** and separate **connection configuration, directory scope, credentials, and operational policies** per environment. For Spring Boot–based applications, profile-based configuration, environment variables, and secret management systems allow deploying the same application build without modifying and recompiling the source code.

This article presents a sample deployment structure that can be adapted for OpenLDAP, Active Directory, or another directory server. The examples use Spring Boot with Spring Data LDAP/Spring LDAP; when changing Spring versions or the LDAP provider, verify server support and behavior accordingly.

## 1. Why Does LDAP Require Environment-Specific Configuration?

LDAP differs from a typical HTTP service in that a `save(...)` or `rename(...)` operation can directly modify **an entry in the directory tree used for authentication, authorization, or identity management**. A valid connection URL with the wrong base DN can still direct operations to an unintended set of entries.

| Component | Dev | Test | Production |
|---|---|---|---|
| Directory server | Local machine/test container | Isolated directory, often freshly created per test run | Managed directory with monitoring and backups |
| URL/port | E.g. `ldap://127.0.0.1:1389` | URL/port dynamically provisioned by the test harness | E.g. `ldaps://directory.corp.example:636` |
| Base DN | `dc=dev,dc=example` | `dc=test,dc=example` | DN provisioned by the administrator |
| Bind account | Test account with narrow scope | Dedicated test account, able to create and clean up fixtures | Service account with least privilege |
| Data | Dummy data, safe to reset | Predefined, isolated test data | Real data that must be protected |
| TLS and certificates | Plain LDAP on loopback may be used for local testing only | Can test both unencrypted and TLS connections | Must protect transport and verify certificates |
| Goal | Fast development and debugging | Reproducible results, independent of prod | Safe, stable, observable, easy to recover |

**Rule:** test and dev must never use production accounts or endpoints to run CRUD, delete, DN rename, or schema change cases. Accounts, DNS, network policies, and access permissions must help prevent accidental connections even if someone selects the wrong profile.

## 2. Distinguishing Application Configuration from LDAP Data

In Spring Data LDAP, an entity can declare a mapping as follows:

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class DirectoryPerson {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;
}
~~~

The entity describes how an entry is mapped to a Java object, whereas the `ContextSource` connection properties determine the **directory server** and **base DN** that the application accesses.

For example, with `spring.ldap.base=dc=dev,dc=example`, `@Entry(base="ou=people")` is resolved within the context's base scope. In prod, the same mapping can apply under a different base DN, provided that the OU structure, object classes, and attribute types are genuinely compatible.

There are three groups of configuration to distinguish:

1. **Connection:** URL, port, bind DN, password, TLS, certificates, timeouts.
2. **Directory model:** base DN, OUs containing users/groups, objectClass, schema, DN rules, and search scope.
3. **Operational policy:** bind permissions, query limits, logging, monitoring, retries, and secret provisioning and revocation processes.

Not every environment change should be treated as simply “changing the URL”: if the schema or DN tree differs, the application may connect successfully yet fail when running queries or writing entries.

## 3. Organizing Configuration with Spring Boot Profiles

A familiar layout:

~~~text
src/main/resources/
├── application.yml
├── application-dev.yml
├── application-test.yml
└── application-prod.yml

src/test/java/
└── .../DirectoryRepositoryIntegrationTest.java
~~~

Spring Boot loads the shared `application.yml` and applies values from the active profile's file. Typically, environment-specific configuration overrides keys from the shared configuration; environment variables, command-line arguments, and other property sources also have their own precedence order.

**Shared file — `application.yml`**

~~~yaml
spring:
  application:
    name: ldap-directory-service

app:
  directory:
    people-ou: ou=people
    groups-ou: ou=groups
~~~

This file contains only genuinely shared settings and no accounts or passwords. The `app.directory.*` keys are application-defined; Spring Boot does not use them automatically to configure `LdapTemplate`. If your service implementation reads these keys, bind them with `@ConfigurationProperties` or an equivalent configuration reading mechanism.

**Dev file — `application-dev.yml`**

~~~yaml
spring:
  ldap:
    urls: ${LDAP_DEV_URL:ldap://127.0.0.1:1389}
    base: ${LDAP_DEV_BASE_DN:dc=dev,dc=example}
    username: ${LDAP_DEV_BIND_DN:cn=admin,dc=dev,dc=example}
    password: ${LDAP_DEV_BIND_PASSWORD}
~~~

In the local environment:

- The default URL points only to `127.0.0.1`, intended for a test directory on the developer's machine.
- The base DN and bind DN are **placeholder** values; the corresponding directory must be set up beforehand.
- The password has **no default value**: the developer provides it via an environment variable or local secrets mechanism.
- `ldap://` in this example is only suitable for controlled loopback testing; do not use this default to transmit sensitive data over a network.

**Test file — `application-test.yml`**

~~~yaml
spring:
  ldap:
    urls: ${LDAP_TEST_URL}
    base: ${LDAP_TEST_BASE_DN:dc=test,dc=example}
    username: ${LDAP_TEST_BIND_DN}
    password: ${LDAP_TEST_BIND_PASSWORD}
~~~

The test profile has no default URL or credentials: the test suite supplies them from a dedicated LDAP instance, usually an ephemeral container or a test directory loaded with fixture data. If required values are missing, the configuration should cause test initialization to fail rather than automatically connecting to another LDAP server.

**Prod file — `application-prod.yml`**

~~~yaml
spring:
  ldap:
    urls: ${LDAP_PROD_URL}
    base: ${LDAP_PROD_BASE_DN}
    username: ${LDAP_PROD_BIND_DN}
    password: ${LDAP_PROD_BIND_PASSWORD}
~~~

Production values are injected at startup, for instance via a secret manager or deployment configuration. Do not commit real production URLs, bind DNs, or passwords to the Git repository. The examples use profile-specific environment variable names to avoid accidentally sharing endpoints; this is a project convention, not mandatory variable names enforced by Spring.

### Selecting a Profile at Runtime

Spring Boot accepts the profile via `spring.profiles.active`. For example:

~~~bash
# Run locally; password is supplied via secret/env beforehand.
SPRING_PROFILES_ACTIVE=dev java -jar app.jar
~~~

Or pass it as an argument:

~~~bash
java -jar app.jar --spring.profiles.active=prod
~~~

When running with Docker, Kubernetes, an IDE, or CI, use the corresponding environment variable declaration mechanism. In production, the deployment system must **explicitly select the profile** and validate inputs rather than relying on whether a given environment variable happens to exist on the host.

**Note on variable names:** `SPRING_PROFILES_ACTIVE` is the standard variable name that Spring Boot maps to `spring.profiles.active`. Variables like `LDAP_PROD_URL` or `LDAP_TEST_BIND_DN` are chosen by this example and referenced via `${...}` syntax in YAML.

## 4. How Configuration Is Applied at Startup

~~~mermaid
flowchart TD
    A["Application startup"] --> B["Determine active profile"]
    B --> C["Load application.yml"]
    C --> D["Load application-{profile}.yml"]
    D --> E["Apply environment variables and higher-precedence config sources"]
    E --> F["Spring Boot binds spring.ldap.*"]
    F --> G["Create ContextSource / LdapTemplate"]
    G --> H{"Connection and bind valid?"}
    H -->|Yes| I["Repositories, queries, and CRUD use the corresponding directory"]
    H -->|No| J["Fail on initialization or on first LDAP access"]
~~~

Distinguish **successful configuration loading** from a **verified LDAP connection**. Some LDAP components may connect lazily (on the first operation), so an application starting cleanly does not prove that DNS, port, certificates, passwords, and permissions are all correct.

The `${NAME}` syntax in YAML tells Spring to resolve the variable/property `NAME`; `${NAME:default}` provides a fallback value. **Defaults should only exist for non-sensitive, genuinely safe dev values.** If a production secret or URL is missing, the system should fail fast or enforce mandatory validation.

Some configuration sources have higher precedence than YAML files (such as command-line arguments or environment variables), so you must also control who can modify runtime variables. Locking down YAML files while allowing operators to arbitrarily override `spring.ldap.urls` is not enough to prevent connecting to the wrong target.

## 5. Keeping Secrets Out of Source Code and Build Artifacts

LDAP bind accounts typically appear in:

~~~yaml
spring:
  ldap:
    username: ${LDAP_PROD_BIND_DN}
    password: ${LDAP_PROD_BIND_PASSWORD}
~~~

Values that need protection include:

- **Bind passwords**, tokens, or related credentials.
- **TLS private keys** and keystore/truststore passwords if used by the application.
- **Personal data in entries**, query logs, and data returned during debugging.
- **Directory paths, permissions, and policies** where access should be restricted.

Secrets can be provided from a secret management system or the deployment platform's secret injection mechanism. Avoid passing passwords directly on the command line, as they may appear in shell history or process listings. Scope secret access by application, environment, and service; avoid granting every CI account permission to read prod secrets.

### Illustrative Deployment Manifest Example

Here is the environment variables section for a production container; secret values are pulled from a pre-provisioned platform Secret:

~~~yaml
env:
  - name: SPRING_PROFILES_ACTIVE
    value: prod
  - name: LDAP_PROD_URL
    value: ldaps://directory.corp.example:636
  - name: LDAP_PROD_BASE_DN
    value: dc=corp,dc=example
  - name: LDAP_PROD_BIND_DN
    valueFrom:
      secretKeyRef:
        name: ldap-bind-credentials
        key: bind-dn
  - name: LDAP_PROD_BIND_PASSWORD
    valueFrom:
      secretKeyRef:
        name: ldap-bind-credentials
        key: password
~~~

This YAML snippet is **the `env` section of a Kubernetes container spec**, not a complete Deployment manifest. Domain names and DNs are examples only. Secrets must be created and permissioned according to platform procedures; never commit Secret manifests containing plaintext passwords to Git.

After rotating credentials, how the application picks up the new values depends on the secret delivery mechanism and connection pool: values injected via environment variables generally require a restart/rollout for the process to use the new credentials. Always include a post-rotation bind verification procedure.

## 6. Securing LDAP Connections in Production

LDAP security cannot be reduced to “the password is in an environment variable.” An unencrypted LDAP connection can expose bind credentials or entry contents in transit.

| Aspect | Dev | Test | Prod |
|---|---|---|---|
| Protocol | `ldap://` on local test loopback or TLS | Include tests for TLS and certificates | Prefer properly configured LDAPS or StartTLS |
| Server verification | Can use a dedicated test CA | Test both valid and invalid certificates | Verify certificate chain and hostname |
| Credentials | Dedicated local account | Dedicated test account | Least-privilege service account |
| Network restriction | Do not expose LDAP container to the Internet | Isolated test network | Allow traffic only from the application to the directory |
| Logging | May be more verbose while still masking sensitive data | Mask fixture info if needed | Never log passwords, raw entries, or secrets |

**LDAPS:** The URL starts with `ldaps://`, typically on port `636`, using TLS from the start of the connection. Java must trust the server's CA/certificate via an appropriate truststore and verify the server hostname. Never work around certificate errors by disabling TLS verification in production.

**StartTLS:** The initial connection uses `ldap://`, then performs a TLS upgrade operation before binding or transmitting sensitive data. Merely putting an `ldap://...` URL in `spring.ldap.urls` **does not automatically mean StartTLS is active**. If you choose StartTLS, the `ContextSource`/JNDI configuration must support it and guarantee the security upgrade ordering; you must test against fallback to an unencrypted connection.

**Truststore:** You can use a CA trusted by the JVM or configure an application-specific truststore. Deploy the CA properly, plan for certificate renewal, and do not hardcode keystore protection passwords in the repository. TLS configuration parameters can vary by JVM environment and directory vendor, so test the TLS handshake on the exact runtime used in prod.

**Least privilege:** If a service only searches for users, its bind account does not need delete or move entry permissions. If a service performs CRUD, restrict operations to a specific OU and separate administrative services from read-only services where architecturally appropriate.

## 7. Configuring Base DN, Schema, and Repositories by Environment

A common scenario: dev uses `dc=dev,dc=example` and prod uses `dc=corp,dc=example`, while both have an `ou=people` branch. When `spring.ldap.base` changes, the same repository can continue searching within the relative branch `ou=people`.

~~~java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findByUid(String uid);
}
~~~

Spring LDAP example using the filter builder to safely handle input values:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class PersonLookupService {
    private final LdapTemplate ldapTemplate;

    public PersonLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNames(String userInput) {
        LdapQuery ldapQuery = query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(userInput);

        return ldapTemplate.search(
                ldapQuery,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("cn").get()
        );
    }
}
~~~

Use the query/filter API instead of concatenating filter strings from user data to prevent LDAP injection. When using `@Entry(base = "ou=people")` or `query().base("ou=people")`, align **relative DNs** with the base configured on `ContextSource`; if you append the base DN a second time, queries may target an incorrect or nonexistent location.

**Not all differences can be solved with profiles:**

- If dev and prod use different `objectClass` values, mandatory attributes, or naming rules, you must design compatible mappings/schemas.
- If one environment uses `uid` as the RDN and another uses `cn`, entry creation and DN renaming operations must be handled specifically.
- If `@Entry` hardcodes `ou=people` while prod uses `ou=employees`, changing `spring.ldap.base` **will not automatically change `ou=people`**. Align the directory tree or design a way to select the branch/config for the application.
- If the prod account cannot read `mail` or `member` due to ACLs, the repository may return missing attributes even though the entry is valid.

Successful configuration separation also requires a consistent **LDAP data model contract** across environments, not just avoiding hardcoded URLs.

## 8. Testing: The Test Profile Must Be Truly Isolated

Three useful testing levels:

| Test Type | Real LDAP Connection? | Goal |
|---|---|---|
| Service unit test | Not required; mock repository/`LdapTemplate` | Business logic, input validation, exception handling |
| Integration test | Yes, dedicated test directory | Schema, DN, filter, bind, CRUD, repository, and mapping |
| Pre-production smoke test | Yes, staging/prod directory within approved permissions and scope | DNS, TLS, credentials, base DN, read permissions, and readiness |

**Integration tests must run with the test profile** against a server that can create fixture data and delete/reset it afterward:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.test.context.ActiveProfiles;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@SpringBootTest
@ActiveProfiles("test")
class DirectoryRepositoryIntegrationTest {

    @Autowired
    private LdapTemplate ldapTemplate;

    @Test
    void ldapTemplateIsConfigured() {
        assertNotNull(ldapTemplate);
    }
}
~~~

The test above **only verifies that the Spring context creates the bean**; it does not prove that the directory connection or CRUD behavior works. A meaningful integration test needs to actually call LDAP, verify entries at deterministic DNs, and clean up test data.

With Testcontainers or an embedded test directory, `LDAP_TEST_URL` can be supplied from the dynamically assigned host/port. If using `@DynamicPropertySource`, register `spring.ldap.urls`, `spring.ldap.base`, `spring.ldap.username`, and `spring.ldap.password` directly so the test harness overrides file configuration when the context initializes. Regardless of the mechanism, verify that **tests cannot point to production**, even if environment variables on a CI runner are misconfigured.

### LDAP Integration Test Checklist

1. Provision an isolated test directory with the right base DN and required OUs, such as `ou=people` and `ou=groups`.
2. Load the matching schema: `inetOrgPerson`, `groupOfNames`, or custom object classes used by the application.
3. Load fixtures with consistent DNs, `objectClass`, `cn`, `sn`, and `uid`.
4. Verify that the repository/`LdapTemplate` finds the right entries and returns the expected mapped values.
5. Test Create, Update, Delete, and rename/move within the permissions and capabilities of the test server.
6. Test LDAP filters with special characters, missing required attributes, and error responses from the server.
7. Clean up data, stop the test directory, and ensure test runs do not share state.

When you need to validate TLS, access control, password policies, or Active Directory–specific schemas, a simple embedded directory may not emulate them accurately. Supplement with tests in a production-like environment using appropriate permissions and scope.

## 9. Deployment Pipeline from CI to Production

A deployment flow can be structured as follows:

~~~mermaid
flowchart TD
    A["Build application once"] --> B["Unit tests"]
    B --> C["Integration tests with dedicated LDAP"]
    C --> D{"Pass?"}
    D -->|No| E["Stop pipeline and inspect errors"]
    D -->|Yes| F["Create immutable artifact"]
    F --> G["Deploy staging with dedicated secrets"]
    G --> H["Verify TLS, bind, base DN, ACLs"]
    H --> I{"Meets release criteria?"}
    I -->|No| E
    I -->|Yes| J["Deploy production with the same artifact"]
    J --> K["Read-only smoke test and monitoring"]
~~~

To avoid “works on my machine, fails in production,” check each stage:

**Before packaging:** Spring Data LDAP/Spring LDAP dependencies and Spring Boot versions match, no `.env` files with secrets are committed, no production LDAP info is baked into the image, and no tests can delete real data.

**When supplying configuration:** endpoint, port, base DN, bind DN, secret, truststore, TLS policy, and OUs come from the right environment. Ensure network policies allow the service to reach the correct directory.

**At startup:** the application picks up the expected active profile; required config variables exist; URL/hostname values are validated against deployment policy. If TLS is required, detect and reject un-upgraded `ldap://` configurations without StartTLS.

**After deployment:** use a safe read operation on an agreed-upon test entry/branch to confirm bind, read permissions, and mapping; monitor connection/timeout errors, `noSuchObject` errors, ACL errors, and certificate errors. Only execute writes when needed and within an authorized test scope.

### LDAP Connectivity Check Command

A read-only example using `ldapsearch` (assuming the server supports simple bind over LDAPS, the base entry exists, and read permissions allow it):

~~~bash
ldapsearch -LLL -x \
  -H ldaps://directory.corp.example:636 \
  -D "uid=svc-app,ou=services,dc=corp,dc=example" \
  -W \
  -b "dc=corp,dc=example" \
  -s base "(objectClass=*)" dn
~~~

`-W` prompts interactively for the password, avoiding placing the password in the command itself. The CA must be trusted by the LDAP tool. This is a manual diagnostic command, not a way to store application passwords. Some directories block reading the root/base or use a different bind mechanism; adjust the target check according to your policy.

## 10. Timeouts, Availability, and Monitoring

Profile separation is not enough if the application can hang indefinitely when the directory has an outage. For production, define:

- **Connect timeout**: time limit for establishing a network connection to the LDAP server.
- **Read/operation timeout**: time limit for waiting on a query or operation response.
- **Connection pooling**: select a connection reuse strategy and verify compatibility with TLS/StartTLS, authentication policies, and the LDAP vendor.
- **Bounded retries**: retry only contextually safe transient errors; never automatically retry Add/Delete/ModifyDN indefinitely, because the operation may have succeeded even though the client lost the response.
- **Health/readiness**: an application can be alive (liveness) yet not ready (readiness) if it cannot reach the directory required for critical business flows.
- **Error observability**: track failure rates, timeouts, and query latency; mask or hash sensitive identifiers in logs.

Timeouts in Spring LDAP are typically configured via JNDI/provider properties (for example, `com.sun.jndi.ldap.connect.timeout` and `com.sun.jndi.ldap.read.timeout`, in milliseconds for the standard JNDI LDAP provider). **Do not invent imaginary Spring Boot keys** like `spring.ldap.connect-timeout` if your version does not define them; configure `ContextSource` using the library's actual API or supported JNDI mechanisms.

Timeout and retry policies may differ across dev, test, and prod, but in all cases avoid swallowing errors silently and never expose credentials in error messages or metrics. If a health check writes data to test write permissions, use only a dedicated authorized test entry and clean it up afterward.

## 11. Common Configuration Failure Scenarios

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Works in dev, cannot connect in prod | Different URL/port or network policy | DNS, TCP connectivity, firewall, endpoint |
| TLS handshake fails in prod | CA/truststore, expired certificate, or hostname mismatch | Certificate chain, DNS name, JVM TLS config |
| Bind fails | Wrong/expired secret, wrong bind DN, locked account | Check secret source and account status |
| Query returns empty in prod | Different base DN, OU, filter, scope, or read permissions vs. dev | Query the exact branch using the service account |
| Create fails with `objectClassViolation` | Different schema or MUST attributes | Inspect actual schema, check `objectClass` and fields |
| Some attributes are missing | ACL hides values, or different schema/mapping | Per-attribute read permissions, `@Attribute` |
| Tests hit the wrong directory | Profile or environment variable overridden | Print **non-sensitive** active profile/host info, inspect env injection |
| Password rotated but app still fails to bind | Old credentials still cached in process/connection pool | Check rollout, pool, secret injection, and rotation |
| App starts cleanly but first request fails | LDAP connection happens lazily on first query | Read-only smoke test or readiness check |
| `rename` succeeds but repository cannot find entry | DN moved outside the current search base | Check new DN, `@Entry(base)`, and search base |

### Design Mistakes to Avoid

**Combining all three environments into one file with custom Java conditionals.** Spring Boot profiles and configuration sources already manage loading order. Only write custom configuration selection logic if there is a clear business requirement, and strictly validate all inputs.

**Putting production defaults in the dev file or vice versa.** When an env var is missing, the application could accidentally point to an unintended directory. Production URLs and passwords should be mandatory and validated.

**Using real user data in tests.** Tests with `save`, `delete`, and `rename` operations must use an isolated directory/fixture; accidentally running tests with the prod profile can corrupt data.

**Disabling TLS checks just to make the app “work.”** The proper fix is installing the CA/truststore and verifying the hostname; bypassing certificate checks hides misconfigurations and creates a server spoofing risk.

**Assuming repositories behave identically just because they share the same Java entity.** The actual directory's object classes, attribute types, naming rules, ACLs, and data determine whether CRUD operations succeed.

## 12. Release Checklist Template

Below is a checklist you can use when reviewing a deployment:

| Item | Verification Question |
|---|---|
| **Profile** | Is `SPRING_PROFILES_ACTIVE=prod` explicitly supplied? |
| **Endpoint** | Do the LDAP URL, port, and DNS point to the right production system? |
| **Base DN** | Do the base and OUs match the prod directory? |
| **Credentials** | Do secrets come from a secret manager, with proper permissions and valid lifetime? |
| **TLS** | Is the connection encrypted and the server verified with a valid CA/hostname? |
| **Schema** | Are the objectClasses, attribute types, and MUST/MAY attributes used by the app available? |
| **ACL** | Does the service account have only the necessary read/write permissions? |
| **Test** | Do integration tests run against an isolated LDAP, never touching prod? |
| **Network** | Do firewall/network policies open only the required traffic flows? |
| **Observability** | Are errors and timeouts measured without logging secrets or full personal details? |
| **Recovery** | Is there a plan if the endpoint fails, secret rotation fails, or a deployment needs rollback? |
| **Verification** | Have post-deploy connectivity and non-destructive read checks been executed? |

This checklist can be automated as steps in CI/CD, provided secrets and DNs containing personal information are not printed to build logs.

## 13. Hands-On Exercise

**Scenario:** An employee management application reads and updates `inetOrgPerson` entries via `LdapRepository`. The team has one LDAP container on a laptop, a separate LDAP container in CI, and a managed directory in production.

Perform the following:

1. Create the `application.yml`, `application-dev.yml`, `application-test.yml`, and `application-prod.yml` structure matching the examples.
2. Configure `@Entry(base = "ou=people")` and `spring.ldap.base` so the repository queries the right branch in each environment.
3. Run the application with `dev` and an LDAP container holding dummy data; verify reading entries succeeds.
4. Run an integration test with `@ActiveProfiles("test")`, create a test entry, look it up via the repository, and then delete the test entry.
5. Intentionally omit the `LDAP_TEST_URL` variable: ensure the test fails clearly rather than falling back to dev or prod.
6. Define the production requirements: TLS URL, trusted CA, least-privilege service account, secret injection, timeouts, and a read-only smoke test.
7. Simulate one wrong base DN case and one untrusted certificate case; record the observed errors and how to fix them with proper configuration.

**Completion criteria:** The same application artifact runs with three distinct configuration sets; no production credentials exist in code or the repository; tests genuinely use an isolated directory; CRUD operations occur only within authorized branches.

## 14. Summary and References

Separating dev, test, and production configuration lets the same Spring Data LDAP application connect to the right directory, using the proper base DN, bind account, and TLS policy for each environment. Profiles select the configuration set, while secret managers, ACLs, network policies, integration tests, and operational observability serve as additional layers of protection and verification.

**Remember three core points:**

- **Dev:** use dummy data, an easily resettable environment, and no production secrets.
- **Test:** use an isolated LDAP instance, testing schema, filters, mapping, CRUD, and realistic error conditions.
- **Prod:** inject configuration and secrets from the deployment environment, enforce TLS and least privilege, monitor connections, and maintain a recovery procedure.

Reference documentation for version-specific details:

- [Spring Boot Reference — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): configuration sources, placeholders, and precedence order.
- [Spring Boot Reference — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html): activating profiles and environment-specific configuration documents.
- [Spring Boot Reference — LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap): configuring LDAP via Spring Boot.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, DNs, and connection security.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): LDAP entity mapping and repositories.
- [RFC 4511 — Lightweight Directory Access Protocol](https://www.rfc-editor.org/rfc/rfc4511): LDAP operations and connection/protocol semantics.
