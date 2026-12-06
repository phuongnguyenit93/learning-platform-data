# PKI secrets engine, CA, and certificate issuance role

## 1. Why do Java applications need Vault PKI?

When two Java services use HTTPS or mutual TLS (mTLS), each party needs an X.509 certificate and must verify the peer's identity. If certificates are issued manually, waiting for CSR signing, distributing files, and tracking expiration dates easily leads to outages or key exposure.

The **HashiCorp Vault PKI secrets engine** acts as a Certificate Authority (CA), automatically signing certificates according to predefined rules. **Spring Vault** lets Java applications call the PKI API through `VaultTemplate`/`VaultOperations` and `VaultPkiOperations`. The application authenticates to Vault with a workload identity (Kubernetes auth, AppRole, or another suitable mechanism), and Vault uses ACL policies to control access to the endpoints.

A successful certificate issuance must simultaneously satisfy **three layers**:

1. **PKI secrets engine and CA:** the engine is mounted at a specific path and has an active CA issuer.
2. **PKI role:** defines the allowed DNS/SAN names, certificate type, key usage, and validity periods.
3. **Vault authentication and ACL policy:** the workload token has permission to call the issuance endpoint for that role.

Lesson objectives: set up a Root CA → Intermediate CA in a lab, create a certificate issuance role for services, call the API from Spring Vault, distinguish issuing a certificate from signing a CSR, and operate the certificate replacement/revocation lifecycle.

> **Environment limitation:** The root CA creation commands below apply only to an isolated test Vault. In production, the root CA should be kept isolated/offline or managed by the organization's CA/HSM solution. Do not practice on a CA serving live production systems.

## 2. Root CA, Intermediate CA, issuer, and leaf certificate

~~~text
Root CA (trust anchor; public certificate resides in the truststore)
│  Root private key is strictly protected
└── SIGNS Intermediate CA certificate
    │  Intermediate private key is managed by Vault PKI
    ├── SIGNS TLS certificate for api.svc.example.test
    ├── SIGNS TLS certificate for worker.svc.example.test
    └── SIGNS other certificates allowed by the role
~~~

| Component | Meaning | Example |
| --- | --- | --- |
| **Root CA** | The root certificate authority; serves as the trust anchor of the verification system. | `Example Test Root CA`. |
| **Intermediate CA** | An intermediate CA whose certificate is signed by the root and usually signs leaf certificates directly. | `Example Test Intermediate CA`. |
| **Issuer** | A specific CA inside a PKI mount; a mount can have multiple issuers. | Default issuer in `pki_int/`. |
| **Leaf certificate** | Certificate for a service; contains public key, identity/SAN, validity period, and CA signature. | `api.svc.example.test`. |
| **Leaf private key** | Used to prove the service owns the TLS identity. | Stored in the application's keystore/HSM/memory. |
| **Certificate chain** | The leaf → intermediate → root chain used during trust verification. | Server sends leaf and intermediate; client trusts root. |
| **PKI role** | Set of issuance rules (DNS/SAN, TTL, issuer, key type, usage). | `service-tls`. |

TLS will reject a certificate even when it was genuinely signed by Vault if the peer **does not trust the root CA**, the intermediate CA is missing, the SAN does not match the endpoint, the certificate is expired, the usage is invalid, or revocation status checks fail.

**Root CA and intermediate CA are roles of the certificate/issuer**, not mount names. The PKI engine type is `pki` in both cases, whether the mount is named `pki_root` or `pki_int`. For production environments, using an intermediate CA to issue service certificates reduces the frequency of root private key usage and simplifies rotating a scoped CA.

## 3. Distinguishing mount path, role, issuer, and ACL

Suppose Vault has a PKI secrets engine at `pki_int/`, a role `service-tls`, and a workload `orders-app`:

| Concept | Sample value | Responsibility |
| --- | --- | --- |
| Secrets engine type | `pki` | Provides PKI APIs and X.509 certificates. |
| Mount path | `pki_int` | Locates the PKI instance in the Vault URL. |
| Issuer | Default issuer | The CA used to sign certificates, which can be specified by the role. |
| PKI role | `service-tls` | Defines which certificates are allowed to be issued. |
| Vault auth role | `orders-app` | Grants identity and token to the workload per auth method. |
| ACL policy | `orders-cert-issue` | Restricts which endpoints the token is allowed to call. |

An HTTP call `POST /v1/pki_int/issue/service-tls` means using the PKI mount `pki_int`, asking Vault to **generate a leaf private key and issue a certificate** according to the `service-tls` role. To call this API successfully, the workload needs a token with `update` capability on `pki_int/issue/service-tls`; the certificate request must still satisfy the constraints of the PKI role.

**A PKI role is not an auth role or an ACL policy.** Defining `allowed_domains` in a role does not automatically grant API access; attaching a policy to a token does not make the role allow issuing arbitrary domains.

## 4. Hands-on CA setup in a test Vault

Examples use the Vault CLI authenticated with a lab admin token. Commands are compatible with a Bash shell; CSR/PEM files created in the lab must be placed in an access-controlled location. The domain `example.test` is reserved for testing, not production DNS.

### 4.1. Create a test Root CA

~~~bash
vault secrets enable -path=pki_root pki
vault secrets tune -max-lease-ttl=87600h pki_root

# Lab only: the root private key is generated and stored internally in Vault.
vault write -field=certificate pki_root/root/generate/internal \
  common_name="Example Test Root CA" \
  issuer_name="example-test-root" \
  ttl=87600h > root_ca.pem
~~~

`pki_root/root/generate/internal` generates a self-signed root. The `internal` option keeps the CA's private key inside Vault. The root public certificate is used to configure the truststore in the test environment. Do not re-run root generation on a CA already trusted by applications: changing the trust anchor requires updating truststores and trust chains across participating parties.

### 4.2. Create an Intermediate CA and have the root sign it

~~~bash
vault secrets enable -path=pki_int pki
vault secrets tune -max-lease-ttl=43800h pki_int

# Vault generates the intermediate private key and returns a CSR.
vault write -field=csr pki_int/intermediate/generate/internal \
  common_name="Example Test Intermediate CA" \
  ttl=43800h > intermediate.csr

# Root CA signs the intermediate CSR.
vault write -field=certificate pki_root/root/sign-intermediate \
  csr=@intermediate.csr \
  format=pem_bundle \
  ttl=43800h > signed_intermediate.pem

# Import the signed certificate back into the intermediate mount.
vault write pki_int/intermediate/set-signed \
  certificate=@signed_intermediate.pem
~~~

There are three distinct actions: generating the intermediate private key/CSR, signing the CSR with the root, and installing the signed certificate. The intermediate private key never needs to leave Vault. In production, the root can be kept completely outside Vault, passing only the CSR and signed CA certificate through an approval workflow.

Vault supports multiple issuers within the same PKI mount; when operating multiple issuers, you must control default issuer and role configurations to prevent workloads from arbitrarily picking the wrong CA via endpoints that allow overriding the issuer. Never assume all certificates in the same mount are signed by the same issuer if configuration has changed.

### 4.3. URLs for clients to fetch CA and revocation status

~~~bash
# Replace pki.example.test with the appropriate endpoint for your environment.
vault write pki_int/config/urls \
  issuing_certificates="https://pki.example.test/v1/pki_int/ca" \
  crl_distribution_points="https://pki.example.test/v1/pki_int/crl"
~~~

These URLs are used for the certificate's AIA/CRL Distribution Points extensions. The verifying party must be able to reach those URLs if using that distribution mechanism; for clients on other hosts, `localhost` URLs are usually wrong. Depending on the Vault version and multi-issuer design, you may need issuer-specific endpoints, CRL, or OCSP configuration; test actual client behavior.

## 5. PKI role governs which certificates are issued

