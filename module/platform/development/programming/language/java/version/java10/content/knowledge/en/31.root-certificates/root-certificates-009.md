# Impact of Updating, Adding, or Removing CAs on the JDK — Java 10 and Modern Java

## 1. Scenario: After Upgrading the JDK, HTTPS Suddenly Errors

A Java service calls a partner's HTTPS API. Yesterday every request succeeded; today after swapping the JDK image, some requests throw an exception:

```text
javax.net.ssl.SSLHandshakeException:
    PKIX path building failed
```

The reverse case: after updating the JDK, the application starts connecting successfully to an endpoint using a new root CA, with zero changes to source code. Both can relate to the JDK's **set of trusted Certificate Authority (CA) certificates**.

**Main thesis:** a JDK **adding**, **updating**, or **removing** a root CA can change which certificate chains a Java TLS client (or a server verifying client certificates in mTLS) accepts. This is not merely a file update; it is an update to the system's **trust boundary**.

Java 10 introduced **JEP 319 — Root Certificates**, adding a default set of root CAs into appropriate OpenJDK distributions. In modern JDKs, the root CA set continues to be maintained; root certificates may be added or removed per JDK vendor policy. Knowledge of `cacerts`, JSSE, PKIX, trust anchors, and certificate chain management still applies across Java 17, 21, 25, 27, and supported JDKs.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish root CA, intermediate CA, leaf certificate, and trust anchor.
2. Understand the role of JEP 319 and the JDK's default CA set.
3. Predict the impact of **adding a root CA** or **removing a root CA** on TLS certificate paths.
4. Recognize when root CA changes **have no impact** because an application uses a custom truststore.
5. Understand **SunJSSE's** default truststore search order.
6. Distinguish root removal from revocation, expiration, hostname mismatch, and algorithm restrictions.
7. Use `keytool` to inspect, compare SHA-256 fingerprints, and update stores in a controlled way.
8. Compile a Java 17+ example verifying trust manager behavior before/after adding and removing a CA.
9. Understand why an already-initialized trust manager can continue using old trust state even after the store changes.
10. Execute JDK/CA rotation safely, monitor TLS failures, and never disable certificate verification.

**Scope note:** not every `SSLHandshakeException` comes from root CAs; remediation must rely on the actual chain, truststore, security policies, and JDK version. This lesson does not recommend restoring a CA removed for security reasons back into a truststore just to hide an error.

## 2. Certificate Chains and Trust Anchors

A typical TLS server has a **leaf certificate** for a specific hostname. The leaf is signed by an **intermediate CA**, and the chain can lead up to a **root CA**.

```text
Trusted Root CA (trust anchor)
              |
              | signs / certifies
              v
       Intermediate CA
              |
              | signs
              v
       Server leaf cert
       SAN: api.example.test
              |
              v
         TLS server
              |
         TLS handshake
              v
       Java TLS client
```

In essence:

- **Leaf/server certificate** holds the public key and server identity, usually verified via Subject Alternative Name (SAN).
- **Intermediate CA** proves the certificate issuance link and may be sent by the server during the TLS handshake.
- **Root CA** is the trust point selected by the client/JDK/administrator.
- **Truststore** holds the certificate entries selected as trust anchors.
- **Keystore containing private keys**, used for server or mTLS client identity, is a different role, not the list of CAs the client trusts.

A root CA certificate is normally **self-signed**, yet self-signed **does not mean trusted**. Trust is determined by application/JDK configuration and security policy, not by the CA's own assertion.

### What Does Certificate Path Validation Check?

PKIX validation normally enforces multiple requirements:

- Signature linkages between leaf and issuers are valid.
- CAs have appropriate Basic Constraints and Key Usage.
- Certificate validity periods and intended usages match.
- Algorithms or key sizes are not blocked by security policy.
- Name constraints and certificate policies are respected.
- A chain can be built to an **accepted trust anchor**.
- Revocation is checked per **actual configuration/policy**.

**Hostname verification is a separate TLS client check.** A trusted chain does not guarantee a certificate is permitted for any arbitrary domain.

## 3. JEP 319: A Java 10 Milestone Whose Principles Still Apply

**JEP 319 — Root Certificates** brought default root certificates into OpenJDK, resolving the issue where some earlier OpenJDK binaries shipped an empty `cacerts`. JDK 10 release notes recorded that OpenJDK 9 Linux x64 previously lacked trusted root CAs, forcing users to specify a different truststore for many TLS connections.

Following that change:

- JDKs typically ship with a set of root CA certificates.
- Certificates can be added, updated, or removed across JDK releases/security updates.
- The exact list depends on vendor/distribution/build and can be affected by OS packaging.
- Operators must have a process to test **differences in trust policy** when upgrading JDKs.

