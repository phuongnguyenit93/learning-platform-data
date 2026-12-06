# Signing a CSR to Keep Key Generation on the Application Side

## 1. Why choose CSR signing instead of letting Vault generate keys?

In Java systems using **Spring Vault** to integrate with HashiCorp Vault, applications frequently need X.509 certificates for HTTPS, mutual TLS (mTLS), or service-to-service authentication. The core question is **who generates and holds the private key**. If an application asks Vault PKI to issue both the key and the certificate, the private key travels through API responses and intermediary layers. With the **CSR (Certificate Signing Request) signing** flow, the application generates its own keypair and sends only a CSR containing the **public key** and proposed certificate attributes to Vault. Vault signs and returns the certificate; the private key never leaves the application side.

In the **PKI Certificates** chapter of the **SPRING_VAULT** module, this is an essential design pattern when combining `VaultTemplate`/`VaultOperations`, workload authentication, Vault policies, and certificate lifecycles. The goal goes beyond calling the CSR signing API: you must preserve trust boundaries, validate the issued certificate, and safely rotate certificates before expiration.

After this lesson, you will be able to:

- Distinguish `pki/issue/<role>` from `pki/sign/<role>` regarding where the private key is generated and stored.
- Generate a private key and CSR on the application side with appropriate Subject Alternative Names (SANs).
- Submit a CSR to Vault PKI using the CLI or Spring Vault and read the returned certificate/CA chain.
- Pair the signed certificate with the original private key, validate identity, and configure TLS.
- Restrict signing permissions, handle errors, monitor expiration, and run integration tests.

## 2. What does a CSR contain, and what is never sent?

A PKCS#10 CSR typically contains a **subject**, **public key**, requested extensions (such as DNS SANs), and a **signature created by the matching private key**. The CSR signature lets the CA verify that the requester possesses the corresponding private key; it does **not** prove the application is entitled to own the domain or identity listed in the CSR. Vault PKI must enforce that through roles/policies and identity-provisioning controls.

| Component | Where generated/kept | Sent to Vault during CSR signing? |
| --- | --- | --- |
| Service private key | Application, keystore, or hardware device | **No** |
| Public key | Derived from keypair at the application | Yes, inside the CSR |
| Proposed Subject and SANs | Created by the application in the CSR | Yes, evaluated by Vault against the role |
| CSR signature | Signed by the application with its private key | Yes, embedded in the CSR |
| CA-signed X.509 certificate | Issued by Vault PKI | Returned by Vault |
| Issuing CA, CA chain | Vault PKI infrastructure | May be returned by Vault for chain building |

**Terminology note:** "Signing a CSR" here means **the CA signing a certificate based on the CSR**. Before that, the application self-signed the *CSR* using its private key to prove key possession. These two signatures serve different purposes.

```mermaid
sequenceDiagram
    participant App as Java Application
    participant Vault as Vault PKI
    participant Peer as Peer Service
    App->>App: Generate KeyPair; private key stays on app side
    App->>App: Create and sign CSR (public key + subject/SAN)
    App->>Vault: POST /v1/pki_int/sign/orders-service<br/>csr = PEM, ttl = 24h
    Vault->>Vault: Authenticate token, validate role, CSR, and CA
    Vault-->>App: certificate + issuing_ca + ca_chain
    App->>App: Validate certificate, names, expiry, and matching key
    App->>App: Install certificate chain alongside local private key in TLS
    App->>Peer: TLS/mTLS handshake using local private key
    Peer->>Peer: Verify chain, identity, and validity
```

An application can store keys in a `KeyStore`, an operating system keystore, or an HSM/PKCS#11 device. Using `KeyPairGenerator` in the JVM works well for learning CSR creation, but does not by itself guarantee the private key cannot be exported from memory; making keys **non-exportable** requires an appropriate key backend and policy.

## 3. Choosing the right PKI API

Assume the PKI secrets engine is mounted at `pki_int/` and infrastructure has configured a valid issuing CA.

