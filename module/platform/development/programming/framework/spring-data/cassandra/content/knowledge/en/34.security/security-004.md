# Storing Credentials and Certificates in Secret Configuration

**Chapter: Security — Spring Data Cassandra**

A **Spring Data Cassandra** application needs information to connect to Apache Cassandra: node addresses, local datacenter, keyspace, sometimes a **username and password**, and TLS material such as a **CA certificate, truststore**, or **client certificate and private key** when using mutual TLS (mTLS). If secrets are placed into `application.yml` and committed to Git, anyone with source access could inadvertently access cluster data. If passwords are placed directly in launch commands or connection strings, secrets can also surface in logs, shell history, diagnostic dumps, or process inspection tools.

With Cassandra, **three independent concerns** must be addressed simultaneously:

1. **Authentication:** The application proves its identity to Cassandra using a server-enabled mechanism, such as `PasswordAuthenticator`.
2. **Authorization:** The Cassandra role is permitted to operate only on the necessary keyspaces, tables, and resources.
3. **Transport security:** The Java Driver communicates with Cassandra over TLS, authenticates the real server, and, when required, presents a client certificate.

Good secret management means **keeping sensitive values out of source code, injecting them into the process at deployment time, restricting who can read them, and supporting rotation**. This article moves from a practical Spring Boot configuration to Kubernetes Secrets, the Java Driver, testing, and operations.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish ordinary configuration values from **secrets**; identify which files require protection and which contain only paths.
- Configure Spring Data Cassandra using environment variables or **Spring Boot config trees**, keeping passwords out of code and Git.
- Mount **Kubernetes Secrets** as read-only files so Spring can read usernames/passwords, truststores, and truststore passwords.
- Explain the difference between a **client truststore** and a **keystore containing a client certificate**, as well as server authentication and mTLS.
- Customize the SSL context for Java Driver 4.x when a private CA is needed, while preserving existing repository, `CassandraTemplate`, and CQL configuration.
- Assess secret exposure risks through logs, Actuator, CI, images, and environment access controls.
- Establish procedures for rotating credentials/certificates, diagnosing TLS/authentication errors, and testing insecure scenarios.

## 2. Defining Secret Boundaries

Not every Cassandra configuration value is a secret. **Contact points**, **port**, **datacenter**, and **keyspace** are typically deployment metadata; some organizations still restrict publishing infrastructure topology. **Passwords, tokens, private keys, and keystore/truststore passwords** are secrets requiring strict control.

| Value | Example | Manage as a Secret? | Notes |
|---|---|---|---|
| CQL host, port | `cassandra.internal:9042` | Usually no | Can be managed in ConfigMaps / regular config |
| Local DC / keyspace | `dc1` / `orders` | Usually no | Knowing the name alone grants no access |
| Cassandra username | `orders_api` | May be sensitive per policy | Usually stored alongside the credential pair |
| Cassandra password | Long, random value | **Yes** | Never hard-code, log, or commit |
| Public CA certificate | `ca.crt` | Not a secret key | Must protect **integrity** so untrusted CAs are not accepted |
| PKCS#12 truststore | `truststore.p12` | Protect integrity and access | Truststores usually hold public certs; not private keys by default |
| Truststore password | `truststore-password` | **Yes** | Opens/verifies the certificate store; does not replace Cassandra password |
| Client certificate | `client.crt` | Certificate is usually public | Accompanied by private key for mTLS |
| Client private key / keystore with key | `client.key` / `client.p12` | **Highly sensitive** | Must restrict read access and rotate appropriately |

**Common confusion:** Having TLS enabled does not mean Cassandra is authenticating users or restricting CQL permissions. Conversely, a valid username/password does not protect login credentials in transit without proper encryption. Both **Cassandra server** and **Java Driver** configurations must align.

### 2.1. Configuration Injection Flow Diagram

~~~mermaid
flowchart TD
    A["Secret manager / Kubernetes Secret"] --> B["Volume or secret injection"]
    C["Regular config: endpoints, DC, keyspace"] --> D["Spring Environment"]
    B --> D
    D --> E["Spring Boot Cassandra auto-configuration"]
    E --> F["Java Driver CqlSession"]
    F --> G["CassandraRepository / CassandraTemplate"]
    H["CA/truststore and client key (if any)"] --> I["SSLContext / Driver TLS"]
    B --> H
    I --> F
    F -->|"TLS + credentials + CQL"| J["Cassandra server: auth + RBAC + TLS"]
~~~

**Principle:** Repositories and `CassandraTemplate` share the same securely configured `CqlSession`. There is no need to store copies of passwords per repository or manually build a separate unencrypted session.

## 3. Configuring Spring Boot with Environment Variables

In **Spring Boot 3.x**, base Cassandra properties use the `spring.cassandra.*` prefix. Secret values are pulled from the deployment environment:

