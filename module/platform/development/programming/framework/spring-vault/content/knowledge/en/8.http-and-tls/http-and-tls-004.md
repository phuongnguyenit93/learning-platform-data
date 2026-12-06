# Truststores, Internal CAs, and Hostname Verification

## 1. Why Must a Spring Vault Application Trust the Right Server?

**Spring Vault** enables a Java application using `VaultTemplate` to access **HashiCorp Vault** for workload authentication, reading KV secrets, managing tokens/leases, encrypting with Transit, and requesting certificates from PKI. These operations routinely send tokens or sensitive data over the HTTP API, so Vault endpoints in production should use **HTTPS with full TLS verification**.

For a URI like `https://vault.example.internal:8200`, TLS answers three key questions:

1. Does the server present a **currently valid certificate**, issued through a CA chain that the client trusts?
2. Does that certificate prove the server actually holds the **exact name `vault.example.internal`**?
3. Once the server is verified, does the TLS channel protect data transmitted between the client and the TLS termination point?

In Java, the **truststore** answers whom to trust; **hostname verification** answers whether you are talking to the right server. A trusted CA **does not mean** every hostname presenting a certificate signed by that CA is accepted.

> This article focuses on configuring TLS trust for the **Java application → Vault HTTP API** connection. That is distinct from Vault access policies, KV permissions, AppRole/Kubernetes login mechanisms, and the Vault PKI engine issuing certificates for other systems.

## 2. TLS Handshake Flow and Two Independent Checks

Consider an application using `VaultTemplate` to connect to a Vault endpoint:

```text
Java Application / VaultTemplate
          |
          | HTTPS: https://vault.example.internal:8200
          v
     HTTP transport
          |
          | 1. TLS handshake; receive certificate chain
          | 2. Build trust path to a CA in the truststore
          | 3. Match hostname against leaf certificate SAN
          v
   Vault listener or TLS-terminating proxy
          |
          v
   Vault HTTP API (/v1/...)
```

The HTTP client should only send requests carrying tokens and secrets after the TLS handshake and required checks succeed. Two fundamental error categories are distinct:

| Check | Requirement | Example Error |
| --- | --- | --- |
| **Certificate chain / trust** | Valid certificate chain leading to a Java-trusted trust anchor; within validity dates and meeting TLS requirements. | `PKIX path building failed`, `unable to find valid certification path`. |
| **Hostname verification** | Host in the URL matches a Subject Alternative Name (SAN) on the server certificate. | `No subject alternative DNS name matching ... found` or hostname mismatch error. |

The two failures can surface sequentially: after fixing the truststore, the connection can still fail due to a wrong SAN. Likewise, a certificate with the right SAN signed by an unknown CA will still not be trusted by Java.

## 3. Truststores, Keystores, and Internal CAs

### 3.1. Leaf Certificate, Intermediate CA, and Root CA

A simple certificate chain:

```text
Vault server certificate (leaf)
  Subject: vault.example.internal
  SAN: DNS:vault.example.internal
           │ signed by
           ▼
Internal Intermediate CA
           │ signed by
           ▼
Internal Root CA  <── Java truststore places trust here
```

- **Leaf certificate:** the certificate presented by the Vault listener or TLS-terminating proxy to prove server identity, paired with its corresponding private key **on the server side**.
- **Intermediate CA:** the intermediate CA signing the leaf certificate; the server typically needs to send necessary intermediates so the client can build the chain.
- **Root CA / trust anchor:** the CA verified by operators and explicitly placed in the client's truststore. The root usually does not need to be sent by the server during the TLS handshake.

An internal CA may be a corporate CA, a Kubernetes platform CA, or one managed by a private PKI system. What matters is **which CA actually signed the certificate of the HTTPS termination point**, not merely a CA whose name happens to mention Vault.

### 3.2. Truststore vs. Keystore

| Component | What It Contains | When It Is Used |
| --- | --- | --- |
| **Java client truststore** | Trusted CA certificates or accepted trust anchors. | Verifying Vault/proxy certificates when Java connects over HTTPS. |
| **Client identity keystore** | The **client's** private key and certificate chain. | Only needed when Vault/proxy requires **mutual TLS (mTLS)** or the app uses client certificate identity. |
| **Vault listener TLS certificate/key** | Server certificate and server private key. | Presented by Vault or proxy to HTTP clients. |
| **Vault PKI secrets engine** | Roles, CAs, certificate issuance and management APIs. | Used in PKI workflows; does not automatically configure every application's JVM truststore. |

