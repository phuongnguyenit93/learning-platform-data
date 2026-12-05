# Authentication Fails After Password Rotation or Certificate Replacement

In the **Diagnostics** chapter of **SPRING_DATA_LDAP**, authentication failures immediately following a password change or certificate replacement often send operators looking at the wrong layer. A generic message like "LDAP authentication failed" can stem from many scenarios: the application still binds with the old password, the pool keeps handing out connections bound before the password changed, the truststore does not yet trust the new CA, the certificate chain lacks an intermediate, the hostname does not match the SAN, or the application still uses an old `SSLContext`.

You must distinguish the two phases of a secure LDAP connection:

1. **TLS handshake:** the client verifies the LDAP server's certificate chain and hostname, then establishes the TLS channel.
2. **LDAP Bind:** the client sends an identity and credential for the directory to authenticate the user or service account.

If the TLS handshake fails, LDAP Bind has not happened yet. If the TLS handshake succeeds yet Bind is rejected, check the principal, password, account status, and directory policies. A previously bound pooled connection may keep working after a password change depending on the server; validation on an old connection never proves the new password works.

This lesson explains how to distinguish those cases, test a fresh Bind independently of the pool, update truststores properly, rotate connection pools in controlled generations, verify outcomes after rotation, and test common failure scenarios.

**Objectives:** understand the difference between TLS handshake and LDAP Bind; spot stale authenticated sessions in pools; know the limits of connection validation; verify new passwords with a fresh Bind; handle certificate chains, trust anchors, and hostname verification; refresh `SSLContext` and pooled connections after certificate rotation; separate application bugs from directory issues; and implement a rotation workflow with rollback, observability, and integration tests.

## 1. LDAP Authentication Has Two Layers

### 1.1. The TLS Handshake Verifies the Server

With LDAPS, TLS is negotiated immediately upon opening a socket to an **ldaps://** endpoint. With StartTLS, the client opens an LDAP connection first and sends the StartTLS extended operation to upgrade the connection to TLS. Only after the handshake completes does the client send LDAP Bind over the protected channel.

The client typically verifies:

- The certificate is within its validity period.
- The certificate chain leads to a trusted trust anchor.
- Required intermediate certificates are present in the chain or trust configuration.
- The endpoint hostname matches a SAN in the certificate.
- The certificate is not rejected by client policy.
- If using mutual TLS, the client certificate and private key satisfy server requirements.

A failed handshake usually surfaces as **SSLHandshakeException**, **SSLPeerUnverifiedException**, **CertificateException**, **CertPathValidatorException**, or a wrapped network exception. Inspect the cause chain by class and error type rather than concluding from a generic message.

### 1.2. LDAP Bind Verifies Identity

After the TLS handshake, the client performs Bind. For SIMPLE Bind, the client sends a DN/principal and password. The directory checks the credential along with account status and policy.

Bind failures can happen because:

- The old password is still configured in the application.
- The new secret was not mounted or has not been read by the process.
- Special characters in the password were mangled by shell, YAML, or secret templating.
- The service account DN changed.
- The account is locked, expired, disabled, or requires a password change.
- Directory policy requires another authentication mechanism.
- The new password has not replicated to the server/replica the client hits.
- The connection pool is handing out a session bound with old credentials.

LDAP result code **invalidCredentials** is usually code 49, though servers may mask details to avoid leaking information. Do not treat code 49 as proof that only the password is wrong.

### 1.3. Diagnostic Flowchart

~~~mermaid
flowchart TD
    A["App opens LDAP connection"] --> B{"Did TLS handshake succeed?"}
    B -- "No" --> C["Check certificate chain, truststore, SAN, expiry, protocol"]
    C --> D["Create new SSLContext/socket and reconnect"]
    B -- "Yes" --> E{"Did LDAP Bind succeed?"}
    E -- "No" --> F["Check principal, password, account state, policy, replica"]
    F --> G["Test fresh Bind via ContextSource.getContext(principal, credentials)"]
    E -- "Yes" --> H{"Connection from pool?"}
    H -- "Yes" --> I["Check connection age, pool key, credential version, and drain"]
    H -- "No" --> J["Verify operation and ACLs"]
    I --> K["Create new pool/connections and run smoke test"]
    D --> K
    G --> K
~~~

## 2. Understanding Old Connections After a Password Change

### 2.1. Password Changes Do Not Automatically Re-Bind Existing Sessions

LDAP Bind authenticates a connection at Bind time. An already-bound connection may continue to be treated as authenticated by the server until it closes, the server explicitly revokes sessions, or a server policy takes effect. Post-rotation behavior depends on the directory server and security settings.

