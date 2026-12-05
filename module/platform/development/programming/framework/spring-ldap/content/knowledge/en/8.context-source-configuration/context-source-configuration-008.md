# Externalized Configuration and Secret Management in Spring LDAP

When a Spring LDAP application moves from a developer machine to testing or production environments, the LDAP server address, base DN, bind account, and TLS policies typically differ. If all these values are **hardcoded in Java** or passwords are committed in `application.yml`, every environment change or credential update forces code changes while increasing the risk of secret exposure.

**Externalized configuration** separates configuration from application code so each environment can supply its own values. **Secret management** governs how sensitive values are stored, distributed, used, rotated, and revoked. The two concepts are closely related yet serve distinct goals: a value passed through an environment variable is not automatically secure by virtue of being externalized.

This lesson belongs to the **ContextSource Configuration** chapter of the SPRING_LDAP module. We will apply both concepts to `LdapContextSource`, and connect them to `LdapTemplate`, user authentication, TLS, pooling, error handling, and safe directory access testing.

## 1. Which values should be kept out of source code?

Suppose the application accesses LDAP via a service account:

~~~text
URL:       ldaps://ldap.example.org:636
Base DN:   dc=example,dc=org
Bind DN:   cn=app-reader,ou=services,dc=example,dc=org
Password:  <supplied by secret management system>
~~~

This configuration is used to create `LdapContextSource`. It enables `LdapTemplate` or equivalent Spring LDAP APIs to acquire a JNDI context for searches and entry operations.

| Value | Purpose | Recommended management approach |
| --- | --- | --- |
| `URL` / URL list | Select LDAP endpoint | Per-environment config; restrict allowed connection targets |
| `base DN` | Root for resolving relative LDAP names | Per-environment config; verify match with naming context |
| `bind DN` / username | Service account identity for LDAP bind | Controlled operational config; may require restricted visibility |
| **Bind password** | Authenticate service account | **Secret manager or managed secret delivery channel** |
| CA/truststore configuration | Verify LDAP server certificate | Managed configuration; protect keys or passwords if present |
| Connect/read timeouts | Bound wait times | Configure per network characteristics and load |
| Pooling settings | Manage connection reuse | Configure with verified compatibility for TLS and bind identities |

**Data classification matters more than the name of the file holding it.** URL and base DN are not usually secrets in the same sense as a password, yet they can reveal internal topology. Bind DN can be operationally sensitive even though it does not grant access without a password. Passwords, private keys, and secret-store access tokens must be managed as secrets.

In the examples below, only synthetic addresses and DNs are used. Never place real passwords in lessons, source code, committed YAML files, or logs.

## 2. Configuration data flow from environment to LDAP

~~~mermaid
flowchart TD
    A["Configuration source<br/>profile / environment / config service"] --> B["Spring Environment"]
    S["Secret manager / secret mount<br/>bind password, private key"] --> B
    B --> C["Spring LDAP auto-configuration<br/>or configuration bean"]
    C --> D["LdapContextSource"]
    D --> E["JNDI DirContext"]
    E --> F[("LDAP server over TLS")]
    G["Business service"] --> H["LdapTemplate / LdapClient"]
    H --> D
    F --> H
~~~

Boundaries to understand:

1. **Configuration source:** chooses URL, base DN, and account for the running environment. Sources may be environment variables, external config files outside the image, or a configuration service.
2. **Secret source:** supplies passwords and other secrets to the application under an authorized workload identity.
3. **Spring Environment:** merges property sources according to Spring Boot's precedence rules; it does not automatically turn properties into secrets or prevent them from being logged.
4. **`LdapContextSource`:** receives values to construct LDAP contexts and uses the service account's credentials when binding.
5. **LDAP server:** authenticates the bind identity, enforces ACLs/schema, and only then permits operations.

**Successful bean initialization does not prove the password is valid.** Actual connection opening and binding may happen when acquiring or using a context, and pooling can alter that timing. Therefore, add a small read probe against the configured LDAP server.

## 3. The simple approach with Spring Boot: `spring.ldap.*`

