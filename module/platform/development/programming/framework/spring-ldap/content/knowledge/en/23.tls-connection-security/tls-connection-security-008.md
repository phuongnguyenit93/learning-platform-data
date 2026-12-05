# Certificate and Secret Rotation for Spring LDAP Connections

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between rotating **LDAP server certificates**, **application-side CA/truststores**, **client certificates/private keys used for mutual TLS**, and **service account bind passwords**.
2. Create a transition plan with an overlap window, pre-checks, post-checks, and a rollback plan without disabling TLS verification.
3. Understand the roles of `ContextSource`, `LdapTemplate`, `LdapClient`, LDAP authentication, LDAPS, StartTLS, SSL contexts, and connection pooling during credential changes.
4. Test genuine **fresh** connections to confirm the new certificate/truststore/secret is active; avoid mistaking existing open connections for reloaded configuration.
5. Classify TLS handshake failures, missing CAs, hostname mismatches, bind errors, expired secrets, and connections still holding old credentials.
6. Write runbooks, tests, and secret management procedures suited for production LDAP systems.

> **Principle:** “The certificate file was replaced” or “the secret was updated in the secret manager” does not mean the Java process is using the new material. You must verify **what the server is presenting, what the JVM trusts, which identity connections are using, and whether a connection pool is holding onto old sessions**.

## 1. Four Things Commonly Lumped Together as “LDAP Certificates/Secrets”

A Spring LDAP system can use several distinct types of security material:

| Material | Who Owns / Uses It? | Purpose | What Needs Updating During Rotation |
| --- | --- | --- | --- |
| **LDAP server certificate and private key** | LDAP server / TLS load balancer | Proves identity of endpoint `ldap.example.org`; encrypts the channel | Endpoint issues new certificate and sends the complete certificate chain |
| **CA certificate / truststore** | Java application acting as TLS client | Verifies signature chain of the LDAP server certificate | JVMs/SSL contexts must trust the new CA before the server switches chains |
| **Client certificate and private key** (only when using mTLS) | Spring LDAP application | Proves client identity over TLS; can pair with SASL EXTERNAL | Client keystore/key material and LDAP server-side trust policy |
| **Service account bind secret** | Application and LDAP identity management system | Authenticates directory reader or writer account via LDAP bind | Password/token issued by identity system, `ContextSource` config, all bound sessions |

**Public certificates** such as server leaf/CA certs are not passwords; **private keys**, keystore passwords, and service bind passwords are secrets. Adding a public certificate to a truststore requires verifying its provenance and fingerprint per PKI procedures, because mistakenly adding a malicious CA widens the trust domain.

Certificate rotation and password rotation are **two independent operations**. A valid certificate does not prove the reader bind password is correct; bind success does not prove TLS certificate/hostname validation is enforced securely. Therefore, health checks must verify both **TLS and actual LDAP permissions**.

## 2. Architectural Context: Where Are Certificates Used?

Suppose a Spring Boot/Spring LDAP application accesses LDAP with the following structure:

```text
Spring application instances A/B/C
  ├─ ContextSource: ldaps://ldap.example.org:636
  ├─ Trust material: current CA / next CA
  ├─ Bind identity: cn=directory-reader,ou=service-accounts,...
  ├─ Reader secret: from secret manager/deployment secret
  ├─ LdapTemplate, LdapClient, Repository/ODM
  └─ Possible LDAP connection pool
              │
              │ TLS handshake / LDAP bind
              ▼
       LDAP DNS / TLS endpoint
              │
        LDAP server / replicas
              ├─ Server certificate + private key
              ├─ Certificate chain
              ├─ Identity directory / user entries
              └─ ACLs / bind secret
```

**LDAPS flow:** the client opens TCP to `ldaps://...:636`; the TLS handshake verifies the certificate before any LDAP operations; the client then sends LDAP bind over the TLS channel.

**StartTLS flow:** the client opens a plain LDAP connection to `ldap://...:389`, sends the LDAP StartTLS extended operation to upgrade **the same connection** to TLS, verifies the certificate, and only then sends a simple bind with a password. Never send a password before StartTLS succeeds, and never fall back to cleartext LDAP if the upgrade fails.

```mermaid
sequenceDiagram
    participant A as Spring LDAP client
    participant D as LDAP TLS endpoint
    A->>D: TCP connect
    Note over A,D: LDAPS: immediate TLS; StartTLS: negotiate TLS before bind
    D-->>A: Server certificate + chain
    A->>A: Verify chain, validity, SAN/hostname, trust
    alt Valid TLS
        A->>D: LDAP bind with reader identity + secret
        D-->>A: Bind accepted / rejected
        A->>D: Search/modify per ACLs
    else Invalid certificate
        A--xD: Abort connection, do not send secret
    end
```

**Already-open connections** generally continue using the previously negotiated TLS session; rotating the server certificate immediately affects **new TLS handshakes**, rather than “swapping certificates” inside an active connection. A pool can make checks pass even though the JVM cannot establish a new connection with the next chain. Therefore, every rotation must test a **fresh connection**.