**Never put the Vault server's private key into the application truststore.** Java normally only needs a copy of the **public CA certificate**, not any CA's private key. If mTLS is required, the **client's own** private key resides in a separately protected identity keystore.

Although both truststores and keystores can use `PKCS12` or `JKS`, their roles and management differ. On modern Java, **PKCS12** is an appropriate choice for a dedicated application truststore when no other compatibility constraints apply.

### 3.3. Use a Dedicated Truststore Instead of Modifying the Entire JVM

A JVM usually ships with a default CA bundle from the JDK distribution (commonly located in `cacerts`). An application running purely on Java does **not automatically** read the CA list from `curl`, the Vault CLI, or the OS certificate store in the same way.

Common patterns:

1. **Use the default truststore** if the CA for Vault's certificate is already trusted by the JVM.
2. **Use a dedicated truststore for the application** if Vault uses an internal CA, so you know exactly which CAs are accepted.
3. **Use a per-HTTP-client `SSLContext`/trust material** if multiple endpoints in the same JVM require different trust policies.

Be careful when replacing the default truststore: a truststore containing only an internal root CA can cause other public HTTPS endpoints the application needs to stop being trusted under that JSSE configuration. When sharing an HTTP client across multiple endpoint types, design the trust anchor set carefully or isolate SSL contexts by purpose.

## 4. Hostname Verification and Subject Alternative Name (SAN)

**Hostname verification** compares **the host in the URL Java connects to** against the SAN list on the **leaf certificate** presented by the server.

Suppose the server certificate contains:

```text
Subject Alternative Name:
  DNS:vault.example.internal
  DNS:vault.service.example
  IP Address:10.20.30.40
```

When connecting:

| URI Called by Java | Name Check Result (Assuming Valid Chain) | Explanation |
| --- | --- | --- |
| `https://vault.example.internal:8200` | Match | Matching DNS SAN present. |
| `https://vault.service.example:8200` | Match | Matching DNS SAN present. |
| `https://10.20.30.40:8200` | Match | Matching **IP Address** SAN present. |
| `https://vault.vault.svc.cluster.local:8200` | Mismatch | No DNS SAN for this Kubernetes name. |
| `https://10.20.30.41:8200` | Mismatch | No IP SAN for that address. |
| `https://localhost:8200` | Mismatch | No `localhost` DNS SAN. |

Key points to remember:

- In modern systems, issue certificates with **complete SANs**; do not rely on the Common Name (CN) field as the default name check.
- If connecting by **IP address**, the certificate needs an appropriate **iPAddress** SAN; putting an IP string into a DNS SAN is not equivalent.
- Wildcards like `*.example.internal` have limited matching scope; do not assume they match multi-level names like `vault.prod.example.internal`.
- The `:8200` port selects the TCP service and is **not** compared against SANs; the hostname is what matters.

**Watch out for DNS aliases:** even if `vault-alias.example.internal` resolves to the same IP as `vault.example.internal`, the certificate must still be valid for **the alias the client uses in the URL**. Hostname verification does not simply check the resolved IP address.

### 4.1. Role of SNI

When connecting over HTTPS using a DNS name, the TLS client typically sends **Server Name Indication (SNI)** during the handshake. An ingress or proxy holding multiple certificates can rely on SNI to select the right leaf certificate.

If Java calls `https://vault.example.internal` while the gateway serves a certificate for another name, the connection can fail even with correct DNS and port. Inspect **the hostname in the URL, SNI, and SANs on the presented certificate** together; never disable hostname verification to mask routing or virtual-host misconfigurations.

## 5. Creating a PKCS12 Truststore from an Internal CA

Suppose the platform team gives the application a **public CA certificate** file `vault-root-ca.pem`. Verify the source and fingerprint of the CA file through a trusted administrative channel before importing it. **Never arbitrarily grab a certificate returned by an untrusted HTTPS connection and treat it as a valid root CA.**

### 5.1. Inspecting CA Details

In an environment with OpenSSL:

```bash
openssl x509 -in vault-root-ca.pem -noout -subject -issuer -dates -fingerprint -sha256
```

Compare the SHA-256 fingerprint against the value published by the CA administrator **through an independent channel**. This is the first anchor of trust, so do not skip it just because the file is named `root-ca.pem`.

### 5.2. Importing the CA into a Dedicated Truststore

Using the JDK's `keytool`:

```bash
keytool -importcert -alias vault-internal-root -file vault-root-ca.pem -keystore vault-truststore.p12 -storetype PKCS12
```

`keytool` may prompt for a truststore password and confirmation to trust the certificate; confirm only after verifying the CA's identity. This command creates the truststore if it does not already exist. When multiple organization-approved root CAs exist, import **the exact trust anchors needed** under distinct aliases.

Verify the imported entry:

```bash
keytool -list -v -keystore vault-truststore.p12 -storetype PKCS12 -alias vault-internal-root
```

Management principles:

- Grant read permissions on the truststore only to the application runtime identity; avoid committing or leaking the file into repositories, public images, or uncontrolled artifacts.
- Never put real passwords into Git, public shell examples, or command-line arguments that the environment might log; supply them via proper configuration/secret management.
- Do not import a leaf certificate as a “quick patch” when a CA can be configured properly; pinning a leaf can break connectivity on the next certificate rotation.
- If the server is missing an intermediate certificate, fix the **server's certificate chain** first; importing arbitrary intermediates/leaves into the truststore easily hides TLS misconfigurations.

### 5.3. Applying the Truststore at the JVM Level for Default JSSE

Applications using JSSE and HTTP clients without a custom SSL context can specify the truststore via JVM system properties:

```text
-Djavax.net.ssl.trustStore=/etc/vault/tls/vault-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
-Djavax.net.ssl.trustStorePassword=<securely-supplied-password>
```

These are **configuration options**, not literal password values to copy verbatim. Supply the password using your runtime environment's mechanism and avoid exposing it in process arguments or logs. These system properties affect HTTP clients using the **JVM's default trust configuration**; clients that construct a custom `SSLContext` may ignore them.

If the system needs many other HTTPS endpoints, weigh the impact of a JVM-wide truststore as noted in section 3.3. Never modify `$JAVA_HOME/lib/security/cacerts` directly inside a shared base image just for one application to reach Vault.

## 6. Integrating with Spring Vault and Spring Cloud Vault

### 6.1. Spring Vault Directly: `VaultTemplate` and Request Factory

When instantiating `VaultTemplate` manually, you must know the **specific HTTP transport** executing HTTPS requests. The snippet below illustrates the endpoint and a standard Spring Web request factory:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

@Configuration(proxyBeanMethods = false)
class VaultClientConfig {

    @Bean
    VaultTemplate vaultTemplate(ClientAuthentication authentication) {
        VaultEndpoint endpoint = new VaultEndpoint();
        endpoint.setScheme("https");
        endpoint.setHost("vault.example.internal");
        endpoint.setPort(8200);

        SimpleClientHttpRequestFactory requestFactory =
                new SimpleClientHttpRequestFactory();
        requestFactory.setConnectTimeout(3_000);
        requestFactory.setReadTimeout(10_000);

        return new VaultTemplate(endpoint, authentication, requestFactory);
    }
}
```

In this example, a `ClientAuthentication` bean must be declared separately according to how the application logs into Vault (Kubernetes, AppRole, or another appropriate mechanism). With `SimpleClientHttpRequestFactory`'s default configuration, HTTPS uses Java's TLS stack; you can specify the JVM truststore at startup as shown in section 5.3.

When switching the transport to Apache HttpClient, Jetty, or an HTTP client with a custom-configured SSL context, check the **truststore actually used by that client**. Setting `VAULT_CACERT` for the Vault CLI or setting JVM properties does not automatically guarantee every custom HTTP client uses the same CA.

### 6.2. Spring Cloud Vault: Truststore in the Integration

For projects using **Spring Cloud Vault** and its corresponding SSL configuration support, for example:

```yaml
spring:
  cloud:
    vault:
      uri: "https://vault.example.internal:8200"
      ssl:
        trust-store: "file:/etc/vault/tls/vault-truststore.p12"
        trust-store-password: ${VAULT_TRUSTSTORE_PASSWORD}