When a project uses Spring Boot and appropriate Spring LDAP auto-configuration, common properties are `spring.ldap.urls`, `spring.ldap.base`, `spring.ldap.username`, and `spring.ldap.password`.

Example `application.yml`:

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Meaning of the placeholders:

| Placeholder | Provided by whom? | If not provided |
| --- | --- | --- |
| `${LDAP_URL:ldaps://ldap.example.org:636}` | Runtime environment | Uses default URL **for examples only** |
| `${LDAP_BASE:dc=example,dc=org}` | Runtime environment | Uses default base **for examples only** |
| `${LDAP_BIND_DN}` | Deployment config source | Must be supplied before opening a connection |
| `${LDAP_BIND_PASSWORD}` | Secret delivery channel | Must be supplied; never set a default password |

These are **Spring placeholders**, not shell commands. Resolution and failure behavior when properties are missing depend on how properties are bound and application validation; add mandatory validation to avoid starting up with an unintended anonymous identity.

In real projects, it is better **not to set production URL/base defaults** if doing so could cause an application in the wrong environment to accidentally connect to a different directory. Omit `:default-value` to require every environment to supply both URL and base explicitly.

### Corresponding environment variables

Spring Boot supports *relaxed binding*: certain `spring.ldap.*` properties can be supplied directly via environment variables following naming conventions.

~~~text
SPRING_LDAP_URLS       -> spring.ldap.urls
SPRING_LDAP_BASE       -> spring.ldap.base
SPRING_LDAP_USERNAME   -> spring.ldap.username
SPRING_LDAP_PASSWORD   -> spring.ldap.password
~~~

This avoids declaring placeholders in YAML. However, **a password in an environment variable is still a secret that requires protection**: variables can leak through orchestration configs, diagnostic tools, process dumps, logs, or runtime inspection access.

Never pass passwords via CLI arguments like `--spring.ldap.password=...` if they can appear in process lists or shell history. Never bake secrets directly into image build commands, build arguments, or Dockerfiles.

### Choose one clear configuration path

With Boot auto-configuration, first inspect which `ContextSource` and `LdapTemplate` beans are actually created. If you register another `LdapContextSource` bean manually, auto-configuration behavior may change depending on your Spring Boot version's conditions. Avoid configuring multiple sources where services do not know which bean they use.

## 4. Separating configuration by environment

**Non-secret** properties are typically separated per environment without changing code:

~~~yaml
# application.yml -- shared configuration safe to commit
spring:
  ldap:
    urls: ${LDAP_URL}
    base: ${LDAP_BASE}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Example environments supplying different values:

| Environment | LDAP URL | Base DN | Bind identity |
| --- | --- | --- | --- |
| Local | `ldaps://ldap.dev.example.org:636` | `dc=dev,dc=example,dc=org` | Read-only lab account |
| Staging | `ldaps://ldap.stage.example.org:636` | `dc=stage,dc=example,dc=org` | Staging account |
| Production | `ldaps://ldap.example.org:636` | `dc=example,dc=org` | Least-privilege production account |

Each environment must have its **own secret**. Never use production accounts in test environments, as that risks unintended impact on real directories and widens secret exposure.

Spring Boot supports profiles, external config files, environment variables, and other property sources. A single property may appear in multiple sources; precedence rules depend on source type and loading order. Hence, during investigation, determine **the final effective value** and its source, while avoiding printing passwords to logs or diagnostic endpoints.

Enforce environment boundaries right at deployment: production apps may only reach approved production LDAP servers. Externalization provides flexible value substitution, but **does not replace access control and endpoint enforcement**.

## 5. Secret management: storing and distributing bind passwords

A secret management system handles the full lifecycle of a secret:

~~~mermaid
flowchart LR
    A["Create credential"] --> B["Store in secret store"]
    B --> C["Deliver to authorized workload"]
    C --> D["LdapContextSource uses on bind"]
    D --> E["Rotation / refresh connections"]
    E --> F["Revoke old credential"]
    F --> G["Audit and verify"]
~~~

### Practical requirements