Consequently, both of the following can be true simultaneously:

- A connection opened prior to rotation still executes Search or Modify.
- A fresh Bind using the old password is rejected.

This is not necessarily an application password caching bug; it may simply be an existing session remaining alive.

### 2.2. Spring LDAP Pools Assume Stable Credentials

Spring LDAP can pool read-only and read-write **DirContext** instances separately. Contexts obtained via **getReadOnlyContext()** and **getReadWriteContext()** are reused by pool key. The pool assumes the environment and credentials of contexts of the same type remain stable.

This matters when using an **AuthenticationSource** that returns credentials varying by thread or changing at runtime. The pool may keep serving a context created with earlier credentials; changing the password in a secret source does not automatically re-Bind every context sitting in the pool.

Spring LDAP also documents **PoolingContextSource.getContext(principal, credentials)** as the path that obtains a context authenticated with the supplied principal/credentials without using native Java LDAP pooling, so password resets take effect on new authentications as early as possible.

### 2.3. Connection Validation Does Not Test the New Password

Options such as **testOnBorrow**, **testOnReturn**, **testWhileIdle**, and **DirContextValidator** verify whether an existing context is still usable. Validators usually run a lightweight operation on the already-bound context. They do not close the context and perform a fresh Bind with the current password.

Example:

1. Connection A bound with the old password at 09:00.
2. Account password changed at 10:00.
3. Pool validation at 10:01 runs a Search successfully on Connection A.
4. The application concludes the pool is healthy.
5. Another request opens a new connection and Binds with the old password; that Bind fails.

Passing validation only proves the tested session still responds to the validator operation. It does not prove the new secret was loaded or that the directory accepts the new credential.

### 2.4. Separating the Service Pool from User Authentication

| Flow | Identity | Lifecycle |
| --- | --- | --- |
| Repository/service operations | Fixed service account | Uses read/write pool; credentials managed via pool lifecycle |
| User login verification | User-supplied DN and password | Opens dedicated Bind for verification; closes context afterward |

Never put dynamic user credentials into the service pool. Never alter the Bind identity of a pooled context to test a new password; doing so risks leaking identities across requests.

## 3. Diagnosing Password Rotation

### 3.1. Verify the Secret the Process Actually Uses

Do not only check the secret in the secret manager or config file. The running process may still hold the value read at startup.

Check in order:

1. Confirm the new secret version was published.
2. Confirm the secret volume/environment/config was updated inside the container or VM.
3. Confirm the process reloaded the new value via whatever reload mechanism the app supports.
4. Confirm the **LdapContextSource** or **AuthenticationSource** bean uses the new version.
5. Never print passwords to console, logs, actuator endpoints, or exceptions.
6. Log a non-sensitive **credentialVersion**/secret version ID to track rollout.

Never use an unkeyed hash of the password as a version identifier. Use the version ID issued by the secret manager or a non-secret internal label.

### 3.2. Test a Fresh Bind Outside the Pool

Use **ContextSource.getContext(principal, credentials)** with the new principal and password to open a dedicated context. Close the context immediately after verification.

~~~java
import javax.naming.directory.DirContext;

import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;
import org.springframework.stereotype.Component;

@Component
public class DirectoryBindVerifier {

    private final ContextSource contextSource;

