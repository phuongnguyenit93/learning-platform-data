# Handling Token Expiration, Pod Restarts, and Re-Login with Spring Vault

## 1. Why Does This Problem Matter?

In the **Kubernetes and JWT** chapter of the **SPRING_VAULT** module, a Java application typically runs inside a Pod, uses a Kubernetes ServiceAccount JWT to authenticate to HashiCorp Vault, and receives a **Vault client token**. The application then uses `VaultTemplate` to read KV secrets, request Transit encryption, or obtain other sensitive data per granted policies.

Pod and token lifecycles are not synchronized: a Pod can outlive a JWT, a Vault token can expire while the Pod keeps running, Vault connectivity can drop briefly, or a Pod can be replaced during a rollout. If the app reads the JWT once at startup or tries to hold onto an old Vault token forever, re-login will fail or secret-read requests will hit authentication errors.

This lesson explains how to maintain authentication safely in those situations. After studying it, you will be able to:

- Distinguish the lifetimes of a Kubernetes ServiceAccount JWT, a Vault client token, and a dynamic secret lease.
- Configure a projected ServiceAccount token so the kubelet rotates it automatically, while having Spring Vault read the **current JWT** on each login.
- Use Spring Cloud Vault or `LifecycleAwareSessionManager` to maintain the Vault session, renew tokens, and re-authenticate when needed.
- Handle Pod restarts/rollouts, `401`/`403` errors, TokenReview failures, and temporary Vault unavailability.
- Design tests, logs, metrics, and readiness checks for applications using Vault in Kubernetes.

> **Consistent assumption:** Vault has the **Kubernetes auth method** enabled at mount `auth/kubernetes`, the app uses `ServiceAccount` `payments-app` in namespace `payments`, and the Vault role is `payments-read`. Environment, mount, and secret names in examples are illustrative values.

## 2. Three Lifecycles to Distinguish

| Component | Who issues it? | What is it used for? | When it expires or becomes invalid |
|---|---|---|---|
| **Kubernetes ServiceAccount JWT** | Kubernetes TokenRequest API; kubelet can request and mount the token | Proof of Pod identity sent to `auth/kubernetes/login` | Kubelet rotates the projected token; the next Vault login must read the new JWT. Old JWTs can be rejected upon expiration or when the bound Pod/ServiceAccount is deleted. |
| **Vault client token (`LoginToken`)** | Returned by Vault after successful authentication with a Kubernetes JWT | Sent in `VaultTemplate` requests to KV, Transit, PKI, etc. per Vault policy | If renewable, the session manager attempts to renew it. When non-renewable, revoked, or expired, re-login is needed using a valid JWT. |
| **Dynamic secret lease** | Vault secrets engine, e.g., database/PKI | Defines lifetime and renew/revoke capability **of the issued secret** | Secrets must be renewed or re-issued per the engine's contract; renewing the Vault client token does not automatically extend all dynamic secret leases. |

Beyond those three, a **reviewer JWT** may be used by Vault to call the Kubernetes `TokenReview` API. If the reviewer JWT expires, **all new Kubernetes logins** can fail even when application Pod JWTs remain valid. That is a configuration failure between Vault and Kubernetes, not an application-specific token bug.

### A Normal Login Cycle

```mermaid
sequenceDiagram
    participant K as Kubernetes / kubelet
    participant A as Java Pod / Spring Vault
    participant V as Vault Kubernetes auth
    participant R as Kubernetes TokenReview API

    K->>A: Mount ServiceAccount JWT as a file in Pod
    A->>A: Read current JWT from file
    A->>V: POST /v1/auth/kubernetes/login (role, jwt)
    V->>R: TokenReview JWT per reviewer config
    R-->>V: Valid JWT, valid ServiceAccount/namespace/audience
    V-->>A: Vault client token + TTL + renewable + policies
    A->>V: VaultTemplate calls secrets engine with Vault token
    V-->>A: Data per ACL
    Note over A,V: SessionManager tracks TTL, renews or re-logs in
    K->>A: Rotate JWT file before expiration
    Note over A: Next login reads updated file contents
```

