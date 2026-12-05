# Secrets in Environment Variables

## 1. Scenario: Resource Server needs a secret to verify an opaque access token

A system has an **Authorization Server (AS)** at `auth.example.test` and a **Resource Server (RS)** written in **Spring Boot + Spring Security** at `orders-api.example.test`. The Client receives an **opaque access token** from the AS and calls:

```http
GET /api/orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_T1
Accept: application/json
```

The RS cannot read claims directly from the opaque string. It typically calls **token introspection (RFC 7662)** to find out whether the token is active, which audience it is intended for, what scopes it has, and when it expires. The introspection endpoint typically requires the RS to **authenticate itself** using a credential issued specifically by the AS.

A tempting yet dangerous configuration:

```yaml
# KHÔNG dùng trong production, secret chỉ là giá trị giả để minh họa lỗi.
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api
          client-secret: my-introspection-secret-in-repository
```

If a real value is committed to Git, captured in screenshots, printed in startup logs, or shared via CI, **anyone with a copy can attempt to impersonate the introspection caller** within the permissions granted by the AS. Putting the secret in `application.yml`, `application-prod.yml`, or `@Value` **does not make it safe** if those locations are copied and exposed.

The lesson **“Secrets in Environment Variables”** belongs to the **Spring Boot Configuration** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. Its goal is to implement **environment-based secret management** for the Resource Server to verify opaque tokens, distinguish secrets from access tokens and JWT keys, and protect **scope, audience, expiration, revocation, caching, and fault tolerance** in an OAuth 2.0 system.

> **Principle:** A secret must be provisioned for the **right workload, right purpose, and right duration needed**, and must not appear in source code, build artifacts, logs, or unprotected communication channels. However, **merely hiding the client secret does not make the RS automatically validate tokens properly**; verifying issuer/audience/scope/permissions remains mandatory.

## 2. Which secret are we talking about? Do not equate all credentials

| Credential or data | Party needing it | Purpose | Is it a secret? |
| --- | --- | --- | --- |
| **RS introspection client secret** | Spring RS, AS | Authenticates the RS/caller when querying `/introspect` | **Yes** |
| **OAuth confidential Client secret** | Backend Client, AS | Authenticates the Client at the token endpoint | **Yes**, but usually **different** from the RS secret |
| **Raw opaque access token** | Client, RS, AS | Carries API access rights | **Yes**; bearer credential |
| **Refresh token** | Client, AS | Requests a new access token | **Yes**; not sent to RS |
| **`client_id`** | AS, Client, or RS | Identifies the application/caller | Usually **not a confidential credential**, still requires data governance |
| **Introspection endpoint URI** | RS | Identifies the trusted AS | Usually **not a secret** but is **trust configuration** |
| **JWT signing private key** | AS or signing service | Signs JWT tokens if deployed | **Yes**, very high impact |
| **JWT verification public key** | RS | Verifies JWT signatures | **Not a secret**, but its source must be authenticated |
| **Opaque token lookup HMAC key** | AS | Computes digest to look up token state | **Yes**; not broadly distributed to RS |
| **DPoP private key** | Client holding the key | Signs proof-of-possession | **Yes**; must not be placed in RS `application.yml` |
| **mTLS client private key** | Workload acting as TLS Client | Proves identity during handshake | **Yes**; requires keystore/HSM/secret manager |
| **Tenant ID, scope, audience** | AS, RS | Identification/authorization policy | Usually not a secret, but may be sensitive metadata |

The most common case in this lesson is a **Spring Resource Server configuring `spring.security.oauth2.resourceserver.opaquetoken.client-secret`**. This value is the credential the RS uses with the AS, **not a user password and not the access token sent to orders-api**.

If the application is simultaneously an **OAuth Client** calling another API, it may also have a **different Client secret** under the `spring.security.oauth2.client.registration.*` configuration group. Credentials must be separated by **role, issuer, environment, and access permissions**, without reusing a single credential across multiple flows just to have fewer environment variables.

## 3. Flow of the secret in the Spring Boot Resource Server model

```mermaid
flowchart LR
    O[Security/Platform operator] -->|Cấp credential| S[Secret manager hoặc orchestrator]
    S -->|Runtime injection có kiểm soát| R[Spring Boot Resource Server]
    C[OAuth Client] -->|Bearer opaque access token| R
    R -->|HTTPS introspection + credential của RS| A[Authorization Server]
    A -->|active, scope, audience, exp...| R
    R -->|Business authorization| B[API/Database]
    R -. Redacted metrics only .-> L[Audit / monitoring]
    A -. Independent audit .-> L
```

There are **two different credentials on two connections**:

```text
Client -> Resource Server:
  Authorization: Bearer <opaque_access_token>

Resource Server -> Authorization Server:
  RS dùng credential introspection đã đăng ký,
  ví dụ OAuth client_secret_basic trên HTTPS

Không gửi introspection client secret tới Client,
không dùng Bearer access token như RS client secret.
```

The RS uses the secret to **be allowed to ask the AS about a token**, while the AS response is still only verification data for that **specific token**. The fact that the RS is authenticated by the AS does not mean every `active:true` token has permission for every API.

## 4. Why is putting secrets in a repository or image wrong?

A secret hardcoded in:

- `application.yml`, `application-prod.yml`, or `bootstrap.yml` that has been committed;
- Java/Kotlin source such as `private static final String SECRET = "...";`;
- Dockerfile `ENV RS_SECRET=...` or `ARG` used during build;
- CI scripts stored in the repo and pipeline logs;
- Helm values/public charts or Kubernetes manifests containing real values;
- test fixture files published together with artifacts;

can be leaked through Git history, forks, artifact caches, container image layers, dependency scans/logs, or personnel without production operations privileges.

**Deleting a line in a new commit does not remove the credential from Git history or already-published images.** If a real secret was ever committed, it must be **treated as potentially compromised**, rotated/revoked within its scope, checked for distribution, and cleaned up at the leak source. Rewriting history or deleting logs is only cleanup; it **does not replace credential rotation**.

## 5. What is Spring Boot environment configuration?

Spring Boot loads configuration from multiple sources into the **Spring `Environment`** and property binding mechanism. Sources may include:

- `application.properties` or `application.yml`;
- profile-specific configuration files, such as `application-prod.yml`;
- OS environment variables;
- Java system properties;
- command-line arguments;
- imported config trees / external configuration sources;
- test-specific properties.

**Precedence order follows rules** and is affected by source type, profiles, imports, as well as the Spring Boot version. Do not invent an absolute order for every case; when multiple sources share the same key, **check the property-source precedence of the running Boot version** and test in a real environment.

### `@Value` and `@ConfigurationProperties` are not a secret vault

`@Value("${...}")` and `@ConfigurationProperties` only help **bind configuration** into code. They **do not automatically encrypt, rotate keys, prevent logging, or replace a secret manager**.

**Environment variables** are an *injection* channel, not an absolutely secure secret store. Processes must check **where secrets are stored before injection, runtime read permissions, reload mechanisms, and places where credentials are copied**.

## 6. Configuring Spring Boot properly with placeholders