    public DirectoryBindVerifier(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public void verifyNewBind(String userDn, String password) {
        DirContext context = null;
        try {
            context = contextSource.getContext(userDn, password);
            // Bind succeeded. Do not log password or raw context.
        } finally {
            LdapUtils.closeContext(context);
        }
    }
}
~~~

This tests a fresh Bind. With **PooledContextSource**, this method authenticates using the supplied credentials and bypasses native Java LDAP pooling. Check the API of your exact Spring LDAP version; if the injected bean is a custom wrapper, confirm the wrapper preserves **getContext(principal, credentials)** semantics.

Never catch every exception and return **false**. Distinguish at least authentication rejection, TLS handshake/certificate failure, network timeout/server unavailable, pool/resource acquisition failure, and DN syntax/configuration error.

A Bind test also does not prove the account has the Search/Modify permissions needed by the service. It only verifies context creation and Bind for the supplied identity/credential.

### 3.3. Read State Through the Fresh Connection

After Bind succeeds, use a fresh context to execute a minimal read-only operation the account should be allowed to perform, such as reading a dedicated health-check config entry or base object.

Do not run a broad Search or read sensitive attributes just for health checks. Use a fixed base/filter, narrow scope, count limit, and time limit.

### 3.4. When Must the Pool Be Drained?

Refresh the pool when the service account password changes, the pool holds connections bound with old credentials, TLS socket factory/trust configuration changes, server certificate rotation requires fresh handshakes, or stale connections appear after failover/server restart.

In-flight connections used by requests should not be forcibly closed mid-operation if avoidable. Drain in a controlled manner:

1. Stop routing new operations to the old pool or shift traffic to the new pool.
2. Wait for active borrowers to finish within a bounded timeout.
3. Close/destroy the old pool and idle contexts.
4. Build a new ContextSource/pool from the new configuration and secret version.
5. Run Bind, Search, and operational smoke tests.
6. Route traffic to the new pool.
7. Monitor errors and keep a rollback option to the prior pool/config while valid.

If your framework/config does not support safe runtime replacement of pool beans, use a rolling restart or blue-green deployment so new processes start with fresh pools. Never mutate the password on a shared object actively used by multiple threads without an explicit synchronization and pool-replacement design.

### 3.5. Check Replicas and Replication Delay

In multi-server LDAP deployments:

- A password may be updated on one node before replicating to another.
- A load balancer may route fresh Binds to an un-updated replica.
- Nodes may maintain separate lockout or password history policies.
- A successful Bind on node A does not prove node B has received the new password.

Log verified **directoryAlias**, endpoint alias, and node/replica alias values. Never log raw referrals or internal endpoints. Inspect individual replicas with authorized admin tools and the same test account, while avoiding repeated wrong-password attempts that trigger account lockouts.

## 4. Safe Password Rotation Workflow

### 4.1. Service Account Rotation

A process with a credential overlap window reduces risk:

1. Generate or provision the new password per policy.
2. Update the secret manager and assign a new version.
3. Deploy a new application instance/pool using the new credential.
4. Verify a fresh Bind and minimal operations.
5. Shift traffic to the new instance/pool.
6. Drain and close the old pool.
7. Revoke the old password only once all instances have migrated and no old connections remain needed.
8. Verify metrics and audits post-rotation.

Not every directory supports two concurrent passwords on one account. Without overlap, coordinate update ordering and revocation timing with the directory administrator; a maintenance window or temporary alternate service account per policy may be required.

### 4.2. User Password Rotation

When a user changes their password, do not modify the service account pool's password. The user's next login must open a fresh Bind with the password submitted in that login attempt; close the authentication context afterward; never cache user passwords; never log old/new passwords or attach them to metric labels. If there is a grace period or replication delay, return generic messages and follow organizational authentication policies.

If an application keeps per-user connection pools, revisit the design. Pooling dynamic user identities complicates isolation and rotation; typically you want dedicated Binds for authentication and a service-identity pool for repository operations.

### 4.3. Never Verify Passwords by Reading `userPassword`

Never read **userPassword** to compare against a user-supplied password. The directory is responsible for verifying Bind credentials. That attribute may be ACL-protected, store varied hashes/schemes, and reading it is no substitute for the authentication protocol.

## 5. Diagnosing Certificate Rotation

### 5.1. Identify What Changed in the Certificate

| Change | What the Client Must Check |
| --- | --- |
| Server leaf certificate renewed, same CA | Validity, SAN, chain, and existing trust anchor |
| Leaf certificate switched to a different CA | Add new trust anchor/chain per policy |
| Intermediate CA replaced | Whether server sends full intermediate chain and client trust path validates |
| Root CA rotated | Truststore must trust new root per overlap plan |
| Hostname/endpoint changed | SAN must match hostname the client actually connects to |
| Client certificate changed (mutual TLS/EXTERNAL) | Server truststore, client key material, alias, and expiry |
| TLS protocol/cipher policy changed | JVM/provider and LDAP server must share an allowed protocol/cipher suite |

Never blindly import leaf certificates when organizational policy requires trusting a CA. Conversely, if intentionally pinning certificates or trusting leaf certs, manage pin rotation and overlap carefully.

### 5.2. Truststores and Hostname Verification

A truststore defines which CAs/certificates the client trusts. Hostname verification confirms the certificate was issued for the connected endpoint. These two checks are independent.

A valid certificate chain whose SAN does not match the hostname must still be rejected. Never disable hostname verification to make a connection work; fix DNS/endpoint configuration or issue a certificate with the right SAN.

Never use a trust-all `TrustManager`, **NoopHostnameVerifier**, or configurations bypassing certificate validation in production.

### 5.3. LDAPS and StartTLS Are Configured Differently

**LDAPS** uses **ldaps://host:636**. In Spring Boot, the LDAP SSL bundle can be configured via **spring.ldap.ssl.bundle**; if declaring **LdapContextSource** manually, you must configure SSL/trust material directly on that bean. LDAP SSL bundle configuration applies only to LDAPS and does not automatically configure StartTLS.

**StartTLS** starts from **ldap://host:389** and upgrades via **DefaultTlsDirContextAuthenticationStrategy** or an equivalent strategy. You can supply an **SSLSocketFactory** to the strategy. Native JNDI pooling must be disabled when using TLS strategies; Spring LDAP pooling may be used if connection lifecycle and TLS shutdown are tested against the target server.

### 5.4. Updating the Truststore File Does Not Update a Running `SSLContext`

A JSSE **SSLContext** is initialized with key managers and trust managers. Socket factories created from that context retain the loaded trust configuration. Replacing a truststore file on disk does not mutate trust managers inside an existing `SSLContext`, nor does it renegotiate already-established TLS sessions.

After changing a truststore, create a new `SSLContext`/socket factory and open new connections. If the app uses the default JSSE truststore loaded at JVM startup, a rolling restart is usually the simplest, safest approach. If using a custom `SSLContext`, recreate the context/source/pool beans through an explicit lifecycle.

## 6. Configuring TLS for Spring LDAP

### 6.1. LDAPS with a Spring Boot SSL Bundle

Example endpoint and bundle config:

~~~yaml
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: uid=app-service,ou=services,dc=example,dc=org
    password: ${LDAP_SERVICE_BIND_PASSWORD}
    ssl:
      bundle: ldap-directory
~~~

The **ldap-directory** bundle must be defined in Spring Boot's SSL bundle configuration with trust material matching the LDAP server's CA chain. Exact bundle properties depend on the bundle type (JKS/PKCS12 or PEM) and Spring Boot version.

If the application defines a custom **LdapContextSource** bean, auto-configuration SSL properties do not automatically apply to that bean. Verify the actual active bean uses the new trust material—do not inspect only the YAML file.

Never put passwords on the command line, in source control, or in logs. The password placeholder must resolve from a secret manager or equivalent secure store.

### 6.2. StartTLS with a Custom `SSLContext`

The following example builds an `SSLContext` from a PKCS12 truststore and passes its socket factory to Spring LDAP's StartTLS strategy:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;

import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.DefaultTlsDirContextAuthenticationStrategy;

@Configuration
public class DirectoryStartTlsConfiguration {

