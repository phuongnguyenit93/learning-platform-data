# Controlling the Provisioning Sources of Passwords, Tokens, and Private Keys in Spring Vault

In a Java application using **Spring Vault** to access **HashiCorp Vault**, secret security depends more on *the provisioning source* and *the path credentials travel* than on encryption algorithm names. A database password fetched from Vault can still leak if the application prints it to logs. A short-TTL Vault token can still be abused if baked into a container image. A valid TLS certificate does not protect a workload if its accompanying **private key** was copied into a repository.

This lesson belongs to the **Certificates and Accounts** chapter and focuses on the question: **who issues passwords, tokens, and private keys; over which channel are they delivered; where may they be stored, for how long, and who is permitted to read them?** This knowledge connects directly to workload authentication, `VaultTemplate`, authorization policies, KV secrets, dynamic credentials and leases, Transit encryption, PKI, error handling, monitoring, and integration testing in the **SPRING_VAULT** module.

## 1. Distinguishing Provisioning Sources, Storage, and Consumers

A credential passes through many points. Asking "is the credential stored in Vault?" is not enough: the credential must still be delivered to the application by a specific mechanism.

| Component | Meaning | Verification Question |
| --- | --- | --- |
| **Provisioning source (issuer/source)** | Component that creates or supplies the credential: Vault, identity provider, metadata server, CA, IAM system, administrator. | Who is responsible for issuing and revoking? |
| **Delivery channel** | HTTPS with TLS, internal API, Unix socket, mounted file, agent template, environment variable... | Who can observe, intercept, or alter data in transit? |
| **Temporary storage (storage/sink)** | Process memory, file on volume, keystore, secret store, environment, cache. | Where does the credential live, with what read permissions, and for how long? |
| **Consumer** | HTTP client calling Vault, JDBC pool, TLS engine, JWT signing, data encryption... | Is access scoped strictly to its intended purpose? |
| **Lifecycle** | Issuance, distribution, usage, renewal/rotation, revocation, secure deletion. | When a person/machine/app changes, how is access cut off? |

For example, the chain `Vault → HTTPS → Java heap → JDBC pool` crosses at least four security boundaries. Each boundary requires an owner, authentication mechanism, and permission limits.

**Three core principles:**

1. **Never embed a high-privilege static credential in an application to exchange for lower-privilege credentials.** Prefer workload identities such as Kubernetes, GCP, AWS, or client certificates when supported by the platform.
2. **Deliver secrets strictly where needed with minimal permissions and lifetime.** Credentials issued for one application must not be shared across an entire host or all namespaces.
3. **Minimize the number of copies and lifetime of secrets.** Secrets in files, logs, heap dumps, telemetry, images, build caches, or shell history are all copies that must be managed.

## 2. Diagram of Credential Paths

~~~mermaid
flowchart TD
    W["Workload identity<br/>Kubernetes JWT / Cloud identity / mTLS"] --> A["Spring Vault ClientAuthentication"]
    A --> L["Vault auth method<br/>Verify identity + role"]
    L --> T["Vault client token<br/>Policy + TTL"]
    T --> V["VaultTemplate / HTTP API"]
    V --> K["KV: static secret"]
    V --> D["Database: dynamic username/password + lease"]
    V --> P["PKI: sign CSR / issue certificate"]
    V --> E["Transit: encrypt / decrypt / sign"]
    K --> C["Application uses in memory"]
    D --> C
    P --> F["TLS keystore / certificate files"]
    E --> C
    C --> S["Database / upstream service"]
~~~

The diagram also highlights the **bootstrap problem**: before an application can fetch secrets from Vault, it must prove its identity to receive a Vault token. If the bootstrap solution is hardcoding a high-privilege Vault token in source code, you have merely moved the weak point to token provisioning. A sound flow uses existing infrastructure-issued proof and allows only valid workloads to log in.

### Distinguishing Four Secret Groups

