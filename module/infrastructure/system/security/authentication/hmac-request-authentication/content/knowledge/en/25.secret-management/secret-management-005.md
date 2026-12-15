# Secret Injection in Secret Management for HMAC Request Authentication

## Learning Objectives

After this lesson, you can:

- Explain **secret injection** as the process of delivering an HMAC shared secret to **the right workload, at the right time, with the right permission scope**, rather than embedding the secret directly in source code, images, public configurations, or HTTP requests.
- Draw the **trust boundary** from secret manager/KMS, workload identity, and orchestrator/sidecar to the Java process and HMAC verifier; indicate which data is trusted before vs. after request verification.
- Compare **environment variables**, **mounted secret files/volumes**, **secret manager SDK pulls**, **sidecars/agents**, and **KMS/HSM key handles** across exposure risk, rotation updates, latency, availability, and auditability.
- Specify a concrete injection contract: the HMAC-SHA256 secret is **32 raw bytes**, identified by `(environment, audience, clientId, keyId)`, loaded from a **trusted deployment-supplied file path**; **never** accept secrets or paths from the client.
- Write Java 17+ code that reads bounded raw secret bytes from a volume, checks key state, computes HMAC via `javax.crypto.Mac`, compares full 32-byte tags using `MessageDigest.isEqual`, and fails securely when secrets are missing or malformed.
- Distinguish **rotating secret material** from updating files/config: a new secret has a **new key ID**, requiring ordered client/verifier rollout, hard revocation, cache invalidation, and a replay namespace not split by key version.
- Design bootstrapping, secret lifetime, fail-closed handling, logging/redaction, backups, incident response, and injection testing across multiple replicas behind proxies/gateways.
- Connect secret injection to **canonical HTTP requests**, timestamp/nonce replay protection, and the distinction between **authentication** and **authorization**.

**Context:** This lesson belongs to the **Secret management** chapter, directly covering **Secret injection**, in module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module targets HTTP request authentication using HMAC with a **shared secret** and a **canonical request** containing method, URI, and signed headers/body; learners practice signature verification, timestamp/nonce replay protection, key rotation management, proxy/gateway testing, and distinguishing authentication from authorization. This lesson focuses on **how the secret enters the process** so the HMAC verifier can use the right secret without expanding the secret exposure surface.

> The name `hmac-injection-v1` as well as the illustrative environments, services, secret paths, HTTP headers, and lifecycle in this lesson are **custom-defined** by us, not a standard authentication scheme. No real production secrets, credentials, tokens, or API keys are embedded in the examples.

## 1. What Is Secret Injection? Not Just “Reading an Environment Variable”

In HMAC authentication, client and verifier share the capability to use a **shared secret**. Given request message `M`:

\[
tag = \operatorname{HMAC\text{-}SHA256}(K, M)
\]

`K` is the secret; `M` is the **canonical bytes** agreed between client and server. The HMAC tag may travel over HTTP, yet **`K` must never be sent as a header on each request**.

Secret injection addresses **delivering `K` to the right process at the right time**, over a channel governed by access policies, access auditing, rotation, and revocation. Questions that must be answered:

1. **Who** has permission to read the secret (service identity, cluster namespace, account, client)?
2. **Where** is the secret stored, and is it encrypted and lifecycle-managed?
3. **How** does the process receive the secret: file, environment, API response, or provider handle?
4. **In which copies** does the secret exist: deployment manifests, process memory, logs, crash dumps, telemetry, backups?
5. When a key is rotated or revoked, **how quickly and consistently** do all replicas receive the update?
6. If the secret cannot be loaded or key state cannot be determined, **are requests rejected** or does the system accidentally fall back?

### A Request Must Never “Inject a Secret” Into the Server

Wrong:

```http
POST /v1/orders HTTP/1.1
X-Client-Id: partner-17
X-Shared-Secret: <plaintext-secret>
X-Signature: <tag>
```

Putting the secret inside every request **breaks the HMAC shared-secret authentication model** because the secret traverses HTTP layers, tracing, proxies, and may be logged. HMAC must work like this:

```text
Trusted secret source -> injected K -> HMAC verifier
Client request        -> keyId + signature + signed request data
                                       |
                                       v
                      Scoped key lookup -> HMAC(K, canonicalBytes)
                                                   |
                                                   v
                                             Compare tags
```

**`clientId`/`keyId` on the wire are untrusted metadata used to locate a candidate key record**, not proof of who the caller is. **Only after the HMAC matches** may the principal from the key record be attached.

## 2. Threat Model: Protecting the Secret on Its Way to the JVM

Secret injection spans more trust boundaries than the HMAC comparison itself. Some threat actors and targets:

| Actor / scenario | Possible behavior | What must be protected |
|---|---|---|
| Internet attacker | Sends forged `keyId`, malformed headers, large bodies to trigger lookups | Must not pick arbitrary paths/secrets; must not bypass verification |
| Legitimate client A | Has its own secret, tries to probe B's key | Must not look up secrets outside owner/scope |
| Reader of repo / CI logs | Hunts for secrets in config files, variables, artifacts | Never hardcode, redact CI, limit permissions and retention |
| Co-located container on host | Searches shared filesystem, process env, or volumes | Isolation, dedicated mounts, permissions, and runtime hardening |
| User with pod `exec`/debug access | Reads env, files, process memory | RBAC, auditing, restrict shell/ephemeral containers |
| Node/root compromise | Reads volumes, RAM, agent caches, dumps | Shrink blast radius; never promise process memory is secret from root |
| Faulty or over-privileged sidecar/agent | Delivers wrong secret, leaks responses or caches | Workload identity, TLS, policies, log redaction |
| Stale cache after revocation | Continues verifying with a revoked secret | Hard deadlines, invalidation, fail closed when state is untrusted |
| Old backups/snapshots | Restores stale key states or revoked material | Restore policies, versions/tombstones, and auditing |

**Security assumption:** a process holding a raw HMAC key **can compute MACs with that key**. Secret injection **cannot** keep a key completely safe if the host/JVM itself is fully compromised. The goal is to **minimize copies**, **restrict access**, and **limit validity windows**.

### Trust Boundary Diagram

```mermaid
flowchart LR
    O["Security operator / automated issuer"] --> S["Secret manager / KMS<br/>policy + version + audit"]
    I["Workload identity<br/>service account / machine identity"] --> S
    S --> A["Trusted injector<br/>orchestrator / agent / SDK"]
    A --> F["Scoped secret material<br/>read-only mount / provider handle"]
    F --> J["Java HMAC verifier<br/>in-memory key registry"]
    R["Untrusted HTTP request<br/>clientId + keyId + sig"] --> G["Trusted ingress<br/>header/body/target validation"]
    G --> J
    J --> N["Shared atomic nonce store"]
    J --> B["Authenticated principal<br/>backend authorization"]
    X["Attacker-controlled keyId/path/header"] -. "MUST NOT choose secret source" .-> F
```

The dashed line is labeled **forbidden**: `keyId` from HTTP selects only **a pre-provisioned/allowlisted entry** in the key registry, never becoming a file path, KMS secret name, or environment variable name directly.

## 3. Secret Material, Secret Reference, and Key ID Must Be Separated

Three concepts that are commonly confused:

| Concept | Example | Can it be public to callers? | Role |
|---|---|---|---|
| **Secret material** | 32 raw random bytes | **No** | HMAC key `K` |
| **Secret reference** | `/var/run/secrets/hmac/k2.bin` or provider resource ID | Only in trusted config; must not be caller-controlled | Locates injection source |
| **Key ID** | `k2` | May appear in Authorization | Selects key record within namespace |
| **Client ID** | `partner-17` | May appear in Authorization | Lookup claim, not yet authenticated |
| **Authenticated principal** | `svc:partner-17` | Server-created after verification | Basis for authorization checks |
| **HMAC tag** | 32 bytes → 43-char Base64URL | Sent over HTTP | Cryptographic proof over canonical message |

A key record can look like:

```text
KeyRef(
    environment = "production",
    audience    = "orders-api",
    clientId    = "partner-17",
    keyId       = "k2"
)
  -> SecretSourceRef   = trusted deployment configuration
  -> KeyState          = ACTIVE / VERIFY_ONLY / REVOKED
  -> VerifyDeadline    = server-controlled
  -> Principal         = svc:partner-17
  -> SecretMaterial    = 32 raw bytes (or non-exportable handle)
```

**Critical invariant:** `KeyRef` must immutably identify one secret material + algorithm policy. **A new secret must get a new key ID**, never overwriting the old secret under the same ID. If verifier A caches old secret k2 while verifier B reads new secret k2, requests will pass/fail inconsistently across replicas and break revocation guarantees.

### Why Not Concatenate `keyId` Directly Into a Path?

Wrong:

```java
// WRONG: caller controls keyId, dictating which file is read.
Path keyFile = Path.of("/secrets/" + request.keyId() + ".txt");
byte[] key = Files.readAllBytes(keyFile);
```

Besides path traversal and DoS, this bypasses **environment, audience, client ownership, and lifecycle policy**. Even with a strict key ID regex, requests must never choose the secret source.

Correct: look up only within a **pre-provisioned registry from trusted config**, for example:

```text
(KeyRef(production, orders-api, partner-17, k1)) -> allowed source k1.bin
(KeyRef(production, orders-api, partner-17, k2)) -> allowed source k2.bin
Unrecognized KeyRef -> reject (no fallback, no filesystem scan)
```

**Filenames in this table are deployment details, never dynamically constructed from requests.**

## 4. Injection Sources: Environment, File, Agent, or KMS?

No single mechanism fits every system. Choose based on runtime capabilities and threat model, while ensuring **controlled provisioning, identity, key versioning, permissions, rotation, and fail-closed behavior**.

| Secret delivery method | Advantages | Risks / limitations | Suitable when |
|---|---|---|---|
| Environment variable **holding the secret itself** | Easy to use, common in runtimes/serverless | Exposed via diagnostics/process inspection/dumps, child processes; usually does not refresh in-process; easily copied into logs | Small setups with tight policies and no better source |
| Environment variable **holding only the path** | Keeps secret bytes out of env; Java-friendly | App still reads file, path must be trusted, mounts/perms can be misconfigured | Containers with secret volumes or agents |
| **Read-only mounted secret file** | File/volume permissions, keeps material out of images, updatable via controlled mounts | Pod/node/sidecar can read, mounted secret is still plaintext to process; requires reload/permissions | Kubernetes/VMs with dedicated volumes |
| Secret manager SDK pull | Workload identity + IAM, versioning/auditing, fetched on demand | Bootstrap credentials, network/quota/latency/outage, local cache and plaintext handling | Services with a governed secret backend |
| Agent/sidecar file injection | Simpler app; agent handles identity, renewal, templating | Agent adds privileges/attack surface, refresh semantics and races, filesystem sharing | Many workloads sharing a secret distribution platform |
| KMS/HSM **non-exportable key** | Keeps raw key out of JVM when provider/operation supports it | Not all KMSs support HMAC/verify with matching algorithms; network/cost/permissions | High-sensitivity keys with compatible MAC/verify services |
| Encrypted config in image/repo | Appears easy to deploy | Still must inject the **decryption key**, build/log/backup/access-control risks | Only with formal envelope encryption and auditing |

### Environment Variables: The Issue Is More Than the Variable Name

`HMAC_SECRET` containing plaintext is the quickest route, yet offers no security magic: environment variables live in process space, can be read by debuggers/admins, propagate to child processes, and may appear in crash reports depending on configuration.

**Avoid** patterns like:

```bash
# DO NOT DO THIS WITH REAL SECRETS:
export HMAC_SECRET="raw-secret-visible-in-terminal-history"
java -DHMAC_SECRET="another-plaintext-secret" -jar app.jar
```

Problems span **shell history**, **command-line/process arguments**, CI config, incident investigations, and logs. Passing via `-D` system properties also exposes secrets on command lines; switching to `System.getProperty()` does not make it safer.

**This lesson's pattern:** the environment holds only the **path to the raw key file**, while secret bytes are injected via a volume. This reduces plaintext exposure in env vars, **not promising secrecy against anyone already authorized to read the container**.

## 5. Provisioning: Secrets Must Be Generated, Stored, and Issued with Exact Scope

A trustworthy workflow begins **before the JVM starts**.

### 5.1. Generating a New HMAC Secret

For this HMAC-SHA256 profile, choose **32 bytes from a CSPRNG** and provision through a secret manager/KMS. Thirty-two random bytes is a strong choice for an HMAC-SHA256 secret; never use user passwords or memorable strings as HMAC keys.

```java
import java.security.SecureRandom;

byte[] rawKey = new byte[32];
new SecureRandom().nextBytes(rawKey);
// Use only in an authorized provisioning tool/fixture.
// NEVER System.out.println(Arrays.toString(rawKey));
// NEVER hardcode or commit rawKey to repo.
```

`SecureRandom` provides appropriate byte output when provider/runtime and entropy sources are properly configured. Calling `nextBytes` does not replace policies protecting the result. When KMS/HSM creates keys, use the provider's key generation API so key material does not appear unnecessarily.

### 5.2. Choosing Identifiers and Access Permissions

Before issuing, define:

- `environment=production` vs. `sandbox` — never reuse secrets across environments.
- `audience=orders-api` — avoid sharing the same secret with another API where possible, and sign audience/domain separation.
- `clientId=partner-17` — an identified owner with clear principal mapping.
- `keyId=k2` — new version, **never reuse** old key IDs.
- `maySign`/`mayVerify` capabilities and verify/revoke deadlines.
- Identities of workloads allowed to **read** or **use** the key: does the verifier need plaintext? Should the signer only use its client-specific key?

**Least-privilege rule:** service A's verifier must not read service B's keys; sandbox workloads must not access production secrets; ordinary CI builds have no reason to read production HMAC keys.

### 5.3. Never Pass Secrets Through the Build Process

Build images from source code and dependencies; secret injection happens at **runtime/deployment**, never via `Dockerfile ARG`, committed `.env` files, image layers, test fixtures, or baked JARs.

```dockerfile
# Anti-pattern: secret appears in build context/layer.
# ARG HMAC_SECRET
# ENV HMAC_SECRET=$HMAC_SECRET
# COPY secrets/production.bin /app/production.bin

# Right direction: image contains NO secrets;
# runtime mounts secret volume with minimal read permissions.
```

Even if deleted in a later layer, an image layer or build cache may retain a copy. Audit pipelines, artifacts, SBOMs, and logging policies; never use `--build-arg` to “hide secrets.”

## 6. Kubernetes Secret Volume: A Practical Injection Pattern

One pattern is platform-managed **runtime mounting** of key material; the JVM receives only **paths** from trusted environment variables.

### 6.1. Illustrative Deployment Containing No Raw Secrets

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-hmac-verifier
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-hmac-verifier
  template:
    metadata:
      labels:
        app: orders-hmac-verifier
    spec:
      # Verify actual permissions under your runtime/storage driver.
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 2000
        fsGroup: 2000
      containers:
        - name: verifier
          image: registry.example.test/orders-hmac-verifier:1.0.0
          env:
            # PATHS, NOT raw secret bytes.
            - name: HMAC_K1_FILE
              value: /var/run/secrets/hmac/k1.bin
            - name: HMAC_K2_FILE
              value: /var/run/secrets/hmac/k2.bin
          volumeMounts:
            - name: hmac-key-material
              mountPath: /var/run/secrets/hmac
              readOnly: true
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              memory: "512Mi"
      volumes:
        - name: hmac-key-material
          secret:
            secretName: orders-partner17-hmac-keys
            defaultMode: 0440
            items:
              - key: k1.bin
                path: k1.bin
              - key: k2.bin
                path: k2.bin