    @Bean
    SSLContext directorySslContext(
            Path trustStorePath,
            char[] trustStorePassword) throws Exception {

        KeyStore trustStore = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(trustStorePath)) {
            trustStore.load(input, trustStorePassword);
        }

        TrustManagerFactory trustManagers =
            TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm()
            );
        trustManagers.init(trustStore);

        SSLContext sslContext = SSLContext.getInstance("TLS");
        sslContext.init(
            null,
            trustManagers.getTrustManagers(),
            new SecureRandom()
        );
        return sslContext;
    }

    @Bean
    DefaultTlsDirContextAuthenticationStrategy startTlsStrategy(
            SSLContext directorySslContext) {
        DefaultTlsDirContextAuthenticationStrategy strategy =
            new DefaultTlsDirContextAuthenticationStrategy();
        strategy.setSslSocketFactory(
            directorySslContext.getSocketFactory()
        );
        strategy.setShutdownTlsGracefully(false);
        return strategy;
    }
}
~~~

This assumes the application supplies **trustStorePath** and **trustStorePassword** via secure config/secret providers. Never store truststore passwords in source control or log them. For mutual TLS client certificates, pass an appropriate `KeyManager` array to **SSLContext.init**; the example above configures client-side trust only.

Wiring the strategy into **LdapContextSource**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.core.support.DefaultTlsDirContextAuthenticationStrategy;

@Configuration
public class DirectoryContextSourceConfiguration {

    @Bean
    LdapContextSource directoryContextSource(
            DefaultTlsDirContextAuthenticationStrategy startTlsStrategy) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldap://directory.example.org:389");
        source.setBase("dc=example,dc=org");
        source.setUserDn(
            "uid=app-service,ou=services,dc=example,dc=org"
        );
        source.setPassword(loadServicePassword());
        source.setAuthenticationStrategy(startTlsStrategy);

