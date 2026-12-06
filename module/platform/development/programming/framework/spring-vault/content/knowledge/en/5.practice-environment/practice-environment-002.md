# Distinguishing Dev-Mode Servers from Operational Configurations

## 1. Why Distinguish Them?

While learning **Spring Vault**, a Java application typically connects to **HashiCorp Vault** via **VaultTemplate** to read KV secrets, invoke Transit encryption, use PKI, or perform tasks requiring tokens and leases. The same Java code can connect to both a **dev-mode** Vault and an operationally configured Vault, yet these two server types differ fundamentally in **data persistence**, **initialization and unsealing**, **connection protection**, and **access governance**.

**Dev mode** is a Vault startup mode designed for rapid experimentation. An **operational configuration (non-dev)** is a way of running Vault with explicit configuration blocks for listeners, storage, seal, cluster addresses, and appropriate safeguards. Running Vault without the **-dev** flag does not automatically mean the system is production-ready: a non-dev server can still be a lab host with weak security and availability.

After this lesson, learners will be able to:

- Recognize the difference between starting Vault with **vault server -dev** and **vault server -config=...**.
- Explain the **init → sealed → unseal → active/standby** lifecycle of a non-dev server.
- Analyze the impact of storage, TLS, access control, HA, backups, monitoring, and auditing on systems using Spring Vault.
- Read an example non-dev Vault configuration using **integrated storage (Raft)** while identifying what is still missing before real deployment.
- Conduct an experiment observing data loss in dev mode and build a verification checklist before migrating a Java application to an operational environment.

> **Practice boundary:** Token values, hostnames, certificates, and secrets in the examples are all illustrative data. Do not commit root tokens, unseal keys, recovery keys, secret IDs, private keys, or sensitive snapshot files to a repository.

## 2. Side-by-Side Comparison

| Aspect | Vault dev mode | Operationally organized non-dev Vault |
| --- | --- | --- |
| Purpose | Testing APIs, learning the CLI, smoke tests, and short experiments | Providing secrets services with governance, risk control, and recovery |
| How it runs | **vault server -dev** with dev options | **vault server -config=/path/vault.hcl** or multiple configuration files |
| Vault initialization | Automatically initializes and unseals on startup | Requires one-time init for a new cluster; unsealed via a designed procedure |
| Storage | Defaults to in-memory storage; data is lost when the dev process stops | Configured with persistent storage, such as integrated storage (Raft) |
| Root token | Outputs or predefines a test root token | Initial root token is generated only at init; lifecycle and usage must be controlled |
| TLS | Listens on HTTP by default, typically localhost | Should use valid TLS; clients must trust the CA and verify the hostname |
| Workload authentication | Easy to test with tokens or AppRole | Choose an auth method based on workload identity; manage credential issuance and lifecycle |
| Policy | Quick to test, but easily bypassed if everything uses the root token | Policies follow least privilege and separation of duties |
| Availability | Serves a single local study session | Requires designing node count, quorum, HA, access addresses, and failover |
| Monitoring/audit | Has health API and logs; audit is not enabled automatically in dev mode | Enable audit devices, telemetry, alerts, and restrict log access as required |
| Backup/restore | Unsuitable for verifying data durability | Has backup schedules, snapshot management, restore drills, and incident procedures |
| Upgrades/operations | Can be deleted and recreated easily | Needs upgrade plans, rollbacks, API/client compatibility checks, and recovery |

Common misconception: **dev mode does not mean every API is mocked**. You can still create AppRoles, policies, KV v2, Transit, or PKI and call them with real Spring Vault code. The difference is that state persistence and the operational mechanisms around Vault do not fully reflect a production cluster.

### 2.1. Two Startup Lifecycles

~~~mermaid
flowchart TB
    subgraph DEV["Dev mode"]
        A["vault server -dev"] --> B["Auto init + unseal"]
        B --> C["Ready with dev root token"]
        C --> D["Process stops / restarts"]
        D --> E["Previous dev state is lost"]
    end
    subgraph NONDEV["Non-dev with Shamir seal"]
        F["vault server -config=..."] --> G{"Cluster initialized?"}
        G -- "No" --> H["vault operator init — once"]
        G -- "Yes" --> I["Sealed state after startup"]
        H --> I
        I --> J["Unseal up to key threshold"]
        J --> K["Active / standby per topology"]
        K --> L["Data persisted on configured storage"]
    end