**Core point:** a Kubernetes JWT is **not** a Vault client token. The kubelet replacing the JWT file does not automatically cancel an active Vault token; likewise, `renew`-ing a Vault token does not extend the Kubernetes JWT's lifetime. Each component has its own issuance, verification, and refresh mechanisms.

## 3. Expiration and Rotation Mechanics of Kubernetes ServiceAccount JWTs

Modern Kubernetes supports **projected ServiceAccount tokens** with claims such as `sub`, `iss`, `aud`, `exp`, and Pod/ServiceAccount binding info. The kubelet fetches the token via the TokenRequest API, writes it to a projected volume, and refreshes it as it approaches expiration. According to Kubernetes documentation, the kubelet begins trying to rotate a token when it has passed roughly **80% of its TTL or is older than 24 hours**. This is kubelet behavior, not a guarantee that the app will definitely receive a fresh token if the API server is failing.

A projected token can be created with audience `vault` and a requested TTL of 3,600 seconds. Kubernetes can determine the actual lifetime based on cluster configuration; applications should not hard-code expiration times from the requested value.

At the filesystem level, Kubernetes updates projected volumes by switching a symlink target so the application sees the active token file. Therefore:

- On each **re-login**, the application must **open and re-read the JWT file path** rather than holding onto a JWT string or file descriptor read at startup.
- Never copy the JWT into an environment variable, ConfigMap, another static file, or a Java `static final String` field for long-term use.
- Never log JWTs, Vault client tokens, or secret values. Log only non-sensitive details like phase, error type, request ID, and timestamp.
- A token with a Vault audience should be used strictly for its intended purpose. The JWT's audience must match the Vault role requirements and cluster verification setup.

If using the **Vault JWT/OIDC auth method** instead of the **Vault Kubernetes auth method**, verification rules differ: JWT/OIDC auth checks signatures/claims via OIDC/JWKS and normally **does not call the Kubernetes TokenReview API on each login**. That affects detection of Pods deleted before JWT expiration. The configurations below target the **Kubernetes auth method**.

## 4. Configuring a Kubernetes Projected Token for the Pod

The YAML below creates a ServiceAccount and a minimal Deployment. The Pod mounts only the Vault-dedicated JWT at `/var/run/secrets/vault/token` and does not need the default ServiceAccount JWT mounted for this purpose.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payments-app
  namespace: payments
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: payments
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      serviceAccountName: payments-app
      automountServiceAccountToken: false
      containers:
        - name: payments-api
          image: registry.example.invalid/payments-api:demo
          volumeMounts:
            - name: vault-auth-token
              mountPath: /var/run/secrets/vault
              readOnly: true
      volumes:
        - name: vault-auth-token
          projected:
            sources:
              - serviceAccountToken:
                  path: token
                  audience: vault
                  expirationSeconds: 3600
```

Here `automountServiceAccountToken: false` disables the default mount, while the `vault-auth-token` projected volume is declared explicitly. File permissions must match the user running the container; use a dedicated service account and a Vault policy restricted to the exact secret paths needed. The image name is a placeholder only, not a directly deployable image.

Conditions to verify before deployment:

1. The Kubernetes cluster supports projected ServiceAccount tokens, and the Pod actually sees the file at the configured path.
2. Audience `vault` in the projected JWT matches the audience required by the Vault role; if using another audience, configure both sides consistently.
3. Vault can reach the Kubernetes API to call TokenReview and has a reviewer identity with the necessary permissions.
4. The Vault role binds specifically to `payments-app` / `payments`, avoiding broad wildcards across all service accounts or namespaces.

Example creating the role in **Vault** (assuming Kubernetes auth config is already set up and policy `payments-kv-read` exists):

```bash
vault write auth/kubernetes/role/payments-read \
  bound_service_account_names=payments-app \
  bound_service_account_namespaces=payments \
  audience=vault \
  token_policies=payments-kv-read \
  token_ttl=20m \
  token_max_ttl=1h
