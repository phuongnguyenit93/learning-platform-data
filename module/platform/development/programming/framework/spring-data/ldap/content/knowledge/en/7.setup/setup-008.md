# Verifying Connectivity with a Simple Lookup Query

After adding the Spring Data LDAP dependency and configuring the directory address, a Spring Boot application may start cleanly yet **still fail to reach LDAP**. A successful startup alone does not prove that DNS, TCP/TLS, bind credentials, base DN, search permissions, and schemas are all right. A practical check is to run a small read query against a **known entry**, request a few required attributes, and verify the actual result.

For example, an organization's directory has the branch `ou=people,dc=example,dc=org` and entry `uid=lan`. We will configure `LdapContextSource` via Spring Boot, inject `LdapTemplate`, run a search by `uid`, read `uid`/`cn`/`mail`, and analyze common failures. A successful query confirms the application has cleared the connection, authentication, and search steps needed for that operation.

This lesson belongs to the **Setup** chapter of the `SPRING_DATA_LDAP` module. The module teaches accessing LDAP directory services with Spring Data LDAP via repositories and mapping hierarchical entries to Java objects; learners cover DNs, `objectClass`, schemas, repository/`LdapTemplate` queries, CRUD, safe filters, connection security, and directory testing. This lesson focuses on the first smoke-test step: **verifying connectivity with a simple lookup query**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Prepare the URL, base DN, bind DN, and credentials needed to connect to a directory.
- Add the `spring-boot-starter-data-ldap` dependency and use Spring Boot's auto-configured beans.
- Distinguish full DNs from relative DNs based on `spring.ldap.base`.
- Configure LDAPS connectivity, trust material, and basic JNDI timeouts.
- Inject `LdapTemplate` and execute a small search using `LdapQueryBuilder`.
- Use `lookup` when an entry's exact DN is already known.
- Distinguish a successful empty search from connection, bind, base DN, or ACL errors.
- Interpret common Spring LDAP exceptions and LDAP result codes.
- Use `ldapsearch` to test independently of the Java application.
- Write an integration test with an embedded LDAP server to verify queries, mappings, and configuration.
- Integrate LDAP checks into readiness probes appropriately, without turning dependency errors into liveness failures.

## 2. What Should a Lookup Query Verify?

A simple read query validates multiple components in one flow:

```mermaid
flowchart TD
    A["Spring Boot Application"] --> B["Read spring.ldap.*"]
    B --> C["Create LdapContextSource"]
    C --> D["Open TCP / TLS to LDAP"]
    D --> E["Bind with service account"]
    E --> F["Search base + scope + filter"]
    F --> G["LDAP server checks ACL and schema"]
    G --> H["Return SearchResultEntry"]
    H --> I["LdapTemplate maps Attributes"]
    I --> J["Application receives PersonSummary"]
```

If the query returns the expected entry and attributes, you have verified the **end-to-end runtime path** from the application to the directory for that operation.

| Component | What Needs Verification |
|---|---|
| DNS/hostname | LDAP server hostname resolves. |
| TCP/port | A connection can be opened to the LDAP/LDAPS port. |
| TLS | Certificate chain and hostname are verified when using LDAPS. |
| Bind identity | The service account is accepted by the LDAP server. |
| Base DN | The search branch exists in the right reference frame. |
| Scope/filter | The query targets the intended entry in the tree. |
| ACL | The bind account is permitted to search and read required attributes. |
| Mapping | JNDI attributes convert properly into Java objects. |

**Opening a TCP socket alone does not mean LDAP bind succeeded.** Conversely, seeing the application start does not prove an LDAP request has ever executed. A successful read query is a far more meaningful smoke test than just probing a port.

## 3. Preparing Connection Details Before Writing Code

Before configuring the app, obtain the following from directory administrators or your deployment environment:

| Detail | Example | Notes |
|---|---|---|
| LDAP URL | `ldaps://ldap.example.org:636` | Pick the right hostname, port, and protocol. |
| Base DN | `dc=example,dc=org` | Relative root under which the application operates. |
| Bind DN | `uid=svc-reader,ou=service-accounts,dc=example,dc=org` | Full DN of the service account. |
| Password | Loaded from secret manager | Never store in Git or logs. |
| Search base | `ou=people` | Branch to search, relative to configured base. |
| Probe UID | `lan` | A test entry known to exist. |
| Attributes | `uid`, `cn`, `mail` | Request only the fields actually needed. |
| TLS trust | CA/truststore or SSL bundle | Must verify the server certificate. |