## 3. Planning Before Rotation

### 3.1. Capturing Current State

Before a change, record the following information (without recording private keys/passwords):

| Item | Examples to Confirm |
| --- | --- |
| Endpoint names | `ldap.example.org`, list of backup endpoints or load balancers |
| Protocol and port | LDAPS `636` or StartTLS `389` |
| Certificate identity | DNS SAN, issuer, serial/fingerprint, `notBefore/notAfter` dates |
| Chain and trust | Which root/intermediates the server sends; which truststore the JVM actually uses |
| Platform versions | Java runtime, Spring LDAP, Spring Boot, and SSL bundle mechanism if applicable |
| Bind identity | Reader or service account DN; secret source; granted ACLs |
| Connection lifecycle | JNDI native pooling, Spring LDAP `PoolingContextSource`, timeout/idle eviction |
| Replicas and rollout | How many LDAP endpoints, applications, and instances connect |
| Observability | TLS handshake failures, bind failures, operation latency, pool borrow errors, login success |
| Recovery plan | Until when previously approved material remains valid; who executes rollback |

Do not use the leaf certificate expiration date as the sole trigger for changes. Leave enough time to **deploy trust first**, confirm all instances loaded it, and only then rotate servers. For service secrets, the schedule also depends on whether the LDAP server supports a window where **both old and new secrets are valid simultaneously**.

### 3.2. Defining Completion Criteria

A successful rotation must satisfy **all of the following simultaneously**:

1. **Fresh** TLS connections to all endpoints genuinely validate the new chain and target hostname.
2. LDAP bind using the authorized reader identity succeeds, with **no** anonymous fallback.
3. Test searches within the allowed base/scope return expected results per ACLs; if the application authenticates users, the search-then-bind path still works.
4. No instances/truststores/credential stores remain on about-to-be-revoked material past the cutover point.
5. Handshake/bind/timeout error rates do not spike abnormally; pools do not retain failed sessions or sessions bound with old credentials past allowed thresholds.
6. Old secrets are deactivated once all clients are confirmed migrated, per directory capabilities.

Never put passwords, private keys, session cookie values, JNDI environment maps, or raw bind requests into verification logs. You may log **certificate fingerprints**, issuer, timestamps, node names, and standardized result codes for auditing.

## 4. Rotating Server Certificates While the CA Remains Unchanged

If both the old and new certificates verify against the **same trust anchor** already in the JVM, routine renewal normally **does not require adding a CA to the truststore**. However, verify that:

- The new certificate has a **Subject Alternative Name (SAN)** matching the exact DNS name the application connects to, e.g., `ldap.example.org`.
- The chain sent by the server includes all required intermediates; do not assume all clients fetch intermediates automatically.
- `notBefore`, `notAfter`, key usage, extended key usage, and algorithms are supported by the Java runtime/server.
- Certificate and private key on the server match; private keys are never logged, copied into repositories, or transferred over insecure channels.
- The load balancer and every LDAP replica have all been updated; a single stale node can cause intermittent errors.

### Typical Leaf Certificate Replacement Flow

1. Issue the new certificate and verify SAN/chain/issuer per PKI policy; deploy to a **test environment**.
2. Test a **fresh** LDAPS or StartTLS connection from a Java runtime using the production trust configuration.
3. Prepare per-endpoint/load-balancer certificate replacement as supported by the platform, keeping remaining endpoints available while rotating node by node.
4. Cut over one endpoint or small canary group first, verifying handshake, bind, and search; then update remaining nodes.
5. Close/evict old sessions on a controlled schedule so clients initiate fresh handshakes. Avoid dropping all connections simultaneously and causing a load spike.
6. Monitor errors and confirm every node serves the right chain; conclude after all client groups are verified.

**Rollback:** If the old certificate is still valid, approved, and its private key has not been compromised, you can restore the previous server config per runbook. If the old certificate expired or was revoked due to private key compromise, **never roll back to it**; replace it with another safe certificate. If failures stem from missing intermediates or a wrong SAN, fix the chain/certificate rather than disabling hostname verification.

## 5. Rotating CAs or Truststores: Deploy Trust Before Changing the Server

Changing CAs carries higher risk than same-CA renewal because Java clients may not trust the new chain. A common approach is **trust overlap**:

```text
Phase A                       Phase B                       Phase C
LDAP server: old chain        LDAP server: new chain        LDAP server: new chain
JVM trust:   old + new        JVM trust:   old + new        JVM trust:   new
       │                           │                             │
       └─ Rollout trust ──────────>└─ Switch server ────────────>└─ Revoke old CA
```

**Sequence:**

