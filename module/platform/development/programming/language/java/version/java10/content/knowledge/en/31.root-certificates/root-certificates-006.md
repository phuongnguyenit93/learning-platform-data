# TrustManager and X.509 Certificate Chain Validation in Java

**Topic:** Root Certificates — Java 10 and Modern Java Releases.

When a Java application makes an HTTPS/TLS connection to a server, **receiving an X.509 certificate does not mean the server is trustworthy**. The JVM must validate the certificate chain from the end-entity (*leaf*) certificate through intermediate CAs to a **trust anchor** actively accepted by the application or environment. In JSSE (Java Secure Socket Extension), `TrustManager`, especially `X509TrustManager` and `X509ExtendedTrustManager`, performs the peer trust validation. **PKIX** (Public-Key Infrastructure X.509, RFC 5280) is the standard foundation for building and validating chains.

**Three propositions to distinguish:**

1. **Valid signature** (`signature verification`): a certificate was signed by the key corresponding to its claimed issuer. This does *not* yet prove that issuer is trusted by the application.
2. **Valid PKIX chain with an accepted trust anchor**: each step along the path is checked, and CA rules, validity periods, algorithms, critical extensions, and appropriate policies are enforced. Having a self-signed root certificate does not automatically turn it into a trusted CA.
3. **Correct server identity** (`hostname/endpoint verification`): the end-entity certificate must match the DNS name/IP of the service the client actually intends to connect to. A certificate valid for `localhost` is not automatically valid when the client accesses `127.0.0.1`.

**Java 10 focus:** JEP 319 (*Root Certificates*) open-sourced the root certificate set in `cacerts` for OpenJDK starting in JDK 10. APIs such as `TrustManagerFactory`, `X509TrustManager`, `CertPathValidator`, and PKIX predated Java 10 and **remain in use today**. This lesson does not teach algorithms or TLS protocols disabled by default; examples use RSA/SHA-256, TLS under modern runtime defaults, and never install a "trust-all manager."

This lesson includes **four complete Java programs**: inspecting certificate structure; validating and building PKIX certificate paths; using `TrustManagerFactory` to accept/reject chains; and running TLS over loopback to verify both **trust anchor** and **hostname**. Examples compile with `javac --release 10` and were tested on **OpenJDK 21**, using a root CA, an intermediate CA, and a server certificate **self-generated for a local test environment**.

## 1. Root → Intermediate → Server Model

~~~text
             ROOT CA: Demo Root CA
             self-issued / self-signed
             CONFIGURED AS TRUSTED BY CLIENT
                    (TrustAnchor)
                         |
                         | signed by root private key
                         v
          INTERMEDIATE CA: Demo Intermediate CA
              BasicConstraints: CA=true
              KeyUsage: keyCertSign
                         |
                         | signed by intermediate private key
                         v
             LEAF: CN=localhost
             SAN: DNS:localhost
             BasicConstraints: CA=false
             ExtendedKeyUsage: serverAuth
                         |
                         v
             TLS server on localhost

     Client trusts Root CA? -- No --> reject
                |
               Yes
                v
     Chain / signature / policy valid? -- No --> reject
                |
               Yes
                v
     Target hostname matches SAN? -- No --> reject
                |
               Yes
                v
           TLS authentication succeeds
~~~

