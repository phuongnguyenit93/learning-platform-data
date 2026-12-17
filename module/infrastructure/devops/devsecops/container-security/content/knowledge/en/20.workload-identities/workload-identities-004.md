# Projected Tokens, Audience, and Token Lifetime

## 1. The Problem: A Pod Has an Identity, Where Is the Token Trusted?

An event-processing application running in Kubernetes needs to call the Kubernetes API to read a ConfigMap while simultaneously using its workload identity to obtain short-lived credentials from an external secrets store. The operations team notices both flows use a JWT string called a "ServiceAccount token" and proposes mounting the same token for every application with a multi-year lifetime to avoid expiration errors.

That proposal overlooks three critical boundaries:

- **Identity:** Which ServiceAccount, in which namespace, bound to which Pod or object does the token represent?
- **Audience:** For *which recipient* was the token issued? A token issued for service A should not be accepted by service B by default.
- **Lifetime:** Until when is the token valid, how does kubelet re-issue it, and does the application actually read the rotated token?

If a Pod is compromised, a token can be read from a volume or memory. If an external service verifies the JWT signature while skipping `aud` validation, a token issued for the Kubernetes API can be replayed maliciously against that external service. If an app caches the old token in RAM, kubelet updating the file on disk does not make the stale token valid again.

This lesson belongs to the **Workload Identities** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module: building container security thinking across build, distribution, and workload runtime, integrating image hardening, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. The focus is designing **projected ServiceAccount tokens with the right audience, lifetime, and permissions**, rather than simply "mounting a token and calling it done."

> **Core Message:** A projected token is a *conditional credential*—governed by issuer, subject, audience, lifetime, object binding, and authentication/authorization policies. A validly signed token does not mean every API may accept it or that the workload itself is trustworthy.

### 1.1. Learning Objectives

Upon completing this lesson, you can:

1. Distinguish Kubernetes ServiceAccount identity, projected tokens, legacy Secret-based tokens, and TokenRequest.
2. Explain key JWT claims: `iss`, `sub`, `aud`, `iat`, `nbf`, `exp`, and ServiceAccount/Pod-related claims.
3. Design specific audiences for the Kubernetes API and external systems rather than treating tokens as shared passwords.
4. Understand how requested TTL differs from issued TTL, expiration differs from revocation, and **token file rotation** differs from **application credential reload**.
5. Read and analyze PodSpecs containing `serviceAccountToken` projections, `expirationSeconds`, and `audience` without exposing real JWTs.
6. Compare offline verification via OIDC/JWKS against online `TokenReview` and the limitations of each method.
7. Combine least-privilege RBAC, Pod Security, NetworkPolicy, Workload Identity Federation, and secrets management.
8. Execute safe labs using synthetic payloads, sample Kubernetes configs, symlink rotation mocks, and `401`/`403`/`expired` error triage.
9. Design runbooks and evidence checks when tokens leak, audiences change, or revocation/rotation fails.

## 2. Workload Identity Is Not Just a Token String

### 2.1. Kubernetes ServiceAccount

A ServiceAccount (SA) is a namespaced API object representing an identity used by a workload when communicating with the Kubernetes API or systems trusting Kubernetes tokens. A Pod specifies `spec.serviceAccountName`; if omitted, depending on namespace and admission defaults, the Pod may use the `default` ServiceAccount.

The identity name typically follows:

~~~text
system:serviceaccount:<namespace>:<serviceaccount-name>
~~~

For example, `system:serviceaccount:training:metrics-reader` is an **identity**, not proof that this identity has permission to `get secrets`. Permissions are **authorization** decisions governed by RBAC, admission, and additional policies.

### 2.2. Three Distinct Layers

| Layer | Answers the question | Example |
|---|---|---|
| Workload identity | Who is making the request? | ServiceAccount in a namespace |
| Credential | What proof is presented? | JWT issued via TokenRequest/projection |
| Authorization | After authentication, what is allowed? | RBAC `get configmaps`, Vault/cloud policy |

Never equate successful authentication with access rights. A token with the right `aud` whose identity lacks RBAC permission still receives `403 Forbidden`.

### 2.3. A ServiceAccount Is Not a Human User

An SA suits applications, controllers, or jobs. It does not replace human/employee authentication, should not be shared across workloads with differing risk profiles, and should never be granted `cluster-admin` just to "make testing work."

### 2.4. The `default` SA Requires Review

Applications not needing to call the Kubernetes API should use `automountServiceAccountToken: false` to avoid automatically mounting the default API token. When a token is genuinely needed for a dedicated service, **explicitly project** a token with the proper audience instead of enabling blanket access across all containers.

## 3. TokenRequest and Projected ServiceAccount Tokens

### 3.1. Issuance Flow

~~~mermaid
flowchart TD
  P["Pod serviceAccountName"] --> K["kubelet on node"]
  K --> R["TokenRequest to kube-apiserver"]
  R --> SIGN["API server mints JWT with aud/exp and binding"]
  SIGN --> V["Projected volume via kubelet"]
  V --> APP["App reads token path"]
  APP --> RP["Relying party: Kubernetes API or external service"]
  RP --> VER["Verify issuer, signature, audience, time, identity, authorization"]
  K -. "Refresh before expiry per version behavior" .-> R
~~~

Kubelet can request short-lived tokens via the **TokenRequest API** for projected volumes, placing the token into containers through a volume mount. Tokens are tied to a ServiceAccount and can carry an **object binding** such as the Pod. TokenRequest can also be invoked directly by authorized principals, e.g., via CLI `kubectl create token` in an authorized environment.

### 3.2. Volume Projection Format

~~~yaml
volumes:
  - name: identity-token
    projected:
      sources:
        - serviceAccountToken:
            path: token
            audience: "https://vault.example.invalid"
            expirationSeconds: 3600
~~~

`path` is the relative filename inside the projected volume. `audience` is the audience the relying party must require and verify. `expirationSeconds` is the **requested** TTL, not a guarantee the API server will always grant that exact number of seconds. Use a meaningful audience matching the real verifier; `example.invalid` is illustrative only, not a reachable service.

### 3.3. Distinguishing the Default API Token from Custom Token Projections

On many modern Kubernetes versions, Pods automatically receive a projected token for the Kubernetes API at the standard path:

~~~text
/var/run/secrets/kubernetes.io/serviceaccount/token
~~~

The path and auto-injection depend on SA/Pod/admission settings. This automatic token is primarily intended for the **Kubernetes API audience** as configured on the cluster. Do not send it to an external web service and ask that service to skip audience validation.

### 3.4. Legacy ServiceAccount Token Secrets

Older deployments may use long-lived tokens stored in Secrets of type `kubernetes.io/service-account-token`. In modern Kubernetes versions, default behavior moved toward **TokenRequest/projection with TTLs and object binding**, though legacy tokens or manually created Secrets can still exist.

Never assume "all tokens in the cluster are short-lived." Inventory token sources, their `aud`/TTL/bindings, and any legacy Secret-based credentials needing revocation or migration.

## 4. JWT Claims: Read to Understand, Never Treat Decoding as Verification

### 4.1. JWT Structure

A compact JWT typically has three Base64URL segments:

~~~text
<header>.<payload>.<signature>
~~~

**Decoding the payload does not verify the signature.** Anyone can craft JSON claiming arbitrary `iss`, `sub`, and `aud`. Only a verifier configured with proper trust may decide whether to accept a token.

### 4.2. Claims to Understand

| Claim | Meaning | Required check |
|---|---|---|
| `iss` | Token issuer | Match exact trusted issuer; never trust arbitrary token-supplied URLs |
| `sub` | Subject, typically SA username | Constrain namespace/SA per policy |
| `aud` | Intended relying party | Require exact expected audience to prevent confused deputy |
| `exp` | Expiration timestamp (Unix seconds) | Reject expired tokens |
| `nbf` | Not-before timestamp (if present) | Reject premature tokens; allow bounded clock skew |
| `iat` | Issued-at timestamp (if present) | Check lifecycle and age limits per policy |
| `jti` | Token ID (if issued) | Not by itself a revocation/replay protection mechanism |
| Kubernetes-specific claims | ServiceAccount/Pod/Node binding metadata by version | Parse supported schema, verify context via trusted source |

The `aud` claim may be a string or array depending on issuer/library; verifiers must handle all valid formats per standard and policy.

### 4.3. **Fake** Payload for Learning

~~~json
{
  "iss": "https://issuer.example.invalid/cluster-training",
  "sub": "system:serviceaccount:training:billing-reader",
  "aud": ["https://vault.example.invalid"],
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800003600,
  "kubernetes.io": {
    "namespace": "training",
    "serviceaccount": {"name": "billing-reader", "uid": "SA-UID-PLACEHOLDER"},
    "pod": {"name": "billing-api-abc", "uid": "POD-UID-PLACEHOLDER"}
  }
}
~~~

These values are a **JSON fixture**, not a Kubernetes-issued JWT, and lack a signature. Real Kubernetes claims may vary by distribution/version and token binding. Never put these fake UIDs into production policies.

### 4.4. Never Rely on Self-Asserted Client Claims

For instance, a backend accepting an unauthenticated HTTP header `X-ServiceAccount: billing-reader` and returning secrets is not workload identity. Client-supplied headers are untrusted, whereas claims validated via JWT verification or TokenReview are attested by a trusted issuer. Even with a valid token, the application must still enforce its own **purpose-specific authorization**.

## 5. Audience: Restricting *Where* a Token May Be Used

### 5.1. Relying Party Concept

A JWT is issued with a specific `aud` meant for a matching verifier. Example:

~~~text
Pod billing-api:
  token A → aud = Kubernetes API audience (to call kube-apiserver)
  token B → aud = https://vault.example.invalid (to call Vault-like service)
~~~

**Two audiences do not equal two RBAC permissions.** Each relying party must authenticate the token independently and apply its own authorization policy.

### 5.2. Confused Deputy and Wrong-Target Token Replay

If a Vault-like backend accepts any token with a Kubernetes issuer and valid signature while **skipping `aud` verification**, it will accept tokens minted for the Kubernetes API. An attacker capturing a token in another context can replay it against that backend.

Mitigation: the verifier validates **issuer, signature, expected audience, timestamps, SA identity/binding, and authorization**. A namespace/SA allowlist does not replace audience checking.

### 5.3. Single vs. Multiple Audiences

The TokenRequest API accepts a list of audiences, whereas the projected volume field `serviceAccountToken.audience` is a **single string** for that projection source. When two distinct services are needed, generally issue **two projected token files**, one per relying party, rather than minting a broad multi-audience token.

A multi-audience token succeeds whenever a verifier finds its expected audience, yet it **expands the set of services accepting the same credential**, raising blast radius. Use multiple audiences only when your threat model and issuer/verifier explicitly warrant it.

### 5.4. Audience Is Not a Network Policy

A token with `aud=https://vault.example.invalid` does not prevent a container from contacting other endpoints or exfiltrating the token. Audience helps only when **the receiver enforces the check**. Add network egress restrictions, proper credential handling, TLS, and workload runtime isolation.

### 5.5. API Audience Is Not a Global Constant

The Kubernetes API server configures accepted audiences (e.g., via `--api-audiences` and service-account issuer settings). Default values or audience formats vary across clusters and providers. Never hardcode a sample string across all clusters; platform teams must publish trust policies for `kube-apiserver` and external services.

## 6. Issuer, Signing Keys, and Trust Chains

### 6.1. Who Signs the Token?

The Kubernetes API server is configured to issue ServiceAccount JWTs, sign them with the designated key, and publish or expose verification metadata per cluster capability. An external relying party can:

- Use pre-configured trusted **OIDC discovery/JWKS** to validate JWTs offline.
- Send a **TokenReview** to the Kubernetes API asking the API server to verify the JWT (requires TokenReview permission).

Never take an arbitrary issuer URL directly from an untrusted JWT and fetch/trust whatever public keys that address returns. Issuer/JWKS endpoints must reside in an **independently managed allowlist and trust configuration**.

### 6.2. Issuer Differs from Audience

~~~text
Issuer (iss)  → who issued the credential?
Subject (sub) → which identity does the credential represent?
Audience (aud)→ which relying party is the credential meant for?
Expiry (exp)  → when is the credential no longer valid?
~~~

One valid issuer can mint tokens for many audiences and ServiceAccounts. Trusting an issuer does not mean trusting every subject or audience issued by it.

### 6.3. Distinguishing Signing Key Rotation from Token Rotation

| Change | What happens | Operational requirement |
|---|---|---|
| Projected token refresh | A new JWT with a fresh expiration is placed in the volume | App reopens file / picks up new token |
| ServiceAccount modified/deleted | Identity and associated tokens/bindings may be affected | Revalidate authorization; stop using old tokens |
| Issuer signing key rotation | Newly signed JWTs may use a new key | Refresh JWKS/cache/trust root; overlap keys per policy |
| Relying party policy changes | Audience/subject/issuer no longer allowed | Block acceptance even if JWT has not expired |
| API server issuer changes | New tokens carry a different `iss` | Federation/TokenReview verifiers must update under change control |

Offline verifiers may keep accepting old tokens until TTL expires if the key remains trusted and they lack visibility into SA/Pod deletion; online TokenReview can reflect live Kubernetes object validity at request time.

### 6.4. Multiple Clusters Do Not Imply One Issuer

If two clusters issue under different issuers, backends must configure each issuer/key set explicitly and map each `cluster + namespace + SA` to application permissions. Never allow `sub=system:serviceaccount:training:reader` across **any issuer**, as namespace/SA names can collide across clusters.

If multiple clusters unintentionally share an issuer, evaluate identity collision risks and enforce key/cluster provenance controls. Never treat a bare subject string as a globally unique enterprise ID without issuer/cluster context.

## 7. Token Lifetime: `expirationSeconds`, `exp`, and Clocks