In this lesson, we use the directory tree:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
└── ou=service-accounts
    └── uid=svc-reader
```

Lan's entry:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

The service account DN in configuration is the **full DN from the directory root**. This is an important point: even when `spring.ldap.base` is configured, a DN-formatted bind username still needs the full DN in the LDAP tree.

### 3.1. Choosing a Least-Privilege Service Account

To run the verification query, the service account only needs permissions matching the operation:

- Bind to the directory.
- Search within the `ou=people` branch.
- Read `uid` and `cn`.
- Read `mail` if the application requires that attribute.

Never use a directory admin account just to test connectivity. If the account is read-only, the smoke test succeeds for searches without proving write permissions. CRUD permissions must be tested separately according to business requirements.

## 4. Adding the Spring Data LDAP Dependency

With Spring Boot, the simplest approach is to add the starter:

### Maven

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
```

### Gradle

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
```

Let Spring Boot dependency management select versions compatible with the Boot BOM. Never mix an arbitrary Spring LDAP or Spring Data LDAP version into a Boot application without checking compatibility.

The starter brings in Spring Data LDAP and Spring LDAP abstractions. With proper LDAP configuration, Boot can auto-configure `LdapContextSource` and `LdapTemplate` so they can be injected like any other Spring bean.

If you use `spring-ldap-core` directly without the starter, you may have to configure the context source, template, and repository infrastructure manually. For this setup lesson, using the starter keeps focus on configuration and querying.

## 5. Configuring LDAP in application.yml

Real-environment configuration example:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-reader,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
    base-environment:
      "[com.sun.jndi.ldap.connect.timeout]": "2000"
      "[com.sun.jndi.ldap.read.timeout]": "3000"
```

Explanation:

- `urls`: LDAP server address. The example uses LDAPS on port 636.
- `base`: naming context against which relative DNs in Spring LDAP operations are resolved.
- `username`: bind principal; if using a DN, supply the **full DN from the root**.
- `password`: secret supplied from the environment, not hardcoded.
- `connect.timeout`: maximum time to establish the connection, in milliseconds for the JNDI LDAP provider.
- `read.timeout`: maximum time to wait for an LDAP response, in milliseconds for the JNDI LDAP provider.

These timeout values are initial examples. Choose values suited to your network, LDAP server, SLA, and actual query duration. Do not set timeouts to 0 if your goal is to avoid indefinite waits under the JNDI provider's semantics.

### 5.1. Why Use a Full DN for username?

With `base: dc=example,dc=org`, Lan's relative DN in code can be written as:

```text
uid=lan,ou=people
```

Yet the service account's bind DN remains:

```text
uid=svc-reader,ou=service-accounts,dc=example,dc=org
```

`ContextSource.base` simplifies DNs used inside operations; it does not turn the bind principal into a relative DN. Keep these two concepts distinct to avoid authentication failures.

### 5.2. Configuring LDAPS and Trust Material

In Spring Boot versions supporting LDAP SSL bundles, you can reference a bundle:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    ssl:
      bundle: ldap-client
```

The dotted property name is `spring.ldap.ssl.bundle`. The SSL bundle must be defined in the application's SSL configuration with matching trust material. Another option is using the JVM's default truststore if the LDAP server's CA is already trusted.

The `spring.ldap.ssl.*` properties apply to the Boot-auto-configured `LdapContextSource`. If you define a custom `LdapContextSource`, you must configure SSL on that bean yourself. LDAPS and StartTLS are two distinct ways to establish TLS; an SSL bundle used for `ldaps://` connections does not automatically configure StartTLS.

**Never disable certificate validation to fix handshake errors.** Check the certificate hostname, CA chain, certificate expiration, and JVM/bundle truststore.

### 5.3. Supplying Secrets from the Environment

PowerShell example for a single terminal session:

```powershell
$env:LDAP_BIND_PASSWORD = "secret-from-vault"
./mvnw spring-boot:run
```

This only illustrates passing an environment variable in the current session. In real deployments, fetch secrets from a secret manager/Kubernetes Secret or your organization's credential system. Never commit real values to `application.yml`, never leave passwords in command history, and never log environment variables.

## 6. Base DN in Spring LDAP Is the Frame of Reference

When configuring:

```yaml
spring:
  ldap:
    base: dc=example,dc=org
```

