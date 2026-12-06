# Reactive Support Limits of Each Authentication Mechanism

## 1. Problem Statement: Does Using WebFlux Mean All Cloud Authentication Is Reactive?

In the **SPRING_VAULT** module, Java applications must prove their workload identity to HashiCorp Vault before using `VaultTemplate` to read KV secrets, manage tokens/leases, call Transit encryption, or use PKI. When running on **Spring WebFlux**, choosing a cloud authentication method also affects non-blocking execution behavior.

Spring Vault provides both synchronous APIs (`VaultOperations`/`VaultTemplate`) and reactive APIs (`ReactiveVaultOperations`/`ReactiveVaultTemplate`). However, **Vault supporting an authentication method does not mean Spring Vault implements it fully reactively**. Some mechanisms must call a metadata service or cloud SDK to gather identity proof; a mechanism may log in to Vault synchronously yet lack `AuthenticationSteps` for reactive authentication infrastructure.

Lesson objectives:

- Explain the roles of `ClientAuthentication`, `AuthenticationStepsFactory`, `AuthenticationStepsOperator`, and reactive sessions in the login flow.
- Compare reactive limits across **AWS EC2, AWS IAM, Azure MSI, GCP GCE, and GCP IAM**; relate to Kubernetes and AppRole when designing workload authentication.
- Distinguish between a *reactive API*, an *authentication flow with reactive support*, and *truly non-blocking end-to-end execution*.
- Choose integration, testing, error-handling, and monitoring strategies so apps do not stall when refreshing Vault tokens.

> Compatibility scope depends on Spring Vault, Spring Cloud Vault, cloud library versions, and deployment settings. Examples below reflect APIs documented for Spring Vault 4.x / Spring Cloud Vault 5.x; on older releases, verify against the Javadoc of the exact running version.

## 2. Three Layers to Distinguish

| Layer | Spring Component | Question to Answer |
| --- | --- | --- |
| **Accessing Vault** | `VaultTemplate` or `ReactiveVaultTemplate` | Does the app call KV/Transit/PKI via blocking calls or return `Mono`/`Flux`? |
| **Obtaining a token from workload identity** | `ClientAuthentication`, `AuthenticationStepsFactory`, `AuthenticationStepsOperator` | Can the auth mechanism be expressed as steps executed by a reactive executor? |
| **Holding the token across the session lifecycle** | `SessionManager` or `ReactiveSessionManager` (e.g., `ReactiveLifecycleAwareSessionManager`) | How is the token reused, renewed, and re-authenticated, and does it introduce blocking onto the event loop? |

`ClientAuthentication` is the synchronous login contract, typically supplying a `VaultToken`. Many implementations also implement `AuthenticationStepsFactory`: building an `AuthenticationSteps` chain describing credential retrieval, payload preparation, and login submission. `AuthenticationStepsOperator` runs that chain in a reactive pipeline to supply the token. `ReactiveVaultTemplate` uses an appropriate token supplier or reactive session manager when calling Vault.

```mermaid
flowchart LR
    W[WebFlux workload] --> R[ReactiveVaultOperations]
    R --> S[ReactiveSessionManager]
    S --> A[AuthenticationStepsOperator]
    A --> C[AuthenticationStepsFactory]
    C --> I[AWS / Azure / GCP / Kubernetes identity]
    I --> V[Vault auth login]
    V --> T[Vault token]
    T --> S
    S --> R
    R --> K[KV / Transit / PKI HTTP API]
```

The diagram shows logical roles, not that every step happens on every request: **the session manager retains and renews the token**, so the app should not re-login to Vault on every secret read.

In this lesson, **reactive-compatible** means the mechanism can participate in the `AuthenticationSteps` flow Spring Vault uses for reactive authentication. That **does not guarantee every internal operation is non-blocking**: SDK credential providers, file reads, cryptographic signing, DNS, instance metadata queries, or custom hooks still need separate verification.

## 3. Reactive Support Matrix Across Cloud Auth Methods