### 7.1. Requested TTL Is Not Guaranteed TTL

Example:

~~~yaml
serviceAccountToken:
  path: token
  audience: "https://vault.example.invalid"
  expirationSeconds: 3600
~~~

`3600` requests roughly a one-hour TTL. The API server may enforce minimum/maximum bounds and its own policy; actual TTL must be read from the **verified** token's `exp` or trusted issuer metadata. In Kubernetes, the TokenRequest expiration minimum is typically **600 seconds** in supported versions, though accepted bounds vary across distributions and admission/API validation rules.

### 7.2. JWT NumericDate

`exp`, `nbf`, and `iat` typically represent seconds since the Unix UTC epoch. Verifiers must compare against the current clock with a bounded clock-skew tolerance. Never use formatted local timezones instead of epoch comparisons.

~~~text
issued at (iat) = T0
not before (nbf) <= now
expiration (exp) > now
~~~

These are only part of the checks. Signature, issuer, audience, subject, and authorization remain mandatory.

### 7.3. Expired Token Does Not Mean Dead Pod

An application may remain running and return `/livez=200` after a token expires while API calls fail with `401 Unauthorized`. Never configure **continuous liveness restarts** as a default reaction to auth failures: if the app caches old tokens in RAM, fix the reload logic; if issuer/audience is wrong, restarting fixes nothing.

### 7.4. Overly Long vs. Overly Short TTLs

| TTL | Advantage | Risk / cost |
|---|---|---|
| Very long | Fewer refreshes | Long stolen-token replay window; slow permission changes with offline verifiers |
| Very short | Shrinks usable window for leaked tokens | Higher TokenRequest/refresh load; risk of clock-skew outages and app cache bugs |
| Appropriately short with rotation | Balances exposure and availability | Requires retries, file reopening, metrics, and testing |

There is no single "optimal" TTL for every service. Choose based on client behavior, TokenReview vs. offline validation, issuer capacity, exfiltration risk, and dependency SLA.

### 7.5. Token Lifetime and Permissions Do Not Share the Same Expiry

Suppose a JWT has 30 minutes left before `exp`, yet RBAC revokes the SA's RoleBinding. The token can still **authenticate** the identity, yet the Kubernetes API denies operations due to changed authorization. External relying parties caching permissions offline behave differently: backend policies need their own TTLs, rechecks, and revocation paths.

## 8. Kubelet Rotation and Application Responsibilities

### 8.1. The File Is Replaced, Not an Immutable String

Kubelet normally replaces projected ServiceAccount token contents before expiration per the running version's refresh logic. Some versions refresh after a large fraction of TTL elapses (often described as around 80%) or at a protective threshold; **do not design around exact second marks** due to scheduling, network, and API server latency.

### 8.2. Two Separate Lifecycles

~~~mermaid
flowchart TD
  K["Kubelet holds token T1"] --> F["Projected token file → T1"]
  F --> A["App reads T1 and caches"]
  K --> R["TokenRequest refreshes T2"]
  R --> W["Volume projection swaps file/symlink → T2"]
  W --> A2{"Does app re-read path?"}
  A2 -->|"Yes"| NEW["App uses T2"]
  A2 -->|"No"| OLD["App keeps sending T1 → expires"]
~~~

**Kubelet updating the file on disk does not update a JWT string already read into an application variable, header, or connection pool.** If the app uses a Kubernetes client library with token reload support, verify the exact library version's behavior; never assume every client reloads automatically.

### 8.3. Safer Token Reading Practices

- Store the **file path** to the token in configuration, never the raw JWT inside an app-initialized environment variable.
- Read the token right before use or cache it with a TTL shorter than `exp` paired with reload logic.
- On `401`, distinguish token expiry/audience/issuer from RBAC denials, attempting **bounded** reload/retry.
- Never write tokens into exceptions, logs, HTTP traces, process arguments, metric labels, crash dumps, or support tickets.
- For high-RPS token usage, use an audited client library with auto-refresh or a short-TTL concurrent-safe cache.
- Enforce TLS to relying parties and never send tokens across redirects leaving the trust domain.

### 8.4. Stale File Descriptors Retain Old Data

Kubernetes projected volumes typically use an **atomic writer** with versioned directories and a `..data` symlink. A process holding an open FD to the old file continues reading the old inode; reopening the **pathname** after projection updates reads the new token.

When implementing reload, do not rely solely on filesystem watch events on the final symlink path: watch behavior depends on inode/rename semantics. Use periodic reopening, library callbacks, or directory watches implemented properly.

### 8.5. `subPath` and Projected Tokens

Volume projections are designed to refresh, yet mounting a single file from a projected source via `subPath` stops updates from propagating as they do with whole-volume mounts in standard Kubernetes behavior. **Never use `subPath` for tokens requiring rotation unless a specific mechanism has been verified**, or accept policy-driven rollouts.

## 9. Token Paths, Symlinks, and Filesystem Permissions

### 9.1. Default Path and Custom Paths

~~~text
Kubernetes API default token (if auto-mounted):
  /var/run/secrets/kubernetes.io/serviceaccount/token

Explicit external-audience projection (example):
  /var/run/secrets/workload/vault-token
~~~

The example path carries no security guarantee simply because it says "vault-token." Security rests on token audience/issuer/binding, filesystem permissions, volume mounts, and the relying-party verifier.

### 9.2. Projected Volumes Contain Valid Symlinks

~~~text
/var/run/secrets/workload/
├── vault-token -> ..data/vault-token
├── ..data -> ..2027_01_01_12_00_00.xxxxx/
└── ..2027_01_01_12_00_00.xxxxx/
    └── vault-token
~~~

This illustrates the atomic projection mechanism, not a layout guaranteed across every CSI/provider. **Do not delete `..data`** or block all symlinks in projected token directories thinking it is path traversal. This area is kubelet-managed, completely different from user-writable upload directories.

### 9.3. UID/GID/Mode and Non-Root

A container running as UID 10001 must have permission to read the token under effective filesystem permissions. `defaultMode`, `runAsUser`, `fsGroup`, and kubelet volume ownership behavior all interact. Never fix `EACCES` using `chmod 777`, `privileged: true`, or mounting host runtime sockets.

### 9.4. Mount Tokens Only Where Genuinely Needed

In Pods with sidecars, **every container receiving the mount** can read that credential if filesystem permissions permit. Specify `volumeMounts` only for containers needing the token and split workloads/Pods when trust boundaries differ. A Pod is not an airtight isolation boundary between its containers; weigh threat models and shared process/volume settings.

## 10. Automatic Mounting vs. Purpose-Built Token Projection

### 10.1. `automountServiceAccountToken`

This field can be set on ServiceAccounts and Pods; Pod settings override ServiceAccount settings. When `false`, Kubernetes skips automatically attaching the default API token under normal auto-mount rules.

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payments-external-client
  namespace: training
automountServiceAccountToken: false
~~~

Setting `false` **does not block all credential paths** (e.g., env secrets, external CSI, or manual projected volumes). Where a clear need exists, a Pod can still declare an **explicit** `serviceAccountToken` projection with a dedicated audience if cluster capability permits, instead of enabling blanket access across all workload identities.

### 10.2. Avoid Default API Tokens When the Kubernetes API Is Unneeded

A static app serving HTML without calling `kube-apiserver` or external credential federation should disable auto-mount and project no tokens. Provisioning a bearer token just because "every Pod gets an SA" enlarges the credential-theft surface.

### 10.3. Do It Right When the Kubernetes API Is Needed

If a workload must read a ConfigMap via the Kubernetes API:

1. Use a dedicated ServiceAccount for the workload.
2. Grant minimal `Role`/`RoleBinding` scoped by namespace/resource/verbs.
3. Use a token for the Kubernetes API audience via managed auto-projection or appropriate explicit projection.
4. Never pass tokens via CLI args or logs.
5. Check both `401` authentication and `403` authorization.

If the workload also calls an external relying party, use a separate projected token with a separate audience at a separate path; never assume the API audience is valid for external services.

## 11. Example Pod Using an External-Audience Projected Token

### 11.1. Explicitly Specified ServiceAccount

~~~yaml
# TEMPLATE: apply only in an authorized lab namespace.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: vault-client
  namespace: training
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: vault-client-demo
  namespace: training
  labels:
    app: vault-client-demo
spec:
  serviceAccountName: vault-client
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/team/token-reader@sha256:VERIFIED_DIGEST
      env:
        - name: WORKLOAD_TOKEN_PATH
          value: /var/run/secrets/workload/vault-token
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
        limits:
          cpu: 200m
          memory: 128Mi
      volumeMounts:
        - name: external-identity
          mountPath: /var/run/secrets/workload
          readOnly: true
  volumes:
    - name: external-identity
      projected:
        defaultMode: 0440
        sources:
          - serviceAccountToken:
              path: vault-token
              audience: "https://vault.example.invalid"
              expirationSeconds: 3600
~~~

**Do not run verbatim:** `VERIFIED_DIGEST` is a placeholder, `example.invalid` does not exist, and ServiceAccount/namespace/secret policies and admission must be verified. `defaultMode: 0440` is **octal YAML** (equivalent to decimal 288 in JSON); effective mode/ownership depends on kubelet/`securityContext` and should be verified in a lab cluster.

### 11.2. Why Does a Token Still Exist When Auto-Mount Is `false`?

Because the Pod **declares an explicit projection** for an external audience. `automountServiceAccountToken: false` prevents only standard automatic attachment of the default token; it does not forbid every TokenRequest projection. Verify whether cluster policy permits manual projections.

### 11.3. Why Not Put the JWT in `env.value`?

Environment values containing raw tokens can persist in PodSpecs, crash dumps, traces, or diagnostic commands, and do not auto-refresh when kubelet updates the file. This pattern puts only the **file path** in the environment variable; the app reads the token from the volume and never prints its contents.

### 11.4. What Can This Pod's Token Do?

If the external verifier trusts the issuer/audience and authorizes `sub=system:serviceaccount:training:vault-client`, the token can request short-lived credentials. **It does not automatically allow reading Kubernetes Secrets, writing ConfigMaps, or controlling Pods.**

## 12. Example: Two Audiences for Two Different Clients

### 12.1. Mount Only Within Actual Needed Scope

Suppose a workload must call both the Kubernetes API and an external service. Two projected sources can be defined:

~~~yaml
# PSEUDO-FRAGMENT: API_AUDIENCE must be supplied by Platform.
volumes:
  - name: k8s-api-token
    projected:
      sources:
        - serviceAccountToken:
            path: token
            audience: "API_AUDIENCE_FROM_CLUSTER_POLICY"
            expirationSeconds: 3600
  - name: vault-token
    projected:
      sources:
        - serviceAccountToken:
            path: token
            audience: "https://vault.example.invalid"
            expirationSeconds: 1800
~~~

Each source can mount into the **specific container needing it** at a distinct path. This is a review fragment, not a complete PodSpec. Never treat `API_AUDIENCE_FROM_CLUSTER_POLICY` as a real value, and never assume external services accept the Kubernetes API token.

### 12.2. Separate Read Access by Container

If a sidecar only calls the external Vault-like service, mount `vault-token` only in the sidecar; if the main app only calls the Kubernetes API, mount `k8s-api-token` only in the main app. However, **ServiceAccount identity is Pod-scoped**, so containers still share the same SA; if two components need distinct Kubernetes RBAC permissions, split them into separate Pods/workloads with separate ServiceAccounts.

### 12.3. Sharing One Token Across Services Increases Risk

Never drop a single raw token into a shared `emptyDir` for any container to read and send to arbitrary endpoints. Minimize token exposure, use distinct audiences/paths, and govern mounts; never use public Ingress or log collectors as credential distribution channels.

### 12.4. Preventing Audience Misconfiguration

Design tests verifying:

- API token carries the expected API audience (per cluster config).
- External token carries the expected external audience.
- External verifier **rejects** the API-audience token, even with a valid signature.
- API server rejects the external token unless that audience is explicitly configured as an API audience.
- Tokens on both sides still satisfy subject/namespace/SA policies and specific permissions.

## 13. Kubernetes RBAC: AuthN Can PASS While AuthZ Still FAILS

### 13.1. Role for One Specific ConfigMap