DNs passed into Spring LDAP operations are normally interpreted relative to this base.

| Value in Code | Actual Targeted DN |
|---|---|
| `ou=people` | `ou=people,dc=example,dc=org` |
| `uid=lan,ou=people` | `uid=lan,ou=people,dc=example,dc=org` |
| `ou=service-accounts` | `ou=service-accounts,dc=example,dc=org` |

If you configure `base` and also pass the full DN repeatedly, requests may target the wrong name or a different naming context depending on how the API handles DNs. In the example code, we use `ou=people` as the search base and `uid=lan,ou=people` as the relative DN for lookup.

**Not every DN in every context can be shortened.** Reference values such as `member` on `groupOfNames` normally require a full DN. This lesson uses relative DNs only for operations where `ContextSource` manages the base.

## 7. Writing a Small DTO to Receive Results

We only need three attributes for the smoke test:

```java
public record PersonSummary(
    String uid,
    String commonName,
    String email
) {}
```

`PersonSummary` is an application DTO, not an LDAP entity. It does not need `@Entry` or `@Id` because we are using `LdapTemplate` and `AttributesMapper` to map results directly.

In a project not yet using Java records, replace it with a regular class containing a constructor, fields, and getters. The examples in this lesson use Java 17+ as the standard baseline for modern Spring Boot releases.

## 8. Smoke-Test Query with LdapTemplate and LdapQueryBuilder

Create the service:

```java
import java.util.List;

import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class PersonDirectoryReader {

    private final LdapTemplate ldapTemplate;

    public PersonDirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> findByUid(String uid) {
        validateUid(uid);

        LdapQuery ldapQuery = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid", "cn", "mail")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

        return ldapTemplate.search(
            ldapQuery,
            (AttributesMapper<PersonSummary>) attributes ->
                new PersonSummary(
                    required(attributes, "uid"),
                    required(attributes, "cn"),
                    optional(attributes, "mail")
                )
        );
    }

    private static String required(
            Attributes attributes, String name)
            throws NamingException {

        String value = optional(attributes, name);
        if (value == null) {
            throw new NamingException(
                "Required LDAP result attribute is missing: " + name
            );
        }
        return value;
    }

    private static String optional(
            Attributes attributes, String name)
            throws NamingException {

        Attribute attribute = attributes.get(name);

        if (attribute == null || attribute.size() == 0) {
            return null;
        }

        Object value = attribute.get();
        return value == null ? null : value.toString();
    }

    private static void validateUid(String uid) {
        if (uid == null || uid.isBlank() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }
    }
}
```

Walking through each part:

1. `base("ou=people")` scopes the search to the people branch, relative to `spring.ldap.base`.
2. `searchScope(SearchScope.SUBTREE)` allows finding child entries within the branch.
3. `attributes("uid", "cn", "mail")` requests only the attributes needed by the DTO.
4. `objectClass=inetOrgPerson` restricts the entry type to person entries.
5. `uid` is passed through `LdapQueryBuilder` to build an equality filter without manual string concatenation.
6. `AttributesMapper` transforms JNDI results into `PersonSummary`.
7. `mail` is treated as optional so the mapper permits `null`; `uid` and `cn` are treated as required in this example.

This is a synchronous LDAP search. It executes a real network operation when `findByUid` is invoked.

### 8.1. Why Not Concatenate Filter Strings?

Do not write:

```java
// Unsafe if uid comes from a request.
String filter = "(&(objectClass=inetOrgPerson)(uid=" + uid + "))";
```

Special characters like `*`, `(`, `)`, and backslash can alter filter structure if not encoded. `LdapQueryBuilder` encodes assertion values via Spring LDAP's filter API, preventing LDAP injection from raw string concatenation.

The `uid` validation in the example is a basic domain check. If your system permits valid special characters inside UIDs, rely on the builder to encode them safely instead of stripping characters with an ad-hoc regex.

### 8.2. Running the Query and Checking Results

A test runner component:

```java
import java.util.List;

import org.springframework.boot.CommandLineRunner;
import org.springframework.stereotype.Component;

@Component
public class LdapSmokeTestRunner implements CommandLineRunner {

    private final PersonDirectoryReader directoryReader;

    public LdapSmokeTestRunner(PersonDirectoryReader directoryReader) {
        this.directoryReader = directoryReader;
    }

    @Override
    public void run(String... args) {
        List<PersonSummary> matches =
            directoryReader.findByUid("lan");

        if (matches.size() != 1) {
            throw new IllegalStateException(
                "LDAP smoke test expected exactly one known entry"
            );
        }

        PersonSummary person = matches.get(0);

        if (!"lan".equals(person.uid())) {
            throw new IllegalStateException(
                "LDAP smoke test returned an unexpected uid"
            );
        }

        System.out.println(
            "LDAP smoke test succeeded for uid=" + person.uid()
        );
    }
}
```

This provides **fail-fast startup** when the directory is a mandatory dependency and the probe entry must exist. Never print email addresses or full LDAP attributes to logs just to prove connectivity.

If LDAP may be temporarily unavailable during app startup, do not default to using a runner as a startup gate. Move the check to a readiness/health policy so the orchestrator stops routing traffic while the directory is unreachable.

## 9. Exact DN Lookup When the Entry Name Is Known

`search` fits when querying by an attribute such as `uid` inside a branch. When you already know the exact DN, you can use `LdapTemplate.lookup`.

Relative DN example:

```text
uid=lan,ou=people
```

Code:

```java
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class PersonLookup {

    private final LdapTemplate ldapTemplate;

    public PersonLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public PersonSummary findKnownEntry() {
        return ldapTemplate.lookup(
            "uid=lan,ou=people",
            new String[] {"uid", "cn", "mail"},
            (AttributesMapper<PersonSummary>) attributes ->
                new PersonSummary(
                    value(attributes, "uid"),
                    value(attributes, "cn"),
                    value(attributes, "mail")
                )
        );
    }

    private static String value(
            Attributes attributes, String name)
            throws NamingException {

        Attribute attribute = attributes.get(name);
        if (attribute == null || attribute.size() == 0) {
            return null;
        }

        Object value = attribute.get();
        return value == null ? null : value.toString();
    }
}
```

`lookup` reads **one specific DN**. If the entry does not exist, Spring LDAP typically throws `NameNotFoundException` instead of returning an empty list.

| API | When to Use | Typical Not-Found Outcome |
|---|---|---|
| `LdapTemplate.search(query, mapper)` | Filter-based search within base/scope | Empty `List` when search completes with no matching entries |
| `LdapTemplate.lookup(dn, mapper)` | Read one exact entry by DN | `NameNotFoundException` when DN is not found |
| `LdapRepository.findById(dn)` | Read ODM entity by ID/DN | `Optional.empty()` per repository contract |

Do not use `lookup` to find a person by a non-DN attribute. Do not run a broad directory-wide `search` when you already know the exact DN.

## 10. Using a Spring Data LDAP Repository

When the application already has an ODM entity, you can verify connectivity via a repository instead of writing a manual mapper.

Illustrative entity:

```java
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
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    public PersonEntry() {
    }

    public Name getDn() {
        return dn;
    }

    public String getUid() {
        return uid;
    }

    public String getCommonName() {
        return commonName;
    }

    public String getSurname() {
        return surname;
    }

    public String getEmail() {
        return email;
    }
}
```

Repository:

```java
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {
}
```

When you already have the relative DN:

```java
import java.util.Optional;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

import org.springframework.ldap.support.LdapNameBuilder;

LdapName dn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "lan")
    .build();

Optional<PersonEntry> person = personRepository.findById(dn);
```

Verify the RDN order of the constructed DN against the actual directory tree and test it on the server. In applications with multiple OUs or complex DN rules, use the builder and test DNs rather than manual string concatenation.

Spring Boot scans repositories/entities in default auto-configuration packages. If repositories sit outside that scan scope, configure `@EnableLdapRepositories` and entity scanning for the right packages.

**Pick one approach for the initial smoke test:** `LdapTemplate` makes base/filter/attributes explicit; a repository works well when you also want to verify ODM mapping and repository configuration. You can use both in the same application without creating unnecessary extra source beans.

## 11. Interpreting Results Correctly: An Empty List Is Not a Connection Error

Suppose `findByUid("unknown")` returns an empty list:

```java
List<PersonSummary> matches =
    directoryReader.findByUid("unknown");

System.out.println(matches.isEmpty()); // true
```

This normally means the search completed successfully, but no entry matched the filter within the chosen base/scope. It **does not mean** the server is unreachable.

