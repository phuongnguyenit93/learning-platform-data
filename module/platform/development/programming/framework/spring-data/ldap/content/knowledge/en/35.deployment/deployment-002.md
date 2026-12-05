# Certificate Packaging and Controlled Truststore Updates

## 1. TLS Deployment Context for Spring Data LDAP

In a **Spring Data LDAP** application, `LdapRepository` and `LdapTemplate` access the directory through Spring LDAP/JNDI's `ContextSource`. Operations such as looking up `uid`, reading `objectClass`, resolving DNs, checking groups, and modifying entries may traverse connections carrying sensitive information or bind passwords. Therefore, in real deployments, the application must **authenticate the LDAP server using TLS** while protecting the exchanged traffic.

Two common ways to establish an encrypted connection:

- **LDAPS:** TLS is established immediately upon connection, typically via `ldaps://ldap.example.org:636`.
- **StartTLS:** starts with a plain LDAP connection (`ldap://...:389`), then upgrades the connection to TLS **before sending credentials or sensitive data**. This is a different mechanism from LDAPS; merely changing the URL does not enable StartTLS.

To authenticate the LDAP server, the Java application must trust one or more **CAs/trust anchors** authorized to sign the server certificate chain. A common error when moving an application across laptops, containers, and production is that the development environment already trusts an internal CA, while the new Java runtime does not have that CA. As a result, the TLS handshake fails even though the hostname, bind account, and LDAP filter are all correct.

**Lesson objectives:** distinguish certificates from truststores, create a dedicated truststore for a Spring Data LDAP application, distribute it safely during deployment, plan CA/certificate rotation without disrupting LDAP queries, and verify/recover when a rollout fails.

> **Principle:** Only add a CA/certificate to a truststore after verifying its origin and fingerprint through an approved independent channel. Never disable certificate chain or hostname verification just to make the application “connect.”

## 2. How Do a Truststore, Keystore, and Certificate Chain Differ?

| Component | What Data Does It Contain? | Role in an LDAP Application |
| --- | --- | --- |
| **Server certificate** | X.509 certificate with public key, DNS names in SAN, validity period, issuer, and signature | Presented by the LDAP server to the client during the TLS handshake |
| **Root CA / issuing CA** | Certificate of the certificate authority, with public key and appropriate signing constraints | Serves as the basis for validating the server certificate chain |
| **Client truststore** | List of certificates/CAs **accepted as trusted** by the application | Used by Java JSSE to build/verify the trust path for the server |
| **Keystore with private key** | Private key along with the certificate chain owned by the connecting party | Needed when the application performs mutual TLS/client certificates; not needed for username/password LDAP bind over LDAPS |
| **Bind credential** | DN/account with password or another authentication mechanism | Checked **after** the encrypted connection and server verification succeed |

A **trust-only truststore** must not contain the LDAP server's private key. Never copy the server's private key into a client application just to “fix a TLS error.”

Java JSSE typically uses truststores in **PKCS12** or **JKS** format. PKCS12 is a common choice for a project-managed truststore; the actual type must match `trustStoreType` or the SSL bundle configuration.

The verification path can be visualized as follows:

```mermaid
flowchart LR
    A["Spring Data LDAP application"] --> B["JSSE / TLS handshake"]
    B --> C["LDAP server presents certificate chain"]
    C --> D["Check signature, validity, and usage constraints"]
    D --> E["Check hostname / SAN"]
    E --> F{"Chain leads to a trusted CA?"}
    F -->|Yes| G["TLS connection + LDAP bind/search"]
    F -->|No| H["Handshake fails"]
```

Java does not merely check “whether a certificate exists in the file”; it also checks the **certification path (PKIX)** and the **endpoint name** according to how the TLS provider/JNDI applies them. A certificate can have a valid signature and still be rejected because the DNS name in `Subject Alternative Name` does not match the LDAP address the application connects to.

### Choosing a Trust Anchor with the Right Scope