Example `application.yml` without real secrets:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${RS_INTROSPECTION_URI}
          client-id: ${RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
```

These are **Spring property placeholders**. The runtime workload must be supplied with all three values according to policy; **do not commit real values** to the repository as “defaults so it runs easily”.

Example variables supplied by an orchestration system:

```text
RS_INTROSPECTION_URI=https://auth.example.test/oauth2/introspect
RS_INTROSPECTION_CLIENT_ID=orders-api
RS_INTROSPECTION_CLIENT_SECRET=<provided-by-secret-manager>
```

In this illustration, the string `<provided-by-secret-manager>` is only a descriptive placeholder, **not a real credential**. Execution must use a value provisioned through an approved channel, not generate a predictable secret.

### Why put URI/Client ID in the environment as well?

URI and `client-id` are usually not secrets, but separating them by environment helps ensure:

- `dev` does not accidentally send tokens to the production AS;
- `staging` uses the environment-appropriate Client registration;
- RS instances across different tenants/realms have distinct trust configurations;
- changing the AS endpoint has a change/approval history.

**Do not take the introspection URI from an unverified request/token.** If an attacker can specify the URI, the RS could send the access token and RS credential to an untrusted endpoint, causing secret leakage or SSRF.

## 7. Environment variables and relaxed binding: two naming approaches

Spring Boot has a **relaxed binding** mechanism to map canonical property names to environment variables. However, transformation rules for **dots, dashes, uppercase letters, and list indices** must follow the documentation for your Boot version; do not arbitrarily add underscores assuming they will always match.

A simple and easily testable approach for the example above is using **custom-named placeholders**:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
```

`RS_INTROSPECTION_CLIENT_SECRET` is an environment variable name defined by the deployment team and does not need to be derived from the canonical Spring property name.

If you want to **override the property directly** via an environment variable using relaxed binding, for the canonical property:

```text
spring.security.oauth2.resourceserver.opaquetoken.client-secret
```

the rule for environment variables is typically **replacing dots with `_`, removing `-`, and uppercasing**, corresponding to:

```text
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENTSECRET
```

Practical point: `CLIENTSECRET` in the canonical mapping name **is not the same** as `RS_INTROSPECTION_CLIENT_SECRET` that we used in the placeholder. These are two different strategies, so **choose one clear configuration contract and test the bound value**. Do not define multiple similar names that cause an environment to pick up an old secret by mistake.

## 8. Local development: test secrets, do not share production credentials

In development:

1. Use a **local/test AS realm** and a dedicated RS introspection registration.
2. Test secrets have minimal scope/authorization and are not permitted to query production tokens.
3. Supply them via **IDE run configuration, local machine secret store, or controlled shell environment**, without committing them.
4. If using a local file containing secrets, ensure it is **untracked, not arbitrarily backed up/shared, and has appropriate file permissions**.
5. Disable verbose logging of HTTP bodies/headers containing tokens.

Example variables described in a run configuration:

```text
RS_INTROSPECTION_URI=https://auth-dev.example.test/oauth2/introspect
RS_INTROSPECTION_CLIENT_ID=orders-api-dev
RS_INTROSPECTION_CLIENT_SECRET=<injected-dev-only-secret>
```

**Spring Boot does not automatically read a `.env` file the way some other frameworks do.** A `.env` file only has effect if the shell, IDE, Docker Compose, plugin, or import mechanism used by the project **actually loads the file**. Do not write instructions saying “just create .env and Spring Boot picks it up automatically” without verifying the loading process.

### Do not turn examples into real credentials

Code/doc snippets should use `<redacted>`, `<test-only>`, or dummy values with no privileges. **Do not take screenshots of Environment/Actuator while secrets are visible**, even in staging if staging has access to real services.

## 9. What are the risks of passing secrets via the command line?

An example that should not be used in production:

```text
java -jar orders-api.jar --spring.security.oauth2.resourceserver.opaquetoken.client-secret=<real-secret>
```

The value above can appear in:

- **Process arguments** via host/container management tools;
- shell history or terminal recordings;
- CI job logs, crash dumps, and support tickets;
- orchestrator audits/snapshots.

Even when the application handles the secret properly, **the way the secret is supplied** creates a leak path. Typically, **secret manager injection or protected volumes** should be used instead of placing real values on the command line.

Environment variables are **not immune** either: users with appropriate privileges on the host/pod can read a process's environment, some debugging tools can dump it, and when creating a pod with literal values, the value can be recorded in control-plane history.

**Conclusion:** There is no “impenetrable environment variable.” Identify **attacker capabilities**, operator privileges, and where the secret is held before and after being passed to the process.

## 10. Docker: avoid build-time secrets and image layers

A Dockerfile should not embed RS credentials:

```dockerfile
# Minh họa sai - KHÔNG DÙNG:
FROM eclipse-temurin:17-jre
ENV RS_INTROSPECTION_CLIENT_SECRET=my-hardcoded-secret
COPY build/libs/orders-api.jar /app/orders-api.jar
ENTRYPOINT ["java", "-jar", "/app/orders-api.jar"]
```

Even `ARG` used during build can be exposed via layers, build cache, or build provenance depending on how the image is built. **Do not treat build arguments as a secret vault.**

A better configuration separates an **immutable image** from **runtime secret injection**:

```dockerfile
FROM eclipse-temurin:17-jre
WORKDIR /app
COPY build/libs/orders-api.jar /app/orders-api.jar
USER 10001
ENTRYPOINT ["java", "-jar", "/app/orders-api.jar"]
```

The image above does not supply the secret itself. At deployment time, Docker/orchestrator provides the secret according to policy. Running as non-root narrows some privileges but **does not replace** protecting secret volumes, networks, or container runtime access.

If Docker Compose uses `environment` or `env_file`:

- Files containing secrets must stay outside shared sources/artifacts and have proper ACLs.
- Check `docker inspect`, runtime logs, and host administrator access permissions.
- Consider **file-backed secrets** when supported by the orchestration tool.
- Do not copy secrets into the image during the build step for runtime purposes.

## 11. Kubernetes Secret: use properly while understanding limits

Kubernetes has a **`Secret`** object to separate sensitive data from application config, but **`data` in a manifest is Base64 encoding, not cryptographic encryption**. Actual protection still depends on **etcd encryption at rest, RBAC, auditing, network/control plane security, and pod/node permissions**.

Example **Deployment** referencing a Secret **already created and protected by a separate process**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders-api
          image: registry.example.test/orders-api:release-id
          env:
            - name: RS_INTROSPECTION_URI
              value: https://auth.example.test/oauth2/introspect
            - name: RS_INTROSPECTION_CLIENT_ID
              value: orders-api
            - name: RS_INTROSPECTION_CLIENT_SECRET
              valueFrom:
                secretKeyRef:
                  name: orders-rs-introspection
                  key: client-secret
```

In this example, the real value **does not appear in the Deployment YAML**. However, entities with permission to **read Secrets**, **exec into containers**, read process environments, or hold high host/node privileges can still access it.

### Controls to consider

- **RBAC**: do not grant namespace-wide `get/list/watch secrets` to accounts that do not need it.
- Dedicated **ServiceAccount** for the workload, avoiding cluster-wide permissions.
- **Encryption at rest** for Kubernetes Secrets if the infrastructure supports and is properly configured for it.
- **Audit** Secret reads/modifications as well as permissions to create pods/exec/ephemeral containers.
- **Network policies and TLS** protecting the path to the AS, avoiding arbitrary egress.
- **Secret lifecycle**: create from a management system, provision, rotate, revoke, and track versions.
- **Do not log `kubectl get secret -o yaml`** or paste output into issues.

**Kubernetes Secret does not automatically make the credential accepted or properly revoked by the AS.** The AS must register the introspection caller and manage the corresponding Client's permissions.

## 12. Kubernetes mounted Secret and Spring Boot configtree

Don't want to keep credentials in environment variables? You can mount the secret as a **file** and configure Spring Boot to read the file via the **config tree** mechanism.

Example volume mount:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders-api
          image: registry.example.test/orders-api:release-id
          volumeMounts:
            - name: rs-secrets
              mountPath: /run/secrets/orders-rs
              readOnly: true
      volumes:
        - name: rs-secrets
          secret:
            secretName: orders-rs-introspection
            items:
              - key: client-secret
                path: client-secret
```

A clear way is for the application to use Spring Config Data import:

```yaml
spring:
  config:
    import: "configtree:/run/secrets/orders-rs/"
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${RS_INTROSPECTION_URI}
          client-id: ${RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${client-secret}
```

With the file structure above, the key `client-secret` is imported from the **filename** in the config tree. A secret file should contain **only the exact credential content**; note that trailing newlines, encoding, or whitespace added by the Secret creator can corrupt the credential if producer and consumer do not agree.

**This is a configuration option**, not a mandatory rule. Naming a file `client-secret` too generically can conflict with other properties; in complex environments, use **clearly namespaced paths/directories and property names**, along with contract tests.

### Volume changes do not automatically mean Spring reloads

Kubernetes can update a projected Secret volume after a Secret changes, but **process environment variables do not change automatically** and **already-bound Spring Boot properties or initialized introspectors do not reload from the new file by default**. With mounted Secrets, you must design safe **application reload, bean reinitialization, or rollout/restart**. Do not claim that merely changing the Secret object makes HTTP introspection immediately use the new value.

If mounting via `subPath`, also watch out for Kubernetes restrictions on updating mounted Secrets. Verify the behavior of your exact Kubernetes/CSI driver version in staging.

## 13. External secret managers: Vault, cloud secret stores, CSI

As systems grow, storing secrets only in manifests or manual files becomes hard to govern. Architectural options include:

| Secret delivery style | Advantages | What must be governed |
| --- | --- | --- |
| **Runtime environment injection** | High compatibility, easy Spring configuration | Process/env disclosure, restart/rotation, operator access |
| **Mounted secret volume** | Reduces need to put secrets in env, easy file permissions | File permissions, updates/reload, pod/node access |
| **Kubernetes Secret + controller** | Orchestration integration, has RBAC | Encryption at rest, Secret read permissions, sync lag |
| **External Secrets/CSI integration** | Connects secret manager and pods | Workload IAM, mount lifecycle, retry/rotation |
| **Spring Config Data integration** | Can import config from suitable external sources | Boot version, client auth, load order and reload |
| **Application calling secret manager SDK** | Proactive caching/refreshing per policy | Bootstrap identity, latency, availability, log leaks |

There is no single solution. When choosing, consider **operational permissions, time-to-rotate, blast radius, auditing, multi-region needs, resilience during a secret store outage**, and preventing leaks into the application.

### Bootstrap credential: the chicken-and-egg loop to solve

To fetch secrets from Vault/a cloud secret manager, the workload also needs to **prove its identity**. Prefer platform-provided **workload identity/IAM role/service account identity** granted least privilege. **Do not solve secret storage by hardcoding a “master Vault token” in `application.yml`.**

Keys, tokens, or roles used to bootstrap the secret manager also need appropriate TTLs, rotation, and auditing. A secret provider does not automatically become trustworthy just because it has “vault” in its name.

## 14. When does Spring Boot read secrets?

At startup, Spring Boot creates the **Environment**, reads/imports configuration, binds properties, and then instantiates beans. Resource Server auto-configuration or introspector beans are initialized with the values available at that time.

```mermaid
sequenceDiagram
    autonumber
    participant P as Platform / Secret manager
    participant S as Spring Boot startup
    participant B as OpaqueTokenIntrospector
    participant A as Authorization Server
    P-->>S: RS introspection credential qua runtime injection
    S->>S: Resolve properties và validate required settings
    S->>B: Construct Resource Server introspector
    B->>A: POST /introspect + credential RS
    A-->>B: Token metadata hoặc lỗi credential
    Note over S,B: Secret rotation sau startup cần reload/rollout theo thiết kế
```

Consequences:

- If configuration requires a secret and it is missing, **startup should fail** with a redacted error message.
- If the secret is wrong, the application may start up but **fail during introspection** depending on the implementation; readiness/contract tests are needed to ensure detection.
- If the secret changes after startup, **there is no guarantee that beans automatically replace the credential**.
- Secrets in `@Value`/`@ConfigurationProperties` are typically **strings in memory**; JVM memory cannot be treated as an impenetrable vault once the process is compromised.

**Do not print the resolved Spring Environment to “confirm the secret was loaded”.** You can verify **presence/absence, configuration version, and authenticated connection status** without outputting the secret.

## 15. Validating required configuration and failing startup safely

One way to reduce missing-configuration errors is to require **placeholders without a default secret**:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${RS_INTROSPECTION_URI}
          client-id: ${RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
```

Do not use forms like:

```yaml
# KHÔNG NÊN: tự mở cửa dùng secret đoán được khi biến thiếu.
client-secret: ${RS_INTROSPECTION_CLIENT_SECRET:password123}
```

If Spring still starts with `password123` in a misconfigured environment, the default secret becomes an attack vector and makes investigation harder.

To validate custom business configuration, you can use `@ConfigurationProperties` and Bean Validation.

```java
import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.rs.introspection")
public record RsIntrospectionSettings(
    @NotBlank String issuer,
    @NotBlank String audience,
    @NotBlank String credentialRef) {
}
```

The record above illustrates how to **validate configuration metadata**, without storing the secret in `credentialRef`: this can be a reference to a secret manager. For binding/validation to actually run, you need to **register `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`**, appropriate validation dependencies, and matching configuration. **Do not assume annotations activate automatically without Boot binding.**

For actual secrets, a safe validation check should ensure **the value is present and meets requirements**, without recording the string itself in exceptions, validation errors, metrics, or logs.

## 16. Secrets must be managed per environment and per tenant

| Environment | Valid credential | What to prevent |
| --- | --- | --- |
| **Local dev** | Test-only AS/RS credential | Dev accidentally using production AS or real tokens |
| **CI test** | Synthetic/short-lived credential from test AS | CI logs/test reports containing production secrets |
| **Staging** | Dedicated staging RS registration and secret | Querying production tokens or copying prod secrets |
| **Production** | Secret dedicated per workload, issuer, audience | One secret usable across all apps/regions/tenants |
| **Disaster recovery** | Permissions/credentials per DR plan | Replicas lacking permission checks or using overly stale secrets |

If the same `client-secret` is reused across multiple RS instances, when one RS is compromised, an attacker could gain introspection capability for multiple resources without the AS being able to tell them apart. **Create separate credentials per workload/RS or per trust domain whenever possible**; the AS restricts each caller to viewing only the token metadata it needs.

**Secret per environment does not automatically mean issuer per environment** unless runtime endpoints and trust configs are verified. **Contract tests** are needed to verify each deployment is querying the right AS and not mixing client registrations.

## 17. Permissions of the introspection caller at the Authorization Server

Hiding the secret from Git **is not enough** if the RS credential has permission to query metadata for **every token of every tenant**.

The AS needs to check:

1. The caller is **authenticated** using its registered credential/method.
2. The caller is authorized to use `/introspect`.
3. The caller is permitted to view token metadata **intended for its own resource/audience**.
4. The response contains only **necessary fields** for the RS, avoiding unrelated PII profile data.
5. Invalid tokens or tokens not disclosed under policy can return `{"active":false}`.
6. Rate limiting, auditing, and introspection enumeration detection are in place.

Example response:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read",
  "sub": "orders-sub-42",
  "exp": 1893456000
}
```

**RFC 7662 requires the `active` field in a successful response; `iss`, `aud`, `scope`, `sub`, and `exp` are optional per the standard**, but may be specifically required by the AS–RS contract. Secret configuration documentation must be accompanied by **caller authorization and metadata disclosure** policies, not stop at “a sufficiently long client secret.”

## 18. Secret manager, AS, and RS are separate trust boundaries

The existence of a credential in a secret manager does not mean it is safe if:

- the AS has not restricted the introspection caller's permissions;
- Spring RS has a debug filter logging credentials;
- someone with pod exec permissions reads the runtime env;
- a log collector sends `token=...` request bodies and Basic Authorization to a vendor;
- the secret is shared across unnecessary workloads/tenants;
- the AS is compromised and returns forged metadata even when the RS authenticates properly.

An assessment must distinguish:

**Confidentiality of the secret:** can an unauthorized party obtain the secret?

**Authentication of the caller:** does the AS know the RS is calling?

**Integrity of token validation:** is the AS genuinely returning accurate token state metadata?

**Authorization at the RS:** does the request have sufficient permissions on the route and record?

**Availability and consistency:** when the AS/secret store fails or revokes a token, how does the RS respond?

No single Spring configuration covers all five of these concerns on its own.

## 19. How to send introspection credentials securely over HTTPS

Example introspection request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <rs-introspection-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_T1&token_type_hint=access_token
```

**Notes**:

- `Authorization: Basic` here carries the **RS** credential, **different** from `Authorization: Bearer T1` on the Client→RS path.
- Secrets should only be used over **TLS with verified certificates/hostnames**; avoid plain-text HTTP.
- With OAuth **`client_secret_basic`**, Client ID and secret are form-encoded before creating the Basic credential per RFC 6749; a trusted framework library should perform this, rather than ad-hoc string concatenation.
- The AS may use **`private_key_jwt`, mTLS, or another caller authentication mechanism** depending on deployment; `client-id`/`client-secret` properties represent one configuration profile and **do not support all alternative mechanisms by default**.
- Avoid putting credentials into URLs/queries or logging `Authorization`/form bodies.

**TLS protection between RS and AS** does not replace audience/issuer/scope checks. The secret allows the RS to query metadata; a token with `active:true` may still not be allowed to access `orders-api` if it was intended for a different audience.

## 20. Secret rotation mechanism: replacing credentials without lowering security

**Rotation** is replacing the currently used credential with a new credential and stopping trust in the old credential according to a controlled plan. For an RS introspection client secret, the process involves **at least three parties**:

1. The **AS** accepts the new credential for the introspection caller `orders-api`.
2. The **Secret manager/orchestrator** distributes the new credential to the Spring RS instances.
3. The **RS** actually uses the new credential when calling the AS; only then does the AS disable the old credential.

```mermaid
sequenceDiagram
    autonumber
    participant O as Operator / Change control
    participant A as Authorization Server
    participant S as Secret manager
    participant R as Spring Resource Server cluster
    O->>A: Tạo credential v2 cho RS
    A-->>O: Credential v2 sẵn sàng
    O->>S: Lưu/activate secret version v2
    S-->>R: Inject v2 qua rollout/reload có kiểm soát
    R->>A: Introspect bằng v2
    A-->>R: Thành công theo quyền RS
    R-->>O: Telemetry readiness/coverage đã kiểm chứng
    O->>A: Disable credential v1 sau khi an toàn
    A-->>O: v1 không còn được chấp nhận
```

**Important:** Not every AS supports **two simultaneous `client_secret` values for one Client registration**. If the AS does not support overlap, you may need to register a **new caller identity**, deploy via a separate strategy, or accept a planned maintenance window. **Do not assume overlap is a mandatory OAuth feature.**

With a profile that allows overlap, a safer sequence is typically:

```text
t0: RS đang dùng secret v1, AS chấp nhận v1.
t1: AS bổ sung v2, có thời gian overlap giới hạn.
t2: Secret manager cập nhật v2.
t3: Rolling restart/reload các RS để thực sự dùng v2.
t4: Xác minh mọi instance/vùng gọi introspection bằng v2.
t5: AS vô hiệu hóa v1; cảnh báo nếu còn caller thử v1.
t6: Xóa bản sao v1 khỏi nơi không cần, đóng change.
```

**Do not delete v1 before the RS is verified to be using v2**, unless handling a credential exposure incident where containment takes priority. Conversely, **do not leave v1 active indefinitely** just to avoid any downtime.

## 21. Rotation does not automatically revoke access tokens and refresh tokens

This is one of the most dangerous misconceptions:

| Operation | Direct impact | Not automatically guaranteed |
| --- | --- | --- |
| Rotate **RS introspection client secret** | RS must switch credentials when calling `/introspect` | Issued access tokens are automatically revoked |
| Rotate **OAuth Client secret** | Confidential Client changes credentials at token endpoint | Old access/refresh tokens of the Client become invalid automatically |
| Revoke **access token** | Token is no longer active once state is enforced | RS positive cache immediately expires |
| Revoke **refresh token/grant** | Prevents subsequent refreshes per AS policy | All old access tokens are immediately blocked without a propagation policy |
| Rotate **JWT signing key** | Verifiers must trust the new key and stop trusting the old key on schedule | All JWTs signed with the old key automatically disappear |
| Rotate **opaque token lookup HMAC key** | AS changes how token digests are looked up | Old digests can be re-hashed automatically if raw tokens are gone |
| Rotate **DPoP key / mTLS cert** | Binding proof changes | Tokens bound to old keys/certs automatically rebind to the new key |

The RS introspection credential only proves **who is asking about token status**. Token `T1` and grant `G1` still have **their own lifecycles**. When an incident shows evidence of Client/AS/token state compromise, **simultaneous rotation and revocation/reissue** may be needed, but decisions must match the **incident scope**, rather than declaring tokens safe just because “the secret was changed.”

## 22. When the AS rejects the new secret: do not fall back to opening the API

After rotation, an error can occur:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <new-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=otk_example_T1
```

The AS rejects the introspection caller because the new secret is not yet activated or was entered incorrectly. This is an **RS→AS caller authentication error**, not proof that **the user's T1** has expired.

Distinguish:

| Result from AS | Interpretation | RS behavior |
| --- | --- | --- |
| HTTP 200, `{"active":true}` | AS returned valid metadata about the token in context | Proceed with issuer/audience/scope/authorization |
| HTTP 200, `{"active":false}` | Token is not considered active in context | Do not allow request into business API |
| HTTP 401/403 from `/introspect` for RS credential | RS is not authenticated/allowed to call endpoint | **Fail closed**, fix credential/policy |
| HTTP 5xx/timeout | Unable to verify | **Fail closed**, handle availability |
| TLS certificate error | Unable to verify AS peer | Do not bypass TLS trust |
| JSON missing contract-required fields | Insufficient verification evidence | Reject per policy, alert |

**Do not write logic** like “if introspection returns 401, let the user through because the user is probably logged in.” Nor should you automatically switch from HTTPS to HTTP or to an unapproved endpoint just because the new secret does not work.

In Spring Security, the default mechanism mapping exceptions to HTTP responses depends on version and custom handlers. If you want to return **503** for a verification outage/caller auth misconfiguration instead of a generic 401, you must design adapter/exception handling and **test end-to-end**, rather than claiming the framework does it automatically.

## 23. Secret rotation with rolling deployment

When there are multiple Spring instances:

```text
orders-api-pod-1   -> v1
orders-api-pod-2   -> v1
orders-api-pod-3   -> v1

Activate v2 at AS; overlap window starts.
Rollout:
orders-api-pod-1   -> v2
orders-api-pod-2   -> v1
orders-api-pod-3   -> v1

After convergence:
orders-api-pod-1   -> v2
orders-api-pod-2   -> v2
orders-api-pod-3   -> v2

Confirm real AS introspection authentication succeeds with v2.
Disable v1 at AS.
```

Things to check:

- Each pod's **readiness** is not just whether the JVM is running; there must be a strategy to detect **invalid credentials** without overloading the AS.
- **Do not log the secret version by printing the entire secret**; use a version reference or deployment-assigned metadata.
- **Old pods** must not remain outside the rolling update longer than the allowed overlap window.
- **A disconnected region** may not have updated to v2 yet; a fail-closed plan is required.
- **Application rollback** must not automatically revert to using disabled v1; image rollback and secret version rollback must be coordinated separately.
- If using **mTLS/client assertion** instead of a shared secret, certificate/key rotation lifetimes behave differently; do not treat them as identical.

### Should a readiness probe introspect a real token?

Normally **do not use a raw production user token as a health probe**. If the design requires testing actual credentials, use a **low-privilege synthetic test credential/token** with rate limiting and auditing, or a caller authentication check mechanism provided by the AS. Do not let health check spikes generate millions of introspection requests.

## 24. Configuring TLS and trust for introspection

A strong secret is still meaningless if the RS sends it to a spoofed endpoint. Mandatory considerations:

- **HTTPS**, verifying the AS hostname and certificate chain.
- Appropriate trust store/CA, with a CA/certificate rotation process.
- DNS, proxy, and outbound egress restricted to the exact AS/trust domain.
- Do not disable certificate validation to fix staging errors.
- When **mTLS** is needed, the RS private key/cert is another secret with its own lifecycle; the keystore must be protected.
- TLS termination at a gateway/proxy must have clear trust boundaries without arbitrarily skipping internal checks.

Example anti-pattern to eliminate:

```java
// ĐÂY KHÔNG PHẢI mã an toàn. Không dùng trust-all SSLContext
// hoặc hostnameVerifier luôn true để "sửa" lỗi AS cert.
// Một thay đổi như vậy có thể làm credential RS bị gửi
// tới peer giả mạo nếu đường mạng bị tấn công.
```

If the AS changes its endpoint/certificate, update the approved **trust/certificate chain**, do not disable TLS verification. Endpoint trust is configured independently of any `iss` supplied by an unverified token.

## 25. Spring Security: the secret grants introspection permission, not API authorization

Separate the two steps:

```mermaid
flowchart TD
    C[Client presents opaque bearer token] --> R[Spring Resource Server]
    R --> I[Call AS introspection using RS credential]
    I --> A{AS authenticates RS?}
    A -- No --> E[Verification unavailable: deny]
    A -- Yes --> T{Token active and metadata valid?}
    T -- No --> X[Invalid token: deny]
    T -- Yes --> S{Issuer, audience, scope, expiry match?}
    S -- No --> N[Authorization failure: deny]
    S -- Yes --> O{Business object and tenant rights?}
    O -- No --> D[Access denied]
    O -- Yes --> P[Allow API operation]
```

**Exact conditions** to understand:

1. The RS holds the **introspection credential** so the AS authorizes a token query.
2. The AS returns `active:true` and metadata **according to caller policy**.
3. Spring creates an authenticated principal/authorities via opaque-token integration.
4. The RS checks **issuer, audience, expiration, and scope** per contract; some validators need to be written explicitly.
5. The business layer checks **owner/tenant/object-level authorization**, without trusting a token with sufficient scope as permission to view all data.

**Do not put AS credentials into client-side HTML/JavaScript.** If a browser application needs a backend to perform introspection, let the BFF/RS backend hold the credential. Browsers only use credentials permitted by public architectures and cannot safely hold a shared `client_secret`.

## 26. Spring Security Resource Server opaque token configuration

For **Spring Boot 3.x / Spring Security 6.x (Servlet MVC)**, reference configuration pattern:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfig {
  @Bean
  SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        // Chỉ cho API stateless thật sự dựa vào Bearer header,
        // không áp dụng bừa cho cookie-based BFF.
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session ->
            session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()))
        .build();
  }
}
```

Resource Server integration requires appropriate dependencies, such as **`spring-boot-starter-oauth2-resource-server`** and Spring Security modules managed by the version's BOM.

**Limitations of the example**:

- Only protects `/api/**` with this chain; other routes require **different chains/deny policies**. Do not assume requests without a matching chain are automatically rejected.
- `.opaqueToken(...)` authenticates via introspection as configured, but **does not automatically guarantee** application-specific issuer/audience/domain policies.
- `csrf().disable()` is inappropriate if routes use **browser session cookies** as automatically sent credentials.
- `hasAuthority("SCOPE_orders.read")` is a **route** permission, not per-order permission.
- DPoP/mTLS-bound tokens require **sender-proof verification** beyond merely enabling standard Bearer opaque introspection.

In other Spring Security versions, the DSL and classes may change; consult the **documentation for the actual running version**. Credential and authorization boundaries remain the same.

## 27. Spring Boot Actuator: do not turn diagnostic endpoints into a leak

Endpoints such as **`/actuator/env`** or **`/actuator/configprops`** can expose **property names, sources, bean configs, and in some configurations values**.

Spring Boot provides **sanitization/masking** mechanisms and options to control value visibility; behavior **varies by version and configuration**. You should not rely on “Boot masks everything automatically” as the sole barrier.

A conservative configuration approach to consider:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
```

**The configuration above only illustrates a Boot 3.x policy**; compatibility must be verified on your actual version. `include: health,info` restricts actuator endpoints exposed over the web in this configuration; **it does not prove all actuator endpoints are unreachable via other paths**, and other systems can still dump the Environment.

Additional checks:

- Spring Actuator security policy, network/ingress, and management port.
- `/actuator/heapdump`, `/actuator/threaddump`, or support dumps if enabled: may contain sensitive memory/process data.
- `logging.level` does not let HTTP client code log Basic Authorization/introspection bodies.
- `@ConfigurationProperties` and `toString()` do not print secrets.
- Error handlers do not return exception messages containing resolved properties.

**Keeping debug endpoints hard to reach** is an additional measure, not a replacement for **not putting raw secrets into logs/dumps** when unnecessary.

## 28. Environment variables in crash dumps, diagnostics, and process memory

Even when source code has no secrets, runtime can leak them:

| Location | Leak path | Mitigation |
| --- | --- | --- |
| **Process environment** | Users with privileges on node/pod/process reading variables | Workload isolation, RBAC, do not pass secrets to other jobs |
| **Heap dump** | Credential strings remaining in memory | Limit dumps/retention/access, do not upload publicly |
| **Thread dump/stack trace** | Context or logging code injecting secrets | Redaction, do not log raw parameters |
| **HTTP diagnostics** | Dumping Basic Authorization or `token=...` form | HTTP client logging allowlist |
| **CI/CD** | Dumping build env or command arguments | Mask secrets, restrict logs, do not echo |
| **Support ticket** | Pasting resolved configuration | Share config shape/credential reference instead of value |
| **APM** | Capturing headers, env, response metadata | Vendor config, sampling, and field policy |
| **Backup/snapshot** | Long-lived secret volumes or metadata | Encryption, access, lifecycle, restore controls |

Running a container as non-root does not stop someone with **Kubernetes admin/node root** privileges from accessing all information. Every threat model must state clearly **who is trusted** and why.

### Do not enable debug logging to “check the secret character by character”

If a secret does not match, compare **secret version/reference, rotation events, rollout time, and AS caller authentication error codes**. Do not print real values and paste them into chat for comparison.

## 29. Threat model: what happens if a type of secret is leaked?

| Exposed asset | What an attacker might try | Priority action |
| --- | --- | --- |
| **RS introspection client secret** | Impersonate the RS caller if AS network access exists and no other binding applies | Disable/rotate credential; audit metadata queries, restrict caller |
| **Confidential OAuth Client secret** | Impersonate Client at token endpoint for grants permitted by AS | Rotate secret, check grant/token issuance, restrict Client policy |
| **Bearer access token** | Use token against matching audience while still active | Revoke token/grant by risk, stop log leak, review API access |
| **Refresh token** | Request new access tokens unless blocked by binding/rotation | Revoke refresh family/grant, check reuse/successors |
| **JWT signing private key** | Forge validly signed JWTs for the leaked key | Key distrust/rotation at AS and RS; assess non-expired tokens |
| **Opaque token lookup HMAC key** | Weakens digest lookup/token metadata protection depending on leak scope | Assess database/access, key versions, and reissue capability |
| **DPoP private key** | Sign proof for corresponding token if attacker also has the token | Revoke token bound to key, rotate key, check Client compromise |
| **mTLS private key** | Prove TLS Client identity if other conditions permit | Revoke/rotate cert/credential, assess issuance/binding |

An exposed RS introspection secret does not mean an attacker can **automatically issue any access token**. The normal privilege of this credential is **querying introspection**, as authorized by the AS. Only if the AS is misconfigured to grant the same credential issuance/admin privileges is the blast radius wider.

An exposed bearer token cannot be used **after expiration or against every audience**. Impact depends on **active state, scope, audience, sender binding, TTL, and business permissions**.

## 30. Incident response procedure when an introspection credential is leaked

A sample runbook:

### 30.1. Confirm and contain

1. Identify **credential ID/version, workload/RS, issuer, environment, timeframe, and potential leak locations**.
2. Gather evidence from **AS, secret manager, Kubernetes/IAM, gateway, and RS audits**, without copying the secret into tickets.
3. Check which **audiences/metadata** the AS introspection caller can see, and whether it can introspect arbitrary tokens.
4. If there is evidence of active exploitation, **disable the old credential immediately per emergency procedure**; accept temporary introspection failures rather than continuing unauthorized access.

### 30.2. Recover credential and environment

5. Remove attacker access and fix the leak source (logs, CI, images, RBAC, shell history, support flows).
6. Issue secret v2 from the AS in a clean control plane; store in the secret manager.
7. Roll out/reload Spring RS safely; verify authentication with the AS according to RS permissions.
8. Disable secret v1 and confirm the AS rejects v1.
9. Review unusual introspection requests and metadata exposure; consider notifications where required.
10. Delete/isolate copies of the leaked secret, and update the runbook and preventive controls.

**Do not just change an environment variable and close the incident.** If the credential was leaked through a log collector, all log copies, access policies, and retention must be evaluated. If there are signs that the **AS runtime/issuer was also compromised**, the incident scope exceeds the introspection credential alone; the **token trust source** must be addressed.

## 31. Distinguishing privacy metadata from secrets

`client_id`, `sub`, `iss`, `scope`, `aud`, and `exp` are usually **not cryptographic caller authentication secrets**, yet they can still contain **direct/indirect identifiers or behavioral data**. When RS introspection returns `sub`, logs/traces can link user activity.

Therefore:

- Do not put **raw bearer/refresh tokens** into any default logs.
- Avoid logging the **full introspection response**; keep only the decision/reason code and metadata needed for investigation.
- Use an **HMAC token fingerprint** with a dedicated telemetry key if request correlation is needed.
- Limit the stability/scope of the fingerprint when cross-RS correlation is not needed.
- Set **retention/ACLs** for subject/Client/tenant metadata.
- If DPoP/mTLS is used, do not dump DPoP proof JWTs, certificate private keys, or full TLS sessions.

**Secret redaction** and **privacy data minimization** are two related but non-identical controls. A non-secret field may still require restricted disclosure for privacy.

## 32. Testing configuration with missing secrets without printing real values

A test suite should cover **configuration loading tests** and **network introspection contract tests**.

For Spring Boot, **`ApplicationContextRunner`** or `@SpringBootTest` with test properties can be used to ensure the app **does not start** when required credentials are missing. Note that auto-configuration varies by Boot version.

Example contract-level test:

```text
Given: deployment không có RS_INTROSPECTION_CLIENT_SECRET
When: start Spring Boot Resource Server
Then:
  cấu hình bắt buộc không được lấy từ một default secret yếu
  readiness không chuyển healthy cho service cần introspection
  logs không chứa secret hoặc raw access token

Given: secret đã inject sai
When: RS gọi test AS introspection
Then:
  AS từ chối caller (401/403 theo implementation)
  RS không cấp quyền API
  telemetry phân loại "introspection caller authentication error"
  không trả raw secret trong error
```

**Different testing levels**: Startup testing only proves properties are loaded/bound; **it does not prove the AS accepts the secret**. Testing the full flow requires integration tests with a **test AS** or a mock HTTP endpoint simulating the exact contract.

### Do not use real production secrets as test fixtures

CI needs synthetic, short-lived test data provisioned via the CI secret store if it must access a test-environment AS. Do not commit `application-test.yml` with real credentials, and do not echo the entire resolved environment when tests fail.

## 33. Integration test: Spring Resource Server and AS introspection

```mermaid
sequenceDiagram
    autonumber
    participant T as Test client
    participant R as Spring RS under test
    participant A as Stub AS introspection
    T->>R: GET /api/orders/42 + Bearer test-T1
    R->>A: Basic credential RS + token=test-T1
    A->>A: Validate test caller credential
    A-->>R: active=true, scope, aud, iss, exp
    R-->>T: 200 nếu object policy cho phép
    T->>R: GET /api/orders/42 + invalid token
    R->>A: Introspection
    A-->>R: active=false
    R-->>T: 401 nếu profile phù hợp
```

Important test matrix:

| Test | Input/AS response | Expected result |
| --- | --- | --- |
| Valid RS secret, active token | `active:true`, valid scope/aud/iss/exp | Authentication succeeds, object check still applies |
| Wrong RS secret | AS rejects caller | No access granted, credential alert |
| Missing secret | App fails required config or readiness fails | No fallback to a default secret |
| Inactive token | HTTP 200 `active:false` | No authenticated principal created |
| Wrong issuer | `iss` not in expected issuers | RS rejects per policy |
| Wrong audience | Billing token presented to orders | RS denies access |
| Missing `aud`/`exp` per contract | Missing metadata | Fail closed |
| Missing `orders.read` | Scope narrower than route requires | 403 once authenticated |
| Wrong ownership/tenant | Valid scope, another user's object | 403/404 per policy |
| AS timeout/5xx | No trusted state | No access granted, categorized as availability |
| Secret rotation v1→v2 | AS allows per transition policy | RS switches to v2, v1 disabled |
| Pod still using v1 | v1 already disabled at AS | Detected, no fallback |
| Cached `active:true` after revoke | Positive cache not yet expired | Measure stale window and SLO |
| Secret mount changed but old bean not reloaded | Pod retains pre-rotation credential | Test catches this, requires rollout/reload |
| Unauthorized Actuator/env access | Unauthorized HTTP request | No secrets/values visible |
| APM/debug instrumentation | Requests with test credentials | No raw secrets/tokens in exports |
| DPoP token missing proof | Binding metadata `cnf` present | RS rejects, does not accept Bearer-only |

**Spring Security test helpers** like MockMvc's `opaqueToken()` can create a simulated authenticated principal and **skip network introspection**, so they do not prove the secret was injected properly or that the AS accepted the credential. You must have **integration tests using HTTP Bearer test tokens passing through the real introspector**.

## 34. Operational metrics: detecting credential errors without logging secrets

| Suggested metric/event | Purpose |
| --- | --- |
| `introspection_caller_auth_failed_total` | Invalid RS secret/identity |
| `introspection_timeout_total` | AS or network unresponsive |
| `introspection_http_5xx_total` | AS processing error |
| `introspection_token_inactive_total` | Inactive token, separated from RS credential errors |
| `introspection_cache_hit_ratio` | AS load reduction rate |
| `introspection_latency_ms` | AS call p50/p95/p99 |
| `secret_version_rollout_coverage` | Pods/regions using new version per metadata |
| `secret_rotation_old_credential_attempts_total` | Detect callers still using v1 |
| `revocation_commit_to_enforced_ms` | Measure actual time for RS to stop accepting token |
| `secret_exposure_incident_total` | Track config/log leak incidents |

Metric names are **application examples**, not mandatory Spring Actuator/Micrometer built-ins. Do not use **secret values, raw tokens, or subject IDs** as metric labels. Instead, use issuer/RS references, regions, status codes, or **non-sensitive secret version identifiers** where permitted.

### Caller authentication incidents are not token revocations

If `introspection_caller_auth_failed_total` spikes after a deployment while `introspection_token_inactive_total` remains unchanged, it may be a secret manager sync/rotation issue. This is a different signal from token theft/revocation. **Accurate classification speeds up response and avoids wrongly “logging out all users.”**

## 35. Secret store outages and fault tolerance

A system has the AS and the secret manager as two distinct dependencies:

| Incident | If secret is already loaded and still valid | If a new pod needs the secret |
| --- | --- | --- |
| Temporary secret manager outage | Running pods can continue introspecting if runtime credential remains valid | New pods may fail startup/secret mount |
| AS introspection outage | Pods holding secret still lack fresh token state | Must not grant access when verification is missing |
| Secret revoked at AS | Pods hold old secret but AS will reject | Must receive v2/rollout per policy |
| Environment variable changed on orchestrator | Old processes usually do not pick it up automatically | New processes can receive new variable |
| Mounted secret file updated | File may change while introspector holds old string | Requires designed reload/recreation of client/bean |
| AS replica lag | May receive stale token metadata | TTL/consistency and revoke SLO must be checked |

**Fail closed** when there is no proof of a valid token: do not create fake authentication principals, do not accept all tokens without a secret, do not disable TLS verification, and do not use stale introspection cache indefinitely.

However, it is also unnecessary to **restart every pod every time the secret manager API is slow** if the credential is already loaded and valid. Availability design should be based on **credential lifetime, cache placement, reload paths, and actual error classification**.

### Startup fail vs runtime fail

- **Fail startup** when required configuration or minimum bootstrap credentials are missing.
- **Fail requests** in a controlled manner when introspection cannot verify.
- **Alert** when caller authentication to the AS starts failing.
- **Do not treat AS credential errors as the user entering the wrong password.**

If high availability is required, evaluate **dual secret overlap if supported by AS, readiness, circuit breakers, bounded retries, synthetic probes, and rollout sequencing**; do not trade off with allow-all.

## 36. Case study: Spring Boot orders-api rotating secrets via Kubernetes

A hypothetical system:

- `orders-api` runs **Spring Boot 3.x / Spring Security 6.x**, 3 pods across two zones.
- AS `auth.example.test` issues opaque access tokens.
- RS calls `/oauth2/introspect` with its own credential `orders-api`.
- Property `client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}` is injected from a Kubernetes Secret.
- Positive introspection cache max 5 seconds per policy; route scope `orders.read`.
- API must check `iss`, `aud`, `exp`, and per-order permissions.

### Before rotation

The team checks:

1. Does the AS support **v1 and v2 simultaneously** for the same caller, or is a different client registration needed?
2. Do all pods read the secret from `secretKeyRef`, or do some pods have it hardcoded in old configs?
3. Does the Spring app support **hot-reloading credentials**? If not, a rolling restart is required.
4. Are RS pods actually using credentials with the same **secret version**?
5. Does the rollout have adequate `readiness` without overloading the AS?

### Executing rotation

When the AS supports overlap:

```text
AS: create v2 and allow v1+v2 temporarily
Secret manager: publish v2
Kubernetes: Secret reference resolves to v2 for new pods
Deployment: rolling restart orders-api
Telemetry: verify every active pod authenticates with v2
AS: disable v1
Operator: verify v1 is rejected and close rotation
```

**Do not log secret v2.** The team only tracks credential/version references and request outcomes. If a pod using v1 loses connectivity during rollout, it may fail when calling the AS after v1 is disabled; that is why a **coverage check** is necessary.

### During AS unavailability

If the AS times out and cache TTL has expired, the RS does not grant access even with a valid v2 credential. It may return a service error; **do not reuse stale token metadata** just because a secret rotation is underway.

### If v1 is discovered to be leaked

Do not wait for the overlap window to end just to preserve availability. Trigger the containment runbook: **disable v1 early based on risk level, isolate the leak source, issue v2 in a clean environment**, check for unauthorized introspection requests and potentially exposed privacy metadata. Where an attacker only holds the introspection credential, **do not assume they can mint tokens**, but verify the actual AS caller policy.

## 37. Production pre-deployment checklist

| Check | When does it PASS? |
| --- | --- |
| No real secrets in source/Git | Secret scanning/history review, test artifacts verified |
| No secrets in image/build layers | Image inspection/pipeline policy |
| No weak default credentials | Missing required variable fails startup |
| Boot config references env/secrets properly | Contract tests verify resolved properties without printing values |
| AS introspection URI pinned via trust config | Never accepts URL from client input |
| TLS/certificate verification enabled | Real HTTPS integration test in test environment |
| RS introspection caller has dedicated credential | Does not share Client/web/mobile secrets |
| AS limits caller permissions | Caller cannot inspect tokens outside its audience/tenant |
| Kubernetes Secret has RBAC/at-rest policy | No broad list/watch secrets grants, control plane audited |
| Secret manager bootstrap uses workload identity | No hardcoded master tokens |
| Mounted file permissions appropriate | Workload has needed access, not world-readable |
| Credential rotation has owner/runbook | v1→v2 transition matches AS capabilities |
| Spring RS actually reloads/rolls out when secret changes | Tested across multiple instances/zones |
| AS rejects old secret after rotation | Negative integration test |
| Wrong secret does not cause allow-all | Fails closed and classifies error |
| Spring Resource Server has scope/route policy | `SCOPE_*` matches actual grant |
| RS verifies issuer/audience/exp per contract | Does not stop at `active:true` |
| RS checks object/tenant authorization | Valid token scope alone is insufficient |
| DPoP/mTLS profile verified properly if present | No fallback to Bearer |
| Cache TTL/issuer/RS/tenant configured properly | Does not retain stale positives indefinitely |
| Revoke propagation measured | SLO verified across all RS instances |
| Actuator/env/configprops do not expose values | Unauthorized access blocked, redaction tested |
| Gateway/APM/SIEM do not log credentials | Verified against actual traces/logs |
| CI/tests do not use prod secrets | Synthetic test issuer/Client registration |
| Backups and support flows have retention | Secrets not copied into tickets |
| Incident response is actionable | Capable of disabling v1 and reissuing v2 |

The checklist must have **verifiable evidence**, not just be marked off with the assumption “the Spring framework already handles that.”

## 38. Common mistakes

1. **“Putting secrets in `application-prod.yml` is safe because the file only loads in production.”** False if the file is in Git/artifacts.
2. **“Env vars are a secret storage place that cannot be read.”** False: processes/operators/debugging can read them depending on permissions.
3. **“Docker `ARG` does not appear in image cache/history.”** Do not assume; avoid build-time secrets.
4. **“Kubernetes Secret Base64 is encryption.”** False: encoding does not protect data by itself.
5. **“Updating a Kubernetes Secret object makes Spring beans reload immediately.”** Not by default, especially with env injection.
6. **“Secrets mounted via `subPath` always update with the new Secret.”** Do not assume; verify mount behavior.
7. **“Need to copy the real secret into logs to verify it loaded properly.”** False: use version/reference and authentication results.
8. **“`@Value` automatically encrypts secrets.”** No; it only binds configuration.
9. **“RS `client-id` and `client-secret` are the same as mobile Client credentials.”** No: two different roles.
10. **“Enabling Spring `opaqueToken()` automatically validates issuer/audience in all cases.”** No: contract and validators are needed.
11. **“If the AS returns `active:true`, the token implicitly has permission for every order.”** False: scope, tenant, and owner still apply.
12. **“Introspection 401 means the user token was revoked.”** No: the RS caller credential may be wrong.
13. **“When the AS fails, temporarily enable allow-all to keep uptime.”** False: fail closed.
14. **“Rotating the RS secret automatically revokes access tokens.”** Not by default.
15. **“Every AS supports two client secrets simultaneously.”** There is no universal guarantee.
16. **“Once rotated, old pods automatically use the new secret.”** No if processes/beans hold old values.
17. **“Rolling back the image can go back to the disabled old secret.”** Should not happen; application rollback and credential lifecycle are separate.
18. **“Spring Actuator definitely masks every secret in all configurations.”** Must not be treated as the sole barrier.
19. **“Just turning off controller logs prevents token leaks.”** Proxies, HTTP clients, APM, and SIEM are also surfaces.
20. **“If the introspection credential is leaked, the attacker definitely has permission to sign JWTs.”** No; depends on caller permissions at the AS.
21. **“Once secrets are stored in Vault, IAM for the service account isn't needed.”** False: bootstrap identity also requires protection.
22. **“Using prod secrets in staging is more convenient and doesn't increase risk.”** False: expands blast radius.
23. **“A secret manager outage means every running pod immediately loses its credential.”** Not necessarily; depends on injection/cache/expiry.
24. **“With DPoP/mTLS, all credentials can be logged.”** No: sender-binding does not permit disclosing secrets/tokens.
25. **“CORS prevents other services from sending requests with bearer tokens.”** False: CORS is a browser mechanism, not a substitute for auth.
26. **“A MockMvc `opaqueToken()` test proves the RS secret works.”** False: the post-processor can bypass real introspection.

## 39. Self-check questions

1. Which secret does a Spring Resource Server need when calling token introspection, and how does that secret differ from a Bearer access token?
2. Is `client_id` a secret like `client_secret`? Why is metadata restriction still needed?
3. Why should the introspection client secret not be hardcoded in `application-prod.yml`?
4. What does an environment variable solve, and what does it not solve?
5. Name three places where a secret can leak even if it is not in Git.
6. At what stage does the Spring property placeholder `${RS_INTROSPECTION_CLIENT_SECRET}` operate?
7. Distinguish a custom-named placeholder env var from an environment variable using direct relaxed binding.
8. Why is a `.env` file not automatically read by Spring Boot?
9. What RBAC and encryption controls does a Kubernetes Secret require?
10. Why is Base64 in Secret YAML not encryption?
11. Does a secret provided via `secretKeyRef` automatically update inside the process when the Secret object changes?
12. How does Spring `configtree:` reading a mounted secret file differ from environment injection?
13. Does a mounted Secret volume changing its content guarantee that `OpaqueTokenIntrospector` changes its credential?
14. Why do `@Value` and `@ConfigurationProperties` not replace a secret manager?
15. When Vault is unavailable, how can the state of running pods and new pods differ?
16. Why should client secrets not be passed in Java command-line arguments?
17. During v1→v2 rotation, what must the AS, secret manager, and RS synchronize?
18. If the AS does not support two client secrets simultaneously, what operational options can be considered?
19. Why can old pods cause rotation to fail even after the Kubernetes Secret has changed?
20. Should a compromised credential keep its overlap until the end of the maintenance window? What decides this?
21. Does rotating the RS introspection secret automatically revoke access tokens and refresh tokens?
22. How does HTTP 401 from the introspection endpoint differ from HTTP 200 `{"active":false}`?
23. Why must unauthenticated HTTP not be used just to avoid AS TLS errors?
24. When a token is `active:true` but `aud` is wrong, what must the RS decide?
25. Why does sufficient `scope` not replace tenant/object-level authorization?
26. If a Spring route uses cookie sessions instead of a Bearer header, how must the `csrf().disable()` decision change?
27. Which Actuator endpoints and diagnostic tools must be evaluated for secret exposure risk?
28. Why must logs/traces of APM, gateways, and HTTP introspection clients be tested?
29. What testing plan proves the new secret is actually accepted by the AS?
30. Why is MockMvc `opaqueToken()` insufficient to prove the RS calls the AS with real credentials?
31. How should introspection caching handle TTL, key context, and fail-closed behavior?
32. If the RS caches positive results for 5 seconds, how does that affect revocation?
33. What is the difference between an invalid user token error and an invalid RS caller credential error?
34. Should an opaque token HMAC lookup key reside on the AS or the RS side, and why?
35. Why should the same secret not be used for local, staging, and production?
36. In an AS compromise incident, is rotating the RS credential enough to restore trust in introspection?
37. Build an emergency rotation checklist with owners, audit logging, and two-zone rollout.
38. Which metrics help detect that v1 is still used by pods without exposing the secret?

## 40. Applied exercise

Design a **Spring Boot orders-api** application running on Kubernetes using **opaque access tokens** with the following requirements:

- The AS only allows `orders-api` to introspect tokens with audience `orders-api`.
- No real secrets in source code, images, Docker build history, or CI logs.
- Credentials are provisioned from a secret management system via Kubernetes, with no prod credentials in staging.
- API `GET /api/orders/{id}` requires `orders.read` scope and object ownership.
- The RS checks `active`, issuer, audience, expiration, and sender-binding conditions if present.
- Positive introspection cache TTL at most **5 hypothetical seconds**, with an appropriate revocation budget.
- At least three pods, with rolling secret rotation without insecure fallbacks.
- When the AS rejects the new RS secret or times out, the API **fails closed**.

Submit the following deliverables:

1. Diagram of **secret source → orchestration → Spring Boot → AS**.
2. An `application.yml` containing **placeholders**, with no real credentials.
3. A Kubernetes Deployment using `secretKeyRef` or mounted secrets + configtree.
4. An IAM/RBAC matrix for platform operators, pod service accounts, and the AS introspection caller.
5. A v1→v2 rotation plan, stating clearly **whether the AS supports overlap or not**.
6. A test matrix for **missing/wrong secret, 200 active:false, AS timeout, wrong audience/scope, revoke, and old pods**.
7. Logging/Actuator/APM controls to avoid exposing raw tokens or secrets.
8. An incident response runbook when v1 is leaked: containment, reissue, audit review, and recurrence prevention.

Evaluation criteria: Not merely achieving “the application runs,” but proving **the secret is granted least privilege, the RS validates tokens and API authorization accurately, stale/revoked tokens are not used beyond limits, and dependency failures never turn into bypasses**.

**Key takeaway:** In a **Spring Boot Resource Server using opaque OAuth 2.0 access tokens**, the **introspection caller's `client-secret`** is an **RS→AS** credential, distinct from **Client→RS Bearer access tokens** and other keys/grants. Do not hardcode it in `application.yml`, Git, Docker images, or logs; use **runtime environment placeholders, mounted secrets/configtree, or a secret manager** with **IAM/RBAC, TLS, rotation, and auditing**. Environment variables and Kubernetes Secrets are only **part of the secret delivery path** and do not guarantee secrecy or reloading on their own. When rotating secrets, synchronize the **AS, secret manager, and all Spring instances**, verifying in practice before disabling old credentials (or emergency containment if leaked). **Changing the secret does not automatically revoke tokens**; the RS must still validate **`active`, issuer, audience, scope, expiration, sender-binding, and object authorization**, bound **cache TTL/revocation lag**, and **fail closed** when unable to introspect. A secure design protects **the secret value, the permission to use the secret, and every authorization decision derived from the token**.