Create a role that only issues certificates for services under the `svc.example.test` domain:

~~~bash
vault write pki_int/roles/service-tls \
  allowed_domains="svc.example.test" \
  allow_subdomains=true \
  allow_bare_domains=false \
  allow_wildcard_certificates=false \
  ttl="12h" \
  max_ttl="24h" \
  server_flag=true \
  client_flag=false
~~~

| Field | Meaning |
| --- | --- |
| `allowed_domains` | Restricts the list of domain names allowed to be requested. |
| `allow_subdomains` | Allows issuing certificates for subdomains such as `api.svc.example.test`. |
| `allow_bare_domains` | Whether issuing a certificate for the exact name `svc.example.test` is allowed. |
| `allow_wildcard_certificates` | Whether issuing `*.svc.example.test` certificates is allowed. |
| `ttl` | Default validity period if the request does not specify one. |
| `max_ttl` | Maximum TTL defined by the role; also constrained by mount/CA. |
| `server_flag`, `client_flag` | Defines TLS server/client usage via Extended Key Usage. |

In this example, `api.svc.example.test` can be valid, while `admin.example.org` must be rejected. The role only issues for TLS servers; if **mTLS** is used, design a separate client certificate role with `client_flag` appropriately set. Scope roles along workload/DNS domain boundaries and usage permissions. Avoid enabling `allow_any_name=true` for regular applications or allowing wildcards without an explicit requirement.

Inspect the role and request a certificate from the Vault CLI:

~~~bash
vault read pki_int/roles/service-tls

vault write pki_int/issue/service-tls \
  common_name="api.svc.example.test" \
  ttl="6h"
~~~

When calling the `issue` endpoint, Vault typically returns `certificate`, `private_key`, `issuing_ca`, `ca_chain`, `serial_number`, and `expiration`. **The leaf private key is generated by Vault and returned to the application**; therefore, never log issue responses containing the private key into logs, chat, CI artifacts, or unprotected logging systems.

Test a request exceeding role boundaries in the lab:

~~~bash
vault write pki_int/issue/service-tls \
  common_name="admin.example.org" \
  ttl="6h"
# Expected: Vault rejects domains outside the role's scope.
~~~

In addition to DNS SANs, roles can also restrict IP SANs, URI SANs, key type, key size, wildcards, and issuer. Always bind constraints to the actual workload identity and avoid making a single role able to issue any identity to any service.

## 6. Policies attach to endpoints, not to CA names

Grant the runtime workload permission to **only request certificates** under the role:

~~~hcl
# orders-cert-issue.hcl
path "pki_int/issue/service-tls" {
  capabilities = ["update"]
}
~~~

If the workload generates its own private key and sends a CSR for Vault to sign, grant permission on the `sign` endpoint for that exact role:

~~~hcl
path "pki_int/sign/service-tls" {
  capabilities = ["update"]
}
~~~

The `update` capability permits calling the corresponding issuance endpoint. This permission must be granted via the workload's token after authentication, such as a Kubernetes/AppRole auth role per the organization's setup. The Java runtime token **does not need** permission to modify `pki_int/roles/...`, create root CAs, sign intermediates, or switch issuers.

Administrative operations such as `pki_int/root/...`, `pki_int/intermediate/...`, `pki_int/issuers/...`, `pki_int/roles/...`, and `pki_int/revoke` require separate permissions. Endpoints like `sign-verbatim` bypass normal role certificate constraints, carry high risk, and must not be granted to day-to-day applications.

**Principle:** policies restrict *who can call an endpoint*; roles restrict *which certificates can be issued*. For server-only requirements, only grant issue permission for the server role on the right domain; never grant wildcard permissions across the entire mount for convenience.

## 7. Calling PKI from Spring Vault

`VaultOperations` provides two ways to obtain `VaultPkiOperations`:

~~~java
VaultPkiOperations defaultPki = vaultOperations.opsForPki();
// Uses the default mount: pki/