| Result | Interpretation |
|---|---|
| One Lan entry with matching attributes | Connection, bind, search, and mapping all worked for this operation. |
| Search succeeded with an empty list | No matching entry; check UID, base, scope, and filter. |
| `NameNotFoundException` | Lookup DN or search base not found for the server/principal. |
| `AuthenticationException` | Bind credentials or authentication mechanism rejected. |
| `CommunicationException` | Network, socket, or transport failure. |
| `NoPermissionException` | Directory denied permission for the operation. |
| `PartialResultException` | Possible referral/partial result issue depending on server and config. |

An empty search means "not found" only when base, scope, filter, and permissions are already verified. If ACLs hide entries from the bind account, results may not reflect the entire directory state.

## 12. Common Errors During the First Query

### 12.1. Connection Refused or Timeout

Common symptoms:

- `CommunicationException`.
- Root cause is `ConnectException` or `SocketTimeoutException`.
- Logs indicate unable to open socket or timed out waiting for a response.

Check:

1. Is the LDAP hostname right?
2. Does port 389/636 match the protocol?
3. Do firewalls, routing, VPNs, and security groups allow the connection?
4. Is the LDAP server listening?
5. Are connect/read timeouts appropriate?
6. Which container/network namespace is the application running in?

Do not assume invalid bind credentials from a TCP error.

### 12.2. TLS Handshake or Certificate Validation Errors

Symptoms may include `SSLHandshakeException`, `CertificateException`, or hostname verification failures.

Check:

- Does the `ldaps://` URL use the right port?
- Is the certificate unexpired with a matching SAN for the hostname?
- Does the truststore/SSL bundle include the CA chain?
- Is the application hitting the wrong endpoint through a proxy/load balancer?
- Are you using StartTLS while configuring an SSL bundle meant for LDAPS, or vice versa?

Never fix this by disabling certificate verification. Configure proper trust material for the target environment.

### 12.3. AuthenticationException / LDAP Result Code 49

This is typically a bind failure. Check:

- Is the Bind DN a full DN?
- Did the password from secrets match the target environment?
- Is the account locked, expired, or requiring a different SASL mechanism?
- Does the server require binding over TLS?
- Are there stray special characters or trailing whitespace in the secret?

Never log passwords while debugging. If verification is needed, use a test secret in an authorized environment.

### 12.4. NameNotFoundException / noSuchObject (32)

Possible causes:

- `spring.ldap.base` is wrong.
- Search base `ou=people` does not exist under the naming context.
- Lookup DN is missing an RDN or has the wrong order.
- Base DN was appended twice.
- Application is connected to the wrong directory/replica.
- ACLs/server are hiding the entry.

Distinguish a missing search base from a non-matching filter. Spring LDAP should not be configured to swallow missing-base errors if the application needs accurate diagnostics.

### 12.5. Empty Search Despite No Exception

Check in order:

1. Is the UID in the query right?
2. Does the filter use the actual LDAP attribute (e.g., `uid` rather than `username`)?
3. Does `objectClass` match the schema/entry?
4. Do the base DN and scope cover the entry?
5. Does the bind account have search/read permissions?
6. Were the needed attributes requested in the query?
7. Are you querying the right server and replica?

Never catch all exceptions and return an empty list. Doing so disguises an LDAP outage as "person not found."

### 12.6. NoPermissionException / insufficientAccessRights (50)

A successful bind does not mean every operation is permitted. ACLs may allow searching yet forbid reading `mail`, or allow reading an entry while hiding a specific attribute. Verify the service account's permissions on the target OU and attributes.

## 13. Independent Verification with ldapsearch

If the OpenLDAP client is installed, `ldapsearch` is a helpful external baseline outside Java.

Example searching for Lan:

```bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D 'uid=svc-reader,ou=service-accounts,dc=example,dc=org' \
  -W \
  -b 'dc=example,dc=org' \
  -s sub \
  '(&(objectClass=inetOrgPerson)(uid=lan))' \
  uid cn mail
```

Explanation:

- `-x` uses simple authentication.
- `-H` specifies the LDAP URL.
- `-D` is the full bind DN.
- `-W` prompts interactively for the password.
- `-b` is the full search base.
- `-s sub` searches the subtree.
- The filter restricts entries by objectClass and uid.
- The trailing attributes specify which fields to return.

Never pass a password inline after `-w` in a shell command, as it can leak in process lists or shell history. Use `-W` or your environment's secure secret mechanism.