| Mechanism / Spring Class | Proof Sent to Vault | `AuthenticationStepsFactory` | Usable in Standard Reactive Flow | Notable Limitations |
| --- | --- | --- | --- | --- |
| **AWS EC2** — `AwsEc2Authentication` | Instance identity document/PKCS#7 from EC2 metadata; optionally with nonce | Yes | **Yes** | Depends on EC2 IMDS, nonces, and identity documents; verify metadata retrieval and nonce lifecycle. |
| **AWS IAM** — `AwsIamAuthentication` | STS `GetCallerIdentity` request signed with AWS Signature V4 | Yes | **Yes** | Fetches/refreshes AWS credentials and signs via AWS SDK; specific credential providers may use synchronous APIs. |
| **Azure MSI** — `AzureMsiAuthentication` | Managed identity JWT and VM environment metadata | Yes | **Yes** | Depends on Azure instance metadata/identity token service, managed identity permissions, and Vault role bindings. |
| **GCP GCE** — `GcpComputeAuthentication` | Identity JWT from GCE metadata service | Yes | **Yes** | Requires an environment providing GCE identity tokens and a Vault role matching instance/service account. |
| **GCP IAM** — `GcpIamCredentialsAuthentication` | JWT signed via IAM Credentials API `signJwt` | **No** | **Not supported via standard `AuthenticationSteps`** | Google OAuth 2 token + IAM Credentials SDK have synchronous lifecycle/token APIs; explicitly documented as a limit in Spring Vault. |

This matrix describes **available client implementations**, not whether the Vault server supports the mechanism. For instance, Vault accepts GCP IAM logins via `auth/gcp/login`, yet Spring Vault's `GcpIamCredentialsAuthentication` implementation does not expose `AuthenticationSteps` for reactive login. Older releases named it `GcpIamAuthentication`; when upgrading, check replacement APIs and deprecation status.

> **Key takeaway:** AWS EC2/IAM, Azure MSI, and GCP GCE can participate in reactive authentication flows; **GCP IAM is the prominent exception**. Do not infer from having `spring-boot-starter-webflux` that every Vault login method automatically becomes non-blocking.

### 3.1. AWS EC2: Identity Document and the Nonce Issue

AWS EC2 auth relies on an instance identity document and AWS-signed proof instead of storing static AWS access keys in the app. On login, Vault verifies the identity and role bindings. Spring Vault supports `AuthenticationSteps` for this mechanism.

Checks for a reactive service:

- Whether the IMDS endpoint and instance identity document retrieval are reachable from the runtime (EC2, containers on an EC2 host, network rules).
- IMDSv2 requires fetching a metadata session token before reading data; support depends on the Spring Vault version. Metadata reads can fail due to hop limits, proxies, or network rules.
- AWS EC2 auth commonly uses a **nonce** to prevent unauthorized reuse of the identity document. By default in Spring Vault, the nonce lives in process memory; plan re-authentication rules across restarts.
- Vault token TTL and renewal policies must be managed by the session manager, never confused with the instance identity document's lifetime.

Here, "has a reactive flow" does not guarantee zero I/O outside Vault requests; measure IMDS reads and behavior under slow connections.

### 3.2. AWS IAM: Signed STS Requests and AWS Credentials Providers

AWS IAM auth signs an STS `GetCallerIdentity` request and sends the signed fields to Vault. Vault uses them to verify the IAM principal's identity. Spring Vault's `AwsIamAuthentication` implements `AuthenticationStepsFactory`, giving it a **reactive integration path**.

However, fetching credentials from the credential chain can involve environment variables, shared credential profiles, EC2 instance profiles, ECS task roles, or other AWS SDK mechanisms. A synchronous provider may load credentials, refresh caches, or call a metadata service. Therefore:

1. Use workload-bound IAM roles; avoid hard-coding access keys/secret keys.
2. Verify compatible AWS SDK versions and signing setup; newer Spring Cloud Vault docs require `software.amazon.awssdk:auth` (AWS SDK v2) for AWS IAM.
3. If any provider or custom code performs blocking operations, isolate it off the Netty event loop or use SDK-guided async mechanisms; never assume the word `reactive` eliminates all blocking.
4. Check `X-Vault-AWS-IAM-Server-ID` and Vault role bindings when using server IDs to mitigate replay risk.