VaultPkiOperations intermediate = vaultOperations.opsForPki("pki_int");
// Uses the mount: pki_int/
~~~

The `"pki_int"` argument is the **mount path**. Do not pass the role name `service-tls` or the endpoint `/v1/pki_int/issue/service-tls` into `opsForPki(path)`. The role name is passed separately when calling `issueCertificate` or `signCertificateRequest`.

Example Spring application that has already configured the `VaultOperations` bean with TLS, workload authentication, and policy as shown earlier:

~~~yaml
app:
  pki:
    mount: pki_int
    role: service-tls
~~~

~~~java
import java.security.KeyStore;
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultPkiOperations;
import org.springframework.vault.support.CertificateBundle;
import org.springframework.vault.support.VaultCertificateRequest;
import org.springframework.vault.support.VaultCertificateResponse;

@Service
public class ServiceCertificateIssuer {

    private final VaultPkiOperations pki;
    private final String roleName;

    public ServiceCertificateIssuer(
            VaultOperations vaultOperations,
            @Value("${app.pki.mount}") String mount,
            @Value("${app.pki.role}") String roleName) {
        this.pki = vaultOperations.opsForPki(mount);
        this.roleName = roleName;
    }

    public CertificateBundle issueServerCertificate(String dnsName) {
        VaultCertificateRequest request = VaultCertificateRequest.builder()
                .commonName(dnsName)
                .ttl(Duration.ofHours(6))
                .build();

        VaultCertificateResponse response =
                pki.issueCertificate(roleName, request);
        return response.getRequiredData();
    }

    public KeyStore createInMemoryKeyStore(String dnsName) {
        CertificateBundle bundle = issueServerCertificate(dnsName);
        return bundle.createKeyStore("service-key");
    }
}
~~~

`VaultCertificateRequest` supports properties such as `commonName`, `ttl`, `altNames`, and `withIpSubjectAltName`. Vault validates them against the role. `CertificateBundle` contains the certificate, serial number, CA certificate/chain, and private key issued by Vault, and can also build a Java `KeyStore`.

Creating a `KeyStore` **does not automatically install the certificate** into the HTTPS server/HTTP client. The application must supply an appropriate `KeyManager`/SSL context to the TLS stack (e.g., embedded web server, HTTP client, gRPC). Many TLS stacks only read the keystore at startup, so you need to test restart or hot reload when rotating certificates. Minimize writing private keys to the filesystem, and never expose private keys in exceptions, logs, or diagnostic endpoints.

### 7.1. How does issuing differ from signing a CSR?

| Method | Endpoint | Where the leaf private key is generated | What Vault returns |
| --- | --- | --- | --- |
| `issueCertificate` | `pki_int/issue/service-tls` | Vault generates the key and returns it to the caller. | Certificate, private key, chain, serial, expiration. |
| `signCertificateRequest` | `pki_int/sign/service-tls` | Workload/agent generates the private key where keys are managed and sends a CSR to Vault. | Signed certificate and CA info, **no leaf private key**. |

Java example when the application already has a PEM CSR (and keeps the corresponding private key in a secure location):

~~~java
import org.springframework.vault.support.VaultSignCertificateRequestResponse;

VaultCertificateRequest request =
        VaultCertificateRequest.builder()
                .commonName("api.svc.example.test")
                .ttl(Duration.ofHours(6))
                .build();

VaultSignCertificateRequestResponse signed =
        intermediate.signCertificateRequest("service-tls", csrPem, request);
~~~

This snippet assumes `intermediate` is a `VaultPkiOperations` for mount `pki_int` and `csrPem` holds a valid CSR. Submitting a CSR does not prove the service is authorized to receive the identity in the CSR: Vault auth, ACL, role, and SAN rules still govern signing. The `sign` flow fits scenarios where the private key must never leave the workload's keystore/HSM or Vault Agent.

## 8. Certificate expiration, renewal, revocation, and trust chain

