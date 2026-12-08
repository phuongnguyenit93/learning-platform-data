# Setting Up HTTPS and Verifying the Certificate Chain

HTTPS protects data exchanged between clients and Apache Tomcat using TLS. To be trusted, Tomcat must present a server certificate matching the domain name the client visits, safeguard its private key, and supply enough intermediate certificates for the client to build a trust chain back to a CA the client trusts.

This lab walks through creating a PKCS#12 keystore, generating a CSR, obtaining a CA-signed certificate, importing certificates and intermediate CAs, configuring an HTTPS Connector with `SSLHostConfig`, and verifying the setup using `keytool`, `openssl`, and `curl`. It also contrasts TLS termination at Tomcat vs. at a reverse proxy, explains truststores for mTLS, and outlines troubleshooting and production certificate renewal.

The objective is to move a Tomcat endpoint from HTTP to verified HTTPS, explain why clients accept or reject certificates, and pinpoint missing or invalid certificate chains.

## 1. What Does TLS Verify?

When a client opens an HTTPS connection, both sides perform a TLS handshake before exchanging HTTP traffic. During the handshake, the server presents its server certificate and parameters needed to establish session keys. The client validates the certificate before accepting the server.

Clients typically verify:

- The certificate is currently valid based on `Not Before` and `Not After`.
- The hostname the client connects to matches an entry in the certificate's Subject Alternative Name (SAN) extension.
- The certificate is signed directly or indirectly by a CA the client trusts.
- Signatures and the certificate chain are valid, with no missing or misordered intermediate certificates.
- The certificate permits TLS server authentication, typically indicated by Extended Key Usage `serverAuth`.
- Algorithms, key sizes, and TLS protocol versions comply with the client's security policy.

The Subject's Common Name (CN) used to identify hostnames, but modern clients rely on SAN. Therefore, setting only `CN=app.example.com` does not guarantee hostname validity; SAN must include `DNS:app.example.com`. If users connect via multiple names, every hostname must appear in SAN or be covered by an appropriate wildcard.

TLS delivers encryption, data integrity, and endpoint authentication. HTTPS does not automatically make application code secure, nor does it replace user authentication, authorization, or input validation.

## 2. Understanding the Certificate Chain

A typical PKI uses a hierarchical trust model:

```mermaid
flowchart TD
    R[Root CA - trust anchor] --> I[Intermediate / Issuing CA]
    I --> L[Server certificate - app.example.com]
    C[Browser / Java client truststore] -. trusts .-> R
    L --> H[HTTPS endpoint on Tomcat]
```

The server certificate (leaf certificate) is signed by an intermediate CA. The intermediate CA is signed by a root CA. Clients that already trust the root CA validate signatures along the chain from leaf through intermediates up to the root.

During the handshake, the server sends its leaf certificate and the necessary intermediate certificates. The client already holds the root CA as a trust anchor in its truststore or OS trust store. The server generally does not need to send the root CA because the client must already trust it locally; sending an untrusted root never makes an unknown CA trusted.

Chain order is typically:

1. Server leaf certificate for `app.example.com`.
2. Intermediate CA that directly signed the server certificate.
3. Any higher-level intermediate CAs if present.

Some CAs deliver a `fullchain.pem` combining the leaf and intermediates in this order. Check your CA's instructions and verify what your endpoint actually serves. Never confuse the leaf certificate with the chain bundle, nor confuse a client truststore with the server keystore holding the private key.

## 3. How Keystore and Truststore Differ

| Component | Primary Contents | Where Used |
|---|---|---|
| Server keystore | Tomcat's private key and matching certificate chain | Tomcat proves server identity during the TLS handshake |
| Truststore | Trusted CAs or certificates | JVM verifies peer certificates; in mTLS, Tomcat uses it to verify client certificates |
| Client keystore | Client's private key and certificate | Client proves identity when server requires mutual TLS |

