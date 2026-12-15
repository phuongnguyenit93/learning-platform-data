# Vault Secret: Securely Managing HMAC Shared Secrets with HashiCorp Vault

> **Chapter:** Secret management  
> **Lesson:** Vault secret  
> **Module:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` — designing HTTP request authentication using HMAC with a shared secret and a canonical request including HTTP method, URI, signed headers, and body per contract. This document focuses on **storing, retrieving, authorizing, and rotating HMAC shared secrets in HashiCorp Vault**, while connecting secret usage with signature verification, timestamp/nonce, replay protection, proxy/gateway behavior, and distinguishing authentication from authorization.

## 1. The Core Problem: How Strong Is HMAC If the Shared Secret Leaks?

HMAC-SHA256 uses a **shared secret key** to compute a message authentication code (MAC). When both client and verifier share the same key, both can compute:

\[
\mathrm{tag}=\operatorname{HMAC\!-\!SHA256}(K,\mathrm{bytesToSign})
\]

If an attacker reads `K`, they can craft a **new request** with a fresh timestamp and nonce, build a valid canonical request, and sign it just like the legitimate client. At that point:

- The HMAC algorithm still works mathematically.
- Timestamp/nonce cannot distinguish the true credential owner from an attacker who stole the credential.
- The replay database only blocks **reusing an old nonce**, not someone holding the secret generating a different nonce.
- TLS protects the request in transit, but does not protect a secret sitting in source code, CI logs, container images, or backups.

**Therefore, key secrecy is an inseparable part of HMAC authentication.** A Vault secret manager solves where the server stores, retrieves, distributes, and rotates keys; it **does not replace** HMAC verification, timestamp freshness, nonce uniqueness, or authorization.

### Learning Objectives

After this lesson, learners can:

1. Explain when to use **HashiCorp Vault KV v2** to store an HMAC shared secret.
2. Distinguish a Vault token, Vault secret, KV **record version**, and HMAC **credential/key version**.
3. Design path schemas, metadata, read permissions, and workload identities.
4. Avoid hardcoding secrets in code, environment/CLI/logs, images, or test fixtures.
5. Retrieve exact **`byte[]` secrets** and safely use `javax.crypto.Mac` in Java 17+.
6. Choose cache/reload behavior when Vault is unavailable and how to fail closed.
7. Implement rotation, overlap, `VERIFY_ONLY`, revocation, auditing, and controlled rollback.
8. Design tests for wrong-key, stale credential, proxy/gateway, replay, and access control.
9. Distinguish **fetching secrets from Vault** from **HMAC request authentication** and **business authorization**.

## 2. What Is Vault in the HTTP HMAC Model?

In this example, **HashiCorp Vault** is a secrets management system providing workload authentication, access policies, auditing, and secrets engines. One straightforward usage is storing **each client's shared key** in the **KV v2 secrets engine**.

```mermaid
flowchart LR
    C["Client SDK\nHolds secret via secure provisioning channel"] -->|HTTPS request + keyId, timestamp, nonce, HMAC tag| G["API Gateway"]
    G --> V["HMAC verifier"]
    V -->|Workload identity + Vault policy| KV["Vault KV v2\nCredential secret records"]
    V -->|Atomic claim| R["Shared replay store"]
    V -->|Authenticated principal| A["Authorization + business"]
    KV -.-> OPS["Secret administrators\nRotation / revoke / audit"]