```

**This illustrates topology only, not a production-ready manifest.** Image URLs, permissions, UID/GID, NetworkPolicies, service accounts, resource sizing, and `secretName` must match your infrastructure; secrets are provisioned outside this manifest. With distinct key owners, avoid packing **all tenant keys** into one volume mounted by an overly broad workload.

Practical points to verify:

- A Kubernetes **Secret object is not encrypted merely because `data` uses Base64**; Base64 is encoding, not encryption. You need RBAC, admission controls, encryption at rest in storage, node security, and auditing.
- The secret volume holds **plaintext raw bytes** wherever the container has read access. `readOnly: true` stops the app from writing to the mount, **not** the app or an in-process attacker from reading it.
- With non-root `runAsUser` and `defaultMode: 0440`, verify owner/group/permissions on your **exact runtime**; `fsGroup` may affect projected volume ownership per platform setup. Never assume readability just from reading YAML.
- Kubernetes secret volumes typically use **symlinks/atomic writers** for updates. If Java blindly rejects all symlinks with `NOFOLLOW_LINKS`, it can break valid volume updates; protect the mount root, deployment permissions, and data source at the **trusted orchestration boundary**.
- Mounts using **`subPath`** often do not receive automatic Secret updates via normal volume sync. Avoid `subPath` for updatable keys, or accept controlled restarts.
- Processes do not automatically **reload keys** when the underlying file changes. A JVM that reads a file once and caches it will keep using old bytes until reload, restart, or state invalidation.

### 6.2. Special Note on Bytes in Kubernetes Secrets

If a secret is provisioned as a **32-byte binary file**, when mounted, the contents of `k2.bin` are those exact **32 bytes**. Base64 syntax in Kubernetes API `data` is only **transport encoding for YAML/JSON**.

**Do not Base64-decode twice.** If the file contains 32 raw bytes, Java `Files.readAllBytes(path)` suffices. If the file instead contains **Base64 text** of the key, that is a **different data contract**: specify it explicitly and decode **exactly once** per contract, never guessing from length or charset.

This lesson's profile locks **raw binary 32 bytes**, never UTF-8 passwords or Base64 text.

### 6.3. Secret API/RBAC Must Not Be Overly Broad

Cluster API permissions to `get/list/watch secrets` can expose secrets outside the workload; never grant them broadly to applications that only need a **mounted volume**. Never give production secret-read access to CI runner or debug pod service accounts. NetworkPolicies, admission controls, and namespace isolation support — **never replace** — least privilege, encryption at rest, and node hardening.

## 7. Identity Bootstrapping and App Pull / Sidecar Patterns

A system with an external secret manager should never solve bootstrapping by hardcoding **another secret** inside the image.

### 7.1. App Pull from Secret Manager

```mermaid
sequenceDiagram
    autonumber
    participant W as Java workload
    participant I as Workload identity provider
    participant S as Secret manager / KMS
    participant R as Scoped Key Registry
    participant H as HMAC Verifier
    W->>I: Prove workload identity (bound audience/role)
    I-->>W: Short-lived workload credential / assertion
    W->>S: Authenticated TLS request for allowed key references
    S->>S: IAM/RBAC + namespace + purpose policy + audit
    alt Denied / missing / service unavailable
        S-->>W: Error
        W->>W: Fail startup or disable auth-dependent readiness
    else Allowed
        S-->>W: Secret version or non-exportable key handle
        W->>R: Load scoped immutable key entry + lifecycle
        R->>H: Provide allowed HMAC key by exact KeyRef
        H->>H: Rebuild canonical request and verify
    end
```

Key elements:

- **Short-lived identity** from workload attestation/service identity instead of hardcoded indefinite access keys.
- **TLS + server authentication**; never disable certificate verification when connecting to the secret manager.
- **Allowlisted secret reference scope** by service/tenant/env; never let HTTP `keyId` become a backend secret API name.
- **Auditing** of who read which key version, without writing plaintext keys to logs.
- **Bounded timeouts/retries/backoff**; when the secret manager fails, never use a “default dev secret” to keep accepting production requests.

### 7.2. Sidecar/Agent File Injection

An agent can fetch secrets on the app's behalf, write them to a protected file area, and assist rotation. However, the agent then becomes a **high-privilege component** needing hardening: provider authentication, template rendering, token renewal, cache permissions, telemetry, and refresh failures.

When the agent updates files, the app needs to know when to reload and **never read half-written keys**. Use **versioned immutable files / atomic symlink swaps** or provider snapshot reloads with validation, rather than inconsistently overwriting the same path/key ID.

### 7.3. KMS/HSM Non-Exportable Keys: Pros and Constraints

Some KMS/HSM/providers support **GenerateMac/VerifyMac** or equivalent for specific MAC algorithms; the JVM holds a **key handle** instead of the raw key, keeping raw secrets inside the provider.

However, **do not** assume every KMS offers the exact HMAC-SHA256 API, key types, or latency/quotas you need. Verify against the specific provider. Java's `SecretKeySpec(rawBytes,"HmacSHA256")` works only with raw key bytes; using non-exportable keys requires **provider integration or remote MAC/verify APIs**, not passing a key ID into `SecretKeySpec`.

A **shared secret between client and server** still leaves the client provisioning question: if the provider only lets the server use the key, the client still needs a compatible, authorized signing mechanism. Never switch casually to asymmetric signing without updating the threat model and protocol.

## 8. Java 17+: Reading Secrets Strictly from Mounted Files

The code goal is illustrating the **secret injection boundary**. Before handling HTTP traffic, deployment configures **two explicit paths** for `k1`/`k2` via `HMAC_K1_FILE` and `HMAC_K2_FILE`. External requests provide only `clientId`/`keyId` to look up keys in the preloaded registry, and **cannot construct new paths**.

### 8.1. Key Loading Policy

- Key file paths come from **trusted deployment config**, never from HTTP requests.
- Paths must be **absolute**, inside the operations-defined mount root such as `/var/run/secrets/hmac`.
- Files are mounted read-only and readable by the runtime process; before enabling readiness, verify files exist and contain exact **32 raw bytes** with no whitespace, BOM, or newline.
- If a secret is missing or invalid, startup **fails closed**; never generate a random secret to “save” the verifier, since clients won't share it and misconfigurations become hard to spot.
- Never convert secrets to `String`, print hex/Base64, or log exceptions containing raw keys or file contents.
- Keys load into a **registry with immutable identifiers**; each HTTP request looks up one `KeyRef`. Key states may be revoked per source of truth rather than relying solely on startup-cached bytes.

### 8.2. Reading the Injected File: File Size Must Match the Raw-Byte Contract

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

public final class MountedHmacKeyReader {
    // Path set below is decided by deployment, never by HTTP.
    private static final Path ROOT =
            Path.of("/var/run/secrets/hmac").toAbsolutePath().normalize();

    private MountedHmacKeyReader() {}

    public static byte[] readKeyFromEnvironment(String pathVariable)
            throws IOException {
        String rawPath = System.getenv(pathVariable);
        if (rawPath == null || rawPath.isBlank()) {
            throw new IOException("Missing trusted key path configuration");
        }
        Path configured = Path.of(rawPath);
        if (!configured.isAbsolute()) {
            throw new IOException("Secret path must be absolute");
        }
        Path path = configured.normalize();
        if (!path.startsWith(ROOT) || path.equals(ROOT)) {
            throw new IOException("Secret path outside allowed mount");
        }

        // Kubernetes projected secret files may be symlinks:
        // rely only on ROOT trusted via orchestration/permissions.
        if (!Files.isRegularFile(path) || Files.size(path) != 32L) {
            throw new IOException("Invalid mounted HMAC key file");
        }
        byte[] bytes = Files.readAllBytes(path);
        if (bytes.length != 32) {
            Arrays.fill(bytes, (byte) 0);
            throw new IOException("Invalid raw key byte length");
        }
        return bytes; // Caller owns mutable array and must manage it.
    }
}
```

