# Time-Bound Tokens, Projected Tokens, and Audience Scope

> **Chapter:** Identity and Authentication  
> **Context:** Kubernetes provides identities to workloads via **ServiceAccounts**. An application can receive a **ServiceAccount token** to prove its identity when calling the Kubernetes API or another trusted system. Modern tokens are **time-bound**, can be bound to a specific Pod or object, and are **projected** into containers by kubelet via a volume. The `audience` field describes the **intended recipient of the token**, preventing a token issued for one service from being accepted blindly by another. Understanding these three concepts enables secure workload deployments, seamless token rotation, and authentication troubleshooting without leaking bearer credentials.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **ServiceAccount** identity, **authentication**, **authorization/RBAC**, and routing to the API server.
2. Explain why time-bound tokens are safer than long-lived Secret-stored tokens, while still being very sensitive **bearer credentials**.
3. Understand how **TokenRequest** issues ServiceAccount tokens, including `expirationSeconds`, `audience`, and optional **bound objects**.
4. Identify key JWT claims: `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti` when present, and Kubernetes metadata about ServiceAccounts/Pods.
5. Distinguish **JWT decoding** from **verifying the signature and all token acceptance conditions**.
6. Explain accurately: `audience` specifies *who is expected to accept the token*, and **does not** replace RBAC, NetworkPolicy, or endpoint authorization policies.
7. Use `projected.sources[].serviceAccountToken` to mount a token for the Kubernetes API or another audience, with explicit lifetime and `path`.
8. Understand **kubelet refresh/rotation**, atomic file updates, behavior when apps cache tokens in memory, and how to re-read tokens properly.
9. Distinguish **automatic default** token mounting from **explicit** token mounting, especially when `automountServiceAccountToken: false` is set.
10. Understand token binding to **Pod UID/ServiceAccount UID**, validity after Pod/ServiceAccount deletion, and why deleting an old Secret does not revoke projected tokens.
11. Know when to use `kubectl create token` for short-lived tasks, controlling output and keeping tokens out of Git/logs/chat.
12. Grasp **TokenReview** with audiences when an external service must verify Kubernetes tokens.
13. Understand the requirements and limits of **offline OIDC/JWKS verification**, key rotation, and bound-object validity.
14. Practice in a dedicated namespace/ServiceAccount/Pod with two projected tokens carrying different audiences, checking existence/paths without exposing raw tokens.
15. Diagnose `401`, `403`, audience mismatches, expired tokens, CA trust errors, clock skew, permission denied, mount failures, and rotation failures.
16. Design lifecycle, least privilege, auditing, monitoring, and safe credential-replacement runbooks in Kubernetes environments.

---

## 1. Authentication, Authorization, and Identity Differ

A request to the Kubernetes API goes through these conceptual steps:

```mermaid
flowchart LR
    POD["Pod with ServiceAccount"] --> TOKEN["Bearer token carrying identity"]
    TOKEN --> TLS["TLS → kube-apiserver"]
    TLS --> AUTHN{"Authentication"}
    AUTHN -->|Invalid| R401["401 Unauthorized"]
    AUTHN -->|Valid| USER["UserInfo: ServiceAccount identity"]
    USER --> AUTHZ{"Authorization: RBAC/other authorizers"}
    AUTHZ -->|Not allowed| R403["403 Forbidden"]
    AUTHZ -->|Allowed| ADMISSION["Admission + API validation"]
    ADMISSION --> RESP["Execute API request"]
```

**Authentication:** Was the token genuinely issued by a trusted issuer? Are signature, expiration, audience, bound object, and other server conditions valid?

**Identity:** After successful authentication, kube-apiserver receives a principal, such as:

```text
system:serviceaccount:demo:reader
```

**Authorization:** Does that principal have permission to `get pods`, `list configmaps`, `create deployments`, or perform the specific operation? Kubernetes usually uses RBAC, though other authorizers may be configured.

**Admission:** Validates or mutates objects after relevant authn/authz steps; it never turns a bearer token into an RBAC permission.

### 1.1. `401` Differs from `403`

| Response Code | Likely Meaning | What to Check |
| --- | --- | --- |
| `401 Unauthorized` | Request was not authenticated with a credential valid for that system | Wrong/expired token, audience, issuer, trust, Authorization header |
| `403 Forbidden` | Principal may be authenticated yet lacks permission | RBAC/authorizer, resource/verb/namespace, policy |
| TLS certificate error before HTTP | Client cannot verify server TLS or handshake failed | CA bundle, SNI/hostname, certificate chain, time |
| Network timeout | May not have reached API server | DNS, proxy, NetworkPolicy, routing, Service |

A `401` after a token expires is not fixed by adding a `RoleBinding`; you must fix **token validation/rotation**. A `403` due to missing `get pods` is not fixed by extending token TTL.

### 1.2. A ServiceAccount Is Not a Pod, Namespace, or Web Login User

A ServiceAccount is a namespaced Kubernetes API resource:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: workload-reader
  namespace: demo
```

Its corresponding principal has the form:

```text
system:serviceaccount:demo:workload-reader
```

Typical groups include:

```text
system:serviceaccounts
system:serviceaccounts:demo
system:authenticated
```

Exact UserInfo details come from the authenticator and are evaluated by authorization policy; **never build security mechanisms by concatenating unverified username strings**.

### 1.3. Each Pod Selects One ServiceAccount

Example:

```yaml
spec:
  serviceAccountName: workload-reader
```

If omitted, Kubernetes usually assigns the namespace's `default` ServiceAccount, unless platform admission modifies it or the resource does not exist.

**Do not grant broad permissions to the `default` ServiceAccount** and let all Pods use it. Create dedicated identities per workload/namespace and attach least-privilege permissions as needed.

---

## 2. What Is a Bearer Token and Why Protect It?

A bearer token follows a simple principle:

```text
Whoever holds a valid copy of the token
  → can present it as proof of identity
  → to any relying parties that accept that token.
```

This remains true whether the token sits in a Pod volume, a temporary file on an operator's machine, CI logs, shell history, or a crash dump.

A ServiceAccount token **is not a static password**, yet it can still be stolen while valid.

### 2.1. Four Factors That Limit Impact

1. **Short lifetime:** Limits the window during which a token can be used.
2. **Bound object:** Lets the authenticating server verify whether the bound object still exists/is valid.
3. **Restricted audience:** A token meant for service A should not be accepted by service B.
4. **Least-privilege RBAC:** Even a valid token can perform only authorized actions.

These factors **complement** one another; none fully replaces the others.

### 2.2. Short-Lived Tokens Still Carry Risk

Suppose a Pod has a token valid for 45 minutes with RBAC to read all Secrets in a namespace. If an attacker extracts the token from an error log, they can use it until expiration/invalidation and perform any actions within those permissions.

**A short TTL does not cure overly broad RBAC.** Likewise, tight RBAC does not replace protecting token bytes from logs, process dumps, or network interception.

### 2.3. Never Send Tokens Over Plaintext HTTP

When sending:

```text
Authorization: Bearer <TOKEN>
```

to an endpoint, use **HTTPS with server certificate verification** unless operating in a genuinely isolated test environment with equivalent protections.

Never add `curl -k` to production scripts just because of a CA error; disabling TLS verification can leak the token to a spoofed endpoint.

---

## 3. How Kubernetes Tokens Evolved: Legacy Secrets vs. Short-Lived Tokens

### 3.1. Legacy Mechanism: Long-Lived Secret Tokens

In older Kubernetes versions, ServiceAccounts were typically paired with token Secrets of type:

```yaml
type: kubernetes.io/service-account-token
```

These tokens could **lack short expirations** unlike modern projected bound tokens and remained valid until the Secret/key/ServiceAccount was replaced or invalidated by server policy.

Some upgraded clusters still contain legacy tokens. The existence of such a Secret does not mean it remains the right choice for applications.

### 3.2. TokenRequest API: Issuing Time-Bound Tokens

The modern mechanism allows requesting tokens with attributes such as:

```text
Subject: system:serviceaccount:demo:workload-reader
Audience: API server or a specific relying party
Expiration: expiration timestamp
Binding: Pod/Secret/Node or object type supported by the API/version
```

TokenRequest returns the token and actual server-granted expiration; clients should not assume the server always honors the exact requested TTL.

### 3.3. Projected ServiceAccount Tokens: Kubelet-Managed Lifecycle

When a Pod uses a projected token volume, kubelet requests an appropriate token for the Pod and automatically **refreshes** it before expiration, updating the volume contents.

In modern Kubernetes, projected ServiceAccount tokens are commonly used for automatic ServiceAccount token mounting; however, **do not assume a specific cluster/version behaves identically without checking documentation and configuration**.

### 3.4. From Kubernetes v1.24 Onward

Kubernetes stopped **automatically creating legacy Secret tokens** for every new ServiceAccount in the manner common in older releases. That does not mean all existing manual token Secrets are immediately deleted or that ServiceAccounts lack tokens.

Operational takeaways:

- Prefer **TokenRequest/projected tokens** for workloads.
- Do not rely on `.secrets[0].name` on a ServiceAccount to find tokens across all clusters.
- Audit and replace legacy long-lived tokens through security workflows, avoiding accidentally deleting credentials relied upon by older apps.
- When legacy tokens exist, review invalidation/cleanup behavior per Kubernetes version and cluster policy.

### 3.5. Comparison Table

| Attribute | Legacy Secret-based SA Token | TokenRequest/Projected SA Token |
| --- | --- | --- |
| Source | Secret `kubernetes.io/service-account-token` | TokenRequest API + kubelet projection |
| TTL | Usually long-lived, varies by policy/version | Time-bound (`exp`) |
| Audience | Lacks the modern token audience mechanism | Specific audience can be set |
| Pod binding | Lacks modern bound Pod token semantics | Can be bound to Pod when projected |
| Rotation | Usually requires custom processes | Kubelet refreshes projected file per supported mechanism |
| Storage | Kubernetes Secret object | Mounted as file via projected volume |
| When Pod deleted | Secret can still remain | Pod-bound token becomes invalid per validation semantics |
| Use for new workloads? | Avoid unless an approved special requirement exists | Generally preferred |

**Never guess token type from string length or filename.** Inspect claims, API source, ServiceAccount/Pod binding, and server validation when needed.

---

## 4. JWT: Structured Tokens, Yet Reading Claims Is Not Authentication

Modern ServiceAccount tokens are typically **JWTs (JSON Web Tokens)** formatted as:

```text
<base64url(header)>.<base64url(payload)>.<base64url(signature)>
```

Three parts:

1. **Header:** Algorithm and key identifier metadata, e.g., `alg`, `kid`.
2. **Payload:** Claims about issuer, subject, audience, expiration, and Kubernetes info.
3. **Signature:** Issuer's signature allowing verifiers to ensure header/payload were not tampered with using the right public key.

**Illustrative** payload object (not a valid token):

```json
{
  "iss": "https://issuer.example.invalid",
  "sub": "system:serviceaccount:demo:workload-reader",
  "aud": [
    "https://kubernetes.default.svc"
  ],
  "iat": 1795000000,
  "nbf": 1795000000,
  "exp": 1795003600,
  "kubernetes.io": {
    "namespace": "demo",
    "serviceaccount": {
      "name": "workload-reader",
      "uid": "REDACTED-UID"
    },
    "pod": {
      "name": "example-pod",
      "uid": "REDACTED-POD-UID"
    }
  }
}
```

Issuer, audience, timestamps, fields, UIDs, and claims are **illustrative only**, not a fixed schema across all Kubernetes releases.

### 4.1. Key Registered Claims

| Claim | Meaning | Check During Verification |
| --- | --- | --- |
| `iss` | Token issuer | Matches a trusted issuer exactly per policy? |
| `sub` | Subject/identity | Is this the ServiceAccount/context the service intends to trust? |
| `aud` | Intended audience(s) | Intersects with the relying party's allowed audiences per verifier semantics? |
| `exp` | Expiration time | Token not yet expired? |
| `nbf` | Not-before | Token has reached its valid-from time? |
| `iat` | Issued-at | Supports freshness/rotation diagnostics |
| `jti` if present | Token identifier | Used only when issuer/verifier issue and enforce it per policy |
| `kubernetes.io` | Kubernetes-specific object binding claims | Verified via API/version/server; never trust raw JSON text blindly |

`exp`, `nbf`, and `iat` are normally **NumericDate**—Unix timestamps in seconds. Node and verifier clocks must be synchronized; large clock skew can trigger `token is expired` or `not yet valid`.

### 4.2. Base64URL Is Not Encryption

Anyone holding a token can typically **decode the payload** without any private key. Signed JWTs provide integrity verification, yet **do not hide information** inside claims.

Never put passwords, API keys, or unnecessary PII in token payloads. Also, **never log raw tokens** under the excuse "the payload is just Base64."

### 4.3. Decoding Only Reveals Structure; It Does Not Prove Validity

An attacker can easily craft a JWT string with:

```json
{
  "sub": "system:serviceaccount:admin:superuser",
  "aud": ["payments-api"],
  "exp": 9999999999
}
```

If the signature is invalid or the issuer is untrusted, **no one may accept** those claims. Thus:

```text
Base64URL decoding to valid JSON ≠ authenticated identity
```

Verifiers must validate signature, issuer, audience, temporal claims, subject/bindings as needed, policy, and other trust conditions.

### 4.4. Never Blindly Trust Client-Supplied `alg`

JWT verification must restrict accepted algorithms per server policy and actual issuer keys; never rely on attacker-supplied headers to pick arbitrary validation modes.

When using JWKS, pin the issuer/trust source, validate `kid`/alg/key type, and handle key rotation. A flawed JWT verifier implementation can lead to accepting forged tokens or tokens meant for other services.

---

## 5. What Is Audience? What Audience Does **Not** Do

`aud` answers the question:

> **Which verifier is this token issued to be presented to?**

Suppose:

```text
Token A:
  sub = system:serviceaccount:shop:checkout
  aud = kubernetes-api-expected-audience