~~~yaml
# application.yml: safe to store in Git because it only contains variable names and non-secret settings.
spring:
  cassandra:
    contact-points: "${CASSANDRA_CONTACT_POINTS}"
    port: "${CASSANDRA_PORT:9042}"
    local-datacenter: "${CASSANDRA_LOCAL_DC}"
    keyspace-name: "${CASSANDRA_KEYSPACE}"
    username: "${CASSANDRA_USERNAME}"
    password: "${CASSANDRA_PASSWORD}"
    ssl:
      enabled: true
~~~

When the application starts, Spring resolves placeholders from the environment. If a required variable is missing, let the application **fail at startup** rather than falling back to a default shared username/password or a high-privilege account.

In Spring Boot 2.x, many Cassandra properties lived under `spring.data.cassandra.*`; in Boot 3.x, they live under `spring.cassandra.*`. Check your project version when copying examples. Standard environment variable names like `SPRING_CASSANDRA_USERNAME` and `SPRING_CASSANDRA_PASSWORD` can also bind via Spring Boot's relaxed binding rules.

### 3.1. Pros and Limitations of Environment Variables

Environment variables are simple and compatible with many deployment platforms. However, their values can still leak through process environment inspection tools, container specs, crash reports, diagnostic scripts, or logs that accidentally dump the entire environment.

Do not do this:

~~~yaml
# DO NOT DO THIS: real password committed in source.
spring:
  cassandra:
    username: superuser
    password: "my-production-password"
~~~

Do not pass secrets in Java arguments such as `-Dspring.cassandra.password=...` in run scripts/commands if the system records command lines. Never echo secret contents to "debug connectivity." If your platform supports **file-mounted secrets** or an integrated secret manager, that reduces exposure surfaces compared to distributing every value via environment variables.

### 3.2. Application Code Does Not Need to Fetch Passwords Manually

In most cases, Spring Boot auto-configures `CqlSession` from Cassandra properties. A normal repository only needs to declare:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CustomerRepository
        extends CassandraRepository<Customer, UUID> {
}
~~~

`Customer` is an entity mapped to a Cassandra table. The repository should never open password files, hold secrets in static fields, or log usernames/passwords. Any additional logic such as prepared statements, paging, or consistency runs over the already-protected session.

## 4. Spring Boot Config Tree: Reading Secrets Directly from Files

One way to separate secrets from environment variables is **mounting secrets as files** and using `spring.config.import=configtree:...`. Spring Boot reads each filename as a **property key** and the file's content as the **property value**.

Suppose the application container has these files:

~~~text
/run/secrets/cassandra-config/
  spring.cassandra.username
  spring.cassandra.password
~~~

The two filenames above are **Spring configuration keys**, not actual login data. The real data is supplied by the deployment environment's secret manager.

In `application.yml`:

~~~yaml
spring:
  config:
    import: "configtree:/run/secrets/cassandra-config/"
  cassandra:
    contact-points: "${CASSANDRA_CONTACT_POINTS}"
    port: "${CASSANDRA_PORT:9042}"
    local-datacenter: "${CASSANDRA_LOCAL_DC}"
    keyspace-name: "${CASSANDRA_KEYSPACE}"
    ssl:
      enabled: true
~~~

Spring reads `spring.cassandra.username` and `spring.cassandra.password` from the two identically named files. Using `configtree:` **does not create secrets automatically**; you must ensure the files are mounted at the exact path before the application starts.

In production examples, use a mandatory `configtree:` so the application fails if the required configuration directory is missing. If a development environment lacks a secret volume, a dedicated profile can use `optional:configtree:...`, but never use `optional:` to silently skip required secrets in production.

### 4.1. Why This File Naming Convention Helps

If you mount files named `username` and `password` with `configtree:/run/secrets/cassandra-config/`, Spring produces root-level properties `username` and `password`; they do **not automatically** become `spring.cassandra.username` and `spring.cassandra.password`. Naming the files directly with dotted keys makes binding explicit.

You could also keep filenames `username`/`password` and configure:

~~~yaml
spring:
  config:
    import: "configtree:/run/secrets/cassandra-config/"
  cassandra:
    username: "${username}"
    password: "${password}"
~~~

However, root-level property names like `username` easily collide with other config sources. In environments with multiple apps/services, prefer namespaced names and avoid duplicating secrets across locations.

### 4.2. Which Files Belong in Source vs. Secrets?

| File / Path | Safe to Track in Git? | Reason |
|---|---|---|
| `src/main/resources/application.yml` with only placeholders and paths | Yes | Contains no secret values |
| Deployment template referencing only `secretName` | Usually yes | Does not embed secret payloads in manifests |
| `/run/secrets/cassandra-config/spring.cassandra.password` | **No** | Contains real password |
| `/run/secrets/cassandra-tls/client-keystore.p12` | **No** | May contain client private key |
| Source-verified public CA certificate | Allowed per policy | Must manage integrity and updates |
| Local `.env` file containing real credentials | **No** | Can be accidentally committed or broadly backed up |