~~~yaml
# TEMPLATE ONLY for understanding RBAC; review by namespace and use case.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-approved-config
  namespace: training
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["runtime-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-config-reader
  namespace: training
subjects:
  - kind: ServiceAccount
    name: metrics-reader
    namespace: training
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-approved-config
~~~

Do not infer this RoleBinding applies to SA `vault-client` from Section 11; it targets `metrics-reader`. You can adjust the subject to match your actual workload, yet **never grant `secrets` read permission** just to bypass a `403`.

### 13.2. `get` Differs from `list` and `watch`

`resourceNames` and `get` restrict access to the named resource. `list`/`watch` behave differently with `resourceNames` and field selectors, so never swap `get` for `list` merely to simplify client code when unnecessary.

### 13.3. AuthN/AuthZ Matrix

| Token and request | Authentication | Authorization | Typical response |
|---|---|---|---|
| Wrong signature/issuer | FAIL | Not reached | 401 |
| Wrong audience | FAIL | Not reached | 401 |
| Past `exp` | FAIL | Not reached | 401 |
| Valid token, SA lacks `get configmaps` | PASS | FAIL | 403 |
| Valid token, RoleBinding matches resource/verb | PASS | PASS | Request may succeed |
| Valid token, ConfigMap does not exist | PASS | May PASS | 404 or corresponding status |

HTTP status codes are only initial signals; reverse proxies, admission webhooks, and backends can return different responses. Inspect **redacted** API audits, auth results, and error bodies to identify root causes.

### 13.4. Avoid a Catch-All `default` ServiceAccount

Create dedicated SAs per workload with clear owners instead of sharing one across apps with differing RBAC needs. If an attacker steals one app's token, the blast radius of its SA permissions is far narrower than a shared SA holding namespace-admin privileges.

## 14. TokenReview: Asking Kubernetes to Verify Credentials

### 14.1. When Is It Used?

An out-of-cluster service or service-mesh auth component can submit a workload's JWT to the Kubernetes TokenReview API, asking `kube-apiserver` to validate the token for **the audience that service serves**. This helps when a relying party needs live API-server verification of ServiceAccount/Pod binding rather than relying solely on offline signature checks.

### 14.2. TokenReview Request

~~~yaml
# SCHEMA SAMPLE ONLY: never put real JWTs into Git/tickets/logs.
apiVersion: authentication.k8s.io/v1
kind: TokenReview
spec:
  token: "REDACTED_JWT_NOT_REAL"
  audiences:
    - "https://vault.example.invalid"
~~~

In real services, credentials must travel over protected TLS channels with request-body logging disabled. `spec.audiences` must match the **relying party** performing verification, never left blank out of convenience when an external audience is required.

### 14.3. A Valid TokenReview Result

~~~yaml
# Descriptive fixture, not live cluster output.
status:
  authenticated: true
  audiences:
    - "https://vault.example.invalid"
  user:
    username: "system:serviceaccount:training:vault-client"
    uid: "SA-UID-PLACEHOLDER"
    groups:
      - "system:serviceaccounts"
      - "system:serviceaccounts:training"
      - "system:authenticated"
~~~

The relying party must check `authenticated=true`, **verified audience**, allowlisted identity, and its own authorization. Never conclude from `authenticated=true` that the ServiceAccount may read any secret. Actual `status.audiences`/`status.user.extra` fields vary across tokens, clusters, and versions.

### 14.4. Who Is Permitted to Call TokenReview?

TokenReview is a Kubernetes API resource requiring appropriate permission, typically `create` on `tokenreviews.authentication.k8s.io`. Grant this permission strictly to the **verifier service**, not to every workload client merely to dodge `403` errors.

~~~yaml
# TEMPLATE: Sensitive ClusterRole; only platform owners may evaluate
# and bind it to a specific verifier identity.
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: external-tokenreview-verifier
rules:
  - apiGroups: ["authentication.k8s.io"]
    resources: ["tokenreviews"]
    verbs: ["create"]
~~~

Because the TokenReview API is **cluster-scoped**, permission bindings must match a cluster-scoped resource (typically ClusterRoleBinding) and target only the approved verifier principal. Never create wildcard bindings or grant `cluster-admin`.

### 14.5. TokenReview Also Has Trade-offs

- The API server or network path can fail or become overloaded.
- Every check adds latency/cost; caching needs short TTLs and clear revocation semantics.
- Relying parties need their own credentials to call the API server, which must not leak.
- Verifiers serving multiple clusters must know **which cluster** they are validating against.
- `authenticated` from the API server does not replace Vault-like service authorization.
- Never return raw JWTs in responses or access logs when a token is invalid.

A dangerous fallback is "allow by default if TokenReview fails to respond." Implement fail-safe behavior, controlled circuit breakers, and an operational recovery plan.

## 15. Offline Verification Using OIDC/JWKS

### 15.1. Verification Flow

~~~mermaid
flowchart TD
  B["Backend receives JWT from workload"] --> ISS["Expected issuer allowlist"]
  ISS --> KEY["Fetch JWKS from trusted issuer over TLS"]
  KEY --> SIG["Verify signature with algorithm/key whitelist"]
  SIG --> TIME["exp/nbf/iat and clock skew"]
  TIME --> AUD["aud matches expected relying-party audience"]
  AUD --> SUB["sub and Kubernetes identity restrictions"]
  SUB --> AUTH["Backend authorization and policy"]
  AUTH --> RESP["Grant access / short-lived backend credential"]
~~~

The JWT header `kid` can select the matching key in JWKS. Never let a token dictate an arbitrary `jku`, `x5u`, or `alg` and trust un-allowlisted sources. Prevent `alg=none` and algorithm confusion attacks using audited libraries and explicitly configured expected algorithms.

### 15.2. Mandatory Checks

1. Exact issuer and trusted signing keys, never trusting unverified claims.
2. JWT signature and allowed cryptographic algorithm.
3. Unexpired `exp`, satisfied `nbf`, and `iat`/token-age limits per policy.
4. `aud` contains the **configured** relying-party audience.
5. `sub` matches the SA/namespace/repository/workload allowlist with issuer/cluster binding.
6. If the relying party requires Pod-bound identity, understand binding claims and how validity is confirmed.
7. Backend authorization (secret paths, roles, accounts, TTLs) is never taken blindly from token claims.

### 15.3. Revocation Limitations

An offline verifier checking signatures and claims **may not immediately detect** Pod deletion, SA deletion/recreation, or permission revocation before `exp`. Online TokenReview can reflect live object validity via the Kubernetes API; actual guarantees depend on issuer/server/network/caching and token binding.

Hence short TTLs and bounded cache TTLs are critical if not calling TokenReview on every request.

### 15.4. JWKS Caching and Rotation

When the API server rotates keys, the backend must refresh JWKS from the trusted source. Caching too long causes new tokens to be rejected; caching too briefly increases load and turns issuer blips into login outages. Never "disable signature verification" to work around key-rotation failures.

## 16. Federation: Exchanging Kubernetes Tokens for External Credentials

### 16.1. Pattern

~~~mermaid
flowchart LR
  POD["Pod / KSA"] --> TOK["Projected JWT with external audience"]
  TOK --> EXT["External STS/Vault-like verifier"]
  EXT --> TR["Issuer/JWKS or TokenReview"]
  TR --> MAP["Map issuer + SA + namespace → backend role"]
  MAP --> SHORT["Short-lived scoped backend credential"]
  SHORT --> API["Cloud API / secret backend"]
~~~

The advantage is reducing distribution of static cloud API keys in Kubernetes Secrets or Docker images. However, if the backend maps identity broadly, any Pod sharing that SA or an attacker holding a matching-audience token can request credentials under that role mapping.

### 16.2. Choosing a Federation Audience

The audience is usually a specific identifier prescribed by the external STS/Vault/cloud provider. It might not be an HTTP URL; **never invent a hostname** when the provider mandates a fixed value. `https://vault.example.invalid` is purely illustrative.

### 16.3. Federation Trust Policy

Must bind:

- Exact cluster/issuer.
- Exact expected audience.
- ServiceAccount namespace and name; consider UID/object binding where supported.
- Minimal backend role/permissions.
- Maximum TTL of the exchanged credential.
- Egress/protocol/TLS to the token-exchange endpoint.
- Auditing of credential exchanges, including `aud`/`iss`/`sub` failures.

### 16.4. Two Credentials Have Different Lifetimes

A Kubernetes token may expire after one hour, while an STS-issued cloud credential has its own TTL—shorter or longer per provider policy. **Never assume Kubernetes token expiry immediately revokes already-issued cloud credentials.** Evaluate external revocation, caching, and session lifetimes separately.

### 16.5. External Roles Are Not Kubernetes RBAC

A Pod lacking `get secrets` in Kubernetes can still be granted read access to a secret path by a Vault-like backend **if** the federation mapping allows it. These are two independent authorization systems; review both rather than assuming Kubernetes RBAC protects external services.

## 17. Threat Model: Stolen Tokens Can Be Replayed

### 17.1. Common Exposure Vectors

| Exposure source | How it happens | Control |
|---|---|---|
| Reading file in Pod | RCE reads projected token | App hardening, non-root, least permissions, egress controls |
| Env/log/debug output | App prints `Authorization: Bearer ...` | Redaction, logging allowlists, trace scrubbing |
| Sidecar/agent | Shared mount or permitted exec | Minimal mounts, isolated trust domains |
| CI/build artifacts | Script copies token from runtime/runner | Keep runtime tokens out of images/artifacts, secret scanning |
| HostPath/runtime socket | Privileged Pod reads node volumes/containers | Pod Security, seccomp/LSM, block privileged/`hostPath` |
| SSRF/proxy misuse | Token sent to untrusted endpoint | URL allowlists, TLS, redirect/egress restrictions |
| Metrics/crash dumps | Token sits in heap, logs, traces | Dump controls, encryption/retention, scopes |
| API debug web UI | Admin pastes token into ticket | Redacted diagnostics and access reviews |

### 17.2. Audience Narrows Scope, Does Not Negate Credential Theft

If a token is issued for backend A, service B enforcing expected audience properly rejects it. Yet an attacker can still replay the token against **backend A itself** within its validity window unless sender-constrained binding or replay protection exists. TLS does not prevent a holder of a raw stolen token from using it at permitted targets.

### 17.3. TTL Shrinks Exposure Window, Does Not Fix RCE

A 15-minute expiration shrinks replay duration, yet if an attacker retains file-read access inside the Pod, they can harvest each newly rotated token. Patch the application vulnerability, narrow RBAC/backend roles, isolate the workload, and investigate unauthorized activity.

### 17.4. Object Binding and Offline Revocation

Pod-bound tokens can become invalid when the bound object is deleted under Kubernetes rules. However, relying parties verifying **only JWTs offline** may not learn of Pod deletion right away. Never mistake "token carries a Pod UID claim" for an offline verifier knowing live Pod state.

### 17.5. Tokens Are Bearer Credentials

Most ServiceAccount tokens are bearer credentials: anyone presenting a valid token within auth scope can impersonate the identity unless the relying party enforces additional controls. Do not assume tokens are cryptographically bound to the running network/IP/process. Mechanisms like mTLS/DPoP or sender-constrained tokens exist where ecosystems support them, yet **they do not appear automatically** just because a token has `aud`.

## 18. Pod Hardening to Limit Reading and Exfiltrating Tokens

### 18.1. Runtime Baseline

~~~yaml
# TEMPLATE securityContext; verify image supports non-root/read-only.
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  seccompProfile:
    type: RuntimeDefault
containers:
  - name: app
    image: registry.example.invalid/demo/app@sha256:VERIFIED_DIGEST
    securityContext:
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      capabilities:
        drop: ["ALL"]
~~~

This is a review fragment, not a complete Pod. Add dedicated ServiceAccount, resource budgets, NetworkPolicy/egress policies, admission, image verification, and secrets design.

### 18.2. Read-Only Token Mounts Do Not Prevent Theft

`readOnly: true` prevents the container from writing or modifying the projected token under standard mount semantics, yet any app with read permission can copy the token to stdout, memory, network, or another file. Lower risk by minimizing process privileges, attack surface, egress, and backend roles.

### 18.3. Never Escalate Privileges to Fix TokenRequest Errors

If kubelet fails to mount a projected token or the app receives `EACCES`, never enable `privileged`, `hostNetwork`, or mount the Docker socket as a "fix." Check Pod/ServiceAccount existence, TokenRequest API authorization/config, projected volume path/mode, UID/GID, and node logs per authorized access.

### 18.4. Manage Secrets and Tokens Separately

A projected token can be **exchanged** for short-lived database/cloud credentials; never copy the raw token into image configs, ConfigMaps, or shared PVs. If exchanged credentials must be cached, keep them in memory/secret managers or minimal mounts with bounded retention.

### 18.5. Sidecars Are Not Independent Trust Boundaries

Two containers in the same Pod can share a network namespace, certain volumes, and the ServiceAccount identity. Never treat them as having the isolation of two separate Pods with distinct identities/RBAC. When a sidecar is less trusted than the main app, separate Pods or evaluate an isolation/credential-broker design.

## 19. Availability: Token Expiry and 401 Storms

### 19.1. Failure When an App Caches a Token for Process Lifetime

~~~text
T0:  kubelet writes T1, exp = T0 + ~1h
T1:  app reads T1 once at startup
T2:  kubelet refreshes T2 into projection file
T3:  app keeps sending T1 → API returns 401 when T1 expires
T4:  operator restarts Pod → app reads T2, error temporarily clears
~~~

Restarting temporarily lets the app read the new token, yet the **root cause** is client refresh logic. Never build runbooks instructing hourly mass restarts.

### 19.2. Better Recovery

1. Store the token path rather than a fixed raw token.
2. Reopen the file before requests or cache with a bounded expiry.
3. On `401`, re-read the token once and perform a bounded retry (never an infinite loop).
4. Distinguish `403` authorization failures from `401` invalid-credential failures.
5. If a fresh token still gets `401`, inspect audience/issuer, time drift, and key rotation.
6. Implement circuit breakers to avoid flooding thousands of TokenReviews during backend outages.
7. Monitor issuer/TokenRequest and relying-party latency and availability.

### 19.3. Liveness and Readiness

If an external verifier fails, an app may temporarily mark itself NotReady when unable to serve primary traffic. However, failing liveness checks and restarting on every backend `401`/`503` causes a restart storm. Health contracts must distinguish deadlocked applications from recoverable dependency/auth problems.

### 19.4. Kubelet/TokenRequest Outage

If the API server temporarily cannot mint new tokens, existing tokens continue working **until expiration**; afterward auth fails. Maintain metrics and retry/backoff, yet never raise TTL to multiple years over a transient incident. Evaluate control-plane HA and refresh budgets.

## 20. Diagnosing Incidents Using Layer-Appropriate Signals

### 20.1. Diagnostic Matrix

| Symptom | Possible cause | Evidence to inspect |
|---|---|---|
| Pod lacks token file | Auto-mount disabled, missing explicit projection, or mount error | Effective PodSpec, ServiceAccount, kubelet events |
| `Permission denied` reading file | UID/GID/`fsGroup`/mode/LSM | Ownership metadata and `securityContext` |
| 401 after roughly an hour | App cached old token | `exp`/rotation/reopen behavior, request timestamps |
| 401 immediately from start | Wrong issuer/audience/signature/clock, wrong token file | Expected `aud`/`iss`, verifier trust config, TLS/TokenReview |
| 403 calling API | Identity authenticated but lacks RBAC | Role/RoleBinding, resource/verb, audit |
| 403 from Vault-like backend | Backend policy denies path/role | Backend role mapping, issuer+sub+aud |
| TokenReview `authenticated=false` | Token invalid per API server/audience | Redacted TokenReview `status.error`, audiences |
| Backend fails after key rotation | Stale JWKS cache or wrong trusted keys | Key set/issuer metadata, cache expiry, logs |
| After Pod deletion, offline verifier still accepts JWT | No online object-binding check | Offline validation mode, remaining TTL |
| Token differs between two reads | Normal kubelet rotation | File update timing, `exp` delta; never compare raw tokens in logs |
| Credential leaked in logs | Header/exception/debug leak | Redacted traces, log access, incident evidence |
| Valid `aud` yet backend grants excessive permissions | Wrong authorization mapping | Backend policy, group/subject allowlist |

### 20.2. `401` Triage Plan

1. Are HTTP responses coming from the **intended relying party** over TLS?
2. From which projected path is the token read, and is a stale cached value being used?
3. Do `iss` and the expected issuer match the relying party's policy?
4. Does `aud` contain an audience accepted by the receiver?
5. What are `exp`/`nbf` and clock skew?
6. Is there an issue with JWKS/key rotation or TokenReview availability?
7. Is the ServiceAccount/Pod binding still valid?
8. If authentication PASSES while the action FAILS, is it a `403` from RBAC/backend roles?

Never log raw `Authorization` headers to debug. Instead log request ID, reason code, approved expected audience alias, approved issuer identifier, and token age/expiry bucket (never raw JWTs).

### 20.3. Pod Status Does Not Reflect Token Validity

Pod `Running`, `Ready`, or Docker HEALTHCHECK `healthy` does not guarantee an external relying party still accepts the token. A separate **readiness dependency condition** may be appropriate when the app cannot serve without auth, yet avoid putting network-heavy TokenReview calls inside `livenessProbe` where they trigger restart storms.

### 20.4. Node Events and Cluster Health

If token projection fails, kubelet volume setup or TokenRequest errors may appear. Inspect node pressure, control-plane networking, ServiceAccount existence, and feature/version support. Never alter production `kube-apiserver` signing keys or issuers merely because one Pod reports `401`.

## 21. Audience and Permissions: Design Matrix

### 21.1. Separating Relying Parties

| Workload | Need | Audience | Authority / authorization |
|---|---|---|---|
| Config reader | Read one ConfigMap | Cluster Kubernetes API audience | Namespaced Role/RoleBinding |
| Vault client | Request credentials for specific path | Vault-like backend audience | Backend role bound to issuer+SA |
| Cloud storage uploader | Exchange token for STS credentials | Cloud provider required audience | Cloud IAM trust policy and scoped role |
| Public web frontend | No Kubernetes API/federation needed | Do not mount token | Grant no unnecessary SA credentials |
| Metrics sidecar | Access dedicated metrics | May not need SA token | App-specific authentication or network policy |
| One-off migration Job | Task-scoped resource access | Exact receiver audience | SA/job-scoped RBAC, time-boxed execution |

### 21.2. One ServiceAccount for Every Workload Is an Anti-Pattern

If 50 Deployments share the `default` SA with a broad RoleBinding, an RCE in any Pod inherits those shared permissions. Split SAs by workload/trust domain and scope to shrink blast radius; keep controller SAs with administrative permissions separate from an app SA that only reads one ConfigMap.

### 21.3. Tokens Must Not Cross Unexpected Boundaries

Suppose a token is minted for a Vault-like backend, yet the app sends it on every HTTP request to customer APIs: other receivers' audience policies may reject it, yet the token has been **broadcast** across untrusted destinations. Configure HTTP clients to attach Authorization headers strictly for allowlisted endpoints, forbid cross-origin redirects, and never reuse one session across all domains.

### 21.4. Multi-Cluster Federation

A backend serving clusters A and B must maintain per-issuer/per-cluster trust configs and identity mappings. An SA named `default` or `payments` does not distinguish permissions when namespace/names collide; bind issuer and cluster/account/subject conditions as supported by the provider.

## 22. Controls in CI/CD, GitOps, and Admission

### 22.1. What Policies Should Check

- Workload has a dedicated ServiceAccount rather than unapproved `default`.
- `automountServiceAccountToken: false` for workloads not needing automatic Kubernetes API tokens.
- If projected, `audience` is exact and not wildcard/overly broad.
- Requested TTL lies within standard policy and API server limits.
- Projected tokens mount only into required containers, read-only.
- Raw tokens are never passed via env values, image build args, or command-line arguments.
- Roles/RoleBindings constrain namespace/`resourceNames`/verbs to the exact use case.
- External verifiers configure issuer, audience, subject, backend role, and token cache policy.
- Pod security enforces non-root, dropped capabilities, seccomp/LSM, and no `hostPath`/`privileged` outside exceptions.
- Images are scanned, signer/provenance verified, and deployed by digest.
- Tests cover token refresh, 401 recovery, revocation/binding, and key rotation behavior.

### 22.2. Pseudo-Policy Expressing Intent

~~~yaml
# PSEUDO-POLICY — NOT an apply-ready schema for Kubernetes,
# OPA/Gatekeeper, Kyverno, or Sigstore policy-controller.
workload_identity_policy:
  no_unneeded_default_api_token: true
  require_serviceaccount_per_workload: true
  require_explicit_audience_for_external_token: true
  allowed_external_audiences:
    - "https://vault.example.invalid"
  max_requested_token_ttl_seconds: 3600
  forbid_legacy_nonexpiring_tokens: true
  require_verified_issuer_and_subject: true
  require_tokenreview_or_trusted_jwks_validation: true
  forbid_raw_token_in_env_logs_or_images: true
  require_mount_scoping_and_readonly: true
  require_nonroot_and_runtime_restrictions: true
  require_external_role_allowlist: true
  require_rotation_and_revocation_tests: true
~~~

These keys represent **control intent**. They do not enforce themselves until implemented and tested in a policy engine/backend, and a single TTL should not be forced across workloads with specialized system requirements.

### 22.3. GitOps Source vs. Effective PodSpec

Admission webhooks, default ServiceAccount selection, or mutations can inject volume mounts/tokens absent from source YAML. Inspect **running Pod objects and kubelet-projected file behavior** per authorization, not solely Git source.

### 22.4. Dynamic Risk

RBAC changes, signing key rotations, Pod deletions, backend identity policy updates, or newly disclosed CVEs can shift trust posture post-deployment. Admission does not re-evaluate existing Pods when those conditions change; continuous monitoring and reconciliation are required.

## 23. Lab Rules and Credential Protection

### 23.1. Scope

Labs A–F initially use **synthetic non-real token fixtures**, Python standard library, or illustrative YAML. Optional Kubernetes labs require an **authorized dedicated namespace**, dummy ServiceAccounts, and minimal permissions.

Never:

- Print a real JWT via `cat`/`echo` and paste it into chat, issues, CI logs, or notebooks.
- Dump `kubectl get secrets -o yaml` to hunt for ServiceAccount tokens.
- Replay production tokens against external services.
- Put real tokens into Dockerfiles, `ENV`, git repos, or public gists.
- Attempt to steal tokens from someone else's Pods/services.
- Disable TLS/signature/audience verification just to make a lab pass.

### 23.2. Submission Status Table

Every lab must record `PASS`, `FAIL`, or `NOT_EXECUTED` with evidence. If you only read examples without running them, mark `NOT_EXECUTED` rather than reporting success on a real cluster.

### 23.3. Distinguishing Mock Validation from a Production Verifier

A Python function checking claims in a dictionary merely illustrates conditions and **cannot validate cryptographic signatures**. A hand-crafted payload with matching `iss` and `aud` must never be accepted as a bearer credential. Real TokenReview/OIDC trust verification must execute in a component with approved permissions and trust configuration.

## 24. Lab A — Computing TTL and Checking Claims with Entirely Synthetic Data

### 24.1. Objective

Understand `aud`, `iss`, `sub`, `nbf`, and `exp` logic via a Python dictionary. This lab **mints no JWTs**, downloads no JWKS, uses no Kubernetes API, and creates no secrets.

### 24.2. Python Standard Library Program

~~~python
from copy import deepcopy

# UNSIGNED FIXTURE: never use to authenticate real callers.
CLAIMS = {
    "iss": "https://issuer.example.invalid/cluster-training",
    "sub": "system:serviceaccount:training:vault-client",
    "aud": ["https://vault.example.invalid"],
    "iat": 1800000000,
    "nbf": 1800000000,
    "exp": 1800003600,
}
NOW = 1800000300  # fixed fake timestamp, does not use real clock
EXPECTED_ISSUER = "https://issuer.example.invalid/cluster-training"
EXPECTED_AUDIENCE = "https://vault.example.invalid"
EXPECTED_SUBJECT = "system:serviceaccount:training:vault-client"


def check_claims_only(data, now):
    """Demo logic; strictly NOT a token verifier."""
    if data.get("iss") != EXPECTED_ISSUER:
        return "REJECT_ISSUER"
    audience = data.get("aud")
    if isinstance(audience, str):
        audience = [audience]
    if not isinstance(audience, list) or EXPECTED_AUDIENCE not in audience:
        return "REJECT_AUDIENCE"
    if data.get("sub") != EXPECTED_SUBJECT:
        return "REJECT_SUBJECT"
    timestamps = [data.get(k) for k in ("iat", "nbf", "exp")]
    if any(type(v) not in (int, float) for v in timestamps):
        return "REJECT_TIME_FORMAT"
    if data["nbf"] > now or data["iat"] > now + 30:
        return "NOT_YET_VALID"
    if data["exp"] <= now:
        return "EXPIRED"
    if data["exp"] <= data["iat"]:
        return "INVALID_TTL"
    return "CLAIMS_MATCH_FIXTURE_ONLY"


cases = {
    "matching": deepcopy(CLAIMS),
    "wrong_audience": dict(CLAIMS, aud=["kubernetes.default.svc"]),
    "wrong_issuer": dict(CLAIMS, iss="https://attacker.example.invalid"),
    "wrong_subject": dict(CLAIMS, sub="system:serviceaccount:other:admin"),
    "expired": dict(CLAIMS, exp=NOW - 1),
    "not_yet_valid": dict(CLAIMS, nbf=NOW + 100),
}
outcomes = {name: check_claims_only(value, NOW)
            for name, value in cases.items()}
print(outcomes)

assert outcomes == {
    "matching": "CLAIMS_MATCH_FIXTURE_ONLY",
    "wrong_audience": "REJECT_AUDIENCE",
    "wrong_issuer": "REJECT_ISSUER",
    "wrong_subject": "REJECT_SUBJECT",
    "expired": "EXPIRED",
    "not_yet_valid": "NOT_YET_VALID",
}
assert CLAIMS["exp"] - CLAIMS["iat"] == 3600
~~~

### 24.3. Analysis

- `wrong_audience` is rejected even when `iss` and `sub` match.
- `wrong_subject` is rejected even though `vault` appears in `aud`.
- `expired` cannot be accepted merely because a signature (if present) remained mathematically valid.
- Numbers `NOW`, `iat`, and `exp` are **synthetic** UTC epochs; substitute real time only in an audited verifier implementation.

### 24.4. Limitations Not to Overlook

`check_claims_only` **does not verify signatures, JWKS, TLS, Pod binding, or authorization**. An attacker can fabricate a dictionary matching `CLAIMS`; therefore `CLAIMS_MATCH_FIXTURE_ONLY` never means `AUTHENTICATED=true`.

### 24.5. Questions

1. Why is checking `sub` without checking `aud` dangerous?
2. Why does `exp - iat = 3600` in a fixture not prove a real API server issued the token with that exact TTL?
3. If a real backend receives a token whose `aud` array has two values, what policy should it apply?
4. If node and verifier clocks drift apart, what errors can occur?

## 25. Lab B — Decoding a Synthetic JWT Without Signature Verification

### 25.1. Objective

Demonstrate that **Base64URL decoding is only text decoding**, not authentication. The lab builds a JWT string **without a valid signature** and shows how trivially `aud` in the payload can be altered without making it a trusted credential.

### 25.2. Program

~~~python
import base64
import json


def encode_json(value):
    raw = json.dumps(value, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_payload_without_verification(fake_compact):
    pieces = fake_compact.split(".")
    if len(pieces) != 3:
        raise ValueError("not a compact 3-part format")
    data = pieces[1]
    padded = data + "=" * (-len(data) % 4)
    return json.loads(base64.urlsafe_b64decode(padded))


# Invalid string; never send to any API server.
header = {"typ": "JWT", "alg": "none"}
payload = {
    "iss": "https://issuer.example.invalid/training",
    "sub": "system:serviceaccount:training:demo",
    "aud": ["https://vault.example.invalid"],
    "exp": 1800003600,
}
fake = encode_json(header) + "." + encode_json(payload) + "."
decoded = decode_payload_without_verification(fake)
assert decoded == payload

# Anyone can alter payload if signature is NOT verified.
forged_payload = dict(payload, aud=["https://other.example.invalid"])
forged = encode_json(header) + "." + encode_json(forged_payload) + "."
assert decode_payload_without_verification(forged)["aud"] == [
    "https://other.example.invalid"
]

print("DECODE_ONLY_NOT_AUTHENTICATED")
print("original audience:", decoded["aud"])
print("forged audience:", forged_payload["aud"])
~~~

### 25.3. Conclusion

If a backend merely executes `json.loads(base64url(jwt.payload))` and checks `aud`, an attacker can forge a JWT satisfying every claim. Real verifiers must use trusted cryptographic JWT libraries, issuer/JWKS allowlists, expected algorithms, `exp/nbf/aud/sub`, and backend authorization.

### 25.4. Never Use with Real Tokens

The lab intentionally omits private/public signing keys. Never alter the program to "print a real JWT" from a Pod to test. For diagnostics, emit only approved metadata and never post raw JWTs anywhere.

## 26. Lab C — Simulating Kubelet Rotation and Stale File Descriptors

### 26.1. Objective

Illustrate in code why **reopening the token path** reads fresh content whereas an already-open FD continues reading stale content. The lab creates three dummy marker files in a `TemporaryDirectory`, with no real ServiceAccount tokens.

### 26.2. Code for Linux/POSIX with Symlink Support

~~~python
import os
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="token-rotation-lab-") as tmp:
    root = Path(tmp)
    version1 = root / "..version-1"
    version2 = root / "..version-2"
    version1.mkdir(mode=0o700)
    version2.mkdir(mode=0o700)
    (version1 / "identity.token").write_text("FAKE_TOKEN_V1\n")
    (version2 / "identity.token").write_text("FAKE_TOKEN_V2\n")

    active = root / "..data"
    active.symlink_to(version1.name)
    token_path = root / "identity.token"
    token_path.symlink_to("..data/identity.token")

    with token_path.open("r", encoding="utf-8") as old_fd:
        first_read = old_fd.read()
        assert first_read == "FAKE_TOKEN_V1\n"

        next_link = root / "..data.next"
        next_link.symlink_to(version2.name)
        os.replace(next_link, active)   # Atomically swap symlink target

        # Reopen pathname → traverses updated ..data.
        reopened = token_path.read_text(encoding="utf-8")
        assert reopened == "FAKE_TOKEN_V2\n"

        # Old FD still reads previously opened inode.
        old_fd.seek(0)
        cached_fd_read = old_fd.read()
        assert cached_fd_read == "FAKE_TOKEN_V1\n"

    print("old FD:", cached_fd_read.strip())
    print("reopened path:", reopened.strip())

print("LAB PASS: token path changed, old file descriptor did not")
~~~

### 26.3. Operational Meaning

Kubelet projected volumes typically use versioned directories and a `..data` symlink following an atomic writer pattern. An app reading the JWT once into a variable exhibits the same issue as holding an open old FD—it keeps sending the stale token after disk refresh.

### 26.4. Limitations

This code is a sequential simulation, not live kubelet/TokenRequest. It does not verify identical behavior across schedulers, CSI drivers, or Windows nodes, nor does it check real timestamps/TTLs. If the platform forbids symlink creation, record `NOT_EXECUTED`; never use `sudo` or alter host permissions.

### 26.5. Questions

1. Why does an app reading a token into `ENV` at startup fail when the old token expires?
2. When `..data` swaps, does a process holding an old FD automatically read the new inode?
3. When should periodic reopening be used vs. a token-aware client library?
4. If a projected file is mounted via `subPath`, does refresh still behave as in this lab?

## 27. Lab D — Auditing Pod Token Projection via Metadata Without Reading JWTs

### 27.1. Objective

Given an authorized Kubernetes **lab** namespace, inspect an existing Pod and identify its ServiceAccount, audience, requested TTL, and mounts. Requires no reading of token bytes, no `kubectl get secret -o yaml`, and no administrative privileges.

### 27.2. Inspecting Pod Identity

~~~bash
# Run only in the lab namespace; replace POD_NAME with an authorized Pod.
kubectl -n training get pod POD_NAME \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.spec.automountServiceAccountToken}{"\n"}'