**What this code checks:** absolute/normalized path within an allowlisted root, contract file size, **exact 32 raw bytes**, and startup failure if unmet. It **does not prove the file was not swapped** between `Files.size` and `Files.readAllBytes`, nor defend against an attacker with write permission on the mount root.

In production, mounts must come from **trusted infrastructure with no hostile writers**, using **versioned immutable sources** or providers with atomic semantics. To defend against symlink/path-race attacks where adversaries can write to the directory tree, use stronger OS/container controls, platform-safe file-opening APIs, and/or non-exportable key handles — not `Path.normalize()` alone.

### Never Store Secrets in `String`

Java `String` is immutable and offers no API guaranteeing all copies are erased from the heap. For raw 32-byte keys, use `byte[]`/`SecretKey` and minimize copies; still never promise **perfect zeroization**, as JVM/JIT/GC, `SecretKeySpec`, providers, crash dumps, and heap dumps may preserve copies.

If a secret manager returns formatted text, the parser must decode **exactly once**, verify canonical encoding, and limit the text's lifetime; never take `text.getBytes()` as the HMAC key when the contract specifies `base64(rawKey)`.

## 9. Java 17+: Verifier Using Injected Keys, Rejecting Client-Supplied Secrets

The self-contained example below combines file-based injection with a scoped key registry and HMAC verifier. To focus on injection, `HMAC_K1_FILE`/`HMAC_K2_FILE` are supplied by deployment; client/HTTP never sends file paths.

Profile `hmac-injection-v1`:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-2026-001
Authorization: HMAC-V1 client="partner-17", keyid="k2", ts="<epoch-seconds>", nonce="<22-char-base64url>", sig="<43-char-base64url>"