If the CLI and Spring return different results, compare the **exact endpoint, bind identity, base DN, scope, filter, attribute selection, and timing**. In Spring, the base is usually relative to `spring.ldap.base`; in the `ldapsearch` command above, the base is the full DN.

## 14. Should a Startup Smoke Test Fail Application Startup?

Two common strategies exist:

### 14.1. Fail-Fast When LDAP Is a Mandatory Dependency

If the application cannot serve any core functionality when LDAP is unavailable, run a known query at startup. If it fails, the application refuses to report ready.

Pros:

- Catches wrong URLs, secrets, TLS, or base DNs immediately at deploy time.
- Avoids accepting business requests only to fail because the directory is down.
- Surfaces errors clearly in deployment pipelines and startup diagnostics.

Risks:

- Brief LDAP maintenance can prevent new instances from starting.
- If the probe entry is deleted or renamed, startup fails even though the LDAP server is healthy.
- The probe must use bounded timeouts and an appropriate account.

Choose fail-fast only when it is an explicit operational policy.

### 14.2. Readiness Checks When LDAP May Be Temporarily Interrupted

If the application can start without LDAP yet is not ready to serve LDAP-dependent features, use readiness to control traffic. Once LDAP recovers and the probe passes, the instance returns to ready.

Distinction:

| Probe | Purpose | When LDAP Is Down |
|---|---|---|
| **Liveness** | Is the JVM/app process still alive? | Usually should not fail solely because LDAP is down; avoid restart loops. |
| **Readiness** | Does the instance have all dependencies to serve traffic? | Can report DOWN/REFUSING_TRAFFIC if LDAP is a required dependency. |
| **Startup** | Has the application finished initializing? | Follow startup policy; does not replace ongoing readiness checks. |

With Spring Boot Actuator, you can implement a custom health contributor executing a small LDAP query. Because `LdapTemplate` is blocking, execute the health check appropriately so it does not block the event loop if health endpoints run on WebFlux.

**Do not run heavy queries or scan an entire OU on every health check.** Choose a stable entry/OU, minimal attributes, short timeout, and sensible frequency.

## 15. Testing with Spring Boot's Embedded LDAP

Spring Boot supports an in-memory UnboundID embedded LDAP server for testing. This lets you test queries and mappings without depending on a live directory.

Add the test dependency:

```xml
<dependency>
    <groupId>com.unboundid</groupId>
    <artifactId>unboundid-ldapsdk</artifactId>
    <scope>test</scope>
</dependency>
```

Use a version compatible with your project's Spring Boot dependency management. If the BOM does not manage this artifact, declare a version compatible with your JDK and Boot release.

### 15.1. Configuring application-test.yml

```yaml
spring:
  ldap:
    base: dc=example,dc=org
    embedded:
      base-dn: dc=example,dc=org
      ldif: classpath:test-data.ldif
```

The embedded server may bind to a random port by default. When embedded LDAP is active, client URLs/credentials come from the embedded server config; do not assume production `spring.ldap.urls` or `spring.ldap.username/password` govern the embedded endpoint. Other properties like `base` and `base-environment` may still apply per Boot docs.

The example above focuses on querying a fixture. If you also want to test service-account binding, configure the client with `spring.ldap.embedded.credential.username` and `spring.ldap.embedded.credential.password`, and add the corresponding service account entry (with test credentials) to the LDIF. In embedded mode, those two credential properties override `spring.ldap.username/password`; never put production credentials in tests.

Create `src/test/resources/test-data.ldif`:

```ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org

dn: uid=minh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: minh
cn: Minh Tran
sn: Tran
mail: minh@example.org
```

This is a test fixture. If the embedded server already creates the configured base DN automatically, do not duplicate the base entry. If schema validation rejects the LDIF, check objectClasses and required attributes instead of disabling validation arbitrarily.

### 15.2. JUnit 5 Integration Test

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.test.context.ActiveProfiles;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@SpringBootTest
@ActiveProfiles("test")
class PersonDirectoryReaderIT {

    @Autowired
    private LdapTemplate ldapTemplate;

    @Test
    void canSearchKnownPerson() {
        LdapQuery q = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid", "cn", "mail")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is("lan");

        List<PersonSummary> results = ldapTemplate.search(
            q,
            (AttributesMapper<PersonSummary>) attrs ->
                new PersonSummary(
                    attrs.get("uid").get().toString(),
                    attrs.get("cn").get().toString(),
                    attrs.get("mail").get().toString()
                )
        );

        assertThat(results).containsExactly(
            new PersonSummary(
                "lan", "Lan Nguyen", "lan@example.org"
            )
        );
    }

