# Initializing, Sealing, and Unsealing Vault in a Dedicated Administrative Lab

> **Chapter:** System API  
> **Topic:** Initializing, sealing, and unsealing in a dedicated administrative lab  
> **Context:** The **SPRING_VAULT** module teaches Java applications to use `VaultTemplate`, workload authentication, authorization policies, KV secrets, tokens/leases, Transit, and PKI. This lesson shifts to the **HashiCorp Vault operator role**: understanding server states and the system APIs `/sys/init`, `/sys/seal-status`, `/sys/unseal`, and `/sys/seal`. These are strictly administrator workflows; normal Spring Vault applications only consume services once Vault is ready.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **uninitialized**, **initialized but sealed**, **unsealing**, and **unsealed** states.
2. Explain why Vault requires one-time *initialization* per storage backend and *unsealing* after each restart with Shamir seal.
3. Practice `vault operator init`, `vault operator unseal`, and `vault operator seal`, and accurately observe state via the CLI/HTTP API.
4. Understand Shamir threshold/shares and the differences among **unseal key shares**, **recovery key shares**, and the **initial root token**.
5. Identify `sudo` requirements on `sys/seal`, isolate admin APIs from Java workload tokens, and keep key material out of logs.
6. Design an isolated lab scenario, test failure cases, monitor state, and assess the impact of sealing on Spring Vault services.

## 2. Why Does Vault Have a Sealed State?

Vault encrypts data in storage using a keyring. The keyring is protected by layered keys; when a server starts fresh, Vault lacks sufficient key material to unlock its data, so it starts in the **sealed** state. In this state, regular secret operations, application authentication, and most business APIs do not function.

```mermaid
stateDiagram-v2
    [*] --> Uninitialized: Fresh storage
    Uninitialized --> Sealed: Init once only
    Sealed --> Unsealing: Supply valid share (Shamir)
    Unsealing --> Unsealing: Threshold not yet met
    Unsealing --> Unsealed: Threshold met, decryption succeeded
    Unsealed --> Sealed: Seal / restart / severe storage error
    Unsealed --> Unsealed: Serve KV, Transit, PKI, Database APIs
    Unsealing --> Sealed: Reset share entry progress
```

In an **auto-unseal** configuration, Vault contacts a KMS/HSM or trusted seal mechanism to unlock automatically on startup; collecting Shamir shares on every server start is unnecessary. *Initialization* and *unsealing* are two distinct operations:

- **Initialization:** prepares the storage backend for a **new Vault cluster**, generating data-protection keys and bootstrap material; performed **once** per storage/cluster.
- **Unseal:** enables an **already initialized node** to decrypt data and serve requests. Shamir seal requires a threshold of key shares; auto-unseal uses an external seal mechanism.
- **Seal:** actively returns a node to the sealed state, discarding key material from memory; disrupts workloads depending on that node.
- **Restart:** does not erase data persisted on durable storage, though Shamir-sealed nodes must be unsealed again; auto-unseal attempts to unlock via KMS/HSM.

A running Vault process listening on its TCP port **does not mean** Vault is unsealed or ready to serve applications.

## 3. Distinguishing States and Response Codes

| State | `initialized` | `sealed` | Meaning for Workloads |
| --- | :---: | :---: | --- |
| Newly created storage | `false` | Usually `true` | Cannot enable KV/Auth/Transit yet; must initialize |
| Initialized, not yet unsealed | `true` | `true` | Cannot access secrets or perform normal logins |
| Entering shares, threshold unmet | `true` | `true` | `progress` increases, yet still cannot serve secrets |
| Successfully unsealed | `true` | `false` | Can serve requests, subject to HA/health/policy |
| Auto-unseal failing | `true` | `true` | Must resolve KMS/HSM or seal config; never re-initialize |

Key endpoints:

| HTTP API (default `/v1/` prefix) | HTTP method | Purpose | Vault Token Required? |
| --- | --- | --- | --- |
| `sys/init` | `GET` | Check whether initialized | No |
| `sys/init` | `POST` | Initialize fresh Vault storage | No; only when uninitialized and on root namespace |
| `sys/seal-status` | `GET` | Inspect seal type, progress, threshold, state | No |
| `sys/unseal` | `POST` | Submit **one** Shamir share or reset unseal progress | No ACL token used; requires valid key share |
| `sys/seal` | `POST` | Seal an unsealed Vault | Root token or token with `sudo` capability on path |
| `sys/health` | `GET` | Health/HA/standby status, HTTP code by role | Usually no |

Init/unseal/seal APIs operate in the **root namespace** in Vault Enterprise. In an HA cluster using shared storage, **initialize only one node for the shared storage backend**. Do not initialize each replica/pod separately, as doing so will conflict or fail once storage is already initialized.

### 3.1. Reading Seal Status via CLI and HTTP

```bash
# VAULT_ADDR must point to the authorized Vault instance to inspect.
vault status

# Unauthenticated endpoints:
curl --silent --show-error http://127.0.0.1:8200/v1/sys/init
curl --silent --show-error http://127.0.0.1:8200/v1/sys/seal-status
```

Example `sys/seal-status` JSON after initialization before meeting the unseal threshold:

```json
{
  "type": "shamir",
  "initialized": true,
  "sealed": true,
  "n": 3,
  "t": 2,
  "progress": 1,
  "recovery_seal": false
}
```

Meaning: `n=3` is total shares, `t=2` is the required threshold, `progress=1` means one share has been entered in the current unseal attempt; a **different** share is needed to finish. Once unsealing succeeds, `sealed=false` and `progress` resets to `0`.

`vault status` can return a non-`0` exit code when Vault is sealed; this is a status signal to classify rather than a CLI connectivity error.

## 4. Key Material and Privileges: Three Things That Are Not Interchangeable

| Component | Source | Proper Use | Must Not Be Mistaken For |
| --- | --- | --- | --- |
| **Unseal key shares** (Shamir) | `vault operator init` with Shamir seal | Key holders enter `threshold` shares to unseal and authorize quorum ops | Vault token for accessing KV or logging in |
| **Recovery key shares** (auto-unseal) | Init with auto-unseal | Quorum to authorize certain recovery/rekey/generate-root ops | Way to decrypt data on your own if KMS/HSM fails |
| **Initial root token** | Created on fresh cluster init | Bootstrap ACLs, auth methods, policies; then revoke/minimize use | Unseal key, recovery key, or default Java app credential |

**Shamir Secret Sharing** splits a secret into multiple shares. With 3 shares and threshold 2, **two distinct shares** are needed to unseal; entering the same share twice makes no progress. Production designs distribute shares across independent custodians/storage, avoiding a single person holding all shares.

Auto-unseal delegates key decryption to KMS/HSM; recovery keys act strictly as a **quorum authorization mechanism**. If the KMS/HSM key is permanently lost, recovery shares alone cannot replace the seal mechanism to decrypt data. Protect the seal backend keys and access permissions as a critical dependency.

Watch out for the word "root": the **root key in the encryption architecture**, the **initial root token** used for ACLs, and Vault's **root namespace** are three distinct concepts.

## 5. Setting Up an Isolated Admin Lab

This exercise must run against a **fresh Vault instance dedicated to the lab**, never a production cluster or an environment used by other Java workloads. Calling `seal` breaks every client relying on the sealed node. Use synthetic data, a local backend, and loopback connectivity.

### 5.1. Why Not Use `vault server -dev` to Learn Init?

Vault `-dev` is built for development: the server auto-initializes and auto-unseals with a pre-created root token and non-persistent storage. Hence, it is unsuitable for practicing **`init → unseal → seal → unseal`** as in real operations.

A single-node Shamir lab can use **Integrated Storage (Raft)**. Sample `vault-lab.hcl` config (for learners to set up on their own lab machine):

```hcl
ui = true
disable_mlock = true

storage "raft" {
  path = "/tmp/vault-system-api-lab/raft"
  node_id = "lab-node-1"
}

listener "tcp" {
  address = "127.0.0.1:8200"
  tls_disable = true  # ONLY for a local lab over loopback
}

api_addr = "http://127.0.0.1:8200"
cluster_addr = "http://127.0.0.1:8201"
```

