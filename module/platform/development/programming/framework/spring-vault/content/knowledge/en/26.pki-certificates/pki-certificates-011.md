# Boundaries Between CA Configuration, Roles, and Application Client Operations

## Objective and context

In the **Spring Vault** module, Java applications use `VaultTemplate` to access HashiCorp Vault, authenticate with a workload identity, and call only the paths allowed by Vault policies. With **PKI (Public Key Infrastructure)**, X.509 certificate issuance permissions require strict control: misconfiguration can allow one service to obtain a certificate impersonating another service.

This lesson belongs to the **PKI Certificates** chapter. Running scenario: workload `orders` needs a short-lived TLS certificate for `orders.svc.example.test`, issued by PKI mount `pki_int`. The PKI operations, IAM/Vault, and Java development teams all participate while holding distinct permissions.

After this lesson, you will be able to:

- Distinguish the boundaries of **CA/issuer**, **PKI role**, **Vault ACL policy**, and **runtime client**.
- Configure a sample role and least-privilege policy without granting CA admin permissions to the application.
- Use `VaultPkiOperations` in Spring Vault to `issue` or `sign` certificates and handle private keys safely.
- Design the TLS certificate lifecycle, diagnose auth/role/trust-chain failures, and run integration tests.

> `example.test` is a domain reserved for illustration; in deployment, replace it with actual DNS domains, Vault namespaces, CA settings, and trust chains.

## 1. Four scopes of responsibility

| Layer | Owner | What does it decide? | What can the Java application do? |
|---|---|---|---|
| **CA / issuer** | PKI operator | CA keys, root and intermediate, issuers, chain, CRL/OCSP, rotation | Receive and use CA-signed certificates; never administer the CA |
| **PKI role** | Role administrator | Allowed CN/SAN, DNS/IP/URI domains, EKU, key type, TTL, target issuer | Pick assigned role and submit requests meeting constraints |
| **Vault ACL and auth** | IAM/Vault team | Which workload can `update` a specific `issue` or `sign` endpoint | Authenticate via workload identity and call only granted APIs |
| **Application/TLS** | Application team | Where leaf private keys live, TLS setup, rotation, expiry monitoring | Request certificates and use them safely within role and policy limits |

Each layer answers a distinct question:

1. **Who is the CA authorized to sign for?** Ownership of CA keys must stay restricted to the PKI team. If a workload can read or modify CA keys, it can forge arbitrary identities.
2. **What attributes does the role allow on a certificate?** Role `orders-server` should only issue DNS names under `svc.example.test` with server TLS EKU. Calling the right API with an out-of-domain CN will still be rejected.
3. **Who does the ACL allow to call that API?** Workload `orders` having `update` on `pki_int/issue/orders-server` does not automatically grant access to `pki_int/issue/payments-server` or `pki_int/roles/orders-server`.
4. **How does the client consume the certificate?** Keep the private key confidential, validate the received certificate, install the TLS identity, and reissue before expiration.

```mermaid
flowchart LR
    A["PKI Team"] -->|CA, issuer, role| V["Vault PKI: pki_int"]
    I["IAM Team"] -->|Workload auth and policy| W["orders Application"]
    W -->|Login and obtain token| T["Scoped Token"]
    T -->|issue/orders-server| V
    V -->|leaf cert and private key| J["Spring Vault Client"]
    J -->|TLS/mTLS identity| P["Peer Application"]
```

### Vault token and X.509 certificate are two different credentials

A **Vault token** represents permission to call Vault APIs per policy, with its own TTL and session lifecycle. An **X.509 certificate** lets a TLS endpoint prove its identity to peers, with its own `NotBefore`/`NotAfter` validity. Token expiration does not automatically expire an already-issued X.509 certificate, nor does renewing a token extend the certificate's `NotAfter`. Applications must design certificate reissuance and replacement for TLS/mTLS separately.

## 2. CA/issuer scope: the PKI team's responsibility

A CA issues certificates by signing with its key. Standard operational models use a **separately protected root CA** and an **intermediate CA** loaded into Vault to sign service leaf certificates. Separating root/intermediate narrows blast radius and simplifies rotating the service-issuing CA.

Tasks reserved exclusively for PKI operators:

- Selecting root/intermediate architecture and CA key storage; managing key generation/import, CSRs, intermediate signing, default issuers, and key rotation.
- Provisioning the PKI mount, mount-level TTL limits, CA certificate distribution URLs, and CRL/OCSP endpoints; verifying reachability from where TLS peers run.
- Distributing trust anchors, managing revocation, distributing revocation status, and planning issuer transitions without breaking TLS.
- Managing audit events, privileged CA/issuer permissions, operational roles, and issued certificate lifecycles.

