# Storage, encryption at rest, and TLS connections in HashiCorp Vault

When a Java application using **Spring Vault** accesses a secret, at least two distinct security requirements apply: data must be **protected when Vault writes it to storage**, and the transport channel between the application and Vault must be **protected with TLS**. Vault also needs **seal/unseal** to control unlocking its data store, plus a reliable storage backend to guarantee durability. These mechanisms work together without replacing one another.

For example, Vault stores an application's credentials in KV v2 at `apps/kv/`. KV data is encrypted by Vault before being written to the backend; the Spring Vault application connects to `https://vault.example.internal:8200` and verifies the server's certificate; finally, Vault checks the token and policies before allowing reads. If the TLS certificate is invalid, the application fails **before even reaching token authentication**. If Vault is sealed, the data store remains safely encrypted, yet the server cannot serve most secrets APIs.

This lesson belongs to **Vault Foundations**, laying the groundwork for upcoming sections on `VaultTemplate`, workload authentication, KV secrets, token and lease lifecycles, Transit encryption, PKI, error handling, observability, and integration testing.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish **physical storage backend**, **secrets engine logical mount path**, and **HTTP API address**.
2. Explain how the **encryption barrier** protects data at rest and how it relates to **seal/unseal**.
3. Compare at a high level **Integrated Storage (Raft)** with external storage backends such as Consul, along with HA, backup, and recovery requirements.
4. Explain **TLS**, certificate chains, CAs, SANs, truststores, and hostname verification when Java connects to Vault.
5. Configure HTTPS and proper trust for Spring Vault without disabling certificate verification to work around connection errors.
6. Identify storage, seal, network/TLS, token/policy, and API path errors from real symptoms.
7. Design a Vault lab test that verifies encryption at rest, TLS, and workload-scoped authorization together.

## 2. Three layers to separate: storage, encryption barrier, and TLS

```mermaid
flowchart LR
    A["Java application\nSpring Vault / VaultTemplate"] -->|"HTTPS / TLS"| B["Vault API listener\nToken auth + ACL"]
    B --> C["Secrets engine\nKV, Transit, PKI, Database"]
    C --> D["Encryption barrier\nEncrypts data before storage"]
    D --> E["Storage backend\nRaft / Consul / supported backend"]
    F["Seal / unseal\nProtects key material"] --> D
```

| Layer | Responsibility | What it does not solve by itself |
|---|---|---|
| **Storage backend** | Persists Vault data and state; may support HA depending on backend | Does not decide which tokens can read secrets |
| **Encryption barrier** | Encrypts Vault data before writing to backend and decrypts when authorized | Does not protect HTTP transport without TLS |
| **Seal/unseal** | Controls Vault's ability to use key material to open the barrier | Does not replace policies or transport encryption |
| **TLS transport** | Secures and authenticates connections between TLS-configured components | Does not encrypt data once written to disk |
| **Authentication + ACL** | Verifies workload/token and permissions on API paths | Does not replace TLS, backups, or storage protection |

Watch the terminology: **storage path** (such as `/var/lib/vault/raft`) is a directory on the host running Vault; **secrets mount path** (such as `apps/kv/`) is a logical API prefix for a secrets engine. These two paths live at **two different layers** and are never interchangeable.

## 3. What does a storage backend store and how is it chosen?

Vault needs a **storage backend** to persist system state and data. Depending on the secrets engines and configuration, stored data may include mount configs, policies, token/lease records, KV secrets, metadata, and other internal state. Not every dynamic secret is stored as a full copy of the target system: for example, the Database engine issues credentials by connecting to an external database.

Common deployment options:

| Backend / deployment style | Characteristics | Operational considerations |
|---|---|---|
| **Integrated Storage (Raft)** | Vault manages data itself via Raft across configured nodes; can provide HA with proper topology | Quorum, disk capacity, snapshot backups, recovery, scaling, and node upgrades |
| **Consul storage** | Vault stores data in an independent Consul cluster | Operating Consul as well, securing links, and HA for both systems |
| **File storage** | Filesystem-based backend suited to simple cases or labs within its limits | Never treat a single-node/file setup as a production HA solution |
| **Other backends supported by your Vault release** | Varies by release and documented support matrix | Check HA support, consistency, durability, backups, and migrations |