| Group | Examples | Suitable Provisioning Source | Controls |
| --- | --- | --- | --- |
| Passwords/accounts | Database password, API password | Vault KV or dynamic credential engine | Per-workload read permissions; rotation/lease; limit copies |
| Vault access credentials | Vault client token, service-account JWT for login | Vault issues tokens; workload platform issues JWT/identity | Token TTL, minimal policies, renew/revoke, workload auth |
| Private keys | TLS server key, client mTLS key, signing key | Generated where used or via managed key mechanism | Avoid exporting keys unnecessarily; keystore/HSM/KMS; file permissions |
| Certificates and trust material | X.509 cert, CA cert, truststore | PKI/CA | Verify CA chain, SAN, EKU, validity; manage lifecycle |

**Note:** public certificates and public CAs are not private keys. You may distribute CA certificates more broadly, while still verifying *integrity and trusted origin*. Do not place every `.pem` file under the same access policy if they contain different kinds of data.

## 3. How Should Credential Sources Be Prioritized?

### 3.1. Infrastructure-Issued Workload Identity

For Java running on Kubernetes, the application can use a **service-account JWT** mounted via the standard mechanism to log in to Vault with Kubernetes auth. The JWT proves the workload belongs to the bound service account and namespace; Vault decides the matching role and policies.

Example flow:

~~~text
Pod service account JWT
   → Vault auth/kubernetes/login
   → Vault client token with policies and TTL
   → VaultTemplate reads exact secret path
~~~

On GCE, you can use an instance identity JWT from the metadata server; on AWS, IAM-based identity; in other architectures, OIDC/JWT or mTLS/cert authentication. Which mechanism fits depends on the platform and system trust boundaries; never assume every runtime has access to GCE metadata or Kubernetes tokens.

**Least privilege for bootstrapping:** the Vault role must restrict accepted identities, such as service account, namespace, cloud account, project, or audience. A JWT valid with the identity provider does not mean permission to log in to every Vault role.

### 3.2. Manual Token Provisioning: Use Only Under Controlled Procedures

In operational scenarios, legacy apps, or development environments, passing a Vault token directly is sometimes unavoidable. In that case:

- Issue the token with least-privilege policies, short TTL, and explicit revocability; separate dev/staging/prod tokens.
- Deliver over a protected channel; avoid storing tokens in Git, Dockerfile `ARG`/`ENV`, container images, build logs, or ticket text.
- Define explicitly whether the application reads the token from an environment variable, file, or secret manager, how read permissions are granted, and how the token is replaced.
- Never use a Vault **root token** as a routine application credential.

A Vault token in an environment variable is *not automatically safe*: anyone able to inspect process environments, crash dumps, or orchestration configs can retrieve it. Likewise, a secret file carries similar risks if file/volume permissions are loose. Evaluate the actual delivery path rather than assuming one delivery style is universally safer than all others.

### 3.3. Vault Agent or CSI/Sidecar Rendering Secrets to Files

An agent can authenticate to Vault, manage renewals, and render secrets to a volume/file for applications that do not integrate the Vault API directly. This model differs from Spring Vault performing `ClientAuthentication` itself.

Clarify the following:

- Which identity does the agent authenticate with; who has permission to read the token sink or secret file?
- Does the file reside on a restricted/`tmpfs` volume or persistent disk?
- What ownership, `chmod`, UID/GID, and container namespaces can read it?
- How is the file updated/rotated? Can the application reload it?
- When a Pod/VM stops, is data cleaned up and are tokens properly revoked?

Never enable multiple uncontrolled credential delivery channels simultaneously, as the application may accidentally read a **stale secret** from a config file instead of the value updated by the agent.

## 4. Decision Table for Provisioning Passwords, Tokens, and Private Keys

| Need | Recommended Provisioning Source | Pitfalls to Avoid |
| --- | --- | --- |
| Java on Kubernetes accessing Vault | Workload identity/Kubernetes auth; Vault issues client token | Hardcoded root token; sharing one service account across unrelated apps |
| Java on GCE accessing Vault | GCE identity from metadata, Vault GCP GCE auth where appropriate | Copying service-account private JSON keys into images |
| Reading static API keys | Vault KV with path-accurate policy and secret versioning | Printing secrets in startup logs; copying into committed config files |
| Dynamically issuable database credentials | Vault Database secrets engine and leases | Sharing permanent DB passwords without expiry handling |
| TLS server needing a private key | Generate key inside workload/HSM and let PKI sign CSR when feasible | Passing private keys across many systems; storing keys in shared repos |
| Encrypting business data | Vault Transit or key management service; non-exportable keys when unnecessary | Pulling long-lived encryption keys into the app and logging them |
| Client mTLS to upstream | Per-workload identity certificate + private key; protected keystore | Sharing one private key across multiple services without rotation |
| Developer workstation | Dedicated scoped dev auth and separate profile | Borrowing production Vault tokens and pasting into `application.yml` |