- **Storage:** secrets are protected by access policies and encryption; never store plaintext passwords in Git.
- **Access:** the application runtime identity (*workload identity* or equivalent) is permitted to read only the secrets it needs.
- **Transport:** fetch secrets over secure channels; avoid untrusted paths.
- **Usage:** supply values to `LdapContextSource` via secure properties or APIs; do not scatter passwords across business layers.
- **Rotation:** support changing passwords, updating configuration, and refreshing active LDAP connections.
- **Audit:** record who/what accessed or rotated secrets and when, without writing secret contents to logs.

Some platforms offer dedicated secret management services, such as HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, or Google Secret Manager. Integration details depend on the runtime environment and chosen library. Do not couple Spring LDAP business code to a specific vendor name when the application only needs to read a configuration value.

### Secret does not mean hashed password

LDAP servers authenticate simple binds with a password; `LdapContextSource` needs a credential the client can present to authenticate. **One-way hashing the service account password and passing that hash as the password is not a general solution**: servers typically expect the password matching the real credential, not an application-generated hash string. Secret stores protect and deliver the value strictly to authorized workloads rather than turning passwords into unusable hashes.

### Sensitive items beyond the bind password

If using mTLS or truststores containing keys, **private keys** and keystore passwords must also be managed as secrets. Public CA certificates are normally not secrets, yet you must ensure a trusted distribution source so malicious CAs cannot be injected into the truststore.

## 6. Distributing secrets via environment variables, mounted files, and secret managers

There are three common approaches. None is automatically secure without proper access controls and operations.

| Mechanism | How the app receives the value | Notes |
| --- | --- | --- |
| **Environment variable** | `LDAP_BIND_PASSWORD` supplied at launch | Easy to integrate; restrict environment inspection and debug tools |
| **Mounted secret file** | Runtime mounts a secret file readable only by the workload | Must restrict file permissions and define read/refresh timing |
| **Secret manager integration** | Authorized workload fetches secrets via API or agent | Requires policies, auditing, secure transport, and caching/rotation strategy |

For example, with container orchestration, a Kubernetes Secret can be mounted into a container as environment variables or a volume. **A Kubernetes Secret does not automatically imply end-to-end encryption or invisibility to all administrators**; proper RBAC, API access control, and encryption-at-rest policies are required.

Avoid printing secrets in deployment output, placing them on command lines, or storing them under directories served publicly by a web app.

### Using Spring Boot config tree

Spring Boot supports importing single-value files as configuration properties via `configtree:` in versions supporting this feature. Suppose the runtime mounts:

~~~text
/run/secrets/ldap/
└── spring.ldap.password
~~~

Where the **contents** of the `spring.ldap.password` file is the securely provisioned password—never commit an example real value.

Configuration:

~~~yaml
spring:
  config:
    import: "configtree:/run/secrets/ldap/"
  ldap:
    urls: ${LDAP_URL}
    base: ${LDAP_BASE}
    username: ${LDAP_BIND_DN}
    # spring.ldap.password is read from the imported secret file.
~~~

When a required import directory is missing, **omitting** the `optional:` prefix enables early failure on configuration errors per Spring Boot's Config Data mechanism. You still must verify the secret file exists and has valid contents; an existing directory does not guarantee valid credentials.

An updated secret file at runtime **does not mean `LdapContextSource` and active connections automatically re-read the new value**. Property reloading, bean recreation, or restarts/pool recycling must be explicitly designed.

## 7. Declaring `LdapContextSource` manually with externalized secrets