{"orderId":"O-42","amountMinor":120000}
```

Strings `<...>` are placeholders. The canonical contract signs method, URI, trusted Host, Content-Type, Idempotency-Key, environment, audience, client/key ID, timestamp/nonce, and SHA-256 of exact raw body bytes.

### 9.1. Full Java Example (JDK 17+)

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.util.Arrays;
import java.util.Base64;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacInjectedSecretV1 {
    private static final String CONTRACT = "hmac-injection-v1";
    private static final String ENV = "production";
    private static final String AUD = "orders-api";
    private static final String HOST = "api.example.test";
    private static final String TARGET = "/v1/orders";
    private static final long SKEW_SECONDS = 300L;
    private static final long NONCE_TTL_SECONDS = 605L;
    private static final long MAX_EPOCH = 253402300799L;
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();
    private static final Path KEY_ROOT =
            Path.of("/var/run/secrets/hmac").toAbsolutePath().normalize();

    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private static final Pattern IDEM =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,79}");
    private static final Pattern TS =
            Pattern.compile("[1-9][0-9]{0,11}");
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Pattern SIG =
            Pattern.compile("[A-Za-z0-9_-]{43}");
    // Full-match: 1 Authorization, 5 quoted params, fixed order/spacing.
    // Only scheme/param names are case-insensitive; values are case-sensitive.
    private static final Pattern AUTH = Pattern.compile(
            "(?i:HMAC-V1) (?i:client)=\"([A-Za-z0-9][A-Za-z0-9._-]{0,63})\", " +
            "(?i:keyid)=\"([A-Za-z0-9][A-Za-z0-9._-]{0,63})\", " +
            "(?i:ts)=\"([1-9][0-9]{0,11})\", " +
            "(?i:nonce)=\"([A-Za-z0-9_-]{22})\", " +
            "(?i:sig)=\"([A-Za-z0-9_-]{43})\"");

    private HmacInjectedSecretV1() {}

    public enum KeyState { ACTIVE, VERIFY_ONLY, REVOKED }

    public record KeyRef(
            String environment, String audience,
            String clientId, String keyId) {}

    public record KeyRecord(
            KeyRef ref, String principal, KeyState state,
            Instant verifyUntil, byte[] secret) {
        public KeyRecord {
            if (secret == null || secret.length != 32) {
                throw new IllegalArgumentException("Bad raw secret");
            }
            secret = secret.clone();
        }
        @Override public byte[] secret() {
            return secret.clone();
        }
        public boolean canVerify(Instant now) {
            return (state == KeyState.ACTIVE ||
                    state == KeyState.VERIFY_ONLY) &&
                    now.isBefore(verifyUntil);
        }
    }

    public record Claims(
            String clientId, String keyId, String timestamp,
            String nonce) {}
    public record Parsed(Claims claims, byte[] receivedTag) {}

    // Constructed ONLY by trusted HTTP adapter after parsing/limits.
    public record Request(
            String method, String rawTarget, String publicHost,
            String contentType, String idempotencyKey, byte[] rawBody) {
        public Request {
            if (rawBody == null) {
                throw new IllegalArgumentException("Missing raw body");
            }
            rawBody = rawBody.clone();
        }
        @Override public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    public interface KeyDirectory {
        Optional<KeyRecord> find(KeyRef ref);
    }

    public interface NonceStore {
        // Production: atomic claim + TTL, shared across all replicas.
        boolean claim(
                String env, String audience,
                String client, String nonce, long ttl);
    }

    // Accepts FILE PATH ONLY from deployment config, never request fields.
    public static byte[] readRaw32(String envName) throws IOException {
        String configured = System.getenv(envName);
        if (configured == null || configured.isBlank()) {
            throw new IOException("Missing key file path configuration");
        }
        Path supplied = Path.of(configured);
        if (!supplied.isAbsolute()) {
            throw new IOException("Key path must be absolute");
        }
        Path file = supplied.normalize();
        if (!file.startsWith(KEY_ROOT) || file.equals(KEY_ROOT) ||
                !Files.isRegularFile(file) ||
                Files.size(file) != 32L) {
            throw new IOException("Invalid secret file reference/size");
        }
        byte[] loaded = Files.readAllBytes(file);
        if (loaded.length != 32) {
            Arrays.fill(loaded, (byte) 0);
            throw new IOException("Expected exactly 32 raw key bytes");
        }
        return loaded;
    }

    private static byte[] strictBase64Url(
            String text, Pattern grammar, int n) {
        if (text == null || !grammar.matcher(text).matches()) {
            throw new IllegalArgumentException("Bad Base64URL grammar");
        }
        final byte[] bytes;
        try {
            bytes = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException("Bad Base64URL");
        }
        if (bytes.length != n ||
                !B64.encodeToString(bytes).equals(text)) {
            throw new IllegalArgumentException("Noncanonical Base64URL");
        }
        return bytes;
    }

    private static long timestampSeconds(String text) {
        if (text == null || !TS.matcher(text).matches()) {
            throw new IllegalArgumentException("Bad timestamp format");
        }
        long t = Long.parseLong(text);
        if (t > MAX_EPOCH) {
            throw new IllegalArgumentException("Timestamp out of range");
        }
        return t;
    }

    private static Parsed parseAuthorization(String header) {
        if (header == null || header.length() > 512) {
            throw new IllegalArgumentException("Invalid Authorization");
        }
        Matcher m = AUTH.matcher(header);
        if (!m.matches()) {
            throw new IllegalArgumentException("Bad Authorization fields");
        }
        Claims c = new Claims(m.group(1), m.group(2),
                              m.group(3), m.group(4));
        timestampSeconds(c.timestamp());
        strictBase64Url(c.nonce(), NONCE, 16);
        return new Parsed(
                c, strictBase64Url(m.group(5), SIG, 32));
    }

    public static String freshNonce(SecureRandom rng) {
        byte[] nonce = new byte[16];
        rng.nextBytes(nonce);
        return B64.encodeToString(nonce);
    }

    // Client and server MUST use the exact same canonical contract.
    private static byte[] canonical(Request r, Claims c)
            throws GeneralSecurityException {
        if (r == null || !"POST".equals(r.method()) ||
                !TARGET.equals(r.rawTarget()) ||
                !HOST.equals(r.publicHost()) ||
                !"application/json".equals(r.contentType()) ||
                r.idempotencyKey() == null ||
                !IDEM.matcher(r.idempotencyKey()).matches() ||
                r.rawBody().length == 0 ||
                r.rawBody().length > 16 * 1024 ||
                c == null || !ID.matcher(c.clientId()).matches() ||
                !ID.matcher(c.keyId()).matches()) {
            throw new IllegalArgumentException("Bad signed request");
        }
        timestampSeconds(c.timestamp());
        strictBase64Url(c.nonce(), NONCE, 16);
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(r.rawBody());
        String text = String.join("\n",
                CONTRACT,
                "POST",
                TARGET,
                "host:" + r.publicHost(),
                "content-type:" + r.contentType(),
                "idempotency-key:" + r.idempotencyKey(),
                "environment:" + ENV,
                "audience:" + AUD,
                "auth-scheme:hmac-v1",
                "client:" + c.clientId(),
                "keyid:" + c.keyId(),
                "ts:" + c.timestamp(),
                "nonce:" + c.nonce(),
                "body-sha256:" + B64.encodeToString(digest));
        return text.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] calculateTag(
            byte[] keyMaterial, Request r, Claims c)
            throws GeneralSecurityException {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(keyMaterial, "HmacSHA256"));
            return mac.doFinal(canonical(r, c));
        } finally {
            // Clears ONLY the COPY supplied by KeyRecord.secret().
            // Does not promise erasing all copies in JDK/provider/JVM heap.
            Arrays.fill(keyMaterial, (byte) 0);
        }
    }

    // Test-fixture signer. Production server does not sign for clients.
    private static String signForTest(
            KeyRecord key, Request request, Claims claims)
            throws GeneralSecurityException {
        return B64.encodeToString(
                calculateTag(key.secret(), request, claims));
    }

    // Verifier does NOT read secret files on each HTTP request.
    // Registry is pre-populated by trusted startup/reload.
    public static Optional<String> authenticate(
            Request incoming, String authorizationValue,
            Clock serverClock, KeyDirectory directory, NonceStore nonces)
            throws GeneralSecurityException {
        final Parsed parsed;
        try {
            parsed = parseAuthorization(authorizationValue);
            canonical(incoming, parsed.claims());
        } catch (IllegalArgumentException malformed) {
            return Optional.empty();
        }

        long now = serverClock.instant().getEpochSecond();
        long t = timestampSeconds(parsed.claims().timestamp());
        if (now < 0 || now > MAX_EPOCH ||
                t - now < -SKEW_SECONDS ||
                t - now > SKEW_SECONDS) {
            return Optional.empty();
        }

        // env + audience from server; clientId/keyId are lookup inputs only.
        KeyRef ref = new KeyRef(ENV, AUD,
                parsed.claims().clientId(),
                parsed.claims().keyId());
        Optional<KeyRecord> candidate = directory.find(ref);
        if (candidate.isEmpty()) return Optional.empty();

        KeyRecord key = candidate.get();
        if (!ref.equals(key.ref()) ||
                key.principal() == null ||
                !key.canVerify(serverClock.instant())) {
            return Optional.empty();
        }

        byte[] expected = calculateTag(
                key.secret(), incoming, parsed.claims());
        if (!MessageDigest.isEqual(expected, parsed.receivedTag())) {
            return Optional.empty();
        }

        // Nonce is NOT scoped by keyId -> consistent across rotation.
        final boolean fresh;
        try {
            fresh = nonces.claim(ENV, AUD, key.ref().clientId(),
                    parsed.claims().nonce(), NONCE_TTL_SECONDS);
        } catch (RuntimeException storageFailure) {
            return Optional.empty(); // Fail closed.
        }
        if (!fresh) return Optional.empty();

        return Optional.of(key.principal()); // Authn; still requires authz.
    }

    public static void main(String[] args)
            throws IOException, GeneralSecurityException {
        // Deployment must inject 2 raw 32-byte key files before startup.
        // Missing file/wrong size: program NEVER runs with a default key.
        byte[] oldBytes = readRaw32("HMAC_K1_FILE");
        byte[] newBytes = readRaw32("HMAC_K2_FILE");

        KeyRef k1 = new KeyRef(ENV, AUD, "partner-17", "k1");
        KeyRef k2 = new KeyRef(ENV, AUD, "partner-17", "k2");
        Clock clock = Clock.systemUTC();
        Instant now = clock.instant();

        KeyRecord oldKey;
        KeyRecord currentKey;
        try {
            oldKey = new KeyRecord(k1, "svc:partner-17",
                    KeyState.VERIFY_ONLY, now.plusSeconds(600), oldBytes);
            currentKey = new KeyRecord(k2, "svc:partner-17",
                    KeyState.ACTIVE, now.plusSeconds(86400), newBytes);
        } finally {
            Arrays.fill(oldBytes, (byte) 0);
            Arrays.fill(newBytes, (byte) 0);
        }

        // DEMO: production registry must reflect latest revocation state
        // from source of truth and enforce hard verify deadlines.
        Map<KeyRef, KeyRecord> allowed =
                Map.of(k1, oldKey, k2, currentKey);
        KeyDirectory directory = ref ->
                Optional.ofNullable(allowed.get(ref));

        // Local fixture: no TTL, not durable/multi-replica.
        Set<String> seen = ConcurrentHashMap.newKeySet();
        NonceStore nonces = (env, audience, client, nonce, ttl) ->
                seen.add(env + ":" + audience + ":" + client + ":" + nonce);

        SecureRandom rng = new SecureRandom();
        Claims claims = new Claims("partner-17", "k2",
                Long.toString(clock.instant().getEpochSecond()),
                freshNonce(rng));
        Request request = new Request(
                "POST", TARGET, HOST, "application/json",
                "order-2026-001",
                "{\"orderId\":\"O-42\",\"amountMinor\":120000}"
                        .getBytes(StandardCharsets.UTF_8));

        String tag = signForTest(currentKey, request, claims);
        String header = "HMAC-V1 client=\"" + claims.clientId() +
                "\", keyid=\"" + claims.keyId() +
                "\", ts=\"" + claims.timestamp() +
                "\", nonce=\"" + claims.nonce() +
                "\", sig=\"" + tag + "\"";

        if (!"svc:partner-17".equals(authenticate(
                request, header, clock, directory, nonces).orElse(null))) {
            throw new AssertionError("Injected key verification failed");
        }
        if (authenticate(request, header, clock, directory, nonces)
                .isPresent()) {
            throw new AssertionError("Replay accepted");
        }

        // Attacker swaps key ID without having new key:
        // must not look up arbitrary secrets or fall back.
        String changedId = header.replace("keyid=\"k2\"",
                "keyid=\"unknown\"");
        if (authenticate(request, changedId, clock,
                directory, nonces).isPresent()) {
            throw new AssertionError("Unknown keyId accepted");
        }

        System.out.println("Injected secret verifier: PASS");
        // Never print bytes, Base64 secret, tag, or Authorization header.
    }
}
```

### 9.2. Guarantees Achieved by the Example

- **Injection boundary:** `readRaw32` reads only from a deployment-supplied path; **never constructs paths from HTTP `keyId`**.
- **Key length:** files must contain exact **32 raw bytes**, never guessing bytes as passwords or Base64 text.
- **Key registry:** each `KeyRef(env,audience,clientId,keyId)` resolves to a provisioned record with owner, state, and deadline.
- **Rotation:** k1 and k2 are **two independent materials**, never overwriting the same key ID. The demo sets k1 `VERIFY_ONLY` and k2 `ACTIVE`.
- **Cryptographic:** canonical binds `keyid`, `client`, timestamp/nonce, method/URI/Host/signed headers, and SHA-256 of raw body; tag verified with **exact scoped key** and `MessageDigest.isEqual`.
- **Replay:** nonce is claimed **after HMAC** into `NonceStore`. Scope is based on client/audience/env, excluding key ID.
- **No default fallback:** missing secret path/file, wrong file size, or unknown keyId never **falls back to a sample secret**.
- **Secret copying:** temporary arrays are zeroed on load after `KeyRecord` clones them, and during MAC calculation the temporary copy is zeroed. This **reduces redundancy**, without proving the JVM holds no copies.
- **No secret logging** in `main`. Printing `"Injected secret verifier: PASS"` reveals no key bytes.