1. Obtain the new CA certificate via a trusted PKI channel; verify the fingerprint out-of-band and check trust scope. Avoid importing random leaf or CA certs from unverified emails.
2. Build a truststore containing **both old CA and new CA** (if security conditions permit) and deploy it to every application JVM. Synchronize clusters, background jobs, and secondary services using LDAP.
3. **Force clients to load the new truststore** via a mechanism supported by your version, typically a rolling restart/recreation of `ContextSource` and connection pools. Merely updating the file on disk does not prove the active `TrustManager` reloaded it.
4. Test clients against a staging endpoint serving the new chain, including hostname verification and LDAP bind. If pre-testing the new endpoint isn’t possible, plan an appropriate canary.
5. Switch the server certificate chain endpoint by endpoint, confirming both old and new clients connect.
6. Once certain no server or client needs the old CA, remove the old CA from the truststore, roll out again, and verify fresh handshakes.

Do not keep **both old and new CAs indefinitely** merely for operational convenience; a revoked or untrusted old CA must be removed per security requirements. Also avoid expanding the truststore to unrelated internal CAs without justification and approval.

### Spring Boot Configuration Example with SSL Bundle for LDAPS

With **Spring Boot versions supporting LDAP SSL bundles**, you can bind a trust bundle to the auto-configured `LdapContextSource`. Example PKCS12 truststore:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_READER_DN}
    password: ${LDAP_READER_PASSWORD}
    ssl:
      bundle: ldap-client
  ssl:
    bundle:
      jks:
        ldap-client:
          truststore:
            location: file:/run/secrets/ldap-truststore.p12
            password: ${LDAP_TRUSTSTORE_PASSWORD}
            type: PKCS12
```

The placeholders above mean pulling secrets from deployment configuration; **never put real passwords** in YAML files. This `truststore` is for **trusting the server**; a client certificate for mTLS is **separate** material, typically placed in a `keystore` and accepted by the server.

**Limits to Remember:**

- `spring.ldap.ssl.bundle` exists in newer Spring Boot versions; on older versions use the truststore/`SSLSocketFactory` configuration supported by that version. Check dependencies before copying properties.
- This property applies to **LDAPS**; Spring Boot documentation explicitly notes this bundle is not used to auto-configure **StartTLS**. For StartTLS, configure `DirContextAuthenticationStrategy` and an appropriate socket factory/TLS context.
- If the application declares a **custom `LdapContextSource` bean**, auto-configuration from `spring.ldap.ssl.bundle` does not automatically apply to that bean.
- Spring Boot supports reloading SSL bundles for certain consumers, currently documented for consumers like **Tomcat and Netty**. Do not assume an LDAP `ContextSource` or already-open `DirContext` instances will automatically pick up a new truststore when files change.

### External JSSE Configuration

In projects using default JNDI/JSSE, the JVM can receive a specified truststore **at startup**:

```text
-Djavax.net.ssl.trustStore=/run/secrets/ldap-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
```

The password to open the truststore must be supplied via the runtime environment’s secret-protection mechanism; **never** place secrets on the command line or print `JAVA_TOOL_OPTIONS` containing passwords into logs. Verify that the JVM actually uses the intended truststore, as libraries may supply their own `SSLContext` or socket factory.

**Reload Warning:** these system properties are **not a live-reload API**; existing `SSLContext`, `TrustManager`, and open connections may retain previously loaded material. The most testable option is deploying the new truststore and performing a **rolling restart** of application instances, closing/draining old connection pools per system design.

## 6. StartTLS and mTLS: Two Cases Requiring Dedicated Planning

### 6.1. StartTLS Differs from LDAPS in When the Channel Upgrades

In Spring LDAP, `DefaultTlsDirContextAuthenticationStrategy` performs **StartTLS** and then uses SIMPLE bind with the reader DN/password over the protected channel. `ExternalTlsDirContextAuthenticationStrategy` also uses StartTLS but can authenticate via **SASL EXTERNAL**, relying on a configured client certificate.

Example StartTLS configuration with simple bind (do not combine with an `ldaps://` URL):

```java
package example.directory;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.DefaultTlsDirContextAuthenticationStrategy;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapStartTlsConfig {
    @Bean
    LdapContextSource contextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldap://ldap.example.org:389");
        source.setBase("dc=example,dc=org");
        source.setUserDn(System.getenv("LDAP_READER_DN"));
        source.setPassword(System.getenv("LDAP_READER_PASSWORD"));

        DefaultTlsDirContextAuthenticationStrategy strategy =
            new DefaultTlsDirContextAuthenticationStrategy();
        source.setAuthenticationStrategy(strategy);

        // Native JNDI pooling must not be used with a StartTLS strategy.
        source.setPooled(false);
        source.setAnonymousReadOnly(false);
        return source;
    }
}
```

This is a **configuration-oriented template**: the application must validate environment variables are non-null/non-empty, configure an appropriate SSL socket factory/trust, verify hostnames and certificates in the real environment, and handle timeouts, secret managers, and lifecycle. `LdapContextSource` is a Spring-managed bean; do not call `afterPropertiesSet()` twice manually.

**Do not pair `DefaultTlsDirContextAuthenticationStrategy` with `ldaps://` thinking “more TLS is safer”**: LDAPS already performs the TLS handshake when opening the connection; StartTLS is an upgrade mechanism on a plain LDAP connection. Choose one mode matching the server and client setup.