```

The policy granted to the Vault client token should include only necessary permissions, e.g., `read` on `kv-app/data/payments/config`. **Kubernetes RBAC** governs Kubernetes API access, whereas **Vault policies** govern secrets engines; these two authorization layers are independent. The Kubernetes reviewer must have permission to call `TokenReview` (usually via `system:auth-delegator`) per your system architecture.

## 5. Spring Cloud Vault: Configuration for Token Lifecycle

If the application uses Spring Cloud Vault with a Spring-managed `VaultTemplate`, the main configuration lives in `application.yml`:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.example.internal:8200
      authentication: KUBERNETES
      kubernetes:
        kubernetes-path: kubernetes
        role: payments-read
        service-account-token-file: /var/run/secrets/vault/token
      session:
        lifecycle:
          enabled: true
          refresh-before-expiry: 10s
          expiry-threshold: 20s
```

Explanation:

| Property | Meaning |
|---|---|
| `spring.cloud.vault.authentication=KUBERNETES` | Uses the Pod's ServiceAccount JWT to log in to Vault under the role. |
| `kubernetes.kubernetes-path` | Mount of the Kubernetes auth method; `kubernetes` is the default example. |
| `kubernetes.role` | Vault role name used at `/auth/kubernetes/login`. |
| `kubernetes.service-account-token-file` | JWT path **maintained by the kubelet**; must match the Pod's `volumeMount`. |
| `session.lifecycle.enabled` | Enables Vault login token lifecycle management; enabled by default in Spring Cloud Vault. |
| `refresh-before-expiry` | Lead time before expiration when renewal is attempted on the Vault token. |
| `expiry-threshold` | Threshold below which a session token is considered to have insufficient remaining TTL; should be greater than `refresh-before-expiry`. |

`refresh-before-expiry: 10s` and `expiry-threshold: 20s` are illustrative parameters. Tune them based on the actual TTL issued by your Vault role, network latency, and error behavior. Do not set a refresh window almost as large as a very short token's entire TTL.

Spring Cloud Vault typically uses `LifecycleAwareSessionManager` to manage login, renewal, and re-login. While the Vault client token remains renewable, the session manager attempts scheduled renewal; if the token expires or cannot be renewed and state is cleared, the next retrieval of a session token triggers a fresh login. A fresh login requires a **currently valid Kubernetes JWT**. A prolonged network outage can still cause login to fail; lifecycle configuration does not guarantee every request will always succeed. Consult behavior for your exact Spring Vault/Spring Cloud Vault version.

> If the application uses only **Spring Vault Core** without Spring Cloud Vault auto-configuration, you must configure `ClientAuthentication` and an appropriate `SessionManager` yourself. Do not replace this lifecycle with a static Vault token hard-coded or placed in an environment variable.

## 6. Spring Vault Core: Always Read the Current JWT at Login

Spring Vault provides `KubernetesAuthenticationOptions` and `KubernetesServiceAccountTokenFile` to read the JWT from a file inside the Pod. When wiring `ClientAuthentication` manually, a method in a configuration extending `AbstractVaultConfiguration` can use:

```java
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.KubernetesAuthentication;
import org.springframework.vault.authentication.KubernetesAuthenticationOptions;
import org.springframework.vault.authentication.KubernetesServiceAccountTokenFile;

@Override
public ClientAuthentication clientAuthentication() {
    KubernetesAuthenticationOptions options =
            KubernetesAuthenticationOptions.builder()
                    .path("kubernetes")
                    .role("payments-read")
                    .jwtSupplier(new KubernetesServiceAccountTokenFile(
                            "/var/run/secrets/vault/token"))
                    .build();

    // vaultClient() is provided by AbstractVaultConfiguration
    // in newer Spring Vault versions.
    return new KubernetesAuthentication(options, vaultClient());
}
```

This is a **method excerpt** from a Spring Vault configuration class, not a standalone Java file. `vaultClient()` and `KubernetesAuthentication` constructors can vary across Spring Vault lines; this example follows modern APIs, while older versions use `RestOperations`. With Spring Cloud Vault, prefer the auto-configuration in the previous section to avoid declaring two competing authentication/session beans.

`KubernetesServiceAccountTokenFile` acts as a `Supplier<String>` reading the credential from the resource. The key invariant is a **supplier backed by the rotating token file**, rather than calling `Files.readString(...)` once when creating the bean and feeding a static string into every login. After an old session expires, `KubernetesAuthentication` must receive the JWT currently present at the active file path.

### Application State Flow