**Clear distinction:** a **TLS truststore** holds CA certificates/public material to verify peers; a **keystore** may hold private keys and certificate chains for a workload to prove its identity. Access to a keystore holding a private key must be stricter than read access to a public CA bundle.

## 5. Concrete Design for Spring Cloud Vault and VaultTemplate

### 5.1. Bootstrapping with Kubernetes Auth Instead of a Static Token

Illustrative configuration for a **Spring Boot + Spring Cloud Vault** application supporting the Config Data API:

~~~yaml
spring:
  application:
    name: orders-api
  config:
    import: "vault://"
  cloud:
    vault:
      uri: "https://vault.internal.example:8200"
      authentication: KUBERNETES
      kubernetes:
        role: orders-service
        service-account-token-file: /var/run/secrets/kubernetes.io/serviceaccount/token
      kv:
        enabled: true
        backend: secret
        application-name: orders-api
~~~

For this flow to work, the Vault Kubernetes auth method must be configured and role `orders-service` must permit the application's **exact Kubernetes service account/namespace**. Java SSL/truststore configuration must verify Vault's CA. Property paths and names depend on the Spring Cloud Vault version; applications using standalone `spring-vault-core` must construct the appropriate `ClientAuthentication` and `SessionManager`.

In this model, the basic sequence is:

1. Kubernetes provisions the workload identity token into a protected volume.
2. Spring Vault uses that identity token to log in to Vault under the role.
3. Vault issues a client token with Vault-controlled policies, TTL, and renewability.
4. `VaultTemplate` sends requests to secrets engines using the session-managed Vault token.

There is no need to put `spring.cloud.vault.token` or a root token into the image. **If the service-account JWT is copied**, an attacker might attempt to reuse it depending on expiration/audience/role; thus, the bootstrap JWT remains a sensitive credential.

### 5.2. Example Policy Scoped Strictly to the Secret Path

An application needs to read only the secret `orders/config` from KV v2 at mount `secret/`:

~~~hcl
path "secret/data/orders/config" {
  capabilities = ["read"]
}
~~~

For KV v2, the policy path includes the `data` segment; meanwhile, the logical path in Spring Vault's `opsForKeyValue` API is `orders/config`. Never grant `secret/*` just to clear a `403`: first verify mount, KV version, path, identity, and policies attached to the token.

Example `VaultTemplate` reading data without emitting secrets to logs:

~~~java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersConfigReader {

    private final VaultTemplate vaultTemplate;

    public OrdersConfigReader(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public Map<String, Object> read() {
        VaultResponse response = vaultTemplate
            .opsForKeyValue("secret", KeyValueBackend.KV_2)
            .get("orders/config");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Missing Vault configuration");
        }
        return response.getData();
    }
}
~~~

In this example `read()` returns sensitive data: callers must know where that data flows, whether it is cached, and ensure it is never logged or serialized into an HTTP response. Avoid making unnecessary copies.

### 5.3. Fetching Dynamic Database Passwords

With the Vault Database secrets engine, an example path `database/creds/orders-reader` generates a `username/password` pair with a role and lease:

~~~hcl
path "database/creds/orders-reader" {
  capabilities = ["read"]
}
~~~

An example Vault API call:

~~~http
GET /v1/database/creds/orders-reader
X-Vault-Token: <Vault client token>
~~~

The response typically includes `data.username`, `data.password`, `lease_id`, `lease_duration`, and `renewable` depending on engine/role. In Java, read the response via `VaultTemplate` and pass the credentials directly to a JDBC component or lifecycle-aware connection pool; **never print the password or full response**. Note:

- Each dynamic credential request may create a separate DB account and lease. **Never call the credential-creation endpoint on every HTTP request** without proper lifecycle management.
- When a lease expires or is revoked, new connections may fail; the pool needs a strategy to swap username/password and replace connections.
- If the engine permits renewal, schedule renewal around actual TTL; if non-renewable, obtain new credentials before expiry.
- `Vault client token TTL` and `dynamic secret lease TTL` are independent; a still-valid token does not guarantee the DB credential remains active.

**Accuracy of provisioning source:** here Vault does not merely "store a static DB password"—it interacts with the database to issue dynamic credentials per role. That enables revocation and limits blast radius if a credential is compromised.

## 6. TLS/mTLS Private Keys and Vault PKI

A private key is a secret proving identity and may be used for signing or decryption depending on algorithm. Unlike certificates and CA bundles, keys should not be copied across systems when the goal is merely **having a CA sign a certificate**.

### 6.1. Two Certificate Issuance Models

| Model | Where Is the Key Generated? | Considerations |
| --- | --- | --- |
| **Vault PKI `issue/<role>`** | Vault can generate the key pair and return both certificate and private key to the client. | Response contains the private key: protect transport, logs, memory, storage, and read permissions. |
| **CSR + Vault PKI `sign/<role>`** | Workload generates the private key locally; sends only the CSR to Vault. | Private key never leaves its origin; key management and CSR/rotation automation live on the client. |

When the workload controls key generation, **CSR signing** usually reduces the number of places where the private key appears. However, the `issue` model helps clients unable to generate CSRs; protect responses containing keys accordingly.

### 6.2. Example Generating a Key Locally and Submitting a CSR

Example using OpenSSL in an appropriately authorized environment:

~~~bash
# /run/identity should be a restricted-read volume, preferably tmpfs.
umask 077

openssl genpkey -algorithm RSA \
  -pkeyopt rsa_keygen_bits:3072 \
  -out /run/identity/orders-api.key

openssl req -new \
  -key /run/identity/orders-api.key \
  -subj "/CN=orders-api.internal.example" \
  -addext "subjectAltName=DNS:orders-api.internal.example" \
  -out /run/identity/orders-api.csr

# Requires a Vault token already obtained via appropriate workload auth.
vault write -format=json \
  pki_int/sign/orders-server \
  csr=@/run/identity/orders-api.csr \
  ttl="24h" \
  > /run/identity/orders-api-cert-response.json
~~~

In the commands above, `orders-api.key` is **not sent** to Vault; the `sign` endpoint accepts the CSR and returns the certificate and certificate chain (without needing to return a private key). Role `orders-server` must be configured to allow the desired DNS name and SAN; verify the PKI role, issuer, maximum TTL, and algorithm. In containers, lock down read permissions on the key file and certificate response; never leave private keys in images or pipeline artifacts.

After signing, the TLS runtime needs **certificate + matching private key**, and clients must trust the right CA/chain. A certificate that does not match the private key fails the TLS handshake. The commands above only illustrate creation and signing; integrating into Java JSSE/PKCS12 and certificate reloading depends on your chosen runtime.

### 6.3. Keystores, Truststores, HSMs, and Non-Exportable Keys

- **Truststores** hold trust anchors/certificates used to verify peers. Control CA updates to prevent rogue CA injection.
- **Keystores containing private keys** must be protected by file permissions, ACLs, strong password/key management, encrypted storage, and backup exposure controls.
- **HSM/KMS or non-exportable key mechanisms** limit where keys exist; using them with Java TLS requires a provider/integration compatible with the algorithm and runtime.
- **Vault Transit** generally allows applications to send data to encrypt, decrypt, sign, or verify without downloading key material into the JVM. Use Transit for application encryption/signing where appropriate; **do not assume Transit acts as a TLS keystore**.

### 6.4. Certificate Rotation Is More Than Replacing a File

Rotating a certificate/private key must account for a Java process that **already loaded the keystore**. Overwriting a file on a volume does not guarantee new connections use the new certificate. You need a mechanism to reload `SSLContext`/keystore, perform a rolling restart, or use reload-aware tooling; test both client and server sides. When changing CAs, plan an overlapping trust window to avoid connection drops, plus a cleanup step to remove the old CA afterward.

## 7. Where Credentials Are Delivered: Deployment Environments and Risks