kubectl -n training get serviceaccount vault-client \
  -o jsonpath='{.metadata.name}{"\tautomount="}{.automountServiceAccountToken}{"\n"}'
~~~

A blank field may indicate **not explicitly set**, requiring inspection of defaulting/injection behavior; never assume `false`.

### 27.3. Inspecting Projection Sources Without Exposing Tokens

~~~bash
kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .spec.volumes[*]}{.name}{"\n"}{range .projected.sources[*]}{.serviceAccountToken.path}{" audience="}{.serviceAccountToken.audience}{" ttl="}{.serviceAccountToken.expirationSeconds}{"\n"}{end}{end}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\n"}{range .volumeMounts[*]}{.name}{" => "}{.mountPath}{" ro="}{.readOnly}{" subPath="}{.subPath}{"\n"}{end}{end}'
~~~

Metadata paths/audiences may be considered topology-sensitive by administrators; share only after redaction. If the Pod has no projected token, output may be empty.

### 27.4. Observing File Metadata When Permitted

In a lab Pod providing `ls`/`stat` and dedicated `kubectl exec` permission, symlinks/modes may be checked without reading contents:

~~~bash
# Optional: only on a lab-team-owned Pod; never print JWT.
kubectl -n training exec POD_NAME -c app -- \
  ls -ld /var/run/secrets/workload