This example uses unencrypted HTTP **strictly on `127.0.0.1` in an isolated lab**. Production must use HTTPS listeners, TLS certificate verification, and protected network paths to Vault. Never copy `tls_disable=true` into shared environments.

Start in a dedicated terminal:

```bash
vault server -config=vault-lab.hcl
```

In another terminal (e.g., POSIX shell):

```bash
export VAULT_ADDR="http://127.0.0.1:8200"
vault status
```

In Windows PowerShell, the equivalent environment variable assignment is `$env:VAULT_ADDR = "http://127.0.0.1:8200"`. In a fresh lab, expected initial status is `Initialized: false`, `Sealed: true`.

**Precondition before init:** verify you are targeting the exact right instance, fresh storage, and no dependent workloads exist. If `initialized=true`, stop initialization and **never delete the storage directory to force a rerun**. Doing so can destroy all stored secrets and keys.

## 6. Initializing Vault Once

### 6.1. CLI: Choosing Total Shares and Threshold

In the isolated lab, run:

```bash
vault operator init -key-shares=3 -key-threshold=2
```

Vault generates key shares and the **initial root token**. Never copy those values into documentation, logs, tickets, shell history, or repositories. Store them through controlled secure channels aligned with each share's custody.

The illustrative placeholders below are **not real keys**:

```text
Unseal Key 1: <protected-share-1>
Unseal Key 2: <protected-share-2>
Unseal Key 3: <protected-share-3>
Initial Root Token: <securely-handed-off-root-token>
```

For real systems, enforce custody workflows, policy-defined thresholds, verified PGP public keys, and output-protection flags like `-pgp-keys` and `-root-token-pgp-key`. Avoid giving all shares to one person or storing shares and the root token together in one unprotected file.

### 6.2. HTTP API: GET and POST `/sys/init`

```http
GET /v1/sys/init HTTP/1.1
Host: 127.0.0.1:8200
```

Before initialization, example response:

```json
{"initialized": false}
```

Matching the CLI command, Shamir init API payload:

```http
POST /v1/sys/init HTTP/1.1
Host: 127.0.0.1:8200
Content-Type: application/json

{
  "secret_shares": 3,
  "secret_threshold": 2
}
```

**Choose one method (CLI *or* API).** If you already initialized via CLI, do not call POST init again. The API requires `secret_threshold <= secret_shares` and works only on uninitialized storage. The response returns key shares (e.g., `keys`, `keys_base64`) plus `root_token` (or PGP-encrypted equivalents when PGP is used); treat **the entire init response as top secret**.

A common error on a second POST init is "Vault is already initialized". This is never an error to fix by wiping storage. Return to checking status and proceed to unseal.

## 7. Unsealing by Shamir Threshold

After Shamir init, Vault remains `sealed=true`. Holders of **two different shares** unseal in any order. Prefer the interactive CLI so shares **do not appear in command history**:

```bash
vault operator unseal
# CLI prompts: Unseal Key (will be hidden): [key holder enters privately]

vault status
# Expected: Sealed: true, Unseal Progress: 1/2

vault operator unseal
# Second key holder enters the second share.

vault status
# Expected: Initialized: true, Sealed: false
```

If threshold is 2/3, **do not** enter the third share after unsealing already succeeded. `progress` is not the total shares in existence; it tracks the current unseal attempt.

Equivalent HTTP API for **each** share (using an admin client that keeps secret payloads out of shell history):

```http
POST /v1/sys/unseal HTTP/1.1
Host: 127.0.0.1:8200
Content-Type: application/json

{"key": "<one-valid-unseal-share>"}
```

Response while threshold is not yet reached may include:

```json
{
  "sealed": true,
  "n": 3,
  "t": 2,
  "progress": 1
}
```

Once threshold is met, `"sealed": false` and `progress=0` are returned. To **clear shares entered so far in the current attempt** without re-initializing:

```http
POST /v1/sys/unseal HTTP/1.1
Host: 127.0.0.1:8200
Content-Type: application/json

{"reset": true}
```