Token B:
  sub = system:serviceaccount:shop:checkout
  aud = inventory-api.internal.example
```

Both share the **same ServiceAccount subject**, yet have different intended recipients.

### 5.1. A Token for the API Server Should Not Default to Working for Other Services

If an app calls the Kubernetes API with a token accepted by apiserver, and someone takes that token to another internal service that accepts it without checking `aud` → that creates a **token replay / cross-service confused-deputy risk**.

Service B must verify the token was truly issued **for B's audience**, rather than checking only signature/subject.

### 5.2. An External Audience Does Not Grant Extra RBAC

For example:

```text
aud = inventory-api.internal.example
```

does not mean the ServiceAccount gets `get pods`, `list secrets`, or access to every endpoint of the inventory API.

Audience is a **recipient verification condition**. Once authenticated, the relying party still needs **separate authorization**: which subjects can access which resources/operations?

### 5.3. Audience Is Not a Hostname Filter or NetworkPolicy

- `aud` **does not** block TCP connections to other hosts.
- `aud` does not replace TLS server identity, SNI, or HTTPS trust.
- `aud` does not prevent a token from being sent to the wrong place or stolen.
- `aud` does not grant access to Kubernetes namespaces.
- `aud` does not map directly to RBAC verbs.
- `aud` does not replace NetworkPolicy or egress gateway allowlists.

The recipient **must actively enforce audience validation**. If B skips checking `aud`, a token meant for A could be wrongly accepted by B.

### 5.4. A Token Can Carry Multiple Audiences

JWT `aud` can contain multiple values when appropriate. When validating, the relying party checks intersection/exact audience per verifier contract alongside issuer/subject and other conditions.

However, issuing **one token with too many audiences** increases the number of services that might accept it if misconfigured. For workloads calling two distinct systems, it is usually safer to mount **two separate projected tokens** with the same subject, different audiences, and minimal exposure.

### 5.5. Default Audience of the Kubernetes API Server

The Kubernetes API server has configured ServiceAccount API audiences. When `serviceAccountToken.audience` is omitted in a projection, the token is typically requested for the **default API server audience** configured by the cluster.

Never hardcode:

```text
aud = https://kubernetes.default.svc
```

as guaranteed across all clusters. `--service-account-issuer` and `--api-audiences` on kube-apiserver, along with managed Kubernetes integrations, determine the actual values.

**Inspect actual claims from test/TokenRequest tokens and configurations provided by your platform team.**

### 5.6. Brief Comparison

| Scenario | Which Audience Should Be Used? | Who Must Check? |
| --- | --- | --- |
| Pod calls Kubernetes API | API server audience accepted by cluster | kube-apiserver authenticator |
| Pod calls internal relying party | Dedicated audience accepted by that service | Internal service or TokenReview proxy |
| Pod calls cloud workload identity broker | Audience published by workload-identity integration | Cloud/broker verifier |
| Pod calls two distinct services | Typically separate projected tokens by audience | Each relying party |
| Pod needs no bearer token at all | Mount no token | Pod/workload platform policy |

---

## 6. Time-Bound Tokens and Object Binding

### 6.1. Token Expiration Is Not Pod Lifetime

A Pod can run for days while its token has a TTL of tens of minutes or one hour per policy. As kubelet refreshes the token, the app can continue authenticating seamlessly **if it re-reads the file properly**.

Do not assume a Pod must restart when its token expires. Nor assume an old token remains valid just because the Pod still exists.

### 6.2. Requested TTL and Actual TTL Can Differ

In TokenRequest/projection:

```yaml
expirationSeconds: 3600
```

requests a lifetime of approximately **3,600 seconds** (1 hour). The API server may enforce bounds and select an actual TTL per configuration/version, so **read the returned `exp`/expirationTimestamp** when precision is needed.

Do not design logic like:

```text
refresh only at 12:00 UTC every day
```

if actual TTLs or kubelet rotation do not align with that schedule. Use credential re-reading and controlled retries.

### 6.3. Bound Tokens Link to Kubernetes Objects

A Pod-bound ServiceAccount token can carry claims referencing:

```text
ServiceAccount namespace/name/UID
Pod name/UID
Token expiration
Issuer/audiences
```

Kube-apiserver can verify that those bound objects still exist and remain valid. If the Pod is deleted, a token bound to it should no longer be treated as a valid standalone credential per server validation logic.

### 6.4. Pod Name Differs from Pod UID

A Pod deleted and recreated with the same name:

```text
Pod token-demo UID=AAAA (deleted)
Pod token-demo UID=BBBB (new)
```

A token bound to the old UID **does not become a token for the new Pod** merely because the name matches. This is a major advantage of bound object UIDs over name-only identification.

### 6.5. Deleting a ServiceAccount or Pod Differs from Revoking a Secret

Deleting a ServiceAccount or bound object can invalidate the token when kube-apiserver performs object-bound validation, yet:

- It does not necessarily take effect immediately across every **offline** verifier checking only JWT signatures.
- Cache/validation delays may exist depending on the verifier and Kubernetes implementation.
- During incidents, check whether relying parties validate bound-object liveness or only cryptographic validity.
- Deleting an unrelated Secret does not revoke current projected tokens.

Hence **token revocation semantics depend on the verifier and validation mechanisms**.

### 6.6. Multi-Audience Tokens Still Share One Expiration

Audience does not create separate TTLs per recipient within the same JWT. If a token has `aud: ["a", "b"]` and a 1-hour `exp`, both A and B evaluate that same `exp` alongside their respective policies.

Splitting tokens per audience allows independent TTL/refresh management, reduces exposure scope, and prevents unintended trust expansion.

---

## 7. Kubelet Rotation: Files Change, Processes Do Not Auto-Reload Credentials

When using a projected token volume:

```text
Pod is created
  ↓
kubelet requests token per audience/TTL/binding
  ↓
token is mounted as a read-only file inside the container
  ↓
before expiry kubelet proactively fetches a new token
  ↓
kubelet updates contents via the projected volume
  ↓
process must re-read the file to use the new token
```

```mermaid
sequenceDiagram
    participant K as Kubelet
    participant A as kube-apiserver TokenRequest
    participant V as Projected volume
    participant P as App process
    participant S as Relying service
    K->>A: Request token (SA, Pod binding, aud, TTL)
    A-->>K: Signed token + actual expiration
    K->>V: Project token file
    P->>V: Read token for request
    P->>S: HTTPS request + bearer token
    S-->>P: Accepted if validation+authorization pass
    Note over K,V: Kubelet refreshes before expiry (implementation policy)
    K->>A: New TokenRequest
    A-->>K: New token
    K->>V: Update projected content
    P->>V: Reopen/read file for next request
    P->>S: Use rotated token
```

### 7.1. Never Read the Token Once and Cache It Forever

Error-prone pattern:

```text
startup:
  token = read_file("/var/run/.../token")

for every API call:
  Authorization: Bearer token
```

After a few hours, kubelet has refreshed the file while the process keeps sending the **old string from memory** → `401 Unauthorized` once the old token expires.

More resilient pattern:

```text
for every new client session / refresh interval / retryable 401:
  safely read current token file
  use it over HTTPS
  avoid logging token bytes
```

Reading from disk before **every single HTTP request** is not strictly required if the client library supports sensible credential rotation/caching; understand expiry and refresh policies.

### 7.2. Watch Out for File Descriptors and Atomic Updates

Kubelet normally updates projected volumes via an atomic writer/symlink swap technique. If an app **keeps an open file descriptor to the old token** or watches an old inode, it may fail to observe new contents as expected.

Recommendations:

- **Reopen the token file path** on refresh instead of just calling `seek(0)` on an old descriptor.
- Use rotation-capable Kubernetes client libraries whenever possible.
- If using file watchers, test inode/symlink replacement behavior in your library/OS.
- Test token rotation in staging rather than waiting for a production incident.
- Avoid reading while the volume file is not yet ready; include bounded retry/backoff and readiness checks.

### 7.3. Do Not Assume an Exact Rotation Timestamp

Kubelet proactively refreshes tokens prior to expiry per policy/version and API server health, yet there is no contract guaranteeing:

```text
every 3600s token will rotate at exactly second 2880
```

Never schedule a cron job inside the container to delete/overwrite the projected token file. It is a **managed read-only volume**. If rotation fails, inspect kubelet/TokenRequest API/Pod Events and cluster health rather than editing token files manually.

### 7.4. Control-Plane Availability Dependency

When kube-apiserver/TokenRequest API is unavailable, kubelet cannot fetch a new token before expiry. Running workloads can continue serving business logic that does not require the token, while calls needing fresh credentials will fail past expiry.

Design considerations:

- Error handling when TokenRequest refresh temporarily fails.
- Rate-limited retries to avoid request storms.
- Monitoring `401` rates over time alongside kubelet/service health.
- Never fall back automatically to legacy long-lived tokens without security review.
- Never disable `exp` validation at relying services just to "increase availability."

---

## 8. `serviceAccountToken` in Projected Volumes: Basic Schema

Illustrative Pod spec:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: projected-api-client
  namespace: demo
spec:
  serviceAccountName: workload-reader
  automountServiceAccountToken: false
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 360000"]
      volumeMounts:
        - name: api-token
          mountPath: /var/run/workload/api-credentials
          readOnly: true
  volumes:
    - name: api-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              expirationSeconds: 3600
```

**This is a structural example, not a production-ready Pod.** The Namespace/ServiceAccount must exist and the image must be allowed.

### 8.1. Reading the Structure Layer by Layer

```text
Pod serviceAccountName: workload-reader
Pod automountServiceAccountToken: false

Pod volumes:
  api-token:
    projected.sources:
      serviceAccountToken:
        path: token
        expirationSeconds: 3600
        audience: (omitted → default API audience)

Container:
  volumeMounts:
    api-token at /var/run/workload/api-credentials
```

The token file appears at:

```text
/var/run/workload/api-credentials/token
```

`path: token` is the **relative path inside the projected volume**, whereas `mountPath` is the directory path in the container's filesystem view.

### 8.2. `automountServiceAccountToken: false` Does Not Negate Explicit Projection

`automountServiceAccountToken: false` disables **automatic default ServiceAccount token injection/mounting**.

However, if you **explicitly declare** a projected volume with `serviceAccountToken` and mount it into a container, kubelet can still request and project that token per volume-source semantics.

This is a very common pitfall:

```text
automount false → no automatic default token mounted
explicit projected SA token → still mounted because you declared it
```

If you want a Pod to have **no ServiceAccount token**, disable automount **and declare no explicit token projections**.

### 8.3. Specifying a Custom Audience

For a token aimed at a specific relying party:

```yaml
volumes:
  - name: inventory-token
    projected:
      sources:
        - serviceAccountToken:
            audience: inventory-api.internal.example
            expirationSeconds: 600
            path: token
```

`audience: inventory-api.internal.example` is an **illustrative audience identifier**, not a guaranteed live hostname or the Kubernetes API server audience. Producer and verifier must agree on the exact audience string.

### 8.4. `expirationSeconds` Is Not a Usage Count Limit

A 600-second token can be presented many times within that window if the relying party allows it. It is not a one-time password or single-use API token.

If replay protection is required, add bindings/channel proofs/nonces/session controls at the relying service or architecture level; projected bearer tokens **do not prevent replay within their TTL**.

### 8.5. Read-Only Token Files Still Can Be Read and Exfiltrated

`readOnly: true` prevents the app from modifying the volume, yet any process able to read the file can **read and transmit the token**.

Do not mount tokens into sidecars that do not need them. If two containers have different trust boundaries, consider separating Pods/ServiceAccounts or using a workload identity broker per platform policy.

---

## 9. Default Automounting vs. Explicit Token Mounting

### 9.1. Common Default Mounted Paths

Many Kubernetes clusters automatically mount ServiceAccount credentials into containers at paths such as:

```text
/var/run/secrets/kubernetes.io/serviceaccount/token
/var/run/secrets/kubernetes.io/serviceaccount/ca.crt
/var/run/secrets/kubernetes.io/serviceaccount/namespace
```

However, actual paths/contents can be altered by Pod `automountServiceAccountToken` or admission policies. Do not write software assuming every Pod guarantees those exact files.

### 9.2. Why Are `ca.crt` and `namespace` Provided?

- `token`: credential for the default API server audience.
- `ca.crt`: trust bundle typically provided so clients can verify Kubernetes API server TLS, depending on cluster config.
- `namespace`: convenient file containing the Pod's namespace name.

An **explicit projected volume containing only `serviceAccountToken`** does not automatically include `ca.crt`/namespace. If the app calls the API server, configure the Kubernetes API endpoint and CA trust properly. Never disable TLS verification just because the CA file is missing.

### 9.3. Precedence of Automount Settings

Kubernetes supports `automountServiceAccountToken` on both ServiceAccounts and Pods; when a Pod sets an explicit value, it overrides the ServiceAccount default for that Pod.

Example:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: no-default-token
  namespace: demo
automountServiceAccountToken: false
```

or:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: no-token
  namespace: demo
spec:
  serviceAccountName: no-default-token
  automountServiceAccountToken: false
```

Still inspect the **Pod after mutating admission** and check for explicit projections added by charts/operators.

### 9.4. If an App Does Not Call the API, Disable Automatic Mounting