```mermaid
stateDiagram-v2
    [*] --> Booting: Pod created
    Booting --> LoggedIn: Valid JWT, Vault login succeeds
    Booting --> AuthUnavailable: Missing JWT or Vault login error
    LoggedIn --> LoggedIn: Vault token valid or renewed
    LoggedIn --> ReauthRequired: Vault token expired / revoked / renew failed
    ReauthRequired --> LoggedIn: Read fresh JWT, login succeeds
    ReauthRequired --> AuthUnavailable: Expired JWT, wrong policy, TokenReview/Vault error
    AuthUnavailable --> LoggedIn: Bounded retry, auth recovered
    LoggedIn --> [*]: Pod stopped / app shutdown
    AuthUnavailable --> [*]: Pod stopped
```

In production apps, `AuthUnavailable` should be reflected through serving readiness/status and appropriate error responses. Do not force every Vault outage to trigger immediate Kubernetes Pod restarts; the fault could be a shared Vault, TokenReview, or network incident.

## 7. Scenario 1: Vault Client Token Expires While the Pod Keeps Running

Suppose the Vault role issues a Vault token with a 20-minute TTL, while the projected Kubernetes JWT has a requested 60-minute TTL. The application reads a KV secret at minute 2; approaching minute 20, there are three possibilities:

1. **Vault token is renewable and renews successfully:** the session manager sends a renewal request, receives an updated TTL, and continues using the session. No new Kubernetes JWT is needed solely to renew a Vault token.
2. **Vault token cannot be renewed or has expired:** the session manager discards the old session and performs a fresh Kubernetes login when needed. Each login must re-read the JWT from the projected file, as the original JWT may have been replaced by the kubelet.
3. **Vault or Kubernetes TokenReview is failing:** both renewal and new login may fail. Requests needing secrets may fail until infrastructure recovers; observability, bounded retries, and operational recovery procedures are required.

Illustrative timeline:

| Time | Event | How the app handles it |
|---|---|---|
| T+0 | Pod receives JWT A; Vault login issues token V1 | Session manager holds V1. |
| T+19 min | V1 nears TTL expiration | Attempts renewal if permitted and within TTL caps. |
| T+48 min | Kubelet may have replaced JWT A with JWT B | File path stays the same; contents have changed. |
| T+65 min | Session manager needs a new login | Reads JWT **B or another current JWT** and receives Vault token V2. |

Timestamps are illustrative only. Actual TTLs and rotation/renewal timing depend on Kubernetes, the Vault role, auth method, and system latency. `token_max_ttl`, `token_explicit_max_ttl`, or Vault policies can block renewal past limits; a fresh login at that point is normal.

**Do not build unbounded retries directly in the request path** with `while(true)` or call `/auth/kubernetes/login` on every KV read. The session manager already shares Vault tokens across requests and synchronizes token acquisition. For services with multiple replicas, rate-limit retries and apply exponential backoff with jitter on transient errors to avoid a simultaneous login storm when Vault recovers.

## 8. Scenario 2: Pod Restart, Rollout, or Replacement

When a Pod is deleted and a new Pod is created by a Deployment, it has its **own lifecycle and ServiceAccount token**. Even though the ServiceAccount name/namespace stay the same, the new token may be bound to the new Pod. The old process's Vault client token **does not need to be—and should not be—shared** with the new Pod.

Expected sequence:

1. The scheduler creates the new Pod and the kubelet mounts the projected ServiceAccount JWT at the configured path.
2. The Spring application starts; no Vault session exists yet, starting a fresh authentication cycle.
3. `KubernetesAuthentication` reads the mounted JWT and sends `role` + `jwt` to Vault's `auth/kubernetes/login`.
4. Vault verifies the JWT via Kubernetes TokenReview, checks ServiceAccount, namespace, and audience against the role, and issues a new Vault client token.
5. The application reads required secrets before becoming ready to serve traffic; readiness transitions accordingly.

During a graceful shutdown, the session manager may revoke the old session's Vault **service token** on exit. If a Pod is killed or a node loses power, do not assume the old Vault token was revoked instantaneously: it may remain valid until its TTL expires or Vault revokes it. Tight TTLs and least-privilege policies mitigate those cases.

### Readiness and Liveness