Example of mount initialization executed **only by an operator**:

```bash
vault secrets enable -path=pki_int pki
vault secrets tune -max-lease-ttl=43800h pki_int
```

These two commands **do not yet create a CA capable of signing certificates**. The operator must still generate/import the intermediate key and certificate, have the root CA sign the CSR (if the root lives outside Vault), import the signed intermediate, and verify the issuer. `43800h` is only an illustrative mount cap, not an appropriate lifetime for workload leaf certificates.

Once the CA/issuer is ready, the operator can configure distribution URLs (illustrative example):

```bash
vault write pki_int/config/urls \
  issuing_certificates="https://vault.example.test/v1/pki_int/ca" \
  crl_distribution_points="https://vault.example.test/v1/pki_int/crl"
```

The URLs must be genuinely reachable from wherever chain/revocation checks occur. Changing issuers or root CAs must be coordinated with truststores: certificates signed by a new CA are not automatically trusted by all clients.

| Example endpoint | Meaning | Appropriate actor |
|---|---|---|
| `pki_int/root/generate/...`, `pki_int/intermediate/generate/...` | Generate CA keys/CSRs | PKI operator |
| `pki_int/intermediate/set-signed`, `pki_int/config/issuers`, `pki_int/issuer/...` | Administer CA certificates and issuers | PKI operator |
| `pki_int/config/urls`, `pki_int/config/crl` | Administer CA and CRL paths | PKI operator |
| `pki_int/roles/orders-server` | Create or edit issuance rules | Role administrator |
| `pki_int/revoke`, `pki_int/tidy` | Revoke certificates and tidy PKI storage | Authorized lifecycle administrator |
| `pki_int/issue/orders-server` | Request a leaf certificate per role | Workload authorized via ACL |

Never grant permissions to change issuers, roots, intermediates, or roles to an application that merely needs a TLS certificate. Endpoints like `sign-verbatim` or those allowing issuer selection via path are also privileged and require separate review.

## 3. PKI role scope: permitted certificate contents

A PKI role is an **issuance rule template** enforced by Vault: CN/SAN, DNS/IP/URI names, TTL, key type, key usage, and issuer. **A role does not grant API access to a token**; API access lives in ACL policies.

Example creating a role for a **TLS server** once the mount/issuer is active:

```bash
vault write pki_int/roles/orders-server \
  allowed_domains="svc.example.test" \
  allow_subdomains=true \
  allow_bare_domains=false \
  allow_any_name=false \
  allow_localhost=false \
  allow_wildcard_certificates=false \
  allow_ip_sans=false \
  enforce_hostnames=true \
  server_flag=true \
  client_flag=false \
  ttl=12h \
  max_ttl=24h
```

This role permits requesting `orders.svc.example.test` while forbidding `admin.example.test`, bare domain `svc.example.test`, wildcard certificates, and IP SANs. `server_flag=true` / `client_flag=false` enforces server TLS usage; for mTLS clients, consider a separate role if different identities/EKUs are needed.

Actual certificate lifetime depends on the request, role `ttl`/`max_ttl`, mount limits, and CA/issuer lifetime. **Always read `NotAfter` from the received certificate**, rather than calculating expiry from the requested `ttl`. For services with special requirements, administrators must also review `key_usage`, `ext_key_usage`, `issuer_ref`, wildcard policy, SANs, and certificate storage flags.

An overly broad role, such as `allow_any_name=true`, can let a token calling just **one** issue endpoint obtain certificates impersonating other services. Treat role edits as audited administrative changes, never allowing applications to rewrite roles on startup.

## 4. Auth/ACL scope: who is allowed to request certificates?

The IAM/Vault team binds policies to **workload identities** through an approved auth method (Kubernetes Auth, AppRole, or an approved identity provider). For the `orders` app needing only `issue`, a least-privilege policy can be:

```hcl
path "pki_int/issue/orders-server" {
  capabilities = ["update"]
}
```

The policy allows only `POST /v1/pki_int/issue/orders-server`. It does not permit calling `pki_int/issue/payments-server`, modifying `pki_int/roles/orders-server`, administering issuers/CAs, or revoking via `pki_int/revoke`. If the app generates private keys and CSRs locally, you can grant `update` on `pki_int/sign/orders-server` as a separate permission after agreeing on key protection practices.