~~~

Never include `cat /var/run/secrets/workload/vault-token`, `base64`, `xxd`, or `env` in submissions. If a distroless app lacks `ls`, never install a shell into a production image just to finish a lab.

### 27.5. Inspection Sheet

| Question | Evidence |
|---|---|
| Which SA is attached? | `spec.serviceAccountName`, ServiceAccount UID if permitted |
| Is default API token auto-mounted? | SA/Pod automount, effective mounts |
| What external audience? | `serviceAccountToken.audience` |
| Requested TTL? | `expirationSeconds` in PodSpec |
| Can the file auto-refresh? | Whole projection vs. `subPath`, app behavior |
| Which containers get the mount? | `volumeMounts` per container |
| Is it mounted read-only? | `volumeMounts[].readOnly` and runtime confirmation |

Do not conclude the Pod uses fresh tokens solely because YAML specifies `expirationSeconds`; verify app reload with an approved integration test.

## 28. Lab E — TokenRequest in a Lab Cluster Without Exposing the Bearer Token

### 28.1. Objective and Conditions

**Optional** lab, executed only in namespace `training` with ServiceAccount `vault-client`, appropriate TokenRequest permissions, and approval using **dummy/non-privileged credentials**. Unlike earlier labs, `kubectl create token` **actually mints a bearer credential**; never run it on a production cluster without formal workflow/approval.

### 28.2. CLI Usage

~~~bash
# OPTIONAL LAB ONLY — never use tokens of privileged accounts.
# Disable shell tracing so credentials are not recorded in transcripts.
set +x
umask 077
TOKEN_FILE="$(mktemp)"

# Redirect stdout directly to a private file; NEVER display the raw token.
kubectl -n training create token vault-client \
  --audience="https://vault.example.invalid" \
  --duration=10m > "$TOKEN_FILE"

# Confirm only that the local file is non-empty; do not print JWT.
test -s "$TOKEN_FILE" && echo "LAB_TOKEN_RECEIVED"
~~~

If the command fails due to missing permissions or unsupported flags on your Kubernetes client/server version, mark `NOT_EXECUTED`/`FAIL` with the true reason. Never escalate permissions or target a privileged production SA just to pass the lab.

### 28.3. Printing **Minimal Metadata** of the Lab Fixture (Unverified)

If authorized to inspect claims inside the lab token, use Python to print strictly allowlisted metadata claims, **never the raw JWT**:

~~~bash
python3 - "$TOKEN_FILE" <<'PY'
import base64
import json
import sys

with open(sys.argv[1], "r", encoding="ascii") as stream:
    jwt_text = stream.read().strip()

parts = jwt_text.split(".")
if len(parts) != 3:
    raise SystemExit("NOT_COMPACT_JWT")

payload_segment = parts[1]
payload_segment += "=" * (-len(payload_segment) % 4)
untrusted_claims = json.loads(base64.urlsafe_b64decode(payload_segment))

# Decode/print without signature verification. NEVER use for authorization.
for key in ("iss", "sub", "aud"):
    value = untrusted_claims.get(key)
    print(key, str(value)[:200])  # demo only on lab identity

iat = untrusted_claims.get("iat")
exp = untrusted_claims.get("exp")
if isinstance(iat, int) and isinstance(exp, int):
    print("requested_vs_issued_ttl_seconds:", exp - iat)
print("UNVERIFIED_CLAIMS_ONLY")
PY
~~~

Even `iss`, `sub`, and `aud` can constitute sensitive infrastructure metadata; use lab namespaces/issuers and restrict sharing. Never keep the token file long or copy it into build contexts, tickets, notebooks, or CI artifacts.

### 28.4. Cleanup

~~~bash
# Delete ONLY the lab's own mktemp file; check first.
if [ -n "$TOKEN_FILE" ] && [ -f "$TOKEN_FILE" ]; then
  rm -f -- "$TOKEN_FILE"
fi
unset TOKEN_FILE
~~~

File deletion does not guarantee secure erasure on SSDs/snapshots, though lab credentials have short TTLs and minimal permissions. For real leaked tokens, follow the revoke/quarantine runbook rather than trusting `rm`.

### 28.5. Result Limitations

`kubectl create token` does not automatically mint a **Pod-bound token** unless appropriate binding options are specified and supported by the API server. TokenRequest CLI output does not prove the application reloads projected tokens; it proves only that a token request succeeded within caller permissions. Never confuse this token with a **legacy Secret** service account token.

## 29. Lab F — Simulating TokenReview With Matching and Mismatched Audiences

### 29.1. Objective

The relying party must check the **Kubernetes-verified result**, including audience and identity, before applying backend authorization. The lab uses hand-crafted responses, no real JWTs, and no cluster calls.

### 29.2. Python Fixture

~~~python
from copy import deepcopy

EXPECTED_AUDIENCE = "https://vault.example.invalid"
EXPECTED_USER = "system:serviceaccount:training:vault-client"

ok = {
    "status": {
        "authenticated": True,
        "audiences": [EXPECTED_AUDIENCE],
        "user": {
            "username": EXPECTED_USER,
            "uid": "SA-UID-TEST",
        },
    }
}
other_audience = deepcopy(ok)
other_audience["status"]["audiences"] = ["kubernetes-api-audience"]
other_sa = deepcopy(ok)
other_sa["status"]["user"]["username"] = (
    "system:serviceaccount:training:default"
)
not_authenticated = {"status": {"authenticated": False}}
server_error = {"status": {"error": "SIMULATED_UNAVAILABLE"}}


def decision_from_trusted_tokenreview(response):
    """Simulates backend check ONLY after a trusted TokenReview call."""
    status = response.get("status") or {}
    if status.get("authenticated") is not True:
        return "DENY_NOT_AUTHENTICATED"
    audiences = status.get("audiences") or []
    if EXPECTED_AUDIENCE not in audiences:
        return "DENY_AUDIENCE"
    user = status.get("user") or {}
    if user.get("username") != EXPECTED_USER:
        return "DENY_SUBJECT"
    return "ELIGIBLE_FOR_BACKEND_AUTHORIZATION"


results = {
    "correct": decision_from_trusted_tokenreview(ok),
    "audience_mismatch": decision_from_trusted_tokenreview(other_audience),
    "wrong_sa": decision_from_trusted_tokenreview(other_sa),
    "invalid": decision_from_trusted_tokenreview(not_authenticated),
    "outage": decision_from_trusted_tokenreview(server_error),
}
print(results)
assert results == {
    "correct": "ELIGIBLE_FOR_BACKEND_AUTHORIZATION",
    "audience_mismatch": "DENY_AUDIENCE",
    "wrong_sa": "DENY_SUBJECT",
    "invalid": "DENY_NOT_AUTHENTICATED",
    "outage": "DENY_NOT_AUTHENTICATED",
}
~~~

### 29.3. Results and Meaning

- `authenticated=true` is insufficient if audience or subject differs.
- `status.audiences` must be verified, not just `status.user.username`.
- A TokenReview outage must never be treated as PASS.
- Even `ELIGIBLE_FOR_BACKEND_AUTHORIZATION` does not grant secrets yet: the backend must still verify path/role/tenant/TTL.

### 29.4. Trust Boundary Risk

This function is valid only when its input comes from an **authenticated TokenReview API over TLS**, never JSON sent by the client. In production, an attacker could forge `{"authenticated":true}` if the backend endpoint accepts unauthenticated caller-supplied responses. Never deploy this script directly as an auth service.

## 30. Lab G — RBAC Matrix and Federation Permissions Are Two Separate Systems

### 30.1. Synthetic Data

An SA is authenticated by the Kubernetes API and allowed to read ConfigMap `runtime-settings`, while denied reading Kubernetes Secrets. An external Vault-like backend maintains its own policy granting a credential on an approved path.

~~~python
IDENTITY = "system:serviceaccount:training:config-reader"
K8S_PERMISSIONS = {
    ("get", "configmaps", "runtime-settings"),
}
EXTERNAL_ROLE_PERMISSIONS = {
    ("read", "secret/data/training/metrics"),
}


def k8s_can(verb, resource, name):
    return (verb, resource, name) in K8S_PERMISSIONS


def external_can(verb, path):
    return (verb, path) in EXTERNAL_ROLE_PERMISSIONS


assert k8s_can("get", "configmaps", "runtime-settings")
assert not k8s_can("get", "secrets", "db-password")
assert not k8s_can("delete", "pods", "critical-api")
assert external_can("read", "secret/data/training/metrics")
assert not external_can("read", "secret/data/production/root")

print("LAB_PASS_SEPARATE_AUTHORIZATION_DOMAINS")
~~~

### 30.2. What Else Must Be Verified?

A real system must obtain the identity from a **verified token**, never hardcoding `IDENTITY` in code; the Kubernetes API enforces governed RBAC, while the backend enforces role policy mapped from `issuer + audience + sub`. If a token with the right audience is stolen, an attacker can still request external role permissions **within that scope**, even without Kubernetes `get secrets`.

### 30.3. Exercises