- **Readiness** reflects whether the Pod can handle requests requiring Vault/secrets. Before required credentials are obtained, the Pod can stay `NotReady` rather than taking traffic and failing in bulk.
- **Liveness** should check whether the process itself is alive, avoiding direct dependence on Vault availability. If Vault suffers a brief outage, coupling liveness tightly to Vault triggers restart loops across all replicas.
- **Startup probes** can help if startup must load config/secrets via Vault and needs extra time. If Spring Config Data import requires fetching Vault data before starting the web server, a Vault error at bootstrap can fail app startup; size retry/restart policies and startup timeouts for production needs.

To observe a rollout (without printing tokens):

```bash
kubectl -n payments rollout restart deployment/payments-api
kubectl -n payments rollout status deployment/payments-api
kubectl -n payments get pods -l app=payments-api
kubectl -n payments logs deployment/payments-api --since=10m
```

In production, run `rollout restart` only with operational intent; to test restarts, use an isolated namespace. Logs should show login/renewal progress, successes, or failures **without exposing JWTs, `X-Vault-Token`, KV data, or lease credentials**.

## 9. Scenario 3: Expired JWT or Broken TokenReview

This scenario is easily mistaken for an expired Vault client token. When `auth/kubernetes/login` fails, examine **two identities** that could have expired:

| Root cause | Symptoms | Check and resolution |
|---|---|---|
| App uses an **old JWT** that was rotated away | First login succeeds; re-login fails hours later even though the file on disk changed | Verify the supplier re-reads the file on every login; remove static JWT caching. |
| Kubelet fails to rotate the JWT | Token file expired; Pod cannot log in once Vault token TTL expires | Check token volume and Kubernetes API/kubelet health; restore rotation. |
| JWT `aud` mismatches Vault role | `login` rejected immediately or after config change | Compare `audience` in the projected volume and Vault Kubernetes auth role; check TokenReview audience. |
| ServiceAccount/namespace mismatches role | Vault rejects JWT despite valid signature | Compare SA name, namespace, and Vault role constraints. |
| Vault's **reviewer JWT** expired | Multiple Pods fail new logins simultaneously; Pods holding valid Vault tokens may keep working | Check `auth/kubernetes/config`, TokenReview `system:auth-delegator` permissions, reviewer JWT lifetime, and Kubernetes API connectivity. |
| Old Pod deleted while its JWT is reused | Login with a JWT bound to the deleted Pod fails | New Pods must use their own fresh tokens; never cache/copy an old Pod's JWT. |

When Vault runs **inside Kubernetes**, HashiCorp's docs explain that supported Vault versions can use the local service account token as reviewer and re-read the file periodically; avoid storing a static short-lived reviewer JWT in config. When Vault runs outside the cluster, design a dedicated way to supply and refresh reviewer credentials, or configure a TokenReview model matching your RBAC requirements. Do not grant `system:auth-delegator` broadly to all workloads when the architecture only needs one dedicated reviewer.

One way to verify the **presence** of the JWT file inside a container without printing its contents:

```bash
kubectl -n payments exec deployment/payments-api -- \
  sh -c 'test -s /var/run/secrets/vault/token && echo token-file-present'
```

This command only works if the image includes `sh` and the active user has read permission. Never `cat` the token file or ship the JWT to monitoring systems for debugging. If you must inspect `aud`/`exp` claims, do so in a controlled environment with tooling that does not log tokens and displays only the needed fields.

## 10. Error Handling at the Boundary of VaultTemplate and Application Services

The application may encounter `VaultException` and exceptions related to HTTP status, network, or authentication from Spring Vault. `401` and `403` should usually be investigated alongside **which request failed**: `auth/kubernetes/login`, `auth/token/renew-self`, or a post-login KV/Transit/PKI request. Status code alone is not enough to conclude the JWT expired.