        // Disable native JNDI pooling; can be wrapped with a dedicated Spring LDAP pool.
        source.setPooled(false);
        return source;
    }

    private String loadServicePassword() {
        return System.getenv("LDAP_SERVICE_BIND_PASSWORD");
    }
}
~~~

Verify **setAuthenticationStrategy** and the strategy type against your application's Spring LDAP version. When using StartTLS, test both TLS setup and TLS shutdown because directory servers differ in behavior.

### 6.3. Pool Configuration

If using Spring LDAP pooling, wrap the TLS-configured `ContextSource` with a Spring LDAP pool. Never enable native JNDI pooling on `ContextSource` at the same time. Verify:

- The pool holds only connections created under the current trust configuration.
- Pool validation is not mistaken for re-verifying certificates.
- Whenever truststore or `SSLContext` changes, the old pool is drained and destroyed.
- Active contexts finish within a deadline before the old pool closes.
- The new pool has appropriate validators and borrow bounds.

## 7. Verifying Certificates Before Modifying the Application

### 7.1. Checking Endpoint and Chain with OpenSSL

For LDAPS:

~~~bash
openssl s_client \
  -connect directory.example.org:636 \
  -servername directory.example.org \
  -showcerts \
  -verify_return_error
~~~

For StartTLS if your OpenSSL build supports LDAP STARTTLS:

~~~bash
openssl s_client \
  -connect directory.example.org:389 \
  -starttls ldap \
  -servername directory.example.org \
  -showcerts \
  -verify_return_error
~~~

Inspect the leaf certificate and SAN, subject/issuer and validity dates, full chain sent by the server, verify return code, SNI hostname, and whether all backend nodes serve the new certificate.

An OpenSSL check does not prove the JVM truststore uses the same trust anchors or hostname verification policy. It serves as an independent endpoint check.

### 7.2. Inspecting the Truststore with `keytool`

~~~bash
keytool -list -v \
  -keystore /secure/path/ldap-truststore.p12 \
  -storetype PKCS12
~~~

Verify alias, subject, issuer, validity, and fingerprint. Never put truststore passwords on the command line or in shell history; use interactive prompts or environment-appropriate secret providers.

### 7.3. Testing with an LDAP Client

An OpenLDAP client Bind test helps isolate server issues from application issues:

~~~bash
ldapwhoami \
  -H ldaps://directory.example.org:636 \
  -x \
  -D "uid=app-service,ou=services,dc=example,dc=org" \
  -W
~~~

With StartTLS:

~~~bash
ldapwhoami \
  -H ldap://directory.example.org:389 \
  -ZZ \
  -x \
  -D "uid=app-service,ou=services,dc=example,dc=org" \
  -W
~~~

**-W** prompts interactively for the password. Never use **-w password** in scripts or command history. Ensure the LDAP client uses the proper CA trust configuration and hostname verification; otherwise results may differ from the JVM.

## 8. Distinguishing Bind Failures from TLS Failures

| Symptom | Primary Suspect | How to Verify |
| --- | --- | --- |
| SSLHandshakeException | Chain, trust anchor, protocol/cipher, or certificate | Inspect cause chain and endpoint certificate |
| CertPathValidatorException | Chain does not reach trust anchor or certificate policy | Check CA/intermediate and truststore |
| CertificateExpiredException | Expired or not-yet-valid leaf/intermediate/root | Check validity on every node |
| SSLPeerUnverifiedException | Hostname/certificate peer verification | Compare SAN against client hostname |
| LDAP code 49 / AuthenticationException | DN/password/account policy | Test fresh Bind with current credential |
| CommunicationException | Network/TLS/provider wrapped together | Inspect nested cause and endpoint connectivity |
| Pool borrow timeout | Pool exhausted or context leak | Check active/idle/waiters and operation duration |
| Fresh Bind succeeds, repository still fails | Service account lacks ACL or repository uses old pool | Check service identity and pool generation |
| Old connections work, new connections fail | Credential/trust rotation not picked up by new processes | Open new connection and compare secret/trust version |

Not all TLS errors produce identical exception classes across JVM providers, LDAP servers, and Spring LDAP versions. Record exception class/cause class, operation, and endpoint alias rather than parsing message strings into rigid conclusions.

## 9. Zero-Downtime Certificate Replacement Workflow

### 9.1. Preparing Trust Overlap

When both the old CA and new CA can be trusted during a transition period:

1. Verify the new CA through an authoritative administrative channel.
2. Add the new CA alongside the old CA in the truststore per policy.
3. Verify fingerprints and chains.
4. Build a new `SSLContext` from the updated truststore.
5. Create a new pool/instance and trigger fresh handshakes.
6. Verify every LDAP endpoint serves an accepted chain.
7. Shift traffic to the new pool.
8. Once all nodes have rotated, remove the old CA as scheduled.