```

The `spring.cloud.vault.ssl.*` properties belong to **Spring Cloud Vault**; a project adding only `spring-vault-core` will not automatically enable reading these properties. Formatting and additional properties such as keystore/truststore types depend on your Spring Cloud Vault version, so check the documentation for your project's version.

Notes:

- `uri` remains the **HTTP(S) endpoint**; do not add `/v1` or replace `https://` with `vault://`.
- `trust-store` is the path to the **Java-side truststore resource**, not the Vault listener's certificate/key path.
- `trust-store-password` uses an environment placeholder to avoid hardcoding passwords in YAML; environment variable injection must be operated securely.
- If `VaultTemplate` is created manually with another HTTP client, Spring Cloud Vault settings may not govern that client.

### 6.3. AuthN/AuthZ Does Not Replace TLS

In Spring Vault, **client authentication** (token, Kubernetes, AppRole, or TLS certificate authentication) determines how Vault identifies the workload; **policies** determine which paths the workload can access.

**Truststore + hostname verification** determine whether the application trusts the right HTTPS endpoint before sending credentials. These two layers are independent: a valid token cannot fix a `PKIX` or SAN error, and a valid CA does not grant permission to read `secret/data/app`.

When using **mutual TLS (mTLS)**, the server also verifies the **client's** certificate; in that case the client needs a keystore holding its own identity. The truststore for verifying the **server** is still required. mTLS must also be distinguished from Vault auth methods and how they bind identities to policies.

## 7. Vault Listener, Ingress, and Kubernetes: Which CA Is Right?

### 7.1. Vault Terminating TLS Directly

When Java connects directly to a Vault listener at `vault.example.internal:8200`, Vault must present the certificate chain for that host. Example HCL listener structure:

```hcl
listener "tcp" {
  address       = "0.0.0.0:8200"
  tls_cert_file = "/etc/vault/tls/server-fullchain.pem"
  tls_key_file  = "/etc/vault/tls/server-key.pem"
}
```

This is a server-side example showing where the certificate is configured, **not a Java client configuration**. `server-fullchain.pem` illustrates that the Vault listener must carry an appropriate certificate chain; the private key must be protected on the server side.

### 7.2. Reverse Proxy or Load Balancer Terminating TLS

If a gateway exposes `https://vault.example.com` on port 443 while the real Vault listens on `https://vault-internal:8200`, the Java application performs the TLS handshake with the **gateway**:

```text
Java ── HTTPS to vault.example.com:443 ──► Gateway
                                              │
                                              └── internal connection ──► Vault
```

Java needs to trust the CA that signed the **gateway's** certificate and verify the `vault.example.com` SAN. Whether the gateway verifies TLS to the Vault backend (if the second hop uses HTTPS) is a **separate gateway configuration responsibility**. If the gateway forwards TLS without terminating it (passthrough), the Java application receives the Vault backend's certificate, so that certificate must still be valid for the hostname the client uses.

Do not assume Java's truststore must contain a “Vault CA” merely because the final backend is Vault: what matters is **the CA of the certificate Java actually sees during the handshake**.

### 7.3. Kubernetes Service Names and Vault HA

Suppose a client inside a Pod calls:

```text
https://vault.vault.svc.cluster.local:8200
```

The TLS certificate at the connection endpoint must include `DNS:vault.vault.svc.cluster.local` or a SAN matching the endpoint the client actually calls. If using a DNS alias, short Service name, or ingress hostname, the certificate must be issued accordingly.

With Vault HA, a node may advertise an API address during redirects. Verify both **the endpoint called by the client and any endpoint appearing in redirects** so DNS, HTTPS, and certificates are all valid; a hostname lacking a matching SAN will still fail even inside the same cluster.

## 8. Diagnosing Certificate Chains, CAs, and Hostnames

### 8.1. Checking with `openssl s_client`

On a host with OpenSSL and the appropriate CA file:

```bash
openssl s_client -connect vault.example.internal:8200 -servername vault.example.internal -verify_hostname vault.example.internal -CAfile vault-root-ca.pem -verify_return_error -showcerts
```