| Failure location | Common cause | Appropriate action |
|---|---|---|
| `auth/kubernetes/login` | Expired JWT, audience/role mismatch, reviewer error, Vault cannot reach Kubernetes API | Separate transient vs. config errors; check JWT file, role, TokenReview, Vault audit. |
| `auth/token/renew-self` | Non-renewable Vault token, exceeded max TTL, revoked token, brief Vault outage | Let session manager handle invalidation/re-login; do not create an infinite renew loop. |
| `kv-app/data/...` after login | Expired Vault token or policy lacks `read` | Verify session lifecycle and Vault ACLs. A post-login `403` may be missing permissions, **do not assume JWT expiration automatically**. |
| Requests time out in bulk | Vault, DNS, TLS, or cluster network outage | Reasonable timeouts, backoff retries, and metrics; maintain accurate readiness. |
| Connects fine, `404` on secret | Secret path/mount does not exist or secret was deleted | Handle as a data/config error; re-logging in normally will not fix it. |

Java handling guidelines:

1. **Let Spring Vault manage tokens:** do not catch every `VaultException` yourself and send `auth/kubernetes/login` with a cached JWT.
2. **Classify errors:** authentication/authorization differs from timeouts or missing secrets; log error codes and normalized request paths while avoiding sensitive values.
3. **Bounded retries:** apply at the business boundary for safe read requests during transient errors, with exponential backoff, jitter, and an overall deadline. Evaluate idempotency separately for write/Transit/PKI operations.
4. **Fail by policy:** if a required secret is unavailable, never fall back to a hard-coded secret or bypass access controls. Refuse sensitive operations until recovery.

Enabling token lifecycle does not automatically update values already injected into `@Value` or secret copies cached in application memory. **Vault client token**, **KV secret rotation**, and **dynamic secret lease renewal** are three distinct flows. For dynamic leases, look at `SecretLeaseContainer` or dedicated refresh mechanisms, and for KV configuration loaded into the Spring Environment, design a reload strategy aligned with your requirements.

## 11. Monitoring, Alerting, and Operational Safety

Track enough signal to answer: "is the failure caused by the Vault token, Kubernetes JWT, TokenReview, or the network?"

| Signal | How to use it |
|---|---|
| Success/failure rate of `auth/kubernetes/login` | Detects SA/role/audience binding errors, reviewer JWT failures, or Vault connectivity issues. |
| Renewal success/failure rate and re-login counts | Separates routine renewals from spikes in re-authentication. |
| Aggregate remaining Vault token TTL | Detects tokens nearing expiration abnormally; never export token values/accessors as metric labels. |
| Readiness and restart counts by Deployment/namespace | Pinpoints concentrated failures after rollouts or Vault outages. |
| Vault audit logs and request IDs | Trace actor, auth path, and error code per audit access rules; avoid exposing raw audit payloads in broad dashboards. |
| TokenReview failures on Vault/Kubernetes API | Confirms failures in the reviewer token, RBAC, or Kubernetes endpoint. |

Metrics should use low-cardinality labels such as `operation=login|renew|read`, `result=success|failure`, `namespace`, `service`, and `reason_category`. Never use JWTs, Vault tokens, full secret paths containing personal data, or request IDs as metric labels, as doing so risks leaks and excessive cardinality.

Alert when login failures rise continuously, especially when occurring **simultaneously across multiple replicas/namespaces**; that signals a Vault Kubernetes auth, reviewer, or Kubernetes API issue. A single replica failing after restart points instead to that Pod's configuration, ServiceAccount, volume mount, or networking.

## 12. Practice and Integration Testing

In a test namespace with Vault and Kubernetes auth configured, verify at least the following scenarios. Use sample secrets, roles, and policies isolated from production.

| Test case | How to reproduce | Expected result |
|---|---|---|
| Initial login | Create Deployment using projected JWT and right role | `VaultTemplate` reads the policy-permitted secret; Pod becomes Ready after fetching required data. |
| Vault token nearing expiration | Role has short TTL in test and allows renewal | Session manager renews before expiry; app continues serving reads. |
| Re-login when token cannot renew | Role uses short TTL/max TTL, or test token revoked in a controlled way | Session manager creates a new session using a **still-valid** JWT; app resumes reading secrets. |
| Kubelet rotates JWT | Lower `expirationSeconds` in test namespace per cluster limits, observe across cycles | After JWT rotation, subsequent re-login succeeds because the supplier reads the current file. |
| Pod restart/rollout | `kubectl rollout restart` on test Deployment | New Pod gets a new JWT and Vault token without copying the old Pod's token. |
| Temporary Vault outage | Block Vault connectivity in a controlled test environment | Logs/metrics reflect errors without leaking tokens; retries are bounded and readiness reflects serviceability. |
| Wrong role or missing Vault policy | Switch to a role not bound to the SA/namespace or remove `read` permission in test | Login or secret read is denied at the exact right layer without granting extra privileges. |
| Broken reviewer token/RBAC | Disable TokenReview permission on a dedicated test Vault config | Multiple new logins fail; system distinguishes reviewer outage from a single Pod's JWT file. |