If not using Boot LDAP auto-configuration or when finer bean control is needed, declare `LdapContextSource` directly:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryLdapConfiguration {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String bindPassword) {

        if (url.isBlank() || base.isBlank()
                || bindDn.isBlank() || bindPassword.isBlank()) {
            throw new IllegalStateException(
                    "Missing required LDAP connection configuration");
        }

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(bindPassword);
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(ContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
~~~

Accompanying configuration:

~~~yaml
app:
  ldap:
    url: ${LDAP_URL}
    base: ${LDAP_BASE}
    bind-dn: ${LDAP_BIND_DN}
    bind-password: ${LDAP_BIND_PASSWORD}
~~~

In this example:

1. `@Value` reads properties from the sources merged by Spring Environment.
2. Simple validation prevents blank values from being used unintentionally. In real products, also validate hostname/URL, DN syntax, name limits, and endpoint policies.
3. `setUserDn(...)` accepts the **bind identity**, usually a full DN; it is not the search base.
4. `setPassword(...)` passes credentials into context configuration. Never include this value in exceptions or logs.
5. Spring manages the bean lifecycle; `LdapTemplate` receives the same `ContextSource` for LDAP operations.

**Choose one clear configuration path:** use `spring.ldap.*` auto-configuration or manual beans with `app.ldap.*`. When there are multiple LDAP servers and multiple `ContextSource` beans, use clear names/qualifiers so services do not query the wrong environment.

With `@Value` code as above, missing properties typically fail during bean creation; the validation snippet catches properties that are present but blank. It still **cannot** verify whether the password is correct or whether the LDAP server is reachable.

## 8. Notes on base DN, permissions, and identity

Externalized configuration makes it easy to change `base DN` per environment, yet base DN directly affects how Spring LDAP resolves names.

Suppose:

~~~text
ContextSource.base = dc=example,dc=org
Query search base = ou=people

Effective search base:
ou=people,dc=example,dc=org
~~~

If another environment configures `ContextSource.base=ou=people,dc=example,dc=org`, a query with `.base("ou=people")` can duplicate `ou=people` and search the wrong branch.

Therefore, when deploying, test **the context base + query base pair** against the real DIT. Never treat base as an arbitrary variable that can be changed without impacting code.

Similarly, changing `LDAP_BIND_DN` can change the effective identity and ACLs. A new service bind may access fewer or more attributes, causing the same query to return different results. **Protecting the password alone is not enough**: control who can modify URL, base, bind DN, and related policies.

## 9. Rotation: changing bind passwords while keeping service stable

**Rotation** is replacing an old credential with a new one through a controlled process. With LDAP, a new secret in the store does not mean running connections in the application are already using it.

Sample workflow:

~~~mermaid
flowchart TD
    A["Prepare new credential per LDAP policy"] --> B["Update secret store and version"]
    B --> C["Deliver new value to workload"]
    C --> D["Refresh ContextSource / context pool / running sessions"]
    D --> E{"Read probe over TLS succeeds?"}
    E -->|Yes| F["Complete cutover, revoke old credential per plan"]
    E -->|No| G["Investigate, control rollback per policy"]
~~~

Practical steps must satisfy the LDAP server's constraints:

1. **Preparation:** identify the service account, blast radius, environments, where the secret is used, and rollback steps if errors occur.
2. **Server and secret store update:** if the system supports an overlap window with two accounts/credentials, migrate gradually; if the server allows only one password at a time, prepare a fast cutover plan and handle potential brief disruption.
3. **Deliver new secret:** workloads receive the new version or value via the chosen mechanism.
4. **Refresh runtime:** restart or recreate beans/contexts/pools per design; never assume updating an environment variable or mounted file makes an already-created bean pick up the new value.
5. **Verify:** run a small bounded read probe to confirm endpoint, TLS, credentials, base DN, and ACLs.
6. **Revoke and monitor:** disable the old credential once safe; monitor bind errors, timeouts, and abnormal connection spikes.

Connections already bound with the old credential may keep working or be disconnected by the server when the password changes, depending on the server and configuration. Never deduce from one still-working search connection that every connection has switched to the new secret.

### Pooling makes rotation more complex

With pooling, new operations may reuse an existing connection instead of performing a new bind. You must understand:

- How the pool keys and manages connections by identity and credential.
- How old connections are invalidated/closed when a secret changes.
- Whether newly created connections pick up the new secret version.
- Whether StartTLS and pooling are compatible.
- Whether connection limits and timeouts prevent load spikes if many instances restart together.

Do not attempt rotation by changing a password in a shared global variable while leaving an unmanaged pool intact.

## 10. What must never be disclosed

| Location | Risk | Mitigation |
| --- | --- | --- |
| Git repository / pull requests | Secrets persist in commit history | Use placeholders and secret stores; if leaked, rotate—do not just delete the latest commit |
| CI/CD logs | Values can appear in command output | Mask secrets, restrict log access, and avoid dumping environments |
| Command line / container builds | Secrets appear in history, process args, or image layers | Inject secrets at runtime through proper channels |
| Exceptions and JNDI debugging | Config parameters or credentials get printed | Never log passwords, tokens, or full JNDI environments |
| Health, actuator, diagnostic endpoints | Others may inspect config details | Secure endpoints, verify sanitization, and expose only needed status |
| Backups and snapshots | Secrets retained outside secret store | Apply encryption, retention/deletion policies, and backup access controls |
| Test fixtures | Real passwords accidentally enter pipelines | Use dedicated lab credentials or synthetic data |

If a secret was committed to Git, deleting the line in a newer commit **is not enough to consider the secret safe**: history, forks, caches, and logs may still contain it. The proper response is to revoke or rotate the credential per incident procedure and assess exposure scope.

## 11. Verifying configuration without exposing secrets

When the application starts, check these verification groups:

| Check group | Example | What to avoid |
| --- | --- | --- |
| Required properties | Non-empty URL, base, bind DN/password | Printing the password to prove it loaded |
| Endpoint | Valid hostname, port, TLS handshake, and certificate | Disabling certificate verification on error |
| Authentication | Service bind succeeds | Defaulting to an admin account |
| Query scope | Search base and scope target the right OU | Searching the entire directory just to test connectivity |
| Permissions | Account reads the required entries/attributes | Broadening ACLs without justification |
| Rotation | New instances use current secret version | Assuming editing a mounted file refreshes the connection pool |

A small read probe using `LdapTemplate`:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public class DirectoryReadProbe {
    private final LdapTemplate ldapTemplate;

    public DirectoryReadProbe(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findKnownUser() {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is("lab-user");

        return ldapTemplate.search(
                query,
                (AttributesMapper<String>) attributes ->
                        (String) attributes.get("cn").get());
    }
}
~~~

Assume `ContextSource.base=dc=example,dc=org`, the test entry `uid=lab-user,ou=people,dc=example,dc=org` exists, and the service account has permission to read `cn`. This query tests multiple layers: URL/TLS config, bind credentials, base DN, filter, ACLs, and mapping.

**Returning an empty list does not automatically mean a password error.** The entry may not exist, the OU may be wrong, search scope may be too shallow, or ACLs may hide the data. Compare against a known test entry and inspect LDAP responses.

Do not rely on `LdapContextSource` bean initialization to claim connection and bind succeeded. When using readiness/health checks, set reasonable timeouts and frequencies so you do not add extra load to the LDAP server.

## 12. Distinguishing configuration, authentication, and query errors

| Symptom | Possible cause | Resolution direction |
| --- | --- | --- |
| Missing property or startup failure | Missing config source or wrong variable name | Check binding, profiles, and secret mounts |
| Connection failure | URL, DNS, firewall, port, timeout | Check endpoint and network |
| TLS handshake error | CA/truststore, hostname, TLS mode | Verify certificate chain and truststore |
| `invalidCredentials (49)` | Wrong bind DN/password, old secret version, account policy | Check identity and rotation; never log password |
| `insufficientAccessRights (50)` | Valid credentials but ACL denies operation | Check account permission scope |
| `noSuchObject (32)` | Wrong base DN/query base or duplicated suffix | Determine effective DN |
| Query returns 0 results | Filter/scope/OU mismatch | Use a known entry and inspect search |
| Entry write fails due to schema | Missing MUST attribute / wrong objectClass | Check schema and mapping code |
| Intermittent errors after rotation | Some instances/connections still use old secret | Check refresh and pool recycling |

Exact causes and detailed messages depend on the LDAP server. Spring LDAP usually translates JNDI exceptions into its own exception types. During investigation, record **error type, operation, environment, and correlation ID** within appropriate scope; never output passwords or full configurations.

## 13. Hands-on exercise: configuring two environments and rotating secrets

Assume two hypothetical LDAP servers:

~~~text
DEV:
  URL:       ldaps://ldap.dev.example.org:636
  Base:      dc=dev,dc=example,dc=org
  Bind DN:   cn=reader,ou=services,dc=dev,dc=example,dc=org

STAGING:
  URL:       ldaps://ldap.stage.example.org:636
  Base:      dc=stage,dc=example,dc=org
  Bind DN:   cn=reader,ou=services,dc=stage,dc=example,dc=org
~~~

Exercise tasks:

1. Write `application.yml` using `spring.ldap.*` and environment placeholders, **with no real passwords**.
2. List which values are standard configuration and which must come from a secret store.
3. If `ContextSource.base=dc=dev,dc=example,dc=org`, what search base should a query use to search under `ou=people,dc=dev,dc=example,dc=org`?
4. Design a simple probe to catch wrong URL/TLS/bind/ACL before enabling the employee search feature.
5. When the `reader` account's password changes, why is updating the environment variable on the runtime platform alone insufficient?
6. If a secret is accidentally committed in a pull request, what actions must be taken?

### Suggested answers

**1. Configuration:**

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL}
    base: ${LDAP_BASE}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

**2.** URL and base are per-environment configuration; bind DN is an operational identifier requiring control; bind password is strictly a secret. Any TLS private key or keystore password is also a secret.

**3.** The relative search base is `ou=people`. Do not repeat the `dc=dev,dc=example,dc=org` suffix already in `ContextSource` base.

**4.** Use a read-only account over LDAPS with verified certificates, query a lab entry known to exist in the OU, and request permitted attributes. Evaluate network/TLS, bind, and search/ACL separately.

**5.** The `LdapContextSource` bean or connection pool may still hold the old password and old connections. You need a reload/recreate mechanism or rolling restart along with connection re-verification, depending on application design.

**6.** Revoke/rotate the credential per incident procedure, audit access permissions and logs, prevent the secret from reappearing, and clean up history/copies where possible. Merely deleting the line in a new commit does not ensure the secret is no longer exposed.

### Self-check questions

| Statement | True or false? Why? |
| --- | --- |
| “Passwords in environment variables are completely safe.” | **False.** Read access and exposure via runtime/logs must still be controlled. |
| “Updating a mounted Secret file makes all LDAP connections use the new password.” | **False.** A context and pool refresh process is needed. |
| “Base DN is a secret that must be hidden like a password.” | **Not by default.** Usually configuration, though it can reveal topology and should be restricted appropriately. |
| “A successful service bind means permission to modify every entry.” | **False.** LDAP ACLs control each operation. |
| “Application startup alone proves the LDAP configuration is right.” | **False.** Actual bind and access operations must be tested. |
| “Externalization solves hardcoded passwords.” | **Partially true.** Secure secret delivery, permissions, rotation, and leak prevention are also required for real security. |

## 14. Deployment takeaways

- **Externalized configuration** lets URLs, base DNs, and bind identities vary across environments without code edits. **Secret management** protects credentials and manages their full lifecycle.
- With Spring Boot, use `spring.ldap.urls`, `spring.ldap.base`, `spring.ldap.username`, and `spring.ldap.password` from managed property sources. With manual beans, pass the corresponding values into `LdapContextSource`.
- **Never hardcode passwords or put real values in Git.** Prefer secret stores, workload identities, and secure delivery paths; environment variables or mounted secrets still require access controls.
- **Credential rotation requires refreshing runtime state and connection pools.** Changing a secret in the store does not automatically make existing contexts use the new credential.
- **Keep URL, base DN, TLS, and ACLs aligned per environment.** Query bases are relative to `ContextSource` base; filters containing user input must be escaped via the builder.
- **Test in a lab directory** with a known entry, least privilege, and certificate-verified LDAPS/StartTLS. Never use production passwords or admin accounts in tests.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot Config Data and config tree](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.files.configtree)
- [Spring Boot LDAP Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html)
- [RFC 4513 – LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513)