- `-connect`: target TCP address.
- `-servername`: SNI sent during the TLS handshake.
- `-verify_hostname`: instructs OpenSSL to verify the hostname; checking the chain alone is **not enough**.
- `-CAfile`: CA trusted for the diagnostic command.
- `-showcerts`: prints the certificates sent by the server to spot missing intermediates.

This command helps perform quick checks outside Java, though OpenSSL and Java can use different CA stores, algorithms, and TLS policies. **OpenSSL succeeding does not automatically prove the Java HTTP client is using the right truststore.**

### 8.2. Checking with `curl`

```bash
curl --verbose --cacert vault-root-ca.pem "https://vault.example.internal:8200/v1/sys/health"
```

The `sys/health` endpoint can return an HTTP status other than `200` depending on whether Vault is standby, sealed, or uninitialized. Receiving a valid HTTP response confirms network/TLS connectivity under **curl's** TLS settings; the status code still needs to be interpreted based on Vault's state.

To diagnose a specific IP directly while keeping the standard hostname for URL/SNI/SAN verification, use:

```bash
curl --verbose --cacert vault-root-ca.pem --resolve vault.example.internal:8200:10.20.30.40 "https://vault.example.internal:8200/v1/sys/health"
```

`--resolve` temporarily maps the host to an IP inside **curl**; it modifies neither JVM DNS nor certificates. This is a useful routing diagnostic technique without disabling hostname verification.

### 8.3. Inspecting the Java Truststore and Debugging Handshakes

```bash
keytool -list -v -keystore vault-truststore.p12 -storetype PKCS12
```

Read Java error messages down to their **root cause**. For deep investigation in a controlled environment, you can enable the JVM option:

```text
-Djavax.net.debug=ssl,handshake,trustmanager
```

Handshake logs can be very verbose and expose system/certificate details, so enable them only temporarily and restrict log access. Full TLS debugging should not normally be left enabled in production for all requests.

### 8.4. Error Classification Table

| Symptom | Common Cause | How to Verify / Fix Properly |
| --- | --- | --- |
| `PKIX path building failed` | JVM lacks a trusted CA or server lacks an intermediate | Check CAs in the truststore **used by the HTTP client**, the server chain, and the CA fingerprint. |
| `No subject alternative DNS name matching ...` | SAN does not match the URI hostname | Reissue the certificate with the proper SAN or switch to a valid operational hostname. |
| Failure when connecting by IP | Certificate only has DNS SANs | Use a hostname present in DNS SANs or issue a certificate with the right IP SAN. |
| `certificate expired` / `not yet valid` | Certificate outside validity window or system clock skew | Check certificate validity dates and node time synchronization. |
| `handshake_failure` | TLS protocol/cipher mismatch, server requires mTLS, or other TLS settings | Inspect handshake details, TLS policy, and client certificate if mTLS is used. |
| Java fails while Vault CLI succeeds | JVM uses a different truststore than the Vault CLI | Compare JSSE/`SSLContext` config against the CLI's `VAULT_CACERT`. |
| Works via ingress, fails via Pod IP | Certificate valid for ingress DNS, not Pod IP | Use the certified entry point rather than calling Pod IPs directly. |
| HTTP `403` after HTTPS succeeds | Wrong auth/token/policy/namespace | Investigate Vault auth/policy; this is not a truststore error. |

**Never** work around errors with `curl -k`, `--insecure`, Vault CLI skip-verify, a `TrustManager` accepting all certificates, or a `HostnameVerifier` always returning `true`. Those bypasses may let requests go through, but they strip away server identity verification, allowing tokens and secrets to be sent to a spoofed endpoint.

## 9. CA Rotation, Certificate Replacement, and Truststore Lifecycle

Server certificates expire, and organizations may need to rotate intermediate or root CAs. This is **trust lifecycle management**, and it directly affects a Spring Vault application's ability to log in and renew tokens/leases.

A safe CA rotation process, in principle:

1. **Prepare the new CA:** verify its fingerprint and distribute the new CA certificate over a trusted channel.
2. **Overlap period:** where policy permits, include both old and new CAs in the client truststore so the application accepts certificate chains during transition.
3. **Swap server certificates:** issue and deploy new leaf/intermediate certificates with proper SANs for every real endpoint.
4. **Test from the actual workload:** verify Spring Vault/Java connectivity across endpoints, ingresses, and Vault HA scenarios.
5. **Retire the old CA:** once no valid endpoint uses the old CA and all clients have updated configs, remove the old CA as planned.