If the directory uses an internal CA, import the **CA approved by the PKI team** or the exact designated trust anchor. Avoid bulk-importing certificates downloaded from the network or unrelated CAs, as that widens the entities the application can trust. If a custom truststore is configured instead of the JVM truststore, do not assume the CAs in `cacerts` are also included: custom truststore configuration can **replace** the default CA set, affecting other TLS connections when using JVM-wide JSSE settings.

For multiple LDAP endpoints or load balancers, verify **each actual hostname** and the expected CA chain. The connection URL must match a name present in the certificate's SAN. If the application connects by IP, the certificate must include the corresponding IP SAN entry.

## 3. Preparing a Trusted CA Certificate

### 3.1. Obtaining the Certificate from an Official Channel

Standard procedure before writing to a truststore:

1. Obtain the CA PEM/DER file from the PKI/LDAP administration team or a controlled internal certificate repository.
2. Cross-check the **SHA-256 fingerprint**, subject, issuer, SAN/`Basic Constraints`, validity period, and usage constraints against confirmation from an independent channel.
3. Verify that it is an approved CA/trust anchor for **LDAPS/StartTLS**, not an arbitrary certificate captured from an unverified connection.
4. Record the approval details, fingerprint, permitted trust environments, expiration time, owner, and rollback plan.

Example of inspecting a provided certificate using OpenSSL:

```bash
openssl x509 -in corporate-ldap-ca.pem -noout \
  -subject -issuer -dates -fingerprint -sha256
openssl x509 -in corporate-ldap-ca.pem -noout \
  -text
```

The `-text` option lets you inspect `Basic Constraints`, `Key Usage`, `Subject Key Identifier`, and `Authority Key Identifier` when needed. Not every certificate downloaded from a server is a suitable CA to place in a truststore.

To **inspect** the certificate currently presented by an endpoint:

```bash
openssl s_client \
  -connect ldap.prod.example.org:636 \
  -servername ldap.prod.example.org \
  -showcerts
```

This is an **observation** step, not proof that the certificate is trustworthy. `-showcerts` only prints the presented chain; compare it against the approved CA/fingerprint. Once you have the verified CA, you can test the connection path and hostname:

```bash
openssl s_client \
  -connect ldap.prod.example.org:636 \
  -servername ldap.prod.example.org \
  -CAfile corporate-ldap-ca.pem \
  -verify_hostname ldap.prod.example.org \
  -verify_return_error
```

The commands above demonstrate **LDAPS**. For StartTLS, the tool must perform an **LDAP protocol upgrade to TLS**; do not run the plain LDAPS command against port 389 to infer that StartTLS works.

### 3.2. Why You Should Not Arbitrarily Import a Leaf Certificate

If you only import **a single LDAP server's** certificate as a trust anchor, the next server certificate rotation can break client authentication, even if the new certificate is still issued by a valid CA. Trust based on the **proper CA** typically supports leaf certificate renewal without modifying the truststore every time.

Some environments require pinning or only allow a specific certificate/key; that is a separate policy requiring change-schedule tracking and a pin rotation mechanism. Do not confuse **CA trust** with **leaf certificate pinning**.

## 4. Creating an Application-Specific PKCS12 Truststore

The example below uses an already verified CA and contains no private key. Run it in a controlled release environment. The `keytool` command **omits `-storepass`** so the tool prompts interactively for the password, avoiding writing secrets directly into shell history.

```bash
keytool -importcert \
  -alias corp-ldap-ca-2026 \
  -file corporate-ldap-ca.pem \
  -keystore ldap-truststore-v1.p12 \
  -storetype PKCS12
```

When importing an external certificate, read the details displayed by `keytool` and **match the approved fingerprint before confirming**. If `keytool` reports that the alias already exists, inspect the existing entry and the update plan; do not overwrite a trust anchor without verification.

Inventory the newly created truststore:

```bash
keytool -list -v \
  -keystore ldap-truststore-v1.p12 \
  -storetype PKCS12
```

Confirm the following:

- Alias `corp-ldap-ca-2026` points to the exact approved certificate.
- The SHA-256 fingerprint matches the PKI management record.
- The entry type is `trustedCertEntry`, with no unintended private keys.
- The truststore contains no unnecessary certificates.

Do not directly modify the JRE's default truststore (`$JAVA_HOME/lib/security/cacerts`) in images or on production hosts. JDK upgrades or image replacements can wipe out the change, make auditing difficult, and affect every application sharing that JRE.

### Immutable Naming and Versioning

One way to organize a certificate package:

```text
ldap-trust/
├── v1/
│   ├── corporate-ldap-ca.pem
│   ├── ldap-truststore.p12
│   └── manifest.txt
└── v2/
    ├── corporate-ldap-ca-old.pem
    ├── corporate-ldap-ca-new.pem
    ├── ldap-truststore.p12
    └── manifest.txt
```

`manifest.txt` can contain the fingerprint, alias, expiration, approver, change ID, and checksum of the `.p12` file; it must **not** contain passwords. These directories illustrate a **managed release artifact**; never commit password-protected truststores or production configs automatically to a public Git repo.

Protect the integrity of the truststore during storage and distribution: immutable versions, checksums, restricted write permissions, approval logs, and verified artifact sources. Even though a CA certificate itself is public data, **the ability to add a trusted CA to a truststore is a sensitive privilege**.

## 5. Loading the Truststore into a Java/Spring Data LDAP Application

Whether Spring Data LDAP accesses the directory via a repository or `LdapTemplate` **does not determine the truststore**. TLS is handled at the JSSE, JNDI, and `ContextSource` configuration layers.

### 5.1. Preferred Approach When Spring Boot Supports LDAP SSL Bundles

Modern versions of Spring Boot provide **SSL bundles** for the auto-configured LDAP client, allowing you to specify a truststore for **a single LDAP connection** instead of replacing the JVM-wide default trust anchors. Illustrative configuration:

```yaml
spring:
  ssl:
    bundle:
      jks:
        ldap:
          truststore:
            location: "file:/etc/ldap-tls/ldap-truststore.p12"
            password: "${LDAP_TRUSTSTORE_PASSWORD}"
            type: "PKCS12"
  ldap:
    urls: "ldaps://ldap.prod.example.org:636"
    base: "dc=example,dc=org"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
    ssl:
      bundle: "ldap"
```

Characteristics:

- `spring.ssl.bundle.jks.ldap.truststore.*` defines a bundle named `ldap`, even though the file is stored in **PKCS12 format**.
- `spring.ldap.ssl.bundle=ldap` applies the bundle to the **Spring Boot auto-configured LDAP ContextSource**, when the version supports this feature.
- The file is mounted into the container at a read-only path; the truststore password and bind password come from a controlled secret source, never hardcoded.
- This type of SSL bundle applies to **`ldaps://`**. If using `ldap://` with **StartTLS**, configure a `DirContextAuthenticationStrategy` such as `DefaultTlsDirContextAuthenticationStrategy` and a compatible SSL socket factory.
- If the application defines its own `ContextSource`/`LdapContextSource` bean or uses a Spring Boot version without `spring.ldap.ssl.bundle`, the configuration above **does not apply automatically**. Check your actual dependencies and manual configuration mechanism.

This is an example for Spring Boot versions that support the LDAP SSL bundle configuration section; check the reference documentation for the **exact version being deployed** before copying.

### 5.2. JVM-Level JSSE Approach

In environments not using SSL bundles, the JDK supports system properties:

| System property | Purpose |
| --- | --- |
| `javax.net.ssl.trustStore` | Path to the truststore (for example `/etc/ldap-tls/ldap-truststore.p12`) |
| `javax.net.ssl.trustStoreType` | File type, for example `PKCS12` |
| `javax.net.ssl.trustStorePassword` | Password to open/verify truststore integrity |
| `javax.net.debug` | Writes TLS diagnostic logs when investigating errors in a controlled environment |