**Integrated Storage (Raft)** is a popular choice for building Vault clusters because it avoids running a separate Consul cluster for storage. However, picking Raft does not make a single node HA by itself: the system must have proper **topology, quorum, networking, and recovery mechanisms**. In a single-node lab setup, a disk or host failure still takes the service down.

Storage backends and secrets engines are independent concepts:

```text
Vault API:
  apps/kv/               -> KV v2 secrets engine
  crypto/                -> Transit secrets engine
  certs/                 -> PKI secrets engine

Vault physical storage:
  /var/lib/vault/raft/    -> data stored by the Raft backend on a node
```

You can have multiple KV mounts in one Vault cluster sharing the same storage backend. Vault itself isolates data via internal structures; applications must never read or write storage directories directly instead of calling the API.

## 4. Example Vault configuration with Integrated Storage and TLS

The following HCL example illustrates **a single-node lab Vault** using Integrated Storage on Linux and TLS on the API listener:

```hcl
ui = true

api_addr     = "https://vault-1.example.internal:8200"
cluster_addr = "https://vault-1.example.internal:8201"

storage "raft" {
  path    = "/var/lib/vault/raft"
  node_id = "vault-1"
}

listener "tcp" {
  address         = "0.0.0.0:8200"
  cluster_address = "0.0.0.0:8201"

  tls_cert_file   = "/etc/vault/tls/server-chain.pem"
  tls_key_file    = "/etc/vault/tls/server-key.pem"
  tls_min_version = "tls12"
}
```

Meaning of each component:

- `storage "raft"` selects the **physical storage backend** and data directory. The path must grant appropriate filesystem permissions to the Vault process and sit on a volume meeting durability requirements.
- `node_id` identifies the Raft node; multi-node deployments need unique IDs and proper cluster join procedures.
- `listener "tcp"` declares the API and cluster listener addresses. Certificate and private key files enable TLS on Vault's listener; private key read permissions must be tightly restricted.
- `api_addr` is the address Vault advertises to clients/redirects; `cluster_addr` handles cluster communication. Values must align with real DNS, routing, topology, and HA behavior.
- `tls_min_version = "tls12"` sets the minimum TLS version in this example; organizational policies may require stricter versions/ciphers depending on release and client support.

This example is **not yet a complete production configuration**: a multi-node Raft cluster typically requires join/discovery settings, sufficient quorum, load balancing, a seal provider, network controls, backups, auditing, and monitoring. Verify configuration choices against your deployed Vault release.

### The storage directory must be protected

The OS account running Vault should have only the permissions required on the storage directory and TLS key files. Avoid placing private keys in repositories, public container images, or world-readable directories. Protect volumes with OS access controls, disk encryption where needed, proper backups, and least-privilege operational access.

The path `/var/lib/vault/raft` in the example is a **filesystem path**, not a path for `vault kv get` or `VaultTemplate.read(...)`.

## 5. How does the encryption barrier protect data at rest?

Vault includes an internal encryption layer called the **encryption barrier**. When a secrets engine or core component persists protected data, Vault encrypts it **before writing to the storage backend**. On read, Vault retrieves the ciphertext from the backend and decrypts it inside the server once the barrier is open and the request is authorized.

```mermaid
sequenceDiagram
    participant App as Spring Vault
    participant API as Vault API/Auth/ACL
    participant Barrier as Encryption barrier
    participant Store as Storage backend
    App->>API: Write secret via API (HTTPS)
    API->>API: Verify token and policy
    API->>Barrier: Data to persist
    Barrier->>Store: Ciphertext per Vault mechanics
    App->>API: Read secret via API (HTTPS)
    API->>API: Verify token and policy
    API->>Store: Request data
    Store-->>Barrier: Encrypted data
    Barrier-->>API: Data decrypted inside Vault
    API-->>App: Return authorized data over TLS
```

The main benefit is reducing plaintext exposure from storage copies, disks, or backend storage systems if those layers are accessed on their own. However, this is **not a claim that every byte in every log, backup, snapshot, metadata structure, or external system is encrypted identically by Vault**.

Specifically:

1. **Vault does not re-encrypt plaintext already received by applications** in heap memory, logs, crash dumps, or application caches.
2. **Audit logs** have their own sensitive-data handling mechanisms and can still expose useful metadata to attackers; protect read access, storage locations, and retention.
3. **Dynamic secrets** are used in external systems such as databases; the state and data of those databases must be protected by their own security controls.
4. **Encrypted storage does not make an unsealed server immune to attacks.** A compromised Vault process or an over-privileged token still poses severe risk.
5. **Backups/snapshots remain sensitive** even though data inside is encrypted; control access, integrity, key material, and recovery procedures.

### Does Vault encryption replace full-disk encryption?

Not entirely. The encryption barrier protects Vault data using Vault's internal cryptography, while **full-disk encryption** protects at the device/storage layer. Disk encryption helps mitigate physical device or volume theft without replacing the barrier; conversely, the barrier does not replace filesystem controls, TLS key protection, backups, or host hardening.

A secure architecture typically applies **defense in depth**: Vault's barrier, disk encryption where appropriate, TLS, host/storage access controls, Vault authorization policies, and tested backup/recovery procedures.

## 6. How does seal/unseal relate to encryption at rest?

When Vault is **sealed**, Vault cannot use the key material needed to open the encryption barrier and serve most secrets APIs. After **unsealing**, Vault can decrypt data needed for valid requests. Seal/unseal neither toggles TLS nor deletes data.

Two typical operational models exist:

| Model | Barrier unlocking step | What must be protected |
|---|---|---|
| **Shamir seal (manual unseal)** | Reach threshold of valid unseal key shares | Share distribution/custody, quorum, initial root token, recovery process |
| **Auto-unseal via KMS/HSM** | Vault delegates barrier key unwrapping to configured seal provider | KMS/HSM access permissions, seal provider keys, network, and recovery plan |

With auto-unseal, **recovery keys do not replace the KMS/HSM for routine unsealing**. Protecting the storage backend alone is therefore insufficient: if access to the seal provider is lost or required key material cannot be recovered, encrypted data can become inaccessible even when disks are intact.

```text
Durable storage + encrypted data
                   |
                   +--> Valid seal provider / quorum?
                              |
                             Yes --> Vault unsealed --> handle auth/ACL/API
                             No  --> Vault sealed --> cannot read secrets yet
```

**Initialize** applies only to fresh, uninitialized Vault storage. Restarting an initialized but sealed node is never a reason to re-run `vault operator init`; use the unseal and recovery workflow appropriate for your deployment.

## 7. Integrated Storage, HA, snapshots, and recovery

Raft maintains data by consensus across a properly configured Vault cluster. When a node fails, availability still depends on remaining healthy nodes, quorum, leadership, networking, and deployment constraints. Never assume having three nodes guarantees survival under every network partition or disk loss scenario.

### Raft snapshots

Vault supports snapshot operations for Integrated Storage. In a **lab or environment with approved backup privileges**, snapshots can be saved with:

```bash
# Run only on Integrated Storage (Raft) with appropriate permissions.
# Output path must be a protected backup location.
vault operator raft snapshot save /secure-backups/vault-lab.snap
```

Snapshots support Raft data backup/restore workflows, yet:

- Protect snapshot files as **sensitive security assets**, even though Vault data inside is encrypted.
- Maintain access to **appropriate seal provider/unseal or recovery material**, depending on your recovery plan.
- Test restores according to your Vault release's runbook rather than just checking that a file exists.
- Restoring a snapshot alters or replaces Vault data state and must be treated as a high-risk operation; never practice restores on a shared cluster.
- A Raft snapshot **does not equal** an independent backup of every external database or cloud service connected to secrets engines.

For Consul or other backends, follow the backup procedures supported by both the backend and Vault documentation. Simply copying a live data directory or arbitrary Raft files is not a guaranteed recoverable backup.

### Availability and recoverability are two different problems

**HA** keeps the service running across certain node failures; **backup/restore** addresses lost or corrupted data; **DR** covers region outages, seal-provider outages, and tested recovery procedures. A Raft cluster with quorum still needs backups. A valid backup does not keep applications running while TLS or the entire endpoint is unreachable.

## 8. How does TLS protect Spring Vault connections?

**TLS (Transport Layer Security)** protects data in transit and lets clients authenticate the server they connect to. When a Java application calls Vault over HTTPS, the client completes the TLS handshake and validates the server certificate **before sending application HTTP data**.