    @Test
    void successfulSearchCanReturnNoMatches() {
        LdapQuery q = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is("unknown");

        List<String> results = ldapTemplate.search(
            q,
            (AttributesMapper<String>) attrs ->
                attrs.get("uid").get().toString()
        );

        assertThat(results).isEmpty();
    }
}
```

The first test verifies a known entry and expected attributes. The second test verifies that a valid search can return an empty list when no UID matches. Never conflate those two states with connection exceptions.

### 15.3. When Testing Bind Credentials Is Needed

Default embedded tests may not reproduce a production directory's bind/ACL policies. If you need to verify simple bind, configure dedicated test credentials, add the matching service account entry in the fixture, and test against an embedded server or container with matching security settings.

To verify **real permissions on a production-like LDAP**, run integration tests in an authorized directory environment using a test account with real ACLs. An embedded server does not automatically guarantee identical ACL, referral, TLS, or extended schema behavior to your organization's server.

## 16. Distinguishing a Smoke Test from Full Testing

A small lookup query is only the first step:

| Check Type | Question Answered |
|---|---|
| TCP connect | Can a socket open to host/port? |
| TLS handshake | Are the certificate and secure channel valid? |
| LDAP bind | Are the principal/credentials accepted? |
| Simple search | Can a specific base/filter be searched? |
| Attribute read | Does the account have permission to read needed attributes? |
| Repository test | Are ODM, `@Entry`, `@Id`, `@Attribute`, and repository wiring right? |
| CRUD integration | Are create/modify/delete permitted and does the schema accept the data? |
| Security test | Do ACLs, TLS, referrals, and identity policies match requirements? |
| Load test | Do pooling, timeouts, and the server sustain target load? |

**A smoke test does not replace CRUD integration tests or security tests.** It only catches configuration mistakes and verifies the basic read path early.

## 17. Notes When Bringing Queries into a Real Application

- Search only within the required base DN; avoid directory-wide subtree searches when unnecessary.
- Request only required attributes; never fetch full entries for a health check.
- Use filter builders/parameter encoding; never concatenate filter strings from input.
- Never accept an arbitrary client-supplied DN as a search base; choose the base from configuration or a verified tenant.
- Never log passwords, access tokens, or full employee records.
- Set JNDI connect/read timeouts; avoid requests holding threads indefinitely if the LDAP server hangs.
- Use a least-privilege service account.
- Use LDAPS or StartTLS with certificate verification; never disable hostname checking.
- Avoid probes with side effects; smoke tests should be read-only operations.
- Never create real OUs or entries just to "check if connectivity works."
- Never turn every exception into an empty list or 404.
- With multiple replicas, check the target endpoint and account for potential replication lag.
- If using referrals, verify client referral handling and credential forwarding per policy.
- When multiple `ContextSource`, `LdapTemplate`, or repository beans exist, verify the application injects the intended bean.

## 18. Quick Troubleshooting Table

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| Connection refused | Wrong host/port or server not listening | Check URL, firewall, and LDAP listener |
| Connect timeout | Routing/firewall/DNS/slow network | Check DNS/TCP and connect timeout |
| SSLHandshakeException | Wrong CA/hostname/certificate | Check SSL bundle/truststore/SAN |
| AuthenticationException | Wrong bind DN/password or locked account | Check secret and bind policy |
| NameNotFoundException | Wrong base DN or lookup DN | Check base, relative DN, and naming context |
| Search returns empty | Filter mismatch, wrong scope/base, or ACL hides data | Compare filter/base/scope with fixture and `ldapsearch` |
| NoPermissionException | Bind account lacks permissions | Check ACLs per OU/attribute |
| PartialResultException | Referrals not handled as expected | Check referral policy and server topology |
| Read timeout | Server did not respond within deadline | Check server, query/indexes, and timeout |
| Mapper fails on null attribute | Attribute absent or not returned | Check schema, projection, and ACLs |
| Embedded test passes, prod fails | Schema/ACL/TLS/referral differences | Run integration tests in a production-like environment |
| App starts, then query fails | No LDAP operation ran at startup | Run a smoke query or readiness check |

## 19. Hands-On Exercises

### Exercise 1 — Connection Configuration

Write `application.yml` with:

- URL `ldaps://ldap.example.org:636`.
- Base `dc=example,dc=org`.
- Full Bind DN of the service account.
- Password read from the environment.
- Connect timeout 2 seconds and read timeout 3 seconds.