Trust overlap is safe only while both old and new CAs remain organizationally trusted. Never add unverified certificates just to make handshake errors go away.

### 9.2. Blue-Green Pool or Rolling Restart

Deployment model:

~~~text
Pool A / generation 17
  SSLContext trust version = 4
  service credential version = 12
  active borrowers = 3

        prepare

Pool B / generation 18
  SSLContext trust version = 5
  service credential version = 13
  new TLS handshakes = PASS
  new Bind = PASS
  smoke Search = PASS

        switch traffic

Pool A
  stop new borrows
  wait active borrowers
  close idle contexts
  destroy pool
~~~

Log non-sensitive generation/version IDs in logs and metrics. Never log passwords, private keys, or truststore contents.

### 9.3. Rollback

If the new pool fails its smoke test:

- Keep the old pool if the old certificate/password is still valid.
- Avoid splitting traffic partially when state is uncertain.
- Inspect truststore, hostname, secret version, and endpoint alias.
- Fix configuration and build a new generation.
- If the old certificate was revoked or old password invalidated, never roll back to invalid credentials/certificates; execute the approved recovery plan instead.

## 10. Workflow When Password and Certificate Rotate Together

When both rotations fall in the same window, change one layer at a time to isolate failures accurately:

1. Verify the endpoint certificate with an independent TLS tool.
2. Update trust material and build a new `SSLContext`/pool.
3. Verify the new TLS handshake succeeds.
4. Run a fresh Bind with current service credentials.
5. Update the service password and build the next pool generation if needed.
6. Verify a fresh Bind with the new credentials.
7. Run Search/operation smoke tests.
8. Switch traffic and drain the old pool.
9. Monitor metrics, error rates, and directory audits.
10. Revoke old trust/credentials on the agreed schedule.

Whenever possible, do not change CA, endpoint, service DN, and password in a single rollout. If simultaneous rotation is unavoidable, track each version explicitly and run separate checks for TLS and Bind.

## 11. Observability for Rotation

Emit safe, traceable fields:

| Field/Metric | Meaning |
| --- | --- |
| directoryAlias | Logical directory being called |
| endpointAlias | Verified node/endpoint alias |
| poolGeneration | Current pool generation |
| credentialVersion | Secret version ID, not the secret |
| trustVersion | Trust material version ID |
| operation | BIND, SEARCH, MODIFY, or HEALTH_CHECK |
| tlsHandshakeOutcome | SUCCESS/FAILED/NOT_ATTEMPTED |
| bindOutcome | SUCCESS/REJECTED/UNKNOWN |
| exceptionClass | Controlled exception class |
| causeClass | Controlled cause class |
| durationMs | Operation duration |
| poolActive / poolIdle | Borrowed / idle context counts |
| poolWaiters | Requests waiting for a context |
| rotationGeneration | Active rotation rollout |

Never log passwords, raw DNs, Bind environments, private keys, raw certificate PEMs, or truststore passwords. Never use usernames/emails as metric labels.

### 11.1. Metrics to Monitor

- TLS handshake failure count per endpoint alias.
- Bind rejection count per directory alias and operation class.
- New connection creation rate.
- Pool active/idle/waiters and borrow latency.
- Error rate before and after traffic switch.
- Instance count still running old trust/credential versions.
- Remaining active contexts in the draining pool.
- Rate of stale connections evicted by validators.

A validator may increase context eviction when the server closes idle connections, yet it cannot replace a fresh Bind to test a new password or force a new TLS handshake on an open connection.

## 12. Rotation Test Matrix

Execute in an integration/staging environment with dedicated test accounts and certificates. Tests may require a real LDAP server or TLS-enabled container; simply mocking exceptions cannot verify handshakes, Binds, and pool lifecycles.