| Endpoint | How it works | When to choose |
| --- | --- | --- |
| `pki_int/issue/orders-service` | Vault generates the key and issues the certificate; response may include the private key per configuration. | When intentionally letting Vault generate/deliver keys with secure transport and private key storage. |
| `pki_int/sign/orders-service` | Vault validates the CSR against the role and signs the certificate, **without generating a private key for the service**. | When the application must retain its own private key. |
| `pki_int/sign-verbatim` or similar variants | Allows handling CSRs differently; requires strict control over preserved fields. | Only for specialized PKI requirements approved by administrators. |

This lesson uses **`pki_int/sign/orders-service`**. Mount name `pki_int` and role name `orders-service` are examples; the application must use the actual paths of its environment.

### 3.1. Role and issuer responsibilities

The PKI role governs allowed names, TTL limits, SAN rules, key usage, and other constraints. For example, an administrator might create a role for a group of internal services:

```bash
# Prerequisite: pki_int is mounted and has a configured issuer/CA.
# Run with a PKI admin identity, NOT with the application's token.
vault write pki_int/roles/orders-service \
  allowed_domains="svc.example.internal" \
  allow_subdomains=true \
  max_ttl="72h" \
  server_flag=true \
  client_flag=true
```

This configuration permits subdomains of `svc.example.internal`, illustrating the `orders.svc.example.internal` service. In production, scope the role more tightly to the workload's identity, enable only `server_flag` or `client_flag` as actually required for TLS, and carefully review SAN policies. An allowed domain **does not mean** any workload should be able to obtain any name under that domain: separate roles/policies by service and environment to limit identity spoofing risks.

The CA/intermediate and issuer must already exist before signing; `sign` does not initialize a CA. If the mount lacks an eligible issuer, the CA configuration is expired, or the role disallows the proposed names, Vault rejects the request.

### 3.2. Least-privilege token and policy

For the signing endpoint via Vault API, the application needs **`update`** permission on that specific role:

```hcl
path "pki_int/sign/orders-service" {
  capabilities = ["update"]
}
```

This is the policy for the application requesting CSR signing. Do not grant the workload access to `pki_int/root/*`, `pki_int/issuers/*`, `pki_int/roles/*`, or `pki_int/issue/*` if unneeded. Log into Vault with the environment's auth method (such as Kubernetes Auth, AppRole, or IAM Auth); manage tokens and re-authentication using Spring Vault's supported mechanisms. **Vault token lifetime and certificate lifetime are two separate lifecycles.**

## 4. Hands-on with OpenSSL and the Vault CLI

OpenSSL quickly demonstrates generating the private key **outside Vault**. Run the commands below in a test environment you control; never commit private key files to repositories, logs, or container images.

### 4.1. Generate the private key on the application side

```bash
# Generate a 3072-bit RSA private key directly on the target host/workload.
openssl genpkey -algorithm RSA \
  -pkeyopt rsa_keygen_bits:3072 \
  -out orders.key.pem

# On OSes supporting chmod, restrict read permissions.
chmod 600 orders.key.pem
```

You can use EC/P-256 or HSM-managed keys if supported by the CA, role, and TLS libraries. When creating a CSR, the signing algorithm must match the private key type. Regardless of choice, **only the public key goes into the CSR**.

### 4.2. Create a CSR with DNS SAN

```bash
openssl req -new -sha256 \
  -key orders.key.pem \
  -out orders.csr.pem \
  -subj "/CN=orders.svc.example.internal" \
  -addext "subjectAltName=DNS:orders.svc.example.internal"

# Inspect the CSR contents and verify its signature before sending.
openssl req -in orders.csr.pem -text -verify -noout
```

SAN is the server identity field TLS clients typically use to verify hostnames. Do not rely on `CN` alone. If multiple DNS SANs or URI SANs (such as service identities) are needed, declare them accurately in the CSR and ensure the PKI role allows those names.

### 4.3. Sign the CSR with Vault PKI

```bash
# From the CLI, sign the CSR using the configured role. @file tells Vault CLI to read the file content.
vault write -format=json pki_int/sign/orders-service \
  csr=@orders.csr.pem \
  ttl=24h \
  format=pem > signed-response.json

# Extract certificate and issuing CA from the response, if jq is available.
jq -r '.data.certificate' signed-response.json > orders.crt.pem
jq -r '.data.issuing_ca' signed-response.json > issuing-ca.crt.pem
```