| Delivery / Storage Location | Practical Advantage | Risks That Must Be Controlled |
| --- | --- | --- |
| **Environment variables** | Easy integration with legacy apps and container configs. | Process inspection, debuggers, crash dumps, log/env dumps, and inheritance by child processes. |
| **Command-line arguments** | Easy to script, hard to protect. | Visible in process listings, shell history, and orchestrator logs. |
| **Config / secret files** | Supports ACLs, read-only mounts, convenient for certs/keys. | File permissions, backups, persistence lifetime, replacing file does not auto-reload. |
| **Container image / repository** | Simple builds, but must never hold secrets. | Secrets copied into image layers, caches, registries, Git history, and CI/CD clones. |
| **Kubernetes Secret** | API has RBAC; mounts as files or env vars. | Requires RBAC controls, etcd encryption, Pod scoping; env vars do not auto-update on Secret change. |
| **Vault Agent template / CSI** | Can update secrets at runtime; reduces API boilerplate. | Sink config, file permissions, refresh/reload, agent failures, and stale secret files. |
| **Fetched directly via Spring Vault** | Client manages auth/session and fetches credentials on demand. | Truststore, token scoping, heap/cache exposure, lease/renewal, network dependency. |
| **HSM/KMS** | Keeps key material outside application memory. | Key-operation permissions, availability, auditing, quotas, and runtime integration. |

**There is no "absolutely safe storage location."** Instead of choosing by slogan, map out the data flow: which credential, who issues it, who reads it, where it sits, its TTL, its revocation mechanism, and what copies survive after the workload stops.

### Distinguishing File-Based and Env-Based Delivery in Kubernetes

A `Secret` mounted as a volume can be updated by Kubernetes through its kubelet sync mechanism; an environment variable populated from a `Secret` is typically set **only when the container starts**, so it never updates in a running process. With `subPath` mounts, automatic updates have specific limitations. Even when a file updates, the Java application still needs to know how to reload configs, pools, or key material.

Never store credentials in a `ConfigMap`, as ConfigMaps are not designed as secret resources. For Kubernetes Secrets, configure RBAC, encryption at rest, and appropriate Pod/namespace scoping; the label "Secret" alone does not replace access control.

## 8. Preventing Credential Leaks in Java Applications

Common leak vectors:

1. **HTTP debug logs:** interceptors logging `X-Vault-Token`, `Authorization`, `jwt` from login requests, or bodies containing `private_key` or secret data.
2. **Exception messages/traces:** application code printing entire responses or requests when an API fails; some libraries embed payloads in error messages.
3. **Spring Actuator/config endpoints:** configurations or property sources holding secrets exposed beyond intended scope; do not rely solely on default masking.
4. **Serialization:** controllers accidentally returning DTOs containing passwords/certificate keys, or sending them to metrics/tracing.
5. **Heap dumps and memory snapshots:** passwords stored as `String` can linger until GC collects them; `char[]` can be zeroed after use, though downstream APIs and intermediate copies may remain.
6. **Build/CI/CD:** tokens inside pipeline logs, artifacts, environment dumps, `docker history`, or job command lines.

What not to do:

~~~java
VaultResponse response = vaultTemplate.read("database/creds/orders-reader");
// Wrong: response may contain username/password and sensitive metadata.
logger.info("Vault response: {}", response);
~~~

Replace with telemetry containing only diagnostic essentials:

~~~java
long start = System.nanoTime();
try {
    VaultResponse response = vaultTemplate.read("database/creds/orders-reader");
    if (response == null || response.getData() == null) {
        throw new IllegalStateException("Vault returned no credential data");
    }
    logger.info("Vault credential request succeeded, role={}", "orders-reader");
    // Pass credential to controlled consumer; never write data to logs.
} catch (RuntimeException ex) {
    logger.warn("Vault credential request failed, type={}",
                ex.getClass().getSimpleName());
    throw ex;
} finally {
    metrics.recordVaultLatency(System.nanoTime() - start);
}
~~~

The snippet assumes `logger` and `metrics` are supplied by the application. Never log full exceptions/messages by default without checking whether they carry sensitive payloads. Metrics should carry only service/role and outcome categories—never usernames, tokens, or secrets in labels.