Explain why the bind DN remains a full DN even though `base` is configured.

### Exercise 2 — Creating Lan's Lookup Query

Use `LdapQueryBuilder` to find `uid=lan` under `ou=people`, `SUBTREE` scope, returning only `uid`, `cn`, and `mail`. Map the result to `PersonSummary`.

### Exercise 3 — Distinguishing lookup and search

Knowing Lan's DN, write an `LdapTemplate.lookup` call. Then write a search by UID. State the difference in outcome when the entry does not exist.

### Exercise 4 — Handling an Empty Search

Given a query returning `List.isEmpty()` with no exception, list the possible causes and the steps to verify it truly means "no matching UID."

### Exercise 5 — Diagnosing a Bind Failure

Configure a wrong password so the application receives `AuthenticationException`. Distinguish this error from `CommunicationException` and `NameNotFoundException`. Do not log secrets while debugging.

### Exercise 6 — Embedded LDAP Testing

Create `test-data.ldif` with the base DN, people OU, and Lan's entry. Write an integration test using `@SpringBootTest` verifying the search returns exactly one `PersonSummary`.

### Exercise 7 — Readiness and Liveness

Explain why LDAP going down can fail readiness without necessarily failing liveness. Propose a lightweight read-only probe and an appropriate timeout.

### Exercise 8 — TLS Verification

A query fails because the certificate's hostname does not match the LDAP URL. Explain how to inspect the certificate SAN and configure trust material. Explain why disabling hostname verification is unacceptable.

## 20. Checklist Before Declaring LDAP Connectivity Working

| Question | Criterion |
|---|---|
| Right dependencies? | Spring Data LDAP starter or matching Spring LDAP config present |
| Right URL? | Host, port, and `ldap`/`ldaps` match |
| Right Base DN? | Matches naming context and reference frame |
| Full Bind DN? | Principal specified from directory root |
| Secret secure? | Not hardcoded, committed, or logged |
| TLS valid? | Trust chain and hostname verified |
| Bounded timeouts? | Connect/read timeouts are finite |
| Valid search base? | Branch exists and account is allowed to search |
| Safe filter? | Built with query builder or parameter encoding |
| Sufficient attributes? | Only fields needed by mapper and permitted to read |
| Results verified? | Entry UID and attributes match expected data |
| Empty distinct from error? | Exceptions never turned into empty lists |
| Cross-checked with CLI? | Same endpoint, principal, base, scope, and filter |
| Integration test present? | Test LDAP server, fixture, and isolated profile |
| Sensible readiness? | Dependency outage does not trigger liveness restart loops |
| No side effects? | Probe is read-only; creates/modifies/deletes nothing |

## 21. Conclusion and References

To **verify LDAP connectivity with a simple lookup query**, configure the right URL, base DN, bind DN, secret, and TLS; inject `LdapTemplate`; and run a small search against a known entry. A matching result proves the application completed connection setup, bind, search, and attribute reading for that operation.

Distinguish **a successful search with no matching entries** from network, TLS, bind, base DN, or ACL errors. Use `lookup` when the exact DN is known, `LdapQueryBuilder` when searching by attribute, and integration tests against an isolated LDAP server to verify mappings. A smoke test is only the first check; CRUD permissions, schemas, referrals, TLS, and load behavior still require dedicated testing.

Official documentation for reference:

- [Spring Boot — Working with LDAP and LDAP auto-configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [Spring Boot 3.4 — LDAP configuration](https://docs.spring.io/spring-boot/3.4/reference/data/nosql.html)
- [Spring LDAP — ContextSource and LdapTemplate configuration](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring LDAP — LdapTemplate API: lookup and search](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/)
- [Oracle JNDI — LDAP Service Provider](https://docs.oracle.com/javase/8/docs/technotes/guides/jndi/jndi-ldap.html)
- [Oracle JNDI — LDAP connection timeout](https://docs.oracle.com/javase/tutorial/jndi/ldap/connect/create.html)
- [Oracle JNDI — LDAP read timeout](https://docs.oracle.com/javase/tutorial/jndi/newstuff/readtimeout.html)
- [RFC 4511 — Lightweight Directory Access Protocol](https://www.rfc-editor.org/rfc/rfc4511)