### 6.2. Keep Hostname and Chain Verification Intact

Both LDAPS and StartTLS must verify certificates against the exact DNS name used by the application. Never install a `HostnameVerifier` that unconditionally returns `true`, a `TrustManager` that trusts every certificate, or options disabling endpoint identification to paper over CA rotation errors. If an IP/DNS alias mismatches the SAN, issue a certificate with the right SAN or adjust the endpoint name accordingly.

`AbstractTlsDirContextAuthenticationStrategy` allows configuring `SSLSocketFactory` and `HostnameVerifier` for special requirements; by default it uses hostname verification. Customize only with clear justification and ensure the outcome **never weakens TLS validation**.

### 6.3. When Using Mutual TLS / SASL EXTERNAL

If the LDAP server requires a **client certificate**, rotation is two-way:

1. The client must **trust** the new server certificate/CA.
2. The server must **trust** the new client certificate/CA.
3. The client must hold the **matching private key** for the new certificate; keystore and secret files must have tight permissions.
4. If using SASL EXTERNAL, mapping from certificate subject/SAN to the LDAP authorization identity must be supported and tested on the server—never assume a successful TLS handshake grants directory permissions.

Recommended order: distribute the new client CA to the LDAP server first; if policy permits, have the server temporarily accept **both old and new client certificates/issuers**; next update keystores and restart/recreate client connections instance by instance; finally revoke old trust. If an old private key was compromised, treat it as a security incident and do not maintain an overlap window for rollback convenience.

With `ExternalTlsDirContextAuthenticationStrategy`, rotation is more than swapping a JKS/PEM on disk; `SSLSocketFactory`, `KeyManager`, and pooled `DirContext` instances may still use the previous client certificate. Verify with **fresh handshakes and corresponding authorization checks**, not merely by checking the new file exists.

## 7. Connection Pooling Can Retain Old TLS Sessions or Credentials

Spring LDAP and Java/JNDI have **two distinct pooling mechanisms**. Certificate/secret rotation plans must account for both.

| Mechanism | Characteristics | Risks During Rotation |
| --- | --- | --- |
| No pooling | Each operation or new context can create a fresh connection | More handshakes; new CA/secret errors surface immediately |
| **JNDI native pooling** | JVM-level pool configured via `com.sun.jndi.ldap.connect.pool` and system properties | Live sessions can mask failures of new handshakes/binds; **do not use with StartTLS** |
| **Spring LDAP `PoolingContextSource`** | Pool managing `DirContext` instances with validation/eviction support | Must drain/evict/close pool when changing trust, key material, or identity |
| Custom application pool | May reuse contexts/connections via custom logic | Must specify clearly when credentials reload and when connections are evicted |

Spring LDAP documentation requires **disabling JNDI native pooling when using a TLS authentication strategy (StartTLS)**; if pooling is needed to amortize TLS handshake costs, use Spring LDAP’s `PoolingContextSource` appropriately. Oracle’s JNDI documentation also warns against pooling connections when an application executes StartTLS or changes security identity on a connection, because the provider does not reliably track those state transitions.

**Another warning:** `PoolingContextSource` is unsuitable for wrapping an `LdapContextSource` that uses an `AuthenticationSource` changing identities per user/thread; the pool assumes stable read-only and read-write context identities. It could reuse a context previously bound as another user. **User bind authentication** flows require dedicated connection handling so one user never inherits another user’s session.

### Why Can Checks Yield Misleading Results?

```text
T0: A DirContext is created, handshakes with OLD certificate,
    reader binds with OLD_SECRET; context sits in the pool.
T1: Server rotates certificate, secret manager updates NEW_SECRET.
T2: App borrows the already-open DirContext -> search still succeeds.
T3: Another instance opens a fresh connection -> handshake or bind fails.
T4: Old pool expires / app restarts -> widespread errors suddenly appear.
```

**Lesson:** A ping/search over a pooled context does not prove rotation succeeded. Health checks/tests must establish fresh connections with the intended trust material and credentials, or run after confirming old pools are closed and JVMs have loaded the new config.

During rollout:

- Identify where pools are created and their proper framework **destroy/close lifecycle**; never assume setting `maxIdle=0` suffices to close active connections.
- Stop sending new operations to the target instance, wait for in-flight operations to finish, and drain/close the pool per application strategy.
- Redeploy config and restart process/`ContextSource` so fresh instances open new connections; verify handshake, bind, and search.
- For clusters, roll instance by instance to limit sudden load spikes on the LDAP server.
- For mTLS or SASL EXTERNAL, verify both client/server chains and the new identity.

`testOnBorrow`/`testWhileIdle` helps detect broken contexts but **does not guarantee** the pool automatically applies new CAs/secrets. Even if an old context can still read the directory, rotation policy may require closing it because it bound with an identity/credential about to be revoked.

## 8. Rotating the LDAP Service Account Password