In TLS, the server typically sends the **leaf** and **intermediate** (an intermediate may be omitted, in which case path building depends on the client's discovery capabilities). **Sending the self-signed root is unnecessary** because the client must already possess or trust that root **beforehand**, via a truststore or configuration. A server sending its own root creates no trust: an attacker can also generate a CA and send it.

### Role of Each Certificate

| Role | Function | Where usually stored |
| --- | --- | --- |
| **Root CA / trust anchor** | Starting point of trust policy; verifies CA keys below it | Client's truststore or PKIX config |
| **Intermediate CA** | CA signed by root or superior CA, used to sign subordinate certs | Server certificate chain, intermediate store, or `CertStore` |
| **Leaf/server** | Binds public key to service identity, typically with SAN and EKU `serverAuth` | Server keystore and chain sent by server in TLS |
| **Server private key** | Proves server possesses secret key matching leaf certificate | Server-side `KeyStore`/secret manager, **never placed in client truststore** |
| **Root CA private key** | Authority to issue/delegate CA certificates | Strictly protected; **never distributed to clients** |

**A Root CA can be represented as a `TrustAnchor` by a certificate or a CA name + public key.** Not every root sits in a Java `CertPath` list; by PKIX rules, the certificate representing the trust anchor **does not belong in the input `CertPath` to be validated**.

## 2. A Self-Signed Certificate Does Not Equal Trusted

**Self-signed** describes how a certificate is signed: issuer and subject may match and the signature verifies with the public key inside that certificate itself. That is a cryptographic property, not an administrative decision that the CA is trustworthy.

~~~text
An arbitrary self-signed CA:
  CN=Unknown Root
  Self-signature verifies successfully
  ...
  Client lacks this Root in its TrustAnchor list
            =>
  Cannot build a path to an accepted root
            =>
  Standard connection must be rejected
~~~

**Trust is a configuration decision.** In Java, that decision usually lives in a `KeyStore` used as a **truststore**, or in a set of `TrustAnchor` objects passed to `PKIXParameters`.

An intermediate certificate signed by a root **is not automatically a trust anchor** unless application policy explicitly puts it in the trusted set. Adding an intermediate as a trust anchor is a decision to trust that intermediate CA directly and can alter delegation boundaries. Do not import arbitrary intermediates found on the Internet into a truststore just to "get rid of the SSL error."

## 3. `TrustManager`, `KeyManager`, and `SSLContext`

Three concepts in JSSE solve different problems:

| Component | Responsibility | Commonly used data |
| --- | --- | --- |
| `TrustManager` | **Determines whether to trust the peer** | Trust anchors, CA certificates, policy |
| `X509TrustManager` | Validates X.509 certificates for peer client/server | Certificate chain, `authType` |
| `X509ExtendedTrustManager` | Checks X.509 **bound to a `Socket`/`SSLEngine`**, handling `SSLParameters`/endpoint identification | Chain, TLS session/context, algorithm constraints, host |
| `TrustManagerFactory` | Creates provider-implemented trust managers | Truststore `KeyStore` or CertPath parameters |
| `KeyManager` | **Selects one's own identity and private key** | One's own private key, leaf, and certificate chain |
| `KeyManagerFactory` | Creates key managers from key material | Private-key keystore |
| `SSLContext` | Aggregates TLS configuration, key/trust managers, `SecureRandom`, sessions | `init(keyManagers, trustManagers, random)` |
| `CertPathBuilder` | Finds/assembles a certificate path to a trust anchor | Target selector, intermediate certificates, anchors |
| `CertPathValidator` | Validates an **already-provided certificate path** | Ordered `CertPath` and `PKIXParameters` |

**Do not swap truststore and keystore:** a client trusting a root through a truststore **does not need to know the root's private key**. The server uses its own private key from its keystore to prove identity; the client verifies using public-key certificates and trust anchors. In mTLS, both sides may need a key manager and a trust manager because both client and server present certificates.

### `X509TrustManager` API

~~~java
void checkServerTrusted(X509Certificate[] chain, String authType)
        throws CertificateException;

void checkClientTrusted(X509Certificate[] chain, String authType)
        throws CertificateException;

X509Certificate[] getAcceptedIssuers();
~~~

These are **method signatures**, not a standalone Java file. `checkServerTrusted` is called when the **client** must verify the server certificate, whereas `checkClientTrusted` is called when the **server** verifies the client certificate in mTLS. **If untrusted, the implementation throws `CertificateException`.** It does not return `false`.

`authType` represents the actual authentication type. **In live TLS let JSSE/provider choose the appropriate value; do not hardcode `"RSA"` in a custom production trust manager assuming it fits every TLS handshake.** The demo uses `"RSA"` because the test certificates use RSA and call the API directly.

### Why Use `X509ExtendedTrustManager` When Extending?

`X509TrustManager` receives only the chain and `authType`, **not the socket/TLS engine**. Meanwhile `X509ExtendedTrustManager` provides overloads accepting `Socket` or `SSLEngine`, allowing checks against connection constraints and **endpoint identification** when `SSLParameters` are configured properly. Current Oracle JSSE recommends this capability over writing classes implementing only the legacy interface, especially for modern TLS.

**You do not need to subclass `X509ExtendedTrustManager` yourself.** Most applications should use the **trust manager created by `TrustManagerFactory`** rather than implementing cryptographic verification policies by hand.

## 4. Steps in PKIX Certificate Path Validation

For a path `leaf → intermediate → trust anchor`, the validator checks many conditions:

1. **Issuer/subject linkage and signatures:** leaf's issuer corresponds to intermediate; leaf's signature verifies with intermediate's public key; intermediate corresponds to root or superior CA.
2. **An accepted trust anchor:** the path must terminate at a CA/public key already in the application's trusted set. Never add a root received from the peer into the trust set automatically.
3. **Validity:** `notBefore`/`notAfter` of certificates must be valid at validation time; an explicit evaluation date can be set in `PKIXParameters`.
4. **Basic Constraints:** certificates acting as CAs must be authorized to sign subordinates; leaves normally have `CA=false`.
5. **Key Usage:** CAs need `keyCertSign`; leaves must have key usage appropriate for TLS and the negotiated algorithm.
6. **Extended Key Usage (EKU):** a TLS server leaf typically requires `id-kp-serverAuth` if the extension is present.
7. **Path length/name constraints/certificate policies:** intermediate CA depth limits, namespace limits, and policies must be enforced when present.
8. **Critical extensions:** unsupported/unrecognized `critical` extensions cause path validation to fail.
9. **Algorithm/key strength:** security policy configuration can disable weak algorithms or short keys, e.g., `jdk.certpath.disabledAlgorithms` and TLS restrictions.
10. **Revocation policy:** CRL/OCSP/`PKIXRevocationChecker` operate only according to configuration and available data; there is no guarantee every path is always checked for revocation.
11. **Hostname verification:** checking the **expected service name** against the leaf's SAN is typically an HTTPS/endpoint step, and **cannot be inferred solely from a `CertPathValidator.validate` result**.

**Common pitfall:** calling `leaf.verify(intermediate.getPublicKey())` directly verifies only **a single signature**. It does not perform full `BasicConstraints`, EKU, name constraints, policy, revocation, or hostname verification.

### Path Validation vs. Path Building

- **`CertPathValidator`**: given an **already-ordered list of certificates**, uses `PKIXParameters` to validate it.
- **`CertPathBuilder`**: given a target certificate and sources of candidate certificates, **searches for a valid path** ending at a trust anchor.
- **`CertPath`** for X.509 is normally ordered **leaf first, intermediates after**, **without adding the root trust anchor to the list**.
- **JSSE `X509TrustManager.checkServerTrusted`** may use path building/validation to a trusted root per implementation and configured cert stores; applications should not assume the peer always sends every certificate or that the JVM automatically downloads every intermediate from the Internet.

### "PKIX Valid" Is Not Enough for HTTPS

A certificate path may be valid in signature, validity, and policy yet contain only **SAN `DNS:localhost`**. If the client connects to **`127.0.0.1`**, that IP **does not match the SAN**, so **a TLS client with HTTPS endpoint verification enabled must reject it**. This is not a chain-of-trust error, it is a server identity error.

## 5. Default Truststore and `cacerts` in Java

JSSE normally locates trust material via runtime configuration:

1. If `javax.net.ssl.trustStore` is declared, SunJSSE uses the referenced truststore (with type/password/provider if specified). **If the specified path does not exist, the trust manager may operate with an empty truststore, causing all public certificates to fail**, rather than falling back to `cacerts`.
2. If no truststore is specified, SunJSSE first looks for the JSSE-specific truststore `jssecacerts` (if present), then the `cacerts` bundled with the JDK.
3. If no trust material source exists, the default trust manager may have no CAs to trust.
4. Specific truststores and trust policies can vary by JDK distribution/provider, Java image, OS, or deployment configuration; **do not assume the host's truststore equals the truststore inside a Docker image**.

**JEP 319 (Java 10):** OpenJDK added the root CA certificates of the Java SE Root CA program into `cacerts` to enable practical TLS validation out of the box in OpenJDK builds. **This is a vendor-maintained trust anchor source**, not "every root in the world is trusted" or "every Java 10, 17, 21, 25 definitely has the exact same root list." Roots can be added/removed/distrusted per security policy and update releases.

### Inspecting the Truststore Without Arbitrary Edits

~~~bash
keytool -list -cacerts
~~~

`keytool -list -cacerts` prompts for a passphrase when appropriate; it displays certificate entries of the JDK in use. To inspect a single alias:

~~~bash
keytool -list -v -cacerts -alias <actual-alias>
~~~

In this command, replace the `<actual-alias>` token with an **existing alias** listed by the previous command (this is a parameterized operational command, not Java program output). **Do not edit the host JDK's `cacerts` file** just for experiments; use a dedicated truststore, and package artifacts explicitly in CI/CD.

**Warning:** passing `javax.net.ssl.trustStorePassword` on the command line can leak it in process listings/logs. Use appropriate secrets management instead of exposing real secrets in scripts. The password `changeit` in the examples below is **only for local test keys**, not a production security recommendation.

## 6. Preparing a Completely Local Set of Demo Certificates

So the examples have **deterministic inputs with no dependency on the Internet or any external website**, use `keytool` from the JDK to issue:

- `root.p12`: private key of Demo Root CA (for testing only).
- `root.pem`: public root CA certificate.
- `intermediate.p12`: private key + certificate chain of Demo Intermediate CA.
- `intermediate.pem`: intermediate certificate signed by the root CA.
- `server.p12`: server private key + certificate chain, for loopback TLS.
- `server.pem`: server certificate signed by the intermediate, with **DNS SAN:`localhost`**.
- `wrong-root.pem`: unrelated root CA, used for negative testing.

**Run only in a dedicated test directory and delete the private keys after learning.** Never commit `root.p12`, `intermediate.p12`, or demo passwords to a repository or deployment image. The root CA generation config here is strictly for **hands-on practice**.

### Step 1 — RSA/SHA-256 Root CA

~~~bash
keytool -genkeypair -alias root -keyalg RSA -keysize 3072 -sigalg SHA256withRSA -dname "CN=Demo Root CA,O=Training,C=VN" -ext "bc:critical=ca:true,pathlen:1" -ext "ku:critical=keyCertSign,cRLSign" -validity 365 -storetype PKCS12 -keystore root.p12 -storepass changeit -keypass changeit -noprompt

keytool -exportcert -rfc -alias root -keystore root.p12 -storepass changeit -file root.pem
~~~

`basicConstraints CA=true` and `keyUsage keyCertSign` mark this as a CA certificate. `pathlen:1` restricts the number of subordinate intermediate CAs per PKIX interpretation. **The private key in `root.p12` is sensitive material**, not trust material to distribute to clients.

### Step 2 — Create Intermediate CA and Have Root Sign It

~~~bash
keytool -genkeypair -alias intermediate -keyalg RSA -keysize 3072 -sigalg SHA256withRSA -dname "CN=Demo Intermediate CA,O=Training,C=VN" -validity 180 -storetype PKCS12 -keystore intermediate.p12 -storepass changeit -keypass changeit -noprompt

keytool -certreq -alias intermediate -keystore intermediate.p12 -storepass changeit -file intermediate.csr

keytool -gencert -alias root -keystore root.p12 -storepass changeit -infile intermediate.csr -outfile intermediate.pem -rfc -validity 120 -ext "bc:critical=ca:true,pathlen:0" -ext "ku:critical=keyCertSign,cRLSign"

keytool -importcert -alias root -file root.pem -keystore intermediate.p12 -storepass changeit -noprompt
keytool -importcert -alias intermediate -file intermediate.pem -keystore intermediate.p12 -storepass changeit -noprompt
~~~

`pathlen:0` on the intermediate means **it cannot issue another intermediate CA below it**, yet it can still sign end-entity server certificates.

### Step 3 — Issue Server Certificate with DNS SAN

~~~bash
keytool -genkeypair -alias server -keyalg RSA -keysize 2048 -sigalg SHA256withRSA -dname "CN=localhost,O=Training,C=VN" -validity 90 -storetype PKCS12 -keystore server.p12 -storepass changeit -keypass changeit -ext "san=dns:localhost" -noprompt

keytool -certreq -alias server -keystore server.p12 -storepass changeit -file server.csr -ext "san=dns:localhost"

keytool -gencert -alias intermediate -keystore intermediate.p12 -storepass changeit -infile server.csr -outfile server.pem -rfc -validity 60 -ext "bc:critical=ca:false" -ext "ku:critical=digitalSignature,keyEncipherment" -ext "eku=serverAuth" -ext "san=dns:localhost"

keytool -importcert -alias root -file root.pem -keystore server.p12 -storepass changeit -noprompt
keytool -importcert -alias intermediate -file intermediate.pem -keystore server.p12 -storepass changeit -noprompt
keytool -importcert -alias server -file server.pem -keystore server.p12 -storepass changeit -noprompt
~~~

The `-gencert` and `-importcert` commands were tested on JDK 21 with a chain length of **3 certificates** in `server.p12`. When issuing/testing with another JDK, inspect the output and ensure `root.p12`/`intermediate.p12` remain in an offline/test CA environment. **In production, never provision a private root key on the same server serving TLS.**

**Note:** `server.pem` exported by `keytool -gencert -rfc` may contain multiple PEM certificates. In the examples below, `CertificateFactory.generateCertificate(InputStream)` reads **the first certificate (leaf)**; `intermediate.pem` likewise reads the first intermediate. If you want to read an entire chain, use `generateCertificates(...)` or decode in the appropriate format.

### Step 4 — Wrong Root CA for Negative Test

~~~bash
keytool -genkeypair -alias wrongroot -keyalg RSA -keysize 2048 -sigalg SHA256withRSA -dname "CN=Unrelated Root CA,O=Training,C=VN" -ext "bc:critical=ca:true" -ext "ku:critical=keyCertSign,cRLSign" -validity 365 -storetype PKCS12 -keystore wrong-root.p12 -storepass changeit -keypass changeit -noprompt

keytool -exportcert -rfc -alias wrongroot -keystore wrong-root.p12 -storepass changeit -file wrong-root.pem
~~~

Use a **separate root that did not sign the intermediate/server** to test missing trust paths. No external endpoints are called anywhere in this issuance flow.

### Checking the Certificate Chain in the Demo Keystore

~~~bash
keytool -list -v -keystore server.p12 -storepass changeit -alias server
~~~

In the test environment, the entry is `PrivateKeyEntry` with certificate chain length **3**. Do not hardcode a PEM fingerprint string in documentation: `keytool` generates **a different keypair and serial on each run**, so the thumbprint will differ.

## 7. Java 10 Program #1 — Reading and Inspecting Certificate Structure

File **`ReadCertificatesDemo.java`**:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.util.Collection;
import java.util.List;

public class ReadCertificatesDemo {
    static X509Certificate load(String file) throws Exception {
        try (InputStream in = Files.newInputStream(Paths.get(file))) {
            return (X509Certificate) CertificateFactory.getInstance("X.509")
                    .generateCertificate(in);
        }
    }

    static boolean sanContainsDns(X509Certificate certificate, String expected)
            throws Exception {
        Collection<List<?>> sans = certificate.getSubjectAlternativeNames();
        if (sans == null) return false;
        for (List<?> san : sans) {
            if (Integer.valueOf(2).equals(san.get(0))
                    && expected.equals(san.get(1))) {
                return true;
            }
        }
        return false;
    }

    public static void main(String[] args) throws Exception {
        X509Certificate root = load("root.pem");
        X509Certificate intermediate = load("intermediate.pem");
        X509Certificate server = load("server.pem");

        root.checkValidity();
        intermediate.checkValidity();
        server.checkValidity();

        root.verify(root.getPublicKey());
        intermediate.verify(root.getPublicKey());
        server.verify(intermediate.getPublicKey());

        System.out.println("root-self-issued=" +
                root.getSubjectX500Principal()
                        .equals(root.getIssuerX500Principal()));
        System.out.println("intermediate-is-ca=" +
                (intermediate.getBasicConstraints() >= 0));
        System.out.println("server-is-end-entity=" +
                (server.getBasicConstraints() < 0));
        System.out.println("server-san-localhost=" +
                sanContainsDns(server, "localhost"));
        System.out.println("signature-links-verified=true");
    }
}
~~~

Run in the directory containing the generated PEM files:

~~~bash
javac --release 10 ReadCertificatesDemo.java
java ReadCertificatesDemo
~~~

**Verified stdout:**

~~~text
root-self-issued=true
intermediate-is-ca=true
server-is-end-entity=true
server-san-localhost=true
signature-links-verified=true
~~~

Explanation:

- `getBasicConstraints() >= 0` indicates the certificate acts as a CA; `< 0` indicates the leaf is not a CA.
- SAN type **2** is a DNS name per `X509Certificate.getSubjectAlternativeNames()`; `localhost` is a valid SAN for hostname `localhost`.
- `root.verify(root.getPublicKey())` verifies the self-signature; that **does not create trust by itself**.
- `intermediate.verify(root.getPublicKey())` and `server.verify(intermediate.getPublicKey())` check the signature links in the test.
- **This program does not replace PKIX validation or a TLS client's hostname verification.** It does not check full policies, EKU, name constraints, trust anchor, or revocation.

## 8. Java 10 Program #2 — `CertPathValidator` and `CertPathBuilder`

In an X.509 certificate path passed to PKIX, the order is **leaf first → intermediates after**; the root trust anchor is supplied **separately** in `PKIXParameters`. This is a crucial difference from "the server sent three certificates, so add all three to `CertPath`."

File **`PkixChainDemo.java`**:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.security.cert.CertPath;
import java.security.cert.CertPathBuilder;
import java.security.cert.CertPathValidator;
import java.security.cert.CertPathValidatorException;
import java.security.cert.CertStore;
import java.security.cert.CertificateFactory;
import java.security.cert.CollectionCertStoreParameters;
import java.security.cert.PKIXBuilderParameters;
import java.security.cert.PKIXCertPathBuilderResult;
import java.security.cert.PKIXCertPathValidatorResult;
import java.security.cert.PKIXParameters;
import java.security.cert.TrustAnchor;
import java.security.cert.X509CertSelector;
import java.security.cert.X509Certificate;
import java.util.Arrays;
import java.util.Collections;
import java.util.Date;
import java.util.Set;

public class PkixChainDemo {
    static X509Certificate load(String file) throws Exception {
        try (InputStream in = Files.newInputStream(Paths.get(file))) {
            return (X509Certificate) CertificateFactory.getInstance("X.509")
                    .generateCertificate(in);
        }
    }

    static boolean fails(CertPath path, PKIXParameters params)
            throws Exception {
        try {
            CertPathValidator.getInstance("PKIX").validate(path, params);
            return false;
        } catch (CertPathValidatorException expected) {
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        X509Certificate root = load("root.pem");
        X509Certificate intermediate = load("intermediate.pem");
        X509Certificate server = load("server.pem");
        X509Certificate wrongRoot = load("wrong-root.pem");

        CertificateFactory certificates =
                CertificateFactory.getInstance("X.509");
        CertPath path = certificates.generateCertPath(
                Arrays.asList(server, intermediate));

        Set<TrustAnchor> trusted =
                Collections.singleton(new TrustAnchor(root, null));
        PKIXParameters params = new PKIXParameters(trusted);

        System.out.println("pkixparameters-revocation-default=" +
                params.isRevocationEnabled());

        // ONLY FOR OFFLINE REPRODUCIBLE TEST:
        // This skips revocation status; production needs a real policy.
        params.setRevocationEnabled(false);

        PKIXCertPathValidatorResult result =
                (PKIXCertPathValidatorResult)
                CertPathValidator.getInstance("PKIX")
                        .validate(path, params);

        System.out.println("pkix-valid=true");
        System.out.println("path-certificate-count=" +
                path.getCertificates().size());
        System.out.println("anchor-not-in-path=" +
                !path.getCertificates().contains(root));
        System.out.println("correct-trust-anchor=" +
                root.equals(result.getTrustAnchor().getTrustedCert()));

        CertPath missingIntermediate = certificates.generateCertPath(
                Collections.singletonList(server));
        System.out.println("missing-intermediate-rejected=" +
                fails(missingIntermediate, params));

        PKIXParameters wrongParams = new PKIXParameters(
                Collections.singleton(new TrustAnchor(wrongRoot, null)));
        wrongParams.setRevocationEnabled(false);
        System.out.println("wrong-anchor-rejected=" +
                fails(path, wrongParams));

        PKIXParameters expiredParams = new PKIXParameters(trusted);
        expiredParams.setRevocationEnabled(false);
        expiredParams.setDate(new Date(
                server.getNotAfter().getTime() + 24L * 60 * 60 * 1000));
        System.out.println("expired-server-rejected=" +
                fails(path, expiredParams));

        X509CertSelector selector = new X509CertSelector();
        selector.setCertificate(server);
        PKIXBuilderParameters buildParams =
                new PKIXBuilderParameters(trusted, selector);
        buildParams.setRevocationEnabled(false);
        buildParams.addCertStore(CertStore.getInstance("Collection",
                new CollectionCertStoreParameters(
                        Arrays.asList(server, intermediate))));

        PKIXCertPathBuilderResult buildResult =
                (PKIXCertPathBuilderResult)
                CertPathBuilder.getInstance("PKIX").build(buildParams);
        System.out.println("built-certificates=" +
                buildResult.getCertPath().getCertificates().size());
        System.out.println("built-root-trusted=" +
                root.equals(buildResult.getTrustAnchor().getTrustedCert()));
    }
}
~~~

Compile and run:

~~~bash
javac --release 10 PkixChainDemo.java
java PkixChainDemo
~~~

**Verified stdout on OpenJDK 21:**

~~~text
pkixparameters-revocation-default=true
pkix-valid=true
path-certificate-count=2
anchor-not-in-path=true
correct-trust-anchor=true
missing-intermediate-rejected=true
wrong-anchor-rejected=true
expired-server-rejected=true
built-certificates=2
built-root-trusted=true
~~~

### Reading Each Negative Test

- **`missing-intermediate-rejected=true`:** `CertPathValidator` receives a path with only the leaf and no intermediate; in the demo there is no direct path to the root.
- **`wrong-anchor-rejected=true`:** leaf/intermediate are both present, yet the root in policy **is not the CA that signed the path**; valid step-by-step signatures are **still insufficient for trust**.
- **`expired-server-rejected=true`:** the validator is instructed to evaluate **after the leaf's `notAfter` date**, so the path fails validity checks. Never intentionally alter the real machine clock.
- **`built-certificates=2`:** `CertPathBuilder` retrieves server/intermediate from `CertStore` and builds a path to the root; the root stays in `TrustAnchor` and **is not part of the path's certificate list**.

### Special Note on Revocation

`new PKIXParameters(Set<TrustAnchor>)` has `isRevocationEnabled()==true` **by API contract**. The demo intentionally calls `setRevocationEnabled(false)` so all **offline** tests have deterministic output because test certificates have no CRL/OCSP responder. **This is a relaxation strictly for the hands-on exercise**, not a PKIX configuration to apply broadly in production. If an application requires revocation, design CRL/OCSP and appropriate network/error response policies.

**Commonly confused difference:** According to the Oracle JSSE Guide, when SunJSSE's PKIX `TrustManagerFactory` is initialized with `init(KeyStore)`, revocation checking in that default configuration is **disabled**; this **does not contradict** a newly constructed **`PKIXParameters` defaulting to `true`**, because those are two different configuration paths. Do not rely on a hearsay default and skip checking your real service's revocation policy.

## 9. Java 10 Program #3 — `TrustManagerFactory` with a Trusted Root CA

This test uses an **in-memory truststore** containing just Demo Root CA; it does not modify the installed JDK's `cacerts`.

File **`TrustManagerDemo.java`**:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.security.KeyStore;
import java.security.cert.CertificateException;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import javax.net.ssl.TrustManager;
import javax.net.ssl.TrustManagerFactory;
import javax.net.ssl.X509ExtendedTrustManager;
import javax.net.ssl.X509TrustManager;

public class TrustManagerDemo {
    static X509Certificate load(String file) throws Exception {
        try (InputStream in = Files.newInputStream(Paths.get(file))) {
            return (X509Certificate) CertificateFactory.getInstance("X.509")
                    .generateCertificate(in);
        }
    }

    static X509TrustManager managerFor(X509Certificate anchor)
            throws Exception {
        KeyStore trustStore = KeyStore.getInstance("PKCS12");
        trustStore.load(null, null);
        trustStore.setCertificateEntry("selected-anchor", anchor);

        TrustManagerFactory factory =
                TrustManagerFactory.getInstance("PKIX");
        factory.init(trustStore);

        for (TrustManager manager : factory.getTrustManagers()) {
            if (manager instanceof X509TrustManager) {
                return (X509TrustManager) manager;
            }
        }
        throw new IllegalStateException(
                "No X.509 manager from provider");
    }

    static boolean rejected(X509TrustManager manager,
                            X509Certificate[] chain) {
        try {
            manager.checkServerTrusted(chain, "RSA");
            return false;
        } catch (CertificateException expected) {
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        X509Certificate root = load("root.pem");
        X509Certificate intermediate = load("intermediate.pem");
        X509Certificate leaf = load("server.pem");

        X509TrustManager trusted = managerFor(root);
        trusted.checkServerTrusted(
                new X509Certificate[]{leaf, intermediate}, "RSA");

        System.out.println("server-chain-trusted=true");
        System.out.println("selected-is-extended=" +
                (trusted instanceof X509ExtendedTrustManager));
        System.out.println("accepted-issuers=" +
                trusted.getAcceptedIssuers().length);

        System.out.println("missing-intermediate-rejected=" +
                rejected(trusted,
                        new X509Certificate[]{leaf}));

        System.out.println("wrong-root-rejected=" +
                rejected(managerFor(load("wrong-root.pem")),
                        new X509Certificate[]{leaf, intermediate}));
    }
}
~~~

Run:

~~~bash
javac --release 10 TrustManagerDemo.java
java TrustManagerDemo
~~~

**Verified stdout on OpenJDK 21/SunJSSE:**

~~~text
server-chain-trusted=true
selected-is-extended=true
accepted-issuers=1
missing-intermediate-rejected=true
wrong-root-rejected=true
~~~

### Conclusions You Can and Cannot Draw

- `checkServerTrusted` **does not throw an exception** for a proper chain and matching trust anchor → trust validation passed under current API/algorithms/provider.
- `selected-is-extended=true` shows `TrustManagerFactory("PKIX")` on SunJSSE returned a manager supporting connection-sensitive overloads. **Do not assume every provider guarantees the same class/implementation.**
- `getAcceptedIssuers().length==1` because the demo truststore contains one root CA. **This is not a method returning "total number of trusted servers"**; it lists the issuer certificates the manager is prepared to consider.
- Missing intermediate or trusting only the wrong root → check fails in the demo.
- **`checkServerTrusted(chain,"RSA")` does not know the hostname** of a specific HTTPS connection. There is no endpoint identification for `localhost`/`127.0.0.1` in this program yet.
- Trusting only a test root in a **scoped `SSLContext`** means the client **does not automatically inherit all default JDK CA anchors**. If a service must connect simultaneously to public HTTPS and internal PKI, design your truststore/`SSLContext` policy intentionally; never assume a custom truststore automatically merges `cacerts`.

**Never do:** implement `X509TrustManager` with an empty `checkServerTrusted`, or a `HostnameVerifier` that always returns `true`. Those snippets **remove protection against server-impersonation attacks**, not provide a valid TLS fix.

## 10. Hostname Checking: A Valid Trust Chain Can Still Have the Wrong SAN

HTTPS authenticates **the exact peer the client intends to contact**, not merely "a server certificate issued by some trusted CA." In JSSE, `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` requests endpoint identity verification under HTTPS rules during the TLS handshake when using a properly supporting trust manager/provider.

Example:

~~~java
SSLParameters params = socket.getSSLParameters();
params.setEndpointIdentificationAlgorithm("HTTPS");
socket.setSSLParameters(params);
socket.startHandshake();
~~~

This is a **code snippet inside a method**, not a standalone program. Never just call `checkServerTrusted(chain, "RSA")` and assume the hostname was verified. With clients using `HttpsURLConnection`, Java `HttpClient` (Java 11+), or other HTTP frameworks, use the **library's default, policy-compliant endpoint verification configuration**; never disable host verification to work around a certificate mismatch.

**`SAN DNS:localhost` matches only the DNS hostname `localhost`, and does not automatically match IP address `127.0.0.1`.** If a client connects by IP, the leaf needs an appropriate **IP SAN** (not just a DNS SAN). In production, issue certificates with the actual name clients will use, rather than creating a new root CA to mask a name error.

## 11. Java 10 Program #4 — Loopback TLS Verifying Both Trust and Hostname

This example starts a **TLS server solely on loopback `127.0.0.1`** using the lab's `server.p12`, then makes three client connections:

1. Trusts the right Root CA and verifies hostname `localhost` → **succeeds**.
2. Trusts the right Root CA yet verifies name `127.0.0.1` → **rejected** because the leaf has only **DNS SAN:`localhost`**.
3. Trusts **`wrong-root.pem`** while hostname is still `localhost` → **rejected** because there is no matching trust anchor.

No Internet access and no changes to `cacerts`.

Create **`LocalTlsHostnameDemo.java`**:

~~~java
import java.io.InputStream;
import java.net.InetAddress;
import java.net.Socket;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.security.KeyStore;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLHandshakeException;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLServerSocket;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.TrustManagerFactory;

public class LocalTlsHostnameDemo {
    static X509Certificate certificate(String path) throws Exception {
        try (InputStream in = Files.newInputStream(Paths.get(path))) {
            return (X509Certificate) CertificateFactory.getInstance("X.509")
                    .generateCertificate(in);
        }
    }

    static SSLContext tlsServer() throws Exception {
        char[] password = "changeit".toCharArray(); // Local demo only.
        KeyStore serverKeys = KeyStore.getInstance("PKCS12");
        try (InputStream in =
                Files.newInputStream(Paths.get("server.p12"))) {
            serverKeys.load(in, password);
        }

        KeyManagerFactory keys = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        keys.init(serverKeys, password);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(keys.getKeyManagers(), null, null);
        return context;
    }

    static SSLContext tlsClient(X509Certificate root) throws Exception {
        KeyStore trust = KeyStore.getInstance("PKCS12");
        trust.load(null, null);
        trust.setCertificateEntry("local-root", root);

        TrustManagerFactory managers =
                TrustManagerFactory.getInstance("PKIX");
        managers.init(trust);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, managers.getTrustManagers(), null);
        return context;
    }

    static boolean connect(SSLContext context, int port,
                           String tlsPeerName) throws Exception {
        try (Socket tcp = new Socket("127.0.0.1", port);
             SSLSocket tls = (SSLSocket) context.getSocketFactory()
                     .createSocket(tcp, tlsPeerName, port, true)) {
            SSLParameters params = tls.getSSLParameters();
            params.setEndpointIdentificationAlgorithm("HTTPS");
            tls.setSSLParameters(params);
            tls.startHandshake();
            return true;
        } catch (SSLHandshakeException expected) {
            return false;
        }
    }

    public static void main(String[] args) throws Exception {
        SSLContext serverContext = tlsServer();
        SSLContext clientTrusted =
                tlsClient(certificate("root.pem"));
        SSLContext clientUntrusted =
                tlsClient(certificate("wrong-root.pem"));

        try (SSLServerSocket server = (SSLServerSocket)
                serverContext.getServerSocketFactory().createServerSocket(
                        0, 10, InetAddress.getByName("127.0.0.1"))) {
            server.setSoTimeout(8000);

            Thread listener = new Thread(() -> {
                for (int i = 0; i < 3; i++) {
                    try (SSLSocket tls =
                            (SSLSocket) server.accept()) {
                        tls.setSoTimeout(4000);
                        tls.startHandshake();
                    } catch (Exception expectedForRejectedClient) {
                        // Negative test clients intentionally reject TLS.
                    }
                }
            }, "local-tls-listener");
            listener.start();

            boolean valid = connect(clientTrusted,
                    server.getLocalPort(), "localhost");
            boolean hostnameMismatch = connect(clientTrusted,
                    server.getLocalPort(), "127.0.0.1");
            boolean untrusted = connect(clientUntrusted,
                    server.getLocalPort(), "localhost");

            listener.join(10000);
            if (listener.isAlive()) {
                server.close();
                throw new IllegalStateException(
                        "Server thread did not finish");
            }

            System.out.println("trusted-chain-and-hostname=" + valid);
            System.out.println("mismatched-ip-rejected=" +
                    !hostnameMismatch);
            System.out.println("untrusted-root-rejected=" +
                    !untrusted);
        }
    }
}
~~~

Run (in the same directory as `server.p12`, `root.pem`, and `wrong-root.pem`):

~~~bash
javac --release 10 LocalTlsHostnameDemo.java
java LocalTlsHostnameDemo
~~~

**Verified stdout:**

~~~text
trusted-chain-and-hostname=true
mismatched-ip-rejected=true
untrusted-root-rejected=true
~~~

**Analyzing the results:**

- All three TCP connections go to `127.0.0.1` to run locally. However, the TLS peer names passed to `createSocket(..., tlsPeerName, ...)` are `localhost` or `127.0.0.1`. Endpoint identification **relies on the peer name being verified**, not just the TCP address used to carry bytes.
- The passing case uses the trusted server → intermediate → root chain while the SAN matches `localhost`.
- The hostname mismatch case still has the **right CA**, yet fails the **TLS identity check** because the leaf has no `IP SAN:127.0.0.1`.
- The wrong root case uses the **right name**, yet has no trust path leading to a client-permitted CA.
- The code catches `SSLHandshakeException` for the two negative cases without disabling verification. `listener` also tolerates clients intentionally rejecting handshakes; this is a **local test harness**, not a production server. In production, classify and log handshake errors rather than catching broadly.
- The password `changeit` and root private key in this test suite **must not be used in real products**. Never deploy hardcoded passwords or store root private keys on application servers.

## 12. When You Encounter `PKIX path building failed`

Typical errors in Java HTTPS clients:

~~~text
javax.net.ssl.SSLHandshakeException:
    PKIX path building failed
sun.security.provider.certpath.SunCertPathBuilderException:
    unable to find valid certification path to requested target
~~~

This is an **example message format** from SunJSSE/OpenJDK; exact text can vary by JDK/provider. It usually indicates **no valid certificate path could be found to a trusted trust anchor**, yet you must not immediately conclude "Java is definitely missing a root CA."

Possible causes:

| Symptom | Cause to check | Proper fix |
| --- | --- | --- |
| Server uses internal/private CA | Client lacks the **organization-approved root CA** | Add the right root certificate to a dedicated truststore and manage lifecycle |
| Server sends leaf but omits intermediate | Cannot build path to root | **Fix server configuration** to send the proper intermediate chain |
| Client runs in a container different from host | JDK image has a different truststore | Inspect the truststore of the actual process/container |
| `javax.net.ssl.trustStore` points to wrong path | JVM loads an empty or wrong truststore | Check path, format, type, secret, and permissions |
| Root is in truststore yet policy rejects it | Expired leaf, key usage, name constraints, algorithm restrictions, revocation | Inspect exception cause and scoped `certpath` debug |
| Valid certificate yet wrong hostname | `SSLHandshakeException` for name mismatch | Fix SAN/target service; **never disable hostname verification** |
| Server certificate expired | `CertificateExpiredException` or PKIX validation error | Renew/redeploy valid certificate |
| Previously trusted CA was removed | Root store/security update changed | Check root policy/rollover; do not downgrade TLS security |
| Incompatible TLS version/cipher | Protocol negotiation failed, not necessarily trust | Inspect TLS handshake logs and security algorithms |
| Client cert in mTLS rejected | Server trust manager rejects client chain | Check client key material, server's CA root, EKU `clientAuth` |

**Not every TLS error is `PKIX path building failed`.** Protocol/cipher mismatch, certificate parsing, hostname mismatch, revocation failure, and client authentication differ. Check the **root cause of the exception**, not only the top of the stack trace.

### Enabling JSSE and CertPath Diagnostic Logs

In a test environment, you can use:

~~~bash
java -Djavax.net.debug=ssl,handshake,trustmanager -Djava.security.debug=certpath -jar your-app.jar
~~~

This is a **diagnostic command with a specific application JAR**; replace `your-app.jar` with the actual artifact. It can print extensive information about handshakes, trust managers, path building, server identity, and configuration. **Do not leave overly broad debugging enabled in production long-term:** logs incur overhead, can expose sensitive metadata, and produce massive output. Never send raw debug logs containing internal details/certificates to unauthorized parties.

### Checking What Chain the Server Sends

Outside Java, with OpenSSL in an authorized environment:

~~~bash
openssl s_client -connect example.test:443 -servername example.test -showcerts
~~~

This is an **illustrative command**, not a request to connect to a live external URL or advice to treat "Verify return code 0" as complete proof for Java. Replace the host with a valid address you own/have permission to test. **OpenSSL uses a different truststore** than the JDK, so a successful OpenSSL result **does not guarantee** a Java client uses a similar truststore.

## 13. Revocation: CRL/OCSP Are Not Always Enabled Automatically

A certificate may still be within its validity dates yet be **revoked** by the CA due to key compromise or status change. Verification mechanisms:

- **CRL (Certificate Revocation List):** list of revoked certificates published by the CA, requiring a trusted and valid CRL source.
- **OCSP:** querying a responder or using stapled/provided information per protocol/provider; check freshness, nonce/policy, and connection errors.
- **`PKIXRevocationChecker`:** API for controlling revocation in PKIX path validation.
- **Provider security properties:** JSSE/CertPath have several properties related to OCSP, CRLDP, and revocation; behavior can vary by initialization and security policy.

**Two most easily confused defaults:**

1. A `new PKIXParameters(anchors)` has **revocation enabled = true** per Javadoc.
2. **SunJSSE PKIX `TrustManagerFactory.init(KeyStore)` disables revocation checking by default** per the JSSE Guide; enabling it requires additional configuration. Using `TrustManagerFactory.init(ManagerFactoryParameters)` with CertPath parameters has different defaults/behaviors.

Do not rely on "TLS handshake succeeded" to conclude **OCSP/CRL was definitely checked**. In particular, the demo code in Section 8 deliberately calls `setRevocationEnabled(false)` for offline testing, which is **not a production security approach**.

### Why Not Enable `SOFT_FAIL` Carelessly?

`PKIXRevocationChecker.Option.SOFT_FAIL` can ignore certain failures to determine revocation status caused by network/CRL/OCSP infrastructure issues, per the API definition. This helps availability yet **alters security policy**; it must be evaluated against the threat model and compliance requirements, not enabled merely to "keep TLS running."

For systems requiring strict revocation verification, clearly define **fail-closed vs. fail-open**, keep trust anchors current, ensure OCSP/CRL endpoints are reachable, and monitor errors. **Do not hardcode revocation disabled as in the offline example.**

## 14. Algorithm Constraints and Key Strength in Modern Java

A certificate that was valid in older tutorials may be rejected by modern Java due to weak algorithms. The JVM has **security properties** such as:

- `jdk.certpath.disabledAlgorithms`: restricts algorithms/certificates during certificate path building/validation.
- `jdk.tls.disabledAlgorithms`: restricts TLS/DTLS protocols, cipher suites, and handshake-related algorithms.
- `jdk.tls.legacyAlgorithms`: describes legacy algorithms with separate negotiation rules.

**The exact lists can change with JDK updates**, so do not copy a static blacklist table from a Java 10 article and treat it as current state. In current JDKs, many weak algorithms/protocols are disabled by default. Never weaken protection just so overly old certificates work; prefer **reissuing certificates and using modern TLS configurations**.

RSA 2048/3072 with SHA-256 is used in the **local test suite** to avoid legacy algorithms. That does not imply they are the **optimal parameter set for every environment**. Production policy must follow organizational security guidelines, applicable standards, and vendor/JDK guidance.

## 15. Creating a Dedicated Truststore for a Private CA in Deployment

If an organization operates a **private CA** and Java clients must connect to internal services, the safe process is:

1. Identify the **exact approved Root CA or trust anchor**; verify its fingerprint/public key through a trusted channel **outside** the failing TLS connection.
2. Import the **public certificate** into a dedicated truststore; **never import the CA private key**.
3. Control write permissions and distribute the truststore via configuration/secrets/immutable images.
4. Configure the **right client/`SSLContext`** to use the truststore; avoid changing the global truststore of every application in the JVM if only one service needs the internal CA.
5. Verify the leaf's SAN, intermediate chain, EKU, and expiry/rotation dates.
6. Apply dedicated revocation/security-algorithm policies and test untrusted CA cases as well.
7. Update trust anchors during CA rollover and revoke trust on schedule; never assume every old certificate remains accepted forever.

Example **importing only the test's public root CA**:

~~~bash
keytool -importcert -alias demo-root -file root.pem -keystore client-truststore.p12 -storetype PKCS12 -storepass changeit -noprompt
~~~

With a JSSE command relying on the default truststore:

~~~bash
java -Djavax.net.ssl.trustStore=client-truststore.p12 -Djavax.net.ssl.trustStoreType=PKCS12 -Djavax.net.ssl.trustStorePassword=changeit -jar your-app.jar
~~~

**This is a test configuration example with a public password, not a production recommendation.** In practice, passphrases must be managed secretly; command-line arguments can be observed. Furthermore, **a custom truststore generally does not automatically include all public CA roots** from `cacerts`. If the product calls both an internal CA and public HTTPS, configure truststores/contexts accordingly to avoid accidentally dropping public roots or broadening trust excessively.

**Never use `trust-all` in staging/production** thinking you will "turn strict trust back on when there's time": a connection that skips peer verification can easily be spoofed by a middlebox/attacker.

## 16. Certificate Expiration, Trust Anchors, and Rotation Operations

Server/intermediate certificates have **`notBefore` and `notAfter`**; once expired, the chain can be rejected. Root/trust anchors are also governed by trust policy **trust decisions**. Under PKIX, the root trust anchor is supplied outside `CertPath`, so do not assume every property of a trust anchor is checked **identically** to a regular leaf/intermediate.

**Proper operations:**

- Monitor expiry of **leaf** and **intermediate** certificates; rotate certificates before expiration.
- Manage root CA rollover and trust anchor lists with an approval workflow.
- When changing a server cert, verify SAN/EKU/chain remain right; test on deployed JDKs and client truststores.
- Track algorithm deprecations and root store updates. A root present in JDK A may be absent in JDK B/newer updates.
- In multi-region or clustered setups, identify **which clients** trust the old/new root; do not rely on a single local success.
- Never log private keys/certificate passwords, and never reuse a CA private key across unrelated applications.
- For mTLS, both client and server must verify certificates and distinguish `clientAuth`/`serverAuth` per use case.

### Why Is a Certificate That "Verified Signature" Still Rejected?

There are at least four independent categories of reasons: **missing trust anchor**, **PKIX policy violation** (expiry/constraints/algorithm), **wrong hostname**, or **revocation/security configuration**. Never look solely at `openssl verify` or `cert.verify(...)` and conclude Java TLS must succeed.

## 17. SSL Error Investigation Workflow in Java

~~~text
TLS Handshake Fails
        |
        v
Read actual cause, truststore, hostname, and JDK build
        |
        +--> Cannot build path to a trusted Root CA?
        |         |
        |         +--> Missing Root/CA or wrong truststore
        |         +--> Intermediate not provided
        |         +--> Path policy/constraints/algorithm error
        |
        +--> Valid path yet endpoint identification failed?
        |         |
        |         +--> Client's DNS/IP is not in SAN
        |         +--> Client connected using name different from cert hostname
        |
        +--> Certificate expiry/revocation?
        |         |
        |         +--> Renew cert, verify CRL/OCSP policy
        |
        +--> TLS protocol/cipher/key exchange?
                  |
                  +--> Check TLS config, security properties,
                       and stacktrace / debug logs on the exact JDK
~~~

Concrete steps:

1. **Identify the actual Java process** and JDK build, provider, and container image; do not substitute developer machine settings for the container.
2. **Record the hostname/IP** used by the client and compare with the leaf's SAN.
3. **Inspect the certificate chain sent by the server**: leaf, intermediates, and signs of misordering/omission.
4. **Identify the truststore actually loaded**, especially if `javax.net.ssl.trustStore` is set.
5. **Check the approved root CA**; never take a server-proposed root as a trust anchor automatically.
6. **Classify the exception**: path building, expired, revoked, algorithm constraints, hostname mismatch, or handshake protocol.
7. **Selectively enable JSSE/CertPath logs** in a test environment, mindful of sensitive data.
8. **Fix the exact root cause**: deploy intermediate, update trusted root, renew leaf, fix SAN, update JDK, or adjust TLS settings.
9. **Run negative tests**: wrong-root, expired, wrong host; do not test only the happy path.
10. **Preserve hostname verification and PKIX validation**; never accept "works with trust-all" as a solution.

## 18. Common Mistakes and How to Avoid Them

| Mistake | Why dangerous/wrong? | Right practice |
| --- | --- | --- |
| "If the server sends a certificate, we must trust it" | An attacker can also send a certificate | Trust **configured trust anchors**, not peer claims |
| "Self-signed means trusted" | Self-signed is only a signature property | Trust is decided by policy/truststore |
| "The server must always send the root" | Trust anchors are usually configured **on the client** | Send leaf and intermediates; client maintains trusted roots |
| "`CertPath` always contains the root" | In PKIX, trust anchors sit outside the path | Path is leaf → intermediates, root in `PKIXParameters` |
| "Verifying a signature once is enough" | Skips CA/expiry/EKU/name constraints/revocation | Use standard PKIX validator/trust manager |
| "`checkServerTrusted` passed means hostname is right" | The 2-arg overload does not know the endpoint name | Verify SAN per HTTPS/endpoint identification |
| "`SAN DNS localhost` also matches IP `127.0.0.1`" | DNS SAN is not an IP SAN | Issue SAN matching the actual name clients use |
| "`X509TrustManager` must return a boolean" | The contract is to **throw `CertificateException`** | Keep throwing when untrusted |
| "Writing an empty `checkServerTrusted` fixes SSL" | Disables peer authentication, MITM risk | Fix CA/chain/SAN properly |
| "`getAcceptedIssuers()==1` means only one server is trusted" | Returns CA issuer certificates | Understand trust anchors and path rules |
| "Auto-add roots by trusting certs sent by the server" | Attacker self-issues root and gets accepted | Pin/verify root out-of-band, manage trust |
| "Every JDK has the exact same `cacerts`" | Root store depends on build/update/provider | Inspect artifacts/truststore of the exact JVM |
| "Works without intermediates automatically" | Path building uses only sources available to the implementation | Fix server chain or configure valid `CertStore` |
| "Disabling revocation in a demo is a good production default" | Ignores revoked certificate risk | Design CRL/OCSP and fail policy |
| "`PKIXParameters` default and `TMF.init(KeyStore)` are identical" | SunJSSE JSSE has different revocation defaults | Read the exact API/initialization path |
| "Setting `jdk.certpath.disabledAlgorithms` back to legacy is the right fix" | Lowers security baseline | Renew certificates/algorithms to sufficient strength |
| "Use the same root cert as the server private key too" | Mixes trust anchors with key material, exposing CA | Separate CA vs. server keystores |
| "Custom truststore automatically merges with `cacerts`" | Scoped factories use only the provided set | Design trust contexts/anchor sets intentionally |
| "Once root is trusted, TLS 1.0 works" | Protocol/cipher policy is a separate concern | Use current TLS; inspect negotiation |
| "`PKIX path building failed` always means root is missing" | Intermediates/expiry/policy can also fail | Investigate full cause and chain |

## 19. QA Checklist for Root Certificates and TrustManager

- [ ] Correctly identified leaf, intermediate(s), root/trust anchor, and each certificate's role.
- [ ] Root CA added to truststore **only after verifying its trusted source outside the failing TLS channel**.
- [ ] Truststore contains **public certificates**, never CA private keys.
- [ ] Leaf has a DNS/IP SAN matching the exact name used by clients.
- [ ] Intermediate has `CA=true`, `keyCertSign`, and appropriate path length constraints.
- [ ] Leaf has appropriate server keyUsage/EKU; certificate is unexpired.
- [ ] Signatures in the chain verify against issuers' public keys.
- [ ] PKIX path builds to the **right anchor**; root is not mistakenly placed inside `CertPath`.
- [ ] `TrustManagerFactory` is initialized from the application-selected truststore/PKIX policy.
- [ ] `X509TrustManager.checkServerTrusted` rejects untrusted chains.
- [ ] `HTTPS` endpoint identification is not disabled; hostname mismatch must be rejected.
- [ ] Negative cases tested: missing intermediate, wrong root, expired leaf, and wrong hostname.
- [ ] Revocation defaults understood per **PKIX API type and JSSE initialization**; production CRL/OCSP policy defined when needed.
- [ ] Security properties blocking weak algorithms remain intact per current standards.
- [ ] No custom trust-all manager or unconditional `true` `HostnameVerifier`.
- [ ] If using a custom truststore, verified it did not unintentionally drop needed public roots.
- [ ] Running JDK/vendor/runtime image has expected `cacerts`/`jssecacerts`.
- [ ] No exposed truststore passwords, private keys, or sensitive debug logs.
- [ ] CA/private test keys are never committed or copied to production.
- [ ] Processes exist for rotation, CA rollover, and tracking expiry ahead of time.
- [ ] Java tests executed under the appropriate compile baseline (`--release 10` in this lesson).
- [ ] Never equate "PKIX valid" with "HTTP endpoint authenticated" unless the host was checked.

## 20. Self-Check Questions

1. Is a self-signed root certificate automatically trusted by every Java client?
2. Why does a server usually not need to send its root CA during the TLS handshake?
3. In PKIX, is the trust anchor included in `CertPath.getCertificates()`?
4. How do `TrustManager` and `KeyManager` differ?
5. Does `checkServerTrusted` return `false` when untrusted or throw an exception?
6. Why is `certificate.verify(issuerPublicKey)` insufficient for TLS authentication?
7. Given a valid root yet a missing intermediate, does `CertPathValidator` necessarily fetch it from the Internet automatically?
8. How does `CertPathBuilder` differ from `CertPathValidator`?
9. Can a leaf SAN containing only `DNS:localhost` verify peer `127.0.0.1` under HTTPS endpoint identification?
10. What information does `X509ExtendedTrustManager` add compared to the older interface?
11. Why can a `TrustManagerFactory` initialized with a custom truststore lose public trust anchors?
12. Does a newly constructed `PKIXParameters` have revocation enabled by default?
13. Does SunJSSE PKIX `TrustManagerFactory.init(KeyStore)` enable revocation checking by default?
14. Why is disabling revocation in an offline demo not a production policy?
15. Does `PKIX path building failed` always mean a root is missing?
16. In this lesson, how many certificates are in the validated `CertPath`? Where does the root sit?
17. When the root is trusted yet the hostname is wrong, should it be accepted or rejected?
18. Should TLS errors be fixed with an empty trust manager?
19. Is `cacerts` an immutable list of CAs across all JDKs?
20. What did JEP 319 contribute regarding Java 10?
21. When issuing a private CA in an organization, should the CA private key be placed in client truststores?
22. Can `getAcceptedIssuers` be treated as the list of all permitted endpoint hosts?

**Answers:**

1. No. Trust is configured; it does not come from self-signing.
2. The client needs the root from a trusted source; a server sending a root itself does not create trust.
3. No. The root trust anchor is passed separately via `TrustAnchor`/`PKIXParameters`.
4. `TrustManager` verifies the peer; `KeyManager` selects **one's own keys/certificates**.
5. Throws `CertificateException`.
6. Checks only the signature; does not verify trust anchor, validity, CA constraints, EKU, revocation, or hostname.
7. No. Intermediate discovery depends on actual `CertStore`/AIA/policies.
8. Builder finds/assembles a path; Validator validates an existing path.
9. No; there is no IP SAN for `127.0.0.1`.
10. Overloads bound to TLS `Socket`/`SSLEngine`, supporting context-aware constraints/endpoint verification.
11. A factory/scoped truststore uses only the supplied source unless anchors are explicitly combined.
12. Yes, `true`.
13. According to the Oracle SunJSSE Guide, **no** in the default `KeyStore` initialization path.
14. Revocation has specific security requirements, needing CRL/OCSP and clear policies.
15. No. It can be a missing intermediate, wrong truststore, or constraints/algorithms.
16. **2** (server and intermediate); the root sits in `TrustAnchor`.
17. Rejected. Chain trust does not replace hostname verification.
18. No; it disables authentication and opens the door to MITM.
19. No. Root sets vary across distributions/updates/policies.
20. Open-sourced root certificates for OpenJDK's `cacerts` in JDK 10.
21. No. Distribute only the **public root certificate**; protect the CA private key.
22. No. It relates to trusted issuer certificates, not a list of endpoint hosts.

## 21. Still-Applicable Official Documentation

- **Oracle Java SE 25 — Java Secure Socket Extension (JSSE) Reference Guide:** https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html
- **Oracle Java SE 25 — Java PKI Programmer's Guide:** https://docs.oracle.com/en/java/javase/25/security/java-pki-programmers-guide.html
- **Oracle Java SE 25 — `X509TrustManager`:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/X509TrustManager.html
- **Oracle Java SE 25 — `X509ExtendedTrustManager`:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/X509ExtendedTrustManager.html
- **Oracle Java SE 25 — `TrustManagerFactory`:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html
- **Oracle Java SE 25 — `SSLParameters` and endpoint identification:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLParameters.html
- **Oracle Java SE 25 — `CertPathValidator`, `CertPathBuilder`:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/cert/CertPathValidator.html
- **Oracle Java SE 26 — `PKIXParameters` and revocation defaults:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/PKIXParameters.html
- **Oracle Java SE 25 — `TrustAnchor`:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/cert/TrustAnchor.html
- **OpenJDK — JEP 319, Root Certificates (Java 10):** https://openjdk.org/jeps/319
- **Oracle JDK 25 — `keytool` certificate/keystore management tool:** https://docs.oracle.com/en/java/javase/25/docs/specs/man/keytool.html
- **IETF RFC 5280 — X.509 Public Key Infrastructure Certificate and CRL Profile:** https://www.rfc-editor.org/rfc/rfc5280
- **IETF RFC 6125 — Service Identity in TLS (historical); now superseded by RFC 9525:** https://www.rfc-editor.org/rfc/rfc9525

**Conclusion:** `TrustManager` in JSSE validates **X.509 certificate chains** against the client's trust policy; **the root of trust comes from a client-approved truststore/`TrustAnchor`**, not from a self-signed certificate sent by the server. PKIX checks the leaf→intermediate→anchor path, yet **hostname verification** must be enforced separately for the HTTPS/endpoint. A secure Java application uses a **properly configured PKIX `TrustManagerFactory`/`X509ExtendedTrustManager` or JSSE defaults**, enforces revocation/algorithm constraints per policy, and **never replaces PKIX errors with a trust-all manager**. All RSA/SHA-256 examples in this lesson run locally and include negative tests proving a chain with valid signatures can still be rejected for a missing anchor, expiration, or hostname mismatch.