For example, a frontend serving HTTP traffic with no need for a Kubernetes API token:

```yaml
spec:
  automountServiceAccountToken: false
```

This shrinks the credential surface. However, verify whether service meshes, monitoring injectors, workload-identity plugins, or sidecars genuinely need the token. Disabling a token needed by a legitimate component can break the Pod/component.

### 9.5. Never Grant Broad Permissions to the `default` ServiceAccount

When using:

```yaml
serviceAccountName: default
```

and all Pods in the namespace auto-mount tokens, a broad RBAC binding on `default` creates a **shared blast radius**.

Provision dedicated ServiceAccounts per workload, attach narrow Roles/RoleBindings, and mount projected tokens only in containers requiring credentials.

---

## 10. `kubectl create token`: Issuing Temporary Tokens via TokenRequest

`kubectl create token` is a useful CLI interface to request a time-bound token for a ServiceAccount, provided the operator's RBAC permits calling `serviceaccounts/token`.

Example in a **lab namespace**:

```bash
kubectl -n token-projection-lab create token workload-reader \
  --duration=10m \
  --audience=inventory-api.internal.example
```

**Warning:** this command prints a **raw bearer token** to stdout. Never run it in CI logs, terminal recordings, or unprotected chat/tickets. In the lab section, we prefer checking token files with `test -s` **without** printing tokens.

### 10.1. Permissions Required for TokenRequest

Permission to mint a ServiceAccount token typically corresponds to:

```text
resource: serviceaccounts
subresource: token
verb: create
```

If the caller lacks permission, they receive `Forbidden`. Never fix this by granting `cluster-admin` to the user or Pod.

Requesting a token for a ServiceAccount **grants no extra RBAC permissions** to that ServiceAccount. It merely issues a credential representing the existing identity.

### 10.2. Example Strictly Inside an Output-Protected Shell

On Bash/Linux, one way to avoid printing the token to screen:

```bash
set +x  # Disable xtrace if enabled in shell

TOKEN="$(kubectl -n token-projection-lab create token workload-reader \
  --duration=10m \
  --audience=inventory-api.internal.example)"

# Use $TOKEN inside an approved tool; NEVER echo it.
# When finished:
unset TOKEN
```

The token sits in shell memory; `unset` removes the shell variable, **not necessarily every trace from RAM/process memory/swap**. Never pass tokens in command arguments where process listings/CI traces can expose them; use secret-safe input mechanisms of approved tools.

### 10.3. Duration Is Requested; the Server Decides Actual Expiration

```bash
kubectl -n token-projection-lab create token workload-reader \
  --duration=10m
```

`--duration=10m` is a request. The API server can enforce maximum/actual granted lifetimes. When precision matters, inspect `exp` or the TokenRequest response via secure tooling.

### 10.4. Binding a Token to an Object When Needed

Some versions of `kubectl create token` support flags such as:

```text
--bound-object-kind=Pod
--bound-object-name=example-pod
--bound-object-uid=<UID-of-example-pod>
```

When used, they must point to a **real object** within the matching namespace scope, of an object kind supported by the API/version. Never use a fake `--bound-object-uid` or an old Pod's UID.

A token created manually via CLI **is not automatically rotated by kubelet** like a token file in a projected Pod volume. Clients holding manual temporary tokens must implement their own **credential refresh**.

### 10.5. `kubectl auth can-i` Does Not Replace Token Authentication Tests

Example:

```bash
kubectl auth can-i get pods \
  --as=system:serviceaccount:token-projection-lab:workload-reader \
  -n token-projection-lab
```

This is an **impersonation-based authorization check**, assuming the caller holds impersonate permission, and **does not prove a specific token is unexpired or has the right audience**.

It can return `Forbidden` because the **caller lacks impersonate permission**, not because the ServiceAccount cannot `get pods`. To validate real tokens, use a secure client environment and real API requests rather than substituting `--as` for JWT verification.

---

## 11. Lab Setup: Namespace, ServiceAccount, and Token Secrecy Rules

> **Lab:** Use dedicated namespace `token-projection-lab`, ServiceAccount `workload-reader`, and Pod `token-audience-demo` with **two containers and two projected tokens**. One token targets the Kubernetes API server; the other targets a mock audience `inventory-api.internal.example`. We only check file existence/metadata/claims and optionally test GET on a Pod in the namespace under minimal RBAC. **Never create long-lived Secret tokens, never print tokens to terminal output, never create ClusterRoles, and never grant cluster-admin.**

### 11.1. Assumptions

- You have a Kubernetes cluster supporting projected ServiceAccount token volumes and the TokenRequest API.
- You have permissions to create Namespaces, ServiceAccounts, Pods, Roles, and RoleBindings in the lab namespace.
- You have permissions to read Events, exec into Pods, and view metadata within authorized scope.
- Linux nodes and images `busybox:1.36`, `curlimages/curl:8.11.1` are accepted by registry/admission policies, or you have approved equivalents.
- The cluster has configured ServiceAccount token issuer/signing and kubelet can request tokens.
- No mutating policy forces conflicting credential mounts against the lab design.
- ConfigMap `kube-root-ca.crt` can be read in the namespace if doing the API request step; if absent, still complete projection steps and obtain CA trust from your platform team.
- Never use any ServiceAccount/token from production or shared namespaces.

### 11.2. Check Context

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl version --client
```

If context points to a production cluster or an unverified/cost-sensitive cluster, **do not run the lab**. These steps are strictly for environments where creating Pods and calling the Kubernetes API are permitted.

### 11.3. Check Permissions

```bash
kubectl auth can-i create namespaces

kubectl auth can-i create serviceaccounts -n token-projection-lab

kubectl auth can-i create pods -n token-projection-lab

kubectl auth can-i create roles.rbac.authorization.k8s.io \
  -n token-projection-lab

kubectl auth can-i create rolebindings.rbac.authorization.k8s.io \
  -n token-projection-lab

kubectl auth can-i create pods/exec -n token-projection-lab

kubectl auth can-i create serviceaccounts/token -n token-projection-lab
```

The last command checks permission to **invoke TokenRequest** via `kubectl create token`, which is not required for kubelet projection if the platform already configured kubelet/controller permissions properly. Operator TokenRequest rights should **not** be granted to all application Pods.

### 11.4. Create Namespace

```bash
kubectl create namespace token-projection-lab

kubectl get namespace token-projection-lab
```

If the namespace already exists and ownership is uncertain, do not reuse and later delete it; pick another approved lab namespace and update it consistently across all YAML/commands.

### 11.5. Check CA Bundle (If Testing Kubernetes API over TLS)

```bash
kubectl -n token-projection-lab get configmap kube-root-ca.crt
```

Many clusters automatically publish the root CA bundle via this ConfigMap, yet **never assume every cluster shares this setup**. If missing or lacking key `ca.crt`, do not add `--insecure` to curl. Use a platform-provided trust source or skip the API call step and run only token projection checks.

### 11.6. Do Not Write Token Files on Workstations Unnecessarily

The lab is designed so that:

- Tokens are mounted into Pods by kubelet, never copied as raw tokens to the operator's machine.
- Inspections use `test -s` or inspect payload claims only.
- When testing the API, the Pod presents the token over HTTPS and prints only the **HTTP status code**.
- Never print `Authorization` headers or enable curl verbose/trace flags.
- Never run `set -x` in shells holding tokens.
- Never commit YAML files containing tokens into Git.

---

## 12. Lab Manifest: Two Containers Receiving Two Different Audiences

Save `token-audience-demo.yaml` on your practice machine:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: workload-reader
  namespace: token-projection-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: token-audience-demo
  namespace: token-projection-lab
  labels:
    app: token-audience-demo
    lab: sa-token-audience
spec:
  serviceAccountName: workload-reader
  automountServiceAccountToken: false

  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault

  containers:
    - name: api-consumer
      image: curlimages/curl:8.11.1
      command: ["/bin/sh", "-c", "sleep 360000"]
      volumeMounts:
        - name: api-credential
          mountPath: /var/run/identities/kubernetes
          readOnly: true
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "24Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"

    - name: inventory-consumer
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 360000"]
      volumeMounts:
        - name: inventory-credential
          mountPath: /var/run/identities/inventory
          readOnly: true
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "48Mi"

  volumes:
    - name: api-credential
      projected:
        defaultMode: 0440
        sources:
          - serviceAccountToken:
              path: token
              expirationSeconds: 3600

    - name: inventory-credential
      projected:
        defaultMode: 0440
        sources:
          - serviceAccountToken:
              audience: inventory-api.internal.example
              expirationSeconds: 600
              path: token
```

### 12.1. Why Set `automountServiceAccountToken: false` in Both Places?

Both the ServiceAccount and Pod disable automatic token mounting to state intent: we do not want kubelet **automatically mounting a default token into every container**.

Yet the Pod **intentionally** requests two distinct tokens via explicit projected volumes. This behavior is mechanically valid and is the core practice point of this lesson.

After mutating admission, inspect the live Pod to verify no extra platform-injected mounts/credentials appeared; real cluster policies may differ from the sample lab.

### 12.2. `api-credential` for the Kubernetes API Server

```yaml
- name: api-credential
  projected:
    sources:
      - serviceAccountToken:
          path: token
          expirationSeconds: 3600
```

Omit `audience` to request the kube-apiserver's default cluster-configured audience. This token is mounted **only into container `api-consumer`**.

File:

```text
/var/run/identities/kubernetes/token
```

**The token remains bounded by subject RBAC.** It does not allow reading Pods merely because its audience is the API server.

### 12.3. `inventory-credential` for an External Relying Party

```yaml
- name: inventory-credential
  projected:
    sources:
      - serviceAccountToken:
          audience: inventory-api.internal.example
          expirationSeconds: 600
          path: token
```

This token is mounted **only into container `inventory-consumer`**.

File:

```text
/var/run/identities/inventory/token
```

There is no real inventory service in this lab; we inspect the audience claim and analyze how a relying service requiring this audience would verify it.

### 12.4. Same Subject, Different Token Audiences

Both tokens represent ServiceAccount:

```text
system:serviceaccount:token-projection-lab:workload-reader
```

but differ in `aud` and potentially `exp`. These are **not two ServiceAccounts**.

If you want containers A and B to hold **independent ServiceAccount identities** in Kubernetes, a Pod has only one Pod-level `spec.serviceAccountName`; split them into **two Pods** with two ServiceAccounts rather than expecting `volumeMount` to create a new subject.

### 12.5. Why `fsGroup: 2000` and `defaultMode: 0440`?

This example uses Linux non-root UID 10001 and primary GID 2000. Projected volume file mode `0440` grants owner/group read access when filesystem ownership is applied properly.

Kubelet/volume plugins can apply `fsGroup` and ownership per volume behavior. If the container hits `Permission denied`, **never `chmod 777` and never switch to root/privileged Pods**. Inspect file mode/uid/gid, container `id`, and Events, and adjust per supported security policy/CNI/CSI/runtime.

In some Kubernetes labs, projected token owner/group mapping may differ from expectations; if the platform does not support group-readable projections, pick appropriate file modes/UIDs and images per provider documentation. Never weaken security just to make the lab pass on every cluster.

### 12.6. `readOnlyRootFilesystem` Does Not Prevent Token Projection

`readOnlyRootFilesystem: true` applies to the container's root filesystem. Projected token volumes are **separate mounts** managed by kubelet; kubelet can still update them while processes inside the Pod see them read-only.

Never attempt `echo token > /var/run/identities/.../token` inside an app container; applications must not write tokens.

### 12.7. Separating Mounts Reduces Exposure, Not a Complete Sandbox

`api-consumer` does not mount `inventory-credential`, and `inventory-consumer` does not mount `api-credential`. This honors **least-privilege credential delivery per process**.

However, containers still share a Pod, potentially sharing kernel/network/process attack surfaces depending on configuration. **Do not rely on separate `volumeMounts` as a strong security boundary between untrusted tenants.**

---

## 13. Deploying the Lab and Checking Token Files Without Printing Raw Credentials

### 13.1. Server-Side Dry-Run

```bash
kubectl apply --dry-run=client -f token-audience-demo.yaml

kubectl apply --dry-run=server -f token-audience-demo.yaml
```

Dry-run only checks schema/admission compatibility; **it does not prove kubelet token projection/rotation works**.

### 13.2. Apply

```bash
kubectl apply -f token-audience-demo.yaml

kubectl -n token-projection-lab wait \
  --for=condition=Ready pod/token-audience-demo \
  --timeout=180s
```

If the Pod is not Ready:

```bash
kubectl -n token-projection-lab describe pod token-audience-demo

kubectl -n token-projection-lab get events \
  --sort-by=.lastTimestamp
```

Mount failures may stem from missing ServiceAccount, broken TokenRequest/issuer, file permission modes, admission, or image pulls.

### 13.3. Verify the Pod's Actual ServiceAccount

```bash
kubectl -n token-projection-lab get pod token-audience-demo \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
```

Expected:

```text
workload-reader
```

Check explicit volume mounts in Pod YAML:

```bash
kubectl -n token-projection-lab get pod token-audience-demo \
  -o yaml
```

Do not look for raw tokens in YAML—projected tokens **do not appear as Secret data in the Pod spec**.

### 13.4. Confirm the Kubernetes API Token Is Present

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c api-consumer -- sh -c \
  'test -s /var/run/identities/kubernetes/token && echo API_TOKEN_PRESENT'
```

This prints only `API_TOKEN_PRESENT` if the file is non-empty, **never printing the token**.

### 13.5. Confirm the Inventory-Audience Token Is Present

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c inventory-consumer -- sh -c \
  'test -s /var/run/identities/inventory/token && echo INVENTORY_TOKEN_PRESENT'
```