CLI equivalent: `vault operator unseal -reset`. Resetting unseal progress **does not delete data, revoke tokens, or rotate keys**. Never pass `migrate=true` unless executing a documented, thoroughly evaluated seal migration workflow.

### 7.1. Multi-Node Clusters

With Shamir seal, nodes sharing the same cluster storage are **initialized once**, yet each sealed node must be **unsealed individually** to threshold. Vault does not automatically share unseal progress across nodes. In an HA cluster, standby/active status also depends on Raft quorum, leader election, and network/TLS setup; `sealed=false` on one node does not prove the whole cluster is ready.

## 8. Intentional Sealing in the Admin Lab

`seal` is a privileged operation that stops Vault from serving most requests, requiring a subsequent unseal. Before executing, ensure this is a **dedicated lab** with sufficient unseal shares on hand; never use this command as a periodic health check.

```bash
# Use an authenticated LAB admin session authorized to seal:
vault operator seal

# Status check only, does not require seal permission:
vault status
```

Expected result `Sealed: true`; calls for KV, Transit, PKI, or database credentials from workloads fail against the sealed node.

Corresponding API:

```http
POST /v1/sys/seal HTTP/1.1
Host: 127.0.0.1:8200
X-Vault-Token: <authorized-admin-token>
```

`POST sys/seal` requires a **root token** or a token with **`sudo`** capability on the path, typically alongside `update` for HTTP POST. In HA, the endpoint seals only the active node; standby procedures follow specific operational docs. `seal` differs from `step-down`: step-down transfers HA active leadership without sealing the node.

After sealing, run `vault operator unseal` twice with two valid shares to bring the Shamir lab node back to `Sealed: false`. **Do not initialize a second time.**

## 9. ACLs and the Admin/Workload Privilege Boundary

Early operations when Vault is uninitialized/sealed use different controls from standard ACLs: unsealing uses **quorum shares**, not workload tokens. Once Vault is unsealed, `sys/seal` is a privileged endpoint.

Example policy granting **seal-only permission** on an unsealed Vault for strictly managed operators:

```hcl
path "sys/seal" {
  capabilities = ["update", "sudo"]
}
```

Operations can install the policy using an admin identity authorized to manage policies:

```bash
vault policy write lab-seal-operator lab-seal-operator.hcl
```

`sudo` is a special capability; never attach this policy to a Java application's Kubernetes Auth or AppRole identity that only uses KV/Transit/PKI. After bootstrapping finishes, retain only necessary admin identities; safely revoke the initial root token once policies/auth are in place and a break-glass procedure is tested.

| Role | Read `sys/seal-status` | `sys/init` | Enter Shamir share `sys/unseal` | Seal `sys/seal` | Read KV/Transit/PKI |
| --- | --- | --- | --- | --- | --- |
| Java workload | Possible, no token needed | **Do not perform** | **Do not perform** | No | Per policy |
| Bootstrap admin | Yes | Fresh storage only | If holding a share | If root/sudo authorized | Per assignment |
| Key custodian | Yes | Does not init unilaterally | Holds and enters own share | Not by default | Not by default |
| Operator with `lab-seal-operator` | Yes | Not by default | Not merely by having seal policy | Yes | Not by default |

This is a **recommended role split and workflow**. `sys/init` and `sys/unseal` are not protected by standard ACL policies before Vault is ready; add network restrictions, mTLS where applicable, infrastructure ACLs, distributed share custody, and operational auditing. Never equate "requires no Vault token" with "safe to expose to the Internet".

## 10. Auto-Unseal: How It Differs from the Shamir Lab

With auto-unseal, Vault's seal configuration points to a **KMS/HSM** or trusted decryption service. On startup, Vault contacts the seal backend automatically to unlock data. Initialization typically outputs **recovery shares** for quorum operations; applications never obtain these shares.