An X.509 certificate has `NotBefore` and `NotAfter`. **A signed certificate does not extend its expiration date by renewing the Vault token.** To maintain TLS, issue a new certificate before the old one expires, update the key/certificate chain on the service, and verify connectivity.

~~~text
Workload logs into Vault → token has permission on pki_int/issue/service-tls
    ↓
Request leaf certificate (or sign CSR)
    ↓
Receive certificate + chain (+ private key when using issue)
    ↓
Load into TLS key manager / keystore, peer trusts root CA
    ↓
Monitor NotAfter, reissue before expiration
    ↓
Reload SSL context / safely restart, verify handshake
    ↓
Revoke old serial when needed and verify status distribution
~~~

Distinguish the different types of lifetimes:

- **Vault token TTL:** whether the token still has permission to call Vault; workload authentication needs an appropriate token refresh/renewal mechanism.
- **Certificate lifetime:** the X.509 certificate is valid until `NotAfter`; the certificate must be reissued and reloaded.
- **Vault lease:** a PKI response may carry a lease depending on configuration (e.g., `generate_lease`), but renewing the lease does not directly change the expiration date inside an already-signed X.509 certificate.
- **CA/issuer lifetime:** if an issuer expires or the CA changes, peers must have the appropriate trust chain and roles/issuers must be updated according to plan.

Vault Agent, cert-manager, a sidecar, or an application scheduler can be used for reissuance. Spring Vault provides the API calls; automatically reloading certificates into the TLS endpoint depends on the integration approach. Schedule replacement early enough to leave margin for Vault outages, retries, and multi-replica rollouts. Monitor the certificate *currently presented by the server*, rather than checking only a newly fetched certificate that has not yet been applied.

### 8.1. Revoking a certificate

When a private key is compromised or a service's access is revoked, an operator role can run:

~~~bash
vault write pki_int/revoke \
  serial_number="SERIAL_NUMBER_RETURNED_BY_VAULT"
~~~

From Spring Vault, `VaultPkiOperations.revoke(serialNumber)` performs the corresponding operation and requires appropriate Vault permissions:

~~~java
// Only invoke with an identity that has dedicated revoke permissions.
pki.revoke(serialNumber);
~~~

**Revocation does not mean every peer rejects the certificate immediately.** Peers must actually check CRL/OCSP according to configuration, which may be subject to caching or update delays. With short-TTL certificates, some architectures favor frequent reissuance, though compromised private key risks must still be managed.

## 9. Common implementation pitfalls

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| HTTP 403 `permission denied` | Token lacks `update` on `pki_int/issue/service-tls`; wrong identity/namespace. | Check auth role, token policies, and actual endpoint. |
| HTTP 404 / missing endpoint | Wrong mount in `opsForPki(path)`, PKI not enabled, or role does not exist. | Run `vault secrets list` and `vault read pki_int/roles/service-tls` with an appropriate inspection identity. |
| Disallowed CN/SAN error | Request is outside `allowed_domains` or violates wildcard, URI/IP SAN rules. | Compare request against role configuration; add constraints as needed. |
| TTL error | Requested TTL exceeds role/mount `max_ttl` or remaining CA validity. | Compare request TTL, role, mount, and issuer `NotAfter`. |
| Java `PKIX path building failed` | Truststore lacks a trusted CA or the certificate chain is missing/incorrect. | Verify installed root CA, intermediate chain, and the truststore the JVM actually uses. |
| `No subject alternative DNS name matching` | Certificate lacks a DNS SAN matching the target hostname. | Inspect DNS SAN/SNI and the endpoint being accessed. |
| TLS handshake fails despite valid chain | Wrong client/server EKU, private key mismatch with certificate, TLS stack not reloaded. | Verify key pair, role flags, SSL context, and currently presented certificate. |
| Revoked certificate still connects | Client does not check revocation status or CRL/OCSP cache is stale. | Check distribution URLs, reachability, and peer revocation policy. |