JEP 319 is a historical milestone for understanding root stores; **do not run outdated JDK 10 as a new production runtime** or keep a static 2018 CA list. Choose a supported JDK and inspect the truststore of the exact build you plan to deploy.

## 4. The Actual Truststore: It Is Not Always `cacerts`

One question must be answered before acting: **where is the application getting its trust anchors?**

In the **SunJSSE reference implementation**, when no custom `TrustManager` is supplied, the usual trust source search order is:

1. If system property `javax.net.ssl.trustStore` is defined, use the store at the specified path.
2. If not specified and `java.home/lib/security/jssecacerts` exists, use **`jssecacerts`**.
3. If none of the above exists and `java.home/lib/security/cacerts` exists, use **`cacerts`**.
4. If no valid default truststore exists, trust material may be empty.

```text
Default SunJSSE TrustManagerFactory
             |
             +-- explicit javax.net.ssl.trustStore ?
             |            |
             |            +-- yes --> selected store
             |                         (if missing, empty trust material)
             |
             +-- no --> jssecacerts present?
                            |
                            +-- yes --> jssecacerts
                            |
                            +-- no --> cacerts if present
                                        |
                                        +-- else --> empty store
```

**Easy-to-hit trap:** if `javax.net.ssl.trustStore=/etc/app/missing.p12` is set yet that file does not exist, SunJSSE **does not automatically fall back to `cacerts`**. According to Oracle documentation, a default trust manager with an empty keystore may be created. Importing a CA into `cacerts` in that case will do nothing to resolve the error.

### `jssecacerts` Takes Priority Over `cacerts`

An application with its own `jssecacerts` may not receive root CA changes in `cacerts`. This is worth checking when you upgraded the JDK yet behavior remained unchanged.

### Custom `SSLContext` or Other Providers

Applications/frameworks may create an `SSLContext` and `TrustManagerFactory` with a custom `KeyStore`. Some Linux Java distributions integrate OS trust stores through packaging mechanisms. A native HTTP client may not use SunJSSE.

Therefore:

- Do not infer from a browser on the same machine.
- Do not infer from the host OS CA list.
- Do not infer from `cacerts` in a different JDK on `PATH`.
- Do not assume a custom TLS library follows JSSE's default search order.

**Trust only findings from the application's actual JVM process, provider, and truststore.**

## 5. When a New CA Is Added: Benefits and Expanded Risk

Suppose an older JDK trusts root A yet does not trust root B. An API migrates to a certificate chain terminating at B.

Once the vendor adds B to `cacerts` and the app uses that source, the TLS client **can** build a path to B and connect successfully.

Positive effects:

- Supports a newly approved public CA.
- Reduces the need to import a root CA separately when an endpoint transitions.
- Supports root rotation or cross-signing phases when chains match.

However, adding a root CA **expands the set of certificates that can be accepted**. The new CA can issue certificates for many domains, not just the current endpoint, unless the client enforces additional restrictions.

**Adding a CA does not guarantee connection success.** Wrong hostname SAN, missing intermediate, expired leaf, prohibited weak algorithms, incompatible TLS protocols, or revoked certificates per policy can still cause failures.

### Import CAs Only from Trusted Sources

Do not grab an arbitrary certificate from a browser notice or failing endpoint and import it into a global truststore.

Rather:

1. Confirm with the CA operator or PKI admin.
2. Obtain the certificate through a verified channel.
3. Compare the **SHA-256 fingerprint** via an independent source.
4. Inspect `BasicConstraints`, `KeyUsage`, validity period, and policies.
5. Approve the scope of truststores that will be affected.
6. Test first and roll out in a controlled manner.

**Subject/CN can collide even when public keys differ.** Never rely solely on CA name to authenticate.

## 6. When a Root CA Is Removed: Why Can a PKIX Path Fail?

Suppose a server uses:

```text
Server leaf --> Intermediate X --> Root A
```

After root A is deleted from the effective truststore, if no other valid PKIX path to another trust anchor remains, a Java client may fail with:

```text
javax.net.ssl.SSLHandshakeException:
    PKIX path building failed
sun.security.provider.certpath.SunCertPathBuilderException:
    unable to find valid certification path to requested target
```

Removing A is a **change in the trust anchor set**, not deleting the leaf on the server.

### Not Every Endpoint Linked to A Necessarily Stops Working

When cross-signing or alternate paths exist, the client may find another chain leading to a still-trusted root B. Additionally, some applications use a custom truststore that still holds A, or a trust manager initialized prior to the change.

Therefore:

- Removing root A from the JDK may cause **some** connections to fail.
- It does not automatically revoke every certificate ever issued by A.
- It does not prevent other clients using an independent trust store.
- It does not guarantee all existing running processes apply the change immediately.
- It can be a necessary measure when a CA no longer meets security policy.

Modern JDK release/migration notes document root certificate removals. Before updating, read the release notes for the **exact vendor/build** and audit endpoints depending on affected CAs.

## 7. Root Removal Differs from Revocation and Expiration

| Event | What does it change? | Should not be misread as |
| --- | --- | --- |
| **Remove root CA** | Root is no longer a trust anchor in the updated store | Every leaf under the root was revoked |
| **Revoke leaf cert** | CA publishes that the certificate is no longer valid via CRL/OCSP | Root was deleted from truststore |
| **Leaf expired** | Leaf is outside its validity window | Adding a new root fixes it |
| **Root expired** | Impacts depend on PKIX/trust-anchor processing and JDK policy | All JVMs fail at one exact instant |
| **Cross-sign to new root** | A new valid path may appear | Old root was deleted everywhere |
| **Change disabled algorithms** | Certificate/chain may be rejected by security policy | Definitely a missing root |

A PKIX implementation may check revocation when configured appropriately. **Do not assume every Java TLS client checks CRL/OCSP automatically under the same policy.**

## 8. What Else Do JDK Security Updates Change Besides the CA List?

The root CA list is only part of TLS trust behavior.

In modern JDKs, `java.home/conf/security/java.security` contains security properties such as:

- `jdk.certpath.disabledAlgorithms`: blocks weak algorithms or substandard keys when building certificate paths.
- `jdk.tls.disabledAlgorithms`: restricts TLS protocols/cipher suites and security parameters.
- Provider-specific settings and related policies.

Thus an endpoint whose root A remains in the truststore can **still** be rejected after an update because of SHA-1 usage, too short a key length, or an overly old protocol.

**Do not fix errors by deleting algorithm constraints or using an accept-all `TrustManager`.** If the server uses weak certificates/chains, fix by upgrading the certificate, key, or TLS configuration per policy, not by weakening client security.

## 9. Impact on Different Java Systems

| Application type | What can adding a CA do? | What can removing a CA do? |
| --- | --- | --- |
| **HTTPS/REST Java client** | Accepts additional valid server chains | Breaks HTTPS to servers lacking another trust path |
| **Database/Kafka client using TLS** | Accepts new issuers if driver uses updated truststore | Driver TLS handshake may fail |
| **Java HTTPS server, no mTLS** | Usually does not change the cert/private key the server presents | Does not delete the server's identity key |
| **Java HTTPS server with mTLS** | May accept additional client CA chains | May reject previously trusted client certs |
| **Internal private PKI** | Supports service/CA rotation | May disrupt services using the old CA |
| **TLS inspection proxy** | Trusts proxy CA if policy approves | May reject proxy-issued certs |
| **Custom provider/TLS stack** | May be unaffected | May be unaffected |

A **server identity keystore** with private keys differs from a **server truststore** used to authenticate clients in mTLS. Never import a CA into the wrong store just because the file ends in `.p12` or `.jks`.

## 10. Inspecting the Active JDK and Actual Root Certificates

Use the exact Java launcher running the application:

```bash
java --version
java -XshowSettings:properties -version
```

Check `java.home`, JDK vendor/build, and system properties. In Docker/Kubernetes, run **inside the actual container image**, not solely on the host.

To list a JDK's default `cacerts`:

```bash
keytool -list -cacerts
```

View details:

```bash
keytool -list -v -cacerts
```

To inspect an identified alias:

```bash
keytool -list -v -cacerts -alias actual-alias
```

To inspect a certificate file:

```bash
keytool -printcert -file verified-root.pem
```

**Verify the SHA-256 fingerprint via an independent channel** before adding a CA. Aliases can vary across JDK versions/distributions, so do not treat aliases as absolute identifiers.

### Inspecting a Custom Truststore

```bash
keytool -list -v \
  -keystore ./app-truststore.p12 \
  -storetype PKCS12
```

If the JDK/app uses the JSSE property:

```bash
java -Djavax.net.ssl.trustStore=/app/certs/app-truststore.p12 \
     -Djavax.net.ssl.trustStoreType=PKCS12 \
     -jar app.jar
```

The illustrative command works only if the truststore file exists and the app actually uses SunJSSE's default trust context. **Never put real passwords on the command line** where they can be recorded in shell history or process metadata; use a secret manager/password prompt/protected option file.

## 11. Adding and Removing CAs with `keytool`: Only on Approved Stores

Suppose the PKI admin verified a root CA and saved it at `verified-root.pem`. Add it to a **custom truststore**:

```bash
keytool -importcert \
  -alias partner-root-2026 \
  -file verified-root.pem \
  -keystore ./app-truststore.p12 \
  -storetype PKCS12
```

The command prompts for a password and may ask to confirm the certificate. In production, do not blindly add `-noprompt` without an **automated fingerprint verification and approval** pipeline.

Delete an alias from a custom store:

```bash
keytool -delete \
  -alias partner-root-2026 \
  -keystore ./app-truststore.p12 \
  -storetype PKCS12
```

Before deleting, verify the exact alias, back up the store, and check candidate chains, mTLS endpoints, and security policies.

**Do not manually edit stock JDK `cacerts` in production as a habit.** JDK patches, image rebuilds, and container restarts can wipe out ad-hoc edits. Prefer an application-scoped custom truststore or build a versioned custom image with controlled provenance.

`keytool` also supports `-cacerts` with administrative privileges. Yet knowing the syntax **does not imply** permission to arbitrarily remove root CAs. If a root was removed due to compromise, follow incident response rather than re-importing it just to avoid errors.

## 12. Java 17+ Hands-On Practice: Safely Creating a Root CA and Leaf Certificate

The goal is to **observe the exact effect of a trust anchor**, without Internet access, without editing JDK `cacerts`, and without running a public server.

Use `keytool` to create:

1. A test root CA.
2. A server certificate for `localhost`.
3. The server's CSR.
4. Root CA signing the leaf certificate.
5. A Java program using an **in-memory** `KeyStore` to add and remove the CA.

Use a dedicated temporary directory with JDK tools on `PATH`. Example for POSIX shell:

```bash
mkdir ca-trust-lab
cd ca-trust-lab

# 1. Create test root CA
keytool -genkeypair \
  -alias lab-root \
  -keystore root.p12 \
  -storetype PKCS12 \
  -storepass labtestpass123 \
  -keypass labtestpass123 \
  -keyalg RSA -keysize 2048 -validity 30 \
  -dname "CN=Demo Root CA,O=Study,C=US" \
  -ext "BC=ca:true" \
  -ext "KU=keyCertSign,cRLSign" \
  -noprompt

# 2. Export public root certificate
keytool -exportcert -rfc \
  -alias lab-root \
  -keystore root.p12 \
  -storepass labtestpass123 \
  -file root.pem

# 3. Create server key pair
keytool -genkeypair \
  -alias leaf \
  -keystore server.p12 \
  -storetype PKCS12 \
  -storepass labtestpass123 \
  -keypass labtestpass123 \
  -keyalg RSA -keysize 2048 -validity 30 \
  -dname "CN=localhost,O=Study,C=US" \
  -ext "SAN=dns:localhost,ip:127.0.0.1" \
  -noprompt

# 4. Create server CSR
keytool -certreq \
  -alias leaf \
  -keystore server.p12 \
  -storepass labtestpass123 \
  -file server.csr \
  -ext "SAN=dns:localhost,ip:127.0.0.1"

# 5. Root CA signs leaf certificate
keytool -gencert \
  -alias lab-root \
  -keystore root.p12 \
  -storepass labtestpass123 \
  -infile server.csr \
  -outfile leaf.pem -rfc -validity 30 \
  -ext "SAN=dns:localhost,ip:127.0.0.1" \
  -ext "KU=digitalSignature,keyEncipherment" \
  -ext "EKU=serverAuth"
```

**The password in the example is strictly for a temporary lab and is public; never use it as a production password.** These are simulated keys and certificates, not real public root CAs.

Inspect:

```bash
keytool -printcert -file root.pem
keytool -printcert -file leaf.pem
```

In the verified run, `root` had Subject/Issuer `CN=Demo Root CA, O=Study, C=US`, and `leaf` had `root` as Issuer and SAN `localhost`. SHA-256 fingerprints are randomized per newly generated keypair; there is no fixed value across runs.

## 13. Complete Program: `RootCaChangeDemo.java`

Create **`RootCaChangeDemo.java`**:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.cert.CertificateException;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import javax.net.ssl.TrustManager;
import javax.net.ssl.TrustManagerFactory;
import javax.net.ssl.X509TrustManager;

public final class RootCaChangeDemo {
    static X509Certificate readCert(Path file) throws Exception {
        try (InputStream in = Files.newInputStream(file)) {
            return (X509Certificate) CertificateFactory
                    .getInstance("X.509").generateCertificate(in);
        }
    }

    static X509TrustManager trustManager(KeyStore trustStore) throws Exception {
        TrustManagerFactory factory = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        factory.init(trustStore);
        for (TrustManager manager : factory.getTrustManagers()) {
            if (manager instanceof X509TrustManager) {
                return (X509TrustManager) manager;
            }
        }
        throw new IllegalStateException("No X509TrustManager");
    }