### 9.3. What the Demo **Cannot** Protect Against by Itself

- `Map.of` does not update revocation state dynamically: in-memory k1 could verify until deadline even if the source of truth just revoked it. Production needs **versioned key snapshots/reload/invalidation** or remote key-state checks under an explicit policy.
- `ConcurrentHashMap.newKeySet()` protects nonces in **one JVM only**, with no TTL, cross-replica/region sharing, or durability.
- File-based injection cannot prevent an attacker with host/root/JVM control from reading process memory or volumes.
- `readRaw32` is safe only under the **assumption of a trusted, read-only mount root**; it does not defend against file-symlink races from a hostile local writer.
- The code does not parse raw HTTP network bytes; a production HTTP adapter must reject duplicate `Authorization`, Host/`:authority` conflicts, request smuggling, duplicate signed headers, and body/URI ambiguity.
- `main` uses `signForTest` for self-checking the HMAC path, which is **not an API for production servers to sign on clients' behalf**.
- Authorization, rate limiting, auditing, KMS/IAM, tenant isolation, key erasure, and anti-downgrade policies must be enforced in their respective layers.

**Operational note:** if tests accidentally inject the **same 32-byte material** into both k1 and k2 paths, the profile has two IDs yet performs **no real secret rotation**. Production provisioning must ensure new material is generated independently; never compare raw keys via logging/telemetry just to “verify they differ.”

## 10. Startup, Reload, and Runtime Injection: Choosing an Explicit Lifecycle

### Startup-Only Injection

```text
Pod start -> runtime mounts secret -> Java loads k1/k2 -> registry snapshot
                                                             |
                                                             v
                                                 HMAC verify each request
```

**Pros:** zero I/O on the request path, easy readiness checks, and contained secret parsing failures. **Risks:** the JVM retains stale key material/state until restart. If a Kubernetes secret volume updates or the secret manager changes versions, the process **does not automatically know** without reloading.

With **immutable key IDs/versions** and batched deployment rollouts, startup-only can work well if operations always follow:

1. Provision the new key ID first.
2. Ensure all verifiers have loaded the new key before client cutover.
3. Cut over the signer.
4. Enforce the old key's hard verify deadline.
5. On emergency revocation, **immediately restart/quarantine** un-updated nodes or enforce a central revocation barrier.

### Runtime Reload

An application can watch/poll the source for changes, build a **new immutable registry snapshot**, and replace the old snapshot via an atomic pointer swap.

```mermaid
flowchart TD
    S["Secret manager / projected volume changed"] --> R["Trusted reloader"]
    R --> V["Validate new KeyRef, key bytes, state, deadlines"]
    V --> A{"All records valid?"}
    A -- No --> F["Fail reload; alert<br/>never accept untrusted keys"]
    A -- Yes --> N["Build immutable registry snapshot"]
    N --> C["Atomic publish new snapshot"]
    C --> H["New HMAC verifier requests use new snapshot"]
    C --> E["Retire old snapshot per policy<br/>minimize memory copies"]
```

**Never** let individual requests read part of a new file and part of old metadata. If HMAC secret k2 and key state/owner update separately, a **key-material mismatch** window can occur.

### Fail-Safe Conditions When Reload Fails

- If loading a new key fails, requests requiring the new key must never **fall back to the old key**.
- If the source reports **REVOKED** while the JVM still holds old bytes, **do not continue verifying** merely because memory still holds the secret.
- If trusted lifecycle state cannot be fetched within the threat model's accepted window, **fail closed** for sensitive endpoints.
- Once a new snapshot is created, never promise “erasing the old one completely” when Java GC/providers may retain copies; just keep lifetimes short and drop it from the active registry per policy.

### Lazy Fetch Per Request: Why Weigh It Carefully?

Calling KMS/secret manager on **every** request ties authentication traffic to network latency, secret-store rate limits, and outages. Conversely, caching too long extends the validity of revoked keys. Balance **cache TTL, revocation freshness, signed token validity, sensitivity, and SLOs**; avoid simplistic rules like “always cache forever” or “always fetch every time.”

## 11. Rotation and Revocation Once Secrets Are Injected

Safe HMAC secret rotation requires planning so **everywhere uses the right version**.

| Phase | k1 | k2 | Injection state |
|---|---|---|---|
| Preparation | `ACTIVE` | `PREPARED` | k2 exists in secret manager, not yet allowed to verify/sign |
| Enable new key | `ACTIVE`/`VERIFY_ONLY` per cutover | `ACTIVE` | Verifiers hold k2 with right owner/env/audience |
| Cut over client signing | `VERIFY_ONLY` for bounded overlap | `ACTIVE` | Client uses k2 secret and `keyid=k2` |
| End overlap | `REVOKED`/expired | `ACTIVE` | k1 no longer verified on any replica |
| Emergency key compromise | `REVOKED` immediately | `ACTIVE` or fresh k3 | Urgently invalidate/quarantine k1 caches |

**A new key ID must always correspond to a new secret**. Never overwrite `k1.bin` bytes and call it “rotation,” because clients and verifiers may read different versions under the same key ID.

### Verify-Only Has Real Limits

When k1 is marked `VERIFY_ONLY`, legitimate clients **are instructed** not to sign new requests with k1. Yet anyone holding k1 can still **compute fresh HMACs** with current timestamps until verifiers stop accepting k1. You cannot prove a k1 signature “was created prior to cutover” solely from a self-declared timestamp signed with k1 itself.

Therefore:

- Overlap needs a **hard `verifyUntil`** enforced by server clock.
- Key compromise requires **immediate revocation**, not waiting out overlap.
- Cache invalidation and fallback controls across all replicas can matter more than mounting a new file.
- Key registry/version state should support **revocation tombstones** or restore safeguards that never resurrect old secrets from backups.

### KMS/HSM and Non-Exportable Keys During Rotation

If the provider holds keys by version without exporting raw bytes, the server can use a key handle `(keyVersion, algorithm, state)` to compute/verify MACs. The client still needs a compatible secret/key mechanism per the published HMAC scheme. Rotation still requires:

1. Provisioning the new version.
2. Letting verifiers accept the new version.
3. Having the client sign with the new version.
4. Retiring/disabling the old version.
5. Distinguishing provider errors from MAC mismatches, failing closed per policy.

**Never** use HTTP `keyid` metadata to call an arbitrary provider resource name outside an allowlist.

## 12. Timestamps, Nonces, Idempotency, and Scope Across Secret Changes

Secret injection provides the **input** for HMAC; it does not replace the rest of request authentication.

### Canonical Request Must Include Protected Data

```text
hmac-injection-v1
POST
/v1/orders
host:api.example.test
content-type:application/json
idempotency-key:order-2026-001
environment:production
audience:orders-api
auth-scheme:hmac-v1
client:partner-17
keyid:k2
ts:<unix-seconds>
nonce:<22-char-base64url>
body-sha256:<base64url-sha256-exact-body>
```

LF between lines, no trailing LF, UTF-8 without BOM, HMAC-SHA256 using **the injected key bytes for the specific KeyRef**, 32-byte raw signature encoded as 43-char unpadded Base64URL.

**If a client changes only `keyId` while keeping the old HMAC tag**, the verifier picks a different key and builds a different `keyid:...` canonical line, so it must fail. Never “try every secret until one matches” to mask misconfigured injection.

### Replay Protection Still Needs an Atomic Nonce Store