| ID | Scenario | Outcome to Verify |
| --- | --- | --- |
| ROT01 | Fresh Bind with current password | Succeeds |
| ROT02 | Fresh Bind with old password after rotation | Rejected per directory policy |
| ROT03 | Fresh Bind with new password | Succeeds |
| ROT04 | Pool still holds contexts bound with old password | Verify server's old-session behavior |
| ROT05 | Pool validator runs on old session | Do not treat result as proof of new password |
| ROT06 | `getContext(principal, credentials)` with new password | Fresh Bind succeeds |
| ROT07 | `getContext` with wrong password | Classified as authentication rejection |
| ROT08 | Secret manager updated, process not reloaded | Old `credentialVersion` detected |
| ROT09 | New pool generation uses new password | Bind and smoke operations succeed |
| ROT10 | Drain old pool with active borrowers | In-flight requests finish within deadline |
| ROT11 | Destroy old pool | Idle contexts closed, no further borrows |
| ROT12 | Leaf certificate renewed under same CA | New handshake succeeds |
| ROT13 | Certificate chain uses newly trusted CA | New handshake succeeds |
| ROT14 | Truststore missing new CA | Handshake fails with TLS classification |
| ROT15 | Intermediate certificate missing | Chain validation catches error |
| ROT16 | Expired certificate | Handshake fails; validation never bypassed |
| ROT17 | SAN mismatch with hostname | Hostname verification rejects |
| ROT18 | DNS/endpoint alias changed with old SAN | Mismatch detected |
| ROT19 | Truststore file updated while old `SSLContext` stays alive | Old connections do not adopt new trust managers |
| ROT20 | New `SSLContext` and new connection created | New trust material applied |
| ROT21 | StartTLS with updated truststore | Handshake succeeds on new connection |
| ROT22 | LDAPS with updated SSL bundle | Auto-configured ContextSource uses new bundle |
| ROT23 | Custom ContextSource alongside SSL bundle properties | Verify custom bean configures TLS explicitly |
| ROT24 | Native pooling disabled with StartTLS | TLS lifecycle operates cleanly |
| ROT25 | Spring LDAP pool wrapping StartTLS ContextSource | Borrow/return and TLS shutdown work properly |
| ROT26 | Replica A updated password, replica B lagged | Different Bind outcomes per endpoint detected |
| ROT27 | Simultaneous password change and certificate rotation | Separate TLS vs. Bind checks isolate failure |
| ROT28 | New pool fails health check | Traffic stays on old pool while still safe |
| ROT29 | Old pool drained, old credential revoked | No requests still use old credential |
| ROT30 | Rollback after failed switch | Reverts only to still-valid credential/certificate |
| ROT31 | Repeated Bind failures | Rate limit/lockout not amplified by blind retries |
| ROT32 | LDAP server closes idle connection | Validator evicts stale connection |
| ROT33 | Pool exhausted during drain | Requests wait within timeout, never hang forever |
| ROT34 | TLS hostname verification enabled | No trust-all or NoopHostnameVerifier present |
| ROT35 | Logs during failed rotation | No passwords, raw DNs, PEMs, or private keys |
| ROT36 | Multiple instances running different generations | Unrotated instances clearly identifiable |
| ROT37 | Rolling restart completes | Zero instances remain on old trust/credential version |
| ROT38 | User password rotation | Fresh user Bind tested separately without altering service pool |
| ROT39 | Service account rotation | New repository pool uses exact service identity |
| ROT40 | Rotation completion | Error rates, pool metrics, and audits return to steady state |

## 13. Troubleshooting Checklist

### When Bind Fails After a Password Change

1. Check TLS handshake first; confirm connection reaches the right endpoint.
2. Verify the process is running with the new secret version.
3. Verify the service DN/principal and account status.
4. Use **getContext(principal, credentials)** to attempt a fresh Bind.
5. If the fresh Bind succeeds yet repositories fail, inspect pool generation and service identity.
6. Drain/recreate the pool to purge old contexts.
7. Check replica/replication lag and account lockout policies.
8. Never log passwords or repeatedly retry wrong passwords.

### When TLS Fails After Certificate Replacement

1. Fetch the certificate chain from the exact endpoint and port.
2. Verify validity, issuer, SAN, and fingerprint via a trusted channel.
3. Inspect the truststore actually used by the JVM/process.
4. Check for missing intermediates or the new CA.
5. Check whether the client hostname matches the SAN.
6. Identify LDAPS vs. StartTLS and verify the right mechanism is configured.
7. Create a new `SSLContext`/socket factory.
8. Create a new connection/pool or perform a rolling restart.
9. Run TLS handshake, fresh Bind, and smoke operations.
10. Never disable hostname verification or fall back to plaintext.