```mermaid
sequenceDiagram
    participant Node as Vault node
    participant Seal as KMS/HSM (seal backend)
    participant Ops as Operator
    Node->>Node: Start (initialized=true, sealed=true)
    Node->>Seal: Request decrypt sealed key
    alt KMS/HSM available, policy valid
        Seal-->>Node: Decryption succeeded
        Node->>Node: sealed=false
    else KMS/HSM unavailable / key deleted
        Seal-->>Node: Error or unable to decrypt
        Node->>Ops: Remains sealed, reports error
    end
```

Key notes:

- **Recovery keys do not replace the unseal mechanism.** If the KMS/HSM key is permanently deleted or inaccessible, recovery shares alone cannot decrypt Vault data.
- When an operator **actively seals** an auto-unsealed Vault, re-opening follows specific rules: Vault may remain sealed until a restart or an appropriate unseal/API action per configuration. Do not assume calling seal immediately auto-unseals seconds later.
- Never convert a Shamir lab to auto-unseal by casually adding a KMS block. Seal migration requires a dedicated workflow with `-migrate` flags, quorum, and verification.
- Monitor availability, IAM policies, KMS keys, encrypt/decrypt permissions, audit logs, and seal-backend recovery before attempting migration or rotation.

In multi-node production, auto-unseal removes manual share entry on restarts while making Vault tightly dependent on the seal service. That is an operational trade-off, not a security bypass.

## 11. Connection to Spring Vault and Java Workloads

Spring Vault applications use `VaultTemplate` to fetch KV secrets, Transit encryption, PKI certificates, or database credentials. They **must never** run `operator init/seal/unseal` inside `@PostConstruct`, startup hooks, readiness probes, scheduled tasks, or HTTP controllers.

When Vault is sealed:

- `VaultTemplate` requests requiring auth or secrets fail, typically with HTTP 503 or connection/login errors because the node is not serving.
- Existing tokens and leases do not unseal Vault. KV reads and dynamic secret issuance cannot succeed while the node is sealed.
- With HA and routing, applications might still be served by another healthy node; distinguish **single-node** state from **cluster-wide** availability.
- After unsealing, applications may need to refresh connections, tokens/sessions, or perform bounded retries; never store sensitive plaintext fallbacks.

### 11.1. Read-Only Status Inspection in Java

Because `sys/seal-status` is an **unauthenticated** endpoint, an independent HTTP client can inspect it. Spring example using `RestTemplate`, Jackson `JsonNode`, and a configured HTTPS URI:

```java
import java.net.URI;

import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.web.client.RestTemplate;

public final class VaultSealStatusProbe {

    public record Snapshot(
            boolean initialized, boolean sealed, int progress, int threshold) {}

    private final RestTemplate http;
    private final URI sealStatusUri;

    public VaultSealStatusProbe(RestTemplate http, URI vaultBaseUri) {
        this.http = http;
        this.sealStatusUri = vaultBaseUri.resolve("/v1/sys/seal-status");
    }

    public Snapshot read() {
        JsonNode data = http.getForObject(sealStatusUri, JsonNode.class);

        if (data == null
                || !data.has("initialized")
                || !data.has("sealed")) {
            throw new IllegalStateException(
                    "Vault returned an incomplete seal status");
        }

        return new Snapshot(
                data.path("initialized").asBoolean(false),
                data.path("sealed").asBoolean(true),
                data.path("progress").asInt(0),
                data.path("t").asInt(0)
        );
    }
}
```

Usage example with `https://vault.example.internal` and a `RestTemplate` trusting Vault's CA:

```java
VaultSealStatusProbe probe = new VaultSealStatusProbe(
        new RestTemplate(),
        URI.create("https://vault.example.internal")
);

VaultSealStatusProbe.Snapshot status = probe.read();
boolean canAttemptVaultWork =
        status.initialized() && !status.sealed();
```

`canAttemptVaultWork` is only a preliminary check. It does **not** substitute for HA health checks, connectivity/auth, TLS verification, ACL policies, or real operation checks. When the status request fails, report `UNKNOWN/NOT_READY` to monitoring; never default to `sealed=false`. In many architectures, `sys/health` with node/HA flags is a better readiness source.