    static boolean accepts(X509TrustManager manager, X509Certificate leaf) {
        try {
            manager.checkServerTrusted(new X509Certificate[] {leaf}, "RSA");
            return true;
        } catch (CertificateException | RuntimeException error) {
            return false;
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException("Usage: root.pem leaf.pem");
        }
        X509Certificate root = readCert(Path.of(args[0]));
        X509Certificate leaf = readCert(Path.of(args[1]));

        KeyStore store = KeyStore.getInstance("PKCS12");
        store.load(null, null);

        X509TrustManager before = trustManager(store);
        System.out.println("initialRootCount=" + store.size());
        System.out.println("beforeAddAccepted=" + accepts(before, leaf));

        store.setCertificateEntry("lab-root", root);
        X509TrustManager afterAdd = trustManager(store);
        System.out.println("afterAddRootCount=" + store.size());
        System.out.println("afterAddAccepted=" + accepts(afterAdd, leaf));

        store.deleteEntry("lab-root");
        X509TrustManager afterRemoval = trustManager(store);
        System.out.println("afterRemoveRootCount=" + store.size());
        System.out.println("afterRemoveAccepted=" + accepts(afterRemoval, leaf));
        System.out.println("previousManagerStillAccepts=" + accepts(afterAdd, leaf));
    }
}
```

Compile/run inside the lab directory containing `root.pem` and `leaf.pem`:

```bash
javac --release 17 RootCaChangeDemo.java
java RootCaChangeDemo root.pem leaf.pem
```

**Exact verified stdout** on a modern HotSpot JDK with the `keytool`-generated certificates from step 12:

```text
initialRootCount=0
beforeAddAccepted=false
afterAddRootCount=1
afterAddAccepted=true
afterRemoveRootCount=0
afterRemoveAccepted=false
previousManagerStillAccepts=true
```

### Explaining Each Line

- **initialRootCount=0:** the new in-memory truststore has zero CAs.
- **beforeAddAccepted=false:** the trust manager created from an empty store does not trust the leaf signed by the test root.
- **afterAddRootCount=1:** the root certificate was added to the store.
- **afterAddAccepted=true:** a **reinitialized** trust manager with the new root accepts the leaf.
- **afterRemoveRootCount=0:** the certificate entry was deleted from the store.
- **afterRemoveAccepted=false:** a trust manager **newly created after deletion** no longer trusts the leaf.
- **previousManagerStillAccepts=true:** the **old** trust manager, initialized prior to deletion, still trusts the leaf in this experiment.

The last line reveals an operational risk: **editing a file/truststore does not automatically make every existing `X509TrustManager` or `SSLContext` reload the CA list**.

### Important Demo Limitations

The demo calls only:

```java
manager.checkServerTrusted(new X509Certificate[] {leaf}, "RSA");
```

to test the **trust decision of SunJSSE `X509TrustManager`**. It **does not check hostname/SAN**, does not open a TLS socket, does not measure negotiation, and does not verify revocation or Certificate Transparency.

This is **not a template for applications to skip hostname verification**. Real HTTPS clients must still perform endpoint identification, chain/path validation, and appropriate security checks.

## 14. When Changing a Truststore, Does a Running JVM Update Immediately?

There is no general guarantee that replacing a file on disk immediately updates all existing `SSLContext`s/trust managers.

An application may:

- Create an `SSLContext` at startup and reuse it for hours.
- Initialize `TrustManagerFactory` from the truststore once.
- Keep live TLS connections or a session cache.
- Use a framework that auto-reloads certificates, though you must check that exact version's documentation.
- Deploy a new Docker image while old pods continue running on the old image/JDK.

Consequently, this can occur:

```text
Disk truststore: root A removed
Running old TrustManager: still trusts A
Newly initialized TrustManager: no longer trusts A
```

**Operational practice:** version the truststore, roll out/restart or reinitialize TLS state per the framework contract; inspect how many old processes and active connections/sessions remain.

If a CA was removed due to a **security incident**, managing old processes and TLS sessions is critical; you cannot declare the issue resolved merely because a new `cacerts` file has fewer entries.

## 15. Diagnosing TLS Errors After a JDK Upgrade

### PKIX path building failed

Possible causes:

- Needed Root CA is missing from the effective truststore.
- Required intermediate certificate was omitted or not found by the path builder.
- Explicit `trustStore` path is wrong/nonexistent.
- Root was removed, CA rotation is incomplete, or an alternate chain is not yet ready.
- Security policies or custom providers affect path building.

**Do not conclude from the word PKIX alone that the issue is definitely CA removal.**

### Certificate expired or not yet valid

May be an expired leaf/intermediate or clock skew. Do not arbitrarily add roots to fix a time/certificate-renewal issue.

### Hostname mismatch

The certificate lacks a SAN for the requested host. Fix the certificate or URL; **never disable hostname verification**.

### Algorithm constraints

A signature algorithm or key length may be blocked by the newer JDK. Inspect `jdk.certpath.disabledAlgorithms`, `jdk.tls.disabledAlgorithms`, and current JDK vendor guidance; coordinate with server owners to replace keys/certificates.

### mTLS identity failure

If the server requires client authentication, inspect the **client private key/certificate chain** and the **server truststore** validating the client. Never confuse a client truststore with an mTLS identity store.

## 16. Enabling Logging When Needed, Without Overusing It

With SunJSSE in a controlled environment:

```bash
java -Djavax.net.debug=ssl,handshake,trustmanager -jar app.jar
```

With CertPath debugging:

```bash
java -Djava.security.debug=certpath -jar app.jar
```

Depending on JDK/provider, logs can show:

- Which truststore was selected.
- Certificate chains/issuers/trust anchors evaluated.
- Validation error details and algorithm constraints.
- Whether a handshake was rejected for trust vs. protocol.
- TLS states helping distinguish root issues from transport issues.

**Debug logs can contain sensitive data** such as hostnames, certificate chains, and session details, and incur CPU/I/O overhead. Enable only long enough to diagnose, control log access, and turn off afterward.

Never pass `-Dcom.sun.net.ssl.checkRevocation=false` or weaken security properties just to make errors vanish. For security requirements, replacing the chain/CA/keys appropriately is the safer option.

## 17. Risk Assessment When Adding or Removing CAs

### Adding a New Public CA

Benefit: clients can connect to endpoints migrating to the new CA.

Risk: trust boundary expands; the new CA can issue certificates for many hosts within permitted scope.

Mitigation: approved CA, verified SHA-256 fingerprint, application-scoped truststore where feasible, change logging, and negative test cases.

### Removing an Old CA

Benefit: drops a trust anchor no longer judged safe.

Risk: endpoints still depending on that root can lose connectivity. With mTLS, servers may reject client certs from that CA.

Mitigation: inventory dependencies, build migration/alternate chains, deploy the new CA before switching if policy allows, then remove the old root in a controlled manner.

### Removing a CA Due to Compromise

**Different from routine rotation:** if a CA was withdrawn due to a security incident, do not extend trust merely to keep applications running. Follow incident response, migrate to a trusted CA and chain, and avoid rolling back a security removal without approval.

## 18. Rolling Upgrade on Least-Disruption Principles

For an approved CA rotation without a compromise incident:

1. **Analyze current chains** of all relevant endpoints.
2. **Verify the new root CA** with an independent fingerprint.
3. **Create a new truststore** or pick a JDK version shipping the new root.
4. **Deploy to staging** and run integration tests.
5. If needed, temporarily keep **both A and B** while endpoints transition.
6. **Switch server leaf/intermediate chains** to the path anchored at root B.
7. **Check all pods/regions** and clients on older JDK images.
8. **Remove A** once applications no longer need it and policy permits.
9. **Reinitialize trust managers/restart** per contract to clear stale trust state.
10. **Monitor `SSLHandshakeException`, error rates, and readiness** after rollout.

Avoid changing JDK, CA, cipher suites, cert issuer, and truststore all at once and losing the ability to isolate a failure cause.

## 19. Docker/Kubernetes: CAs Can Differ Across Pods

Java pods may use:

- Different JDK vendors or update builds.
- Different Linux base images.
- Custom truststores mounted via Secret/ConfigMap.
- Modified JDK `cacerts` produced by a Dockerfile.
- A custom `jssecacerts`.
- A TLS client library with a specialized `TrustManager`.

Therefore, staging HTTPS success **does not prove** production will succeed.

Inspect inside the running container:

```bash
java --version
keytool -list -cacerts
```

If the app has:

```text
-Djavax.net.ssl.trustStore=/app/certs/truststore.p12
```

inspect that file and its provisioning source. A ConfigMap/Secret mount can shadow the image's newer `cacerts`. Updating a volume does not guarantee running `SSLContext`s reload automatically.

**Never edit files directly inside a running pod** as a lasting fix. Use managed truststore artifacts, image build pipelines, and tested rolling deployments.

## 20. Mistakes to Avoid

**1.** "Seeing `PKIX path building failed`, just import the server leaf into `cacerts`." False; verify trust chain/issuer, real CA, and root cause.

**2.** "Having a self-signed root certificate means it is trusted." False; trust is a policy/truststore decision.

**3.** "If the browser opens it, the JVM definitely opens it." False; truststores/providers differ.

**4.** "Same CA Subject definitely means same public key." False; use SHA-256 fingerprint/provenance.

**5.** "JDK upgrades never change the root CA list." False; it is maintained security data.

**6.** "Deleting a root in `cacerts` always breaks every related endpoint." False; custom stores, alternate chains, and old managers exist.

**7.** "Deleting a root from the truststore revokes all certificates." False; removal differs from revocation.

**8.** "Once a new CA is added, hostname verification automatically passes." False; SAN/host is a separate check.

**9.** "Adding a new root fixes an expired leaf." False; a valid certificate is required.

**10.** "Adding a new root fixes disabled TLS versions or algorithms." False; check independently.

**11.** "An explicit `trustStore` with a wrong path falls back to `cacerts`." False under SunJSSE's documented default behavior.

**12.** "`jssecacerts` is automatically merged with `cacerts` by JSSE." False; lookup order prioritizes one over the other.

**13.** "Editing the truststore file updates every `X509TrustManager` instantaneously." False; the demo shows the old manager keeps its trust state.

**14.** "Updating the JDK image means old pods automatically switch runtime." False; rollout/restart is needed.

**15.** "An accept-all `TrustManager` is a TLS fix in production." Unsafe; increases MITM risk.

**16.** "Disabling hostname verification is optimal for internal APIs." Unsafe.

**17.** "Importing a TLS interception proxy CA does not increase trust authority." False; it is a sensitive trust change.

**18.** "One alias corresponds to the same certificate across all JDK vendors." False; alias naming differs.

**19.** "Resurrecting a root removed for a security incident is a sensible default rollback." No; requires incident-response approval.

**20.** "JDK `cacerts` changed is enough; no need to test mTLS." False; server/client trust directions differ.

**21.** "`TrustManager.checkServerTrusted` checks the hostname like an HTTPS client." No; the demo performs no endpoint identification.

**22.** "Leaving trustmanager debug on forever costs no resources." False; debugging has overhead and can leak sensitive data.

## 21. QA Checklist Before and After a CA Update

- [ ] Confirmed JDK vendor, version/build, runtime image, and `java.home`.
- [ ] Identified effective truststore (explicit, `jssecacerts`, `cacerts`, or custom).
- [ ] Distinguished identity keystore from truststore for peer authentication.
- [ ] Verified actual added/removed CAs via SHA-256 fingerprints.
- [ ] Read the JDK vendor's release notes and security updates.
- [ ] New root verified from a trusted source and approved.
- [ ] Did not randomly import a leaf or self-signed cert from a failing endpoint.
- [ ] Evaluated the expanded trust boundary when adding a CA.
- [ ] Checked cross-signed alternate chains when removing a CA.
- [ ] Checked leaf/intermediate, validity period, SAN, and algorithm constraints.
- [ ] Tested mTLS if the application authenticates client certificates.
- [ ] Tested on the real JDK/container images of staging and production.
- [ ] Prepared a CA transition plan when no security incident is involved.
- [ ] For security incidents, avoided extending trust just to avoid errors.
- [ ] Maintained truststore versioning/backups and change audit logs.
- [ ] Planned restart/reinitialization of `SSLContext` or `TrustManager`.
- [ ] Checked for old pods/processes and TLS sessions potentially holding stale trust state.
- [ ] Monitored TLS error rates, `SSLHandshakeException`, and endpoint health.
- [ ] Did not weaken TLS/certpath security properties to bypass errors.
- [ ] Did not disable hostname verification or use trust-all.
- [ ] Turned off verbose diagnostic logging after use.
- [ ] Maintained a security-compliant rollback without arbitrarily restoring withdrawn roots.

## 22. Self-Check Questions with Answers

**Question 1.** Which JEP brought a default set of root CA certificates into OpenJDK starting in Java 10?

**Answer:** **JEP 319 — Root Certificates**.

**Question 2.** Must a Root CA be trusted solely because it is self-signed?

**Answer:** No. It is a trust anchor only when placed into a trusted store/policy.

**Question 3.** Does adding root B make every HTTPS chain under B succeed immediately?

**Answer:** No. Leaf/intermediate, SAN, validity, algorithms, and other TLS conditions must still be valid.

**Question 4.** Does deleting root A from `cacerts` delete the leaf on the server?

**Answer:** No. It only removes the trust anchor from that store.

**Question 5.** If root A is removed yet a cross-signed path to root B exists, can the endpoint still connect?

**Answer:** Potentially yes, if the path and constraints are all valid.

**Question 6.** Why does updating `cacerts` not affect an app using a custom truststore?

**Answer:** Because the app does not pull trust anchors from that `cacerts`.

**Question 7.** Does default SunJSSE prioritize `jssecacerts` or `cacerts`?

**Answer:** `jssecacerts`, when no explicit `trustStore` property is set.

**Question 8.** If the explicit `trustStore` path does not exist, does the JVM use `cacerts` by default?

**Answer:** No under SunJSSE's reference implementation; trust material may be empty.

**Question 9.** Why is verifying the SHA-256 fingerprint more important than the Subject name?

**Answer:** Subjects can be spoofed or collide; the fingerprint identifies the exact certificate content to compare with a trusted source.

**Question 10.** In the demo after adding the root, what does stdout print at `afterAddAccepted`?

**Answer:** `afterAddAccepted=true`.

**Question 11.** After deleting the root from the `KeyStore` and creating a new manager, what is the result?

**Answer:** `afterRemoveAccepted=false`.

**Question 12.** Why can `previousManagerStillAccepts=true` happen?

**Answer:** The old manager loaded its trust state while the root was still present and is not guaranteed to auto-reload.

**Question 13.** Did `checkServerTrusted` in the demo verify the `localhost` hostname?

**Answer:** Not yet. That tested chain trust, not a full HTTPS handshake.

**Question 14.** Does certificate revocation mean the same thing as root removal?

**Answer:** No. Revocation policy/CRL/OCSP and removing a trust anchor are two different things.

**Question 15.** If the root remains present yet a newer JDK blocks a weak algorithm, can the connection fail?

**Answer:** Yes. `jdk.certpath.disabledAlgorithms` and `jdk.tls.disabledAlgorithms` are enforced independently.

**Question 16.** Should you disable hostname verification to restore connectivity?

**Answer:** No. Fix the certificate SAN or target endpoint URL appropriately.

**Question 17.** Why test on the final Docker image instead of a laptop?

**Answer:** JDK/vendor, `cacerts`, custom stores, and configuration can differ.

**Question 18.** When a CA is withdrawn due to compromise, should you re-import it to preserve uptime?

**Answer:** No. Handle via incident response and migrate to a safe trust path.

**Question 19.** In mTLS, do client identity keystore and truststore differ?

**Answer:** Yes. The identity store holds private key/client cert; the truststore holds anchors used to validate the peer.

**Question 20.** How do you verify a CA update is complete across a multi-pod system?

**Answer:** All pods/processes use the new trust config, integration tests against the right endpoints pass, metrics are healthy, the removed root is no longer trusted against policy, and stale TLS state has been cleared.

## 23. Still-Applicable Official Documentation Sources

1. [Oracle JDK 10 Release Notes — JEP 319 Root Certificates](https://www.oracle.com/java/technologies/javase/10all-relnotes.html): milestone giving OpenJDK default root CAs.
2. [OpenJDK JEP 319 — Root Certificates](https://openjdk.org/jeps/319): goals of bringing a trusted root CA set into OpenJDK.
3. [Oracle Java SE 25 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html): effective truststore order, `TrustManager`, and TLS certificate handling.
4. [Oracle Java SE 25 — keytool Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/keytool.html): `-list`, `-printcert`, `-importcert`, `-delete`, `-cacerts`, and fingerprint verification.
5. [Oracle Java SE 25 — Security Updates](https://docs.oracle.com/en/java/javase/25/migrate/security-updates.html): examples of security/CA removals across JDK releases.
6. [Oracle Java SE 25 — Security Properties File](https://docs.oracle.com/en/java/javase/25/security/security-properties-file.html): algorithm/certificate path/TLS restrictions.
7. [Java SE 25 — X509TrustManager](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/X509TrustManager.html): peer certificate validation contract.
8. [Java SE 25 — TrustManagerFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html): creating trust managers from trusted material.
9. [Java SE 25 — KeyStore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/KeyStore.html): managing trusted certificate entries.
10. [Oracle Java SE 27 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html): newer Java version reference.
11. [Oracle Java SE 25 — Java PKI Programmer's Guide](https://docs.oracle.com/en/java/javase/25/security/java-pki-programmers-guide.html): PKIX cert paths and anchors.

**Conclusion:** JDK additions or removals of root CAs **can change the set of TLS certificate chains trusted by a Java application**. However, the actual impact depends on the effective truststore, certificate paths/cross-signing, security algorithms, already-initialized `SSLContext`s, and differences across JDKs/container images. Verify the exact trust material, validate SHA-256 fingerprints, test against real endpoints, roll out in a controlled manner, and **never disable TLS checks just to make a connection succeed**.