Example illustrating **the two non-secret properties**:

```bash
java \
  -Djavax.net.ssl.trustStore=/etc/ldap-tls/ldap-truststore.p12 \
  -Djavax.net.ssl.trustStoreType=PKCS12 \
  -jar ldap-client-app.jar
```

Supply `javax.net.ssl.trustStorePassword` via a protected mechanism appropriate to the runtime/truststore; the snippet above does not handle supplying the password. **Never put real passwords in commands, Git, images, public Helm values, or logs**, because command lines and JVM arguments can be readable by others. On some systems, the launcher uses an options file readable only by the service user or the application reads secrets via a secrets API; evaluate secret exposure risks for your platform.

JVM-level JSSE settings can affect **every TLS client** in the same process. If the application also calls HTTPS APIs, TLS databases, or other services, test all of them after changing the truststore; consider a dedicated SSL bundle/`SSLContext` for LDAP when supported.

### 5.3. Ensuring TLS Configuration Takes Effect Before Connections Are Created

`SSLContext`/`TrustManager` instances or connection pools may be initialized from configuration at startup. **Do not assume** that overwriting the `.p12` file or changing system properties at runtime will automatically update already-open connections.

A safe workflow is to **start new instances** with the new truststore version, verify connectivity, and only then route traffic to them. With StartTLS, in addition to the truststore, verify that the StartTLS operation completes **before a SIMPLE bind**, and avoid enabling native JNDI pooling that is incompatible with Spring LDAP's TLS authentication strategy mechanism.

## 6. Packaging Certificates in Containers and Kubernetes

There are two main deployment approaches:

| Packaging Approach | Advantages | Limitations to Control |
| --- | --- | --- |
| Bundle truststore in an immutable image/container | Exact content tied to image digest, easy version control | Every CA change requires building and releasing a new image; avoid placing secrets/private keys in layers |
| Mount truststore via Secret/volume or secret manager | Separates certificate artifact from application image, can provision per environment | Requires version management, RBAC, integrity checks, read permissions, and **rollout to reload** |

In Kubernetes, you can create a **versioned Secret** from the verified truststore file:

```bash
kubectl -n production create secret generic ldap-trust-v2 \
  --from-file=ldap-truststore.p12=./ldap-truststore-v2.p12
```

This is only an example of creating the resource; `LDAP_TRUSTSTORE_PASSWORD` and `LDAP_BIND_PASSWORD` are supplied via a secret manager/another Secret according to organizational procedure. Kubernetes Secrets do not automatically replace access control, encryption-at-rest, and cluster auditing.

Deployment excerpt illustrating mounting:

```yaml
spec:
  template:
    spec:
      volumes:
        - name: ldap-trust
          secret:
            secretName: ldap-trust-v2
      containers:
        - name: ldap-client
          image: registry.example.org/ldap-client:2.3.0
          volumeMounts:
            - name: ldap-trust
              mountPath: /etc/ldap-tls
              readOnly: true
          env:
            - name: LDAP_TRUSTSTORE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: ldap-runtime-secrets
                  key: truststore-password
            - name: LDAP_BIND_DN
              valueFrom:
                secretKeyRef:
                  name: ldap-runtime-secrets
                  key: bind-dn
            - name: LDAP_BIND_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: ldap-runtime-secrets
                  key: bind-password
```

This is a **Deployment excerpt** and must be combined with a full manifest (`apiVersion`, `kind`, `metadata`, `selector`, `template.metadata.labels`, probes, and resources).

Naming the Secret `ldap-trust-v2` makes changes explicit and auditable. If you merely update the file inside an existing Secret, Kubernetes may update the volume data, but **a Java application does not reload** its SSL context/truststore by default. Rolling out new pods is easier to verify and roll back.