Vault typically returns fields like:

```json
{
  "data": {
    "certificate": "-----BEGIN CERTIFICATE-----\n...\n-----END CERTIFICATE-----\n",
    "issuing_ca": "-----BEGIN CERTIFICATE-----\n...\n-----END CERTIFICATE-----\n",
    "ca_chain": ["-----BEGIN CERTIFICATE-----\n...\n-----END CERTIFICATE-----\n"],
    "serial_number": "12:34:...",
    "expiration": 1780000000
  }
}
```

The JSON values above illustrate structure only, **not a certificate usable in practice**. Key takeaway: **there is no application private key in the CSR signing response**.

Inspect the returned certificate:

```bash
openssl x509 -in orders.crt.pem -text -noout
```

Inspect `Subject`, `Issuer`, `Subject Alternative Name`, `Key Usage`, `Extended Key Usage`, `Not Before`, and `Not After`. Verify that the certificate carries the expected identity and intended usage, rather than merely checking that the API call succeeded.

To verify the trust chain, use a **root CA obtained/verified through an independent trusted channel**; never blindly trust every CA returned in the same response:

```bash
# trusted-ca.pem is a trusted CA provided/verified independently.
# When intermediates exist, supply them via -untrusted or the corresponding trust chain.
openssl verify -CAfile trusted-ca.pem \
  -untrusted issuing-ca.crt.pem orders.crt.pem
```

With multiple intermediates, provide the complete intermediate CA chain. A cryptographically valid signature does not replace hostname verification, EKU checks, validity checks, and other trust policies.

## 5. Java: generating a KeyPair and CSR locally

In an application using Spring Vault, a CSR can be generated in Java using Bouncy Castle `bcprov` + `bcpkix` matching your JDK version. Spring Vault does not require Bouncy Castle for the HTTP call that sends the CSR; here the library is used to construct a **PKCS#10 CSR**.

The code below uses modern Java and demonstrates creating a CSR with SAN. In production, replace `KeyPairGenerator` with a keystore/HSM when required by policy; never log the private key or serialize it into JSON.

```java
import java.io.StringWriter;
import java.security.KeyPair;
import java.security.KeyPairGenerator;

import org.bouncycastle.asn1.pkcs.PKCSObjectIdentifiers;
import org.bouncycastle.asn1.x500.X500Name;
import org.bouncycastle.asn1.x509.Extension;
import org.bouncycastle.asn1.x509.ExtensionsGenerator;
import org.bouncycastle.asn1.x509.GeneralName;
import org.bouncycastle.asn1.x509.GeneralNames;
import org.bouncycastle.openssl.jcajce.JcaPEMWriter;
import org.bouncycastle.operator.ContentSigner;
import org.bouncycastle.operator.jcajce.JcaContentSignerBuilder;
import org.bouncycastle.pkcs.PKCS10CertificationRequest;
import org.bouncycastle.pkcs.jcajce.JcaPKCS10CertificationRequestBuilder;

public final class LocalCsrCreator {
    private LocalCsrCreator() {}

    public record CsrBundle(KeyPair keyPair, String csrPem) {}

    public static CsrBundle create(String dnsName) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(3072);
        KeyPair keyPair = generator.generateKeyPair();

        X500Name subject = new X500Name("CN=" + dnsName);
        var builder = new JcaPKCS10CertificationRequestBuilder(
                subject, keyPair.getPublic());

        ExtensionsGenerator extensions = new ExtensionsGenerator();
        extensions.addExtension(
                Extension.subjectAlternativeName,
                false,
                new GeneralNames(new GeneralName(GeneralName.dNSName, dnsName)));
        builder.addAttribute(
                PKCSObjectIdentifiers.pkcs_9_at_extensionRequest,
                extensions.generate());

        ContentSigner signer =
                new JcaContentSignerBuilder("SHA256withRSA")
                        .build(keyPair.getPrivate());
        PKCS10CertificationRequest csr = builder.build(signer);

        StringWriter text = new StringWriter();
        try (JcaPEMWriter writer = new JcaPEMWriter(text)) {
            writer.writeObject(csr);
        }
        return new CsrBundle(keyPair, text.toString());
    }
}
```