### 3.3. Azure MSI: Has AuthenticationSteps, Depends on Azure Environment

`AzureMsiAuthentication` retrieves the managed identity token and VM metadata (subscription, resource group, VM name) when needed, then logs in to Vault's Azure auth mount. The implementation supports the reactive authentication flow.

Practical constraints typically lie in the identity token service and IMDS. For instance, a service running in local Docker, CI, or an environment lacking a managed identity cannot obtain a token. That is an **environment/authentication prerequisite error**, not proof that `ReactiveVaultTemplate` lacks Azure MSI support. Also distinguish Azure MSI for infrastructure identities from other Azure identity federation methods: do not assume every Microsoft Entra workload identity follows the same flow.

### 3.4. GCP GCE: Has AuthenticationSteps, Requires Metadata Identity JWT

`GcpComputeAuthentication` fetches an instance identity JWT via the Compute Engine metadata service and sends it to Vault GCP GCE auth. Spring Vault provides `AuthenticationStepsFactory` for this mechanism.

Other GCP environments are not automatically equivalent to GCE: Workload Identity, Cloud Run, or developer workstations do not necessarily expose the same endpoint or identity assertion format. Verify the actual runtime, service account, audience, Vault role bindings, and metadata server reachability before enabling this mode. The token from metadata and the post-login Vault token are two separate tokens with distinct TTLs and policies.

### 3.5. GCP IAM: A Reactive Limit Requiring Intentional Handling

`GcpIamCredentialsAuthentication` uses Google credentials to call the IAM Credentials API `projects.serviceAccounts.signJwt`. This maintains an OAuth 2 access token and invokes Google IAM. Per Spring Vault documentation, the underlying APIs in this implementation are **synchronous**, so it **does not support `AuthenticationSteps`**, which default reactive login requires. This is a Spring Vault client limitation, not a missing feature in Vault's GCP auth method.

If a WebFlux application requires GCP IAM auth, evaluate three directions:

1. **Move Vault authentication/interaction onto synchronous infrastructure** and isolate blocking calls on a dedicated executor/scheduler; verify token refresh behavior independently. Never call `VaultTemplate` or synchronous SDKs directly on the Netty event loop.
2. **Select another workload identity method with reactive support suited to the environment** (e.g., GCP GCE when genuinely running with metadata identity JWTs, or Kubernetes/JWT auth when supported by infrastructure), after reviewing Vault roles/policies.
3. **Use Vault Agent auto-auth** or an intermediary token-managing service if your architecture permits. Design the token delivery flow explicitly; you cannot turn `GcpIamCredentialsAuthentication` reactive by changing WebFlux settings.

If forced to build a custom auth integration, verify that obtaining Google credentials, OAuth refresh, and JWT signing can all run non-blockingly. Wrapping a synchronous call in `Mono.fromCallable(...)` without scheduling it onto an appropriate scheduler **does not** make it safe for the event loop.

## 4. Comparing Spring Vault Core and Spring Cloud Vault Auto-Configuration

This distinction causes frequent confusion when reading documentation:

- **Spring Vault core** supplies authentication classes, `AuthenticationSteps`, session managers, and `ReactiveVaultTemplate` for developers to wire directly.
- **Spring Cloud Vault** supplies `spring.cloud.vault.*` properties, Spring Boot integration, and auto-configured beans when conditions match. Auto-configured reactive bean support per auth method can carry additional constraints.

Spring Cloud Vault docs note that on a WebFlux stack, reactive auto-configuration is enabled conditionally and can be turned off via `spring.cloud.vault.reactive.enabled=false`. **Disabling reactive auto-configuration only changes which client bean is created; it does not turn synchronous calls into non-blocking ones.**

A helpful secondary example of the gap between core API and auto-config layers is **AppRole**: Spring Vault core added full-pull support in reactive AppRole, while Spring Cloud Vault docs still noted reactive auto-config limitations at **simple pull**, not supporting full pull identically. Therefore, seeing a class implement `AuthenticationStepsFactory` does not guarantee every Spring Cloud Vault property combination is supported.