Inside the image/container, restrict access to truststore and secret files using an unprivileged user, read-only mounts, and appropriate file permissions. Never copy passwords into a Dockerfile (`ARG`, `ENV`) or build logs.

## 7. Controlled CA/Truststore Rotation Procedure

Suppose the directory currently uses **CA A** and is about to migrate to **CA B**. If the LDAP server switches its certificate/chain before clients receive CA B, many connections can fail TLS simultaneously. Conversely, removing CA A from the truststore too early can reject LDAP nodes that have not yet switched certificates.

The standard approach is a **trust overlap phase** (*overlap*):

| Phase | Certificate Chain on LDAP Server | Application-Side Truststore | Goal |
| --- | --- | --- | --- |
| 0. Current | Signed by CA A | Trusts CA A | Steady state |
| 1. Preparation | Still CA A | Trusts **CA A + CA B** | Clients are ready to accept the new CA |
| 2. Server cutover | Gradually using CA B; CA A nodes may remain | Trusts **CA A + CA B** | Ensure both server groups remain reachable |
| 3. Stabilization | All endpoints use CA B | Trusts **CA A + CA B** | Monitor and confirm zero remaining dependency on CA A |
| 4. Narrowing | Uses CA B | Trusts only CA B | Remove the old trust anchor once approved |

If CA A is compromised, do not prolong the overlap window on a normal schedule; execute the PKI incident response process and remove the untrusted CA immediately.

### 7.1. Preparing the New Truststore Package

Do not modify `ldap-truststore-v1.p12` in place. Copy v1 to a new version and import the approved CA:

```bash
cp ldap-truststore-v1.p12 ldap-truststore-v2.p12

keytool -importcert \
  -alias corp-ldap-ca-2027 \
  -file corporate-ldap-ca-new.pem \
  -keystore ldap-truststore-v2.p12 \
  -storetype PKCS12

keytool -list -v \
  -keystore ldap-truststore-v2.p12 \
  -storetype PKCS12
```

In this example, `keytool` prompts interactively for the password. The v2 file must contain both **CA A and CA B** if the goal is an overlap phase. Record both fingerprints, total entry count, and the v2 artifact checksum. Verify that the new certificate has valid dates, `Basic Constraints/Key Usage` extensions, and aligns with CA policy.

Never remove an old trust anchor based on an assumption that “every node has switched”; verify all LDAP endpoints, referrals, load balancers, DR environments, and fallback connections.

### 7.2. Rollout/Rollback Sequence

```mermaid
flowchart TD
    A["Receive approved new CA"] --> B["Build truststore v2: CA A + CA B"]
    B --> C["Test in an equivalent environment"]
    C --> D{"TLS + LDAP bind/search pass?"}
    D -->|No| E["Fix package or config, do not roll out"]
    D -->|Yes| F["Deploy canary with truststore v2"]
    F --> G{"Canary meets criteria?"}
    G -->|No| H["Roll back to v1, investigate root cause"]
    G -->|Yes| I["Rolling update all clients"]
    I --> J["Coordinate server certificate switch to CA B"]
    J --> K["Monitor, inventory all endpoints"]
    K --> L["Approve truststore v3 with CA B only"]
```

Operational steps to control:

1. **Change notice:** affected applications/LDAP endpoints, approver, execution window, observation window, and rollback conditions.
2. **Preflight:** verify fingerprint, validity, SAN, and CA chain; test on all image/JDK variants and equivalent environments.
3. **Canary:** start one instance using v2; perform an LDAP bind and a small query against a known DN/filter.
4. **Rollout:** update the Deployment/image/Secret reference by version, limit pod replacement rate, and watch readiness.
5. **Post-check:** verify TLS handshake on **new connections**, bind, `LdapTemplate`/repository searches, and critical functional flows.
6. **Rollback:** if errors are detected, revert to the v1 artifact/manifest that still works **while the server still uses CA A**; if the server has already switched solely to CA B, coordinate reverting the server certificate or deploy a tested truststore supporting the active chain.