Explanation:

1. `KeyPairGenerator` creates the public/private key **inside the Java process**. The example holds the keypair in `CsrBundle` for clarity; production systems must store and protect the private key over the application lifecycle.
2. The CSR contains `subject` and an extension request for the DNS SAN. The SAN in the CSR is a **requested value**; Vault still decides the final certificate contents according to the role and configuration.
3. `ContentSigner` signs the CSR with the local private key. The resulting PEM starts with `-----BEGIN CERTIFICATE REQUEST-----`.
4. The `csrPem` string can be sent to Vault, whereas **`keyPair.getPrivate()` must never be included in the request**.

This lesson uses RSA to keep the example straightforward. If using EC, switch `KeyPairGenerator`, curve parameters, and `ContentSigner` accordingly, such as `SHA256withECDSA`. Organizations should verify CA support for key types and certificate profiles before changing algorithms.

## 6. Spring Vault: submitting the CSR and receiving the certificate

Applications can use `VaultOperations` (commonly provided by `VaultTemplate`) to invoke PKI endpoints. The Spring service example below handles only **submitting the CSR and receiving the certificate**. It assumes Spring Vault is already configured with the Vault URL, TLS trust, and workload authentication.

```java
import java.util.List;
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class PkiCsrSigningService {
    private static final String SIGN_PATH = "pki_int/sign/orders-service";

    private final VaultOperations vault;

    public PkiCsrSigningService(VaultOperations vault) {
        this.vault = vault;
    }

    public record IssuedCertificate(
            String certificatePem,
            String issuingCaPem,
            List<String> caChainPem,
            String serialNumber) {}

    public IssuedCertificate signCsr(String csrPem) {
        if (csrPem == null || csrPem.isBlank()) {
            throw new IllegalArgumentException("CSR PEM must not be blank");
        }

        VaultResponse response = vault.write(
                SIGN_PATH,
                Map.of(
                    "csr", csrPem,
                    "ttl", "24h",
                    "format", "pem"
                )
        );

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault PKI returned no data");
        }

        Map<String, Object> data = response.getData();
        String certificate = requiredText(data, "certificate");
        String serial = requiredText(data, "serial_number");
        String issuingCa = data.get("issuing_ca") instanceof String ca
                ? ca : "";

        // The CSR signing API must not return the service's private key to the app.
        if (data.get("private_key") instanceof String key && !key.isBlank()) {
            throw new IllegalStateException(
                    "CSR sign response unexpectedly contained a private key");
        }

        List<String> chain = data.get("ca_chain") instanceof List<?> raw
                ? raw.stream()
                     .filter(String.class::isInstance)
                     .map(String.class::cast)
                     .toList()
                : List.of();

        return new IssuedCertificate(certificate, issuingCa, chain, serial);
    }

    private static String requiredText(Map<String, Object> data, String field) {
        Object value = data.get(field);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalStateException(
                    "Vault PKI missing field " + field);
        }
        return text;
    }
}
```

Usage at the application layer:

```java
LocalCsrCreator.CsrBundle bundle =
        LocalCsrCreator.create("orders.svc.example.internal");

PkiCsrSigningService.IssuedCertificate issued =
        signingService.signCsr(bundle.csrPem());

// bundle.keyPair().getPrivate(): remains under the application's control.
// issued.certificatePem(): CA-signed certificate.
// issued.caChainPem(): CA chain; validate before using.

// Next steps: validate certificate, configure TLS/KeyStore
// with the certificate chain and local private key, then activate the service.
```

**Design note:** Do not look for `private_key` in the `pki_int/sign/...` response. The private key must come from wherever the application originally generated and manages keys. This example also does not implement keystore persistence; that depends on the service's TLS stack (Spring Boot embedded server, Java `SSLContext`, Netty, or mTLS client) and key protection strategy.

You can add a validation layer on the issuance result before configuring TLS:

- Parse the PEM into an `X509Certificate`, checking validity timestamps and SAN identities.
- Compare the public key in the certificate with the generated keypair's public key: `Arrays.equals(cert.getPublicKey().getEncoded(), keyPair.getPublic().getEncoded())` is a direct check when both keys use the same X.509 SubjectPublicKeyInfo encoding.
- Verify the certificate chain up to a **trusted trust anchor** under PKIX rules; verify `keyUsage` and `extendedKeyUsage` for server/client TLS.
- Replace the active certificate only after **confirming** consistency between certificate, private key, and CA chain. For always-on services, swap TLS configuration via a controlled reload/hot-swap mechanism.

## 7. Identity control and CSR scope limits

Even though a CSR is validly signed by its private key, the sender can still **propose** names it is not authorized to own. For example, a compromised workload might craft a CSR with `DNS:payments.svc.example.internal` instead of `DNS:orders.svc.example.internal`. Therefore, relying solely on "CSR signature valid" is insufficient.

Control layers should work together:

| Layer | What to enforce |
| --- | --- |
| Workload Vault authentication | Identity calling `sign` is bound to the exact deployment/service account; no shared long-lived tokens. |
| Vault ACL | Workload can only call the PKI role dedicated to it. |
| PKI role | Restricts domains/SANs, TTL, key usage, and certificate purpose; separates dev/test/prod. |
| Identity approval flow | Prevents one workload from signing another workload's name merely because both share a domain suffix. |
| Output validation | Service verifies CN/SAN, public key, validity, EKU, and trust chain of the returned certificate. |

Role options such as `use_csr_common_name` and `use_csr_sans` control how Vault reads name fields from the CSR depending on PKI version/configuration. Explicitly confirm which CSR fields are honored and which names the role can issue. For complex SANs, URI SANs, or wildcard names, verify the corresponding policy; never assume Vault copies every extension verbatim from the CSR.

## 8. Private key management and certificate lifecycle

### 8.1. Keeping the private key on the application side

There are multiple levels of private key protection:

- **For demos/tests:** generate a `KeyPair` in Java and keep it in test memory or a restricted-permission file.
- **For production services:** use a Java `KeyStore`/PKCS#12 or encrypted keystore, limit access to the process account, and restrict backups.
- **For high-assurance environments:** generate and sign CSRs directly inside an HSM/PKCS#11 module or non-exportable keystore. The service only holds a key handle to execute TLS handshakes.

The core requirement of the CSR workflow is **never transmitting the private key through Vault PKI**; however, the private key can still leak inside the application via misconfigured logging, storage, or file permissions. Treat local key management with the same rigor as service authentication.

### 8.2. Certificate TTL is not a token lease

When signing a CSR, Vault may return `expiration` (Unix timestamp) and the certificate carries `Not After`. Actual lifetime depends on the request, role, issuer, and PKI configuration. Use **the issued certificate itself** as the source of truth for expiration monitoring.

- **Vault token expires:** the application must re-authenticate/acquire a new token to keep calling Vault via workload auth.
- **X.509 certificate expires:** the application must **request a new certificate** using a valid CSR and deploy it before expiration. Do not treat renewing a Vault token or lease as automatically extending the certificate's lifetime.
- **Key rotation:** depending on policy, you may reuse a keypair with a new CSR within allowed limits or generate a fresh keypair. When rotating keys, deploy the matching certificate/private key **atomically and consistently**.

Set early expiration alerts (e.g., at an organization-defined threshold), accounting for clock skew, Vault latency, and issuance/TLS-reload time. For multi-replica workloads, each instance can maintain its own key and renewal cycle, or use a controlled centralized certificate distributor; avoid unnecessarily sharing private keys across services.

## 9. Common errors and diagnostics