**Kubernetes authentication**, **JWT authentication**, and **AppRole authentication** also implement `AuthenticationStepsFactory` in Spring Vault; they are useful when workloads run on Kubernetes or need an auth method outside AWS/Azure/GCP. Each method still requires proper role bindings, credential/token sources, and verifying reactive auto-configuration for your deployed version.

## 5. Example: Configuring AWS IAM for a WebFlux Application

Suppose Java service `orders-api` runs on AWS with an IAM role bound in Vault under mount `aws/`. Illustrative configuration for Spring Cloud Vault:

```yaml
spring:
  config:
    import: "vault://"
  cloud:
    vault:
      uri: ${VAULT_ADDR}
      authentication: AWS_IAM
      reactive:
        enabled: true
      aws-iam:
        role: orders-api
        aws-path: aws
        server-name: vault.example.internal
```

`spring.config.import` applies to Spring Boot/Spring Cloud Vault releases using the Config Data API. Ensure `server-name`, role, and mount match Vault's configuration, the app has a supported AWS credentials provider, and required AWS SDK dependencies are present. `${VAULT_ADDR}` and workload identity come from the runtime environment.

Once auto-configuration creates the `ReactiveVaultOperations` bean, business code reads KV v2 reactively:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import reactor.core.publisher.Mono;

@Service
public class OrderSecrets {

    private final ReactiveVaultOperations vault;

    public OrderSecrets(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Mono<String> databaseUser() {
        return vault.opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("orders/db")
                .switchIfEmpty(Mono.error(new IllegalStateException("Secret orders/db does not exist")))
                .flatMap(response -> {
                    Object username = response.getData() == null
                            ? null : response.getData().get("username");
                    return username instanceof String name
                            ? Mono.just(name)
                            : Mono.error(new IllegalStateException("Secret missing username"));
                });
    }
}
```

Key points when reading this example:

- `ReactiveVaultOperations` returns a `Mono` from the read operation—no `.block()` needed in WebFlux controllers/services.
- `opsForKeyValue("secret", KV_2)` maps logical key `orders/db` to KV v2 path `secret/data/orders/db`; the session supplies the Vault token.
- The `Mono` read can fail due to **cloud login** (IAM identity/STS/Vault role), **token/session** (TTL/renewal), or **KV ACL** (`secret/data/orders/db`). Separate these failure points when investigating errors.
- The code assumes proper dependencies and reactive auto-configuration are enabled. Having a reactive bean does not confirm the underlying AWS credential provider is non-blocking; measure token acquisition and renewal timings.

## 6. Choosing a Deployment Strategy by Environment

| Workload Runtime | Typical Options to Evaluate | Verification Criteria |
| --- | --- | --- |
| EC2 instance | AWS EC2 or AWS IAM | Is IMDS/instance identity document or an IAM principal available? How do nonces and credential refresh behave? |
| ECS/Lambda on AWS | AWS IAM | Does the AWS SDK receive the right task/execution role and produce a valid signed STS request? |
| Azure VM with managed identity | Azure MSI | Are IMDS/identity endpoints, managed identity tokens, and Vault role bindings ready? |
| Compute Engine on GCP | GCP GCE | Are the metadata identity JWT, service account, and Vault GCP role valid? |
| GCP needing JWT signing via IAM Credentials API | GCP IAM | Is a synchronous path on an isolated thread pool acceptable, or is another auth architecture needed? |
| Kubernetes on AWS/Azure/GCP | Kubernetes or JWT auth; evaluate cloud IAM per runtime | Does Vault bind the right service account/issuer/audience? Does the auth mechanism meet reactive requirements? |

There is no universally "best" mechanism across all clouds. Decide based on actual platform identity, Vault role least privilege, renewal/re-login behavior, metadata service conditions, token policies, and behavior under load. With Spring Vault, a reactively supported choice must be tested across both **the login flow** and the cloud identity retrieval steps whenever a new token is minted.

## 7. Error Handling and Monitoring Reactive Authentication Flows

```mermaid
sequenceDiagram
    participant App as WebFlux app
    participant Session as ReactiveSessionManager
    participant Cloud as Cloud identity / SDK
    participant Vault as HashiCorp Vault