For standard server HTTPS, Tomcat needs a server keystore. Clients need to trust the CA that issued the server certificate. With major public CAs, browsers and many JVMs already bundle the root CA. With an internal CA, you must distribute the internal root CA to clients via trust management procedures.

Tomcat's truststore is not a substitute for the server keystore. When enabling mutual TLS (mTLS), Tomcat also needs a truststore holding CAs permitted to issue client certificates. In that setup, verification runs independently in both directions: the client checks the server using the client's truststore; the server checks the client using the truststore configured on `SSLHostConfig`.

## 4. Preparing Domain Names, CA, and Certificate Directory

Assume the endpoint to secure is `app.example.com`, and Tomcat runs on Linux serving HTTPS on port `8443`. Substitute your real hostname, paths, CA, and port.

Before generating a CSR, confirm:

- All DNS names clients actually use, including aliases and internal names if applicable.
- Which CA will issue the certificate: a public CA or your organization's internal CA.
- Required SAN entries, validity period, and policy-compliant key algorithm and size.
- Whether TLS terminates at Tomcat or at a reverse proxy/load balancer.
- How the root CA is distributed to browsers, JVMs, containers, and integrating services.

Create a dedicated directory to store TLS assets. Example:

```bash
sudo install -d -o root -g tomcat -m 0750 /etc/tomcat/tls
```

The Tomcat service account needs read permission on the keystore, not write permission. Private keys and keystores must be protected via filesystem permissions, controlled backups, and secret management processes. Never commit keystores, private keys, or passwords into Git, container images, or logs.

In labs you may use a test CA. In production, use a CA trusted by clients per organizational policy; never deploy self-signed certificates in production merely to click past browser warnings.

## 5. Creating a PKCS#12 Keystore and CSR with keytool

`keytool` ships with the JDK. Check its version and options:

```bash
keytool -help
```

Create a key pair and PKCS#12 keystore. The command below generates an RSA 3072-bit key under alias `tomcat` with example SAN entries:

```bash
keytool -genkeypair \
  -alias tomcat \
  -keyalg RSA \
  -keysize 3072 \
  -sigalg SHA256withRSA \
  -validity 90 \
  -dname "CN=app.example.com, OU=Platform, O=Example, C=VN" \
  -ext "SAN=dns:app.example.com,dns:app.internal.example.com" \
  -storetype PKCS12 \
  -keystore /etc/tomcat/tls/tomcat.p12
```

`keytool` prompts for a keystore password. Use a strong password managed under your organization's secret policy. Never pass passwords directly on the command line or commit them to scripts. `-validity` here applies only to the temporary self-signed certificate created alongside the key pair; the CA decides the validity of the issued certificate.

Generate a Certificate Signing Request (CSR) from that alias:

```bash
keytool -certreq \
  -alias tomcat \
  -file /etc/tomcat/tls/tomcat.csr \
  -keystore /etc/tomcat/tls/tomcat.p12 \
  -storetype PKCS12 \
  -ext "SAN=dns:app.example.com,dns:app.internal.example.com"
```

Submit the CSR to your CA through approved channels. The private key stays inside the keystore; send only the CSR and required metadata. Never send `tomcat.p12` or the private key to a CA.

The CA may require SANs to be specified in the issuance template or verify DNS ownership. After receiving the issued certificate, confirm it contains all expected SANs, matches the CSR's public key, has the right validity dates, and includes `serverAuth`. Some CAs strip SANs from CSRs unless permitted by the issuance profile; never assume SANs were issued solely because they appeared in the CSR.

## 6. Importing CA and Server Certificates into the Keystore

CAs normally supply one or more files:

| Example File | Meaning |
|---|---|
| `server.crt` | Leaf certificate for the hostname |
| `intermediate-ca.pem` | Intermediate CA certificate that signed the leaf |
| `root-ca.pem` | Root CA certificate (trust anchor) |
| `fullchain.pem` | Typically leaf followed by intermediates in order; confirm with CA |

First, inspect the CA and server certificates:

```bash
keytool -printcert -file /etc/tomcat/tls/root-ca.pem
keytool -printcert -file /etc/tomcat/tls/intermediate-ca.pem
keytool -printcert -file /etc/tomcat/tls/server.crt
```

Verify Subject, Issuer, serial number, validity dates, and fingerprints against details supplied by the CA over an independent trusted channel. Then import the root and intermediate CAs into the keystore under separate aliases so `keytool` can build the chain when importing the certificate reply:

```bash
keytool -importcert \
  -alias org-root-ca \
  -file /etc/tomcat/tls/root-ca.pem \
  -keystore /etc/tomcat/tls/tomcat.p12 \
  -storetype PKCS12

keytool -importcert \
  -alias org-intermediate-ca \
  -file /etc/tomcat/tls/intermediate-ca.pem \
  -keystore /etc/tomcat/tls/tomcat.p12 \
  -storetype PKCS12
```

Verify the CA fingerprint before accepting any trust entry. Importing a certificate into a keystore establishes trust; skipping independent fingerprint verification risks trusting a rogue CA.

Next, import the certificate reply into the exact `tomcat` alias holding the private key:

```bash
keytool -importcert \
  -alias tomcat \
  -file /etc/tomcat/tls/server.crt \
  -keystore /etc/tomcat/tls/tomcat.p12 \
  -storetype PKCS12
```

If the CA uses multiple intermediate certificates, import all relevant intermediates before importing the leaf certificate reply. Some CAs return a PKCS#7 bundle; follow your CA's format instructions. If `keytool` reports it cannot establish a chain, check for missing intermediates, wrong CA certificates, wrong alias, or a leaf certificate that does not match the keystore's private key. Never delete the private key alias and import the leaf as a new trusted entry; doing so leaves Tomcat without a private key for server identity.

Inspect the alias after importing:

```bash
keytool -list -v \
  -alias tomcat \
  -keystore /etc/tomcat/tls/tomcat.p12 \
  -storetype PKCS12
```

Output must show `Entry type: PrivateKeyEntry`, the full expected certificate chain length, and the leaf certificate with accurate SANs. If the entry shows `trustedCertEntry`, the keystore lacks the private key needed for Tomcat to prove server identity.

## 7. Configuring the HTTPS Connector in Tomcat

In modern Tomcat releases, TLS configuration lives in `SSLHostConfig` and `Certificate` elements inside the HTTPS Connector. The example below uses PKCS#12:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="150"
    SSLEnabled="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="/etc/tomcat/tls/tomcat.p12"
            certificateKeystorePassword="REPLACE_WITH_SECRET"
            certificateKeystoreType="PKCS12"
            certificateKeyAlias="tomcat" />
    </SSLHostConfig>