1. Why does denying `get secrets` in Kubernetes not protect all Vault secrets?
2. Why does a valid `aud` not prove permission to read `secret/data/production/root`?
3. If an SA is shared across 20 Pods, how does the blast radius change?
4. Should controllers with differing permissions be separated onto distinct SAs from application servers?

## 31. Lab H — Incident Drill: Token Leaked Before Expiration

### 31.1. Completely Hypothetical Scenario

~~~text
LAB-INCIDENT-WID-004
T+00m  Pod A has projected token audience=Vault, TTL 3600s.
T+05m  Application accidentally logs Authorization header in debug logs.
T+10m  Monitoring detects token-like content in log pipeline.
T+12m  Security confirms a token from namespace training was leaked.
T+15m  Team proposes "wait 45 minutes for token expiry" and close incident.
T+20m  Another team proposes merely restarting Pod A to get a new token.
~~~

No real JWT exists in this scenario. In real incidents, **never copy the token value into additional systems to inspect it**; use IR-approved hashes/fingerprints and redaction.

### 31.2. Expected Decisions

1. Identify issuer, audience, SA/namespace, Pod UID, bound object, TTL, and affected backend roles (without printing the JWT).
2. Check backend audits to determine whether the token was accessed/replayed within the exposure window.
3. Close the leak path: disable raw header debug logging, fix log redaction, restrict log read access.
4. If risk is high, isolate/redeploy the workload or revoke/modify the SA/binding/policy per runbook; **never assume a restart revokes the old token at offline verifiers**.
5. Restrict backend roles or temporarily deny the SA identity or issuer-sub mapping where authorized; as this may disrupt legitimate traffic, coordinate an owner and recovery plan.
6. Revoke/rotate **external credentials already issued via federation**, if any; SA token expiration does not automatically revoke STS credentials.
7. Inspect sidecars, build/log caches, monitoring exports, and storage retention.
8. Verify new workloads receive tokens with proper audience/TTL and stop leaking headers.
9. Preserve incident timeline, evidence, and recurrence prevention plan.

### 31.3. Why Not Just Wait for `exp`?

During the remaining 45 minutes, the bearer token remains usable against the **intended relying party**. If an attacker controls the Pod or log agent, they can harvest each newly rotated token too. Short lifetimes shrink the window, not the root cause.

### 31.4. Why Is Restarting Alone Insufficient?

A new Pod gets a fresh token, yet the exposed old JWT **may remain valid until `exp`** for offline verifiers lacking a revoke/reject mechanism. Policy/backend access updates or other threat-model measures are required, assessing token binding/TokenReview semantics and exposure.

### 31.5. Submission

Build a table: timestamp, affected identities, audiences, token/bound-object state, backend authorizations, evidence, immediate containment, credential rotation, remediation owner, and post-fix verification. Record no raw tokens.

## 32. Lab I — Checking Token Projection Policy with Fixtures

### 32.1. Objective

A CI/admission policy must distinguish **unnecessary default API tokens**, explicit tokens for external audiences, and approved exceptions. The lab simulates with Python dictionaries without running admission or modifying a cluster.

### 32.2. Data

~~~python
# FAKE EFFECTIVE POD SPECS — strictly NOT Kubernetes admission.
pods = [
    {
        "name": "static-frontend",
        "needs_k8s_api": False,
        "automount_api_token": False,
        "projections": [],
    },
    {
        "name": "external-vault-client",
        "needs_k8s_api": False,
        "automount_api_token": False,
        "projections": [
            {
                "audience": "https://vault.example.invalid",
                "expirationSeconds": 1800,
                "readOnly": True,
                "usesSubPath": False,
            }
        ],
    },
    {
        "name": "wrong-audience",
        "needs_k8s_api": False,
        "automount_api_token": False,
        "projections": [
            {
                "audience": "kubernetes-default-api",
                "expirationSeconds": 3600,
                "readOnly": True,
                "usesSubPath": False,
            }
        ],
    },
    {
        "name": "long-lived",
        "needs_k8s_api": False,
        "automount_api_token": False,
        "projections": [
            {
                "audience": "https://vault.example.invalid",
                "expirationSeconds": 86400,
                "readOnly": True,
                "usesSubPath": False,
            }
        ],
    },
    {
        "name": "stale-subpath",
        "needs_k8s_api": False,
        "automount_api_token": False,
        "projections": [
            {
                "audience": "https://vault.example.invalid",
                "expirationSeconds": 1800,
                "readOnly": True,
                "usesSubPath": True,
            }
        ],
    },
]

APPROVED_EXTERNAL_AUDIENCES = {"https://vault.example.invalid"}
MAX_EXTERNAL_TTL_SECONDS = 3600
MIN_POLICY_TTL_SECONDS = 600


def lab_check(pod):
    if not pod["needs_k8s_api"] and pod["automount_api_token"]:
        return "BLOCK_UNUSED_API_TOKEN"
    for source in pod["projections"]:
        if source["audience"] not in APPROVED_EXTERNAL_AUDIENCES:
            return "BLOCK_AUDIENCE"
        if not (MIN_POLICY_TTL_SECONDS <= source["expirationSeconds"]
                <= MAX_EXTERNAL_TTL_SECONDS):
            return "BLOCK_TTL"
        if not source["readOnly"]:
            return "BLOCK_WRITABLE_MOUNT"
        if source["usesSubPath"]:
            return "BLOCK_SUBPATH_STALE_ROTATION"
    return "PASS_CONFIG_FIXTURE_ONLY"


outcomes = {pod["name"]: lab_check(pod) for pod in pods}
print(outcomes)
assert outcomes == {
    "static-frontend": "PASS_CONFIG_FIXTURE_ONLY",
    "external-vault-client": "PASS_CONFIG_FIXTURE_ONLY",
    "wrong-audience": "BLOCK_AUDIENCE",
    "long-lived": "BLOCK_TTL",
    "stale-subpath": "BLOCK_SUBPATH_STALE_ROTATION",
}
~~~

### 32.3. Policy Sample Covers Only One Dimension

The fixture omits ServiceAccount issuer, signing key trust, Pod UID binding, RBAC, backend roles, app reload, and Kubernetes server validation. `readOnly=True` is a synthetic field never trusted from self-assertions in production.

### 32.4. Enterprise Improvements

- Policy engine reads the **effective PodSpec**, never trusting requester-supplied JSON.
- Separate Kubernetes API audience tokens from external audience tokens.
- Support exceptions with owner, justification, expiry date, and evidence.
- Benchmark workloads needing custom TTLs/TokenReview performance before enforcing rules.
- Combine RBAC, Pod Security Admission, image signatures/SBOM/CVEs, secret scanning, NetworkPolicy, and runtime observability.
- Document token support and defaults per Kubernetes/kubelet/API server version.

### 32.5. Questions

1. If ServiceAccount `automount` is `false` while the Pod sets `true`, which effective config wins?
2. If a Pod template omits a token mount while admission injects one, does Git source suffice as evidence?
3. Why does an audience allowlist protect only when the real backend also verifies audience?
4. During a TokenReview outage, should a script "force PASS" all tokens?

## 33. End-to-End Workload Identity Design Workflow

### 33.1. Decision Flowchart

~~~mermaid
flowchart TD
  NEED["Which APIs does the app call?"] --> K8S{"Needs Kubernetes API?"}
  K8S -->|"No"| NO["Disable default automount"]
  K8S -->|"Yes"| ROLE["Dedicated ServiceAccount + least-privilege RBAC"]
  NO --> EXT{"Needs external identity exchange?"}
  ROLE --> EXT
  EXT -->|"No"| DEP["Deploy with minimum credentials"]
  EXT -->|"Yes"| AUD["Provider-approved external audience"]
  AUD --> PROJ["Explicit projected token, bounded TTL, scoped mount"]
  PROJ --> VERIFY["Verifier: trusted issuer + signature/TokenReview + aud/sub/time"]
  VERIFY --> AUTH["Backend authorization + short-lived scoped credential"]
  AUTH --> RELOAD["App refreshes token/credential, redacted telemetry"]
  RELOAD --> DEP
  DEP --> MON["Monitor rotation failures, 401/403, policy drift, exfil signs"]
~~~

### 33.2. Identity Request Template

~~~text
Service / namespace / environment:
Workload owner:
ServiceAccount name and UID:
Trusted cluster/issuer:
Business operation requiring identity:
Relying party and expected audience:
Projected token requested TTL:
Pod/ServiceAccount automount decision:
Token file path and mounted containers:
Verifier mode: TokenReview / OIDC-JWKS:
Verifier service authorization and outage behavior:
Allowed subject/namespace/SA and backend role:
External credential TTL/revoke semantics:
Rotation/reload strategy and library:
Logs/redaction/egress policy:
Incident owner and expiry of exceptions:
~~~

Never enter raw JWTs or client private signing keys into this form. It is a design record, not a secret store.

### 33.3. Designing When the App **Does Not** Need a Token

`automountServiceAccountToken: false` with no explicit projection mount. Still inspect ServiceAccount/Pod admission defaults, controller sidecars, and all other credentials (env, CSI). Never enable a token just to resolve Kubernetes DNS hostnames; DNS does not require a per-Pod bearer token.

### 33.4. Designing When the App Needs the Kubernetes API

Use a kubelet-managed projected API token, minimal RBAC verbs/resources, a reloading client library, HTTPS/TLS to the API server, and auditing. Never place static non-expiring bearer tokens into a ConfigMap for "simplicity."

### 33.5. Designing When the App Needs an External Service

The relying party publishes audience/issuer trust; the workload projects a token dedicated to that audience; the verifier uses TokenReview or trusted JWKS and maps `subject→role`; the client refreshes both the file and exchanged credentials. Every step has metrics and fail-closed tests.

### 33.6. When Both Are Needed

Separate paths and audiences; never substitute one token for the other. Split SAs/Pods by permissions when code/trust domains truly differ. One process holding two tokens remains a shared target for RCE, making code hardening and egress controls critical.

## 34. Monitoring: Expiration, Audience, and Authentication Errors

### 34.1. Essential Metrics

| Signal | Interpretation | What not to infer |
|---|---|---|
| Token refresh success/failure | Do kubelet/clients obtain and use new tokens? | That all services accepted the token |
| Remaining TTL buckets | Are credentials nearing expiry? | That raw JWTs need logging |
| 401 rate by relying party | AuthN failures rising | That every 401 is an expired token |
| 403 rate | AuthZ denials rising | That signature or issuer is wrong |
| Audience mismatch count | Relying party received wrong-target token | That network connectivity is blocked |
| Issuer/JWKS fetch failures | Trust-key refresh failing | That signature verification should be disabled |
| TokenReview latency/error rate | Online verification degraded | That all tokens are invalid |
| Pod/SA deletion vs. active sessions | Revocation/replay risk | That offline verifiers know instant Pod state |
| Backend STS exchange failures | Federation role/TTL/key errors | That Kubernetes RBAC explains it |
| Unexpected token access paths | Credential exposure signal | That paths/tokens may be printed in logs |

### 34.2. Actionable Alerts

- AuthN 401 spikes recurring on exact token TTL cycles.
- Tokens nearing expiry without app refresh pickup (measured via app-designed metrics, never printing tokens).
- TokenReview failures paired with API server availability degradation.
- JWKS key rotation causing multiple verifiers to reject new tokens.
- Tokens presented to relying parties with unexpected audiences.
- SA attached to a high-privilege ClusterRoleBinding outside change approval.
- Pods unexpectedly mounting default tokens against workload policy.
- Debug logs containing bearer credential markers or token-like strings.
- Sudden expansion of an SA's backend role mapping.

### 34.3. Safe Evidence Collection

~~~text
Incident/workload ID:
Cluster/namespace/SA name and UID:
Pod UID and image digest:
Expected issuer/audience (approved display identifier):
Requested TTL and issued/observed expiry bucket:
Verifier mode and policy version:
Auth error class and request correlation ID:
TokenReview/JWKS availability:
External role and accessed resource:
Recent RBAC/Pod/issuer/key changes:
Security controls and containment status:
~~~

Never log `Authorization` headers, raw JWTs, or private keys. If correlation across requests is needed, security teams may use purpose-built token fingerprints **designed against unintended linkage**, access-controlled, and storing no full credential.

### 34.4. Startup vs. Runtime Failures

A Pod failing to start because kubelet cannot mount a token differs from a process starting normally and failing auth an hour later. Monitor node kubelet/TokenRequest metrics separately from application/relying-party metrics. Never use one generic `Pod Unhealthy` alert blaming every failure on "token expired."

## 35. Runbook for Expired, Wrong-Audience, or Leaked Tokens

### 35.1. Step 1 — Identify the Exact Failure Mode

~~~mermaid
flowchart TD
  AL["Auth alert / token finding"] --> C{"Does credential file exist?"}
  C -->|"No"| M["PodSpec, kubelet projection, SA, node events"]
  C -->|"Yes"| R{"401, 403, or token leak?"}
  R -->|"401"| A["Verify aud/iss/exp/nbf/reload/key rotation"]
  R -->|"403"| B["RBAC/backend role and resource policy"]
  R -->|"Leak"| L["Incident response + privilege containment"]
  A --> V["Recheck TokenReview/JWKS trust"]
  B --> V
  M --> V
  L --> V
  V --> E["Evidence + remediation + regression tests"]
~~~

### 35.2. Step 2 — Scope the Affected Objects

Record namespace/ServiceAccount/UID, Pod UID, issuer, audience, TTL/exp (metadata only), verifier, backend roles, and timestamps. Never rely on SA name alone across multi-cluster setups or when SAs are deleted and recreated with identical names.

### 35.3. Step 3 — Check Exposure Paths

- Are raw tokens present in logs, traces, issues, Git, CI artifacts, or image layers?
- Do other Pods/sidecars/agents mount the same token volume?
- Are there unapproved `hostPath`s, privileged workloads, or API server proxy routes?
- Could an RCE process keep reading fresh tokens after rotation?
- Were tokens sent over HTTP without TLS verification or across unintended domain redirects?