An HTTP status code alone is not enough to diagnose an issue; examine mount, role, policy, namespace, issuer state, and TLS errors together. Log operation type, error code, latency, expiration time, and correlation ID; **never log private keys, full certificate bundles, Vault tokens, or CSRs containing sensitive unpublished data**.

## 10. Integration testing practice

Run against an isolated test Vault, without using production tokens:

1. Create `pki_root` and `pki_int`, sign and install the intermediate CA; verify the chain to the root.
2. Create the `service-tls` role for the exact domain `svc.example.test` with TTL ≤ 24 hours.
3. Assign a policy allowing `update` on `pki_int/issue/service-tls` to the test workload.
4. Call `vaultOperations.opsForPki("pki_int")` and `issueCertificate` from Java with `api.svc.example.test`, TTL 6 hours.
5. Verify the bundle contains certificate, issuing CA, serial number, private key, and expiration date; confirm the leaf certificate has the expected SAN.
6. Load the certificate/chain into a test TLS server and the root CA into the client's truststore; verify a real HTTPS or mTLS handshake.
7. Attempt issuance for `admin.example.org` or a disallowed wildcard name; expect Vault to reject it.
8. Use a test token without issue permission; verify the 403 error is handled safely; configure a wrong mount to test path errors.
9. Reissue the certificate, update the SSL context/restart the endpoint, and verify the new certificate is presented without dropping connections.
10. Revoke a serial using a test admin token, observe CRL/OCSP behavior as designed, and verify logs contain no private keys.

Example assertions after calling the test Vault:

~~~java
CertificateBundle bundle =
        issuer.issueServerCertificate("api.svc.example.test");

assertNotNull(bundle.getX509Certificate());
assertNotNull(bundle.getX509IssuerCertificate());
assertNotNull(bundle.getPrivateKeySpec());
assertNotNull(bundle.getSerialNumber());

bundle.getX509Certificate().checkValidity();
~~~

`checkValidity()` only verifies the current validity window; it **does not** verify SAN/hostname, chain, CA signature, or revocation status. Integration tests must include PKIX validation and real TLS handshake checks. Mocking `VaultPkiOperations` only tests API call logic and does not prove that mount/role/ACL on Vault are configured properly.

## 11. Self-assessment questions

1. Why does production typically use an intermediate CA to issue leaf certificates instead of signing directly with the root CA?
2. At which step do `pki_int`, `service-tls`, issuer, and auth role differ?
3. Why does an `update` policy on the `issue` endpoint still not allow issuing a certificate for `admin.example.org`?
4. Compare `issueCertificate` and `signCertificateRequest` based on where the private key is generated and stored.
5. When Java reports `PKIX path building failed` even though Vault signed the certificate, what should you check?
6. Does renewing a Vault token automatically extend the X.509 certificate's `NotAfter`?
7. How do you ensure a service actually presents the new certificate after reissuance?
8. Why does revoking a serial not guarantee every TLS client rejects it immediately?

## References

- [Spring Vault — Vault Secrets Engines, PKI section](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [Spring Vault — VaultPkiOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultPkiOperations.html)
- [Spring Vault — VaultCertificateRequest API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultCertificateRequest.html)
- [HashiCorp Vault — PKI secrets engine](https://developer.hashicorp.com/vault/docs/secrets/pki)
- [HashiCorp Vault — Root CA quick start](https://developer.hashicorp.com/vault/docs/secrets/pki/quick-start-root-ca)
- [HashiCorp Vault — Intermediate CA quick start](https://developer.hashicorp.com/vault/docs/secrets/pki/quick-start-intermediate-ca)
- [HashiCorp Vault — PKI HTTP API, role and issue/sign](https://developer.hashicorp.com/vault/api-docs/secret/pki)
- [HashiCorp Vault — PKI security considerations](https://developer.hashicorp.com/vault/docs/secrets/pki/considerations)