**Comparison example:** A workload with a valid token calling `/issue/orders-server` for `admin.example.test` is rejected by the role due to domain restrictions. The same workload requesting `orders.svc.example.test` from `/issue/payments-server` is rejected by the ACL because the path is unauthorized. Both independent conditions must pass for issuance to succeed.

Never grant `pki_int/*` to a workload that only issues certificates. Root or admin tokens are never a fix for application 403 errors; fix the auth/policy mapping to the proper scope.

## 5. Java client scope: requesting certificates via Spring Vault

Once operators create the CA/issuer/role and IAM binds the policy to the workload, the application client simply uses `VaultTemplate` or `VaultPkiOperations`. Spring Vault provides dedicated `issueCertificate` and `signCertificateRequest` APIs; configuring CAs, roles, or issuers belongs to separate administration.

### Issue flow: Vault generates the leaf certificate's private key

`POST /v1/pki_int/issue/orders-server` generates a **leaf keypair** and issues a certificate per role. Responses can include `certificate`, `private_key`, `issuing_ca`, `ca_chain`, and `serial_number`. In this flow, the new private key is generated and returned to the client; **Vault does not store leaf private keys for later retrieval**. Therefore, the application must protect the private key immediately upon receiving the response.

Java 17+ example with a `VaultTemplate` bean already configured for connectivity and auth:

```java
import java.security.KeyStore;
import java.security.cert.X509Certificate;
import java.time.Duration;
import java.time.Instant;
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultPkiOperations;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.CertificateBundle;
import org.springframework.vault.support.VaultCertificateRequest;
import org.springframework.vault.support.VaultCertificateResponse;

@Service
public class OrdersTlsIdentityProvider {

    private static final String ROLE = "orders-server";
    private static final String DNS_NAME = "orders.svc.example.test";
    private final VaultPkiOperations pki;

    public OrdersTlsIdentityProvider(VaultTemplate vaultTemplate) {
        // pki_int has already been created and configured by the PKI team.
        this.pki = vaultTemplate.opsForPki("pki_int");
    }

    public record TlsIdentity(KeyStore keyStore,
                              String serialNumber,
                              Instant notAfter) {}

    public TlsIdentity issue() {
        VaultCertificateRequest request = VaultCertificateRequest.builder()
            .commonName(DNS_NAME)
            .altNames(List.of(DNS_NAME))
            .ttl(Duration.ofHours(12))
            .build();

        VaultCertificateResponse response =
            pki.issueCertificate(ROLE, request);
        CertificateBundle bundle = response.getRequiredData();
        X509Certificate certificate = bundle.getX509Certificate();

        // Use the expiration date on the actual received certificate.
        Instant notAfter = certificate.getNotAfter().toInstant();
        if (!notAfter.isAfter(Instant.now())) {
            throw new IllegalStateException("PKI certificate has expired");
        }

        // Pass identity only into trusted TLS configuration components.
        KeyStore keyStore = bundle.createKeyStore("orders-tls");
        return new TlsIdentity(
            keyStore, bundle.getSerialNumber(), notAfter);
    }
}
```

Key takeaways from the example:

1. `opsForPki("pki_int")` selects the PKI mount; it does not create a new mount.
2. `VaultCertificateRequest` specifies desired CN, SANs, and TTL; the role may reject requests exceeding limits.
3. `issueCertificate("orders-server", request)` is still subject to ACL checks for `VaultTemplate`'s active token.
4. `getRequiredData()` returns a `CertificateBundle` holding the certificate and private key. `createKeyStore` builds a Java `KeyStore` to supply to a TLS implementation.
5. `NotAfter` is read from the leaf certificate for rotation and alerting. `serialNumber` tracks issued certificates or supports revocation workflows.

The snippet above is an **identity provider component**; it does not automatically load `KeyStore` into an embedded server, database client, or HTTP client—that depends on the TLS stack and application lifecycle. Consumers must verify DNS/SAN, chain, EKU, and key correspondence. Never treat a certificate received from an endpoint as a substitute for **approved trust anchors** in a peer's truststore.

`CertificateBundle` holds a **sensitive private key**. Never log the response or serialize it to APIs, message queues, traces, or business records. If persisting to disk, restrict read permissions and prefer platform secret-management mechanisms; avoid unnecessary copies of the private key in memory.

### Sign flow: application keeps the private key, Vault only signs the CSR

With `POST /v1/pki_int/sign/orders-server`, the client generates its own private key and builds a **Certificate Signing Request (CSR)** containing the public key and requested identity. Vault inspects the CSR, enforces role constraints, and returns the signed certificate and chain; **the private key never passes through Vault**.

Spring Vault provides the matching API signature:

```java
// pki: VaultPkiOperations for mount pki_int.
// csrPem: CSR created and signed by the private key held in the workload/HSM.
var signed = pki.signCertificateRequest(
    "orders-server",
    csrPem,
    VaultCertificateRequest.create("orders.svc.example.test")
);
// Read certificate from signed and pair with the private key used to create the CSR.
```

This is an **integration snippet**: `pki` and `csrPem` are prepared beforehand by the key/CSR management layer. The application must validate the received certificate, confirm its public key matches the retained private key, and attach the proper chain in TLS.

| Criterion | `issue` | `sign` |
|---|---|---|
| Who creates the leaf private key? | Vault | Workload or HSM |
| Does Vault receive/handle the leaf private key? | Yes, Vault creates and returns the key to the client | No, receives CSR only |
| Client receives from Vault | Certificate, private key, CA chain | Certificate, CA chain |
| Required ACL | `update pki_int/issue/orders-server` | `update pki_int/sign/orders-server` |
| Primary risk | Private key leak via response, logs, or storage | Protecting client-side key and generating valid CSR identity |

Never switch to `sign-verbatim` just because a CSR request was rejected by a role. That endpoint can sign CSR fields without applying normal role constraints, so it is reserved solely for tightly controlled privileged actors.

### Revocation (`revoke`) is a separate permission from issuance

`VaultPkiOperations` includes `revoke(String serialNumber)` mapping to the PKI revocation API. However, client API support for revoke does not mean issuing workloads need `pki_int/revoke` permission. Separate revocation workflows into a lifecycle management service or operator role, especially for key compromise or early certificate invalidation.

## 6. After issuance: lifecycle, trust, and monitoring

For a certificate to work in TLS/mTLS, the application must install **the matching private key + certificate + chain**, and peers must trust the right CA. Schedule **reissuing a new certificate** well ahead of `NotAfter`, install the new TLS identity, and verify handshakes before retiring the old identity.

| Stage | PKI/operator | Java workload |
|---|---|---|
| Preparation | Valid intermediate/issuer, accurate role, ready chain/CRL URLs | Working auth and policy, valid requested DNS |
| Issuance | Monitor issue/sign activity, audit | Fetch certificate and private key via chosen method |
| TLS installation | Provide valid chain and trust anchor | Protect key, load TLS identity, test connectivity |
| Approaching expiry | Maintain PKI service and issuers | Mint new cert, swap identity, watch handshake errors |
| Issuer/root rotation | Distribute trust anchor, manage overlap phase | Update truststore before old CA loses trust |
| Leaf key compromise | Coordinate revocation and CRL/OCSP status | Stop using compromised key, issue/install new cert |

```mermaid
flowchart TD
    A["Workload authenticates to Vault"] --> B["issue or sign per role"]
    B --> C{"Valid certificate?"}
    C -->|Yes| D["Create or update TLS identity"]
    D --> E["Handshake and service checks"]
    E --> F["Monitor NotAfter; reissue before expiry"]
    F --> B
    C -->|No| G["Classify error; alert and bounded retry"]
    G --> H["Retain current identity if still valid"]
```

In mTLS, beyond its own local endpoint private key, the application must also verify the **peer's** certificate chain and presented identity. Never disable hostname verification or blindly trust an entire CA chain received from an unverified connection.

**Renewing a Vault token does not renew an X.509 certificate.** Clients must monitor token expiry, certificate expiry, and issuer expiry concurrently. In some setups PKI may use leases or custom metadata, yet X.509 `NotAfter` remains the authoritative basis for rotating installed TLS certificates.

Calling `issue` multiple times creates **multiple distinct certificates**. If a request times out after Vault already issued a certificate, uncontrolled retries can mint orphaned certificates the app never uses. Use bounded retries with backoff and jitter, reconcile installed identity state, and track serial/expiry; never treat `issue` as idempotent by CN.

For monitoring, track: issue/sign success and error counts by role/mount, 403/validation/5xx error rates, issuance latency, remaining time until `NotAfter`, successful TLS identity swaps, and handshake failures. Never log private keys, tokens, or full responses in logs/traces.

## 7. Classifying errors by boundary