**Why not use `VaultTemplate` to manage sealing?** `VaultTemplate` is configured for application authentication and business Vault calls. A sealed instance may not support normal login flows; giving operator permissions to a workload's `VaultTemplate` both violates separation of purpose and widens risk.

### 11.2. Reading Health Status Requires Understanding HTTP Codes

By default, `GET /v1/sys/health` distinguishes:

| Case | Typical Default HTTP Code |
| --- | --- |
| Active, initialized, unsealed | `200` |
| Standby node | `429` |
| DR secondary | `472` |
| Performance standby | `473` |
| Uninitialized | `501` |
| Sealed | `503` |

Vault allows customizing status codes and parameters like `standbyok` and `perfstandbyok`; reverse proxies can also alter what clients observe. Therefore, do not assume every non-`200` code means the cluster is broken. Configure probes specifically for node liveness, node readiness, or service-wide availability.

## 12. Lab Verification: Observing Before and After Seal

**Scenario:** a fresh single-node Shamir Vault environment where operations serve purely to learn the System API. The learner acts as operator; a test app acts as the Java workload.

| Step | Action | Expected State/Result |
| --- | --- | --- |
| 1 | Start Vault with fresh storage, `vault status` | `initialized=false`, `sealed=true` |
| 2 | `GET /v1/sys/init` | `{"initialized":false}` |
| 3 | `vault operator init -key-shares=3 -key-threshold=2` | Generates three shares and initial root token; store securely |
| 4 | `GET /v1/sys/seal-status` | `initialized=true`, `sealed=true`, `t=2`, `n=3`, `progress=0` |
| 5 | First custodian enters share 1 via `vault operator unseal` | `progress=1`, still sealed |
| 6 | Second custodian enters a different share | `sealed=false`, `progress=0` |
| 7 | Lab admin enables test KV and workload reads a dummy value | Succeeds when policy allows |
| 8 | Authorized operator runs `vault operator seal` | `sealed=true`; workload KV reads fail |
| 9 | Re-enter 2 shares via interactive CLI | Node unseals; workload resumes operating |
| 10 | Call `POST /v1/sys/init` a second time | Rejected because already initialized |
| 11 | Attempt seal using regular workload token | Rejected due to lacking root/sudo |
| 12 | Verify `sys/seal-status`, audit/metrics, and lab cleanup | Accurate state, zero shares/tokens leaked in logs |

**You can add a dummy KV secret for Step 7:**

```bash
# Perform only once Vault is unsealed; lab admin configured auth/policy.
vault secrets enable -path=kv -version=2 kv
vault kv put kv/lab marker=healthy
vault kv get kv/lab
```

Running `vault kv get` before and after a seal/unseal cycle on the **same durable storage** proves data persists across unsealing; sealing is not data deletion. However, workload clients may read `kv/data/lab` only if policy allows; never use the initial root token as the application runtime token.

### 12.1. Completion Criteria

- **One-time correctness:** initialized the right storage/cluster once; no re-init after restart/seal.
- **Threshold correctness:** one share is insufficient; two distinct shares unseal in a 2/3 lab.
- **Privilege correctness:** workload tokens cannot seal; operators hold only granted rights; shares are stored separately.
- **Data correctness:** dummy secret remains intact after seal/unseal on durable storage.
- **Error-handling correctness:** while sealed, clients see observable errors and recover after unseal without falling back to plaintext.
- **Security hygiene:** zero tokens/shares in Git, logs, screenshots, chat, or test reports; retain only redacted state evidence.

## 13. Common Errors and Investigation