Adding ignore rules and CI secret scanning reduces risk, but **does not replace** controlled secret delivery. If a password has ever been committed, removing it in a new commit is not enough: **rotate it immediately** and handle distribution history per organizational incident procedures.

## 5. Kubernetes Secrets: Separating Auth and TLS by Purpose

For example, when an application runs in Kubernetes, the platform already has two Secrets created and synced by a secret management system:

- `cassandra-app-auth` containing keys `username` and `password`.
- `cassandra-client-tls` containing `truststore.p12` and `truststore-password`.

The following example only references **pre-existing Secrets**; it contains no real passwords, private keys, or certificates in the manifest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders-api
          image: registry.example.com/orders-api:1.0.0
          env:
            - name: CASSANDRA_CONTACT_POINTS
              value: "cassandra.service.internal"
            - name: CASSANDRA_LOCAL_DC
              value: "dc1"
            - name: CASSANDRA_KEYSPACE
              value: "orders"
          volumeMounts:
            - name: cassandra-auth
              mountPath: /run/secrets/cassandra-config
              readOnly: true
            - name: cassandra-tls
              mountPath: /run/secrets/cassandra-tls
              readOnly: true
      volumes:
        - name: cassandra-auth
          secret:
            secretName: cassandra-app-auth
            items:
              - key: username
                path: spring.cassandra.username
              - key: password
                path: spring.cassandra.password
        - name: cassandra-tls
          secret:
            secretName: cassandra-client-tls
            items:
              - key: truststore.p12
                path: truststore.p12
              - key: truststore-password
                path: truststore-password
~~~

In `application.yml`:

~~~yaml
spring:
  config:
    import: "configtree:/run/secrets/cassandra-config/"
  cassandra:
    contact-points: "${CASSANDRA_CONTACT_POINTS}"
    local-datacenter: "${CASSANDRA_LOCAL_DC}"
    keyspace-name: "${CASSANDRA_KEYSPACE}"
    ssl:
      enabled: true
app:
  cassandra:
    tls:
      truststore-path: "/run/secrets/cassandra-tls/truststore.p12"
      truststore-password-file: "/run/secrets/cassandra-tls/truststore-password"
~~~

The `app.cassandra.tls.*` keys are **custom application properties** used in the Java example in the next section. They are not built-in Spring Boot TLS auto-configuration properties.

**Path and permission note:** In some images/containers, the filesystem is read-only or the application runs under a non-root UID. Check ownership/read permissions on the secret volume, `runAsUser`, and `fsGroup` against your actual security context. Never work around permission errors by running `chmod 777` or copying private keys to a shared directory.

### 5.1. A Kubernetes Secret Is Not a Complete Secret Management System

The `data` field of a Kubernetes Secret typically uses **Base64 byte encoding**, not encryption protecting it from someone authorized to read the Secret. To restrict access:

1. Restrict `get/list/watch` permissions on Secrets via Kubernetes RBAC per namespace and service account.
2. Enable **encryption at rest** for Secret data in etcd per cluster configuration.
3. Restrict access to the Kubernetes API, CI pipelines, containers, and nodes.
4. Mount only the specific keys required by the Pod; avoid mounting secrets into unrelated containers.
5. Consider External Secrets / CSI drivers or an organization-approved secret manager integration when centralized lifecycle management is required.

Avoid passing secret payloads into `kubectl apply -f ...` from a Git-tracked manifest. Referencing a Secret name in a manifest does not protect data if users can still read all Secrets in the namespace.

### 5.2. Do Not Confuse Volume Updates with Connection Updates

When Kubernetes updates a Secret, the contents of a **projected secret volume** may update after some delay, depending on how it is mounted. However, Spring typically resolves configuration when creating the ApplicationContext, and **the Java Driver `CqlSession` does not automatically reload username/password, truststore, or `SSLContext`** merely because file bytes changed.

With the design shown here, you need a **rolling restart/rollout** of the application or a dedicated, tested session-rebuild mechanism. In particular, volumes mounted with `subPath` have different update limitations than regular projected volumes; never assume "the Secret updated" means live connections now use the new credentials.

## 6. TLS: Truststores, Keystores, and Server Identity Verification

### 6.1. Components Involved

| Component | Used By | Function |
|---|---|---|
| Server certificate | Presented by Cassandra server to Driver | Lets client authenticate server identity |
| CA certificate / truststore | Java Driver | Defines which server certificate chains are trusted |
| Client certificate | Presented by Java Driver if mTLS | Proves client identity via certificate |
| Client private key / keystore | Application/Driver if mTLS | Signs TLS handshake; must remain secret |
| Cassandra username/password | Java Driver when server requires it | Authenticates at CQL/protocol layer |
| Cassandra role/grants | Cassandra server | Determines allowed CQL operations |