```

Typical flow:

1. The organization creates a dedicated credential per client/principal, consisting of a **public key ID** and **random `byte[]` secret**.
2. The server-side secret is stored in Vault, accessible only via workload/service identity.
3. The client receives the secret through a **separate secure credential provisioning workflow**. The server's internal Vault **does not automatically deliver secrets to external clients**.
4. The client prepares the method/URI/headers/body, generates a timestamp/nonce, and computes the HMAC.
5. The verifier looks up the key ID in a trusted registry; retrieves the right secret (from Vault or policy-compliant cache), reconstructs the canonical request, and compares tags.
6. After the HMAC matches, the verifier checks the timestamp, atomically claims the nonce, and assigns the authenticated principal.
7. The business handler **still must check authorization** for the principal/action/resource.

**Distinguishing storage from protocol:** Vault does not dictate how paths or queries are signed; all canonicalization and wire formats live in the **API's HMAC signing contract**.

## 3. Easily Confused Terms: Secret, Token, Key ID, Version, Lease

| Term | Meaning | What not to assume |
| --- | --- | --- |
| **HMAC shared secret** | Secret bytes `K` used by client and server to sign/verify tags. | Not a Vault token. |
| **Key ID / credential ID** | E.g., `merchant-a-k2`, used to look up the key and principal. | Not a secret; knowing the key ID grants no signing capability. |
| **Vault token** | Authentication credential for a **workload calling the Vault API**, carrying policies and TTL. | Never send a Vault token in a customer's HTTP HMAC request. |
| **Vault auth method** | Kubernetes/JWT, AppRole, or another method to obtain a Vault token. | Not how the payment API verifies HMACs. |
| **KV mount** | E.g., mount `kv/` of KV v2. | Distinct from `hmac/merchant-a/...`, which is the secret path. |
| **KV record version** | Version number managed by KV v2 when updating data at a path. | **Not** the key version in `X-Key-Id`; KV `version=7` does not mean the client uses `k7`. |
| **Credential state** | `ACTIVE`, `VERIFY_ONLY`, `REVOKED` per the API's registry/policy. | Not automatically equivalent to KV `created_time` or `deletion_time`. |
| **Vault token TTL/lease** | Validity/renewal window of a token or dynamic lease. | KV v2 static secrets **do not automatically expire with token TTL**. |
| **Replay nonce TTL** | Retains nonces until the signed timestamp is no longer valid. | Completely separate from secret rotation and Vault token TTL. |

### Is Vault KV v2 a Dynamic Secret?

**No.** KV v2 is a **pre-written, versioned** data store. It does not auto-generate a new HMAC key on every read, does not automatically revoke secrets already delivered to clients, and does not issue a separate lease per static secret read the way dynamic secrets engines do.

If an **HMAC credential lifecycle** is needed, the application must implement workflows to create, provision to the client, activate, rotate, retire/revoke, and synchronize verifier state.

## 4. Choosing Vault KV v2 or Transit?

| Option | How it works | When suitable | What to watch out for |
| --- | --- | --- | --- |
| **KV v2 + HMAC in Java** | Vault holds the shared key; verifier fetches **secret bytes** and uses `Mac` in the JVM. | Need interoperability with external clients holding the same shared secret and signing locally. | Secret leaves Vault and resides in workload memory; must protect memory, files, caches, and access. |
| **Vault Transit engine** | Certain cryptographic operations can be requested from Transit under an appropriate key/policy. | Organization wants to reduce exporting key material out of the key management boundary and accepts extra RPC/latency. | Does not automatically replace a shared-secret HMAC protocol with external clients; must verify key type, HMAC/verify support, and how keys are provisioned to clients. |
| **HSM/KMS via suitable integration** | Key handle or sign/verify through a cryptographic service. | Hardware requirements, strict audit/segregation, or specific compliance mandates. | Must ensure protocol compatibility, throughput, and shared-secret interoperability. |

**This lesson chooses KV v2** because the goal is practicing **shared secrets** known to both client and server. Never conclude that “putting a secret in Vault means it never leaves Vault”: with KV v2 + JCA, the verifier must load the key into memory to verify the HMAC.

## 5. Threat Model for Vault-Backed HMAC Authentication

### Assets to Protect

- Active HMAC secrets and secrets in rotation overlap.
- Vault tokens / workload authentication material.
- Credential registry: key ID → principal, tenant, status, signing version.
- Canonical request data, timestamps/nonces, transactions, and authorization decisions.
- Copies of secrets in memory, agent template files, crash dumps, backups, CI/CD, and logs.

### Common Leak Paths

| Leak path | Bad example | Consequence | Primary control |
| --- | --- | --- | --- |
| Source code / Git | `private static final String SECRET = "real-key";` | Secret spreads to repos/forks/PR history. | Never commit secrets; pre-commit/secret scanning; revoke if leaked. |
| Container image | `ENV HMAC_SECRET=...` in Dockerfile. | Exposed via image config/layers/registry. | Inject at runtime, never bake into images. |
| CI logs / terminal | CLI command prints raw secret, `set -x`. | Operators/CI viewers read the secret. | Avoid command-line arguments; verify log redaction, avoid echo. |
| HTTP logs / error pages | Logging HMAC key bytes or Vault response JSON. | Secret recoverable from logs. | Never log responses containing secrets; log minimal metadata. |
| Environment variables | `HMAC_SECRET` lives in process env. | Easily dumped by debug tooling, diagnostics, or host-privileged users. | Prefer workload identity + file/agent or API; if env is unavoidable, minimize privileges and lifetime. |
| Shared filesystem | Agent template contains secret with open permissions. | Other pods/containers can read it. | Strict file permissions, dedicated mounts, appropriate volumes, UID/GID and pod isolation. |
| Over-broad Vault token | `root` token or wildcard `kv/data/*`. | Reads out-of-scope credentials. | Least-privilege policies; short-lived tokens, namespaces/scopes. |
| Credential alias / tenant confusion | Looking up key by caller-claimed tenant. | Cross-tenant signer/verification confusion. | Stable registry identity and binding key ID to principal and environment. |
| Old secret valid indefinitely | Never revoking after rotation. | Old leaked secret can still sign new requests. | Bounded overlap, key states, and emergency revocation. |

**Do not confuse:** an attacker who only knows `keyId`, a nonce, or an old signature **does not** have the shared secret. Yet someone who **reads the shared secret** can forge valid tags, making scoping, rotation, and revocation just as critical as how the HMAC is computed.

## 6. Generating HMAC Secrets Properly

### 6.1. Randomness and Entropy

A sensible choice for HmacSHA256 is **32 random bytes generated by a CSPRNG**, equivalent to 256 bits of entropy given a sound randomness source. `HmacSHA256` can accept other key lengths, but a contract should define a clear **minimum** policy; never use passwords or human-chosen strings.

Java 17:

```java
import java.security.SecureRandom;
import java.util.Base64;

SecureRandom random = new SecureRandom();
byte[] secret = new byte[32];
random.nextBytes(secret);

// Illustrates conversion only; NEVER print or log secretEncoded.
// Store Base64 string in Vault over a protected provisioning channel.
String secretEncoded = Base64.getEncoder().encodeToString(secret);
```

**Do not** use:

```java
byte[] badKey = "merchant-123-secret".getBytes(StandardCharsets.UTF_8);
byte[] badKey2 = String.valueOf(System.currentTimeMillis())
        .getBytes(StandardCharsets.UTF_8);
```

Strings like these have low entropy / are predictable. When generating secrets in a real environment, the provisioning job must have tightly scoped permissions, encrypted transport, and a separate client credential delivery workflow.

### 6.2. Agree on **Bytes**, Not Just Strings

Suppose Vault contains:

```json
{
  "secret_b64": "<BASE64_STANDARD_OF_32_RANDOM_BYTES>"
}
```

**Correct:**

```java
byte[] secretBytes = Base64.getDecoder().decode(secretBase64);
mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
```

**Wrong:**

```java
byte[] wrong = secretBase64.getBytes(StandardCharsets.UTF_8);
mac.init(new SecretKeySpec(wrong, "HmacSHA256"));
```

The bug here is using **the Base64 characters** as the key instead of decoding back to the original 32 bytes. The client and verifier will compute two different HMACs while thinking they share the same “secret.”

### 6.3. Should Base64 Secrets Be Logged or Printed?

**No.** Base64 is only an **encoding**, not encryption or a hash. Anyone with the Base64 string can decode it to recover the exact secret. In documentation, every “real” secret must be replaced with placeholders or **public test keys** never used outside testing.

## 7. Designing KV v2 Paths and Metadata

Suppose the KV v2 mount is named `kv` and the organization has environment `prod`, service `payments`, and credential `merchant-a-k2`.

An authorization-friendly layout:

```text
KV mount: kv/

Secret logical path:
  services/prod/payments/hmac/merchant-a-k2

HTTP API read path for KV v2:
  /v1/kv/data/services/prod/payments/hmac/merchant-a-k2

HTTP API metadata path:
  /v1/kv/metadata/services/prod/payments/hmac/merchant-a-k2
```

**Do not confuse `data/` with part of the credential name.** It is a **KV v2** API path segment. If the mount is named `secret` instead of `kv`, substitute the mount name in APIs/policies. KV v1 uses different paths/responses; never copy KV v2 code onto v1.

### 7.1. An Illustrative Vault Record

The logical value stored at path `services/prod/payments/hmac/merchant-a-k2`:

```json
{
  "credential_id": "merchant-a-k2",
  "principal_id": "merchant-A",
  "tenant_id": "merchant-a",
  "algorithm": "HmacSHA256",
  "signing_contract": "HMAC-REQUEST-V1",
  "secret_b64": "<BASE64_STANDARD_OF_32_RANDOM_BYTES>",
  "state": "ACTIVE",
  "created_by": "credential-provisioner"
}
```

**Never** treat a client-supplied `principal_id` or `state` as trusted; they must come from a **write-controlled registry/secret record**.

You can split:

- **Credential registry** (DB or control plane): key ID → stable credential ID, principal/tenant, state, contract version, referenced path.
- **Vault KV**: key material + minimal metadata for cross-checking.

This separation allows marking `REVOKED` immediately in the registry without forcing every request to call Vault. In return, you must handle **consistency** and distribute revocation state across verifiers.

### 7.2. Vault KV v2 Payload Has Two `data` Layers

A simplified read response:

```json
{
  "data": {
    "data": {
      "credential_id": "merchant-a-k2",
      "secret_b64": "<BASE64_STANDARD_OF_32_RANDOM_BYTES>",
      "state": "ACTIVE",
      "algorithm": "HmacSHA256"
    },
    "metadata": {
      "version": 4,
      "created_time": "<RFC3339_TIMESTAMP>",
      "deletion_time": "",
      "destroyed": false
    }
  }
}
```

The application reads the secret at **`root.data.data.secret_b64`**. The KV version is at **`root.data.metadata.version`**.

**Crucial point:** KV `version=4` **does not mean** the HMAC client is using `merchant-a-k4`. If you overwrite a new secret at k2's same path, the KV version increments, while client k2 may still be using the old secret. For safe rotation, the simple rule is to **create a new path and key ID** for k3, then overlap and revoke k2; never silently swap secrets behind an old key ID.

### 7.3. KV Versions, Delete, and Destroy

KV v2 has record versions, soft delete/undelete, and destroy APIs. Old versions may persist per engine retention, but:

- **“A version exists in Vault” does not mean the credential is accepted for HMAC signing.**
- The verifier should never automatically try old KV versions looking for a matching tag.
- Deleting/destroying a version impacts recovery/forensics; follow a formal process, never ad hoc.
- Deleting a secret from Vault **does not delete copies** already issued to clients or cached in the JVM; to disable signing capability, enforce credential **REVOKED** in verifier policy.

## 8. Vault ACLs: Enforcing Least Privilege by Workload

A verifier service only needs to **read the exact secrets** belonging to its service/environment. It does not need permission to create, modify, delete, or list the entire mount.

Illustrative HCL policy:

```hcl
# Vault KV v2 mount: kv
# Grants read access to one specific credential.
path "kv/data/services/prod/payments/hmac/merchant-a-k2" {
  capabilities = ["read"]
}
```

A policy may cover multiple credentials of a service, but assess blast radius:

```hcl
# Broader than the 1-key example: appropriate ONLY if the service
# genuinely must verify all credentials under this path.
path "kv/data/services/prod/payments/hmac/*" {
  capabilities = ["read"]
}
```

**Avoid**:

```hcl
path "kv/*" {
  capabilities = ["create", "read", "update", "delete", "list", "sudo"]
}
```

A compromised verifier backend with a mount-wide wildcard can read secrets of other services/tenants. **Practical least privilege** depends on your multi-tenant model and credential count; consider separate Vault namespaces/mounts, service-specific roles, or partitioning secrets so workloads cannot read across tenants.

### 8.1. `data/` and `metadata/` Have Different Policies

In KV v2:

- Reading **secret values** via `kv/data/<logical-path>` requires `read` on that path.
- List/version/metadata operations use `kv/metadata/<logical-path>` with separate permissions per operation.
- Do not grant `list` on metadata just for code to read a secret if unnecessary.
- Operator/credential-provisioner `create/update` permissions should be separated from the verifier's **read-only** permissions.

### 8.2. A Vault Token Is Not a Customer HMAC Secret

A service may obtain a **Vault token** via workload identity. That token is used to authenticate to **Vault**. Never:

- Send `X-Vault-Token` or internal tokens to HTTP HMAC clients.
- Use a Vault token as a customer's HMAC key.
- Store a root token in a Docker image, `application.yml`, or source code.
- Send tokens in URLs/queries or write them into access logs.

Tokens must carry **minimal policies, bounded lifetimes, and renewal/re-authentication**. If a token expires, the application must explicitly handle the Vault access failure; never bypass HMAC verification.

## 9. Workload Authentication to Vault: Kubernetes, AppRole, and Agent

### 9.1. Kubernetes Auth: Binding Policies to a ServiceAccount

In Kubernetes, a workload can use a **properly configured service account JWT** to perform Vault Kubernetes auth and exchange it for a Vault token bound to a role/policies.

```mermaid
sequenceDiagram
    participant P as Verifier Pod
    participant SA as Kubernetes ServiceAccount token
    participant V as Vault Auth
    participant KV as Vault KV v2
    P->>SA: Read projected service-account JWT
    P->>V: Login auth/kubernetes/login + role + JWT
    V->>V: Verify JWT, namespace, SA, audience, role
    V-->>P: Short-lived scoped Vault token
    P->>KV: GET kv/data/... with token
    KV-->>P: Secret record + KV metadata
    P->>P: Validate metadata, decode secret_b64
```

Role configuration typically binds **service account name**, **namespace**, policies, audiences, and TTL according to environment and Vault version. Never create a role for every service account cluster-wide, and never use Pod A's service account token in environment B.

Vault supports other auth methods such as JWT/OIDC, cloud IAM, certificates, or AppRole. Choose a method grounded in your identity platform; avoid bootstrapping with long-lived tokens in config.

### 9.2. AppRole: Controlled Bootstrapping

AppRole uses `role_id` and `secret_id` to log in. `role_id` should not be treated as the entire credential; `secret_id` is sensitive.

Safe practices:

- Restrict `secret_id` creation/retrieval permissions to a trusted provisioner, never distribute it in source/config.
- Consider `response wrapping` when delivering `secret_id` in appropriate workflows.
- Set lifetime/usage limits, token policies, and rotation/revocation.
- Never store long-lived `secret_id`s in logs or open environments.

**Never hardcode `role_id` + `secret_id` together in source**: doing so merely shifts the credential from the HMAC secret to the Vault bootstrap secret.

### 9.3. Vault Agent / Injector: Reducing Auth Logic in Java

One deployment pattern uses Vault Agent auto-auth to render a template to a file in a volume readable only by the service. The verifier reads the secret from that file, reducing custom Vault token/renewal handling in Java.

However, consider:

- The file contains a plaintext secret; it is not automatically safe just because Agent wrote it.
- Use appropriate volumes/mounts (prefer ephemeral when possible), UID/GID/permissions, and workload isolation.
- When Agent updates the file, **the JVM must reload it**; never assume a cached `byte[]` updates automatically.
- Read atomically (avoid half-written files during template rendering), and validate data and version before publishing.
- Never log rendered templates or include the file in backups/container artifacts.
- If Agent fails or the file goes stale, have a clear policy: use valid cache within bounds or **fail closed**.

### 9.4. Direct Vault API or Agent?

| Criterion | Java calling Vault HTTPS API directly | Vault Agent / sidecar |
| --- | --- | --- |
| Vault auth bootstrap | Code/client manages token or integrates identity. | Agent typically handles auto-auth/renewal. |
| Where secret appears | HTTP response and JVM memory. | Rendered file/proxy and JVM memory. |
| Network/latency | Requires cache, timeouts, client pooling; avoid calling remote Vault on every verify if unnecessary. | Agent can aid local templating/caching; reload still required. |
| Token exposure | App holds Vault token on direct reads. | Can reduce token handling in app, depending on Agent config. |
| Rotation | App refreshes/reloads per policy. | Template update + app reload/hot swap. |
| Availability | Vault outage affects refresh/load. | Agent/volume/refresh also have failure modes. |
| Blast radius | Scoped by service identity/policy. | Similar; must protect sidecar/token/cache volume. |

Neither choice **exempts you from rotation, authorization, or replay checks**.

## 10. Designing the Credential Registry and Secret Lookup

The verifier must not take **any Vault path** from an untrusted HTTP header:

```http
X-Key-Id: ../../other-team/prod/root
```

If code does:

```text
vaultPath = "kv/data/" + request.header("X-Key-Id")
```

then the caller can manipulate the path; meanwhile path traversal, percent-encoding, and cross-tenant lookups become hard to verify. Even though Vault ACLs act as a defense layer, **never let the request choose the secret path**.

### A Safer Model

```text
HTTP request keyId
    ↓ strict grammar / length check
Trusted credential registry lookup
    → stableCredentialId
    → principalId / tenantId
    → lifecycle state
    → signingVersion / algorithm
    → allowed Vault path (configured, not raw user input)
    ↓
Vault access through least-privilege service identity
    ↓
Validate returned record belongs to expected credential
    ↓
Decode exactly 32 bytes HMAC key
```

Example registry:

| Client-sent keyId | stableCredentialId | principal | state | Vault logical path |
| --- | --- | --- | --- | --- |
| `merchant-a-k1` | `cred-A-1` | `merchant-A` | `VERIFY_ONLY` | `services/prod/payments/hmac/merchant-a-k1` |
| `merchant-a-k2` | `cred-A-2` | `merchant-A` | `ACTIVE` | `services/prod/payments/hmac/merchant-a-k2` |
| `merchant-b-k1` | `cred-B-1` | `merchant-B` | `REVOKED` | `services/prod/payments/hmac/merchant-b-k1` |

**Do not rely on `keyId` to assert a principal before HMAC.** The registry identifies the expected identity; only after the HMAC tag matches the secret and the credential state is valid is the principal considered authenticated.

### Should Metadata Be Read on Every Request?

Not necessarily. Accessing Vault on every request increases latency, load, and availability dependency. Designs typically use **bounded loaded/cached immutable credential snapshots**, paired with a mechanism to push/refresh **`REVOKED`** state quickly enough for the threat model.

**If a secret is revoked yet the cache keeps allowing it until TTL expires**, that is a security exposure window that must be measured and accepted or eliminated via an appropriate control-plane/revocation mechanism.

## 11. Vault KV v2 HTTP API: Responses, Versions, and Errors

### Read Path

```text
GET https://vault.internal.example/v1/kv/data/services/prod/payments/hmac/merchant-a-k2
X-Vault-Token: <SHORT_LIVED_WORKLOAD_TOKEN>
Accept: application/json
```

This example **only describes the internal request structure**, not a real environment API call; `vault.internal.example` and the token are placeholders. The Vault API communicates over TLS and must verify certificates/hostnames properly. Never send tokens to another hostname or across redirects.

For KV v2:

- `data.data`: application-stored payload.
- `data.metadata.version`: KV metadata version of the read payload.
- Path `metadata/` is a separate API for managing/listing metadata.
- Token renewal/expiry is a separate lifecycle from secret rotation.

### Errors to Classify

| Fetch result | Possible meaning | Safe behavior |
| --- | --- | --- |
| `200` valid schema | Record exists and readable. | Validate all fields, provenance, state, decode secret. |
| `403` | Workload token lacks policy or invalid auth. | Never fall back to root token; alert on config, fail closed if no permitted cache. |
| `404` | Path/version does not exist, deleted, or wrong lookup. | Do not try other wildcard secrets; treat credential as unavailable/not found per policy. |
| `429` / rate limiting | Vault is throttling/overloaded. | Backoff/circuit-breaker; never bypass authentication. |
| `5xx`, connection failure, TLS failure | Vault unavailable or untrusted connection. | Fail closed unless a policy-permitted valid cached credential exists. |
| Malformed JSON or missing `data.data.secret_b64` | Schema incompatibility, corrupted data. | Fail closed, never accept placeholder/empty secret. |
| KV version changed out of band | Possible accidental overwrite/rollback. | Alert; never silently accept a new secret under an old key ID. |
| KV record state differs from registry | Registry/cache inconsistency or record tampering. | Reject/alert until trusted state is determined. |

**Never** log the raw Vault response body when handling errors; the response could contain secrets if debug code misbehaves.

## 12. Java 17+ Example Reading Vault KV v2 Over HTTPS

JDK 17 includes `java.net.http.HttpClient` but **does not include a standard JSON parser**. To parse Vault responses accurately, the following example uses Jackson `com.fasterxml.jackson.databind.ObjectMapper` **(an external dependency outside the JDK, explicitly noted)**. This code is an *integration sketch*, requiring the Jackson dependency, Vault config, workload token, and testing against a real Vault. The JDK-only runnable demo in Section 16 does not depend on Jackson.

### 12.1. Adapter Not Constructing Paths from Raw Client Values

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Base64;
import java.util.Objects;

public final class VaultKvV2Reader {
    private final HttpClient http;
    private final URI vaultBase;
    private final ObjectMapper json;
    private final VaultTokenSupplier tokenSupplier;

    public interface VaultTokenSupplier {
        String currentToken(); // Token supplied by workload auth/Agent.
    }

    public VaultKvV2Reader(
            URI vaultBase,
            VaultTokenSupplier tokenSupplier) {
        Objects.requireNonNull(vaultBase);
        if (!"https".equalsIgnoreCase(vaultBase.getScheme())
                || vaultBase.getHost() == null
                || vaultBase.getUserInfo() != null
                || vaultBase.getQuery() != null
                || vaultBase.getFragment() != null
                || !("/".equals(vaultBase.getPath())
                     || vaultBase.getPath().isEmpty())) {
            throw new IllegalArgumentException(
                    "Expected trusted HTTPS Vault origin");
        }
        this.vaultBase = vaultBase;
        this.tokenSupplier =
                Objects.requireNonNull(tokenSupplier);
        this.json = new ObjectMapper();
        this.http = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    // logicalPath comes from a TRUSTED configured registry.
    // Client keyId is ONLY used to query the registry, NEVER as a URL.
    public byte[] readKeyBytes(
            String logicalPath, String expectedCredentialId)
            throws IOException, InterruptedException {
        if (logicalPath == null
                || !logicalPath.matches(
                    "services/prod/payments/hmac/"
                    + "[A-Za-z0-9._-]{1,64}")
                || expectedCredentialId == null
                || !expectedCredentialId.matches(
                    "[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid registry path");
        }

        URI target = vaultBase.resolve(
                "/v1/kv/data/" + logicalPath);
        String token = tokenSupplier.currentToken();
        if (token == null || token.isBlank()) {
            throw new IOException("Vault workload token missing");
        }

        HttpRequest request = HttpRequest.newBuilder(target)
                .timeout(Duration.ofSeconds(3))
                .header("X-Vault-Token", token)
                .header("Accept", "application/json")
                .GET()
                .build();

        // Do not log request headers or response body.
        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            // Do not include body; it may contain sensitive content.
            throw new IOException(
                    "Vault read failed; HTTP " + response.statusCode());
        }

        JsonNode payload = json.readTree(response.body());
        JsonNode record = payload.path("data").path("data");
        String credentialId =
                record.path("credential_id").asText("");
        String encoding = record.path("secret_b64").asText("");
        String algorithm =
                record.path("algorithm").asText("");
        if (!expectedCredentialId.equals(credentialId)
                || !"HmacSHA256".equals(algorithm)
                || !encoding.matches("[A-Za-z0-9+/]{43}=")) {
            throw new IOException("Vault secret schema mismatch");
        }

        try {
            byte[] key = Base64.getDecoder().decode(encoding);
            if (key.length != 32
                    || !Base64.getEncoder()
                        .encodeToString(key).equals(encoding)) {
                throw new IOException("Invalid key encoding");
            }
            return key;
        } catch (IllegalArgumentException invalidBase64) {
            throw new IOException("Invalid key encoding",
                    invalidBase64);
        }
    }
}
```

**Security limitations of this snippet:**

- `vaultBase` configuration must come from an approved source, never controlled by Internet callers. Never disable TLS certificate/hostname checks, and never follow redirects that could leak the token elsewhere.
- `tokenSupplier` is an abstraction; **do not** perform Kubernetes/AppRole login directly using hardcoded secrets. In production, use Vault Agent/client library/properly configured workload auth.
- `logicalPath` comes from a **trusted registry**, and the regex is merely defense in depth. The code intentionally locks the service path for the example and does not handle Vault namespaces or other mounts.
- Jackson `ObjectMapper` is outside the JDK; you must include the dependency and manage security updates. The code **will not compile with `javac` alone without Jackson**.
- `HttpResponse.BodyHandlers.ofString()` and the JSON tree temporarily create `String`s containing the encoded secret: Java does not guarantee wiping them from memory. Do not retain the response body long; evaluate secret material handling, heap dumps, and the threat model.
- `secret_b64` is **standard padded Base64** for exactly 32 key bytes, so the example grammar is **43 alphabet chars + one `=`**, 44 total. Never auto-accept raw text, Base64URL, or hex without a separate contract/version.
- The snippet does not implement retry/backoff, Vault namespace headers, metrics, tracing redaction, circuit breakers, caching, version pinning, or full metadata schemas. These must be added in production.
- **Do not call Vault on every request if latency/availability does not allow it.** Use an immutable cache with explicit expiry/rotation/revocation policies as discussed next.

### 12.2. Why Return `byte[]` Instead of `String`?

`javax.crypto.Mac` takes key bytes. The Base64 string is only the storage representation. Returning `byte[]` makes the byte-level contract explicit and prevents callers from repeating the bug of calling `getBytes(UTF_8)` on the encoded secret.

Although `byte[]` can be overwritten, Java/JCA/JIT/GC may still create temporary copies; **never promise complete memory erasure**. Minimize lifetime, avoid unnecessary copies, and protect heap dumps and debug permissions.

## 13. Caching and Reloading: Security Matters More Than Saving One Vault Call

Avoid this request path:

```text
Every HTTP request from the Internet
    → login to Vault
    → GET KV secret
    → HMAC verify
```

This increases latency, Vault load, and network dependency. Yet poorly designed caching is also dangerous, because **revocations/rotations may not take effect immediately**.

### 13.1. An Immutable Snapshot with Clear Lifecycle

A cached entry might contain:

```text
credentialId
keyId
principalId / tenantId
algorithm = HmacSHA256
signingContract = HMAC-REQUEST-V1
state = ACTIVE | VERIFY_ONLY | REVOKED
secretBytes (guarded in memory)
vaultKvVersion
loadedAt
refreshDeadline
hardExpiry
registryRevision
```

**Principles:**

- Newly loaded snapshots must validate schema, key length, credential binding, state, and policy.
- On successful refresh, **atomically swap** in a new snapshot; never let threads observe half-old, half-new data.
- `hardExpiry` is a policy deadline to stop using stale cached credentials, not derived from Vault's token TTL.
- If Vault is temporarily unavailable, cached entries may be used only **within the agreed valid cache window**, and credential revocation/status must still be verified from a trusted source per policy.
- If the cache has expired or credential revocation status cannot be safely determined, **fail closed**; never accept signatures just because Vault failed.
- Never keep a revoked key's secret as a silent candidate to try HMAC against.
- Have a fast invalidation/rollout path for **emergency revocation**; if invalidation cannot be guaranteed, shrink the cache window or halt sensitive security processing.

### 13.2. Behavior Matrix When Vault Is Unavailable

| Scenario | What is allowed? | What is forbidden |
| --- | --- | --- |
| Cache still valid, credential ACTIVE, and revocation state trusted | May verify with cached bytes per policy. | Never silently extend `hardExpiry` indefinitely. |
| No cache entry for key ID | Return auth/infra error per policy, **do not accept**. | Do not try other keys, do not sign with default key. |
| Cache expired and Vault unreachable | Fail closed. | Never “temporarily skip verification” or fall back to hardcoded plaintext. |
| Vault returns record with changed schema/credential ID | Reject/alert, keep cached version only if policy explicitly allows and within `hardExpiry`. | Do not skip metadata validation. |
| Emergency revoke | Reject key immediately per authoritative registry/control plane; invalidate cache. | Never accept HMAC with old secret just because cache hasn't expired. |
| Vault JWT/token expired | Agent/identity refresh; protect token. | Never use an emergency root token at runtime. |

### 13.3. Throttling and Cache Stampede Prevention

When thousands of requests hit a cache miss for the same key ID:

- Use **single-flight** refresh per key rather than triggering thousands of Vault reads.
- Bound the cache by credential count, and rate-limit unknown key IDs to prevent enumeration/path probing.
- **Negative-cache** unknown key IDs only with a small TTL and clear reason; never cache Vault 503 errors as “key does not exist.”
- Monitor hit/miss, stale age, loading latency, unexpected record changes, and Vault 403/429/5xx.

## 14. Rotation: Issuing a New Key, Bounded Overlap, Revoking the Old Key

Changing a password in Vault **is not** complete rotation of a shared HMAC credential. Because both client and server share the secret, **both parties must coordinate**.

### Lifecycle Example

```text
T0: merchant-a-k1 ACTIVE
    Client signs with K1; verifier accepts k1.

T1: provisioning generates merchant-a-k2 with fresh random K2
    Vault stores k2 at a SEPARATE path; registry assigns principal merchant-A.
    k2 state may be PREPARED (not yet accepted by verifier).

T2: deliver K2 to client via secure channel, test signing fixtures
    Verifier allows k2 verification per rollout policy.

T3: client begins signing new requests with k2
    k2 = ACTIVE; k1 = VERIFY_ONLY (bounded overlap).

T4: overlap ends after in-flight/drain + freshness window
    k1 = REVOKED; any new HMAC using k1 is rejected.

T5: clean up old key material/metadata per retention/audit policy
    Do not delete before ensuring recovery/forensics are not broken.
```

In the following table, **`VERIFY_ONLY`** means *the server may verify remaining valid requests per policy*, **not** that the client should keep using that key to sign new requests.

| State | Should client sign new? | Can server verify? | Condition |
| --- | --- | --- | --- |
| `PREPARED` | No | No, or restricted to canary per policy. | Secret created, not yet activated. |
| `ACTIVE` | Yes | Yes | Key not expired, principal/tenant and HMAC valid. |
| `VERIFY_ONLY` | No | Yes within defined overlap. | Timestamp/nonce must still pass; never skip replay checks. |
| `REVOKED` | No | **No** | Even if HMAC mathematically matches the old secret. |
| `DESTROYED` | No | No | Material no longer available, though distributed copies may remain on client/cache. |

### 14.1. Fast Rotation Scenario When Secret Leak Is Suspected

**Do not use normal overlap** when there is evidence K1 was stolen. Consider:

1. Disable K1 in verifier policy immediately; ensure invalidation reaches all regions/instances.
2. Generate fresh K2 via CSPRNG; never reuse K1.
3. Deliver K2 to the client via an authenticated process and monitor rollout.
4. Preserve authorized audit logs for investigation without printing secrets.
5. Check requests signed with K1 still inside the timestamp window per incident policy; never accept merely because `T` is fresh.
6. Assess business impact; idempotency and replay protection cannot stop someone who knows K1 from creating new requests prior to revocation.

### 14.2. Vault KV Version vs. HMAC Key Version

**Wrong:** overwriting `merchant-a-k1.secret_b64` with K2 and expecting both client key versions to work via Vault KV version history.

**Better:** separate `merchant-a-k1` and `merchant-a-k2` into distinct credentials/paths, each key ID selecting a specific secret, with both states controlled by the registry. KV record versions serve auditing and detecting out-of-band updates — **the verifier must never iterate through versions 1..N**.

### 14.3. Using KV CAS to Prevent Accidental Overwrites

KV v2 supports **Check-And-Set (CAS)** for writes and optional CAS enforcement per configuration. Provisioning/migration tools should use official APIs with expected version conditions to prevent two operators from overwriting the same record concurrently. This is an **administrative** operation, not part of HTTP request HMAC verification.

Avoid passing real secrets in `vault kv put ... secret_b64=<value>` commands in terminals that save history/process arguments. Use a controlled, audited, secure provisioning path.

## 15. Vault and HMAC Verification Are Two Separate Policies

Separate at least **three layers**:

```mermaid
flowchart TD
    A["HTTP request"] --> B["Parse/validate method, URI, covered headers, body"]
    B --> C["Registry: keyId -> identity, status, contract, Vault path"]
    C --> D["Load cached/Vault secret with workload identity"]
    D --> E{"HMAC matches expected raw bytes?"}
    E -->|No| X1["Reject authentication"]
    E -->|Yes| F{"Timestamp fresh?"}
    F -->|No| X2["Reject stale"]
    F -->|Yes| G{"Atomic nonce claim?"}
    G -->|Duplicate| X3["Reject replay"]
    G -->|Store unavailable| X4["Fail closed"]
    G -->|New| H["Authenticated principal"]
    H --> I{"Authorized for action/resource/tenant?"}
    I -->|No| X5["403 / access denied"]
    I -->|Yes| J["Business + idempotency"]
```

A Vault access failure can block **retrieving the key**. It must never translate into “valid signature” or a business permission.

- **Vault authentication:** The workload authenticates to Vault to read secrets.
- **Request authentication:** The client proves knowledge of the shared secret via HMAC over the canonical request.
- **Request authorization:** The backend checks whether the authenticated principal is allowed to perform the action on the resource.
- **Replay protection:** Timestamp and nonce block replaying a signed request.
- **Idempotency:** A POST intent can be retried with a new nonce without duplicating business effects.

**A Key ID is not an authorization token.** A request using a valid K2 can still receive 403 if principal merchant-A attempts to act on merchant-B's resource.

## 16. Java 17+ Runnable Demo: Vault-Like Credential Provider and HMAC Verifier

This section uses **JDK 17 only** and makes no real Vault network calls. It simulates a **Vault secret reader with versioned results**, credential states, secret decoding, HMAC verification, and replay protection. The goal is verifying the **interface contract between secret provider and verifier**; in production replace `InMemoryVault` with `VaultKvV2Reader` or Vault Agent integration with the guarantees discussed.

### 16.1. Illustrative Contract `HMAC-VAULT-V1`

Test request:

```text
POST https://api.example.test/v1/payments?orderId=42
Content-Type: application/json
X-Key-Id: merchant-a-k2
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
Raw body: {"amount":100000}
```

Fixed canonical request for the fixture:

```text
POST
api.example.test
/v1/payments
orderId=42
content-type:application/json
x-key-id:merchant-a-k2
x-nonce:87a3d56ea72d40af89f5b68cb3e831d4
x-timestamp:1767225600
content-type;x-key-id;x-nonce;x-timestamp
<SHA256_RAW_BODY_BYTES_LOWER_HEX>
```

String-to-sign:

```text
UTF8("HMAC-SHA256/HMAC-VAULT-V1\n" + canonicalRequest)
```

Signature transport:

```text
v1=<Base64URLNoPadding(32-byte HMAC-SHA256 tag)>
```

The signed timestamp is Unix epoch seconds; inclusive freshness `P=F=300s`. Nonce is 16 bytes lowercase hex. **The verifier accepts only key IDs permitted by the registry**, and uses the secret at the registry-mapped path without deriving paths from Internet input.

### 16.2. Program

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class VaultSecretHmacDemo {
    private static final HexFormat HEX = HexFormat.of();
    private static final long PAST = 300;
    private static final long FUTURE = 300;
    private static final long NONCE_MARGIN = 60;
    private static final String PREFIX =
            "HMAC-SHA256/HMAC-VAULT-V1\n";
    private static final String SIGNED_HEADERS =
            "content-type;x-key-id;x-nonce;x-timestamp";

    private VaultSecretHmacDemo() {}

    enum State { ACTIVE, VERIFY_ONLY, REVOKED }
    enum Decision {
        ACCEPT, MALFORMED, UNAUTHENTICATED,
        STALE, REPLAY, UNAVAILABLE, FORBIDDEN
    }

    // Data managed by a trusted control plane.
    record RegistryEntry(
            String keyId, String principal, String vaultPath,
            State state) {}

    // Snapshot read from Vault KV v2; kvVersion is NOT keyId.
    record VaultRecord(
            String credentialId, String secretB64,
            String algorithm, int kvVersion) {}

    interface VaultReader {
        // null: logical path does not exist; exception: outage.
        VaultRecord read(String trustedPath);
    }

    static final class InMemoryVault implements VaultReader {
        private final ConcurrentHashMap<String, VaultRecord> records =
                new ConcurrentHashMap<>();
        volatile boolean unavailable;

        void put(String path, VaultRecord record) {
            records.put(path, record);
        }

        @Override
        public VaultRecord read(String trustedPath) {
            if (unavailable) {
                throw new IllegalStateException("Vault unavailable");
            }
            return records.get(trustedPath);
        }
    }

    interface NonceStore {
        boolean claim(String key, long expiresAt, long now);
    }

    // Atomic WITHIN ONE JVM, not durable/distributed/cleaned up.
    static final class LocalNonceStore implements NonceStore {
        private final ConcurrentHashMap<String, Long> seen =
                new ConcurrentHashMap<>();

        @Override
        public boolean claim(
                String key, long expiresAt, long now) {
            if (expiresAt <= now) {
                throw new IllegalStateException("Invalid nonce expiry");
            }
            AtomicBoolean inserted = new AtomicBoolean(false);
            seen.compute(key, (ignored, oldExpiry) -> {
                if (oldExpiry == null || oldExpiry <= now) {
                    inserted.set(true);
                    return expiresAt;
                }
                return oldExpiry;
            });
            return inserted.get();
        }
    }

    record Request(
            String method, String keyId, String timestamp,
            String nonce, byte[] rawBody, String signature) {
        Request {
            Objects.requireNonNull(method);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(timestamp);
            Objects.requireNonNull(nonce);
            Objects.requireNonNull(rawBody);
            Objects.requireNonNull(signature);
            rawBody = rawBody.clone();
        }
        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    private static void validate(Request r) {
        if (!"POST".equals(r.method())
                || !r.keyId().matches("[A-Za-z0-9._-]{1,64}")
                || !r.timestamp().matches("[1-9][0-9]{9,10}")
                || !r.nonce().matches("[0-9a-f]{32}")
                || r.rawBody().length > 64 * 1024) {
            throw new IllegalArgumentException(
                    "Invalid request contract");
        }
    }

    private static long seconds(String timestamp) {
        validateTimestamp(timestamp);
        return Long.parseLong(timestamp);
    }

    private static void validateTimestamp(String timestamp) {
        if (!timestamp.matches("[1-9][0-9]{9,10}")) {
            throw new IllegalArgumentException(
                    "Noncanonical epoch seconds");
        }
    }

    // Exact 32-byte standard Base64, padded with 1 '=' character.
    private static byte[] decodeSecret(VaultRecord record) {
        if (!"HmacSHA256".equals(record.algorithm())
                || !record.secretB64()
                    .matches("[A-Za-z0-9+/]{43}=")
                || record.kvVersion() < 1) {
            throw new IllegalStateException(
                    "Invalid secret record");
        }
        byte[] key = Base64.getDecoder()
                .decode(record.secretB64());
        if (key.length != 32
                || !Base64.getEncoder().encodeToString(key)
                        .equals(record.secretB64())) {
            throw new IllegalStateException(
                    "Noncanonical key encoding");
        }
        return key;
    }

    private static String canonical(Request r)
            throws GeneralSecurityException {
        validate(r);
        byte[] hash = MessageDigest.getInstance("SHA-256")
                .digest(r.rawBody());
        return String.join("\n",
                "POST",
                "api.example.test",
                "/v1/payments",
                "orderId=42",
                "content-type:application/json",
                "x-key-id:" + r.keyId(),
                "x-nonce:" + r.nonce(),
                "x-timestamp:" + r.timestamp(),
                SIGNED_HEADERS,
                HEX.formatHex(hash));
    }

    private static byte[] tag(
            byte[] secret, Request request)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal((PREFIX + canonical(request))
                .getBytes(StandardCharsets.UTF_8));
    }

    private static String encodeSignature(byte[] rawTag) {
        if (rawTag.length != 32) {
            throw new IllegalArgumentException("Unexpected tag length");
        }
        return "v1=" + Base64.getUrlEncoder()
                .withoutPadding().encodeToString(rawTag);
    }

    private static byte[] decodeSignature(String wire) {
        if (!wire.matches("v1=[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException(
                    "Noncanonical signature grammar");
        }
        String value = wire.substring(3);
        byte[] rawTag = Base64.getUrlDecoder().decode(value);
        if (rawTag.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(rawTag).equals(value)) {
            throw new IllegalArgumentException(
                    "Noncanonical signature encoding");
        }
        return rawTag;
    }

    // Client signs with OOB-provisioned secret.
    // Test uses fixture bytes; REAL clients do not arbitrarily fetch
    // keys from the verifier's internal Vault.
    static Request sign(Request unsigned, byte[] clientSecret)
            throws GeneralSecurityException {
        return new Request(unsigned.method(), unsigned.keyId(),
                unsigned.timestamp(), unsigned.nonce(),
                unsigned.rawBody(),
                encodeSignature(tag(clientSecret, unsigned)));
    }

    static Decision verify(
            Request request,
            Map<String, RegistryEntry> registry,
            VaultReader vault, NonceStore replay,
            Clock clock, boolean authorized) {
        try {
            validate(request);
            RegistryEntry entry = registry.get(request.keyId());
            if (entry == null || entry.state() == State.REVOKED) {
                return Decision.UNAUTHENTICATED;
            }
            if (!entry.keyId().equals(request.keyId())
                    || !entry.vaultPath().matches(
                        "services/prod/payments/hmac/"
                        + "[A-Za-z0-9._-]{1,64}")) {
                return Decision.UNAUTHENTICATED;
            }

            // Reject malformed client signature before any Vault read.
            byte[] provided = decodeSignature(request.signature());
            VaultRecord material = vault.read(entry.vaultPath());
            if (material == null
                    || !material.credentialId()
                        .equals(entry.keyId())) {
                return Decision.UNAUTHENTICATED;
            }
            byte[] secret = decodeSecret(material);
            byte[] expected = tag(secret, request);
            if (!MessageDigest.isEqual(expected, provided)) {
                return Decision.UNAUTHENTICATED;
            }

            long signedAt = seconds(request.timestamp());
            long now = clock.instant().getEpochSecond();
            if (signedAt < now - PAST
                    || signedAt > now + FUTURE) {
                return Decision.STALE;
            }

            // Replay namespace scoped to verified credential.
            String replayKey = entry.keyId() + ":" + request.nonce();
            long expiresAt = signedAt + PAST + NONCE_MARGIN;
            if (!replay.claim(replayKey, expiresAt, now)) {
                return Decision.REPLAY;
            }

            // Authenticated, still must check authorization.
            if (!authorized) {
                return Decision.FORBIDDEN;
            }
            return Decision.ACCEPT;
        } catch (IllegalArgumentException malformed) {
            return Decision.MALFORMED;
        } catch (GeneralSecurityException cryptoFailure) {
            return Decision.UNAVAILABLE;
        } catch (RuntimeException outage) {
            return Decision.UNAVAILABLE; // Fail closed.
        }
    }

    private static Request unsigned(
            String keyId, String nonce, String timestamp,
            String body) {
        return new Request(
                "POST", keyId, timestamp, nonce,
                body.getBytes(StandardCharsets.UTF_8), "");
    }

    private static void expect(Decision actual, Decision wanted) {
        if (actual != wanted) {
            throw new AssertionError(
                    "Expected " + wanted + ", got " + actual);
        }
    }

    public static void main(String[] args) throws Exception {
        // PUBLIC TEST KEY only, never use in production.
        byte[] key1 = HEX.parseHex(
                "000102030405060708090a0b0c0d0e0f"
              + "101112131415161718191a1b1c1d1e1f");
        byte[] key2 = HEX.parseHex(
                "f0e0d0c0b0a090807060504030201000"
              + "ffeeddccbbaa99887766554433221100");

        InMemoryVault vault = new InMemoryVault();
        String path1 =
                "services/prod/payments/hmac/merchant-a-k1";
        String path2 =
                "services/prod/payments/hmac/merchant-a-k2";
        vault.put(path1, new VaultRecord(
                "merchant-a-k1",
                Base64.getEncoder().encodeToString(key1),
                "HmacSHA256", 7));
        vault.put(path2, new VaultRecord(
                "merchant-a-k2",
                Base64.getEncoder().encodeToString(key2),
                "HmacSHA256", 1));

        // k1 KV version 7 is unrelated to k1 credential version;
        // k2 KV version 1 is unrelated to k2 credential version.
        Map<String, RegistryEntry> registry = Map.of(
                "merchant-a-k1", new RegistryEntry(
                        "merchant-a-k1", "merchant-A", path1,
                        State.VERIFY_ONLY),
                "merchant-a-k2", new RegistryEntry(
                        "merchant-a-k2", "merchant-A", path2,
                        State.ACTIVE));

        Clock fixed = Clock.fixed(
                Instant.ofEpochSecond(1767225600L), ZoneOffset.UTC);
        String n1 = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
        String n2 = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";

        Request k2Request = sign(
                unsigned("merchant-a-k2", n1, "1767225600",
                        "{\"amount\":100000}"), key2);
        LocalNonceStore sharedReplay = new LocalNonceStore();
        expect(verify(k2Request, registry, vault,
                sharedReplay, fixed, true), Decision.ACCEPT);
        expect(verify(k2Request, registry, vault,
                sharedReplay, fixed, true), Decision.REPLAY);

        // Alter body while keeping signature: HMAC mismatch.
        Request tamperedBody = new Request(
                k2Request.method(), k2Request.keyId(),
                k2Request.timestamp(), k2Request.nonce(),
                "{\"amount\":900000}".getBytes(StandardCharsets.UTF_8),
                k2Request.signature());
        expect(verify(tamperedBody, registry, vault,
                new LocalNonceStore(), fixed, true),
                Decision.UNAUTHENTICATED);

        // Use wrong key1 to sign request claiming keyId k2:
        // verifier selects secret K2 solely via registry.
        Request wrongKey = sign(
                unsigned("merchant-a-k2", n2, "1767225600",
                        "{\"amount\":100000}"), key1);
        expect(verify(wrongKey, registry, vault,
                new LocalNonceStore(), fixed, true),
                Decision.UNAUTHENTICATED);

        // Rotation: k1 VERIFY_ONLY can still verify
        // valid requests within overlap.
        Request k1Request = sign(
                unsigned("merchant-a-k1", n1, "1767225600",
                        "{}"), key1);
        expect(verify(k1Request, registry, vault,
                new LocalNonceStore(), fixed, true), Decision.ACCEPT);

        // K1 REVOKED: secret still exists in Vault,
        // but verifier MUST reject.
        Map<String, RegistryEntry> afterRevoke = Map.of(
                "merchant-a-k1", new RegistryEntry(
                        "merchant-a-k1", "merchant-A", path1,
                        State.REVOKED),
                "merchant-a-k2", registry.get("merchant-a-k2"));
        expect(verify(k1Request, afterRevoke, vault,
                new LocalNonceStore(), fixed, true),
                Decision.UNAUTHENTICATED);

        // Stale timestamp with valid HMAC.
        Request stale = sign(
                unsigned("merchant-a-k2", n2, "1767225299",
                        "{}"), key2);
        expect(verify(stale, registry, vault,
                new LocalNonceStore(), fixed, true),
                Decision.STALE);

        // Credential authenticated but principal lacks permission.
        expect(verify(k2Request, registry, vault,
                new LocalNonceStore(), fixed, false),
                Decision.FORBIDDEN);

        // Vault unavailable: never accept request even if tag might match.
        vault.unavailable = true;
        expect(verify(k2Request, registry, vault,
                new LocalNonceStore(), fixed, true),
                Decision.UNAVAILABLE);
        vault.unavailable = false;

        // Record has corrupted Base64/metadata: fail closed, no empty key.
        vault.put(path2, new VaultRecord(
                "merchant-a-k2", "broken", "HmacSHA256", 2));
        expect(verify(k2Request, registry, vault,
                new LocalNonceStore(), fixed, true),
                Decision.UNAVAILABLE);

        System.out.println(
                "PASS: Vault-like HMAC secret / rotation / replay");
    }
}
```

Run in a **JDK 17+** environment with matching filename:

```bash
javac VaultSecretHmacDemo.java
java VaultSecretHmacDemo
```

Expected output on success:

```text
PASS: Vault-like HMAC secret / rotation / replay
```

**Verification note:** The code above is an illustration for learners to compile and run themselves; it does not claim to have been executed against a live Vault cluster/Java runtime. `InMemoryVault` is only a fake provider holding Vault KV v2-like data, and **performs no Vault authentication, TLS, or KV HTTP reads**.

### 16.3. Demo Limitations

1. `VaultRecord` models only part of a KV response; it does not parse real JSON or check KV metadata deletion/destroyed/revisions.
2. `RegistryEntry.state` is assumed to be securely distributed. Production requires fast invalidation/revocation and state synchronization per trust model.
3. `LocalNonceStore` is atomic within one JVM only and performs no cleanup; production uses a shared atomic store with TTL `T+P+margin` and appropriate consistency guarantees.
4. Endpoint/method/authority/path/query/Content-Type are **fixed in the canonical fixture**; a real HTTP adapter must verify actual received values and reject duplicate signed headers before coalescing.
5. `Request` carries no raw HTTP wire fields; this example does not replace proxy/gateway integration tests, UTF-8/body streaming, or a full canonical URI implementation.
6. `boolean authorized` only illustrates business authorization; it does not replace checking principal/action/tenant/resource.
7. The demo has no caching, key refresh, token renewal, audit logging, secret zeroization guarantees, or secret provisioning workflow. Do not use this class as-is as a production HMAC server.
8. The public test keys shown must **never** be used to issue real credentials, and fixed nonces/timestamps are only for fixture reproducibility.

## 17. Why `VERIFY_ONLY` and KV Version History Must Not Be Mixed

Consider a real-world bug:

```text
KV path: services/prod/payments/hmac/merchant-a-k1
KV v2 versions:
  version 6 -> old secret K1
  version 7 -> new secret K2

Client headers:
  X-Key-Id: merchant-a-k1

Broken server behavior:
  try Vault version 7 first; if HMAC fails, try version 6.
```

This bug **expands the accepted secret set without policy**, complicates revocation, and can enable downgrades. It can also let clients keep signing with K1 indefinitely because the server silently falls back.

**Proper design:** `keyId` identifies **one credential with its own state and specific secret**. On rotation, create a new key ID or explicit version mapping and update signer/verifier per plan. Vault record versions are for auditing and concurrency writes, not a list of candidate keys to try.

### When a Release Must Be Rolled Back

Rolling back application code does not permit restoring an old key already marked **`REVOKED`**. If a software rollback leaves code understanding only k1, you must issue a compatible credential or pause the service; **never re-enable a compromised secret** for operational convenience.

## 18. End-to-End Testing Through Gateways and Distributed Environments

Vault secrets must be accurate across every verifier instance, yet “being able to read Vault” is not enough to authenticate requests properly:

```mermaid
sequenceDiagram
    participant C as Client SDK
    participant G as Gateway
    participant V1 as Verifier pod A
    participant V2 as Verifier pod B
    participant KV as Vault KV v2
    participant N as Shared nonce store
    C->>G: Signed POST + keyId + timestamp + nonce
    G->>V1: Forward signed request
    V1->>KV: Read/load authorized secret K
    KV-->>V1: Correct KV data/version
    V1->>V1: HMAC + freshness
    V1->>N: Atomic nonce claim
    N-->>V1: New
    G->>V2: Retry/replay same signed attempt
    V2->>KV: Read/load same key ID K
    KV-->>V2: Correct secret snapshot
    V2->>V2: HMAC + freshness
    V2->>N: Atomic nonce claim
    N-->>V2: Duplicate
```

### Gateway Scenarios That Cause False HMAC Mismatches

| Mutation | Consequence | How to check |
| --- | --- | --- |
| Gateway changes `Host`/`:authority` or route prefix | Client/server canonical requests diverge. | Verify at agreed boundary or use protected original target. |
| Proxy normalizes path/query before verifier | Different HMAC or backend interprets differently. | Canonicalize consistently, reject ambiguity. |
| Gateway changes header field-name casing | HTTP names are case-insensitive; values not necessarily so. | Normalize **names** per contract, preserve values. |
| Gateway strips/mutates signed timestamp/nonce | Old tag becomes invalid. | Never modify covered metadata after signing. |
| Proxy decompresses/reserializes JSON | Different body SHA-256. | Sign/verify the exact agreed representation. |
| Gateway uses stale key registry | May accept revoked keys or reject new keys. | Synchronize revocation/change policies. |
| Both gateway and service verify/claim the same nonce | Double-claim causes valid request rejection. | One authoritative claim boundary / trusted delegation. |
| HTTP/1.1 → HTTP/2 | Different header framing/casing; semantic components must align. | End-to-end golden tests. |

**Vault does not “fix” canonicalization.** It only supplies secret bytes. The executed request must match the HMAC-protected request, never trusting client-supplied forwarded identity/URI headers.

## 19. Fail-Closed Is an Operational Policy, Not an Arbitrary Catch-All

A payments API can encounter:

```text
Vault GET timeout
Credential registry unavailable
Secret record malformed
Secret KV version unexpectedly changed
Nonce store unavailable
Clock skew exceeds freshness policy
Key marked REVOKED
```

None of these allow:

```java
try {
    verifyHmac(request);
} catch (Exception ignored) {
    return ACCEPT; // DANGEROUS
}
```

Proper behavior depends on the error source:

| Error | Decision | Suggested HTTP response |
| --- | --- | --- |
| Key ID unknown/REVOKED | Authentication denied. | 401 or contract-defined auth code. |
| HMAC mismatch | Authentication denied. | 401 or generic invalid signature. |
| Vault credential/token expired but auth refresh succeeds | Continue after safe refresh. | No error if completed within budget. |
| Vault 403/5xx, cache invalid | Verification unavailable, fail closed. | 503 or appropriate service error. |
| Vault schema/secret Base64 invalid | Configuration/credential corruption; fail closed. | Internal 503/5xx, never expose raw secret. |
| Timestamp stale / nonce reused | Reject request per freshness/replay policy. | 4xx per contract. |
| HMAC passes but principal lacks permission | Authorization denied. | 403; never grant access just because secret is valid. |
| Idempotency store unavailable after auth | Do not create business side effect. | 503 or error per policy. |

**Do not return secret lookup details to Internet callers.** Use generic external error codes alongside controlled, detailed internal metrics/logs.

## 20. Observability and Auditing: Spotting Anomalies Without Leaking Secrets

### Recommended Metrics

- `vault_secret_load_success_total`, `vault_secret_load_failure_total` by service/environment (never attach secret values).
- `vault_secret_load_latency_seconds` and cache hit/miss/stale age.
- `vault_token_renewal_failure_total`, auth method login failures.
- `credential_revoke_propagation_lag_seconds` and stale credential entry counts.
- `hmac_invalid_signature_total` / `hmac_accepted_total`.
- `replay_nonce_rejected_total`, `replay_store_unavailable_total`.
- `vault_kv_version_unexpected_change_total` and invalid schema counts.
- `authorization_forbidden_total`, idempotency conflicts.
- Alerts for clock skew, key rotation nearing deadline, and prolonged overlap.

### Audit Boundaries

Vault audit devices record secret access per Vault's audit model; **do not assume audit logs are insensitive**. Fields may be HMAC-hashed or handled specifically per configuration, yet paths, identities, timestamps, and metadata remain valuable to attackers. Protect read access, retention, and integrity of audit logs.

**Never log:**

- Raw HMAC secrets or their Base64 encoding.
- Vault tokens/`secret_id`/Kubernetes JWTs.
- Entire Vault API responses containing `data.data.secret_b64`.
- Raw request bodies containing PII/payment data, or full signatures unnecessarily.
- Stack traces containing URLs with tokens or debug dumps containing heap key material.

You may log **correlation IDs**, masked key IDs if necessary, authenticated principals/tenants per privacy policy, KV version metadata, decision categories, and refresh timestamps.

## 21. Test Matrix for Vault Secrets in HMAC Request Authentication

Use **public fixtures** and a secret manager in a dedicated test environment. Never use production credentials or print secrets to CI output.

| # | Scenario | Expected outcome |
| --- | --- | --- |
| 1 | Generate 32-byte secret with `SecureRandom`. | CSPRNG distribution, standard Base64 encodes to exact 44 chars. |
| 2 | Use Base64 text bytes as HMAC key instead of decoding. | Golden vector mismatch; test detects bug. |
| 3 | Valid Vault Base64 secret, decoded to 32 bytes. | Ready to init `Mac`. |
| 4 | Missing/empty Vault secret. | Fail closed, never use empty/default key. |
| 5 | Base64 invalid alphabet or padding. | Reject schema. |
| 6 | Noncanonical Base64 that still decodes. | Reject on re-encode mismatch. |
| 7 | Record secret length is 16 bytes when contract requires 32. | Reject credential schema. |
| 8 | Record algorithm other than `HmacSHA256`. | Reject, no downgrade. |
| 9 | KV version=7 with key ID k1. | Do not infer HMAC version from KV version. |
| 10 | KV read response has two `data` layers. | Parser reads `data.data.secret_b64` properly. |
| 11 | Accessing KV v2 with path missing `data/`. | Integration test catches wrong path. |
| 12 | Verifier token has `read` only on exact path. | Reads successfully; no create/update/delete/list outside policy. |
| 13 | Verifier attempts to read another tenant's secret. | Vault ACL denies. |
| 14 | Verifier attempts to write secret. | Vault ACL denies. |
| 15 | Verifier token expired. | Valid auth refresh or fail closed. |
| 16 | Vault 403 due to misconfigured policy. | Fail closed, never fall back to root token. |
| 17 | Vault 404 nonexistent path/version. | Do not try other keys, do not accept. |
| 18 | Vault 429/rate limiting. | Backoff/circuit breaker, never bypass auth. |
| 19 | Vault 5xx/timeout. | Cache policy or fail closed; never accept unconditionally. |
| 20 | Wrong TLS server certificate/hostname. | Reject connection, never disable TLS. |
| 21 | HTTP redirect from Vault to another host. | Never forward Vault token; redirects disabled. |
| 22 | Client sends key ID containing `../` or percent-encoding. | Reject grammar, never build Vault path from raw key ID. |
| 23 | Registry path and payload `credential_id` mismatch. | Reject/alert, never verify with wrong secret. |
| 24 | Registry principal/tenant mismatches expected. | Do not assign wrong identity, reject inconsistency. |
| 25 | High-rate probing with unknown key IDs. | Rate limit/negative cache policy, avoid unbounded Vault requests. |
| 26 | Secret manager read succeeds, request HMAC valid. | Passes authentication, proceeds to freshness/replay/authz. |
| 27 | Invalid request HMAC tag despite successful Vault read. | Reject authentication. |
| 28 | Client signs with K1 while claiming key ID K2. | Reject, never try all secrets. |
| 29 | Modify method/path/query or body while keeping tag. | HMAC mismatch if contract covers them fully. |
| 30 | Signed timestamp modified while keeping tag. | HMAC mismatch. |
| 31 | Timestamp too old but HMAC valid. | Reject freshness. |
| 32 | Nonce already claimed, HMAC still valid. | Reject replay. |
| 33 | Shared nonce store fails. | Fail closed, never skip replay check. |
| 34 | Valid HMAC, caller lacks permission on tenant B. | Authorization denies, no side effects. |
| 35 | Key k1 ACTIVE, verify k1 request. | Accepted if all other conditions pass. |
| 36 | Key k2 PREPARED, not yet activated. | Do not accept k2-signed requests outside canary policy. |
| 37 | k2 ACTIVE, k1 VERIFY_ONLY during overlap. | New k2 signer valid, k1 verifies valid requests per policy. |
| 38 | k1 REVOKED while secret still exists in Vault/cache. | Reject immediately per revoke policy. |
| 39 | KV record silently overwritten under same key ID. | Version/schema monitor detects, never tries old versions. |
| 40 | KV CAS write conflict when two provisioners update concurrently. | No unintended overwrite; expected version checked. |
| 41 | Emergency revoke fails to reach one pod. | Test detects stale acceptance, fixes invalidation/fail closed. |
| 42 | Vault Agent file updated while JVM reads it. | Never read half-file/partial secret; atomic reload. |
| 43 | Agent template file permissions too permissive. | Security test/linter fails, block deployment. |
| 44 | Secret accidentally appears in CI logs or stdout. | Secret scanner detects, incident revocation triggered. |
| 45 | Heap dump contains key material in prod. | Dump permissions restricted/encrypted/forensic workflow. |
| 46 | Cache miss across 1,000 requests for same credential. | Single-flight load, rate limits. |
| 47 | Cache expired during Vault outage. | Fail closed; never implicitly extend TTL. |
| 48 | Cache within TTL but credential just revoked. | Invalidation/registry revision blocks acceptance per policy. |
| 49 | Two verifier nodes use different secret versions due to refresh lag. | Golden/canary detects; roll out valid state. |
| 50 | Multi-region Vault outage during key rotation. | Controlled rollback/rollforward playbook, never accept revoked key. |
| 51 | Gateway modifies URI/query/body after client signs. | Reject or verify at the right trust boundary. |
| 52 | Gateway claims nonce then backend claims again. | Choose one authoritative claim point. |
| 53 | Duplicate `X-Key-Id` / `Authorization` / nonce headers. | Reject at ingress before coalescing. |
| 54 | Retry POST with new nonce, keeping old Idempotency-Key. | Do not duplicate business effect if idempotency store works. |
| 55 | Retry POST after key rotation from k1 to k2. | Stable principal/idempotency identity, no duplicates created. |
| 56 | Gateway trusts client-sent `X-Authenticated-Principal`. | Security test detects bypass, strips/overwrites. |
| 57 | One tenant's credential key leaked. | Scope/ACL limits blast radius; revocation does not affect other tenants. |
| 58 | Vault token leaked. | Policy limits permissions; revoke token/incident response. |
| 59 | Secret leaked in VCS history. | Revoke/rotate secret, don't merely delete latest commit. |
| 60 | Backup restore reverts registry so old key becomes ACTIVE. | Detects state rollback, never re-enables revoked key. |

### Mandatory Assertions for a Safe Integration Test

- Secrets are fetched from **the exact trusted-registry path** with matching payload version/schema.
- Service tokens **cannot** read/write outside their scope.
- Every HMAC mismatch, revoked credential, stale/replay, and forbidden request **produces no side effects**.
- Vault unavailability never causes an auth bypass; cache behavior respects `hardExpiry` and revocation policy.
- Rotation never rejects clients using K2 due to the verifier trying K1, nor retains K1 once `REVOKED`.
- Gateway and backend agree on **the same covered method/URI/headers/body bytes**, with no parser differentials.
- Secrets never appear in response logs, app audit logs, crash diagnostics, or test reports.

## 22. Troubleshooting: HMAC Requests Failing After Moving Secrets to Vault

Never use production secrets to debug by printing to the console. Use public fixtures or non-secret metadata hashes.

```text
01. Which keyId and signing contract version is the client signing with?
02. Does the registry map keyId → stable credential, principal, state, and path accurately?
03. Is the Vault workload identity/login token still valid?
04. Does the Vault read policy for kv/data/<path> match the KV v2 mount?
05. Does GET return 200, with valid JSON root.data.data and metadata?
06. Is secret_b64 standard Base64 decoding to exact 32 bytes?
07. Has the Vault KV version been unexpectedly overwritten or rolled back?
08. Is the server accidentally using raw Base64 string bytes as the key?
09. Do client and server share identical raw secret bytes
    (verified with safe fixtures, NEVER log production secrets)?
10. Are JCA algorithm HmacSHA256 and signature encoding correct?
11. Do canonical method/authority/path/query/signed headers/body match?
12. Is timestamp UTC epoch seconds, not millis or local time?
13. Is nonce signed, stored atomically, with TTL covering T+P+margin?
14. Is credential state ACTIVE/VERIFY_ONLY/REVOKED synced across nodes?
15. Is cache reload stale, or did the Vault Agent file fail to update?
16. Is the gateway rewriting covered fields or injecting credential headers?
17. Is the request authenticated yet authorization for resource/tenant denied?
18. Did the POST retry keep Idempotency-Key while refreshing nonce/tag?
```

| Symptom | Common cause | Check step |
| --- | --- | --- |
| After switching to Vault all HMACs fail. | Using Base64 string bytes instead of decoded key, or wrong Vault path. | Check schema + public HMAC fixture. |
| Only some pods verify successfully. | Desynchronized cache/Agent updates, differing registry revisions. | Compare key ID/record metadata version and state on each pod. |
| After rotation k2 requests are rejected. | Vault policy lacks k2 read access, state not ACTIVE, wrong rollout order. | Check role/policy/registry and canary. |
| Revoked k1 can still sign new requests. | Stale cache, code falling back to old key, revoke not propagated across regions. | Emergency invalidate, audit signer selection. |
| Vault 403 for workload A while B reads fine. | Different SA/namespace/role/policy. | Compare identity bindings and KV v2 `data/` paths, never grant root. |
| Vault 404 for a secret visible in the UI. | Wrong mount/path/version or deleted record. | Check `kv/data/...` API path and metadata separately. |
| Fails through gateway, passes on direct call. | Authority/URI/header/body rewriting. | Golden canonical request at trust boundary. |
| HMAC passes but returns 403. | Missing permission on resource/tenant. | Check authorization, do not change HMAC key. |
| HMAC passes but POST executes twice. | Broken replay/idempotency policies, not Vault. | Check nonce claim and idempotency state. |

## 23. Production Readiness Checklist for Vault Secrets

### Design

- [ ] HMAC keys generated via CSPRNG under explicit entropy/length policy.
- [ ] Key ID, credential identity, principal/tenant, and state have a trusted source of truth.
- [ ] Vault KV v2 mount, logical path, `data/` API, and `read` policy are exact.
- [ ] Verifier read permissions are separated from provisioner/rotation write permissions.
- [ ] Vault tokens/root tokens and customer credentials are never misused across roles.
- [ ] Workload auth (Kubernetes/JWT/AppRole...) has TTL, renewal, and least privilege.
- [ ] KV version, HMAC credential version, and Vault token TTL are documented separately.
- [ ] Secret Base64 is only for storing/transporting bytes, never confused with encryption.
- [ ] Rotation runbook, canary, overlap deadline, and emergency revocation exist.
- [ ] Cache refresh/`hardExpiry`/invalidation/unknown outcomes are defined as fail closed.

### Implementation

- [ ] No hardcoded secrets; prevent leaks via env, CLI args, image layers, and logs.
- [ ] HTTPS/TLS verification to Vault is never disabled; do not follow redirects with tokens.
- [ ] Never construct Vault paths directly from client-supplied key IDs; look up in registry.
- [ ] Each key ID maps to one specific secret; never try all KV versions/secrets.
- [ ] `Mac.init` receives decoded `byte[]` key matching HmacSHA256.
- [ ] Signed timestamp/nonce/keyId/method/URI/headers/body match canonical contract.
- [ ] Atomic replay store with sufficient TTL; separate idempotency store for POST retries.
- [ ] Authentication, replay, and authorization have independent decisions.
- [ ] HTTP/gateway rejects duplicate credentials/signed headers and parser ambiguities.
- [ ] Vault Agent/file/HTTP cache reloads are controlled, never reading partial secrets.

### Operations

- [ ] Alerts for Vault auth/load errors, stale caches, and credential revocation lag.
- [ ] Audit secret reads/writes and rotation events with restricted audit access.
- [ ] Run incident drills: token leak, secret leak, Vault outage, key rollback.
- [ ] Test across multiple instances/regions, gateway transformations, and failover.
- [ ] Responses and logs never expose secrets or KV JSON.
- [ ] Key rotation does not reset idempotency history or expand credential permissions.
- [ ] Retention and key material destruction follow policy; never blindly restore compromised keys.

## 24. Hands-On Exercises

### Exercise A — Designing Vault KV v2 Structure

Create a logical path design for three tenants with keys k1/k2 across two environments `dev`/`prod`. Write a read-only policy for **one service's** production verifier and a separate provisioning policy.

**Success criteria:** No service in dev/tenant A can read prod/tenant B keys; `data/`/`metadata/` match KV v2 properly, with no root token needed.

### Exercise B — Secret Encoding and Java Signer

Take 32 public test bytes, standard Base64-encode them, store in a fake KV payload, then decode. Compute HMAC-SHA256 over the fixture canonical request.

**Success criteria:** Exact full tag, decoder rejects malformed/short Base64, test proves calling `getBytes(UTF_8)` on Base64 text yields a different tag.

### Exercise C — Rotation and Revocation

Simulate `k1 ACTIVE → k2 PREPARED → k2 ACTIVE/k1 VERIFY_ONLY → k1 REVOKED` across two verifier pods with caching.

**Success criteria:** No service interruption beyond expected overlap; all verifiers reject k1 upon revocation; no fallback to KV versions; Vault outage does not re-open k1.

### Exercise D — Vault Fault Injection

Simulate Vault 403, 404, 429, TLS failure, timeout, and response missing `data.data.secret_b64`.

**Success criteria:** None of these bypass HMAC; cache is used only within policy, and metrics are emitted without logging secrets.

### Exercise E — End-to-End Gateway + Replay + Idempotency

A client signs a payment POST using its provisioned shared key; send through the gateway, then replay the exact request and retry with a new nonce/old Idempotency-Key.

**Success criteria:** First HMAC succeeds, replaying the same nonce is rejected cluster-wide, valid retry does not create a second payment, and callers from another tenant cannot fetch data via cached results.

## 25. Self-Check Questions

**Question 1.** Does Vault KV v2 automatically replace HMAC verification on HTTP requests?

*Answer:* No. Vault stores/serves secrets; the verifier still must construct the canonical request and check HMAC, timestamp, nonce, and then authorization.

**Question 2.** Is a Vault token the client's shared HMAC secret?

*Answer:* No. A Vault token is the credential for a workload calling the Vault API; the HMAC shared secret is used between client and API server per the signing contract.

**Question 3.** If a KV record has `version=7`, must the client send `keyId=k7`?

*Answer:* No. KV version is the version of the Vault record at a path; the HMAC key ID and lifecycle are governed separately by the credential registry.

**Question 4.** May `secret_b64.getBytes(UTF_8)` be used as the key for `Mac`?

*Answer:* No if the contract stores Base64 of raw secret bytes. You must call `Base64.getDecoder().decode(secret_b64)` and validate length/format.

**Question 5.** Is granting the verifier `kv/*` and `sudo` appropriate to avoid 403 errors?

*Answer:* No. Fix the exact path/policy and grant only required `read` per least privilege; broad root/wildcards expand the blast radius.

**Question 6.** Why shouldn't raw key IDs be used directly as Vault path names appended to URLs?

*Answer:* Unauthenticated callers could manipulate path lookups or enumerate paths. Require strict grammar and a trusted registry mapping credentials → allowed paths.

**Question 7.** Does a Vault KV v2 secret automatically expire when the Vault token reading it expires?

*Answer:* No. Vault token TTL controls access to Vault; static secrets in KV are stored data with their own lifecycle/retention.

**Question 8.** Why is hardcoding a root Vault token inside a container dangerous?

*Answer:* It has overly broad permissions, easily leaks via images/configs/diagnostics, and lets attackers read or modify many secrets. Use workload identity and tightly scoped tokens.

**Question 9.** When Vault is unavailable, should requests be accepted automatically because an earlier secret load succeeded?

*Answer:* No. Cached entries may be used only while still valid and revocation status satisfies policy; otherwise fail closed.

**Question 10.** Can HMAC key rotation be done by overwriting the secret at the same path and having the verifier try every KV version?

*Answer:* No. Create separate credentials/key IDs and roll out/overlap/revoke per policy; KV version history is not a list of verification-authorized keys.

**Question 11.** What does `VERIFY_ONLY` mean?

*Answer:* The server may verify remaining valid requests using the key during overlap, while the client should stop creating new signing attempts with it; once revoked it must be rejected completely.

**Question 12.** Why doesn't a Vault Agent template eliminate secret leakage risk?

*Answer:* The template file contains a plaintext secret readable from filesystem/backups/processes; you still need strict permissions, volume isolation, atomic reload, and log protection.

**Question 13.** Do a valid HMAC and a secret freshly retrieved from Vault prove the principal is allowed to create payments for another tenant?

*Answer:* No. HMAC authenticates the credential; authorization checks principal/action/resource separately.

**Question 14.** Why is a replay database still needed when secrets are stored in Vault?

*Answer:* An old request with a valid HMAC can still be replayed within the timestamp window. An atomic nonce replay store blocks resending the same attempt.

**Question 15.** If key k1 leaks, can an attacker generate new nonces and sign new requests?

*Answer:* Yes, until the verifier revokes k1 and the system blocks requests using that key. Vault only protects storage and retrieval; it cannot undo a copied secret.

**Question 16.** Does key rotation require resetting the `Idempotency-Key` of a POST retry for the same business intent?

*Answer:* No. The retry is signed with the new key, new timestamp/nonce/tag, while preserving the idempotency key and business fingerprint to prevent duplicate payments.

**Question 17.** Does `Clock.systemUTC()` automatically synchronize verifier clocks with Vault?

*Answer:* No. It only selects a common time representation; host clocks still must be synchronized and monitored for accurate timestamp freshness.

**Question 18.** If Vault JSON schema fails while an old cached tag appears to match, should the alert be ignored?

*Answer:* No. A valid snapshot may be used only if policy allows, before `hardExpiry`, and with trusted revocation status; any schema/version anomaly must be investigated and never failed open.

---

## References

- [HashiCorp Vault — KV Secrets Engine v2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2): versioned static secrets, `data`/`metadata` paths, and lifecycle.
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): request/read/write/version semantics and related operations.
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies): ACL/capabilities/least privilege.
- [HashiCorp Vault — Kubernetes Auth Method](https://developer.hashicorp.com/vault/docs/auth/kubernetes): workload authentication via service-account JWT.
- [HashiCorp Vault — AppRole Auth Method](https://developer.hashicorp.com/vault/docs/auth/approle): role/secret ID bootstrapping and token lifecycle.
- [HashiCorp Vault — Vault Agent](https://developer.hashicorp.com/vault/docs/agent): auto-auth, templates/caching, and deployment patterns.
- [HashiCorp Vault — Audit](https://developer.hashicorp.com/vault/docs/audit): audit devices/logging and protecting audit data.
- [HashiCorp Vault — Transit Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/transit): alternative crypto-service model requiring protocol evaluation.
- [RFC 2104 — HMAC](https://www.rfc-editor.org/rfc/rfc2104): keyed MAC principles.
- [RFC 4231 — HMAC-SHA2 Test Vectors](https://www.rfc-editor.org/rfc/rfc4231): independent vectors for verifying HMAC-SHA256.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods/headers/authentication/authorization.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): standard HTTP signing with covered components, **distinct** from custom `HMAC-VAULT-V1`.
- [RFC 4648 — Base64 Encodings](https://www.rfc-editor.org/rfc/rfc4648): standard Base64 for key storage and Base64URL for tags.
- [Oracle Java SE 17 — `SecureRandom`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): generating secrets and nonces with proper entropy.
- [Oracle Java SE 17 — `javax.crypto.Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): HmacSHA256 over key bytes.
- [Oracle Java SE 17 — `HttpClient`](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): Vault HTTPS requests with timeout/redirect policies.
- [Oracle Java SE 17 — `Base64`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Base64.html): secret representation and signature encoding.

**Takeaway:** **A Vault secret is a key-management layer in an HMAC system, not request authentication itself.** Store each **HMAC shared secret** in Vault KV v2 under an explicit credential/path, grant verifiers minimal `read` access via **workload identity**, decode exact secret bytes, cache/refresh with revocation policies, and fail closed when no trusted secret is available. **KV version ≠ HMAC key version**, token TTL ≠ static secret expiry. Rotation requires issuing a **new key ID + secret**, bounded overlap, and rapid revocation; across gateways you must sign and verify the exact canonical request. **HMAC proves possession of the secret, replay protection blocks reused nonces, idempotency prevents duplicate POST side effects, and authorization decides permissions** — no layer replaces another.