~~~

The non-dev diagram illustrates a **Shamir seal** (manual unsealing). If **auto-unseal** via KMS/HSM or another supported seal mechanism is configured, the unsealing step and **recovery keys** handling behave differently. Do not assume every non-dev server always requires entering unseal keys manually on every restart.

## 3. Observing a Dev Vault Directly

### 3.1. Creating a Disposable Server

If Docker is available and port 8200 is free, you can run a standalone experiment with:

~~~bash
docker run -d --rm --name vault-dev-compare \
  -p 127.0.0.1:8200:8200 \
  -e VAULT_DEV_ROOT_TOKEN_ID=dev-root-only \
  hashicorp/vault:1.19.0 \
  server -dev -dev-listen-address=0.0.0.0:8200
~~~

In this command, **-dev-listen-address=0.0.0.0:8200** is the address the Vault process listens on **inside the container**; the Docker mapping **127.0.0.1:8200:8200** exposes the port only on the **host machine's** loopback interface. Do not change this to bind all interfaces when only practicing on a personal machine.

Inspect and create a mock secret:

~~~bash
docker exec -e VAULT_ADDR=http://127.0.0.1:8200 \
  -e VAULT_TOKEN=dev-root-only vault-dev-compare vault status

docker exec -e VAULT_ADDR=http://127.0.0.1:8200 \
  -e VAULT_TOKEN=dev-root-only vault-dev-compare \
  vault secrets enable -path=lab-kv kv-v2

docker exec -e VAULT_ADDR=http://127.0.0.1:8200 \
  -e VAULT_TOKEN=dev-root-only vault-dev-compare \
  vault kv put -mount=lab-kv app/config username=student password=demo-only

docker exec -e VAULT_ADDR=http://127.0.0.1:8200 \
  -e VAULT_TOKEN=dev-root-only vault-dev-compare \
  vault kv get -mount=lab-kv app/config
~~~

You will see the server report **Initialized: true**, **Sealed: false**, and the secret just written can be read back. Running **vault status** in dev mode **does not prove** that the server has persistent storage or TLS configured.

### 3.2. Verifying What Happens on Restart

~~~bash
docker restart vault-dev-compare

docker exec -e VAULT_ADDR=http://127.0.0.1:8200 \
  -e VAULT_TOKEN=dev-root-only vault-dev-compare \
  vault secrets list

docker exec -e VAULT_ADDR=http://127.0.0.1:8200 \
  -e VAULT_TOKEN=dev-root-only vault-dev-compare \
  vault kv get -mount=lab-kv app/config
~~~