## 14. Common Design Mistakes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Updating only the secret manager | Process may still run with old secret | Track secret version and reload/restart |
| Running only pool validation after password rotation | Old sessions may still stay bound | Test a fresh Bind and drain the pool |
| Using dynamic AuthenticationSource with service pool | Pool may reuse contexts from earlier credentials | Keep service identity fixed or replace pool |
| Using service pool to verify user passwords | Mixes identities and lifecycles | Separate user Bind via `getContext(principal, credentials)` |
| Replacing truststore file expecting `SSLContext` auto-reload | Old trust managers remain active | Create new `SSLContext`/socket factory |
| Keeping old TLS connections after certificate rotation | Open connections do not re-handshake | Open new connections and rotate the pool |
| Checking chain only, skipping hostname | Risk of connecting to wrong endpoint | Enforce hostname verification |
| Importing leaf certificates indiscriminately | Hard-to-manage truststore and wrong trust scope | Follow approved CA/pinning policy |
| Disabling trust/hostname verification | Enables MITM attacks | Fix chain, SAN, or truststore |
| Falling back from LDAPS to plaintext LDAP | Exposes credentials and data | Fail closed |
| Rotating password and certificate together without versions | Hard to isolate which layer failed | Version both and test each layer |
| Draining pool by immediately killing active contexts | Aborts in-flight requests | Stop borrows, wait, close idle, destroy |
| Retrying Bind failures endlessly | Account lockout and log flooding | Never retry credential rejections |
| Assuming Bind success guarantees right ACLs | Search/Modify can still be denied | Run smoke operations matching required permissions |

## 15. Self-Check Questions

1. **How do TLS handshake and LDAP Bind differ?** TLS verifies certificates/establishes the channel; Bind authenticates the LDAP identity over that channel.
2. **If the handshake fails, has Bind occurred yet?** Usually no; the client has no TLS channel over which to send Bind.
3. **Why can old connections keep working after password rotation?** Previously bound sessions may remain authenticated on the server until closed or revoked.
4. **What does pool validation prove?** That an existing connection still responds to the validator operation; it does not prove a new password is accepted.
5. **When is `getContext(principal, credentials)` useful?** When opening a fresh Bind with specific credentials, such as verifying a new password.
6. **What does Spring LDAP pooling assume about credentials?** That read-only/read-write contexts under a pool key share stable environment/credentials.
7. **Should dynamic user credentials go into the service pool?** No; user authentication should open its own Bind and close the context.
8. **Does replacing the truststore file update an active `SSLContext`?** No; trust managers are bound when `SSLContext` initializes.
9. **Why must new connections be opened after certificate rotation?** Certificates are verified during the handshake; open connections do not automatically re-handshake.
10. **If the trust chain is valid yet hostname fails, should the connection proceed?** No; hostname verification must still reject it.
11. **How do LDAPS and StartTLS differ?** LDAPS negotiates TLS immediately on socket open; StartTLS upgrades an LDAP connection afterward.
12. **Does a Spring Boot LDAP SSL bundle configure StartTLS automatically?** No; LDAP SSL bundles apply to LDAPS; StartTLS requires a dedicated TLS authentication strategy.
13. **Why disable native JNDI pooling with StartTLS?** The TLS strategy must manage connection lifecycle; native pooling can hold unsuitable contexts/TLS state.
14. **Can trust-all fix a certificate rotation issue?** No; update trust material and keep hostname verification enabled.
15. **If a fresh Bind succeeds yet repositories fail, what do you check?** Old pool, service identity, ACLs, and which `ContextSource` the repository uses.
16. **What if different replicas return different Bind results?** Check replication and endpoint routing; never retry bad passwords repeatedly.
17. **When should you perform a rolling restart?** When the process cannot safely swap `SSLContext`/pools at runtime.
18. **Beyond Bind, what must be verified after rotation?** Search/operation smoke tests, pool metrics, endpoint versions, and directory audits.

## References

- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html)
- [Spring LDAP — PooledContextSource API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/pool2/factory/PooledContextSource.html)
- [Spring LDAP — ContextSource API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/ContextSource.html)
- [Spring LDAP — Configuration and TLS](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring LDAP — DefaultTlsDirContextAuthenticationStrategy API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/DefaultTlsDirContextAuthenticationStrategy.html)
- [Spring Boot — LDAP SSL configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [Java Secure Socket Extension (JSSE) Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html)

**Key takeaway:** Password rotation and certificate rotation impact two separate layers. A fresh Bind tests the new credential; a fresh TLS handshake tests the truststore, certificate chain, and hostname. Previously bound or TLS-handshaken contexts may keep running, so pool validation cannot substitute for those two fresh checks. After updating secrets or trust material, spin up a new pool/`SSLContext` generation, verify handshake, Bind, and core operations, shift traffic, and drain the old pool. Never disable hostname verification, never fall back to plaintext, and never log passwords or private keys.