Simple Spring Boot Test example **for a successful read only**. The test must run in an environment able to reach Vault, with `VaultTemplate` configured for Kubernetes auth and a KV v2 mount `kv-app` containing dummy key `payments/config`:

```java
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.core.VaultTemplate;

@SpringBootTest
class KubernetesVaultAuthenticationIT {

    @Autowired
    VaultTemplate vaultTemplate;

    @Test
    void authenticatesWithServiceAccountAndReadsKv() {
        var kv = vaultTemplate.opsForVersionedKeyValue("kv-app");

        var response = kv.get("payments/config");

        assertNotNull(response, "Sample secret must exist and be readable");
    }
}
```

The test above **does not by itself prove** JWT rotation, renewal, re-login, or Pod restarts. To verify those lifecycles, run long-lived tests or orchestration on a test cluster, observe authentication events, and verify secret reads still succeed after each scenario. Never build tests by modifying real production workload JWTs, disabling policies, or printing tokens to inspect them.

### Deployment Acceptance Checklist

- [ ] Pod uses the right ServiceAccount/namespace; projected token has an audience matching the Vault role.
- [ ] JVM can read the active token file; no static JWT caching at startup.
- [ ] Spring Vault/Cloud Vault has token lifecycle management enabled; renewal and re-login are tested with short TTLs in a test environment.
- [ ] New Pods log in independently after rollouts; no Vault token sharing between old and new Pods.
- [ ] Policy `403` errors are distinguished from login errors caused by JWT/audience/TokenReview.
- [ ] Readiness, timeouts, retries, and alerts function properly during Vault/Kubernetes API outages.
- [ ] No logs or metrics contain JWTs, Vault tokens, or secret values; roles/policies follow least privilege.
- [ ] Secrets/leases have their own refresh strategies instead of relying on Vault client token renewal to extend every resource.

## 13. Knowledge Summary

In SPRING_VAULT, for a Java application to keep accessing HashiCorp Vault via `VaultTemplate` when tokens expire or Pods are replaced, **three consecutive links** must hold: the kubelet maintains the ServiceAccount JWT, `KubernetesAuthentication` reads the **current** JWT at login time, and `SessionManager` renews or re-issues the Vault client token along its lifecycle. When a Pod restarts, the app performs a fresh authentication with the new Pod's JWT; when the JWT rotates, the next login must read the new token file. Least-privilege policies, TokenReview checks, error monitoring, and testing on isolated clusters enable reliable production operations.

## References

- Spring Cloud Vault — [Kubernetes authentication](https://docs.spring.io/spring-cloud-vault/reference/authentication.html).
- Spring Cloud Vault — [Session token lifecycle management](https://docs.spring.io/spring-cloud-vault/docs/current/reference/html/#vault.authentication.session-lifecycle).
- Spring Vault — [Authentication methods: Kubernetes](https://docs.spring.io/spring-vault/reference/vault/authentication.html).
- Spring Vault API — [`LifecycleAwareSessionManager`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html).
- Spring Vault API — [`KubernetesServiceAccountTokenFile`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/KubernetesServiceAccountTokenFile.html).
- HashiCorp Vault — [Kubernetes auth method](https://developer.hashicorp.com/vault/docs/auth/kubernetes).
- HashiCorp Vault — [Kubernetes auth HTTP API](https://developer.hashicorp.com/vault/api-docs/auth/kubernetes).
- Kubernetes — [ServiceAccount tokens](https://kubernetes.io/docs/concepts/security/service-accounts/) and [projected service account token](https://kubernetes.io/docs/reference/kubernetes-api/core/pod-v1/#ServiceAccountTokenProjection).