```mermaid
sequenceDiagram
    participant Java as Java / Spring Vault
    participant Vault as Vault HTTPS listener
    Java->>Vault: TLS connection to vault.example.internal:8200
    Vault-->>Java: Server certificate and certificate chain
    Java->>Java: Verify CA/trust chain, SAN, validity, TLS rules
    alt TLS verification succeeds
        Java->>Vault: HTTP request with Vault token over TLS
        Vault-->>Java: HTTP response over TLS
    else TLS verification fails
        Java--xVault: Abort handshake; secrets API not called
    end
```

What must be verified on the certificate:

1. **CA and chain:** the server certificate chains to a CA trusted by the client; the server presents intermediate chains as needed.
2. **Hostname/SAN:** the DNS name or IP in the URL must match the certificate's Subject Alternative Name. A certificate for `vault-1.internal` does not validate when a client calls `vault.company.example`.
3. **Validity period:** the certificate and all chain links must be within their validity dates as checked by the client.
4. **Algorithms/protocols:** client and server must agree on compatible TLS versions, ciphers, and security parameters.
5. **Private key:** the server's private key must be protected; a public certificate chain **never** substitutes for a private key.

**TLS and Vault tokens serve separate roles:** TLS authenticates the endpoint and secures the transport channel; the Vault token authenticates the API session; ACL policies decide whether the request may read the secret. A successful TLS handshake **does not** imply a valid token or read permission.

### Public CAs, internal CAs, and the Java truststore

If Vault's certificate is issued by a CA already in the **JVM truststore**, Java normally verifies it without extra CA setup. If your organization uses a **private CA**, the Java runtime must be supplied the corresponding trust anchor via a truststore or an HTTP client configured with appropriate trust.

**Never alter a truststore to skip hostname verification.** Importing the right CA lets the client trust the issuing chain, while the hostname in the URL must still match the certificate's SAN.

## 9. TLS at load balancers and node-to-node communication

In an HA architecture, the connection path can have multiple segments:

```text
Java / Spring Vault
    |
    | HTTPS, verifies certificate for the target address
    v
Load balancer / reverse proxy (if present)
    |
    | TLS to Vault listener if proxy terminates TLS in front
    v
Vault API listener (typically port 8200)
    |
    +--> Vault cluster communication (typically port 8201, internal TLS mechanics)
    +--> External storage backend (if used)
    +--> Database / KMS / cloud APIs per separate configuration
```

If a load balancer **terminates TLS**, the segment from the proxy to Vault is **a separate connection** that must also be secured and authenticated properly. Seeing an HTTPS URL between Java and the load balancer does not prove proxy-to-Vault traffic is encrypted. In sensitive environments, prefer end-to-end TLS or controlled re-encryption.

**Ports 8200 and 8201 are not the same channel:** the Vault API listener and cluster listener serve distinct purposes. Node-to-node traffic uses internal authentication/encryption mechanics depending on release and configuration; never treat the HTTPS API listener certificate as sole proof for all cluster links.

Likewise, enabling TLS on the Vault API does not automatically enable TLS for Vault's connections to **Consul, Databases, HSMs, KMS, or external services**. Each link has its own trust configuration, authentication, network policy, and requirements.

## 10. Configuring the CLI to access Vault over HTTPS

Example for a Bash shell on a machine with the Vault CLI:

```bash
export VAULT_ADDR="https://vault.example.internal:8200"
export VAULT_CACERT="/etc/company/certs/company-root-ca.pem"

# Check Vault endpoint, seal status, and HA state.
vault status

# Check HTTP health; standby status may not be 200.
curl --silent --show-error --include \
  --cacert "$VAULT_CACERT" \
  "$VAULT_ADDR/v1/sys/health"
```

On Windows PowerShell, the equivalent values can be set:

```powershell
$env:VAULT_ADDR = "https://vault.example.internal:8200"
$env:VAULT_CACERT = "C:\certs\company-root-ca.pem"
vault status
```

`VAULT_CACERT` is used by the Vault CLI to verify the server certificate. It is the **CA certificate file to trust**, not Vault's private key and not a Vault token.