Expected: `INVENTORY_TOKEN_PRESENT`.

### 13.6. Verify Cross-Mount Absence

In the API container:

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c api-consumer -- sh -c \
  'test ! -e /var/run/identities/inventory/token && echo OTHER_TOKEN_NOT_MOUNTED'
```

In the inventory container:

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c inventory-consumer -- sh -c \
  'test ! -e /var/run/identities/kubernetes/token && echo OTHER_TOKEN_NOT_MOUNTED'
```

This proves only that **these two paths are mounted as declared in YAML**, not that an attacker inside the Pod could never locate credentials via some other vulnerability.

### 13.7. Confirm Default Automount Path Is Absent

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c api-consumer -- sh -c \
  'test ! -e /var/run/secrets/kubernetes.io/serviceaccount/token && echo NO_DEFAULT_AUTOMOUNT'
```

Expect the default token path not to exist because automount is false. If it still exists, check the live Pod spec/admission-injected mounts and platform runtime tools.

### 13.8. Never Write Credentials to Stdout Logs

Avoid:

```bash
# DO NOT run in shared environments
kubectl -n token-projection-lab exec token-audience-demo \
  -c api-consumer -- \
  cat /var/run/identities/kubernetes/token
```

The command above prints the raw bearer token. Never use `kubectl cp` to pull token files onto a workstation and upload them to tickets/chat or commit them to Git.

### 13.9. Check Permissions in a Limited Way

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c api-consumer -- sh -c \
  'id; ls -ld /var/run/identities/kubernetes; ls -l /var/run/identities/kubernetes/token'
```

Do not read token contents. Projected volumes often use symlinks for atomic updates; `ls -l` may show symlinks/targets and differing modes. Verify how the actual file is accessed rather than drawing conclusions from a single symlink entry.

---

## 14. Safely Inspecting JWT Payloads: Understanding Claims, Not Verifying

To study audience and expiration, we can decode **the JWT payload segment** without printing the entire bearer token on the workstation. This inspection is **strictly for the lab**; claims may reveal internal namespaces/UIDs/issuers and should not go into public logs.

### 14.1. Extract Only the Payload from the API Token

This command uses `cut` inside the container to send **the second segment** of the JWT over stdout, and local Python 3 decodes and **prints only selected fields**:

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c api-consumer -- \
  sh -c 'cut -d. -f2 /var/run/identities/kubernetes/token' \
| python3 -c '
import base64, json, sys
part = sys.stdin.read().strip()
part += "=" * ((4 - len(part) % 4) % 4)
claims = json.loads(base64.urlsafe_b64decode(part))
for key in ("iss", "sub", "aud", "iat", "nbf", "exp"):
    print(f"{key}: {claims.get(key)}")
'
```

**Important:**

- This is **decoding**, not signature verification.
- Output still exposes issuer, ServiceAccount subject, and timing, so run only in approved labs/terminals.
- Never use `kubectl exec -t` in pipelines because a PTY can inject control characters.
- Requires `python3` on the workstation; if absent, skip claim inspection—never install tools on production nodes to learn.
- `cut` assumes three-segment compact JWT serialization; if the API token uses another format, stop rather than parsing blindly.

### 14.2. Extract Only the Payload from the Inventory Token

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c inventory-consumer -- \
  sh -c 'cut -d. -f2 /var/run/identities/inventory/token' \
| python3 -c '
import base64, json, sys
part = sys.stdin.read().strip()
part += "=" * ((4 - len(part) % 4) % 4)
claims = json.loads(base64.urlsafe_b64decode(part))
for key in ("iss", "sub", "aud", "exp"):
    print(f"{key}: {claims.get(key)}")
'
```

Observations:

- `sub` is normally **identical** because both tokens represent `workload-reader`.
- `aud` differs per the two configurations.
- `exp` varies by actual TTL and issuance/refresh timing.
- Kubernetes-specific claims may contain Pod UID/ServiceAccount UID, though this lab does not need to print them.

### 14.3. Interpreting the Expiration Timestamp

`exp` is normally a Unix timestamp in seconds. To convert a decoded value to UTC time on a machine with Python 3:

```bash
python3 -c '
from datetime import datetime, timezone
example_exp = 1795003600
print(datetime.fromtimestamp(example_exp, tz=timezone.utc).isoformat())
'
```

`1795003600` is an **illustrative value**, not your lab token's expiration. If local or server clocks drift significantly, TokenReview/kube-apiserver may reject tokens as not yet valid or expired.

### 14.4. Never Print JWT Signatures as "Proof of Verification"

Even after decoding plausible `iss/sub/aud/exp`, a token could still have:

- An invalid signature.
- A forged issuer.
- A rotated key no longer accepted by the verifier.
- A deleted Pod UID/SA UID.
- An audience rejected by the recipient.
- Invalidity under cluster policies.

**Server-side verification** via API server authentication/TokenReview or a full JWKS verifier is required to prove authenticity.

---

## 15. Optional Lab: 403 Without RBAC, 200 After RoleBinding

The goal here is not learning a specific HTTP client, but distinguishing **successful authentication** from **granted authorization**. Use the API server-audience token to send a **GET lab Pod** request over HTTPS.

> Run only when the namespace has a trusted `kube-root-ca.crt` for the Kubernetes API server, `curlimages/curl` works, you have permission to create Roles/RoleBindings, and testing is allowed. Never use `--insecure` or print raw tokens.

### 15.1. Why Does the Current Pod Lack `ca.crt`?

Section 12's manifest projected only the token, not the CA trust bundle. `automountServiceAccountToken: false` also disabled the default projected mount that normally includes the CA.

We need a separate trust mechanism for API HTTPS, such as cluster-managed ConfigMap `kube-root-ca.crt`. **Never assume this ConfigMap always exists or contains the right CA.**

### 15.2. Add the CA Bundle to the Pod (Recreate Pod in Lab)

Add a **projected source** to volume `api-credential`:

```yaml
volumes:
  - name: api-credential
    projected:
      defaultMode: 0440
      sources:
        - serviceAccountToken:
            path: token
            expirationSeconds: 3600
        - configMap:
            name: kube-root-ca.crt
            items:
              - key: ca.crt
                path: ca.crt
```

**This is a volume snippet**, not a complete YAML file. On existing Pods, volume sources generally cannot be edited arbitrarily. In the lab namespace:

```bash
kubectl -n token-projection-lab delete pod token-audience-demo
```

Edit **your local copy of `token-audience-demo.yaml`** to add the ConfigMap source above, then run:

```bash
kubectl apply --dry-run=server -f token-audience-demo.yaml
kubectl apply -f token-audience-demo.yaml

kubectl -n token-projection-lab wait \
  --for=condition=Ready pod/token-audience-demo \
  --timeout=180s
```

Deleting the Pod invalidates the old Pod-bound token per kube-apiserver semantics; the new Pod gets a new UID and token. Never perform an equivalent deletion on production workloads holding temporary state that must be preserved.

### 15.3. Before RoleBinding: App Lacks Permission to GET the Pod

Inside `api-consumer`, run a command that prints only the HTTP code. To avoid placing the bearer token in `curl`'s command-line args, pass config via **stdin**:

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c api-consumer -- sh -c '
  set -eu
  TOKEN_FILE=/var/run/identities/kubernetes/token
  CA_FILE=/var/run/identities/kubernetes/ca.crt
  {
    printf "cacert = \"%s\"\n" "$CA_FILE"
    printf "header = \"Authorization: Bearer %s\"\n" "$(cat "$TOKEN_FILE")"
    printf "url = \"https://kubernetes.default.svc/api/v1/namespaces/token-projection-lab/pods/token-audience-demo\"\n"
  } | curl --silent --show-error --output /dev/null \
           --write-out "HTTP_STATUS=%{http_code}\n" --config -
  '