A **truststore** is not the same as a "client certificate." A PKCS#12 file holding only public CAs for server verification serves a different role from a PKCS#12 file holding a **client private key** for mTLS. Both can be used together, but store them in appropriately managed Secrets and paths.

### 6.2. Conditions for Real TLS Security

Setting `spring.cassandra.ssl.enabled=true` on the client is insufficient to declare the system secure if:

- The Cassandra server has not enabled compatible **client/native transport encryption**.
- The Java Driver does not trust the CA that signed the server certificate.
- The server certificate is expired, has an incomplete trust chain, or does not match the client-connected hostname/IP in its Subject Alternative Name (SAN).
- Client-side hostname verification is disabled or misconfigured for the Driver version.
- Another code path (such as a manually constructed session) still connects to CQL without TLS.

To **prevent server spoofing**, beyond transport encryption you must verify both the certificate chain and the endpoint identity. Exact settings to enable hostname verification depend on the SSL engine configuration of your **running Java Driver version**; check Driver docs and include a test for a mismatched SAN certificate. Never install a `TrustManager` that accepts all certificates, never disable hostname verification just to make tests pass, and never fall back to cleartext connections as a workaround for a missing CA.

~~~text
Spring application
    │  TLS handshake
    ├── verifies: certificate chain + server name (SAN)
    ├── (if mTLS) sends client certificate / proves private key possession
    │  encrypted channel
    └── Cassandra: authenticates account / role and checks CQL permissions
~~~

### 6.3. SSLContext for a Private CA Using a Spring Boot Customizer

When Cassandra uses an internal CA, you may need to supply a **custom truststore** to the Driver. The example below targets Java 17, Spring Boot 3.x, and Java Driver 4.x. It reads a PKCS#12 file mounted from a secret volume, constructs an `SSLContext`, and passes it to Spring Boot's session builder.