The password for `cn=directory-reader,ou=service-accounts,dc=example,dc=org` is normally read by Spring LDAP when `ContextSource` initializes at startup. If a secret manager updates the value at runtime, **do not assume** existing beans and `DirContext` instances will pick up the new password.

Every bind secret rotation must answer three questions:

1. Which credentials does the directory currently accept, and for which DN?
2. Which Java sessions have loaded the new secret, and which still hold the old value?
3. Does the pool hold connections bound with the old credential, and when will they be closed?

### 8.1. Preferred Approach When Permitted: Reader Accounts A/B

Instead of changing a single password that forces all clients to update simultaneously, the system can use **two separate service accounts** with equivalent read ACLs, if identity policy permits:

```text
Phase 1
  App A/B/C -> reader-A + secret-A (active)
  LDAP      -> reader-A has read rights, reader-B just provisioned

Phase 2
  Issue secret-B from secret manager
  Test reader-B: bind + search on fresh connection
  Rolling application rollout:
    App A -> reader-B
    App B -> reader-B
    App C -> reader-B

Phase 3
  Confirm no connections/instances remain on reader-A
  Disable reader-A and revoke secret-A
```

**Benefits:** Two identities are valid during the transition; app instances can roll in waves, reducing the risk of a simultaneous outage. **Trade-off:** Requires managing an extra identity/ACL, verifying `reader-B` receives no broader permissions than `reader-A`, and decisively disabling `reader-A`. Never create a second account if directory policy forbids it.

### 8.2. When Only One DN and One Password Are Allowed

Not every LDAP server lets **old password and new password** log in simultaneously during an overlap window. Never assume overlap exists. A practical sequence:

1. Schedule a brief maintenance window or shift traffic to an appropriately prepared backup system.
2. Prepare the **new secret source**, access permissions, client manifests/configs, and rapid rollout plan; do not change the directory yet if clients are not ready.
3. Following approved change procedures, update the password in the directory and in the secret manager, maintaining platform-appropriate ordering/sync.
4. Restart or perform controlled refreshes of instances so `ContextSource` reads the new secret; drain pools of previously bound sessions.
5. Verify reader bind/search over **fresh** connections across every instance group.
6. Confirm old sessions are gone; remove the old secret from configs, artifacts, and unnecessary storage.

Never attempt “dual password” setups if the LDAP product does not support them. If the old password was compromised, **prioritize revoking the old credential** per incident response procedures, accepting controlled downtime if needed to preserve security.

### 8.3. Secret Managers, Environment Variables, and Dynamic Credentials

Common ways secrets are delivered:

| Secret Delivery Method | Does Updating Secret Manager Auto-Update Running Connections? | How to Verify |
| --- | --- | --- |
| Environment variable at process start | **No**, does not alter running process values | Restart/redeploy instances; test fresh bind |
| Mounted secret file | File may update depending on orchestrator | Does code actually re-read the file? Are SSL contexts/pools recreated? |
| Spring config property bound to bean | Does not automatically mutate an initialized `ContextSource` | Verify actual bean refresh mechanism and close old pools |
| Custom `AuthenticationSource` reading from vault per context creation | Can pick up new values for **new contexts**, if coded properly | Test fresh contexts; check caching, vault failures, consistency |
| Rotating credentials via external provider | Depends on provider, directory, and TTL | Test with matching versions and authorized fallback plan |

With a dynamic `AuthenticationSource`, Spring LDAP allows supplying principal/password dynamically instead of static values, yet that **does not** turn old-identity pooled contexts into new ones. Never pair a dynamic `AuthenticationSource` indiscriminately with `PoolingContextSource` when identities can change.

Under **no circumstances** should you log secret values to confirm a change took effect. Log **non-secret** version/revision IDs from the secret manager or deployment timestamps, combined with evidence of successful binds and closed old sessions.

## 9. Verifying Certificates and LDAP Binds with Tools

The following commands are for **authorized test environments or managed endpoints**. They illustrate verification steps only; they contain no real secrets, never disable TLS verification, and never put passwords on the command line.

### 9.1. Inspecting a Certificate File Before Deployment

```bash
openssl x509 \
  -in /secure/staging/ldap-server-new.crt \
  -noout -subject -issuer -dates -fingerprint -sha256 \
  -ext subjectAltName
```

Compare the fingerprint against PKI data confirmed over an independent channel; verify the SAN includes **the exact DNS name clients will use**, validity dates, issuer, and algorithm requirements. This command only inspects the file—it **does not** prove the server deployed the new certificate, the private key matches, or the chain is complete.

### 9.2. Verifying LDAPS with a Fresh TLS Handshake

```bash
openssl s_client \
  -connect ldap.example.org:636 \
  -servername ldap.example.org \
  -verify_hostname ldap.example.org \
  -verify_return_error \
  -showcerts \
  -CAfile /secure/trust/approved-ldap-ca-chain.pem \
  < /dev/null
```