After restarting, the previously created **lab-kv/** mount disappears; the secret read command reports that the mount/path cannot be found. The reason is that a **dev-mode** Vault process uses in-memory storage and reinitializes upon startup. Even if you attach a Docker volume not configured as Vault's storage backend, that volume **does not turn dev mode into persistent storage**.

Clean up the experiment:

~~~bash
docker stop vault-dev-compare
~~~

**Reuse note:** The example uses a fixed root token and HTTP solely to verify dev-mode behavior; do not expose this startup style on a public machine or use it with real data. On PowerShell, you can enter each command on a single line instead of using bash's **\\** line continuation character.

## 4. Non-Dev Configuration Skeleton: What Must Be Specified

An operational configuration must answer at least four questions: **Where does Vault store its data? Over which channel do clients connect? How do nodes identify themselves within the cluster? By what procedure is the cluster initialized/unsealed and recovered?**

The **vault.hcl** configuration example below uses **integrated storage (Raft)** and TLS:

~~~hcl
# Illustrative configuration for a single non-dev node.
# Real hostnames, directories, and certificates must be provisioned before running.
ui = true
log_level = "info"

api_addr = "https://vault-1.lab.internal:8200"
cluster_addr = "https://vault-1.lab.internal:8201"

storage "raft" {
  path    = "/var/lib/vault"
  node_id = "vault-1"
}

listener "tcp" {
  address       = "0.0.0.0:8200"
  tls_cert_file = "/etc/vault/tls/vault.crt"
  tls_key_file  = "/etc/vault/tls/vault.key"
}
~~~

| Configuration block | Meaning | Common real-world mistakes |
| --- | --- | --- |
| **storage "raft"** | Vault data is written to a persistent path; each node has its own ID | Non-writable path, non-persistent volume, incorrect file permissions |
| **listener "tcp"** | Address where Vault listens for client requests; certificate and private key for TLS | Missing certificate, wrong key permissions, CN/SAN mismatch with hostname |
| **api_addr** | API address advertised by Vault to clients and related components | Using localhost/container IP so clients on other hosts cannot reach it |
| **cluster_addr** | Internal address for intra-cluster Vault communication | DNS/firewall or cluster port blocked |
| **ui** | Enables the web interface | Mistaking the UI itself for an authentication/authorization mechanism |
| **log_level** | Server logging level | Missing operational context or leaving debug level on continuously |

This is an **illustrative skeleton**, not a complete production configuration. It describes **one node** and therefore does not provide HA; real operations also require Raft topology, node join steps, quorum, volumes, DNS, firewalls, mlock/swap controls, seal key management, service supervision, backups, auditing, alerting, and recovery runbooks. You need DNS for **vault-1.lab.internal**, a certificate with valid SANs, and a storage path with appropriate permissions. **Do not copy this configuration and assume the system is secure simply because TLS is enabled.**

Startup command on a host/container with prepared paths:

~~~bash
vault server -config=/etc/vault/vault.hcl
~~~

The command does not use **-dev**. Vault reads the configuration file and does not auto-create a dev root token. Initialization/unsealing and authorization must follow administrative procedures.

### 4.1. Persistent Storage Is Not the Same as Backup

Integrated storage **Raft** preserves data across restarts as long as the storage path remains intact, but it **does not replace backups**. Volume deletion, quorum loss, administrative mistakes, or cluster failures can all cause loss of data access. An operational system needs:

1. Data stored on managed disks/volumes with protected access permissions.
2. Multiple nodes and quorum designed to meet HA requirements.
3. Scheduled Raft snapshots, protected like sensitive data, with restore drills tested in an isolated environment.
4. Documentation of Vault version, storage, seal, recovery method, and external dependencies such as KMS, DNS, and CA.

Raft snapshots are typically created via **vault operator raft snapshot save** when connectivity and permissions allow. A snapshot can contain sensitive data encrypted by Vault; it still requires strict access control, secure storage, and tested recovery procedures. **Taking a snapshot does not back up unseal/recovery keys or external KMS configurations.**

### 4.2. TLS Must Work End-to-End

In dev mode, clients can use **http://127.0.0.1:8200**. In an operational setup, clients should use **https://vault-1.lab.internal:8200** or a trusted TLS service address. The Java host must verify the hostname and trust the CA that issued the server certificate.

CLI configuration example from a machine that already has the CA:

~~~bash
export VAULT_ADDR="https://vault-1.lab.internal:8200"
export VAULT_CACERT="/path/to/trusted-ca.pem"
vault status
~~~

**VAULT_CACERT** affects the Vault CLI and does not automatically configure the JVM trust store. For Java/Spring Vault, use the JVM trust store or SSL configuration supported by the respective HTTP client. Avoid disabling certificate verification (**insecure skip verify**) to work around TLS errors: doing so eliminates verification of the real Vault server.

## 5. Init, Sealed, Unseal, and HA

### 5.1. Initial Cluster Setup

For a newly created, uninitialized non-dev Vault, the operator connects to a node and performs initialization **once**. Example using a Shamir seal model with five key shares and a threshold of three:

~~~bash
vault operator init -key-shares=5 -key-threshold=3
~~~

The command outputs the unseal key shares and initial root token. These are highly sensitive credentials: they must be distributed and stored securely outside repositories, outside CI logs, and outside synced terminal histories. Do not re-run **operator init** on an already initialized cluster; nodes joining the same cluster **must not be initialized independently**.

With a Shamir seal, whenever Vault is **sealed**, the threshold number of key shares is needed to **unseal**:

~~~bash
vault operator unseal
vault status
~~~

Perform unsealing interactively according to your key-custody procedure; do not hardcode unseal keys directly into scripts. If using auto-unseal, the behavior and recovery key type differ: **a recovery key is not identical to a Shamir unseal key and does not replace access to the KMS/HSM**.

### 5.2. Active, Standby, and Quorum

An HA cluster has an **active** node handling requests and **standby** nodes ready to take over under Vault's HA mechanism. With Raft integrated storage, nodes must maintain **quorum** to operate safely; multiple standalone containers on the same machine still do not provide HA against host failure.

Distinguish three concepts:

- **Unsealed:** Vault can access the keys required to operate; this does not yet guarantee the node can serve every request.
- **Active/standby:** a node's role within the HA topology; changes during failover.
- **Healthy/ready:** status used for health checks and the ability to accept requests at that moment; must account for active/standby, sealed, uninitialized, and node type.

A **single-node non-dev** server can persist data, yet **lacks node fault tolerance**. Conversely, running multiple dev instances does not form an HA Raft cluster.

## 6. Direct Impact on Spring Vault Applications

A Java application using **VaultTemplate** can invoke the same APIs to fetch **KV v2 secrets**, interact with **Transit**, request certificates from **PKI**, or obtain dynamic secrets. However, client configuration must change when leaving the learning environment:

| Spring Vault topic | In a dev lab | In an operational environment |
| --- | --- | --- |
| Endpoint | **http://127.0.0.1:8200** | DNS/VIP or service address with TLS and failover |
| Server trust | No certificate verification with HTTP | Configure CA/trust store and hostname validation |
| Authentication | Can use test tokens to learn APIs | Workload-identity auth: AppRole, Kubernetes, JWT/OIDC, cloud auth, etc., depending on infrastructure |
| Authorization | Easy to test with restricted policies | Treat policies as least-privilege contracts per workload and engine path |
| Token lifecycle | Test short TTLs, revocations, re-login | Use appropriate session/token managers; handle renewal and re-authentication |
| Leases/dynamic secrets | Can test leases with supported engines | Track TTLs, renew/revoke, rotation, and external resource lifetimes |
| Transit/PKI | Encrypt mock data, lab self-signed CA | Separate encrypt/decrypt policies, CA governance, certificate distribution, and revocation |
| Errors and monitoring | Read console/logs manually | Metrics, alerts, bounded retries, auditing, and HTTP-status-based error analysis |

### 6.1. Constructing VaultTemplate Does Not Mean Operational Readiness

The code snippet below only illustrates how addresses and credentials affect the client. It is suitable as a **controlled smoke test** using a token with restricted permissions:

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.Versioned;

public class VaultConnectionCheck {
    public static void main(String[] args) {
        String address = System.getenv("VAULT_ADDR");
        String token = System.getenv("VAULT_TOKEN");
        if (address == null || address.isBlank()
                || token == null || token.isBlank()) {
            throw new IllegalStateException(
                    "VAULT_ADDR and VAULT_TOKEN must be configured");
        }

        VaultEndpoint endpoint = VaultEndpoint.from(URI.create(address));
        VaultTemplate vault = new VaultTemplate(
                endpoint, new TokenAuthentication(token));

        Versioned<Map<String, Object>> secret = vault
                .opsForVersionedKeyValue("lab-kv")
                .get("app/config");

        if (secret == null || secret.getData() == null) {
            throw new IllegalStateException("Secret not found");
        }
        // Do not log secret values.
        System.out.println("Data fields: " + secret.getData().keySet());
    }
}
~~~

In an operational environment, the application must not hold a root token or hardcode tokens in source code. You must use a workload-identity login method, manage sessions/tokens, and configure an appropriate trust store. One approach is using **ClientAuthentication** and **SessionManager** in Spring Vault; the renewal/re-login strategy depends on the auth method and the credential lifecycle assigned to the workload.

The **KV v2 path** also matters for policies: **opsForVersionedKeyValue("lab-kv").get("app/config")** reads data via the API path **lab-kv/data/app/config**. A policy specifying only **lab-kv/app/config** will not grant proper access on the KV v2 endpoint.

A read-only policy can start as:

~~~hcl
path "lab-kv/data/app/config" {
  capabilities = ["read"]
}
~~~

This policy does not permit writing KV, requesting Transit decryption, or issuing PKI certificates; permissions such as **lab-transit/encrypt/orders**, **lab-transit/decrypt/orders**, and **lab-pki/issue/lab-server** must be granted separately to each workload as needed. Dev mode can be used to prove that policies work, but testing with the **root token** hides authorization design flaws.

### 6.2. Token TTL, Leases, and Secret Versions Are Three Different Things

When designing an operational environment:

- **Token TTL:** the time limit during which Vault accepts a client token. Some tokens may be renewed within limits while others require re-login or re-issuance; revoked tokens become invalid immediately.
- **Dynamic secret lease:** a secrets engine can issue temporary credentials with a **lease_id** and TTL; renewal/revocation must be handled when supported by the engine. Vault access permissions and the lifetime of credentials outside Vault may differ.
- **KV v2 version:** each **kv put** creates a secret version; reading KV v2 does not automatically grant a dynamic lease like a database secrets engine.
- **PKI certificate validity:** a certificate's validity period does not equal arbitrary renewal via **vault lease renew**; normally the system must issue and deploy a new certificate.

Applications can handle transient KV read errors using retries with backoff where appropriate, but **must never retry 403 infinitely** caused by wrong policies or credentials, and must not treat every request as idempotent. For operations that issue secrets/certificates or write data, weigh the consequences of retrying after a timeout.

## 7. Health Checks, Logs, and Auditing: Observing What Matters

### 7.1. The Health API Does More Than Return HTTP 200

~~~bash
curl -i http://127.0.0.1:8200/v1/sys/health
~~~

In a healthy dev mode instance, the active node normally returns **200**. In non-dev HA, HTTP codes can represent other states:

| Common default code | Meaning |
| --- | --- |
| **200** | Active node, initialized and unsealed |
| **429** | Standby node |
| **472** | DR secondary |
| **473** | Performance standby in supported configurations |
| **501** | Vault uninitialized |
| **503** | Vault sealed |

Returned codes can be customized via health endpoint query parameters, Vault version, or features. Therefore, clarify whether the health check verifies **node liveness**, **readiness to receive traffic**, or **cluster-wide availability**. Do not treat every non-200 code as a dead server; nor should you route application traffic to a sealed node simply because its TCP port is open.

When using TLS, switch the URL to HTTPS and provide a trusted CA; do not disable certificate verification just to read the health status.

### 7.2. Auditing and Telemetry Require Explicit Configuration

Vault does not automatically turn on all auditing features merely by running in non-dev mode. Operators must design and enable appropriate audit devices, restrict access to audit logs, and ensure the capacity and reliability of log destinations. Telemetry, metrics, dashboards, and alerts also require explicit configuration; they do not appear automatically just by writing **vault.hcl**.

In a Spring Vault application, useful observability data includes: operation type (KV read, token login/renew, Transit encrypt, etc.), API call latency, HTTP status, retry status, correlation/request ID, and remaining token/lease lifetime **when safely retrievable**. Never log tokens, role secret IDs, passwords, private keys, plaintext, or secret contents.

Signals worth alerting on include Vault becoming sealed, quorum loss, unusual spikes in **403** or **5xx** rates, rising latency, near-expiry certificates, and repeated renew/login failures. In multi-node environments, alerts should distinguish single-node failures from cluster-wide outages.

## 8. Comparative Lab Exercise and Evaluation Criteria

### 8.1. Observation Table

Fill in two columns—**Actual Result** and **Explanation**—when testing on dev mode and on a properly configured non-dev lab:

| Experiment | Dev mode — expectation | Non-dev — expectation |
| --- | --- | --- |
| First server startup | Auto init/unseal | Requires initial init or joining an initialized cluster |
| Checking **vault status** | Initialized, unsealed | Depends on init, seal, and node role |
| Write a KV v2 secret then restart | Self-created secret/mount is lost | Secret remains if persistent storage is intact and cluster is properly unsealed |
| Accessing API without TLS | HTTP can be used on localhost | HTTPS with a valid CA; HTTP must not be unintentionally exposed |
| Using dev root token | Known lab token exists | No auto-generated dev root token; initial root token is governed |
| Using read-only token to write KV | 403 if policy is correct | 403 if policy is correct |
| Health check while sealed | Dev mode normally auto-unseals | Reflects sealed/uninitialized state |
| Stopping a node in a multi-node cluster | No real cluster HA | Outcome depends on quorum, topology, and failover |

**Authorization test:** Intentionally use a token with **read** capability on **lab-kv/data/app/config** to invoke a **kv put** write. The operation must be denied in both dev and non-dev if policies are applied correctly. This proves that **Vault's authorization mechanism is real** even in dev mode; the difference lies in how you organize identities and govern credentials.

**Connection security test:** On a non-dev lab with valid TLS, configuring the Java trust store to trust the CA allows the connection. When the CA or hostname mismatches, the connection must fail due to TLS verification. Do not bypass TLS verification just to make tests pass.

### 8.2. Design Scenario

A team is deploying a Spring Boot application composed of three workloads: **API** reads configuration from KV v2, **worker** only encrypts via Transit, and **certificate-job** requests certificates from PKI. The team is currently using a single dev Vault container with a shared root token and wants to move to a real environment.

Propose:

1. How to deploy non-dev Vault, storage, seal/unseal, TLS, node count, and HA/backup strategies to consider.
2. Auth methods tied to **each workload's identity**, credential distribution, and token/lease lifecycles.
3. Three separate policies: API only **reads** the KV v2 path; worker can only **update** the required Transit encrypt endpoint; certificate-job can only **update** the PKI issue endpoint for the allowed role.
4. A plan for monitoring, auditing, alerting, and testing when Vault is sealed, missing policies, experiencing expired tokens, or losing connectivity.
5. How to supply endpoints/CA/credentials into Java configuration without hardcoding secrets.

The deliverable should include an authorization matrix and an API call flow diagram; no workload may use the root token or another workload's permissions.

## 9. Decision and Environment Transition Checklist

**Use dev mode only** when you need a disposable Vault, are learning VaultTemplate, or are quickly testing KV, AppRole, Transit, PKI, and error handling. Only put mock data into the lab; document bootstrap steps because all dev state can be lost on restart.

**Prepare a non-dev lab** when you want to verify real init/unseal procedures, volume permissions, TLS validation, backup/restore, and restart behavior. A non-dev lab can consist of a single node to reduce complexity, but you must explicitly note that it does not provide HA.

**Evaluate before real operations** using these questions:

- Is storage protected and genuinely recoverable? Have backups been **restore-tested**?
- Are the seal model (Shamir or auto-unseal) and key custody responsibilities clearly defined?
- Have DNS, TLS, CA/trust stores, and internal networking been designed for both Vault and Spring Vault clients?
- Does each workload have an auth method and least-privilege policy; do tokens/leases have issuance, renewal, and revocation strategies?
- Does HA meet operational goals, and have failover/quorum scenarios been tested?
- Have auditing, telemetry, alerting, incident logging, and upgrade procedures been verified?
- Are there Spring Vault integration test scenarios covering **403**, **404**, **sealed**, timeouts, expired tokens, TLS, and each used secrets engine?

**Remember:** The core difference is not whether **VaultTemplate can call the API**. Dev mode accelerates API learning; an operational Vault must safeguard data, workload identities, key/token/lease lifecycles, recoverability, and overall service availability. Moving from dev to non-dev is therefore an architectural, security, and operational change—not merely swapping **VAULT_ADDR**.