**Coding principle:** retrieve secrets close to time of use, minimize variable scope and copies, never expose them in unprotected APIs, clear buffers when supported by APIs, and do not assume clearing a `String` guarantees erasing every copy already in the heap.

## 9. Access Control: Who May Request Which Credential Type?

Vault separates the **authenticated identity** from the **policies granted to the Vault token**. Two workloads may log in via the same auth method type yet should not share policies.

Example splitting permissions by need:

~~~hcl
# orders-kv-reader
path "secret/data/orders/config" {
  capabilities = ["read"]
}

# orders-db-reader
path "database/creds/orders-reader" {
  capabilities = ["read"]
}

# orders-csr-signer
path "pki_int/sign/orders-server" {
  capabilities = ["update"]
}

# orders-transit-encrypter
path "transit/encrypt/orders" {
  capabilities = ["update"]
}
~~~

These are **separate example policies**; assign each policy only to the role/workload that genuinely needs that capability. Never bundle all four policies onto every Java service. When investigating a `403 permission denied`:

- Confirm the **active token** represents the intended workload; check role/auth mount.
- Confirm the actual API path: KV v2 `data/`, PKI `sign/<role>`, Transit `encrypt/<key>`.
- Verify policy capabilities and TTL/token validity; never add wildcards just to silence a `403`.
- If the error happens **before any HTTP response**, check DNS/TCP/TLS rather than blindly editing policies.

## 10. Provisioning, Revocation, and Credential Rotation Lifecycles

~~~mermaid
flowchart LR
    A["Identify workload"] --> B["Authenticate to Vault"]
    B --> C["Issue token/secret/cert"]
    C --> D["Use + audit"]
    D --> E{"Nearing expiry / permission change?"}
    E -- "Renewable, still valid" --> F["Renew"]
    F --> D
    E -- "Cannot renew" --> G["Rotate / reauthenticate"]
    G --> D
    E -- "Workload revoked" --> H["Revoke + purge copies"]
~~~

### Lifecycle Scenarios to Distinguish

| Component | Renewal / Replacement | Revocation |
| --- | --- | --- |
| Vault client token | Renew if `renewable` and authorized; otherwise re-authenticate via workload identity. | Revoke token when no longer needed/authorized, mindful of child tokens and linked leases. |
| Dynamic database credential | Renew lease when engine supports it, or fetch new credential before expiry. | Revoke lease so Vault revokes the account/credential in the backend. |
| Static KV password | Rotate at target system and update Vault via synchronized workflow with version tracking. | Disable old credential at the target system; deleting from Vault alone is insufficient. |
| PKI certificate/private key | Generate new CSR/key, request new cert before `notAfter`, reload runtime. | Revoke cert when PKI supports CRL/OCSP; protect/delete old key. |
| Transit key | Rotate key per engine policy; older ciphertexts may need rewrapping. | Adjust key permissions/usability as needed; key destruction requires strict control due to data impact. |

Specifically, **deleting a secret copy from a file or CI does not invalidate already-exposed copies**. When suspecting a leaked token, password, or private key, remediation must include revoking/rotating at the authentication source or target system.

For dynamic credentials, if JDBC pools or mTLS clients hold long-lived connections, plan connection replacement and certificate reloading after rotation. Do not verify only that the Vault endpoint returns a new secret.

## 11. Monitoring and Incident Response

Design observability around **events and state**, rather than emitting secret values:

| What to Observe | Safe Data to Record | Data to Avoid |
| --- | --- | --- |
| Vault login | Auth method, logical role, HTTP code, error type, latency | Login JWT, Vault client token |
| Secret read | Approved logical engine/path, success/denied, latency | Value, password, key, full body |
| Lease | TTL, renewal success/failure, sanitized lease status | Secret payload, sensitive account details |
| PKI | Role, appropriate certificate serial/fingerprint, `notAfter`, rotation status | Private key, keystore password |
| TLS | Endpoint name, CA/cert expiry, handshake status | Private key, session secrets |
| CI/CD | Job ID, policy/role used, secret scan pass/fail | Environment dumps, commands with tokens, artifacts with keys |