In environments using only default CAs already trusted by the CLI, `VAULT_CACERT` may not be needed. When using a private CA, configure the proper certificate chain instead of setting `VAULT_SKIP_VERIFY` or running `curl -k` to bypass checks. Disabling TLS verification leaves clients vulnerable to server impersonation and man-in-the-middle attacks.

### Health endpoints alone cannot prove secret access works

`GET /v1/sys/health` typically returns `200` when active/unsealed, `429` when standby, `501` when uninitialized, or `503` when sealed by default, with additional codes depending on HA mode/edition. This reflects **Vault server health**, not whether a workload token holds `read` capability on a specific KV secret.

An end-to-end verification must pass through HTTPS, workload authentication, and the secrets engine API with appropriate permissions.

## 11. Spring Vault: HTTPS endpoints, JVM trust, and VaultTemplate

Spring Vault provides `VaultTemplate` to call Vault APIs. The client needs to know:

- **Vault endpoint**: base URL, e.g., `https://vault.example.internal:8200`, **without adding `/v1/`** to the base URL.
- **Authentication mechanism**: Kubernetes/AppRole/JWT or suitable workload method to receive a Vault token; a lab may use a pre-issued test token.
- **TLS trust**: the JVM or HTTP client must trust the proper CA and verify the hostname.
- **Mount and secret path**: e.g., KV v2 at `apps/kv`, key `catalog/config`; never mix storage filesystem paths into API calls.

### 11.1. Sample Java configuration for a lab

This example uses a pre-existing token **solely to illustrate declaring an HTTPS endpoint**. In production, use workload-based authentication, least-privilege policies, and proper session/token lifecycle management.

```java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class LabVaultClientConfig extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(
                URI.create("https://vault.example.internal:8200"));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        String token = System.getenv("VAULT_TOKEN");
        if (token == null || token.isBlank()) {
            throw new IllegalStateException("Missing VAULT_TOKEN in lab");
        }
        return new TokenAuthentication(token);
    }
}
```

In this example, `VaultEndpoint` uses HTTPS while `TokenAuthentication` simply provides the session credential. **Never place root tokens or production tokens in source code or committed config files.** Details may need adjustment for the specific Spring Vault version used by your project.

### 11.2. Reading KV v2 with VaultTemplate

Once `VaultTemplate` is configured with the right endpoint, TLS, and auth:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class CatalogSecretReader {

    private final VaultKeyValueOperations kv;

    public CatalogSecretReader(VaultTemplate vaultTemplate) {
        this.kv = vaultTemplate.opsForKeyValue("apps/kv", KeyValueBackend.KV_2);
    }

    public String readUsername() {
        VaultResponse response = kv.get("catalog/config");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault secret not found");
        }
        Object value = response.getData().get("username");
        if (!(value instanceof String)) {
            throw new IllegalStateException("Secret is missing a valid username");
        }
        return (String) value;
    }
}
```

Spring Vault handles the KV v2 endpoint's `data/` segment, so `kv.get(...)` takes only the secret's **relative path**. `VaultTemplate` never reads `/var/lib/vault/raft` directly; it always calls the **Vault API**. The workload token needs a policy covering `apps/kv/data/catalog/config`.

### 11.3. Internal CAs and the JVM truststore

If a private CA is not yet in Java's default trust system, create a dedicated truststore to deploy with the application:

```bash
# Run in a certificate/truststore staging environment with appropriate privileges.
# The command prompts for confirmation and a truststore password.
keytool -importcert \
  -alias company-vault-ca \
  -file company-root-ca.pem \
  -keystore vault-truststore.p12 \
  -storetype PKCS12