| Symptom | Likely Cause | Safe Resolution |
| --- | --- | --- |
| `Vault is already initialized` | Storage already initialized | Read status only, proceed with unseal or configuration; **never wipe storage** |
| `vault operator init` fails | Wrong instance targeted, storage/quorum unready, or misconfiguration | Check Vault address, storage backend, and server logs; avoid blind retries |
| Unseal progress does not advance | Invalid share, duplicate share, or malformed input | Verify the instance's exact share set and each custodian |
| Unseal progress resets | Operator called reset, node restarted, or re-sealed | Check audit/process logs; re-enter valid shares |
| `sealed=true` after Shamir restart | Must be unsealed again by design | Execute share quorum procedure for the node |
| `sealed=true` with auto-unseal | Cannot reach/decrypt via KMS/HSM, IAM changed, or key altered | Inspect seal backend, permissions, network; never treat recovery shares as unseal keys |
| `sys/seal` returns 403 | Token lacks root/sudo | Verify operator identity and policy; avoid using workload tokens |
| KV/Transit returns 503 | Vault sealed or experiencing outage | Check status/health, bounded retries; never cache plaintext fallbacks |
| Node `sealed=false` yet app still fails | HA/standby, login, ACL, TLS, or network issue | Evaluate `sys/health`, auth, and exact path; never assume Vault works from one flag |
| Lost too many Shamir key shares | Cannot reach unseal threshold | Trigger pre-planned recovery workflow; never re-init over existing data |
| Auto-unseal KMS key permanently lost | Seal backend cannot decrypt root key | Potentially unrecoverable incident; protect KMS/HSM key lifecycle separately |

## 14. Monitoring and Protecting Administrative Actions

- Track `initialized`, `sealed`, `progress`, `type`, health/HA role, and post-restart recovery time.
- Alert when a node seals outside maintenance windows; distinguish intentional `seal`, restarts, and KMS/HSM outages.
- Restrict network paths to admin APIs and key storage systems; use HTTPS/mTLS or dedicated management channels where appropriate.
- Control `sys/seal` access to a small operator group with approved change workflows; never grant `sudo` to Java workloads.
- Treat root tokens as highest-privilege credentials; minimize reliance after bootstrap and protect `generate-root`/`rekey` procedures.
- Manage custodians/key shares under organizational policy with independent storage, handover procedures, and tested recovery drills.
- Audit administrative operations and retain events per policy without logging shares, root tokens, or init responses.
- In Spring Vault, track 403/503 rates, latency, token renewals, secret leases, and application behavior when Vault is unavailable.

## 15. Self-Review Questions

1. Why can a Vault process start successfully yet a Java application still fail to read a KV secret?
2. In a 3/2 Shamir setup, can one operator with one share unseal Vault alone? Why?
3. Does re-initializing Vault recover a sealed node? What is the risk?
4. Can a root token substitute for an unseal key or recovery key?
5. Why should a Java workload token never have `sudo` on `sys/seal`?
6. Can auto-unseal recover Vault if the underlying KMS key is permanently deleted?
7. In HA, does `sealed=false` on one node guarantee all workloads can access Vault?
8. Why must a health probe understand `429`, `501`, and `503` instead of only checking `200`?
9. If an incorrect unseal share is entered, does resetting progress erase ciphertext in storage?
10. What test demonstrates that sealing does not delete KV secrets while temporarily blocking access?

## 16. Official References

- [HashiCorp Vault — Seal/Unseal concepts](https://developer.hashicorp.com/vault/docs/concepts/seal)
- [HashiCorp Vault — `/sys/init` HTTP API](https://developer.hashicorp.com/vault/api-docs/system/init)
- [HashiCorp Vault — `/sys/unseal` HTTP API](https://developer.hashicorp.com/vault/api-docs/system/unseal)
- [HashiCorp Vault — `/sys/seal` HTTP API](https://developer.hashicorp.com/vault/api-docs/system/seal)
- [HashiCorp Vault — `/sys/seal-status` HTTP API](https://developer.hashicorp.com/vault/api-docs/system/seal-status)
- [HashiCorp Vault — `/sys/health` HTTP API](https://developer.hashicorp.com/vault/api-docs/system/health)
- [HashiCorp Vault — Operator init command](https://developer.hashicorp.com/vault/docs/commands/operator/init)
- [HashiCorp Vault — Operator unseal command](https://developer.hashicorp.com/vault/docs/commands/operator/unseal)
- [HashiCorp Vault — Operator seal command](https://developer.hashicorp.com/vault/docs/commands/operator/seal)
- [Spring Vault — Reference Documentation](https://docs.spring.io/spring-vault/reference/)