</Connector>
```

Place this Connector inside `<Service>` in `conf/server.xml` of the target `CATALINA_BASE`. Using an absolute keystore path avoids working-directory ambiguity. Replace the sample password with a securely managed secret. If using property placeholders, configure a Tomcat-supported property source and verify resolved values at runtime; never assume environment variables automatically substitute inside `server.xml`.

Restrict keystore read permissions to the Tomcat service user. Configuration files referencing keystore credentials must also be protected. Do not grant the application user write access to the keystore without an explicit operational requirement.

Key attributes:

- `port`: HTTPS port the Connector listens on.
- `SSLEnabled`: enables TLS on the Connector.
- `protocols`: allowed TLS versions matching JDK and security policy.
- `certificateKeystoreFile`: path to the keystore holding the private key and server certificate.
- `certificateKeystoreType`: keystore format, such as `PKCS12`.
- `certificateKeyAlias`: private key alias to use when multiple entries exist.

Do not copy this snippet blindly into every Tomcat version without consulting version-specific documentation. SSL attribute names and configuration syntax vary across major Tomcat releases. `SSLHostConfig`/`Certificate` is the standard format in modern Tomcat; older releases require upgrading or consulting their legacy Connector docs.

### 7.1. HTTP Port and HTTPS Redirection

You can keep an HTTP Connector on port `8080` alongside the HTTPS Connector on `8443`. Setting `redirectPort="8443"` on the HTTP Connector only supplies the destination port when a security constraint specifies `CONFIDENTIAL` transport guarantee; it does not automatically redirect every HTTP request to HTTPS.

To redirect all HTTP traffic, configure redirects at a reverse proxy/load balancer or define an explicit redirect policy at the container/application layer. Test redirects, HTTP methods, paths, query strings, and cookies afterward. Avoid redirect loops when a proxy terminates TLS externally while Tomcat receives backend HTTP.

## 8. Choosing a TLS Model with a Reverse Proxy

Before testing, confirm where TLS terminates. Two common architectures exist:

| Model | Path | Where Public Certificate Lives |
|---|---|---|
| TLS termination at Tomcat | Client HTTPS → Tomcat HTTPS Connector | Tomcat keystore |
| TLS termination at proxy | Client HTTPS → Proxy; proxy forwards HTTP or HTTPS to Tomcat | Proxy holds public certificate; if upstream uses HTTPS, Tomcat also holds a backend certificate |

With TLS termination at Tomcat, the certificate must match the hostname the client connects to. Even with a TCP passthrough proxy, Tomcat handles the TLS handshake directly and needs the public certificate.

With TLS termination at a reverse proxy, browsers validate the proxy's certificate. Tomcat can receive internal HTTP. In that setup, Tomcat needs to know the original request used HTTPS so it generates `https://` redirects, absolute URLs, and `Secure` cookies properly. Use `RemoteIpValve` with `protocolHeader="X-Forwarded-Proto"` and explicit trusted proxy IPs. Trust forwarded headers solely from controlled proxies; Internet clients must never be able to inject headers forging scheme or source IP.

If the proxy connects to Tomcat over HTTPS, the proxy must validate Tomcat's backend certificate against upstream hostname/SAN and the proxy's truststore. Never disable upstream certificate validation as a quick fix; install the right CA and match SANs properly.

## 9. Checking Keystore and Certificates Before Startup

Inspect keystore contents:

```bash
keytool -list -v \
  -keystore /etc/tomcat/tls/tomcat.p12 \
  -storetype PKCS12
```

Verify alias `tomcat` is a `PrivateKeyEntry`, along with chain length, Subject, Issuer, SAN, dates, and algorithms. Inspect the leaf certificate with OpenSSL:

```bash
openssl x509 \
  -in /etc/tomcat/tls/server.crt \
  -noout -subject -issuer -dates -ext subjectAltName -ext extendedKeyUsage
```

If the CA provides a bundle, inspect every certificate inside it to confirm proper order and linked Issuer/Subject fields. CA fingerprints must match values verified over an independent channel.

Validate `server.xml` by starting Tomcat in staging or a test environment and checking startup logs. No offline `keytool` check replaces an actual TLS handshake test against the live Connector.

## 10. Starting Tomcat and Verifying HTTPS

Start Tomcat via your process manager or startup script. Watch the `catalina` log of the target `CATALINA_BASE` to verify the Connector initialized cleanly with no errors reading the keystore, password, alias, or binding the port.

### 10.1. Testing with curl

With a public CA already trusted by the OS:

```bash
curl -v https://app.example.com:8443/health
```

With an internal CA not yet in the test host's default trust store, specify the verified root CA:

```bash
curl -v \
  --cacert /etc/tomcat/tls/root-ca.pem \
  https://app.example.com:8443/health
```

Never treat `curl -k` or `--insecure` as proof of success. That flag skips certificate verification and is useful only in isolated diagnostics to probe a handshake; it does not confirm valid HTTPS configuration.

### 10.2. Verifying the Chain with OpenSSL

```bash
openssl s_client \
  -connect app.example.com:8443 \
  -servername app.example.com \
  -showcerts \
  -verify_return_error \
  -verify_hostname app.example.com \
  -CAfile /etc/tomcat/tls/root-ca.pem
```

Option breakdown:

- `-connect`: target address and TCP port.
- `-servername`: sends SNI so the server picks the right virtual host/certificate.
- `-showcerts`: prints all certificates sent by the server during the handshake.
- `-verify_return_error`: exits with an error if chain verification fails.
- `-verify_hostname`: verifies SAN matches the expected hostname.
- `-CAfile`: specifies the trusted CA for the test, especially helpful for internal CAs.

A healthy result validates the hostname, builds the chain, and reports `Verify return code: 0 (ok)`. Inspect the certificates printed by `-showcerts` to confirm both leaf and required intermediate certificates are sent. For public CAs, you can omit `-CAfile` to test against OpenSSL's default system trust store.

### 10.3. Testing from Browsers and Java Clients

Open the URL using the exact hostname listed in SAN. Inspect certificate details in the browser: Subject/SAN, Issuer, validity dates, and Certification Path. Test both primary hostnames and any aliases the application supports.

Java clients use their own truststore and may not share browser or OS trust stores. With an internal CA, import the verified root CA into a client truststore or configure a dedicated JVM truststore:

```bash
keytool -importcert \
  -alias org-root-ca \
  -file root-ca.pem \
  -keystore client-truststore.p12 \
  -storetype PKCS12
```

Example running a Java client with a custom truststore:

```bash
java \
  -Djavax.net.ssl.trustStore=/etc/myapp/tls/client-truststore.p12 \
  -Djavax.net.ssl.trustStoreType=PKCS12 \
  -jar client.jar
```

Pass the truststore password via runtime secret mechanisms and configure the application appropriately. Those system properties affect all TLS connections across the JVM; if an application calls multiple endpoints with distinct trust rules, consider configuring separate `SSLContext` instances rather than replacing the JVM-wide truststore.

## 11. Configuring Mutual TLS When Client Authentication Is Required

Standard server HTTPS only requires the client to verify the server. With mTLS, the server also requires the client to present a certificate. This applies to systems needing client-certificate authentication, such as service-to-service calls or internal APIs.

Tomcat needs a truststore holding CAs permitted to issue client certificates. Illustrative configuration:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">
    <SSLHostConfig
        protocols="TLSv1.2,TLSv1.3"
        certificateVerification="required"
        truststoreFile="/etc/tomcat/tls/client-ca-truststore.p12"
        truststorePassword="REPLACE_WITH_SECRET"
        truststoreType="PKCS12">
        <Certificate
            certificateKeystoreFile="/etc/tomcat/tls/tomcat.p12"
            certificateKeystorePassword="REPLACE_WITH_SECRET"
            certificateKeystoreType="PKCS12"
            certificateKeyAlias="tomcat" />
    </SSLHostConfig>