```

Then configure the JVM to use the truststore via an appropriate deployment mechanism, for example:

```text
-Djavax.net.ssl.trustStore=/etc/company/vault-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
```

For password-protected truststores, manage the password using your runtime/deployment's secret protection mechanisms; avoid putting passwords in source code, command history, or logs. Some HTTP clients may require explicit SSL configuration, so verify Spring Vault actually uses the intended trust settings. **Changing the global default truststore can affect other HTTPS clients in the same JVM**; if the application connects to multiple CAs or needs separate trust boundaries, consider a dedicated SSL context for the Vault client.

Never import arbitrary self-signed server certificates into a global truststore without governance; use proper CAs/chains and controlled issuance and rotation processes.

## 12. Distinguishing TLS errors from Vault API errors

| Symptom | Likely error layer | Sensible resolution |
|---|---|---|
| Java reports `PKIX path building failed` or `unable to find valid certification path` | JVM does not trust server CA/chain | Check CA, chain, JVM truststore, or HTTP client SSL context |
| Reports `No subject alternative DNS name matching ...` | URL hostname does not match SAN | Use the matching DNS name or reissue certificate with proper SAN |
| `certificate has expired` | Expired certificate or clock skew | Check cert rotation schedule, chain, and system clock |
| TLS handshake failure | Incompatible protocol/ciphers or mTLS issue | Check TLS versions, ciphers, and client certificate requirements |
| `connection refused`, timeout | Server, network, listener, DNS, or load balancer | Check port 8200, routing, firewalls, and node health |
| Vault health returns `503` sealed | Vault security barrier is closed | Check seal/unseal and KMS/HSM; do not alter CAs or policies to fix this |
| Login/KV returns `403` after TLS succeeds | Token, auth role, policy, or path permissions | Check auth and `vault token capabilities` with workload token |
| KV v2 returns `404` | Wrong mount/key, KV v1/v2 API mismatch, or missing secret | Check `vault secrets list -detailed` and `data/` |
| HTTPS in front of load balancer, but backend is unencrypted | TLS terminates at one hop only | Check TLS/re-encryption from proxy to Vault and to external storage/backends |

**Diagnostic sequence should move from outside inward:**

1. Are DNS/routing and the Vault server port reachable?
2. Does the TLS handshake validate CA, SAN, validity window, and protocol?
3. Is Vault initialized, unsealed, and is an HA node able to serve requests?
4. Has the workload logged in and is its token still valid?
5. Does the token hold capabilities on the engine's **actual API path**?
6. Do the secret, engine, namespace, and backend data exist in the right place?

A TLS failure occurring before the server processes the HTTP request usually produces no `403` or `404` from a secrets engine. Conversely, once an HTTP status arrives from Vault, TLS has typically succeeded while subsequent logical layers may still reject the request.

## 13. Monitoring and integration testing

A system using Spring Vault should observe **independent** signals:

- **Storage**: I/O latency, disk capacity, Raft/quorum or external backend health, backups, and restore drills.
- **Seal/HA**: initialized/sealed/unsealed state, active/standby status, unseal duration, or KMS/HSM failures.
- **TLS**: certificate expiration, handshake failures, chain/SAN issues, CA updates, and TLS key rotations.
- **Auth/ACL**: login failure rate, token expirations/revocations, `403` counts by API path and role.
- **Secrets lifecycle**: KV read failures, dynamic credential issuance, lease renewals/revocations, Transit/PKI, and backend-dependent errors.

Never collect plaintext secrets, Vault tokens, client private keys, unseal shares, or full `VaultResponse` payloads for observability. Audits and applications should log necessary fields under redaction policies with restricted access and bounded retention.

### A small test matrix

| Scenario | Condition | Expected result |
|---|---|---|
| Valid HTTPS | Valid DNS/CA/chain, Vault unsealed | TLS handshake succeeds; health API responds |
| Untrusted CA | Client truststore missing the required CA | Handshake fails; do not attempt to bypass verification |
| SAN mismatch with URL | Client calls hostname absent from cert SAN | Handshake/hostname verification fails |
| Vault sealed | TLS still connects, barrier is closed | Health may report sealed; secrets APIs do not serve normally |
| Under-privileged token | Vault/TLS healthy, policy omits `read` | KV read rejected; TLS remains valid |
| Correct KV v2 path | Token has `read` on `apps/kv/data/catalog/config` | Spring Vault `get("catalog/config")` reads sample data |
| Raft node loses quorum | Controlled simulation in an HA lab | Observe serving state per topology; do not extrapolate from one node |
| Valid certificate rotation | Client trusts new chain and SAN matches | Reconnection succeeds without disabling TLS verification |

Test against an independent Vault lab or suitable test infrastructure. Tests should never automatically seal Vault or stop Raft nodes in shared environments.

## 14. Practice in a Vault lab

**Prerequisites:** A TLS-enabled Vault lab, permission to inspect status, a KV v2 mount `lab/kv/` (or permission to create it), and a token holding only the permissions needed for the sample secret. You may use a test certificate from a lab CA; never use an untrusted self-signed cert and disable TLS verification.

### Part A — Verify HTTPS connectivity

1. Set `VAULT_ADDR` to a hostname present in the Vault server certificate's SAN.
2. For a private CA, configure `VAULT_CACERT` or `--cacert` for the CLI/`curl`.
3. Run `vault status` and `curl --cacert ... "$VAULT_ADDR/v1/sys/health"`.
4. Record hostname, issuer, certificate validity dates, and health code; **never capture token/private key details**.
5. In the lab, try calling with a hostname absent from the SAN or a truststore missing the CA; describe the TLS error. Restore the working configuration.

### Part B — Distinguish storage paths from secrets paths

1. Check which filesystem path operators configured for Raft (if using Raft); never read or write storage files directly.
2. Use the CLI to inspect secrets engines:

```bash
vault secrets list -detailed