- Signed timestamp `ts` lives in the canonical request and is validated against server clock.
- Nonce is 16 CSPRNG bytes → 22 Base64URL chars, inside the signed canonical request.
- Only after HMAC matches, **atomically claim the nonce** in a shared store with TTL.
- Replay namespace can be `(environment, audience, authenticatedClientId, nonce)`, and **should not split by `keyId`** when uniqueness must hold across rotation.
- With symmetric window `±W`, a fixed TTL from claim time must cover **`2W + margin`**. For lab `W=300s`, TTL `605s` if margin fits; multi-region clock skew may demand more.
- If the nonce store fails, never treat the request as fresh and execute side effects.

**Even a very strong secret does not stop replay** of a signed request; HMAC verification still passes on an intact replay. Conversely, a nonce store does not stop an attacker holding a **leaked secret** from forging brand-new requests with new nonces.

### Idempotency Remains Separate

Client sends first attempt with k1, then retries the same logical order with k2 after a timeout:

```text
Attempt A: keyid=k1, ts=T1, nonce=N1, tag=HMAC(k1, M1)
Attempt B: keyid=k2, ts=T2, nonce=N2, tag=HMAC(k2, M2)
Idempotency-Key: order-2026-001   // identical across both attempts
```

Both HTTP attempts pass authentication/replay gates if each key is valid at verification time and nonces are fresh. The backend uses an idempotency ledger keyed by **authenticated principal/tenant/operation** so two duplicate orders are not created. Never put `keyId`/nonce/timestamp into the **business fingerprint** in a way that treats post-rotation retries as different operations.

### Authentication Does Not Grant Authorization

The verifier may validate the tag with the secret injected for `partner-17` and produce `principal=svc:partner-17`. The backend still must verify the principal has permission for the **actual order/tenant/action**. **Successful secret injection does not mean that secret is allowed to sign every route or every tenant.**

## 13. Fail-Closed, Readiness, Observability, and Incident Response

A failing secret loader must never silently switch to “bypass auth to preserve availability.”

### Startup and Readiness

| Event | Safe behavior |
|---|---|
| Missing `HMAC_K2_FILE` | Do not load k2; fail startup/readiness if k2 is required |
| Key file is 31/33 bytes | Reject per 32-raw-byte contract |
| File contains Base64 text instead of raw bytes | Reject, never “guess a decoder” |
| Mount read permission denied | Fail startup/reload, emit redacted config error |
| Service account lacks secret-backend permission | Fail injection; never use hardcoded fallback |
| Secret manager/network outage | Bounded backoff; fail readiness or retain state strictly within approved policy |
| KMS 403 forbidden | Never switch to a debug env secret |
| KMS key version disabled/revoked | Reject immediately per revocation policy |
| Key state untrusted due to stale cache | Fail closed/quarantine for sensitive endpoints |
| Nonce store unavailable | Reject at auth/replay gate before side effects |
| HTTP client sends `X-Secret-Path` | Ignore/reject; never let it steer the injector |

**Liveness vs. readiness:** liveness shows the process is running; readiness shows the instance can serve traffic with healthy security dependencies and a valid key registry. Avoid letting liveness probes trigger continuous restart storms during brief secret-manager outages, while never advertising readiness if unable to verify safely.

### Essential Metrics Without Exposing Secrets

| Metric | Meaning |
|---|---|
| `secret_injection_success` | Workload loaded permitted key references |
| `secret_injection_fail{category}` | Missing, wrong size, denied, provider unavailable |
| `key_registry_version` | Active snapshot version (sanitized metadata) |
| `key_state_rejected` | Key revoked/expired/prepared |
| `hmac_mismatch` | Wrong secret, canonical drift, tampering |
| `key_not_found` | Client/key ID out of scope or unprovisioned |
| `nonce_duplicate_rejected` | Replay/bad retry |
| `nonce_store_unavailable` | Cannot guarantee replay protection |
| `key_cache_age_seconds` | Lifecycle state update lag |
| `rotation_old_key_traffic` | Clients still using k1 after cutover |

**Never log:** raw secret bytes, Base64 secrets, secret manager responses, provider access tokens, full `Authorization` headers, expected HMAC tags, heap dumps containing keys, or sensitive raw bodies. Even `keyId` can reveal partner/rotation details; hash/scope and restrict log read access when needed.

### When a Secret Leak Is Detected

1. Mark the exposed key **`REVOKED`** in the source of truth without waiting for the verify-only deadline.
2. Invalidate key state across all replicas/regions; quarantine stale nodes if consistency cannot be ensured.
3. Provision a **new secret + new key ID** over a secure channel.
4. Audit requests verified by the exposed key against authorization/business logs and idempotency records.
5. Remove or restrict all copies in artifacts, CI, logs, debug bundles, and backups per policy; **never** only edit the production file.
6. Re-verify bootstrap identity, IAM, node/container controls, and secret read permissions.
7. Add rotation regression tests, stale-cache alerts, and client notification channels.

**No constant-time MAC check or long nonce can cure a leaked secret**; whoever holds `K` can mint new signatures.

## 14. Proxies/Gateways and Boundaries Secret Injection Must Never Cross

A server can inject the right secret and still mis-authenticate HTTP requests if the verifier and backend disagree on the signed data.

| Scenario | Risk | Defense |
|---|---|---|
| Gateway replaces public `Host` with internal Host | Canonical authority diverges | Trusted public authority metadata or verify before rewrite |
| HTTP/2 `:authority` and `Host` mismatch | Router and verifier see different authorities | Reject conflict per contract |
| Proxy rewrites path/query | Verifier validates resource A, backend executes B | Lock signed request-target and route semantics |
| JSON parsed/reserialized | Raw body hash changes | Hash exact raw representation processed by handler |
| Duplicate `Authorization` or `keyid` | Parsers choose first vs. last differently | Reject at ingress/auth parser |
| Caller sends `X-Secret-Path` | Remote path-selection / key exposure | Never accept secret references from requests |
| Caller claims `X-Environment: production` | Selects wrong key scope | Env/audience come from server trust boundary |
| Gateway leaks secret/token in debug headers | Raw key exposure | Never put `K` in HTTP requests/responses |
| Filter logs full `Authorization` | Signature/metadata harvested for replay | Redact credentials, TLS on all hops |
| Tenant A's key store shared with B | Cross-tenant key confusion | Scoped `KeyRef` + secret isolation |
| Proxy retries identical POST verbatim | HMAC still valid, nonce reused | Replay gate rejects; client retries must re-sign/use idempotency |
| Load balancer routes to replica with stale key cache | Revoked key still verifies | State invalidation, hard `verifyUntil`, readiness gate |
| Direct backend access bypasses verifier | Attacker skips all HMAC checks | Protect internal routing, auth context, mTLS where appropriate |

**Architectural rule:** the secret injector operates in the **trusted runtime/control plane**, never as an HTTP endpoint where callers pick secrets at will. The verifier applies injected keys to a **self-reconstructed canonical request** from actual received input; the backend trusts the verifier-emitted principal over a protected hop, never client-asserted principal headers.

## 15. Testing Secret Injection from Unit to Chaos

A test that merely runs `Mac.doFinal` proves JCA can compute HMAC, **not that the secret was injected securely or bound to the right owner**.

### 15.1. Test Matrix