If genuine exposure is possible, treat the token as compromised under incident policy; never rely on waiting out expiration alone.

### 35.4. Step 4 — Containment

Depending on impact:

1. Immediately block dissemination or fix logging.
2. Narrow backend roles or temporarily deny the identity with approval.
3. Isolate/redeploy suspected compromised Pods to sever access to fresh tokens; weigh evidence preservation.
4. Revoke/rotate credentials already issued via token exchange, where backend mechanisms support it.
5. Act on SA/RBAC/bindings/token signing within authorized scope—never arbitrarily modify cluster-wide signing keys.
6. Audit active sessions, API calls, and resource access during the exposure window.

### 35.5. Step 5 — Root-Cause Remediation

- Fix client token reload if 401s stem from stale T1 caching after rotation.
- Fix audience mismatches in the **token projection or verifier**—never disable checks.
- Fix issuer/JWKS cache/trust configuration if key rotation broke validation.
- Prune RBAC and backend roles when privilege scope is excessive.
- Split shared SAs when apps have distinct trust/permission profiles.
- Purge raw tokens from logs/build artifacts/images; run secret scans and rebuild if necessary.
- Patch vulnerable applications/sidecars with RCE or leak paths.

### 35.6. Step 6 — Post-Remediation Verification

| What to prove | Appropriate evidence |
|---|---|
| Workload has right SA | Effective PodSpec and SA object |
| Projection has right audience/TTL | PodSpec and, if approved, redacted token metadata |
| App reads new tokens | Client integration test, token age metrics, and auth success |
| External verifier rejects wrong audience | Negative test in lab environment |
| RBAC holds no excess privileges | Authorization check in test namespace |
| Backend role is minimal | IAM/Vault policy diff and audit |
| Old tokens blocked as required | TokenReview/revocation policy test or documented expiry completion |
| No remaining leaks | CI/logging regression tests and secret scan |
| No restart storms | Readiness/liveness/restart/error-rate metrics |

### 35.7. What Cannot Be Claimed

Never state "the Pod was restarted so old tokens immediately stopped working at every external verifier." Rejection of old tokens depends on object binding, TokenReview vs. offline verification, caching, issuer key policy, and `exp` timestamp.

## 36. Misconceptions to Eliminate

| Misconception | Correct understanding |
|---|---|
| "Every Pod needs a Kubernetes API token." | Many apps can disable auto-mount when unneeded. |
| "A ServiceAccount is a login user." | SA represents workloads; human auth is a separate system. |
| "Having a valid JWT grants access to every API." | AuthN differs from RBAC/backend authorization. |
| "Audience is Secret-read permission." | `aud` identifies only the intended relying party; permissions come from separate policies. |
| "Audience is just metadata backends can ignore." | Skipping verification creates wrong-target token replay risks. |
| "Having `aud` blocks container network traffic elsewhere." | Token audience is not an egress firewall. |
| "Audience looks like a URL so the JWT sends itself there." | Audience is an identifier for verifiers, not a network action. |
| "Matching issuer suffices to trust a token." | Signature, expected audience, time, subject, and authorization are all required. |
| "Base64URL decoding verifies a JWT." | Decoding does not verify cryptographic signatures. |
| "Any JWKS URL inside a JWT is trustworthy." | JWKS/issuers must be configured independently. |
| "Tokens always expire after exact `expirationSeconds`." | The API server enforces TTL policy; check actual `exp`. |
| "If `exp` has 10 minutes left, SA permissions cannot change." | RBAC/backend policies can change before expiry. |
| "With a 10-minute TTL, attackers can do nothing." | Bearer tokens can be abused during those 10 minutes and attackers may read rotated tokens. |
| "Projected tokens cannot leak." | Apps/sidecars/RCE/logs/host access can extract bearer credentials. |
| "Kubelet rotation automatically fixes all HTTP clients." | Apps/libraries must reload files/tokens. |
| "Having a `..data` symlink is an attack." | Native projected volumes use valid symlinks for atomic rotation. |
| "Reading a token into `ENV` once updates after rotation." | `ENV`/caches do not automatically update when disk files swap. |
| "Mounting via `subPath` still receives new tokens." | Usually breaks update propagation of whole projected volumes. |
| "No need to re-read tokens because Pod is Ready." | Probes can pass even when auth tokens expire. |
| "401 and 403 share the same root cause." | 401 is typically AuthN; 403 is typically AuthZ—check evidence. |
| "TokenReview `authenticated=true` grants all secrets." | Relying parties must still check `aud`, `sub`, and backend roles. |
| "During TokenReview backend outage, allow traffic to prevent disruption." | Fail-open creates auth bypasses. |
| "Offline OIDC verifiers immediately learn of Pod deletion." | Offline checks generally lack live object-state revocation. |
| "Restarting a Pod always revokes all old tokens." | Especially offline verifiers may keep accepting valid-TTL JWTs. |
| "Cloud credentials automatically expire when the projected JWT expires." | Exchanged credentials maintain their own TTL/revocation. |
| "If RBAC denies `get Secrets`, Vault denies too." | Kubernetes RBAC and external IAM policies are independent. |
| "Sharing one SA across 50 apps is harmless." | Compromising one app exposes shared permissions. |
| "`readOnly: true` ensures tokens cannot be stolen." | Containers can still read and exfiltrate them. |
| "A validly signed token means the Pod's image is safe." | Separate image scans/signatures/Pod security are needed. |
| "No raw token in the Pod means all copies are gone." | Logs, caches, downstream STS credentials, and backups have separate lifecycles. |

## 37. Practical Verification Scenarios

### Scenario 1 — API Verifies Only Issuer

A backend checks Kubernetes signature and `iss` while ignoring `aud`. A token issued for `kube-apiserver` is sent to the backend and accepted.

**Decision:** **BLOCK verifier configuration**. Add expected audience and subject/backend-role mapping; negative-test with another audience token. This is a confused-deputy risk—never "fix" by increasing TTL.

### Scenario 2 — Pod Does Not Need Kubernetes API Yet Has Default Token

A static web frontend receives an auto-mounted default SA token.

**Decision:** Set `automountServiceAccountToken: false` on Pod/SA and verify effective mounts. Do not grant RBAC merely because the app runs in Kubernetes.

### Scenario 3 — External Token Matches Audience Yet SA Is Unauthorized

A JWT intended for a Vault-like service has valid issuer and signature, yet `sub` belongs to an SA in another namespace.

**Decision:** The backend must deny if the subject is absent from its allowlist/role mapping. Audience alone never decides authorization.

### Scenario 4 — `kubectl create token` Succeeds Yet Pod Fails

An operator manually generates a token via CLI and succeeds, while the app reports 401.

**Decision:** CLI TokenRequest does not prove projected volumes mount properly, apps reload, backend issuer/audience match, or Pod-bound state holds. Inspect each layer instead of pasting CLI tokens into app ENV.

### Scenario 5 — Using API Token for Cloud STS

An app sends the default Kubernetes API token to a provider requiring a custom audience.

**Decision:** STS should reject the audience mismatch. Project a dedicated token with the provider-required audience and keep the default API token only if the app calls Kubernetes.

### Scenario 6 — Token Valid Yet `kube-apiserver` Returns 403

An SA holds a valid token, calls `get secrets`, and receives Forbidden.

**Decision:** Usually an RBAC denial. Never grant `cluster-admin`; review actual needs and grant minimal verbs/resources—or none at all.

### Scenario 7 — Token Expires While App Stays Healthy

A Pod remains Ready yet external API calls return 401 after roughly an hour; restarting temporarily helps.

**Decision:** Check whether the app caches token T1 for process lifetime; implement token-aware reload and regression tests. Liveness is not an auth refresh manager.

### Scenario 8 — Secret-Like Token File Contains Symlink

A scanner flags `..data` inside a Kubernetes projected token volume.

**Decision:** Verify the source is kubelet projection; the symlink is a valid rotation mechanism. Do not delete it; protect untrusted upload directories separately.

### Scenario 9 — Token File Mounted via `subPath`

An app mounts only the token file via `subPath` and never picks up refreshed contents.

**Decision:** Use a whole projected volume mount with app reload, or another verified rollout/rotation design. Never raise TTL to 1 year to mask the bug.

### Scenario 10 — TokenReview Outage

A backend cannot reach the Kubernetes API for TokenReview; a developer proposes treating all bearer tokens as valid.

**Decision:** Never fail-open uncontrollably. If availability demands it, define an approved degraded-mode policy with rate limits and short caches, documenting risk, TTL, and auditing; default to deny when trustworthy verification is unavailable.

### Scenario 11 — Signing Key Rotation

The cluster signs JWTs with a new key; a verifier holding a stale JWKS cache rejects all new tokens.

**Decision:** Fix trusted JWKS/key rollover and cache policy; never skip signature verification or accept `alg=none`.

### Scenario 12 — Multiple Clusters Share Identical ServiceAccount Names

A backend checks only `sub=system:serviceaccount:prod:api` and grants admin rights, accepting tokens from an unapproved issuer.

**Decision:** Bind roles to trusted issuer/cluster and audience. A bare subject name does not provide an enterprise-unique identifier.

### Scenario 13 — Pod Deleted While Old Token Has Remaining `exp`

An offline verifier keeps accepting a token formerly bound to a deleted Pod.

**Decision:** Recognize offline revocation limits; use TokenReview or bounded TTL/revocation policies matching required assurance. Never promise Pod deletion immediately revokes everywhere.

### Scenario 14 — Attacker Namespace Has Same-Named SA

A backend trust policy checks only SA name `vault-client` without checking namespace.

**Decision:** Bind `namespace + SA + issuer/audience` plus backend resource authorization; never let arbitrary namespaces self-claim roles.

### Scenario 15 — Sidecar Container Accesses Unneeded Token

A logging sidecar reads the main app's projected token.

**Decision:** Scope `volumeMounts` per container, inspect shared volumes, process isolation, and SA identity; split Pods when trust boundaries differ.

### Scenario 16 — Token Passed via Docker `ARG`

CI extracts a bearer JWT from a Pod, passes it into a Docker build arg, and deletes it in a later step.

**Decision:** Treat as a credential exposure; inspect build logs/layers/caches, switch pipelines to BuildKit secrets, and rotate/revoke per policy. Never merely delete files in the final layer.

### Scenario 17 — External STS Credential Has a 12-Hour TTL

The JWT exchanged for credentials expires after 15 minutes, while the STS session remains valid for 12 hours.

**Decision:** Reduce/inspect backend credential TTLs, revoke sessions during incidents, and never confuse source JWT TTL with exchanged session TTL.

### Scenario 18 — Cluster API Audience Differs from Internet Examples

An app hardcodes `aud=kubernetes.default.svc` and the API rejects it.

**Decision:** Use the cluster's configured trust policy; never assume every `kube-apiserver` shares the same audience. Inspect TokenRequest/supported audiences.

### Scenario 19 — Clock Skew

A token carries `nbf` ahead of the verifier's clock, repeatedly failing with `not yet valid`.

**Decision:** Sync clocks and check UTC epoch and bounded skew allowances; never disable expiry checks entirely.

### Scenario 20 — Shared ServiceAccount Has High ClusterRoleBinding

A less-trusted helper Pod and a controller share an SA able to create Pods/Secrets across namespaces.

**Decision:** Separate identities and narrow RBAC immediately via change control; audit access if the helper is compromised. Audience settings do not fix over-broad RBAC.

### Scenario 21 — App Reads JWT, Parses JSON, and Grants Access

Code Base64URL-decodes `sub` and `aud` and grants document access without verifying the signature.

**Decision:** Authentication bypass. Switch to a trusted JWT verifier/TokenReview enforcing issuer/key/algorithm/audience/time checks, followed by backend authorization.

### Scenario 22 — Pod Health Passes, TokenReview Fails

HTTP `/livez` returns 200 while the relying party fails auth due to TokenReview unavailability.

**Decision:** Dependency availability issue, not a process deadlock. Use readiness, circuit breakers, and backoff per SLO—never restart every Pod via liveness.

### Scenario 23 — ServiceAccount Changed Without Pod Rollout

GitOps updates a Pod template, yet older Pods keep running under the previous SA or projected volume.

**Decision:** Verify PodSpecs, Pod UIDs, rollout/reconciliation, and live identities across new and old Pods. Never assume a Git commit automatically updated all running workloads.

### Scenario 24 — Fetching JWKS from Untrusted `iss` URL

A backend reads `iss` from an unverified JWT and fetches JWKS directly from that URL.

**Decision:** Attacker-controlled JWKS/SSRF risk; enforce a trusted issuer allowlist and independent HTTPS/trust configuration. Never fetch keys dynamically from unverified input.

### Quick Questions

1. Does `aud` replace Kubernetes RBAC? **No.**
2. Does decoding a JWT payload verify its signature? **No.**
3. Is `expirationSeconds` a requested TTL or always the actual TTL? **Requested; check actual `exp`.**
4. Does kubelet refreshing a file force apps to swap headers immediately? **No.**
5. Is `subPath` suitable for tokens needing auto-refresh? **Usually no.**
6. Does `automountServiceAccountToken: false` forbid explicit projections? **Not automatically.**
7. Does deleting a Pod ensure offline verifiers immediately reject the JWT? **No.**
8. Does TokenReview automatically grant all backend permissions? **No.**
9. Should a token meant for provider A be sent to provider B? **No.**
10. Do STS credentials always expire alongside the source JWT? **Not necessarily.**
11. Does TLS replace issuer/audience checks? **No.**
12. Does a valid token signature prove the image has zero CVEs? **No.**

## 38. Implementation Checklist: Projected Tokens, Audience, and TTL