~~~java
package example.cassandra;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.GeneralSecurityException;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.cassandra.CqlSessionBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class CassandraTlsConfiguration {

    @Bean
    CqlSessionBuilderCustomizer cassandraTlsCustomizer(
            @Value("${app.cassandra.tls.truststore-path}") String truststorePath,
            @Value("${app.cassandra.tls.truststore-password-file}") String passwordFile)
            throws GeneralSecurityException, IOException {

        // Secret is mounted before the ApplicationContext initializes.
        // stripTrailing() handles trailing newlines added during secret provisioning.
        char[] password = Files.readString(
                Path.of(passwordFile), StandardCharsets.UTF_8)
                .stripTrailing().toCharArray();

        try {
            KeyStore truststore = KeyStore.getInstance("PKCS12");
            try (InputStream input = Files.newInputStream(Path.of(truststorePath))) {
                truststore.load(input, password);
            }

            TrustManagerFactory trustManagers = TrustManagerFactory.getInstance(
                    TrustManagerFactory.getDefaultAlgorithm());
            trustManagers.init(truststore);

            SSLContext sslContext = SSLContext.getInstance("TLS");
            sslContext.init(null, trustManagers.getTrustManagers(), new SecureRandom());

            return builder -> builder.withSslContext(sslContext);
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
~~~

**Explanation:**

- `truststore.p12` and `truststore-password` reside in a secret volume, not packaged inside the JAR or image.
- `CqlSessionBuilderCustomizer` customizes Spring Boot's session builder; contact points, local DC, auth, and keyspace remain managed by auto-configuration.
- `TrustManagerFactory` uses the provided CA to verify the certificate chain rather than trusting all certificates.
- `password` is zeroed out of the `char[]` array after loading. Because `Files.readString(...)` temporarily creates a `String` on the heap, this **reduces residue in one variable** rather than guaranteeing complete erasure of every copy from JVM memory. For strict security requirements, use an appropriate secret manager API/SDK.
- `stripTrailing()` handles unintended trailing newlines from provisioning files; it also strips trailing whitespace. If policy permits passwords ending in whitespace, use a file format and parser that preserve exact password bytes.

This example only **loads a CA to verify the server**. If Cassandra requires **mTLS**, also load a keystore containing the client private key and certificate chain via `KeyManagerFactory` and pass `keyManagers.getKeyManagers()` as the first argument to `sslContext.init(...)`. Trusting the server CA alone is insufficient for mTLS. Enforce stricter read permissions on private keys than on public CA files.

The snippet assumes the Driver uses the exact `SSLContext` supplied; **hostname verification** must still be verified in the SSL engine / Driver configuration for your deployed version. Never embed the truststore password directly in source or `@Value("actual-secret")`.

### 6.4. Alternative Configuration Path for Truststores

Depending on the Java Driver and Java runtime, you can use **JSSE truststore properties**, for example:

~~~text
javax.net.ssl.trustStore=/run/secrets/cassandra-tls/truststore.p12
javax.net.ssl.trustStoreType=PKCS12
~~~

This approach depends on the Driver building its SSL context from **default JSSE settings** and obtaining the truststore password via a secure environment mechanism. Do not assume system properties always take effect if the application already supplies a custom `SSLContext`. Never pass the password directly on the command line or in `JAVA_TOOL_OPTIONS` if the platform can log those values; prefer file mounts / secret managers and configuration mechanisms supported by your Driver version.

## 7. Cassandra Authentication and Authorization

**The server side** must enable appropriate authentication and authorization mechanisms. If Cassandra is configured with `AllowAllAuthenticator` and `AllowAllAuthorizer`, having the client provide a username/password does not mean the server enforces access control as intended.

When Cassandra uses native authentication/authorization, create a **dedicated role per application/environment**. Example illustrating least privilege:

~~~sql
-- Administrative operation: executed by an account allowed to create roles.
CREATE ROLE orders_api WITH LOGIN = true AND PASSWORD = 'PROVISION_AT_RUNTIME';

-- Grant only the permissions needed for the tables the feature uses.
GRANT SELECT ON TABLE orders.orders_by_customer_month TO orders_api;
GRANT MODIFY ON TABLE orders.orders_by_customer_month TO orders_api;
~~~

The string `PROVISION_AT_RUNTIME` here is **only an example placeholder**, not a usable password. In real workflows, secrets must be generated/provisioned into Cassandra by a secure provisioning system; never place `CREATE ROLE ... PASSWORD 'real-password'` inside committed migration files, SQL logs, or shell history.

A read-only application role may only need `SELECT`; a writing application uses `MODIFY` on appropriate tables. `CREATE`, `ALTER`, `DROP`, or schema admin privileges belong to a migration pipeline with its own account and should never be granted to every API instance.

### 7.1. Separating Accounts and Keyspaces by Environment

| Environment | Role | Suggested Permissions |
|---|---|---|
| Local development | `orders_dev` | Dev keyspace only, synthetic data |
| Integration test | `orders_test` | Test keyspace created per test suite |
| Staging | `orders_staging` | Staging keyspace only |
| Production API | `orders_api` | Minimum `SELECT`/`MODIFY` on required tables |
| Production schema migration | `orders_schema_migrator` | Controlled DDL permissions within scope |

Avoid reusing the same password between staging and production. Never use a superuser role to "save a `GRANT` step." Separating roles also allows independent rotation and tracking changes via operational audit logs.

### 7.2. Security Does Not Replace Query Design

Even with TLS/auth/RBAC properly configured, repositories must still query by **partition key** and matching schema. Having `SELECT` permission on a role does not make `ALLOW FILTERING` fast, fix hot partitions, or alter consistency requirements.

Conversely, missing permissions or wrong credentials can cause CQL statements to be rejected even after a successful TCP/TLS handshake. When troubleshooting, distinguish authentication, authorization, TLS trust chains, hostname verification, and timeouts/consistency so you do not misconfigure the wrong layer.

## 8. Keep Secrets Out of Logs, Monitoring, and Artifacts

A password supplied by a secret manager can still leak after the process reads it. Audit the following surfaces:

| Surface | Risk | Mitigation |
|---|---|---|
| Git/source/JAR/image | Long-lived, widely distributed secrets | Commit placeholders only; secret scanning; never copy secrets into images |
| Startup/config logs | Printing Spring configs, URIs, or environment | Do not dump all properties; mask values and log via allowlist |
| Actuator `/env`, `/configprops` | Configuration values may be exposed | Restrict endpoints, configure sanitization, verify behavior for your Boot version |
| Stack traces/debug | Libraries may embed URIs/params in exceptions | Never log raw credentials/driver options; review formatters |
| Shell/CI | Command history, job output, debug echoes | Pass via secret bindings; disable secret debug echoes, limit retention |
| Metrics/tracing | Secrets in tags/baggage/high-cardinality labels | Tag by operation/outcome; never tag username/password/token |
| Backups/snapshots | Secrets retained beyond intended lifecycle | Enforce protection, retention, encryption, and purging of old backups |
| Volume read access | Unrelated containers or accounts can read files | Restrict mounts, filesystem permissions, and service accounts |

Spring Boot has mechanisms to **mask sensitive values** in certain Actuator endpoints, but behavior and defaults vary across versions and configs. Never treat Actuator as safe to expose publicly simply assuming passwords are always masked.

If the application logs connection events itself, keep useful metadata such as:

~~~text
cassandra.connection: endpoint_group=primary, local_dc=dc1,
keyspace=orders, tls_enabled=true, result=success
~~~

Never print:

~~~text
# Do not log like this:
cassandra.connection: username=<real-user>, password=<real-password>,
truststore_password=<real-secret>, private_key=<PEM-content>
~~~

Even when masking with `***`, ensure full secrets are not leaked earlier via debug dumps or exceptions logged at another layer.

## 9. Rotating Credentials and Certificates Without Downtime

### 9.1. Rotating Cassandra Usernames/Passwords

A safe rollout approach when supported by your system is **overlapping two roles** or two credential sets:

1. Create the new role/credential via a dedicated provisioning workflow with the **same minimum required permissions**.
2. Update the secret source, sync to the deployment environment, and verify the new Secret exists (without printing its value).
3. Rolling-restart Pods/instances so **new `CqlSession`s** connect with the new credential.
4. Check auth failures, connection pools, request timeouts, reads/writes, and retries on each instance during rollout.
5. Revoke the old role/credential only once all instances use the new credential and no dependent workloads remain.
6. Record the change trail, revocation timestamp, account owner, and next rotation due date.

If you simply **change the password on the same role** before all clients switch to the new secret, new connections or reconnects may fail during the transition window. An overlap strategy provides tighter control over rollout, provided organizational permission and audit policies support it.

**Do not rely on a single live connection:** an existing session may keep working temporarily while failures occur when the pool opens new connections after a network blip or node failover. Test both fresh startups and reconnects.

### 9.2. Rotating CA/Server Certificates

When replacing a CA or server certificate:

- Distribute a temporary truststore that **trusts both the old CA and the new CA** during the transition window, if trust policy permits.
- Replace certificates on Cassandra servers in a controlled operational sequence.
- Roll out clients with the new truststore and verify server/hostname validation and reconnects.
- Remove the old CA from the truststore once no valid servers still present the old certificate.

A client trusting only the new CA while some servers still serve certificates signed by the old CA can lose connectivity to individual nodes. Conversely, trusting the old CA forever is an incomplete rotation plan.

For **mTLS**, also manage the lifecycle of **client certificates/private keys** and server truststores trusting the client-issuing CA. When a client certificate nears expiration, renew ahead of time, deploy with the new key, and verify the handshake. Never copy private keys over email/chat or logging systems.

### 9.3. Do Not Expect Automatic Hot Reloads

In the `CassandraTlsConfiguration` example, `SSLContext` is constructed **when the Spring context initializes** and passed to the Driver. When files on the volume change, the already-created `SSLContext` **does not automatically re-read them**. The appropriate default strategy is a rolling restart. If zero-restart rotation is required, you must build a **safe session/`SSLContext` rebuild mechanism**, shift traffic, and test reconnects thoroughly; that is a dedicated feature and does not happen automatically just by mounting a Secret.

## 10. Testing Security Configurations

Unit tests mocking repositories cannot verify TLS connections or Cassandra roles. To test security reliably, build an integration environment with **authentication and TLS genuinely enabled**, using test certificates and credentials isolated from production.

### 10.1. Test Matrix

| Scenario | Expected Result | What It Proves |
|---|---|---|
| Valid test credentials, valid TLS/CA | Connects and permitted queries succeed | Authentication + TLS + authorization work |
| Wrong password | Session/query fails authentication | Does not fail open to a default account |
| Role missing `SELECT` permission | CQL is rejected | Least privilege is enforced |
| Untrusted CA | TLS handshake or validation fails | Client does not blindly trust servers |
| Server certificate wrong SAN/hostname | Connection fails **when hostname verification is enabled** | Client verifies the right endpoint |
| Invalid client certificate when mTLS required | TLS handshake is rejected | Server verifies client identity |
| Missing file in secret volume | Startup fails with clear config error | Does not silently fall back to empty password |
| Rotate then rolling restart | New instances connect with new credentials/certs | Deploy/rotation workflow works |
| Disable TLS when server requires TLS | Connection fails | No cleartext fallback path |

### 10.2. Example Test for Missing Secret Config

A simple check is verifying that production config **requires** the config tree path and expected files to exist. In Spring Boot 3.x, a missing directory for a `configtree:` without `optional:` fails the config-loading phase. Tests should also cover cases where the directory exists but a key such as `spring.cassandra.password` is missing.

Do not write tests requiring every profile to have production secrets, since CI/dev lacks access. Create **test-only credentials** and dedicated certificates for integration Cassandra; never capture raw secret contents in test snapshots or log assertions.

### 10.3. Verifying Shared Configuration Across Repositories and Template

With `@SpringBootTest` targeting a Cassandra integration environment with TLS/auth enabled, you can verify:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.cassandra.core.CassandraTemplate;

@SpringBootTest
class CassandraSecurityIntegrationTest {
    @Autowired
    CustomerRepository repository;

    @Autowired
    CassandraTemplate template;

    @Test
    void repositoryAndTemplateUseConfiguredSession() {
        UUID id = UUID.randomUUID();
        // Test environment already has a record with id or uses an independent fixture.
        // The following calls must run over the configured TLS/auth connection.
        assertThat(repository).isNotNull();
        assertThat(template).isNotNull();

        // Add real CQL query assertions and permission checks in a full test.
        // Do not use "bean != null" as proof that TLS works.
    }
}
~~~

This snippet only shows the **Spring context startup skeleton**; it does not yet prove TLS works. A complete integration test must execute real queries and trigger the negative cases from the matrix above. Merely injecting `CassandraTemplate` is not enough to confirm certificates/hostnames were validated.

### 10.4. Errors to Observe During Testing

Scenarios can manifest differently depending on Driver version and failure stage:

- Wrong username/password or unauthorized role: authentication/authorization error from Cassandra.
- Untrusted CA or wrong hostname: TLS/certificate error during handshake or connection.
- Wrong local datacenter/endpoint: Driver cannot find suitable nodes.
- Keyspace not created yet: schema/config error, **not a secret error**.
- Overloaded cluster: timeouts/`UnavailableException`, **never** "fix" by disabling TLS.

When the Java Driver throws `AllNodesFailedException`, inspect per-node causes (`getAllErrors()` in supported versions) to see whether it is a TLS, network, or node-availability failure. Never log full property maps containing passwords for diagnostic convenience.

## 11. Operational Patterns by Environment

| Environment | Secret Source | How Read | Notes |
|---|---|---|---|
| Local dev | Separate secret file, uncommitted | Config tree / env from dev tooling | Use dev credentials only |
| CI / integration test | CI-injected secret or ephemeral test credential | Env / volume | Never use production secrets in pipelines |
| Kubernetes staging | Kubernetes Secret synced from secret manager | Read-only volume + configtree | Separate staging role and namespace |
| Kubernetes production | Secret manager + controlled cluster injection | Read-only volume + rollout | RBAC, audit, rotation, TLS validation |
| VM / bare metal | Protected file / secret manager agent | File / SDK + OS permissions | Never use world-readable config files |

Choosing between environment variables, file mounts, Secret Store CSI, External Secrets, or a secret manager SDK depends on infrastructure. The core pattern stays constant: **repositories do not know where secrets come from**, the Driver receives config during session initialization, and secret copies are bounded in both lifetime and access scope.

### 11.1. When Using Multiple Keyspaces, Clusters, or Tenants

An application may access multiple Cassandra clusters via separate configured `CqlSession`s. In that case:

- Each session needs its own endpoints, local DC, credentials, truststore, and SSL policy.
- Never accidentally pass cluster A's production secret to cluster B.
- Namespace property keys and mount paths per cluster to avoid collisions, e.g., `app.cassandra.primary.*` and `app.cassandra.analytics.*`.
- Reuse `CqlSession` for the application's lifecycle; avoid opening a new session per request just to "re-read the password."

Each repository/`CassandraTemplate` must be bound to the appropriate session; multi-datasource/multi-session projects cannot assume default auto-configuration covers everything. Review custom bean configurations when adding a second cluster.

### 11.2. Security and Performance Are Twin Goals to Manage Together

TLS introduces handshake/CPU overhead and requires proper pooling/connection reuse. Never disable TLS for better benchmarks. When benchmarking Spring Data Cassandra, keep production-equivalent auth/TLS, consistency, paging, and topology. Measuring over an unencrypted local connection does not represent an API running `LOCAL_QUORUM` across a real network.

During secret rotation/restarts, monitor connection pools, session creation time, p95/p99 latency, and timeout rates so too many Pods do not reconnect to Cassandra simultaneously.

## 12. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Committing username/password in `application-prod.yml` | Secret spreads through Git, forks, and artifacts | Use placeholders/configtree only; rotate immediately if exposed |
| Putting passwords on command lines or CI echoes | Secrets appear in logs/process history | Secret bindings, file mounts, disable secret debug printing |
| Using Base64 and assuming it is encrypted | Anyone able to read the Secret can decode it | RBAC, encryption at rest, API access controls |
| Combining app credentials with Cassandra superuser | Compromising one app yields full cluster control | Per-app roles and minimal grants |
| Setting only `spring.cassandra.ssl.enabled` | May miss CA, hostname verification, or server TLS | Verify chain/SAN, server TLS, and Driver settings |
| Trust-all certificates to fix connection errors | Can connect to spoofed servers | Supply right CA, fix SAN/endpoint, keep validation |
| Mounting client private keys to every Pod | Expands key exposure surface | Grant only to workloads requiring mTLS |
| Assuming Secret volume updates change live sessions | Clients still use old credentials/`SSLContext` | Rollout or dedicated tested refresh mechanism |
| Revoking old credentials right after creating new secret | Unrolled instances can lose connectivity | Overlap, rolling restart, verify before revoking |
| Treating "Spring context started" as proof of security | Does not prove queries work or hostnames are validated | Test real queries, auth/roles, negative CA/SAN cases |
| Using production secrets in unit/integration tests | Risks touching real data and leaking secrets | Test-only roles/certificates, strict isolation |

## 13. Practical Scenarios

**Scenario A — Secret leaked via Git.** A developer discovers a production Cassandra password in an old commit, though the current file already uses `${CASSANDRA_PASSWORD}`. Is anything else needed?

**Hint:** Yes. Treat the old password as compromised; rotate/revoke it per incident procedures, review distribution scope, and audit. Fixing the file in a new commit does not revoke a secret already present in history.

**Scenario B — TLS connects only after trusting everything.** A developer fixes `PKIX path building failed` by creating a `TrustManager` that accepts every certificate. Is this acceptable?

**Hint:** No. Fix the truststore to contain the proper CA, certificate chain, SAN/hostname, and Driver configuration to verify server identity. Test that a spoofed/mismatched endpoint is rejected.

**Scenario C — Secret rotated, yet Pods still use the old account.** The Kubernetes Secret updated, but Cassandra logs still show sessions from the old role. Why?

**Hint:** Spring configuration and `CqlSession` were likely created earlier. Volume updates do not ensure sessions reload automatically; roll out the Pods or refresh sessions via a proper procedure.

**Scenario D — Overly broad permissions.** A service only reads order history, yet uses a Cassandra superuser to avoid configuring `GRANT` statements. What is the risk?

**Hint:** If the service is compromised, an attacker can access/modify far more resources than the business requires. Create a dedicated role with only `SELECT` on the needed tables/objects.

**Scenario E — Security and paging.** An API reads a table by partition key across many pages; TLS/auth are properly configured, yet queries are slow due to huge partitions. Should TLS be disabled to lower p99?

**Hint:** No. Examine bucket/partition design, page size, queries, and Driver/Cassandra metrics; transport security should not be traded away to mask data-modeling flaws.

**Scenario F — mTLS.** The client already has a truststore trusting the server's CA, yet Cassandra requires a client certificate. Why does the handshake still fail?

**Hint:** A truststore only verifies the server. The client also needs a valid certificate/private key and an SSL context/Driver configured with a `KeyManager`; the server must trust the CA that signed the client certificate.

## 14. Deployment Checklist

- [ ] Source and images contain no passwords, private keys, or real secrets.
- [ ] Secrets are injected by environment mechanisms; never printed to logs or CI artifacts.
- [ ] `spring.cassandra.username/password` resolve from env/configtree matching your Spring Boot version.
- [ ] Volumes are mounted read-only with proper UID/GID permissions, never mounted into unrelated containers.
- [ ] Cassandra server genuinely enables required authentication/authorization; roles hold least privilege.
- [ ] TLS is enabled on server/client, truststore is valid, and server hostname/SAN is verified.
- [ ] If using mTLS, client keystore/private key is protected and handshake has been tested.
- [ ] Actuator, logging, metrics, tracing, and debug dumps do not expose secrets.
- [ ] Procedures exist for credential/certificate rotation with overlap and rollout.
- [ ] Negative tests cover wrong passwords, missing permissions, untrusted CAs, and mismatched SANs.
- [ ] Repositories, `CassandraTemplate`, and custom `CqlSession` connections all use protected configs.
- [ ] Performance/timeouts are evaluated with production-like TLS and consistency settings.

## 15. Summary

In **Spring Data Cassandra**, storing credentials and certificates in **secret configuration** protects both the CQL access path and the application's operational lifecycle. Spring Boot can read secrets via environment variables or **config trees**; Kubernetes can mount Secrets as files; the Java Driver uses username/password alongside an SSL context to connect to Cassandra securely.

What matters is that **authentication, authorization, and TLS are all configured properly**, secrets stay out of Git/logs/images, role permissions fit each queried table, and rotations include overlap/rollout steps. These practices go hand in hand with partition-key table design, consistency, and paging; a secure connection configuration is the foundation for repositories and `CassandraTemplate` to access a distributed database safely.

## References

- [Spring Boot Reference — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot Reference — SSL](https://docs.spring.io/spring-boot/reference/features/ssl.html)
- [Spring Data Cassandra Reference](https://docs.spring.io/spring-data/cassandra/reference/)
- [Apache Cassandra Documentation — Security](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/security.html)
- [Kubernetes Documentation — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
- [DataStax Java Driver 4.x — SSL](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/ssl/index.html)