| Test | Action | Expected outcome |
|---|---|---|
| Inject 32-byte raw key | Mount valid file for k2 | Key record loads; key never logged |
| Missing file path env | Omit `HMAC_K2_FILE` | Startup/readiness fails, no default secret |
| Relative path | `HMAC_K2_FILE=keys/k2.bin` | Rejected |
| Path outside mount | `HMAC_K2_FILE=/etc/passwd` | Rejected |
| Traversal path | `.../hmac/../other` | Rejected after normalize |
| Missing file | Env points to non-existent file | Injection fails |
| Permission denied | Pod UID cannot read key | Injection fails, never `chmod 777` |
| Raw file 31/33 bytes | Wrong key material size | Rejected |
| Base64 text of 32 bytes | File ~43/44 ASCII chars | Rejected because profile requires raw bytes |
| BOM/newline appended | File is not exact 32 raw bytes | Size rejected, never trimmed |
| Symlink secret projection | Kubernetes projected volume valid link | Reader tested with trusted mount; not blindly broken |
| Unknown Key ID | Request sends `keyid=missing` | Rejected, never builds path from input |
| Cross-client owner | A claims B's `keyId` | Scoped lookup rejects |
| Sandbox secret in production | Wrong `environment` | Rejected |
| Orders secret used on Refunds | Wrong `audience` | Rejected |
| Key k2 only `PREPARED` | Client signs with k2 too early | State rejected |
| Key k2 `ACTIVE` | Valid HMAC-signed request | Authn may pass |
| k1 `VERIFY_ONLY` within deadline | Valid tag using old secret | Verifiable per policy |
| k1 `REVOKED` | Valid tag, fresh nonce | Rejected even if key material remains in memory |
| k1 past hard deadline | Valid tag, current timestamp | Rejected per server clock |
| Change `keyid=k1→k2` | Keep old signature | HMAC mismatch |
| Fallback to dev secret | Unable to load production key | Test verifies **no fallback** |
| File updated at runtime | Secret volume rotation | Atomic reload or rollout, never half-snapshot |
| One replica lacks k2 | Client cuts over prematurely | Test catches; provision fleet first |
| One replica caches k1 after revoke | Stale state | Must quarantine/invalidate/fail closed |
| Secret manager outage | Key fetch timeout | Reject/fail readiness per policy |
| Provider returns wrong owner | Secret ref belongs to client B | Reject metadata/scope |
| Valid HMAC with duplicate nonce | Replay exact signed request | Replay gate rejects |
| Timestamp outside window | Valid HMAC tag | Rejected |
| Nonce store outage | Claim unconfirmed | Fail closed before side effects |
| Retry after rotation | k1 attempt, k2 retry same `Idempotency-Key` | Single business operation, no duplicate |
| Proxy alters Host/path/body | Signed semantics mutated | MAC mismatch/rejected |
| Duplicate `Authorization` | Two headers or two `keyid` auth-params | Parser rejects |
| Spoofed internal auth header | Caller sets `X-Authenticated-Principal` | Does not bypass verifier |
| HMAC passes, wrong tenant | Principal A calls B's resource | Authorization denies |
| Heap/diagnostic dump | Inspect for key copies in diagnostic scope | Restrict permissions, redaction, and dump policy |
| Backup restore | Reintroduces revoked key | Restore policy never revives key |
| Log scanning | Search logs/artifacts for Base64/hex secret | Zero secret bytes; audit events recorded on block |

### 15.2. Three Practical Test Tiers

**Unit:**

- `readRaw32` rejects missing/relative/outside-root/wrong-length files and accepts exact 32 raw bytes.
- `KeyRef` enforces owner/environment/audience, with no fallback lookups.
- `canonical` binds `keyid`, signed headers, timestamp/nonce, and exact body digest.
- Wrong HMAC tags, malformed signatures, and revoked keys are rejected.

**Integration:**

- Pod/VM runs with real injected secret paths, exact UID/GID permissions, and read-only mounts.
- Key manager IAM restricts verifier reads to permitted refs only.
- Rotation/cutover k1→k2 keeps multiple verifiers synchronized on metadata.
- Shared atomic nonce store grants single claim across multiple replicas.
- Refresh/sidecar/volume update scenarios never leak or read half-written secrets.

**E2E and chaos:**

- Client signs request, gateway forwards, verifier loads key and verifies, backend enforces authorization/idempotency.
- Simulate provider outage, revoked key, KMS 403, stale cache, node restart, and backup restore.
- Test duplicate `Authorization`, Host/URI rewrites, noncanonical Base64URL, and body reserialization.
- Ensure when secret source or nonce store fails, **zero side effects** commit via skipped authentication.

### 15.3. A Production Rollout Invariant

```text
Given:
  KeyRef k2 provisioned and ACTIVE for orders-api, partner-17
  Every live verifier has a trusted, matching immutable k2 record
  KeyRef k1 later changes to REVOKED in source of truth

Assert:
  all verifier replicas reject any k1-signed request
  all verifier replicas can verify valid k2-signed request
  no verifier uses a default/missing/reinterpreted secret
  no HTTP client can control secret file path/provider reference
  nonce claims remain shared across k1/k2 key versions
  a verified principal is still subject to authorization
```

**Note:** single-JVM unit tests cannot prove an “all replicas” invariant or failover consistency. Test against **actual deployments and failure modes** the system can encounter.

## 16. Hands-On Exercise: Injecting HMAC Secrets for the Orders API

An `orders-api` consists of an API gateway, three Java verifier replicas, a shared nonce store, and a multi-tenant backend. Client `partner-17` holds current shared secret k1 and is preparing to rotate to k2. A secret manager/KMS stores key material; Kubernetes mounts secrets under `/var/run/secrets/hmac`. Timestamp window is `±300s`. Requests may retry after network timeouts.

**Tasks:**

1. **Draw the trust boundary:** who receives the secret, who only sees `keyId`, how the workload fetches secrets via service account or agent, and where plaintext may reside.
2. **Lock `KeyRef`:** `(env,audience,clientId,keyId)`, new secrets receive **new key IDs**, `ACTIVE`/`VERIFY_ONLY`/`REVOKED` policy, and hard verify deadlines.
3. **Provision keys:** generate 32 raw random bytes **outside code/repos** and store in the secret backend; never screenshot or log plaintext during the exercise.
4. **Write Kubernetes manifest:** include only trusted path injection, read-only volume, and appropriate permissions; keep secret object material separate and verify RBAC/encryption at rest.
5. **Write Java loader:** load exact 32 raw bytes from trusted path, reject non-absolute/outside-root/wrong-length paths; never construct paths from request `keyId`.
6. **HMAC verifier:** strict `Authorization` parser, `KeyRef` lookup, state check, server-side canonical reconstruction, `Mac.getInstance("HmacSHA256")`, and `MessageDigest.isEqual`.
7. **Replay protection:** check signed timestamp/nonce, atomic claim in shared store with TTL covering the window; scope must not split by key version.
8. **Rotation:** provision k2 before client use, switch client signer to k2, keep k1 verify-only with a deadline, then revoke; observe which replicas still hold k1.
9. **Injected file updates:** test runtime refresh and restart; ensure k1/k2 never overwrite under the same ID, snapshots are atomic, and no stale node continues verifying revoked keys.
10. **Failure modes:** missing file, removed read permission, KMS unavailable, revoked key version, unavailable nonce store; all must **fail closed** before business side effects.
11. **Proxy/gateway:** test duplicate `Authorization`, method/Host/path/JSON rewrites, and spoofed forwarded headers; never let callers choose secret sources or bypass the verifier.
12. **Idempotency/authorization:** retry the same order after key rotation with fresh nonce/HMAC yet stable `Idempotency-Key`; client A must lack permission on tenant B's resources even with validly injected keys and valid HMACs.

**Completion criteria:** demonstrate that **trusted workload identity → allowlisted secret reference → exact 32 raw bytes/key version → scoped key registry → server-side HMAC canonical verification → shared nonce claim → authenticated principal → authorization/idempotency** works end-to-end, while **secrets never appear in source code, images, CLI/logs, HTTP requests, or public configuration**.

---

## Key Takeaways

In module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, **secret injection** means delivering **the right HMAC secret to the right workload over a trusted channel**, never letting HTTP requests supply or select secrets. Separate **secret bytes**, **secret source reference**, and **key ID**; prefer secret managers/KMS, workload identity, appropriate mounted files/agents, and least privilege. Java loads only **raw 32-byte HMAC-SHA256 keys** per contract, looks up exact `(environment,audience,clientId,keyId)`, never falls back to other keys, and never logs plaintext. On rotation, **new keys get new IDs**, all verifiers update before cutover, revocation/hard deadlines are enforced, and untrusted states fail closed. Having the right secret is still not enough: requests must be **canonicalized and HMAC-verified**, timestamps/nonces must prevent replay, proxies/gateways must remain consistent, retries must respect idempotency, and **authorization must be enforced independently by principal/resource**.