### A. Identity Inventory

- [ ] Every workload has a clear owner, namespace, ServiceAccount name/UID, and purpose.
- [ ] Over-privileged ServiceAccounts are never shared across workloads in different trust domains.
- [ ] `default` ServiceAccount carries no unintended privileges.
- [ ] All Pods/Jobs/CronJobs/controllers and sidecars needing tokens are listed.
- [ ] Legacy long-lived ServiceAccount token Secrets are inventoried with a migration/revocation plan.
- [ ] Workloads needing no API/federation disable default auto-mount where appropriate.
- [ ] Human identities are never conflated with workload identities.

### B. TokenRequest and Projection

- [ ] Tokens are issued via TokenRequest/projected volumes with appropriate TTLs and bindings.
- [ ] Namespace/SA exist and the TokenRequest API functions in the target environment.
- [ ] Projection sources explicitly declare `path`, `audience`, and `expirationSeconds`.
- [ ] API tokens and external tokens use **separate audiences** per verifier policy.
- [ ] Requested TTL aligns with API server bounds and threat model.
- [ ] Issued TTL is never assumed identical to requested TTL; apps honor actual credential expiry.
- [ ] Tokens mount only into containers that need them at non-public paths.
- [ ] `subPath` is never used where it blocks auto-refresh for rotated tokens.
- [ ] Apps/libraries implement refresh/reopen logic instead of caching tokens only at startup.
- [ ] File permissions work for non-root UID/GID without elevating privileges.

### C. Verifying Issuer, Audience, and Subject

- [ ] Verifier holds a trusted issuer/JWKS or authorized TokenReview endpoint.
- [ ] Issuer and expected audience are configured **outside the token**.
- [ ] Arbitrary `jku`/`x5u`/`alg` values in JWTs are never trusted.
- [ ] Signatures/algorithms are verified with audited libraries and configurations.
- [ ] `exp`, `nbf`, `iat`, and clock skew are enforced.
- [ ] Expected subject/namespace/ServiceAccount are bound to issuer/cluster.
- [ ] If Pod-bound revocation is required, TokenReview vs. offline limits are addressed.
- [ ] TokenReview responses validate `authenticated`, audiences, and user—not just one boolean.
- [ ] Verifier outages fail safe per policy rather than failing open silently.
- [ ] JWKS/key rollovers and issuer changes have runbooks and tests.

### D. Access Permissions

- [ ] Kubernetes RBAC sets minimal verbs/resources/`resourceNames`/namespaces.
- [ ] `cluster-admin` and wildcard `get/list/watch secrets` are never granted to fix 403s.
- [ ] Backend federation role mappings evaluate issuer, `aud`, namespace, SA, and resource scope.
- [ ] Cloud STS/secret-manager permissions are restricted with separate TTLs.
- [ ] Multi-cluster identity never relies solely on matching SA names.
- [ ] Sidecars/agents requiring distinct permissions have separated mounts or Pods/SAs.
- [ ] Network egress/TLS/redirect policies prevent sending tokens to wrong endpoints.

### E. Pod/Runtime and Supply Chain

- [ ] Containers run non-root with minimal capabilities and `allowPrivilegeEscalation=false` where appropriate.
- [ ] Seccomp/LSM, read-only rootfs, and resource budgets are enforced.
- [ ] No unapproved `privileged`/`hostPath`/runtime-socket mounts exist.
- [ ] Raw JWTs never appear in Dockerfiles, build `ARG`/`ENV`, image layers, or source repositories.
- [ ] JWTs are never written to logs, traces, crash dumps, process arguments, or metric labels.
- [ ] Container images have SBOM/CVE/secret scans, signatures/provenance, and immutable digests.
- [ ] Effective PodSpecs are inspected post-admission/mutation, not only Git YAML.
- [ ] Every container holding a token `volumeMount` underwent inventory/authorization review.

### F. Rotation, Availability, and Incidents

- [ ] Tests verify T1→T2 token rotation without process restarts.
- [ ] Tests cover 401 expiry/reload/bounded retry and 403 authorization denials.
- [ ] Tests cover wrong audience, wrong issuer, wrong SA, and TokenReview outages.
- [ ] Apps avoid infinite liveness-restart loops during external credential backend errors.
- [ ] Monitoring tracks token expiry buckets, 401/403 rates, and TokenReview/JWKS errors.
- [ ] Secret/provider credential revocation plans exist for exposed source tokens.
- [ ] Limitations of offline verifiers post-Pod deletion are understood.
- [ ] Runbooks exist for bearer-token exfiltration, key rotation, and RBAC privilege drift.
- [ ] Logs/evidence are redacted with defined retention and least-privilege access.
- [ ] Exceptions carry owners, scopes, expiry dates, and re-verification schedules.

### G. Post-Rollout Verification

- [ ] Pods use the intended `serviceAccountName`, namespace, and new spec.
- [ ] Tokens mount at exact containers/paths and stay absent from unrelated containers.
- [ ] Verifier accepts **matching**-audience tokens and rejects mismatched-audience tokens.
- [ ] Backend policy grants access solely to permitted resources.
- [ ] Clients actually adopt rotated tokens, including over long-lived connections.
- [ ] Logs and metrics contain zero real JWTs.
- [ ] No 401 spikes occur around TTL expiration boundaries.
- [ ] Image digests and Pod security controls match approved releases.

## 39. Evaluation Rubric and Practice Report

### 39.1. Criteria

| Criterion | Meets standard when | Below standard when |
|---|---|---|
| SA identity | Distinguishes ServiceAccount, Pod binding, issuer, and subject | Calls tokens automatic admin permissions |
| TokenRequest | Knows requested TTL, actual `exp`, and volume projection | Assumes all tokens are legacy/non-expiring |
| Audience | Separates Kubernetes API and external relying parties with negative tests | Skips `aud` validation or reuses arbitrary tokens |
| Trust verifier | Checks issuer/JWKS/TokenReview, signature, time, subject | Decodes Base64URL and grants access |
| TTL | Understands expiry vs. revocation and separate backend STS TTLs | Believes JWT `exp` revokes all downstream access |
| Rotation | App reopens/reloads tokens without holding stale FD/ENV | Periodically restarts Pods to refresh |
| Secret projection | Understands valid `..data` and `subPath` update caveats | Deletes kubelet symlinks or defaults to `subPath` |
| RBAC | Minimal permissions by SA/namespace/resource/verb | Grants `cluster-admin` to fix 403 |
| Federation | Binds `issuer/audience/sub→backend role` | Trusts bare subject or token URL |
| Pod hardening | Non-root, scoped mounts, minimal capabilities, TLS/egress | Mounts tokens into all containers or runs privileged |
| Lab A/B | Synthetic claims tests and decode do not claim verification | Reports fake JWT as authenticated |
| Lab C/D | Rotation simulation and metadata-only Pod checks | Dumps raw JWT/Secret contents |
| Lab E/F | Safe optional TokenRequest, TokenReview fixtures | Prints real credentials or fails open |
| Lab G/H/I | Distinguishes two auth systems, incidents, and policies | Closes incident merely on token expiry |
| Evidence | Clear `PASS/FAIL/NOT_EXECUTED`, versions, scopes, and sources | Claims production testing from fixture runs alone |

### 39.2. Submission Template

~~~text
Lesson: workload-identities-004
Module: DEVSECOPS_CONTAINER_SECURITY
Lab environment: local Python / authorized Kubernetes test namespace
No production bearer token disclosed: YES / NO (if NO, escalate)

Workload identity:
  cluster and trusted issuer identifier:
  namespace / ServiceAccount / Pod UID:
  audience Kubernetes API (if needed):
  audience external relying party (if needed):
  requested TTL, observed time claims:
  TokenRequest/Pod binding context:

Trust verification:
  TokenReview or OIDC/JWKS mode:
  issuer and expected algorithm policy:
  audience/subject policy:
  RBAC scope / external backend role:
  offline revocation limitations:

Token lifecycle:
  volume mount path (metadata only):
  automount setting:
  subPath usage:
  client refresh/reopen behavior:
  401/403 recovery behavior:

Labs:
  A claims/expiry fixture: PASS / FAIL / NOT_EXECUTED
  B forged/decode-only illustration: PASS / FAIL / NOT_EXECUTED
  C symlink/FD rotation mock: PASS / FAIL / NOT_EXECUTED
  D Pod metadata read-only: PASS / FAIL / NOT_EXECUTED
  E optional authorized TokenRequest: PASS / FAIL / NOT_EXECUTED
  F TokenReview response fixture: PASS / FAIL / NOT_EXECUTED
  G RBAC/federation policy comparison: PASS / FAIL / NOT_EXECUTED
  H incident tabletop: PASS / FAIL / NOT_EXECUTED
  I policy fixture: PASS / FAIL / NOT_EXECUTED

Risks and remediation:
  findings:
  accepted exceptions and expiry:
  owner:
  verification evidence without token contents:
  remaining unknowns:
~~~

### 39.3. No Production Privileges Needed

Completing this lesson never requires invoking TokenRequest on production tokens. Without Kubernetes access, execute Labs A/B/C/F/G/H/I and analyze sample YAML for D/E, marking `NOT_EXECUTED`. Never attempt `kubectl exec` on someone else's Pod or request `cluster-admin`.

### 39.4. Lab Cleanup

Fixtures A/B/F/G/I use only Python dictionaries; Lab C uses `TemporaryDirectory`, cleaning up automatically on context exit. If running Lab E, delete **only your own `mktemp` file** after verifying the path; never use recursive delete commands. Keep tokens out of shell history/CI traces and never assume `rm` guarantees secure erasure.

## 40. References

ServiceAccount/TokenRequest/audience/rotation behavior depends on versions and issuer/API server configurations. Before applying in production, consult official documentation matching your **exact running version** and provider trust policies:

1. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — identity and use cases.
2. [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) — automount, `serviceAccountName`, and TokenRequest.
3. [Kubernetes — Service Accounts Administration](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/) — token/controller/binding administration and migration.
4. [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) — ServiceAccount token issuers/audiences and authN.
5. [Kubernetes — TokenRequest API](https://kubernetes.io/docs/reference/kubernetes-api/authentication-resources/token-request-v1/) — audience, expiration, bound objects.
6. [Kubernetes — TokenReview API](https://kubernetes.io/docs/reference/kubernetes-api/authentication-resources/token-review-v1/) — online verification and status.
7. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Role, RoleBinding, ClusterRole.
8. [Kubernetes — Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/) — `serviceAccountToken` projection, file paths, source configuration.
9. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — secret delivery/rotation, env vs. volume, security.
10. [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — `subPath` and update caveats.
11. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, `fsGroup`, capabilities.
12. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Restricted/Baseline/Privileged.
13. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — egress/network trust limits.
14. [Kubernetes — Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — credential handling and RBAC.
15. [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519) — `iss`, `aud`, `exp`, and NumericDate.
16. [RFC 7517 — JSON Web Key](https://www.rfc-editor.org/rfc/rfc7517) — JWKS public keys.
17. [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725) — preventing algorithm confusion and trust misconfigurations.
18. [OpenID Connect Discovery](https://openid.net/specs/openid-connect-discovery-1_0.html) — issuer metadata and key discovery.
19. [SPIFFE](https://spiffe.io/docs/latest/spiffe-about/overview/) — service-to-service workload identities, distinct from default Kubernetes JWTs.
20. [OWASP — Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — minimizing runtime privileges.
21. [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — credential lifecycles and leak prevention.
22. [Docker — Build Secrets](https://docs.docker.com/build/building/secrets/) — keeping tokens out of image build contexts/layers.

## 41. Summary: Tokens Must Match Target, Time, and Permissions

Projected ServiceAccount tokens let Kubernetes issue **time-bound credentials** to workloads instead of forcing every application to store long-lived static secrets. Yet the model stays secure only when **issuer, consuming workload, and receiving service** all enforce clear trust contracts.

Nine principles to remember:

1. **ServiceAccount is identity, JWT is credential, RBAC/backend policy is permission.** Authenticating a token does not permit every operation.
2. **Exact audience is mandatory.** The Kubernetes API and every external relying party maintain separate audience/trust policies. Never share one bearer token across all endpoints.
3. **Issuer, signature, and subject must be verified independently.** Base64URL decoding is not authentication; verifiers need trusted JWKS/TokenReview, expected algorithms, `iss`, `aud`, `sub`, and time claims.
4. **Requested TTL differs from actual TTL.** `expirationSeconds` is governed by API server policy; verify `exp` and clocks rather than assuming exact one-hour or infinite lifetimes.
5. **Kubelet refresh does not equal app refresh.** Projected files swap via the `..data` symlink; processes holding stale JWTs or FDs still hit 401s post-expiry. Test reopening and reloading.
6. **Expiration differs from revocation.** Deleting a Pod or revoking RBAC alters tokens/permissions per API server rules, yet offline verifiers and downstream STS credentials may remain valid under their own TTLs/caches.
7. **Issue only needed tokens.** Set `automountServiceAccountToken: false` for workloads needing no API tokens, use explicit projections for external audiences, scope mounts narrowly, and assign SAs/RBAC per workload.
8. **Protect bearer credentials like secrets.** Never put JWTs into images/ENV/logs/tickets; use TLS, egress controls, non-root/minimal privileges, audits, and incident response.
9. **Close decisions with evidence.** Inspect effective PodSpecs, TokenRequest/TokenReview/JWKS policies, app reload, negative audience tests, 401/403 metrics, and credential exchange audits; never report PASS from fixture checks alone.

In **DEVSECOPS_CONTAINER_SECURITY**, the most important operational question is not **"Does the Pod have a token?"**, but rather **"Which issuer minted the token, which workload is it bound to, which audience is it meant for, how long is it valid, who verifies and authorizes it, and what happens when it leaks, expires, or is rotated by kubelet?"**