</Connector>
```

`certificateVerification="required"` mandates a valid client certificate verified against the configured truststore. Enable it only after provisioning client certificates, distributing the trusted client CA, and defining how certificate identities map to application principals/roles. TLS-level mTLS does not automatically replace application-layer authorization.

If mTLS is not required, do not set `certificateVerification="required"`; doing so prevents standard browsers and clients from connecting. Protect the client CA truststore and periodically revoke or remove retired CAs and certificates.

## 12. Hardening the TLS Configuration

Enable only TLS versions supported by your JDK, Tomcat release, and clients per current security policy. In modern deployments, prefer TLS 1.2 and TLS 1.3; disable deprecated SSL and older TLS protocols. Do not copy long cipher suite lists from outdated blog posts. Base cipher policies on your actual JDK, client compatibility requirements, and organizational security standards.

Action items:

- Use certificates with accurate SANs, compliant key sizes, and approved signature algorithms.
- Protect private keys and keystores with filesystem permissions, secret management, and controlled backups.
- Expose HTTPS Connectors only to necessary networks; lock down administrative and shutdown ports.
- Monitor expiration dates and configure alerts well ahead of renewal.
- Enable HSTS at the edge or appropriate tier only after confirming all hostnames/subdomains support HTTPS. Never enable `includeSubDomains` or preload without evaluating impact.
- Never log private keys, keystore passwords, tokens, or sensitive connection data.
- Test TLS from every real client type in your ecosystem: browsers, Java runtimes, mobile apps, and integration services.

If TLS terminates at a reverse proxy, public TLS policy is configured on the proxy. Still encrypt and verify the upstream link whenever traffic traverses untrusted networks or end-to-end encryption is required.

## 13. Troubleshooting HTTPS and Certificate Chain Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| Browser reports certificate hostname mismatch | Hostname missing from SAN, mismatched wildcard, or client used an unlisted alias | Inspect URL and SAN with `openssl x509`; have the CA reissue with accurate SANs |
| `PKIX path building failed` in Java client | Client lacks root CA trust, server omits intermediate, or wrong truststore configured | Check server-sent chain, root CA in truststore, `javax.net.ssl.trustStore`, and CA fingerprints |
| `unable to find valid certification path` | Trust chain cannot be constructed | Add missing intermediate on server, add right root CA to client truststore, verify Issuer/Subject chain |
| Tomcat fails to start HTTPS Connector | Wrong path, missing read permission, bad password, wrong store type, or bad alias | Check startup logs, `keytool -list -v`, file permissions, and `server.xml` |
| `Alias name does not identify a key entry` | Alias holds a trusted cert instead of a `PrivateKeyEntry` | Import the certificate reply into the exact alias that generated the key pair; confirm `Entry type: PrivateKeyEntry` |
| `Keystore was tampered with, or password was incorrect` | Wrong password, corrupted keystore, or mismatched store type | Verify password from secret store, PKCS12/JKS format, and file integrity |
| `No subject alternative DNS name matching` | SAN lacks the hostname requested by client | Reissue certificate with exact SAN; do not rely on CN to fix this |
| `handshake_failure` or `protocol_version` | No overlapping TLS protocol/cipher, missing mandatory client cert, or mTLS mismatch | Check TLS versions, ciphers, client auth settings, and handshake logs on both sides |
| Client receives wrong virtual host certificate | Missing SNI or default `SSLHostConfig` serves a different certificate | Check SNI, `-servername`, `SSLHostConfig` `hostName`, and virtual host config |
| Expired certificate | Missed renewal alert or node still serving stale file | Check expiry dates, roll out new chain to all nodes, and restart/reload per procedure |

### 13.1. Step-by-Step Isolation Procedure

1. Record the exact URL, hostname, port, client, timestamp, and full error message. Never write just "HTTPS failed."
2. Confirm whether TLS terminates at Tomcat or a reverse proxy; verify which endpoint is actually being tested.
3. Inspect the certificates presented by the server with `openssl s_client -showcerts` and SNI set to the right hostname.
4. Inspect SANs, validity dates, Issuer, chain order, and fingerprints on each certificate.
5. Check the client truststore or OS CA bundle; for Java clients, verify which truststore the running JVM actually loaded.
6. Correlate Tomcat logs and proxy logs by timestamp to separate bind errors, keystore load errors, and handshake failures.
7. Change one item at a time, retest using a validating client, and verify every supported hostname and network path.

When debugging Java TLS, you can temporarily enable `-Djavax.net.debug=ssl,handshake,trustmanager` in a test environment. Output can be very verbose and expose connection details; enable it briefly, protect log files, and disable it once diagnostic data is collected.

## 14. Renewing and Rotating Certificates

Never wait until expiration day. Monitor `Not After` and configure alerts with enough lead time for domain validation, CA issuance, deployment, and testing.

Safe renewal workflow:

1. Check hostnames/SANs, algorithms, validity, and issuing CA of the expiring certificate.
2. Decide whether to generate a fresh key pair or reuse the existing one. Key rotation is usually preferred by security policy; create a new keystore/alias to keep a clean rollback path.
3. Generate a CSR from the new private key and submit to the CA. Never move private keys off secure hosts or secret managers.
4. Receive the new leaf and intermediate certificates; verify fingerprints, SANs, dates, and chain integrity.
5. Import the certificate reply into the new keystore or matching key-pair alias. Confirm `PrivateKeyEntry` and chain length.
6. Deploy the new keystore across all Tomcat or proxy nodes, verifying ownership, read permissions, and secrets.
7. Reload TLS configuration or restart according to Tomcat version capabilities and operational procedures. Without a verified live reload procedure, perform rolling restarts to preserve availability.
8. Re-run `openssl s_client`, `curl`, browsers, and Java clients; check certificate serial number, fingerprint, SAN, and expiration actually served by each endpoint.
9. Retain the old keystore in a protected backup during the approved rollback window; destroy old keys per key-management policy afterward.

Never replace a keystore file on disk and assume Tomcat immediately switched certificates. The JVM may keep previously loaded `SSLContext`/certificate data in memory. Always probe the live endpoint after reload/restart and verify every node serves the expected certificate version.

## 15. Lab: Issuing an Internal CA Certificate and Enabling HTTPS

Perform this lab locally or in staging using a test CA you control.

**Step 1: Choose the hostname.** Pick `app.example.test` and include it in SAN. Configure internal DNS or hosts entries for the lab; the URL hostname must match SAN.

**Step 2: Create keystore and CSR.** Run `keytool -genkeypair` and `keytool -certreq` as shown in Section 5. Keep the PKCS#12 file and private key in a restricted directory.

**Step 3: Sign the CSR.** Use your lab CA to issue a leaf certificate and intermediate chain. Confirm the CA included `DNS:app.example.test` in SAN.

**Step 4: Import the chain.** Verify root/intermediate fingerprints, import CA certificates into the keystore, then import the certificate reply into alias `tomcat`. Confirm `PrivateKeyEntry`.

**Step 5: Configure the Connector.** Add the HTTPS Connector on port `8443` with `SSLHostConfig` pointing to the keystore. Protect both password and keystore file.

**Step 6: Start and verify.** Read startup logs, run `openssl s_client` with SNI and the lab CA, then test the endpoint with `curl --cacert`.

**Step 7: Introduce controlled failures.** Test a hostname missing from SAN or remove the root CA from a test client's trust bundle. Observe hostname/path validation errors, then restore the valid setup.

**Step 8: Verify HTTP redirect.** If redirecting all HTTP traffic, configure it at the proxy or via your chosen redirect policy. Confirm `redirectPort` is not mistaken for automatic global redirection.

**Step 9: Test renewal.** Issue a replacement certificate in the lab, deploy it, reload/restart per procedure, and confirm the endpoint serves the new certificate.

## 16. Pre-Production HTTPS Checklist

- [ ] Client-facing hostnames appear in the certificate's SAN.
- [ ] Certificate is within validity dates, includes `serverAuth`, and meets algorithm policy.
- [ ] Keystore contains a `PrivateKeyEntry` matching the leaf certificate.
- [ ] Certificate chain includes all intermediates in the right order.
- [ ] Clients trust the root CA via an appropriate truststore or trust bundle.
- [ ] HTTPS Connector loads the expected keystore, alias, store type, and secret.
- [ ] TLS protocols and ciphers match client compatibility and security policy.
- [ ] Private keys, keystores, truststores, and passwords are secured and excluded from source control and logs.
- [ ] `openssl s_client` verifies chain and hostname; `curl` succeeds without disabling verification.
- [ ] Real browsers and Java clients trust the endpoint.
- [ ] TLS termination at Tomcat vs. proxy is documented and trusted proxy forwarded headers are configured.
- [ ] If using mTLS, client CA truststore and identity-to-authorization mapping are tested.
- [ ] Expiration monitoring, renewal workflow, rolling restart, and rollback are in place.
- [ ] All nodes behind any load balancer present the expected certificate version.

Once complete, Tomcat serves HTTPS with verifiable server identity via SANs and certificate chains. Testing across keystore contents, TLS handshakes, and client truststores separates server configuration bugs from client trust issues while establishing a repeatable renewal workflow before certificates expire.