In Kubernetes, after updating the Deployment through your release workflow, monitor status:

```bash
kubectl -n production rollout status deployment/ldap-client
```

If rollback is permitted and the older version remains compatible with the active LDAP certificate:

```bash
kubectl -n production rollout undo deployment/ldap-client
```

**Deployment rollback does not guarantee connectivity** if the LDAP server has already switched to CA B while truststore v1 only contains CA A. Rollback eligibility must be verified at each phase.

## 8. Testing the Truststore Before and After Deployment

A proper test must observe the **connection path from the actual application runtime**, not just run `openssl` from a laptop.

### 8.1. Minimum Test Suite

| Check | Expectation |
| --- | --- |
| Truststore opens cleanly | Valid PKCS12 format/password, accurate alias/fingerprint |
| Server certificate valid | Chains to a trusted CA, within validity window, SAN matches LDAP hostname |
| LDAPS/StartTLS handshake | No TLS errors with production JDK and network |
| Bind with service account | Succeeds with least privilege; no password exposure |
| Read known entry | `LdapTemplate`/repository reads an expected entry or attribute |
| Search by DN/filter | Correct base/scope, returns attributes permitted by ACLs |
| Test CA A and CA B servers during overlap | Truststore v2 accepts both |
| Test wrong CA / wrong hostname | TLS rejects as expected |
| Scale/rolling restart | New pods establish TLS connections cleanly; old pods drain gracefully |
| Recovery | Rollback can be executed given current server CA state and existing resources |

Example of a simple application-layer Java health check that reads a specific configured entry, avoiding scanning the whole directory:

```java
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.LdapTemplate;

public class LdapConnectivityCheck {
    private final LdapTemplate ldapTemplate;

    public LdapConnectivityCheck(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public boolean check() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.OBJECT_SCOPE);
        controls.setReturningAttributes(new String[] { "objectClass" });
        controls.setCountLimit(1);
        controls.setTimeLimit(2000);

        // ContextSource is configured with base=dc=example,dc=org.
        // ou=people must exist and the service account must have search permission.
        return !ldapTemplate.search(
            "ou=people",
            "(objectClass=organizationalUnit)",
            controls,
            attrs -> Boolean.TRUE
        ).isEmpty();
    }
}
```

This is a **functional check** example, not a recommendation to run an LDAP query on every HTTP request or in an overly aggressive readiness probe. Connection/bind latency can exceed `SearchControls` limits; also configure appropriate **connect timeout/read timeout** on JNDI/ContextSource. A check returning `false` does not distinguish a TLS failure from a missing entry; production systems must classify exceptions and monitor them.

### 8.2. When Is a Truststore Package Ready?

A release-ready package must have:

- A list of expected certificates with fingerprints and expiration dates.
- Proof of provenance/approval and the artifact checksum.
- Passing tests on an image/JDK equivalent to production.
- **Expected-failure** tests with an untrusted CA and an incorrect hostname.
- A rollout plan, rollback plan, designated owner, and stop criteria.
- An inventory of LDAP endpoints, including nodes behind load balancers, referrals, and failover paths.

This test suite is especially important when a Spring Data LDAP application connects to multiple directories with differing schemas, ACLs, or CAs.

## 9. Diagnosing TLS and LDAP Errors After Updates