| Symptom | First layer to inspect | Resolution |
|---|---|---|
| HTTP 403 on `issue` | Vault token / ACL | Check auth mapping and `update` permission on exact endpoint |
| CN/SAN outside `allowed_domains` rejected | Role | Fix request or ask role administrator to review constraints |
| Calling `sign` when token only has `issue` | ACL | Confirm if `sign` is truly needed and grant exact path permission |
| Missing role/issuer or CA not ready | PKI operator | Check mount, role, issuer, CA chain, and Vault state |
| Certificate issued yet peers reject trust | CA / truststore | Check CA chain, trust anchor, revocation, and issuer transitions |
| TLS hostname mismatch | DNS name in SAN / TLS | Request certificate with exact name and keep hostname verification |
| Certificate expired despite valid token | X.509 lifecycle | Fix reissuance and installation schedule based on `NotAfter` |
| Timeout/429/5xx | Vault/network infrastructure | Bounded backoff, monitor installed certificate, investigate prolonged outages |
| Need to revoke but hit 403 | Lifecycle admin permissions | Escalate to the authorized revocation workflow |

When Spring Vault throws `VaultException`, distinguish authentication failures, policy/role rejections, and connection errors. Never endlessly retry a forbidden CN/SAN request; never widen CA/role permissions to work around issuance errors. When unsure whether Vault processed an earlier request, record an unconfirmed state and inspect existing certificates before requesting more.

## 8. Integration testing

Run against a test/dev Vault and **test-only** CA; never use production root CAs or admin tokens.

| Scenario | Expected outcome |
|---|---|
| Workload `orders` calls `issue/orders-server` for `orders.svc.example.test` | Returns cert/key; valid `NotAfter` and name; TLS handshake succeeds |
| Same token requests `admin.example.test` via `orders-server` role | Rejected by **role** due to domain |
| Same token requests `orders.svc.example.test` via `payments-server` role | Rejected by **ACL** due to path |
| Same token writes `pki_int/roles/orders-server` | Rejected by **ACL**; role config unchanged |
| Same token calls `pki_int/sign/orders-server` with issue-only policy | Rejected by ACL |
| Requests wildcard/IP SAN forbidden by role | Rejected by role |
| Vault token expires | New Vault calls rejected; already-installed certificate keeps its own expiry |
| Certificate near `NotAfter` while Vault temporarily fails | Alerts and bounded retries; existing valid identity remains active |
| Issuer rotation in test environment | Distribute new trust anchor before dropping old CA; TLS stays up |
| Revocation by authorized admin identity | Revocation verifier reflects status per configuration |

**Analysis scenario:** Operations gives `orders` a policy `update pki_int/issue/*` and configures role `orders-server` with `allow_any_name=true`. The first risk is that the token can call **other roles**; the second risk is that **the `orders-server` role itself** permits requesting out-of-scope names. Both the ACL (scoped to exact endpoints) **and** the role's name restrictions must be tightened; fixing only one side leaves a gap on the other.

## 9. Responsibility checklist

1. **PKI operator:** root/intermediate/issuer and CA keys are controlled; chains, CRL/OCSP, TTL, and rotation are centrally operated.
2. **Role administrator:** roles restrict CN/SAN/domain/EKU/TTL and issuers, avoiding `allow_any_name`/wildcards/IP SANs unless needed.
3. **IAM/Vault administrator:** workloads have dedicated auth and narrow policies per `issue/<role>` or `sign/<role>`; never grant CA, role, or revoke rights by default.
4. **Java application:** calls `VaultPkiOperations`, protects private keys, validates certificate/`NotAfter`, installs TLS identities, monitors, and reissues ahead of expiry.
5. **TLS verifier:** uses CAs approved through trusted channels and validates chains, hostnames, lifetimes, and revocation per operational requirements.

The CA defines **signing authority**, the role defines **which certificates can be issued**, the ACL defines **which workloads can request them**, and the Java client is responsible for **consuming and rotating certificates securely**.

## Official references

1. [HashiCorp Vault — PKI secrets engine](https://developer.hashicorp.com/vault/docs/secrets/pki): overview of PKI and short-lived X.509 certificates.
2. [HashiCorp Vault — Set up and use the PKI secrets engine](https://developer.hashicorp.com/vault/docs/secrets/pki/setup): configuring mounts, CAs, roles, and issuance.
3. [HashiCorp Vault — PKI HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/pki): `issue`, `sign`, `revoke`, roles, issuers, and admin endpoints.
4. [HashiCorp Vault — PKI considerations](https://developer.hashicorp.com/vault/docs/secrets/pki/considerations): boundaries of CAs, roles, ACLs, rotation, and security.
5. [Spring Vault — PKI secrets engine support](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html): `opsForPki`, `VaultCertificateRequest`, and `CertificateBundle` examples.
6. [Spring Vault — VaultPkiOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultPkiOperations.html): `issueCertificate`, `signCertificateRequest`, `revoke`, and CA/CRL read APIs.