- `-servername` sends SNI if supported by the endpoint; **SNI is not hostname verification**. `-verify_hostname` enforces hostname validation against the expected name.
- `-CAfile` is approved trust material. Never combine `-verify_return_error` with a CA file grabbed arbitrarily off the endpoint itself without verifying provenance.
- `-showcerts` lets you inspect the live chain; never rely solely on the “CONNECTED” line.
- With load balancers/replicas, test each authorized backend individually, because shared DNS may route you to only one node.

### 9.3. Verifying StartTLS

Some OpenSSL builds support `-starttls ldap`:

```bash
openssl s_client \
  -starttls ldap \
  -connect ldap.example.org:389 \
  -servername ldap.example.org \
  -verify_hostname ldap.example.org \
  -verify_return_error \
  -CAfile /secure/trust/approved-ldap-ca-chain.pem \
  < /dev/null
```

Verify both that **StartTLS is accepted** and that the certificate is valid. OpenSSL in your runtime environment may lack the LDAP upgrade option; in that case use a dedicated LDAP client supporting StartTLS and certificate verification—**never** switch to cleartext simple bind.

### 9.4. Verifying Bind/Search Over LDAPS with `ldapsearch`

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=directory-reader,ou=service-accounts,dc=example,dc=org" \
  -W \
  -b "ou=people,dc=example,dc=org" \
  -s base \
  "(objectClass=organizationalUnit)" ou
```

`-W` prompts for the password **interactively**, avoiding `-w actual-password` which can leak via process arguments or shell history. `ldapsearch` uses OpenLDAP client’s **own** trust configuration; success here **does not prove** JSSE/`TrustManager` in the JVM loaded the right truststore. Additional verification from the Java application itself on a fresh connection is required.

With StartTLS, use `-ZZ` to **require** an upgrade before binding:

```bash
ldapsearch -LLL -x -ZZ \
  -H ldap://ldap.example.org:389 \
  -D "cn=directory-reader,ou=service-accounts,dc=example,dc=org" \
  -W \
  -b "ou=people,dc=example,dc=org" \
  -s base \
  "(objectClass=organizationalUnit)" ou
```

In each case, the client must be configured to trust the CA and verify hostnames; for instance, OpenLDAP clients can use `TLS_CACERT` in managed configuration. Never set `TLS_REQCERT never` or equivalent options just to bypass chain errors.

### 9.5. Inspecting the Java Truststore and Fingerprints

```bash
keytool -list -v \
  -keystore /secure/runtime/ldap-truststore.p12 \
  -storetype PKCS12
```

`keytool` prompts for the store password interactively. Check aliases/fingerprints/chains inside **the truststore intended for deployment**, without displaying private keys or pasting passwords in the shell. A clean alias listing only proves **the store file contains the certificate**, not that the JVM is using that file.

## 10. Smoke Testing in Spring LDAP on a Fresh Instance

In Spring LDAP, verification should have two layers:

1. **Transport check:** The client initiates a fresh TLS handshake to the target endpoint, verifying the server chain and hostname.
2. **Directory operation check:** `ContextSource` uses the new reader identity to execute an explicitly permitted LDAP operation, such as reading a known OU entry. This proves not only TLS, but also bind and ACLs.

The integration test example below assumes the test directory has entry `ou=people,dc=example,dc=org` and the reader can read the `ou` attribute. Run the test on a **fresh process/`ContextSource`** that has loaded the intended truststore/secret:

```java
package example.directory;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

@SpringBootTest
class LdapRotationSmokeTest {
    @Autowired
    private LdapTemplate ldap;

    @Test
    void freshClientCanBindAndReadExpectedOu() {
        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.OBJECT)
            .countLimit(1)
            .timeLimit(2000)
            .attributes("ou")
            .where("objectClass").is("organizationalUnit");

        List<String> names = ldap.search(
            query,
            attributes -> attributes.get("ou").get().toString()
        );