```

Expected on a cluster with standard RBAC where the ServiceAccount lacks `get pods` → **HTTP 403**. Actual behavior differs if existing RoleBindings/cluster-level grants apply to the group/SA or custom admission/proxies intervene.

By design, this command prints no token, though the bearer token still passes through container memory/pipes; avoid shell xtrace, raw process recording, curl debug logging, and untrusted environments.

### 15.4. Create a Minimal Role Allowing Only GET on the Lab Pod

File `token-lab-rbac.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: token-lab-read-one-pod
  namespace: token-projection-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    resourceNames: ["token-audience-demo"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: token-lab-read-one-pod
  namespace: token-projection-lab
subjects:
  - kind: ServiceAccount
    name: workload-reader
    namespace: token-projection-lab
roleRef:
  kind: Role
  name: token-lab-read-one-pod
  apiGroup: rbac.authorization.k8s.io
```

The Role allows **GET on one named Pod**, without listing the entire namespace or reading Secrets. This demonstrates **least privilege**.

### 15.5. Apply Role/RoleBinding

```bash
kubectl apply --dry-run=server -f token-lab-rbac.yaml

kubectl apply -f token-lab-rbac.yaml

kubectl -n token-projection-lab get role,rolebinding
```

Re-run the **exact curl command from Section 15.3**.

Expect HTTP 200 when:

- Kubernetes API authentication accepts the default token audience.
- The ServiceAccount remains valid.
- The RoleBinding has reconciled.
- The GET path targets the existing Pod.
- TLS trust and network paths work.

If HTTP 401, inspect token/issuer/audience/time before RBAC. If HTTP 403, inspect RoleBinding/subject/Role rules and other authorizers.

### 15.6. Result to Understand

```text
Before RoleBinding:
  valid token + no get pod permission → typically 403

After RoleBinding:
  valid token + narrow get pod permission → typically 200
```

We **did not change the token** to grant RBAC. Permissions changed at the Role/RoleBinding; the token still authenticates the same subject.

### 15.7. Why Not Use ClusterRole `cluster-admin`?

A lab needing only GET on one Pod does not need `get secrets`, Deployment creation, or impersonation. Granting `cluster-admin` obscures the separation between authentication and authorization and widens blast radius if the token leaks.

A namespaced `Role` with `resourceNames` demonstrates a clear security boundary.

---

## 16. Optional Lab: Wrong Audience Can Be Rejected by the API Server

We have the `inventory-credential` token:

```yaml
audience: inventory-api.internal.example
```

Yet the API server expects the cluster's **API audience**. The inventory token was issued for a different relying service; **never use it as a production Kubernetes API credential**.

### 16.1. Expected Principle

```text
Request:
  GET https://kubernetes.default.svc/api/v1/namespaces/token-projection-lab/pods/token-audience-demo
  Authorization: Bearer <inventory-audience-token>

API server validation:
  signature ✔
  issuer ✔
  exp ✔
  audience mismatch ✗
  → authentication fails, typically HTTP 401
```

This is a conceptual representation. Exact behavior depends on API server configured audiences and other authentication mechanisms. If an admin accidentally configured `inventory-api.internal.example` as an accepted API audience, this test ceases to be a valid negative control.

### 16.2. Why Not Make This a Default Live Execution Step?

You do not need to replay an intentionally wrong-audience token against the API server if testing is unauthorized. You can inspect claims from Section 14, cross-reference the platform's documented API audience, and understand the validation contract.

If the platform permits negative testing in the lab, you must:

- Keep the token inside the container without printing or saving externally.
- Use HTTPS with proper CA trust.
- Send **only one safe GET request** to the lab Pod without exposing the authorization header.
- Check HTTP status/TokenReview events within authorized scope.
- Avoid looping thousands of requests that trigger rate limits or security alerts.
- Never fix 401 by disabling audience validation.

### 16.3. `403` with the Inventory Token Does Not Mean Audience Was Enforced

If a request using the inventory token returns 403 instead of 401, the API server may have **authenticated the token** (e.g., due to broad API audiences config or another authenticator) and then denied it in RBAC. Inspect configuration and logs rather than assuming "RBAC protected the audience."

Ideally:

```text
Wrong audience → authentication rejects
Correct audience without permission → authorization rejects
```

Both controls must be verified independently.

---

## 17. TokenReview: How a Relying Service Verifies Tokens with the Right Audience

An internal service wishing to accept Kubernetes ServiceAccount tokens has two common strategies:

1. **Call the Kubernetes TokenReview API** so the API server validates the token against the requested audience.
2. **Verify JWTs offline** via issuer/JWKS, accepting limitations regarding bound-object liveness/revocation.

TokenReview is generally more convenient when kube-apiserver needs to verify Pod/ServiceAccount bindings too.

### 17.1. Request Flow

```mermaid
sequenceDiagram
    participant W as Workload Pod
    participant R as Inventory API
    participant K as Kubernetes TokenReview API
    W->>R: HTTPS Authorization: Bearer inventory-audience-token
    R->>K: TokenReview(token, audiences=["inventory-api.internal.example"])
    K-->>R: authenticated, user, matched audiences/error
    R->>R: Verify expected audience + allowed subject/permissions
    R-->>W: 200/403 or 401 per authn and authz
```

The relying service must be configured with its own **credential permitted to call TokenReview** or use a platform-managed broker. Never forward raw client tokens to unauthorized endpoints.

### 17.2. TokenReview Is an API Resource, Not a RoleBinding

Illustrative request shape (token **redacted, NOT a manifest to apply**):

```yaml
apiVersion: authentication.k8s.io/v1
kind: TokenReview
spec:
  token: "REDACTED_DO_NOT_COMMIT"
  audiences:
    - inventory-api.internal.example
```

The service must construct the TokenReview request **in memory** over a secure HTTPS connection, never creating real YAML files with tokens to store in Git, logs, or tickets.

Never view `kubectl apply -f tokenreview.yaml` as a valid practice: TokenReview is an API review request, not a persisted configuration resource.

### 17.3. Response Shape and What to Check

A simplified response:

```yaml
apiVersion: authentication.k8s.io/v1
kind: TokenReview
status:
  authenticated: true
  user:
    username: system:serviceaccount:token-projection-lab:workload-reader
    groups:
      - system:serviceaccounts
      - system:serviceaccounts:token-projection-lab
      - system:authenticated
  audiences:
    - inventory-api.internal.example
```

**Do not treat this as a live cluster response.** The relying service must verify:

- `status.authenticated == true`.
- Audience matches the expected audience and verification output.
- Username/UID/extra identity fields comply with policy where required.
- ServiceAccount/namespace belongs to the system's allowlist.
- Requested operation/resource passes **separate authorization**.
- TokenReview failures fail closed per policy, never defaulting to `allow all` on API server timeout.

### 17.4. Why Include `spec.audiences`?

If a TokenReview request **omits `audiences`**, the default audience for the Kubernetes API server may be applied. An external relying party usually must validate tokens for **its own audience**, not the default API server audience.

Getting this wrong can cause you to:

- Reject valid tokens issued specifically for the service.
- Or worse, accept wrong-audience tokens if the implementation skips other checks.

Relying services **should request their specific audience** and check the matched audiences returned.

### 17.5. Who Is Permitted to Call TokenReview?

Kubernetes authorization for creating TokenReviews typically requires:

```text
apiGroup: authentication.k8s.io
resource: tokenreviews
verb: create
```

This is a sensitive API-review permission. Do not grant it by default to every application Pod or to token-sending ServiceAccounts.

Usually, a **trusted verification service/gateway** is designed with least privilege, monitoring, and network restrictions. Granting/revoking TokenReview RBAC belongs to platform/security ownership; this lab **does not** create that ClusterRole/ClusterRoleBinding.

### 17.6. TokenReview Does Not Replace Application Authorization

A token authenticated by TokenReview as:

```text
sub = system:serviceaccount:payments:worker
```

does not mean the inventory service should let it read all records. It only proves the caller holds an authenticated identity. The service must still map that identity to **app roles/scopes** per its own policy.

Never treat `authenticated: true` alone as sufficient to grant admin privileges.

### 17.7. When the API Server Cannot Answer TokenReview

The relying party should define:

- Timeouts and retries with exponential backoff.
- Cache TTL **no longer than security policy permits** and never exceeding token expiry.
- An approved fail-closed/availability trade-off.
- Alerts when TokenReview latency/errors spike.
- Never logging raw client tokens during debugging.
- Rate limits and circuit breakers to avoid overloading the control plane.

Any TokenReview cache must key on **audience** and **token identity**, never caching strictly on `sub` and assuming every token for that ServiceAccount shares the same auth state.

---

## 18. Offline Verification with Issuer/JWKS: Benefits and Limits

A Kubernetes ServiceAccount issuer can expose OIDC discovery metadata and JWKS/public signing keys per cluster configuration, allowing a relying party to verify JWTs without calling TokenReview on every request.

### 18.1. What a JWT Verifier Must Do

A proper verifier must:

1. Establish **trusted issuers** beforehand; never read an arbitrary issuer URL from a client token and trust it immediately.
2. Fetch discovery/JWKS from a platform-approved source over HTTPS with trust chain and SSRF protections.
3. Accept only algorithms/signatures matching trusted keys.
4. Verify `iss` **matches exactly** against issuer policy.
5. Verify `aud` matches the relying party audience.
6. Verify `exp`, `nbf`, bounded clock skew, and token lifetime policy.
7. Verify `sub`/namespace/ServiceAccount identity is permitted.
8. Inspect Kubernetes-specific claims only when schema/trust contracts are clear.
9. Implement appropriate key-rotation caching and revocation strategies.
10. Perform business authorization after authentication.

### 18.2. Offline JWT Signature Verification Does Not Necessarily Check Pod Liveness

A JWT with a valid signature, future `exp`, and matching `aud` **does not prove the bound Pod is still alive** if the verifier checks only crypto/registered claims without querying the Kubernetes API.

Example:

```text
t0: Pod A receives a Pod-bound token, exp=t0+1h
t1: Pod A is deleted
t2: Token is retained by an attacker

Kubernetes TokenReview can detect the Pod binding is no longer valid.
An offline JWT verifier checking only signature/exp may still accept the token until exp.
```

This is a **critical security distinction**. If rapid revocation upon Pod deletion is required, use TokenReview or an appropriate platform-designed bound-object/liveness check.

### 18.3. JWKS Key Rotation and Caching

If a verifier caches old signing keys indefinitely, it may continue trusting credentials that should be rejected. If it refreshes keys too slowly, newly issued tokens after an issuer key rotation may fail validation.

Policies should cover:

- Fetching JWKS via trusted URL/CA.
- Sensible caching and refresh aligned with key IDs and release docs.
- Rejecting unapproved keys.
- Monitoring signature verification failures after rotations.
- Supporting multiple issuer/key versions concurrently during transitions per configuration.
- Runbooks for suspected signing-key compromise.

### 18.4. Never Assume OIDC Discovery Is Always Public on the Internet

Managed clusters may use private issuer URLs, discovery endpoints, or custom workload identity federation with different trust-document distribution mechanisms.

Never expose serviceaccount signing keys publicly or expose new kube-apiserver endpoints solely so external services can fetch JWKS. Consult platform/security owners on published issuer discovery endpoints and access constraints.

### 18.5. TokenReview vs. Offline Comparison

| Criterion | TokenReview | Offline JWT/JWKS Verification |
| --- | --- | --- |
| Signature/issuer/audience/time check | Performed by Kubernetes authenticator | Service verifier must implement properly |
| Pod/ServiceAccount bound-object liveness | Can be verified by server | Not inherently checked by crypto-only verification |
| Per-request control plane dependency | Yes unless cached | No on normal verification path |
| Latency | Extra API call or cache | Typically lower once keys are cached |
| Verify RBAC permission | Requires TokenReview rights for trusted caller | No TokenReview rights needed for crypto checks |
| Implementation risk | API availability/cache/authz | JWT implementation bugs, stale JWKS, revocation gap |
| Best suited for | Needing live Kubernetes identity/binding state | Relying parties with clear trust/federation design |
| Separate authorization still needed? | Yes | Yes |

---

## 19. How ServiceAccount Tokens Differ from Workload Identity Federation

When a Pod needs to call a cloud provider API or another identity system, **workload identity federation** mechanisms may apply:

```text
Kubernetes projected token
  ↓
Issuer/audience/subject validation at trusted broker/STS
  ↓
Cloud/provider credentials or different short-lived access token
  ↓
Call target API
```

For example, managed Kubernetes integrations may use AWS IAM Roles for Service Accounts / EKS Pod Identity, Azure Workload Identity, or GKE Workload Identity Federation, though **not all share the exact same projected token format/path/audience**.

### 19.1. A Broker Token Is Not a Cloud API Token

A projected Kubernetes JWT destined for a cloud STS/workload identity broker is usually an **input credential for exchange/federation**. The returned cloud API token has a **different** issuer, audience, permissions, and expiration.

Never send a Kubernetes ServiceAccount token directly to a cloud API when the provider expects a token exchange or separate credential.

### 19.2. Audience in Federation Is Critical

The broker/STS must accept only an agreed audience, such as one published by the cloud provider. Never replace it with:

```text
audience: "*"
```

or the Kubernetes API audience when the provider expects its own. A wildcard audience is not a standard way to "accept everything" in the projected token API.

### 19.3. Federation Does Not Automatically Grant Cloud Permissions

Even when the broker verifies issuer/audience/subject, cloud IAM roles/policies still govern:

- Which role the Pod may assume.
- Which cloud resources can be accessed.
- Which read/write/admin actions are allowed.
- Restrictions on namespace/ServiceAccount/cluster identity.
- Trust policies guarding against confused issuer/subject/audience.

This is the exact counterpart of **authentication ≠ authorization** in the second system.

### 19.4. Never Build Federation by Skipping JWT Signatures

A grave mistake is decoding `sub` from a token, seeing `system:serviceaccount:prod:payments`, and issuing matching cloud credentials without verifying issuer/signature/audience/temporal claims. Attackers can forge payloads freely.

Use provider-supported STS/issuer integrations reviewed by security—never write a few-line token parser as a production trust anchor.

---

## 20. Least-Privilege RBAC When Using Tokens

Audience and TTL strengthen authentication, yet **RBAC still governs Kubernetes API actions**.

### 20.1. Narrow Role Pattern

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: configmap-reader
  namespace: demo
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["get"]
```

This Role grants read access to **one named ConfigMap** in the namespace—it cannot list all ConfigMaps or read Secrets.

RoleBinding:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: app-settings-reader
  namespace: demo
subjects:
  - kind: ServiceAccount
    name: workload-reader
    namespace: demo
roleRef:
  kind: Role
  name: configmap-reader
  apiGroup: rbac.authorization.k8s.io
```

These two YAML blocks are **illustrative samples**, not lab resources in `token-projection-lab`. If applying to a cluster, matching ServiceAccounts/ConfigMaps must exist and team owners must approve.

### 20.2. `resourceNames` Differs for `list`/`watch`

RBAC `resourceNames` constrains `get` by name. For verbs like `list`/`watch`, verify whether the API client passes exact `metadata.name` field selectors and check Kubernetes RBAC semantics; never write a `list` rule assuming it silently filters output by `resourceNames` across all clients.

### 20.3. Never Grant `secrets get/list` Just to Verify Tokens

TokenReview is an authentication review API and **does not require reading all Secrets** in the cluster. Likewise, reading a Pod's projected ServiceAccount token file does not require granting the ServiceAccount `get secrets` permission.

Granting broad Secret reads makes token leaks far more dangerous. Avoid "debug instructions" that grant `cluster-admin` or list all Secrets.

### 20.4. Authentication Identity Feeds Auditing

Kubernetes audit logs record user identities and verbs/resources without logging raw bearer tokens. Maintain proper retention/PII policies and narrow identities enough to distinguish workloads.

If dozens of Deployments share one ServiceAccount, audit logs cannot tell applications apart. Use per-workload ServiceAccounts for clear traceability.

### 20.5. Namespace Isolation Does Not Protect Against Cluster-Wide RBAC

A ServiceAccount in namespace `dev` can be bound by a broad ClusterRoleBinding if the platform is misconfigured. A token's namespaced SA scope **does not inherently cap all RBAC resources** authorized for that subject.

Always review both **RoleBindings and ClusterRoleBindings** (within read permissions) when investigating why a token performs more actions than expected.

---

## 21. Observing Token Rotation Under Control Without Exposing Contents

### 21.1. What Should Change?

In the lab Pod, projected tokens are refreshed by kubelet, replacing the token file contents with a new credential before the old `exp` expires.

You can observe:

- Pod UID **does not change** during a token refresh alone.
- ServiceAccount subject remains identical.
- Audience of each projected source remains unchanged per Pod spec.
- The new token's `exp` moves forward in time.
- Signature/token bytes change.
- Kubelet does not need to restart the Pod to write a new projected file under normal conditions.

**Never force token rotation by deleting files inside the container**, as projected volumes are kubelet-managed and read-only.

### 21.2. Confirm Pod UID Before Observing

```bash
kubectl -n token-projection-lab get pod token-audience-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'

kubectl -n token-projection-lab get pod token-audience-demo \
  -o jsonpath='{.status.containerStatuses[*].restartCount}{"\n"}'
```

If the Pod was recreated during testing, a new token could belong to the **new Pod** rather than an in-place rotation. Distinguish using the UID.

### 21.3. Hashes Indicate Change Without Being Credentials

In `inventory-consumer`, BusyBox normally includes `sha256sum`:

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c inventory-consumer -- \
  sha256sum /var/run/identities/inventory/token
```

The output is a fingerprint of the token file, **not the raw JWT**. Still, fingerprints can serve as sensitive metadata correlating credentials. Record only in private labs, never in public logs/tickets; skip this step if policy forbids any fingerprints.

Repeat after an interval aligned with the actual requested TTL (600 seconds in this example). Never expect the hash to change at exactly minute 5 or a specific fixed second.

### 21.4. Better Method: Observe the `exp` Claim

Re-run the `exp`-only decode command from Section 14:

```bash
kubectl -n token-projection-lab exec token-audience-demo \
  -c inventory-consumer -- \
  sh -c 'cut -d. -f2 /var/run/identities/inventory/token' \
| python3 -c '
import base64, json, sys
payload = sys.stdin.read().strip()
payload += "=" * ((4 - len(payload) % 4) % 4)
claims = json.loads(base64.urlsafe_b64decode(payload))
print("aud=", claims.get("aud"))
print("exp=", claims.get("exp"))
'
```

If kubelet refreshes the token while the Pod keeps the same UID, `exp` advances. **Reading claims is observation**, not a substitute for relying-service token verification.

### 21.5. Interrupted Kubelet Rotation

If requests from an app start receiving `401` after the initial TTL expires:

1. Check that the Pod kept the same UID and kubelet/Node is Ready.
2. Verify whether the projected file updated / shows a newer `exp`.
3. Check kubelet/TokenRequest errors via platform diagnostics rather than SSHing in to read private tokens.
4. Check node, control-plane, and verifier clocks.
5. Verify whether the app client reopens the file or caches the old raw token.
6. Check audience/issuer/signing-key rotation if new tokens are also rejected.
7. Check network paths/certificate trust among Pod, API server, and relying party.
8. Ensure bounded retries without logging bearer headers.

Never assume restarting the Pod fixes everything: if TokenRequest/issuer is misconfigured, new Pods may fail to mount credentials too.

### 21.6. Special Caution: `subPath` Can Break Projected Token Updates

This is a critical design pitfall:

```yaml
volumeMounts:
  - name: api-credential
    mountPath: /app/token
    subPath: token
    readOnly: true
```

Bind-mounting **a single file from a projected volume using `subPath`** prevents the app from **seeing new tokens** when kubelet atomically updates the projected volume. Just like ConfigMap/Secret `subPath` mounts, `subPath` blocks update propagation.

**Never use file `subPath` mounts for tokens requiring rotation** unless Pod recreation/refresh is explicitly intended. Mount the **entire projected directory** at a dedicated path:

```yaml
volumeMounts:
  - name: api-credential
    mountPath: /var/run/identities/kubernetes
    readOnly: true
```

and have the app read/reopen:

```text
/var/run/identities/kubernetes/token
```

### 21.7. Client Cache TTL Must Be Shorter Than Actual `exp`

If a client library caches tokens, enforce early refresh with a buffer for clock skew and network retries. Never hold a token in memory right up to `exp` before requesting a replacement on high-traffic, availability-sensitive apps.

For in-Pod projected tokens, prefer Kubernetes client libraries with built-in file credential refresh, or implement controlled file reopening/retries.

---

## 22. Threat Modeling: Who Can Obtain the Token?

### 22.1. Typical Leakage Surfaces

| Location | How the Token Can Leak | Control |
| --- | --- | --- |
| Application logs | Printing `Authorization` headers, dumping request objects | Redact secrets, allowlist logged fields |
| Container crash dumps | Memory containing bearer tokens | Restrict dumps/access/retention |
| `kubectl exec` | Operator accidentally runs `cat token` | Least-privilege exec RBAC, audit, runbooks |
| Debug sidecar | Unnecessary token mount or privileged access | Isolate mounts/ServiceAccount, restricted PSS |
| Env vars | Token minted once and placed in static ENV | Prefer rotating projected files |
| CI artifacts | Scripts printing JWTs or uploading workspaces | Secret-safe pipelines, never commit |
| HTTP traffic | Sending tokens over plaintext or with TLS verification off | HTTPS with proper CA/SNI |
| Shell history/xtrace | Tokens appearing in command arguments | Disable xtrace, use stdin/secret stores |
| Application metrics | Labels containing tokens/sensitive UIDs | Keep bearer tokens out of metrics |
| Node compromise | Host can read volumes/process memory | Node hardening, workload isolation, incident response |
| Admission/controller logs | Debugging full TokenReview JSON payloads | Redact tokens, access-control logs |
| Browser/client | SA token leaked into frontend JS | Never send workload SA tokens to browsers |

### 22.2. Tokens Must Never Appear in ConfigMaps

ConfigMaps are for non-sensitive configuration data. Never write:

```yaml
kind: ConfigMap
data:
  SA_TOKEN: "<REAL_JWT>"
```

or place tokens in plaintext Helm values/GitOps commits. Even short-lived tokens continuously committed into source code/manifests represent broken design and uncontrolled credential exposure.

### 22.3. Never Share ServiceAccount Tokens Across Pods via Copy/Paste

If Pod A and Pod B both need to call the same external API, let each Pod **obtain credentials with proper audience/TTL through its own workload identity mechanism**—never copy Pod A's file to Pod B.

Token A may be bound to Pod A's UID; using it in Pod B can fail on verifiers performing bound-object checks. Broad copying also expands blast radius.

### 22.4. Read-Only Mounts Do Not Prevent Data Exfiltration

`readOnly: true` stops processes from writing via the mount, yet does not stop processes from **reading and sending credentials outbound**. If a container is compromised, readable tokens can still be abused throughout their TTL.

Defense in depth is essential: least-privilege RBAC, omitting unneeded mounts, egress NetworkPolicies, node/runtime hardening, admission, logging hygiene, trusted images, and app security.

### 22.5. Different Audiences on the Same ServiceAccount Still Share RBAC

Both lab tokens share subject `workload-reader`. The inventory token is rejected by the Kubernetes API on audience mismatch, yet if another relying party accepts a valid token, service-side authorization still matters.

Never treat a custom audience as "a separate RBAC-isolated ServiceAccount." To separate Kubernetes RBAC identities, you generally need **separate ServiceAccounts and separate Pods**.

---

## 23. Troubleshooting: 401, 403, TokenRequest, Mounting, and Rotation

### 23.1. Error Matrix

| Symptom | Layer to Inspect | Hint |
| --- | --- | --- |
| Pod `FailedMount` on projected token | Kubelet/TokenRequest API | Does SA exist? Is API issuer healthy? Check Events? |
| Pod missing expected token file | Volume declaration/mount | `volumes[].name`, `volumeMounts[].name`, `path`, automount? |
| `automountServiceAccountToken: false` yet token exists | Explicit projection/admission | Check live Pod spec and injected volume mounts |
| `Permission denied` reading file | UID/GID/FSGroup/mode | `id`, `ls -l`, `defaultMode`, kubelet volume permissions |
| `Read-only file system` when app writes token | Projected volume | Expected: token is kubelet-managed, not app-writable |
| Token file present, yet API returns 401 | AuthN | Issuer, audience, expired, signature, binding |
| Token file present, API returns 403 | AuthZ | Role/RoleBinding/ClusterRoleBinding/authorizer |
| Token expires after 1 hour despite file change | App caching | Reopen projected file; avoid caching old tokens |
| Token unchanged past TTL | Kubelet/controller | TokenRequest refresh, node/API health, `subPath` |
| Audience mismatches recipient | Token issuance/config | `audience` in projection, TokenReview expected aud |
| API-audience token accepted by inventory service | Verifier bug/policy | Does inventory API validate audience? |
| `kubectl create token` Forbidden | Caller RBAC | Permission `create serviceaccounts/token` |
| `kubectl create token` duration differs from request | API server config | Actual `exp`/expirationTimestamp |
| ServiceAccount deleted, yet offline verifier accepts JWT | Revocation gap | TokenReview or bound-object check |
| Pod deleted, old token still passes at external service | Offline signature-only check | Does not verify liveness; review security architecture |
| JWT decodes cleanly yet TokenReview returns false | Trust/validity | Signature/issuer/audience/time/bound object |
| TokenReview API 403 | Reviewer RBAC | Does trusted verifier hold `create tokenreviews`? |
| TokenReview timeout | Control plane/network | Retry/cache/fail-closed; never skip verification |
| Curl reports certificate verify failed | TLS trust | CA bundle/endpoint/hostname/time |
| `kubectl auth can-i --as` Forbidden | Impersonation RBAC | Tester lacks `impersonate` permission |
| HPA/Job/Pod runs as `default` SA | Misconfiguration | `serviceAccountName`, admission, workload ownership |
| Service still gets 401 after Secret rotation | Wrong credential source | Legacy Secret vs. projected token, app reload |
| `subPath` token never updates | Volume semantics | Mount entire projected directory |
| New token has different `iss` | Issuer rollout | Config/JWKS/key rotation/managed platform |
| `aud` is an array, verifier expects string | JWT library/parser bug | Use compliant JWT audience validation |
| Time drifts by several minutes | Clock synchronization | NTP/node/API/verifier clocks |

### 23.2. Diagnose the Pod Before Diagnosing the Token

```bash
kubectl config current-context

kubectl -n token-projection-lab get serviceaccount workload-reader

kubectl -n token-projection-lab get pod token-audience-demo \
  -o wide

kubectl -n token-projection-lab describe pod token-audience-demo

kubectl -n token-projection-lab get events \
  --sort-by=.lastTimestamp
```

If the Pod is not Running/Ready, the issue may be image pull, admission, scheduling, or projected volume setup. Read Pod `status`/Events and isolate layers; **do not conclude a token is invalid if the container has not even started**.

### 23.3. Inspect Live Spec, Not Just Source YAML

```bash
kubectl -n token-projection-lab get pod token-audience-demo \
  -o yaml

kubectl -n token-projection-lab get serviceaccount workload-reader \
  -o yaml
```

Check:

- Correct `serviceAccountName`.
- `automountServiceAccountToken` on Pod and ServiceAccount.
- `spec.volumes[].projected.sources[].serviceAccountToken`.
- Audience/path/expirationSeconds.
- Container-specific `volumeMounts`.
- Whether mutating webhooks/injectors altered volumes or ServiceAccount.
- Pod UID and Node name.

Never run `kubectl get secret -A -o yaml` to "hunt for tokens" when troubleshooting projected tokens; that targets the wrong mechanism and risks exposing many Secrets.

### 23.4. Discreetly Checking 401/403 from Real Clients

When an internal API or kube-apiserver returns an HTTP status code:

```text
401:
  token invalid/expired/wrong aud/issuer/binding...
403:
  token may be valid yet action is unauthorized...
```

A `401` can also occur because the client failed to send an Authorization header, a proxy stripped headers, or TLS/HTTP routing is misconfigured—do not look solely at JWT claims.

A `403` can also come from app-level authorization or an API gateway rather than Kubernetes RBAC. Record which endpoint/service returned the status code and investigate that exact layer.

### 23.5. Debugging Without Read Access to TokenReview Logs

Application teams can gather **non-sensitive** evidence:

```text
Timestamp (UTC), namespace, Pod name/UID
ServiceAccount name
Relying service URL/host (without token)
HTTP status: 401/403
Expected audience (not the token)
Token exp/nbf metadata if permitted by policy
Pod/node readiness and projected path
```

The platform team checks kube-apiserver/authenticator/TokenReview metrics/audits; the security team evaluates issuer/JWKS and key rotation. **Never send bearer tokens** to someone else to "test for you."

### 23.6. Decision Tree

```mermaid
flowchart TD
    A["Workload fails to authenticate"] --> B{"Token file exists and is readable?"}
    B -->|No| C["Pod volumeMounts, ServiceAccount, kubelet, TokenRequest, file permissions"]
    B -->|Yes| D{"TLS to relying service valid?"}
    D -->|No| E["DNS/route/CA/hostname/SNI/server cert"]
    D -->|Yes| F{"HTTP status or verifier error?"}
    F -->|"401"| G["iss, signature, aud, exp/nbf, Pod/SA binding, app token cache"]
    F -->|"403"| H["RBAC or app authorization / subject mapping"]
    F -->|"Timeout"| I["NetworkPolicy, gateway, TokenReview availability, retries"]
    G --> J{"Token file rotated, yet app uses old token?"}
    J -->|Yes| K["Reopen file, avoid subPath/cached FD; client library refresh"]
    J -->|No| L["Verifier policy, issuer/JWKS, audience, object liveness"]
```

### 23.7. Do Not Fix Caching Bugs by Extending TTLs to Days

If an app uses stale tokens due to caching, raising `expirationSeconds` from one hour to weeks only delays the failure while extending the value window of any stolen credential.

**Fix consumer refresh behavior** and verify kubelet token projection first; choose TTLs matching security policies and workload dependencies.

---

## 24. Practical Scenarios with Answers

### 24.1. Scenario A — ServiceAccount Token Expires After Roughly One Hour

**Symptom:** a Pod runs stably for 24 hours, yet starting in hour two, requests to the Kubernetes API return `401`; restarting the Pod temporarily clears it.

**Hypothesis:** the app reads the token file once at startup and caches the old string while kubelet refreshes the projected file.

**Evidence needed:** current token file `exp`, exp claim of the credential actually sent by the app (without logging raw tokens), Pod UID, client library behavior.

**Fix:** reopen/read the file on refresh, use a rotation-aware client library, and use bounded retries. Never pick non-expiring legacy tokens just to avoid fixing code.

### 24.2. Scenario B — Same ServiceAccount, Inventory Token Cannot Call the Kubernetes API

**Symptom:** a token with `aud=inventory-api.internal.example` presented to kube-apiserver returns `401`.

**Explanation:** the audience is not intended for the Kubernetes API server under standard configurations. This is expected behavior.

**Fix:** use a projected token omitting the external audience for the Kubernetes API (or matching the API server's configured audience); **never add the inventory audience to API allowed audiences just to let the request pass**.

### 24.3. Scenario C — API Token Is Valid, Yet GET Secrets Returns 403

**Symptom:** TokenReview/authentication passes, yet the Kubernetes API denies `get secrets`.

**Explanation:** RBAC grants no permission; audience and TTL do not confer authorization.

**Fix:** review business requirements. If the workload genuinely needs a specific Secret, grant a narrow Role/RoleBinding and consider Kubernetes-managed Secret mounts rather than granting `list secrets`. Never grant `cluster-admin`.

### 24.4. Scenario D — Pod Deleted, Yet External Service Still Accepts the Token

**Symptom:** a Pod-bound token has 20 minutes remaining, and the external service validates JWTs offline without checking bound objects.

**Explanation:** JWT signature/exp validation alone does not prove the Pod still exists.

**Fix:** if revocation upon Pod deletion is required, use TokenReview or add bound-object liveness validation/caching policies, and shorten TTLs appropriately. Never promise instant revocation when verifiers do not support it.

### 24.5. Scenario E — Automount Disabled, Yet Token Still Present

**Symptom:** a Pod sets `automountServiceAccountToken: false`, yet a token appears at `/var/run/identities/kubernetes/token`.

**Explanation:** the Pod **explicitly** declared a projected `serviceAccountToken` volume. `automount: false` blocks only automatic default mounting.

**Fix:** if no token is needed, remove the **explicit projection and `volumeMounts`**; if explicit projection is intentional, this behavior is normal.

### 24.6. Scenario F — Rotation Fails to Update the File Read by the App

**Symptom:** kubelet updated the projected directory, yet an app mounting a single token file via `subPath` still sees the old token.

**Explanation:** `subPath` file mounts do not receive atomic projection updates.

**Fix:** mount the entire projected directory, reopen the file at its path, and check token `exp` after rotation.

### 24.7. Scenario G — TokenReview Always Rejects External-Audience Tokens

**Symptom:** the Inventory API sends TokenReview without `spec.audiences`; the Kubernetes API defaults to checking the API audience.

**Explanation:** the relying service did not ask to validate its own distinct audience.

**Fix:** send `spec.audiences` containing the inventory API's audience per trust contract, and verify `status.authenticated`/`status.audiences`. Review reviewer RBAC and issuer compatibility.

### 24.8. Scenario H — Offline Verifier Accepts Self-Signed Client JWTs

**Symptom:** a service only Base64URL-decodes the token, checks `sub` against a namespace allowlist, and grants access.

**Explanation:** it skips signature/issuer/exp/audience verification, making forgery trivial.

**Fix:** switch to TokenReview or an official JWT verifier with trusted JWKS, pinned issuer, strict algorithms, audience checks, and authorization. Audit logs/credentials if abuse is possible.

### 24.9. Scenario I — New Pod Mounts Token, Yet API Call Fails with TLS Error

**Symptom:** the token file exists, yet `curl` hits `SSL certificate problem`.

**Explanation:** token authentication has not even occurred; the client does not trust the CA/server certificate or the hostname mismatches.

**Fix:** supply the right trusted CA bundle and matching hostname/SNI. Never use `curl -k` or change audience to fix TLS errors.

### 24.10. Scenario J — Kubelet Cannot Refresh Tokens During Control-Plane Outage

**Symptom:** a Pod is running while the TokenRequest API is disrupted for several minutes; the old token expires.

**Explanation:** kubelet refresh depends on the API server/issuer, so app calls may hit 401.

**Fix:** platform restores control-plane availability; the app uses retry/backoff and picks up the fresh token file once available. Never disable token expiration validation.

### 24.11. Scenario K — One Token Shared Across Five Internal Services

**Symptom:** a team issues tokens with very broad/multiple `aud` values across all APIs "for convenience."

**Risk:** a token leaked at one service can be replayed against any other service accepting that same token.

**Fix:** use dedicated audiences per relying party, suitable lifetimes, per-container mounts, per-service authorization, and clear service identity boundaries.

### 24.12. Scenario L — A Sidecar Not Needing a Token Gets Default-Mounted

**Symptom:** a Pod mounts the default ServiceAccount token into both the app and a sidecar handling untrusted external input.

**Risk:** expands the number of processes able to read the credential.

**Fix:** disable automount, explicitly project tokens only into the container needing them, or split Pods/ServiceAccounts across trust boundaries. Ensure legitimate mesh/platform agents still receive required credentials.

---

## 25. Designing Applications That Consume Tokens Safely

### 25.1. Recommended Client Flow

```text
Application starts
  ↓
Read configured token path (not environment variable)
  ↓
Build HTTPS client with trusted CA/server identity
  ↓
Before expiry / when safe refresh needed:
    reopen token file path
    update Authorization provider in memory
  ↓
On 401:
    read token again once with limited retry/backoff
    if still 401 → stop/escalate, do not loop infinitely
  ↓
On 403:
    investigate authorization, do not generate more tokens
```

Never fire unbounded retry loops when the auth service is failing, as this overloads the control plane and widens the incident.

### 25.2. Intentionally SDK-Agnostic Pseudocode

```text
function callApiWithProjectedToken(request):
    token = readTokenFileFreshly(CONFIGURED_TOKEN_PATH)
    response = httpsRequest(
        expectedHost = CONFIGURED_HOST,
        trustedRoots = CONFIGURED_CA,
        headers = {"Authorization": "Bearer " + token},
        request = request,
        timeout = boundedTimeout
    )
    if response.status == 401:
        token = readTokenFileFreshly(CONFIGURED_TOKEN_PATH)
        response = retryOnceWithBackoff(request, token)
    return response
```

In production, use maintained client libraries rather than hand-rolling low-level HTTP/JWT handling. This pseudocode strictly highlights **safe refresh**, TLS, and bounded retries.

### 25.3. Never Log Authorization Headers

When debugging HTTP 401:

```text
Safe to log:
  request destination identifier
  status=401
  token source path identifier
  expected audience
  timestamp
  safe correlation ID

Never log:
  Authorization: Bearer eyJ...
  raw JWT signature / full token
  private signing key
```

Inspecting `exp` claims can help in controlled environments, yet still requires compliance with metadata security policies.

### 25.4. API Client SDKs Can Handle Rotation

Kubernetes client libraries/credential plugins often support file-based token sources and automatic refresh. Verify your SDK version and how it caches tokens.

Some SDKs default to in-cluster config pointing at the standard token path. If a Pod disables automatic mounting and places the token at a custom path, configure the client's **token path and CA bundle path** explicitly rather than expecting the SDK to guess custom mounts.

### 25.5. Audience Checking on the Recipient Side

The inventory service must enforce a verifier contract:

```text
Trusted issuers: [approved issuer]
Accepted audience: inventory-api.internal.example
Allowed subjects: [permitted ServiceAccount identities]
Allowed actions: [business-level permissions]
```

Never trust a client-supplied `X-Kubernetes-ServiceAccount` header as authentication proof; such headers can be spoofed unless stripped/overwritten by a trusted proxy under a strict contract.

### 25.6. Credential Expiry Should Not Falsely Mark the Whole Pod Unready

If a workload cannot serve traffic without valid credentials, readiness may reflect that dependency. However, readiness probes must not hammer TokenReview/STS at high frequency such that a control-plane hiccup drops all Pods from Service endpoints simultaneously, causing a cascading outage.

Evaluate SLOs, fallbacks/retries, and circuit breakers carefully. For workloads needing the Kubernetes API only occasionally, temporary token loss may degrade a background feature rather than taking down all HTTP health endpoints.

---

## 26. Incident Response: Suspected Token Leak or Signing Key Compromise

### 26.1. When a Raw Bearer Token Is Suspected Exposed

1. Trigger the security incident process and identify the token's ServiceAccount, namespace, and audience.
2. Never paste raw tokens into tickets/chat to "analyze"; use redacted metadata/secure channels.
3. Determine whether it is a TokenRequest/Pod-bound token or a legacy Secret token.
4. Inspect actual TTL, issuance time, and relying parties accepting the token.
5. Narrow the ServiceAccount's RBAC permissions if needed per incident playbook.
6. For Pod-bound tokens, consider recreating/deleting the bound Pod or ServiceAccount per impact/availability policy, noting that offline verifiers may continue accepting until `exp`.
7. For legacy Secret tokens, follow separate invalidation/rotation workflows and check dependent applications.
8. Audit API activity and recipient service logs where available under access controls.
9. Replace tokens/relying-service credentials and restore workloads via controlled releases.
10. Fix root causes: logging, token mounts, RBAC, process compromise, CI artifacts, or transport security.

**Never delete an arbitrary Secret** and claim all ServiceAccount tokens are revoked. Revocation depends on token type and validation paths.

### 26.2. If the ServiceAccount Signing Key Is Suspected Compromised

This is a **control-plane trust-level incident**, far more severe than losing a single Pod token:

- Security/platform teams lead signing key rotation.
- Check issuer/JWKS exposure and cached keys across external verifiers.
- Multiple keys may need temporary concurrent acceptance during transition per policy.
- Relying services must refresh JWKS/trust on schedule.
- Verify new tokens work and compromised tokens are rejected/revoked as planned.
- Never restart kube-apiserver or delete issuer signing keys in production without a runbook.

### 26.3. Why Shortening TTL Alone Is Insufficient

If an attacker holds a valid 10-minute token with `get secrets` RBAC, they can still read Secrets within those 10 minutes. TTL shrinks the blast window, yet **least privilege, exfiltration prevention, auditing, detection, and identity revocation mechanisms** must all work together.

### 26.4. Managing Tokens in Backups and Snapshots

Projected tokens should not be stored as long-lived Secret objects, yet tokens can still appear in:

- Pod memory dumps.
- Logs and diagnostic bundles.
- Manual `kubectl cp` artifacts.
- Container checkpoints/snapshots if enabled.
- Files written to disk by applications themselves.
- CI/test reports.

Incident response must locate and scrub those copies per data-retention and secure-disposal policies; never assume `kubectl delete pod` erases externally copied tokens.

---

## 27. Separation of Responsibilities in Token Operations

| Activity | Application Team | Platform / Kubernetes | Security / Identity Team |
| --- | --- | --- | --- |
| Determine which APIs workload calls | **Business owner** | Kubernetes API guidance | Risk review |
| ServiceAccount naming/selection | **Workload owner** | Namespace/admission standards | Identity policy |
| Least-privilege RBAC | Propose verbs/resources | Manage Role/RoleBinding | Audit/approval |
| TokenRequest/API audience config | Client compatibility | **Control plane owner** | Trust architecture |
| Projected volume/TTL/audience | Configure in Pod spec | Verify cluster support | Security review |
| Kubelet token rotation health | Monitor app 401/reload | **Node/kubelet owner** | Incident escalation |
| External TokenReview verifier | App integration | Grant policy/reviewer API access | **Trust validation review** |
| Issuer/JWKS publication | Consume via SDK | **Configure issuer** | Key/certificate policy |
| Service account signing key rotation | Test app impact | **Control plane operations** | **Incident lead/policy** |
| Token leakage prevention | **Log/config hardening** | RBAC/PodSecurity/node hardening | Security controls |
| Monitoring token-related 401/403 | **Service telemetry** | API/authenticator metrics | Fraud/abuse detection |
| Credential compromise incident | Stop leak source | Revocation/workload operations | **Incident response** |

This table models clear accountability rather than dictating one org chart. One team may wear multiple hats, yet there must always be an **owner for the JWT issuer/TokenRequest** and an **owner for application rotation/authorization**.

### 27.1. Handoff Before Taking a Service to Production

Document at minimum:

- ServiceAccount name/namespace and owner.
- Expected audience(s) and corresponding relying parties.
- TTL/requested expiration policy and refresh behavior.
- Pod-bound vs. manually requested tokens.
- Token mount paths, default automount setting, and mounted containers.
- CA/issuer/JWKS/TokenReview trust path.
- RBAC permissions (Kubernetes and app-level).
- Error handling for 401, 403, TokenReview timeouts.
- Metrics/alerts when token rotation/validation fails.
- Disable/rotate/incident runbook.
- Dependencies on managed workload identity providers if applicable.

### 27.2. Avoid Sharing a ServiceAccount Namespace-Wide Unnecessarily

Workloads with different API needs deserve separate identities and RBAC. Sharing one ServiceAccount across all Pods in a namespace complicates auditing and widens the blast radius of any token leak.

### 27.3. CI/CD Must Not Issue Indefinite Tokens for Automation

For automation, consider OIDC/credential exchange or suitable short-lived TokenRequests rather than storing static long-lived ServiceAccount tokens in secret stores when safer options exist.

However, a CI worker running outside the cluster has different trust/configuration from kubelet-managed Pod projection. It must **refresh its own tokens** per approved protocol and cannot expect kubelet to refresh files on a CI runner.

---

## 28. Self-Assessment Questions and Answers

**1. What is a ServiceAccount?**  
An API resource providing workload identity in Kubernetes, typically scoped to a namespace.

**2. Does a valid token imply permission to read Secrets?**  
No. Authentication and RBAC authorization are two distinct steps.

**3. What format does a ServiceAccount identity take?**  
Typically `system:serviceaccount:<namespace>:<serviceaccount-name>`.

**4. Is a JWT encrypted simply because it uses Base64URL?**  
No. JWT payloads can be decoded; signatures do not keep contents secret.

**5. Which claims check token validity periods?**  
`exp`, `nbf`, `iat` (when present), alongside clock skew and policy.

**6. What is `aud` for?**  
Specifying the intended relying party/audience expected to accept the token.

**7. Does `audience` grant Kubernetes `get pods` permission?**  
No. Permissions must be granted separately by authorizers/RBAC.

**8. Is a token meant for an inventory API automatically valid for kube-apiserver?**  
No, unless the API server's audience configuration explicitly accepts that value, which is generally inadvisable.

**9. Does a token with two audiences have separate TTLs per audience?**  
No. A JWT has one shared set of time claims.

**10. Why are per-audience tokens usually better than one multi-audience token?**  
They limit which relying parties accept each credential and make distribution and TTL management independent.

**11. How do legacy Secret-based SA tokens differ from modern projected tokens?**  
Legacy tokens are typically long-lived; projected tokens are time-bound/object-bound with kubelet-managed refresh.

**12. Does `kubectl create token` create a permanent Secret?**  
Not under TokenRequest semantics; it requests a time-bound token rather than creating a long-lived Secret.

**13. Does `expirationSeconds: 3600` guarantee a TTL of exactly 3600 seconds?**  
No. The API server may return a different actual expiration depending on configuration/version.

**14. What happens if `automountServiceAccountToken: false` is set, yet the Pod declares a `serviceAccountToken` projected volume?**  
The explicit token projection is still mounted per manifest if supported by the platform.

**15. How do you completely eliminate unneeded tokens?**  
Disable automatic mounting and declare no explicit projected token volumes.

**16. Does `readOnly: true` stop a container from reading a token and sending it out?**  
No. It prevents writing via the mount, not reading/exfiltration.

**17. If an app caches the token from startup, does kubelet refreshing the file update the memory cache?**  
No. The app must reopen/refresh its credentials.

**18. Why avoid `subPath` file mounts for tokens needing rotation?**  
`subPath` file mounts may not receive projected volume updates.

**19. How does a Pod-bound token relate to Pod UID?**  
Tokens can bind to the Pod's UID so a recreated Pod with the same name does not inherit the old token.

**20. Does deleting a Pod cause all external offline verifiers to reject the JWT immediately?**  
No. Offline signature/exp checks do not verify whether the bound object still exists.

**21. How does TokenReview differ from decoding a JWT?**  
TokenReview uses Kubernetes authenticators to verify the token; decoding merely inspects the payload without signature checks.

**22. Which field should a relying service send in TokenReview to check the right audience?**  
`spec.audiences` containing the service's own expected audience.

**23. Is `status.authenticated=true` sufficient to grant app admin permissions?**  
No. The service must still perform authorization by subject/action/resource.

**24. What must an offline JWT verifier check at minimum?**  
Trusted issuer, signature/key/algorithm, audience, expiration/not-before, subject, and relevant policies.

**25. How does offline JWT verification differ from TokenReview on bound-object liveness?**  
Offline does not check whether the Pod/SA still exists; TokenReview can perform server-side liveness checks.

**26. What does `401 Unauthorized` typically suggest?**  
Issues with token/issuer/audience/time/credential transport or endpoint authentication.

**27. What does `403 Forbidden` typically suggest?**  
Denied authorization in RBAC or app authorization, after confirming which endpoint/layer returned the code.

**28. Does `kubectl auth can-i --as=...` test whether a real token is still unexpired?**  
No. It checks authorization under an impersonated identity and requires caller impersonation rights.

**29. Why never use `curl -k` when presenting bearer tokens?**  
It skips TLS server verification, risking sending the token to a spoofed endpoint.

**30. During a TokenRequest API outage, is disabling `exp` validation the right fix?**  
No. Restore control plane/refresh, retry safely, and handle degraded modes.

**31. Can each container in the same Pod use a separate ServiceAccount?**  
`spec.serviceAccountName` is Pod-scoped; separate Kubernetes identities generally require separate Pods/ServiceAccounts.

**32. Why avoid logging raw tokens even when TTL is just 10 minutes?**  
During those 10 minutes, anyone accessing the logs can replay the token against accepting relying parties.

**33. When cloud STS issues new credentials, does Kubernetes RBAC change too?**  
No. Cloud permissions and Kubernetes RBAC belong to separate authorization systems.

**34. Does a Pod need `get secrets` permission to use projected SA tokens?**  
No. Kubelet/TokenRequest manages projections; Pods do not need permission to read Secrets to receive their own token.

**35. A token file is present yet the app gets a TLS error; what should you check first?**  
CA/server certificate/hostname/network; authentication has probably not occurred yet.

**36. Can a short TTL make an overly broad RoleBinding safe enough?**  
No. Short TTL limits the window, yet broad RBAC still allows severe damage while the token remains valid.

---

## 29. Production Checklist: Issuance, Projection, Rotation, and Verification

### 29.1. Before Allowing a Pod to Use a Token

| Item | Check |
| --- | --- |
| **Need** | Does the Pod genuinely require a Kubernetes API or external identity token? |
| **ServiceAccount** | Dedicated ServiceAccount, right namespace and owner? |
| **RBAC** | Exact verbs/resources/namespaces/resourceNames; no cluster-admin? |
| **Automount** | Default mount disabled if unneeded, or explicit mounts intentional? |
| **Container scope** | Token mounted strictly in containers needing credentials? |
| **Audience** | Matches relying party expected audience, not overly broad? |
| **TTL** | Requested duration balances security/availability; actual `exp` inspected when needed? |
| **Binding** | Pod/ServiceAccount UID and revocation expectations understood? |
| **Projected path** | Full directory mount, never mounting token file via `subPath` for hot-rotation? |
| **File access** | Non-root UID/GID/mode/FSGroup readable without opening permissions recklessly? |
| **TLS** | HTTPS server verification/CA/SNI/hostname accurate? |
| **Consumer** | Reopens file/refreshes credentials, bounded retries on 401? |
| **TokenReview** | Relying service sends `audiences` and checks `authenticated`/subject? |
| **JWKS** | Pinned issuer, trusted keys, strict algorithms, rotation, bound-object gap understood? |
| **External authorization** | External service enforces subject-to-permission policy? |
| **Observability** | 401/403/token refresh/TokenReview errors monitored? |
| **Privacy** | No raw tokens in logs, Git, CI artifacts, or crash dumps? |
| **Incident** | Leak/revoke/replacement runbook and ownership clearly defined? |

### 29.2. After Applying the Pod

```text
1. Pod Ready and ServiceAccountName accurate
2. Explicit projected volume/volumeMount attached to right target container
3. Verify token file exists and is readable without printing raw token
4. Inspect iss/sub/aud/exp in lab without treating decode as verification
5. Test HTTPS API with right CA/host, separating 401 from 403
6. Test narrow RoleBinding if workload truly needs that operation
7. Ensure app refreshes tokens and avoids subPath file mounts
8. Observe stable Pod UID across test token rotation
9. Monitor TokenReview/JWKS trust and error handling
10. Document RBAC/audience/TTL/owner and clean up lab credentials
```

### 29.3. Signals to Alert On

- Unusual spikes in 401s near TTL boundaries.
- Spikes in 403s following RBAC/RoleBinding changes.
- Rising TokenReview latency/errors or rate limits.
- Kubelet TokenRequest/volume projection errors.
- Pod mounts hitting `FailedMount` on token sources.
- Relying service issuer/JWKS signature validation failures.
- Clock skew/time sync errors causing `not yet valid` or expired tokens.
- Failures during API server/ServiceAccount signing key rotations.
- Workloads still running unmanaged legacy long-lived tokens.
- Anomalous Secret/API resource reads per ServiceAccount audit identity.
- Unexpected token use from non-compliant network paths.
- External broker/federation rejections right after namespace/SA renames.

### 29.4. What Never to Do During Incidents

- Never enable `--insecure` or skip JWT signature verification.
- Never drop `aud` validation just to silence a 401 quickly.
- Never extend token TTLs to days just because an app caches improperly.
- Never print bearer tokens into `kubectl logs`, CI, tickets, or chat.
- Never grant `cluster-admin` to bypass 403s.
- Never mass-delete CNIs/issuers/ServiceAccounts without knowing blast radius.
- Never assume Pod deletion instantly revokes tokens across offline relying parties.
- Never fall back to legacy Secret tokens without security review.

---

## 30. Lab Cleanup, Conclusion, and References

### 30.1. Verify Namespace and Resource Ownership

```bash
kubectl config current-context

kubectl -n token-projection-lab get pod token-audience-demo

kubectl -n token-projection-lab get serviceaccount workload-reader

kubectl -n token-projection-lab get roles,rolebindings

kubectl -n token-projection-lab get configmaps
```

If you deleted the Pod in Section 15's lab without re-applying, `NotFound` may be normal. Do not delete unrelated resources just to match examples.

### 30.2. Delete Lesson Objects in Safe Order

If you created the optional RoleBinding/Role:

```bash
kubectl -n token-projection-lab delete rolebinding \
  token-lab-read-one-pod --ignore-not-found

kubectl -n token-projection-lab delete role \
  token-lab-read-one-pod --ignore-not-found
```

Delete the lab Pod and ServiceAccount:

```bash
kubectl -n token-projection-lab delete pod token-audience-demo \
  --ignore-not-found

kubectl -n token-projection-lab delete serviceaccount workload-reader \
  --ignore-not-found
```

Only if namespace `token-projection-lab` **was created solely by you and holds no one else's data/resources**:

```bash
kubectl delete namespace token-projection-lab
```

Never delete a shared Namespace. `kubectl get all` does not show every resource type; Secrets, PVCs, and policy objects may remain.

### 30.3. Cleanup Does Not Mean All Token Copies Have Vanished

When deleting the lab Pod/ServiceAccount, kube-apiserver validation can invalidate bound tokens per its semantics, yet:

- Raw tokens copied into external logs/files still remain there.
- Offline verifiers not checking Pod liveness can continue accepting JWTs up to `exp`.
- CI artifacts or process memory may still hold credentials if TokenRequest was invoked manually.
- Security incidents require handling leaked copies separately, not just deleting Kubernetes resources.

### 30.4. One-Page Summary

| Concept | Takeaway |
| --- | --- |
| ServiceAccount | Workload identity, typically namespaced |
| Authentication | Verifying credentials, issuer/audience/exp/binding |
| Authorization/RBAC | Deciding what an authenticated subject may do |
| TokenRequest | API issuing tokens with requested lifetime/audience/binding |
| JWT claims | `iss`, `sub`, `aud`, `exp`, `nbf`, and metadata |
| JWT decode | Inspecting contents; **does not** verify validity |
| Audience | Intended recipient expected to accept the token; not an API permission |
| `expirationSeconds` | Requested lifetime; actual expiry issued by API server |
| Pod-bound token | Linked to Pod/SA UID; server can check object liveness |
| Projected token | File mounted/rotated by kubelet, not a static legacy Secret |
| `automountServiceAccountToken` | Controls automatic mounting; does not block explicit projection |
| `serviceAccountToken.path` | Relative path inside the projected volume |
| `volumeMounts.mountPath` | Directory path inside the container |
| `subPath` for token file | Can block updates; avoid using |
| Token rotation | Kubelet updates the file; client must reopen/refresh |
| TokenReview | Kubernetes verifies tokens and audiences via review API |
| Offline JWKS | Verifies crypto/claims; **does not** automatically check Pod binding liveness |
| `401` | Focus on authn/token/CA/issuer/audience/time |
| `403` | Focus on authorizer/RBAC/business permissions |
| Least privilege | Mount only where needed; minimal resource permissions |
| Incident | TTL/aud/Pod binding provide defense in depth, not a substitute for revocation/risk response |

### 30.5. Design Decision Flow for ServiceAccount Tokens

```text
1. Does the workload genuinely need a credential?
   ├── No  → automount=false, no explicit token projection
   └── Yes → create dedicated ServiceAccount and matching RBAC

2. Who receives the credential?
   ├── Kubernetes API         → API server audience, trusted CA, RBAC
   └── External relying party → dedicated audience, TokenReview/JWKS, and app authz

3. How is the token issued?
   ├── Pod workload    → projected serviceAccountToken, kubelet rotation
   └── Outside Pod/CLI → short-lived TokenRequest, client handles refresh

4. How long does the token live and is it bound?
   → expiration, Pod/SA UID, verifier liveness policy

5. Does the app adopt new tokens when the file updates?
   → full projected directory mount, reopen file, avoid subPath

6. Are channels and secrets protected?
   → HTTPS, CA, no token logs, container scope, RBAC, audit

7. What does operations monitor?
   → 401/403s, TokenReview errors, issuer/JWKS, kubelet rotation,
     compromised credential response
```

### 30.6. Conclusion

**Time-bound tokens** limit the window during which an exposed bearer credential stays useful. **Projected ServiceAccount tokens** let kubelet issue and refresh file-mounted tokens tied to a Pod's lifecycle without apps storing long-lived Secret tokens. **Audience** scopes a credential to a specific relying party: a token meant for the Kubernetes API should not automatically work on an inventory service, and an inventory token does not become a Kubernetes API credential.

Those three attributes are strictly **authentication controls**. Workloads still require **least-privilege RBAC**, HTTPS with proper certificates, app-level authorization, and safe logging. When tokens rotate, apps must **re-read the file**, avoiding `subPath` file mounts or indefinite in-memory caching. If a relying service verifies JWTs offline, remember that a valid signature and `exp` **do not prove the bound Pod still exists**; use TokenReview/bound-object validation when security policy demands object-tied revocation.

The ultimate goal is not "the Pod has a token file," but: **the right ServiceAccount, the right audience, the right lifetime/binding, verification by the right recipient, exact action permissions, and safe rotation without leaking credentials**.

### References

- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Workload identity and ServiceAccount mechanisms.
- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) — `serviceAccountName`, automount, TokenRequest, and projected tokens.
- [Kubernetes — Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/) — `serviceAccountToken`, `audience`, `expirationSeconds`, `path`, rotation, and volume sources.
- [Kubernetes — ServiceAccount Token Secrets](https://kubernetes.io/docs/concepts/configuration/secret/#serviceaccount-token-secrets) — Legacy token Secrets and risks.
- [Kubernetes — ServiceAccount Administration](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/) — Token lifecycle, controller, TokenRequest, and security practices.
- [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) — ServiceAccount JWTs, issuer/audiences, and authentication pipeline.
- [Kubernetes API — TokenRequest](https://kubernetes.io/docs/reference/kubernetes-api/authentication-resources/token-request-v1/) — `TokenRequest.spec` schema, audiences/binding/expiration.
- [Kubernetes API — TokenReview](https://kubernetes.io/docs/reference/kubernetes-api/authentication-resources/token-review-v1/) — TokenReview request, result, and audience semantics.
- [Kubernetes — ServiceAccount Issuer Discovery](https://kubernetes.io/docs/reference/access-authn-authz/service-account-issuer-discovery/) — OIDC discovery and JWKS.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles, RoleBindings, and least privilege.
- [kubectl create token](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_token/) — CLI TokenRequest, duration/audience/binding flags.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — Pod/container filesystem permissions and FSGroup.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Application secrets and guidance to avoid credential leaks.
- [Kubernetes — Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit logging and access control.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519) — JWT claims (`iss`, `sub`, `aud`, `exp`, `nbf`).
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725) — Secure JWT validation, algorithm/key/issuer/audience checks.