    App->>Session: Need Vault token to read secret
    alt Token still valid
        Session-->>App: Cached token
    else Must login or renew
        Session->>Cloud: Fetch workload proof
        Cloud-->>Session: Identity document / JWT / signed request
        Session->>Vault: Login via matching auth mount
        Vault-->>Session: Token or auth error
        Session-->>App: Token or Mono.error
    end
    App->>Vault: GET secret with token
    Vault-->>App: Data or HTTP error
```

| Symptom | Where to Check | Appropriate Action |
| --- | --- | --- |
| Missing `ReactiveVaultOperations` bean, reactive auto-config error | Spring Vault/WebFlux dependencies, `reactive.enabled`, version, auth mode | Check bean conditions, version docs, and whether `AuthenticationSteps` exists. |
| GCP IAM fails to join reactive authentication flow | Client uses synchronous `GcpIamCredentialsAuthentication`, lacking `AuthenticationSteps` | Design a dedicated sync integration or choose another auth method; never force `.block()` onto the event loop. |
| Timeout before sending Vault login request | AWS IMDS/credential provider, Azure MSI, GCE metadata, Google IAM SDK | Measure identity retrieval latency and metadata access permissions; check for blocked threads. |
| `403`/`400` at `auth/<mount>/login` | Role binding, JWT/audience, cloud principal, CIDR, or payload | Check Vault audit logs and role config; do not blame every failure on missing reactive support. |
| Login succeeds, yet KV/Transit/PKI returns `403` | Vault token issued, yet lacks policy on secrets engine path | Check capabilities on the actual path (e.g., `secret/data/...` for KV v2). |
| Errors appear hours later upon token expiry | Token renewal, reauthentication, cloud credential refresh, nonces | Test re-login/renewal; do not rely solely on startup tests. |
| Event-loop latency spikes during token refresh | Blocking SDK, DNS, filesystem, or custom callbacks | Profile actual stacks/threads; move unavoidable blocking onto a dedicated scheduler if no async alternative exists. |

Track cloud identity retrieval latency, Vault login latency, login/renewal failure rates, reauthentication counts, HTTP statuses by **auth mount**, instances lacking tokens, and business API response times. When collecting traces/logs, keep safe `request_id`/correlation IDs and required metadata; **never log Vault tokens, AWS signed headers, Google JWTs, Azure identity tokens, SecretIDs, or secret contents**.

In WebFlux, use `onErrorResume` or `onErrorMap` to classify errors and respond appropriately. Never silently turn authentication errors into default secrets or return `Mono.empty()` as if a secret did not exist. Apply bounded retries only for transient errors while considering token/secret creation characteristics.

## 8. Testing: From "It Runs" to Truly Non-Blocking

Every mechanism needs at least two test layers: **(a)** Vault accepts the identity and issues a token; **(b)** the pipeline does not block the event loop under realistic identity, metadata, and session conditions.

| Test Scenario | What Must Be Proven | How to Evaluate |
| --- | --- | --- |
| AWS EC2 first login and post-restart | Valid identity document/nonce; session reacquires tokens per policy | Test with a staging role; verify fresh login timing and metadata failures. |
| AWS IAM SDK credentials with latency | Reactive auth flow exists, and provider latency does not stall the event loop | Simulate a slow credential provider; inspect threads and tail latency under concurrent requests. |
| Flaky Azure MSI metadata | Metadata timeouts handled cleanly without runaway retries | Fault-inject metadata/identity endpoints in staging. |
| GCP GCE missing identity metadata | Error is reported accurately; workload does not pretend to be GCE | Run in a non-GCE environment and confirm explicit failure. |
| GCP IAM in reactive configuration | `AuthenticationSteps` limit caught at startup, avoiding silent misconfiguration | Test bean wiring/auto-config; verify the chosen synchronous integration path. |
| Valid cloud identity, wrong ACL | Login succeeds while secrets engine returns `403` | Use a minimal KV v2/Transit test policy and verify error classification. |
| Token expired or non-renewable | Mechanism performs fresh login on time, even hours later | Use short TTLs in test Vault; test refresh flows under load. |

Reactor's `StepVerifier` helps assert `Mono` completion, errors, or timeouts, yet **does not by itself prove non-blocking execution**. Add thread/latency monitoring or blocking detection tools where appropriate (e.g., BlockHound in tests), and exercise token refresh paths. Mocking IMDS/STS/IAM tests request construction and error handling; proving cloud-to-Vault authentication actually works still requires an integration environment with real test cloud identities and Vault roles.

Never use production tokens or real secrets in integration tests. For Vault KV, Transit, PKI, and dynamic secrets, configure explicit test policies so secrets engine errors are never confused with cloud authentication errors. Specifically, dynamic database secret leases follow a separate lifecycle from **Vault client tokens** and login **JWT/IAM credentials**.

## 9. Practice Scenario: Why Does the GCP IAM Service Fail While GCP GCE Works?

A team deploys two WebFlux services accessing Vault: `audit-api` runs on Compute Engine using `GCP_GCE`; `billing-api` uses Google IAM Credentials `signJwt` via `GCP_IAM`. Both log in to Vault via Google mechanisms when run synchronously. After switching to reactive auto-configuration, `audit-api` works while `billing-api` fails to construct the expected authentication flow.

**Analysis:**

1. `GcpComputeAuthentication` implements `AuthenticationStepsFactory`, constructing a reactive authentication flow from GCE metadata identity JWTs.
2. `GcpIamCredentialsAuthentication` lacks `AuthenticationSteps` because its OAuth lifecycle and IAM Credentials API calls use synchronous interfaces.
3. Both services can share the same Vault GCP auth mount, yet differ in **how they prove identity** and **reactive client integration capability**. This is not a sign that Vault's GCP engine is broken.
4. Choose a synchronous integration path isolated from the event loop for `billing-api`, or switch workload authentication methods if the environment supports it; then re-test login, token renewal/re-login, and secrets engine policies.

**Self-check question:** If `AwsIamAuthentication` implements `AuthenticationStepsFactory`, can we guarantee every AWS credential provider is non-blocking? **No.** That interface shows the authentication flow can be modeled for the reactive executor; actual credential retrieval/refresh depends on the specific SDK and provider. Verify with tests and runtime profiling.

## 10. Decision Checklist and References

Before concluding a cloud auth method fits Spring WebFlux, confirm:

1. Is the mechanism present in your **actual Spring Vault version**, and does its implementation expose `AuthenticationSteps` for reactive authentication?
2. Does **Spring Cloud Vault auto-configuration** in your version support that configuration style, or do you need a custom bean?
3. Does the runtime provide matching **identity evidence** (IMDS, metadata JWT, AWS credential chain, Azure managed identity, Google IAM Credentials API), and does the Vault role bind the exact identity?
4. Can the SDK/metadata/credential provider block; if so, which thread does it run on and how are timeouts/backoff handled?
5. How are Vault tokens renewed/re-authenticated against TTLs? How are KV, Transit, PKI, and secret leases monitored independently?

**Official documentation to verify by version:**

- [Spring Vault — Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html): cloud auth mechanisms, authentication classes, and GCP IAM limits.
- [Spring Vault — Reactive Infrastructure](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html): `ReactiveVaultTemplate`, `ReactiveVaultOperations`, reactive session/token suppliers.
- [Spring Vault — AuthenticationStepsFactory Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationStepsFactory.html): implementations providing `AuthenticationSteps`.
- [Spring Cloud Vault — Authentication methods](https://docs.spring.io/spring-cloud-vault/reference/authentication.html): AWS/GCP/Azure properties, WebFlux reactive auto-configuration, and AppRole/GCP IAM limits.

**Practical takeaway:** Spring Vault supports reactive authentication for several cloud mechanisms, yet **reactive capability is determined by each implementation's authentication flow**, specifically `AuthenticationSteps`. GCP IAM currently has a synchronous SDK limit; AWS EC2/IAM, Azure MSI, and GCP GCE support reactive flows, though off-Vault identity retrieval steps still need verification. Clearly separating *cloud identity → Vault token → KV/Transit/PKI* keeps Spring Vault Java applications secure, observable, and aligned with WebFlux performance expectations.