# Enable the mount only if lab/kv does not exist yet and creation is permitted.
vault secrets enable -path=lab/kv -version=2 kv

# Dummy data to test the API.
vault kv put -mount=lab/kv demo/service username=lab-user
vault kv get -mount=lab/kv demo/service
```

3. Identify mount path `lab/kv`, relative path `demo/service`, API path `lab/kv/data/demo/service`, and the storage path as **four distinct concepts**.
4. Write a read-only policy for `lab/kv/data/demo/service`; test with a least-privilege lab token.

### Part C — Java and Spring Vault

1. Configure `VaultEndpoint` pointing to the lab's `https://...` URL, with an appropriate JVM truststore or SSL context.
2. Use `ClientAuthentication` matching the lab's auth method, then call `VaultTemplate.opsForKeyValue("lab/kv", KeyValueBackend.KV_2).get("demo/service")`.
3. Verify a token with `read` on the right API path succeeds, while a token lacking permission is denied despite a valid TLS handshake.
4. Remove the trust anchor in a **dedicated lab client**, confirm connection fails before reading the secret, and then restore trust.
5. Verify application logs contain no tokens, CA private keys, plaintext secrets, or full response bodies.

### Part D — Backups and recovery risks

If the lab uses Integrated Storage, describe how to save a Raft snapshot to a secure location and how to control permissions, integrity, and seal-provider/key recovery plans. **Never restore into a shared running cluster.** If the lab uses Consul, identify why that backend needs its own backup procedure and separate restore testing.

### Self-check questions

1. **Does TLS replace Vault's encryption barrier?** No. TLS protects data in transit; the barrier protects Vault data written to the backend.
2. **Is `/var/lib/vault/raft` used in `VaultTemplate.read(...)`?** No. That is a storage path on the Vault host.
3. **If Vault is sealed yet storage still holds data, does the secret read API work?** No. The barrier is not open.
4. **If the right CA is imported yet the URL does not match the SAN, is HTTPS valid?** No. Hostname verification must still pass.
5. **Is setting `VAULT_SKIP_VERIFY` safe to fix certificate errors?** No. Fix the CA, chain, SAN, or client configuration instead.
6. **Can Raft snapshots live in a public repository because their contents are encrypted?** No. Snapshots must still be protected and managed alongside recovery material.
7. **Is a `403` after a successful TLS handshake a storage encryption error?** You cannot conclude that; inspect auth, policies, and paths.

## 15. Key takeaway

**The storage backend** persists Vault data; the **encryption barrier** encrypts data before writing it to the backend; **seal/unseal** governs opening the barrier; **TLS** secures and authenticates transport between clients and Vault. Auth methods and ACL policies then decide which workloads may invoke secrets engines. These layers reinforce one another to protect secrets both at rest and in transit.

In Spring Vault, use an **HTTPS `VaultEndpoint`**, verify **CA/chain/SAN** with proper trust configuration, protect tokens, and grant permissions on **actual API paths**. With KV v2, `VaultTemplate.opsForKeyValue("lab/kv", KeyValueBackend.KV_2).get("demo/service")` calls the Vault API rather than touching Raft disks directly. Designing backups, HA, TLS rotation, observability, and controlled failure testing ensures stable and secure operations.