        assertEquals(List.of("people"), names);
    }
}
```

With a `ContextSource` base of `dc=example,dc=org`, `base("ou=people")` in the test is a **relative** DN. `OBJECT` inspects only the OU itself, avoiding a full user search; `countLimit` and `timeLimit` limit heavy query risks. Choose a fixture matching the target directory’s ACLs. If the directory forbids reading this OU, pick an **approved sentinel entry**—never relax production ACLs just for tests.

**Important:** If the test runs inside a process with a pre-existing open pool, `ldap.search(...)` may borrow an old context and **fail to** test a new handshake. When proving rotation, start a fresh instance (or close the pool and rebuild trust/`ContextSource` in a verified manner), then run the same probe. If multiple LDAP backends exist, test every endpoint/replica.

### Simple Configuration Example Showing Startup Credential Loading

```java
package example.directory;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class PlainLdapsConfig {
    @Bean
    LdapContextSource ldapContextSource() {
        String readerDn = System.getenv("LDAP_READER_DN");
        String readerPassword = System.getenv("LDAP_READER_PASSWORD");
        if (readerDn == null || readerDn.isBlank()
                || readerPassword == null || readerPassword.isEmpty()) {
            throw new IllegalStateException("LDAP reader credentials missing");
        }

        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://ldap.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setUserDn(readerDn);
        source.setPassword(readerPassword);
        source.setAnonymousReadOnly(false);
        source.setPooled(false);
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
```

This template uses the **default JSSE truststore or JVM-level configuration**; it **does not automatically inherit `spring.ldap.ssl.bundle`** once a custom `LdapContextSource` is declared. In a Spring Boot system where auto-configuration and SSL bundles are active, you usually do not need to declare those two beans manually. Pick **one** clear configuration strategy and avoid mixing them in ways that alter truststore rotation semantics.

In particular, `System.getenv(...)` in the example is read when the bean initializes. Updating a secret outside the process **does not update local variables or existing contexts**. If hot rotation is desired, design a dedicated mechanism to reload secrets, swap authentication sources, open fresh connections, drain pools, and ensure no in-flight transactions are dropped.

## 11. Phased Safe Rotation Runbook

| Phase | Actions | Evidence Required Before Proceeding |
| --- | --- | --- |
| **Preparation** | Inventory endpoints/replicas/Java apps, TLS/Java versions, truststores, secret stores, pools | List of owners, fingerprints, expirations, rollback paths |
| **Preflight** | Check chain/SAN, PKI source, reader permissions; test in staging | Fresh handshake + bind/search succeed |
| **Distribution** | Roll out new CA trust or reader-B to clients; do not switch servers yet during CA migration | Each client group has loaded the new material |
| **Canary** | Switch one endpoint or one app instance, force fresh connection | TLS metrics and LDAP operations normal |
| **Rollout** | Update remaining groups; drain/close pools and perform controlled rolling restarts | Every instance binds/searches under new policy |
| **Revocation** | Remove old CA/identity/secret after overlap ends; revoke compromised certificates | Zero clients remain dependent on old material |
| **Post-check** | Monitor and record non-sensitive revisions/fingerprints | Verification report and completion timestamp |

### Choosing the Right Rollback Strategy by Material Type

| Case | What Rollback Can Do | What Must Never Be Done |
| --- | --- | --- |
| Leaf certificate renewal under same CA, old cert still valid/safe | Restore old certificate on endpoint per procedure | Reuse an expired cert or compromised private key |
| CA migration with both CAs in trust overlap | Revert server to old chain **if permitted**, sync and verify | Disable TLS checks or drop new CA before clients finish migrating |
| New mTLS client certificate, server temporarily accepts both | Temporarily revert client to old key/cert if still safe | Allow a compromised old key to keep authenticating |
| Reader-A to reader-B | Roll app back to reader-A **before disabling reader-A**, if security policy allows | Restore a leaked secret or introduce anonymous fallback |
| Password change on same DN, no overlap | Use approved password reset procedure and deploy synchronously | Assume old password still works or log passwords to debug |

**Halt criteria** must be explicit: stop on handshake failures, hostname mismatches, bind failures, unexpected search ACL errors, or login error rates exceeding service thresholds. Never follow “just finish rolling out and fix later” when touching authentication and identity.

### Monitoring Checklist During a Change Window

Monitor simultaneously:

- **TLS:** handshake errors, `PKIX path building failed`, expired certificates, hostname mismatches, and protocol/cipher negotiation failures.
- **LDAP bind:** `invalidCredentials`, `strongAuthRequired`, account locks, read/search permission errors, timeouts.
- **LDAP operations:** success/failure counts, latency, referral errors, and query timeouts.
- **Pool:** borrowed contexts, idle count, wait times, validation failures, fresh context creation rate.
- **Application:** login success rate, directory-reading worker jobs, latency of LDAP-dependent endpoints.

Record standardized error codes, service names, deployment versions, LDAP endpoints, and certificate fingerprints **without secrets**. Avoid logging JNDI environments (which may contain `java.naming.security.credentials`), passwords, client private keys, or raw authentication requests.

## 12. Post-Rotation Troubleshooting Matrix

| Symptom | Common Cause | Proper Verification Step |
| --- | --- | --- |
| `SSLHandshakeException: PKIX path building failed` | JVM does not trust new chain’s CA/intermediate, wrong truststore | Compare chain/fingerprint, JVM truststore source, test on fresh process |
| `No subject alternative DNS name matching ...` | Connection DNS name missing from SAN | Match `ldaps://host` against SAN; reissue matching cert |
| Certificate `not yet valid` or expired | System clock skew or certificate outside validity window | Check UTC time, `notBefore/notAfter`, and clock sync |
| OpenSSL succeeds but Java fails | OpenSSL and Java use different truststores/hostname policies | Check JSSE SSLContext, bundle, truststore, and Java version |
| Truststore file updated on disk but Java still fails | `TrustManager`/`SSLContext` or pool has not reloaded | Rolling restart/rebuild connections, test fresh handshake |
| LDAP bind fails `invalidCredentials` after secret rotation | New secret not propagated to all instances, directory password differs, or reader locked | Test bind on fresh context, check secret revision without exposing value |
| Empty search despite successful bind | Wrong ACL, base DN, scope, or reader-B permission mismatch | Read sentinel entry, compare reader-A/B ACLs |
| Only some requests fail | Unsynced cluster, DNS hitting multiple backends, pool holding stale connections | Check each LDAP node and each app instance |
| StartTLS fails when pooling is enabled | Native JNDI pool misused or context security state reused | Disable native pooling, use proper Spring LDAP mechanism |
| New client certificate handshakes but SASL EXTERNAL fails | Certificate-to-authorization-identity mapping incorrect | Check server trust, cert identity, SASL EXTERNAL, and ACLs |
| Secret rotated yet old pool still reads | Context bound before secret change is still alive | Drain/close pool, test fresh connection; never treat this as proof the new password works |
| Java app fails to start after bundle configuration | Spring Boot version lacks property or custom `ContextSource` overrides auto-config | Check versions, active beans, and auto-configuration conditions |

Never resolve errors by “switching to `ldap://`” or installing an accept-all `TrustManager`. Doing so can expose user and reader passwords even if the application temporarily regains LDAP access.

## 13. Practice Exercise

An application has three instances **App A, B, C** using `ContextSource` with base `dc=example,dc=org`, reading `ou=people` over `ldaps://ldap.example.org:636`. The directory has two LDAP replicas behind a load balancer, and the apps use connection pools. Operations must execute two changes:

1. Migrate server certificates from **CA-Old** to **CA-New**.
2. Rotate the reader service secret; the system allows creating a second account `reader-B` with the same ACLs as `reader-A`.

**Tasks:**

1. Propose a sequence for JVMs to trust CA-New **before** the two LDAP servers switch chains. Specify exactly when rolling restarts are needed and when fresh handshakes must be tested.
2. Design a procedure to migrate `reader-A` to `reader-B` with at least one overlap phase; state when to disable `reader-A`.
3. Explain why a succeeding `ldapTemplate.search(...)` on App A **does not prove** App A has loaded CA-New or `reader-B`.
4. Write out how to verify the LDAPS certificate/hostname using `openssl s_client` with `-verify_hostname` and `-CAfile`; explain why `-showcerts` alone is insufficient.
5. Propose a Spring LDAP smoke test limited to a single query on `ou=people` with `SearchScope.OBJECT`, `countLimit=1`, `timeLimit=2000`.
6. Handle the situation where App C reports `PKIX path building failed` after one replica switches chains, and App B reports `invalidCredentials` after rotating the reader account. Do not disable TLS verification or fall back to anonymous binds.
7. Build a logging and monitoring checklist ensuring reader passwords, user passwords, private keys, and raw LDAP bind requests are never recorded.

**Suggested Answers:**

- Deploy a truststore containing **CA-Old + CA-New** to App A/B/C; restart and verify each app uses the new trust, then switch server chains replica by replica; finally remove old trust once no dependencies remain.
- Provision `reader-B` with equivalent least-privilege ACLs, test bind/search on a fresh connection, migrate instances one by one to `reader-B`, close old pools, and then **disable `reader-A`** once no instances depend on it.
- Existing connections can keep using previously established TLS/reader bind sessions. A fresh handshake and fresh bind are required to prove the new material is active.
- For `PKIX` on App C, prioritize checking truststore/JSSE/chain and backend nodes; for `invalidCredentials` on App B, prioritize checking secret revision, `reader-B` DN, LDAP account status, pool state, and secret distribution.
- If an old CA/certificate/secret was **compromised** or is no longer trusted, never reuse it for rollback; recover using safe replacement material per incident response procedures.

## 14. References

- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource`, LDAPS, `DefaultTlsDirContextAuthenticationStrategy`, `ExternalTlsDirContextAuthenticationStrategy`, and credentials handling.
- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html): `PoolingContextSource`, validation, eviction, and limits with dynamic `AuthenticationSource`.
- [Spring LDAP — AbstractTlsDirContextAuthenticationStrategy API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractTlsDirContextAuthenticationStrategy.html): socket factory, hostname verifier, and TLS shutdown.
- [Spring Boot — Working with NoSQL Technologies / LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html): `spring.ldap.ssl.bundle` applied to LDAPS and limitations with StartTLS/custom `ContextSource`.
- [Spring Boot — SSL](https://docs.spring.io/spring-boot/reference/features/ssl.html): configuring JKS/PKCS12/PEM bundles, reload behavior, and supported consumers.
- [Oracle JNDI — LDAP Connection Pooling](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/config.html): connection identity and pooling conditions.
- [Oracle JNDI — When Not to Use Pooling](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/pool.html): warnings for StartTLS and changing security state on a connection.
- [Oracle — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html): `SSLContext`, `TrustManager`, `KeyManager`, and TLS verification.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret distribution, lifecycle management, rotation, and revocation.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): LDAP bind and authentication mechanism protection.