| Symptom | Common Cause | Correct Remediation |
| --- | --- | --- |
| `PKIX path building failed` / `unable to find valid certification path` | Missing appropriate trust anchor, incomplete chain from server, or wrong truststore loaded | Verify chain, alias/fingerprint, actual file loaded by JVM, and approved CA source |
| `No subject alternative DNS name matching ...` | Connection hostname is not in the server certificate's SAN | Use the correct hostname or reissue the certificate with matching SAN |
| `Keystore was tampered with, or password was incorrect` / keystore load error | Wrong password/format/corrupt file | Verify PKCS12 file, secret password, and artifact integrity |
| `Connection refused`, timeout, reset | DNS, network, firewall, port, or server unavailable | Check network path/port and listener status |
| `Invalid credentials` / LDAP result code `49` | Bind DN or password rejected **after TLS succeeded** | Check secret and account policy; do not alter the truststore |
| `Insufficient access rights` / LDAP result code `50` | ACL does not allow the operation | Grant only required permissions; verify DN/schema |
| Only old instances succeed, new instances fail | Different image/JDK, secret mount, SSL bundle, or config | Compare config, artifact version, checksum, and paths across pods |
| Secret changed but app still uses old CA | `SSLContext`/pool already initialized, app does not auto-reload | Rolling restart or a verified supported reload mechanism |
| Fails only after switching node/load balancer | Nodes have differing SAN/CA chains | Inspect each endpoint and update consistently |

To diagnose JSSE in a restricted environment, you can temporarily enable TLS handshake/trust manager details (for example `javax.net.debug=ssl,handshake,trustmanager`) and **turn it off once resolved**. Debug mode can produce very large logs and expose connection and certificate details; handle those logs as sensitive operational data.

Never use a `TrustManager` that accepts all certificates, never disable endpoint identification, and never re-enable old/weak TLS versions just to bypass a deployment error. Those workarounds defeat LDAP server authentication.

## 10. Self-Check Questions

1. Does a client truststore need the LDAP server's private key? When does a Java client need its own keystore containing a private key?
2. Why is downloading a certificate from `openssl s_client -showcerts` and importing it immediately an untrustworthy workflow?
3. How does JVM-wide `javax.net.ssl.trustStore` differ from an LDAP-specific SSL bundle for other HTTPS services in the same application?
4. If an LDAP server certificate is rotated every 90 days while still signed by the same internal CA, must the truststore be updated every time?
5. When rotating from CA A to B, why is a **CA A + B** truststore phase needed? When must this phase be shortened?
6. Why might replacing a mounted `.p12` file in Kubernetes fail to update currently open TLS connections?
7. If a canary fails because the SAN does not match the hostname, what is the fix? Why is disabling hostname verification inappropriate?
8. Once the server has switched to CA B, what can happen if you run `rollout undo` back to a client version that only trusts CA A?
9. Design tests proving both the valid-CA connection case and the case of a certificate signed by an unauthorized CA.
10. If `LdapTemplate.search(...)` throws `Invalid credentials` after rotation, what will you verify before concluding the truststore is at fault?

## 11. Summary

In Spring Data LDAP, **the truststore determines which CAs/certificates Java trusts when establishing TLS with an LDAP server**, while repositories and `LdapTemplate` use connections created by `ContextSource`. A sound deployment workflow starts with a verified CA, creates a **versioned PKCS12 truststore**, loads it via an SSL bundle or JSSE matching the target runtime, distributes it through controlled artifacts/secrets, tests on fresh connections, and rolls out incrementally.

When rotating CAs, favor a trust overlap phase and remove the old CA only after inventorying every endpoint. **A file change does not mean the trust manager reloads automatically**, and rollback is only safe while the older client still trusts the active server certificate. These details determine the stability of LDAP queries, CRUD operations, and authentication in production.

### References

- [Java Secure Socket Extension (JSSE) Reference Guide — Java 21](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html).
- [Oracle `keytool` Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html).
- [Spring Boot — SSL Bundles](https://docs.spring.io/spring-boot/reference/features/ssl.html).
- [Spring Boot — LDAP Configuration and SSL](https://docs.spring.io/spring-boot/reference/data/nosql.html).
- [Spring LDAP — Configuration / TLS Authentication Strategies](https://docs.spring.io/spring-ldap/reference/configuration.html).
- [Spring LDAP — `AbstractTlsDirContextAuthenticationStrategy`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractTlsDirContextAuthenticationStrategy.html).
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513).