| Symptom | Common cause | Action |
| --- | --- | --- |
| HTTP 400 on `sign` | Malformed PEM/PKCS#10 CSR, invalid CSR signature, name/SAN violates role, unsupported key algorithm. | Inspect CSR with `openssl req -verify`, cross-check role, algorithm, and SANs. |
| HTTP 403 | Workload token lacks `update` on the role path or auth is no longer valid. | Check auth method, token policy, and path `pki_int/sign/orders-service`. |
| HTTP 404 | Wrong PKI mount or non-existent endpoint/role name. | Verify path with Vault operators. |
| Vault has no suitable issuer | CA/intermediate not configured or unable to issue. | Check issuer and PKI configuration using an admin identity. |
| Cert received but TLS reports `bad_certificate` | Certificate does not match private key, missing chain, wrong EKU/SAN, or truststore lacks CA. | Check key/cert pair, trust anchor, client/server auth flags, and hostname. |
| Certificate expired or not yet valid | `Not After` passed, `Not Before` in the future, or clock skew. | Reissue on time, sync clocks, and improve alerting. |
| Network error/5xx/timeout | Vault, proxy, or connection unavailable. | Use bounded retries, observe failures, retain the current valid certificate, and design safe recovery. |

Distinguish issuance errors from TLS operational errors on the consuming side. Even if Vault returns 200, a certificate with the wrong identity or key usage must be treated as **unfit for deployment**. Never skip hostname verification or disable CA verification in TLS as a "quick fix" for certificate errors.

In logs/metrics, record error codes, mount/role, certificate serial number, expiration, and response latency (where appropriate). Never log private keys, keystore passwords, Vault tokens, or full sensitive request payloads. While CSRs and certificates are largely public data, subjects/SANs can still reveal internal topology, so apply appropriate logging hygiene.

## 10. Integration testing and practice scenarios

In test environments, use a test Vault with a dedicated PKI issuer and role. Spring Vault uses test authentication config, avoiding production private keys/certificates.

1. **Happy path:** generate a local keypair, create a CSR with a valid SAN, call `pki_int/sign/orders-service`, receive PEM, and verify the public key in the cert matches the original public key.
2. **Key stays on app side:** CSR sign response contains no private key, and the local private key still completes a TLS handshake.
3. **Disallowed name:** submit a CSR with a SAN outside the role's scope; Vault rejects it and the app does not install the cert.
4. **Insufficient permissions:** a token with only metadata read access (or lacking `update` on the role) cannot call `sign`.
5. **Malformed CSR:** alter bytes in the CSR or send invalid PEM; the app classifies it as an input error.
6. **Wrong CA chain or identity:** certificate does not chain to the trust anchor or SAN does not match hostname; TLS connection must fail.
7. **Certificate rotation:** issue a new cert, verify key/chain, and swap the matching cert/key pair; retire the old version only after the new one is active.
8. **Vault failures:** expired token, timeout, or PKI unavailable; app reports errors cleanly without overwriting the active certificate with empty data.

**Exercise:** Suppose `orders.svc.example.internal` runs 3 replicas on Kubernetes. Design an approach using Kubernetes Auth, a role restricted to that service name, per-replica locally generated keypairs, a renewal schedule, and zero-downtime TLS reload. Then simulate two CSR calls: one with the valid DNS SAN and one attempting to spoof `payments.svc.example.internal`. Expected outcome: the valid request receives a signed certificate, while the unauthorized identity request is rejected by the role/policy configuration.

## 11. Pre-production checklist

- [ ] Private key is generated and held in workload/keystore/HSM per policy and never exported through the CSR signing API.
- [ ] CSR has a valid signature, SAN/subject, and algorithm compatible with the identity and CA.
- [ ] Uses `pki/sign/<role>` so the app retains its key, with a least-privilege `update` policy.
- [ ] PKI role restricts names/SANs, TTL, EKU/Key Usage, and allowed workload scope.
- [ ] Returned certificate is verified for public key match, trust chain, SAN, EKU, and validity before TLS installation.
- [ ] Processes exist for certificate reissuance, safe cert/key swap, token expiry handling, and `Not After` monitoring.
- [ ] Tested invalid CSRs, out-of-scope domains, missing ACLs, cert/key mismatches, and Vault outages.

**Remember:** `pki/sign/<role>` lets **the application own the private key while Vault acts as the signing CA**. This separation pays off when paired with identity-scoped roles, output certificate verification, and separate lifecycle management for keys/certificates versus Vault tokens.