**Do not assume** HTTP clients automatically reload a truststore when a file changes on disk. Many SSL contexts and connection pools cache trust material in memory; replacing the file may require recreating the SSL context, HTTP client, or restarting the application to take effect. Likewise, existing reused HTTPS connections may not re-handshake TLS until closed.

In Kubernetes/containers, distribute CAs/truststores using properly managed volumes or secrets/configs and govern the update lifecycle. Avoid baking aging truststores into application images without a rebuild/redeploy process before CA or leaf expiration.

## 10. Integration Testing Spring Vault with Real TLS

A thorough test must go through the **exact HTTP client the application will use**. A passing `curl` check outside the container does not prove `VaultTemplate` or Spring Cloud Vault reads the truststore properly.

| Scenario | Expected Behavior |
| --- | --- |
| Trusted CA + matching SAN | HTTPS handshake succeeds; auth/policy and Vault APIs are checked next. |
| Server-signing CA missing from truststore | Certificate chain verification fails; no token is sent in an HTTP request. |
| Trusted CA but wrong SAN | HTTPS handshake/verification fails due to hostname mismatch. |
| Server missing required intermediate | Client reports path-building failure when unable to construct the chain. |
| Expired server certificate | Validity check fails; never bypassed via trust-all. |
| Direct vs. ingress connection | Outcome depends on the certificate/CA of the endpoint actually terminating TLS on each path. |
| After root CA rotation | Connection succeeds only once the truststore is updated and the client actually loads the new material. |
| HTTPS succeeds but Vault returns `403` | Separates Vault authorization failures from TLS failures. |

You can spin up a test Vault instance with TLS enabled or a mock HTTPS server using certificates from a test CA to verify all three cases: **valid CA + matching hostname**, **untrusted CA**, and **mismatched hostname**. For Spring Cloud Vault, also verify the Config Data import/startup phase if the application fetches configuration from Vault at boot. For direct Spring Vault, invoke operations through `VaultTemplate` and verify the actual exceptions.

When evaluating the whole system, repeat checks across workload authentication, KV, Transit, PKI, and token/lease renewal. The TLS handshake is the shared foundation for all those calls, while HTTP `401/403/404`, expired leases, or missing policy permissions must be verified at the application/Vault layer separately.

## 11. Four Reasoning Scenarios

**Scenario A — Adding the CA still fails:** the application initially reported `PKIX path building failed`. After importing the internal root CA into the truststore, the error changed to `No subject alternative DNS name matching vault.example.internal`. That shows trust has been resolved, while the server certificate still needs a SAN for the hostname the application uses.

**Scenario B — CLI works, Java fails:** an administrator runs `VAULT_CACERT=/etc/vault/ca.pem vault status` successfully, yet the Java app still throws a PKIX error. The Vault CLI reads CA settings from its own configuration, whereas Java has its own truststore/`SSLContext`. Inspect Java's TLS setup rather than copying `VAULT_CACERT` and expecting the JVM to pick it up.

**Scenario C — Switching from Service DNS to ingress:** Java initially called `https://vault.vault.svc.cluster.local:8200`, then switched to `https://vault.example.com`. If the ingress terminates TLS, the CA and SAN to verify belong to the ingress. Do not blindly reuse the Vault backend certificate's CA while ignoring the new certificate.

**Scenario D — Root CA rotation causes partial failures:** some Pods hold the old truststore while others have loaded the new CA. Once the server certificate switches to the new CA, only Pods trusting the new CA succeed. The fix is to roll out an overlapping truststore and verify every replica before swapping the server certificate, while checking when the SSL context reloads.

### Key Takeaway

In Spring Vault, the **truststore determines which CAs are trusted**, the **certificate chain proves the certificate was issued by that CA**, and **SAN/hostname verification proves the connected endpoint has the expected name**. Identify where TLS actually terminates, place the **verified CA** into the truststore used by the Java HTTP client, keep the URI hostname aligned with SANs, never disable certificate validation, and test CA rotation end-to-end. Only when these three conditions hold do `VaultTemplate`, workload authentication, KV secrets, tokens/leases, Transit, and PKI have a trustworthy HTTPS channel to operate over.