Configure **Vault audit devices** and logging/alerting per organizational policy. Audit logs themselves contain potentially sensitive metadata and lose value if over-retained or overly broad; restrict read access and retention. When diagnosing login failures, isolate the layer from DNS → TCP → TLS → Vault auth → policy → engine; each layer requires a distinct fix.

### Procedure When a Credential Leak Is Detected

1. Identify credential type, provisioning source, consuming workloads, policy scope, and validity window.
2. Revoke or disable the credential at the **appropriate source/control plane**: revoke Vault tokens/leases, rotate DB passwords, revoke certificates where feasible, and replace private keys.
3. Issue new credentials over a standardized channel, update apps/pools/keystores, and verify consumers cut over to the new version.
4. Remove copies from source/artifacts/logs within authorized scope, handle Git history safely, and review who had access.
5. Inspect audit events, investigate unauthorized usage, add alerts, and narrow permissions going forward.

Never paste leaked secrets into tickets, chats, or logs to ask for help; substitute markers, appropriate hashes/fingerprints, and non-sensitive context.

## 12. Integration Testing for Provisioning Controls

Build tests capable of distinguishing *credential delivery errors*, *Vault auth errors*, *policy errors*, and *credential usage errors*.

| Test | Expected Result |
| --- | --- |
| Pod with right service account and namespace logs in to Vault | Receives token with minimal expected policy; accesses allowed endpoint. |
| Pod from another namespace/service account tries that role | Rejected; receives no Vault token with legitimate workload permissions. |
| `VaultTemplate` reads KV v2 at the right path | Retrieves data when authorized, without logging secrets. |
| Token lacks `read` for `secret/data/orders/config` | KV read returns `403`; application does not "self-escalate" permissions. |
| Dynamic DB credential expires or is revoked | Application re-provisions credential/replaces connections as designed; alerts if it fails. |
| PKI signs CSR from locally generated private key | Certificate matches local key; response contains no private key. |
| Expired cert / wrong CA / mismatched SAN | TLS handshake fails for the exact expected reason; verification is never disabled. |
| Token/secret deliberately placed in error HTTP payload | Logging/telemetry filters prevent leaking sensitive values. |
| Rotate cert/key or update secret file | Consumer actually reloads and uses the new credential; no stale expired material remains active. |
| CI secret scanner runs on non-sensitive sample | Detects credential pattern and blocks improper commits or artifacts. |

In unit tests, you can mock `ClientAuthentication`, `VaultTemplate`, or the adapter consuming credentials. Integration tests use a Vault test instance to verify paths/policies/lifecycles. Verifying cloud or Kubernetes identities requires a staging environment with real identities and roles; mocking a JWT does not prove Vault's signature verification path works.

## 13. Application Checklist for a Java Service

Before promoting a Spring Vault application to production, engineering and operations teams should be able to answer:

1. **Provisioning source:** Where do JWT/mTLS/bootstrap tokens originate? Who issues and revokes them, and are root tokens/static keys avoided?
2. **Permissions:** Which exact workload does the Vault auth role bind? How do policies restrict KV, Database, Transit, and PKI endpoints?
3. **Path in transit:** Does HTTPS to Vault verify the server? Who can read secret volumes, keystores, the JVM heap, and logs?
4. **Storage:** Are any secrets present in Git, images, Dockerfiles, CI artifacts, ConfigMaps, Actuator, telemetry, or shell history?
5. **Private keys:** Where are TLS keys generated? Can CSR signing be used to avoid transmitting private keys?
6. **TTL/rotation:** Who renews/revokes Vault tokens and dynamic leases? Do JDBC pools or TLS contexts reload when credentials change?
7. **Testing:** Are there negative tests for roles, policies, CAs, expiration, token leaks, and rotation?
8. **Operations:** Are audits/alerts configured for login denials, lease renewal failures, certificate expiry, and network/TLS errors?

**Conclusion:** with Spring Vault, protecting secrets means managing the **entire provisioning chain and lifecycle** of passwords, tokens, and private keys. Workloads prove identity via platform-native mechanisms; Vault grants least privilege; applications use secrets only within scope and for the necessary duration; and operations continuously revoke, rotate, and monitor credentials. When these practices are in place, KV secrets, Transit, PKI, and database credentials integrate cleanly through `VaultTemplate` without relying on static credentials embedded in source code.
