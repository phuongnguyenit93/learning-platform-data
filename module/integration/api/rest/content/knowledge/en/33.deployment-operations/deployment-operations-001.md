# Environment-Specific Configuration and Secret Management

A REST API that runs fine on a developer's machine can fail after deployment: `orders-api` mistakenly points to the staging database, the production frontend is rejected by CORS, JWT tokens are not accepted due to a wrong issuer, or partner credentials are accidentally printed into logs. These bugs usually do not lie in business algorithms; they stem from **environment-specific configuration** and **secrets** not being designed as part of the deployment contract.

This lesson belongs to the **Deployment and Operations** chapter of the `INTEGRATION_API_REST` module. The scope is a Java/Spring REST API designed around resources, URIs, HTTP methods/statuses, and data contracts; featuring pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing. The running example is `orders-api` calling `payment-api` and persisting to PostgreSQL. The same image is deployed to `dev`, `staging`, and `production`, while runtime configuration and secret access permissions differ.

Key principle: **application code and artifacts must not contain secrets or hardcoded dependency addresses for a single environment**. The environment determines configuration at deployment time, but must not arbitrarily weaken the API's own security controls.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish regular config, secrets, feature flags, and business data; identify where credentials must not be placed.
2. Design a single artifact to run across dev/test/staging/prod using externalized configuration, safe defaults, and clear precedence rules.
3. Use Spring Boot `application.yaml`, Spring profiles, environment variables, `@ConfigurationProperties`, and startup validation for their intended purposes.
4. Manage secrets following the principle of least privilege: runtime provisioning, never storing in Git/images, restricting logging, having a rotation/revocation lifecycle, and auditing.
5. Coordinate Docker/Kubernetes/secret managers to deploy, check readiness, roll back, and troubleshoot without leaking secrets.
6. Test scenarios involving misconfiguration, missing/expired secrets, HTTP authentication errors, wrong CORS/JWT configurations, and changes during rolling deployments.

## 2. Configuration and Secrets: Classify First

**Configuration** consists of parameters that tell a program how to operate in an environment: dependency URLs, timeouts, connection pool sizes, CORS allowed origins, OAuth issuer, cache TTL, quotas, or logging levels. A **Secret** is information that, if exposed, could help someone bypass a security boundary: passwords, API keys, OAuth client secrets, private keys, tokens, DB credentials, or mTLS private keys.

| Value | Classification | Example | Appropriate management location |
|---|---|---|---|
| Payment API base URL | Config | `https://payments.prod.example` | Environment-specific deployment configuration |
| HTTP timeout | Config | `2s` | Config validated and measured against SLOs |
| Spring `issuer-uri`/JWKS URI | Trust config | `https://id.example.com/realms/shop` | Approved config; never taken from request JWT |
| CORS allowed origins | Security config | `https://app.example.com` | Exact origin allowlist, review changes |
| Database JDBC URL | Infrastructure-sensitive config | `jdbc:postgresql://db.internal:5432/orders` | Non-public config; **do not embed user/password in URL** |
| Database password | Secret | Credential value | Secret manager/runtime mount |
| Payment API key | Secret | Partner key | Secret manager/runtime mount |
| JWT verification public key/JWKS | Public key/trust config | Public JWKS | May be public; still requires a trusted issuer source |
| JWT signing private key | Especially sensitive secret | Private key PEM/KMS handle | KMS/HSM/secret manager; restrict signing permissions |
| UI release feature flag | Config | `checkout_v2=true` | Audited flag/config service |
| Flag bypassing authorization | Dangerous design | `disable-auth=true` | **Do not** use as a production operational toggle |
| Order ID, amount, tenant | Business data | `ord_42` | Database/transaction; do not store as config secrets |

**Not all configs are public.** Internal URLs, network topology, service hostnames, or database schemas can be sensitive and should have restricted read access. However, protection levels must be distinguished: a timeout parameter should not be placed in a secret store just to be "more secure", while a password is placed in a ConfigMap for convenience.

### 2.1. One Artifact, Multiple Environments

Preferred deployment pattern:

```mermaid
flowchart LR
    S[Git source] --> B[Build + tests]
    B --> I[Immutable image + digest]
    I --> D[Deploy dev]
    I --> T[Deploy staging]
    I --> P[Deploy production]
    C[Environment configuration] --> D
    C --> T
    C --> P
    M[Secret manager + identities] --> D
    M --> T
    M --> P
```

The image is built **once**, then promoted by digest across environments. Do not rebuild code just to change a JDBC URL or API key. As a result, the binary tested in staging is identical to the production binary, making debugging and rollback straightforward. Store config revisions and deployment revisions separately to distinguish code changes from operational changes.

There should be **the same property names** and the same schema across all environments, differing only in **values**. Dev/test can use fake services or test secrets; staging uses a production-like system with isolated data; production uses real least-privilege identities/credentials and strict policies.

| Property | Development | Test/CI | Staging | Production |
|---|---|---|---|---|
| `app.payment.base-url` | Local mock/test server | MockWebServer/Testcontainers | Partner sandbox | Production payment service |
| `app.payment.request-timeout` | `3s` for debugging | Controlled `300ms` | Near production | Based on SLO/telemetry |
| `spring.datasource.url` | Developer-dedicated DB | Ephemeral per-test DB | Dedicated staging DB | Dedicated production DB |
| DB password/API key | Fake/local-only | Narrow-scope CI credential | Staging secret | Production secret |
| CORS allowlist | `http://localhost:5173` | Origin fixture | `https://staging-app.example.com` | `https://app.example.com` |
| JWT issuer/audience | Test realm | Mock issuer/test keys | Staging identity provider | Production identity provider |
| Logging | Can be verbose, still with redaction | Assert no secret leakage | Time-bounded debug | Restricted level, structured logs |
| Health readiness | Check startup/config | Fail-fast tests | Mandatory | Mandatory + rollout gates |

Do not copy production secrets or personal data to dev/test to make it "realistic". Even staging environments close to production must have separate credentials, databases, identities, network policies, and audits; if production data is ever used for testing, appropriate protection/anonymization processes must be in place.

## 3. Externalized Config Rules and Precedence

Spring Boot has multiple property sources: packaged config files, external files, environment variables, Java system properties, command-line args, test overrides, and sources added by the application or secret providers. **Higher-precedence sources can override lower-precedence values**; the exact order depends on the version and config data location, so check the Spring Boot documentation for the running version rather than memorizing a fixed list.

In design, establish clear conventions:

1. `application.yaml` inside the image contains **non-sensitive and safe defaults**, with no production passwords or API keys.
2. `application-<profile>.yaml` files may carry non-secret differences for dev/test. All critical production configurations should come from managed, reviewed deployment sources.
3. Deployment supplies environment variables or config/secret file mounts; CLI commands can override them, so inspect launch/entrypoint pipelines to avoid unintended variables.
4. The secret manager issues credentials based on runtime identity; secrets must never pass through Git, build caches, Docker build args, CLI arguments, or public HTTP responses.
5. The application validates the config contract at startup and **prevents the pod from receiving traffic if required config is missing**.

### 3.1. Spring Profiles Are Not a Security Boundary

Profiles such as `dev`, `test`, `staging`, and `prod` select configuration groups or beans. Profiles are selected via deployment (`SPRING_PROFILES_ACTIVE=prod`), **not via HTTP request paths, queries, or headers**. Choosing the wrong profile can point to the wrong dependencies, but a profile does not by itself prevent a service account from accessing production secrets or networks: IAM, network policies, and environment isolation are still required.

Basic configuration example (containing no secrets):

```yaml
# application.yaml
spring:
  application:
    name: orders-api

app:
  payment:
    base-url: https://payments.invalid
    request-timeout: 2s
  cors:
    allowed-origins: []
  public-base-url: https://api.invalid

management:
  endpoint:
    health:
      show-details: never
```

```yaml
# application-dev.yaml (do not commit real credentials)
app:
  payment:
    base-url: http://localhost:9091
    request-timeout: 3s
  cors:
    allowed-origins:
      - http://localhost:5173
  public-base-url: http://localhost:8080
```

Values like `*.invalid` prevent an unconfigured deployment from accidentally calling production. In a real application, you can **omit defaults for required properties** and let startup validation fail immediately, rather than using dummy values that run half-broken. Both choices must be intentional; the illustrative example below uses validation checks on the properties.

In production, deployment provides:

```text
SPRING_PROFILES_ACTIVE=prod
APP_PAYMENT_BASEURL=https://payments.prod.example
APP_PAYMENT_REQUESTTIMEOUT=1500ms
APP_PUBLICBASEURL=https://api.example.com
APP_CORS_ALLOWEDORIGINS_0=https://app.example.com
```

This illustrates **Spring relaxed binding** rules when converting canonical property names to env vars: replace dots with `_`, **remove hyphens**, uppercase, and use `_0` for list elements. For example, `app.payment.base-url` corresponds to `APP_PAYMENT_BASEURL`, not `APP_PAYMENT_BASE_URL`. For **lists of origins**, always **test the binding result** on the Spring Boot version in use rather than assuming a comma-separated string preserves list/escaping behavior. For complex configurations, prefer reviewed external files outside the image.

### 3.2. Never Let Client Data Drive Identity Config

Properties like `jwt.issuer-uri`, `allowed-origins`, `payment.base-url`, and `database.host` are **server sources of truth**. Never take an issuer/JWKS URL from a JWT's `iss`/`jku` claim and fetch it arbitrarily; never reflect arbitrary `Origin` headers in CORS; never accept `paymentBaseUrl` from a request body to redirect API calls that carry credentials. Those patterns can open authentication, authorization, or SSRF vulnerabilities.

If the business supports multiple partners, create an ID → approved endpoint registry, authorize which partners a tenant may use, and validate targets at the outbound transport layer. Environment configuration and user runtime choices must have a clear boundary.

## 4. Spring Boot: Strongly Typed Binding and Fail-Fast Validation

Reading configuration scattered across dozens of `System.getenv()`/`@Value` calls leads to duplicated property names, missing validation, and hard-to-test code. Prefer `@ConfigurationProperties` for config groups with clear contracts, specific data types, and `@Validated` with Jakarta Validation.

### 4.1. Typed ConfigurationProperties with Validation

```java
package com.example.orders.config;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import java.net.URI;
import java.time.Duration;
import java.util.List;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app")
public record OrdersSettings(
        @NotNull @Valid Payment payment,
        @NotNull @Valid Cors cors,
        @NotNull URI publicBaseUrl) {

    public record Payment(
            @NotNull URI baseUrl,
            @NotNull Duration requestTimeout) {}

    public record Cors(
            @NotEmpty List<@NotBlank String> allowedOrigins) {}
}
```

Register with:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

Spring Boot parses durations like `1500ms` or `2s` into `Duration` and binds nested `app.payment.*` groups into records. `@NotNull` and `@NotEmpty` prevent missing values, but **do not yet guarantee that URLs use HTTPS, timeouts are positive, or origins are valid**. These are **cross-field/semantic invariants** that must be additionally checked via a custom Jakarta Validator or startup policy:

```java
package com.example.orders.config;

import java.net.URI;
import java.time.Duration;
import java.util.Set;
import org.springframework.stereotype.Component;
import jakarta.annotation.PostConstruct;

@Component
public final class ConfigPolicy {
    private final OrdersSettings settings;

    public ConfigPolicy(OrdersSettings settings) {
        this.settings = settings;
    }

    @PostConstruct
    void validate() {
        URI payment = settings.payment().baseUrl();
        if (!payment.isAbsolute()
                || !"https".equalsIgnoreCase(payment.getScheme())
                || payment.getHost() == null
                || payment.getRawUserInfo() != null
                || payment.getRawFragment() != null) {
            throw new IllegalStateException(
                    "Invalid payment base URL configuration");
        }

        Duration timeout = settings.payment().requestTimeout();
        if (timeout.isZero() || timeout.isNegative()
                || timeout.compareTo(Duration.ofSeconds(10)) > 0) {
            throw new IllegalStateException(
                    "Invalid payment request timeout");
        }

        URI publicBase = settings.publicBaseUrl();
        if (!publicBase.isAbsolute()
                || publicBase.getHost() == null
                || publicBase.getRawUserInfo() != null
                || publicBase.getRawFragment() != null
                || !Set.of("https", "http").contains(
                        publicBase.getScheme().toLowerCase())) {
            throw new IllegalStateException(
                    "Invalid public base URL configuration");
        }

        for (String origin : settings.cors().allowedOrigins()) {
            URI uri;
            try {
                uri = URI.create(origin);
            } catch (IllegalArgumentException ex) {
                throw new IllegalStateException(
                        "Invalid CORS origin configuration");
            }
            if (!uri.isAbsolute() || uri.getHost() == null
                    || uri.getRawUserInfo() != null
                    || uri.getRawFragment() != null
                    || uri.getRawQuery() != null
                    || (uri.getRawPath() != null
                        && !uri.getRawPath().isEmpty())
                    || !Set.of("https", "http").contains(
                            uri.getScheme().toLowerCase())) {
                throw new IllegalStateException(
                        "Invalid CORS origin configuration");
            }
        }
    }
}
```

This is a **simplified pattern**: production should enforce explicit profile/environment rules (for example, allowing HTTP localhost only in dev), disallow `http://untrusted.example` in production, and check ports/IDNs/trailing dots consistently. Constructor validation during binding is preferable if you want to fail before dependent beans are created; `@PostConstruct` still achieves fail-fast behavior during Spring context startup, though it may run after some other initializations. Avoid putting URLs with userinfo, secrets, or sensitive values into exception messages.

Note that `URI.getPath()` can be an empty string or `/` when an origin has a trailing slash; this example **intentionally accepts only origins without a path**. A canonical origin consists solely of scheme, host, and port; this reduces configuration ambiguity.

### 4.2. Spring Security CORS Uses Config, Not Request Reflection

```java
@Bean
CorsConfigurationSource corsConfigurationSource(OrdersSettings settings) {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(settings.cors().allowedOrigins());
    cors.setAllowedMethods(List.of("GET", "POST", "PATCH", "DELETE"));
    cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "Idempotency-Key", "If-Match"));
    cors.setExposedHeaders(List.of("Location", "ETag"));
    cors.setAllowCredentials(false);

    UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/v1/**", cors);
    return source;
}
```

This bean requires importing `org.springframework.web.cors` classes. The security chain must call `http.cors(Customizer.withDefaults())` so preflight requests are handled before JWT authentication. When using cookies/sessions with `credentials: include`, you must use exact allowed origins, `Access-Control-Allow-Credentials: true` if required, and CSRF protection; never combine wildcard ACAO with credentials. CORS is not an authentication boundary, even when configured from production files.

### 4.3. Separate Security Config from Business Feature Flags

Do not use operational flags like `security.enabled=false` or `skip-jwt-validation=true` to "fix" production incidents. Trusted resource server properties like `spring.security.oauth2.resourceserver.jwt.issuer-uri` must be tested with real tokens, and audience validators must match the API. If the issuer changes during an identity provider migration, follow an approved transition plan rather than accepting any issuer or algorithm during the transition window.

## 5. Secret Lifecycle: Create, Distribute, Use, Rotate, Revoke

Secret management is not just "moving passwords out of source code". A secret has a **creation source, owner, permission scope, storage location, expiration, read events, rotation events, and revocation step**. If you do not know who can access a secret, which secret versions are still valid, and how to replace one when leaked, the system remains fragile.

```mermaid
flowchart LR
    A[Generate / Issue] --> B[Store in secret manager]
    B --> C[Grant runtime identity]
    C --> D[Mount / Fetch at runtime]
    D --> E[Use in outbound auth]
    E --> F[Rotate to new version]
    F --> G[Verify consumers + audit]
    G --> H[Revoke old version]
    H --> I[Expire / Delete securely]
```

| Step | Operational responsibility | Evidence/test |
|---|---|---|
| Issue | Sufficient entropy, right issuer, right environment, lowest scope | Sandbox credentials do not work in production; not shared across services |
| Store | Secret manager/KMS with encryption, RBAC, and audit | Read/write permissions separated; no secrets committed to Git |
| Distribute | Workload identity/service account fetches only its own secrets at runtime | Pod A cannot read secrets of pod/tenant B |
| Use | Send credential only to target dependency over verified TLS | Not leaked into URLs/queries, redirects, logs, traces, or arbitrary heap dumps |
| Rotate | Create new version, switch clients, verify, then revoke old version | Test overlap/rollback according to partner-supported mechanisms |
| Revoke | When staff leave, keys leak, or a service is compromised | Old secret loses access; audit records timestamp and owner |
| Monitor | Track secret fetch errors, near-expiration, anomalous usage | Alerts carry error codes/secret references, **never print values** |

### 5.1. Where Do Secrets Commonly Leak?

Leakage vectors to include in the threat model:

- **Source control:** `application-prod.yaml` containing passwords, committed `.env` files, test fixtures with real tokens, Git history retaining keys after line deletion.
- **Build/CI:** Dockerfile `ARG API_KEY` or `ENV TOKEN=...` baking credentials into image layers/history; build logs printing env vars; artifacts/test reports attaching responses with tokens.
- **Runtime:** process environment, command-line arguments, `/proc`, debug endpoints, thread/heap dumps, core dumps, JVM diagnostic commands; readable by users or processes with sufficient privileges.
- **HTTP:** `?api_key=...` in query strings logged by reverse proxies/access logs; `Authorization` headers logged in full; redirects to untrusted hosts; TLS verification disabled.
- **Framework/observability:** exceptions printing config objects, `@ConfigurationProperties` records with default `toString` exposing secrets; Actuator `env`/`configprops` or trace/span attributes exposed.
- **Browser/frontend:** server secrets bundled into JS, static config files, `NEXT_PUBLIC_*`/`VITE_*`, HTML, or JSON responses. Everything sent to the browser must be treated as public to the user.
- **Operations:** pasting credentials into tickets/chats/dashboards, console screenshots, or sharing manifests containing plaintext Secret YAML.

If a secret is found committed to Git, **deleting the file or amending the commit is not enough**: you must revoke/rotate the credential per procedure, assess where the repository was cloned/cached/indexed, and scrub history if appropriate. Never assume a secret is "unseen" simply because a repository is private.

### 5.2. Secret Access Permission Model

Prefer **workload identity** so the runtime authenticates directly with the secret manager, instead of storing yet another "master API key" inside the pod to fetch other secrets. For example, service account `orders-api` only has read permission for `orders/prod/payment-api-key` and `orders/prod/db-credentials`; it cannot list all secrets, modify or grant permissions, or access staging or another service's secrets.

Additional constraints:

1. **Environment isolation:** separate cloud accounts/projects, namespaces, VPCs, and key policies where feasible; never reuse prod credentials in dev/staging.
2. **Least privilege:** DB user only accesses required schemas/tables; payment key only calls required business APIs.
3. **Short-lived credentials:** prefer dynamic DB credentials, workload identity, or short-lived tokens when supported; reduces exposure window if compromised.
4. **Audit:** who/which job read, updated, or revoked; monitor anomalous behavior without logging plaintext.
5. **Emergency access:** break-glass access requires approval, expiration, logging, and revocation procedures; never use a static admin account in application config.

Do not assume every secret manager automatically rotates all credentials. **Rotation policy, application credential reload, and provider acceptance of the new version** are three independent parts that must all be verified together.

## 6. Loading Secrets into Spring Boot at Runtime

There are three common approaches:

| Provisioning method | Pros | Trade-offs to account for |
|---|---|---|
| **Environment variable** `DB_PASSWORD` | Easy to deploy, widely supported by frameworks | Can leak via debug/inspect tools or process environment; changes usually require restart; do not print env |
| **File mount** (K8s Secret/CSI/secret agent) | File permissions can be restricted, easy to configure with `configtree` | App needs path, read permissions, refresh/restart semantics; secret still resides on container filesystem |
| **Secret manager SDK** via workload identity | IAM/leases/audit, dynamic credentials, active refresh | Network/latency/quota dependency, cache/TTL/circuit breaker, error handling and bootstrap identity |

With env vars, secrets exist in the process environment and dumps; file mounts are not "absolutely safe" either since a process with read access can still expose them. Choose based on threat model and platform; always combine with IAM/RBAC, restricted privileged debugging, auditing, and redaction.

### 6.1. Spring Config Data with configtree

Spring Boot supports `configtree:` to read each file in a directory as a property; well suited for mounted secret files. Example **file paths inside the container**:

```text
/run/secrets/
  app.payment.api-key
  spring.datasource.username
  spring.datasource.password
```

At runtime, configure:

```yaml
# application-prod.yaml: path only, NO secret contents
spring:
  config:
    import: "configtree:/run/secrets/"
```

The file `/run/secrets/app.payment.api-key` contains the key *value*, not `app.payment.api-key=...`; the filename is the property name. Declaring `configtree:` (without `optional:`) causes a startup failure if the config directory is missing, appropriate for deployments requiring secrets. If choosing `optional:configtree:...` for development convenience, enforce bean-level validation so production cannot silently skip secrets. Mounted files **must have matching names/keys** and the app must have read permission; key name handling and property source ordering follow the running Spring Boot version.

A bean encapsulating the credential without accidentally printing it via `record.toString()`:

```java
package com.example.orders.integration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public final class PaymentCredential {
    private final String apiKey;

    public PaymentCredential(
            @Value("${app.payment.api-key}") String apiKey) {
        if (apiKey == null || apiKey.isBlank()
                || apiKey.indexOf('\r') >= 0
                || apiKey.indexOf('\n') >= 0) {
            throw new IllegalStateException(
                    "Invalid payment credential configuration");
        }
        this.apiKey = apiKey;
    }

    String value() {
        return apiKey;
    }

    @Override
    public String toString() {
        return "PaymentCredential{apiKey=<redacted>}";
    }
}
```

The validation above assumes the API key contract **forbids newline characters**. If a secret file was created by a command appending a trailing newline, fix the secret provisioning (e.g., avoid trailing newlines when creating the key) rather than blindly calling `trim()` on all credentials: some valid secrets contain whitespace and trimming can alter meaning. `String` in the JVM has no guaranteed memory zeroing; for more sensitive keys such as private keys, prefer KMS/HSM or signing mechanisms that never export the private key onto the application heap.

A client calling a host **fixed from server config** and sending the key only to that service:

```java
package com.example.orders.integration;

import com.example.orders.config.OrdersSettings;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
class PaymentClientConfiguration {
    @Bean
    RestClient paymentRestClient(RestClient.Builder builder,
                                 OrdersSettings settings,
                                 PaymentCredential credential) {
        return builder
                .baseUrl(settings.payment().baseUrl().toString())
                .requestInterceptor((request, body, execution) -> {
                    request.getHeaders().set(
                            "X-Api-Key", credential.value());
                    return execution.execute(request, body);
                })
                .build();
    }
}
```

**Non-negotiable conditions:** the HTTP transport must restrict redirects, allowed schemes/hosts/ports, TLS certificate verification, timeouts, retries, and response size. Never allow callers to supply a target URL and then use a client carrying `X-Api-Key` to call it; that risks SSRF and credential exfiltration. For redirects, default to **not following redirects** or validate each hop and strip credentials across origins; do not assume the interceptor automatically protects the key. Only use the outbound auth scheme actually specified by the provider; `X-Api-Key` here is an assumed contract.

If a credential is updated in the secret store or mounted file after startup, the `PaymentCredential` bean above **will not reload the value automatically**. A restart/rolling deployment or a specifically designed and tested refresh mechanism is required, especially if rotating credentials involves HTTP connections, JDBC pools, mTLS sessions, or signers.

### 6.2. Kubernetes ConfigMap and Secret: Path Example

Simplified example manifest. `ConfigMap` holds only **non-secret** parameters; `Secret` is provisioned separately from a secret manager/external secret controller or administrative workflow. Do not place literal secrets into source code or this manifest itself:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api-settings
data:
  APP_PAYMENT_BASEURL: "https://payments.prod.example"
  APP_PAYMENT_REQUESTTIMEOUT: "1500ms"
  APP_PUBLICBASEURL: "https://api.example.com"
  APP_CORS_ALLOWEDORIGINS_0: "https://app.example.com"
  SPRING_DATASOURCE_URL: "jdbc:postgresql://db.internal:5432/orders"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      containers:
        - name: orders-api
          image: registry.example.com/orders-api@sha256:REPLACE_WITH_VERIFIED_DIGEST
          envFrom:
            - configMapRef:
                name: orders-api-settings
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: prod
          volumeMounts:
            - name: runtime-secrets
              mountPath: /run/secrets
              readOnly: true
      volumes:
        - name: runtime-secrets
          secret:
            secretName: orders-runtime-credentials
            items:
              - key: payment-api-key
                path: app.payment.api-key
              - key: db-user
                path: spring.datasource.username
              - key: db-password
                path: spring.datasource.password
```

A Kubernetes Secret **is not encrypted merely because YAML contains base64**. You must configure encryption at rest (typically via KMS), RBAC, restricted API server/etcd read access, namespace isolation, and workload identity. Secret mounts are files managed by kubelet; when a Secret changes, standard projected volumes may update after a delay, **but Spring Config Data bound at startup does not automatically refresh beans or connection pools**. A different CSI driver or secret agent also has its own refresh semantics. Therefore, key rotation must coordinate the secret backend, sync mechanism, application restart/refresh, and connection verification.

In the example, when profile `prod` is active, `application-prod.yaml` imports `configtree:/run/secrets/`; the property-named files under the mount provide the credentials. `envFrom` injects regular configuration from the ConfigMap into the environment. A real deployment must fill in a **valid digest**, configure resource requests/limits, readiness/liveness, network policies, service accounts/RBAC, and a rollout strategy before use. Do not treat this simplified manifest as a complete production security design.

If staging and production share a cluster, do not rely solely on namespaces as an absolute boundary: verify RBAC, IAM, network policies, admission policies, and data separation. Having a `serviceAccountName` alone does not prove IAM permissions are appropriate or not overly broad.

## 7. Rotation, Revocation, and Secret Retrieval Failures

Secret rotation must answer four questions: **who issues the new version, which versions the receiver accepts, how the application loads the new version, and when the old version is revoked**. Changing the value in a secret manager does not automatically update applications that already cached the credential.

### 7.1. Rotation Procedure with Overlap Window

Suppose the payment provider supports two simultaneously valid API keys:

1. Prepare key **B** with the same least-privilege permissions needed as key **A**; store it in the secret manager by version, never send the value through a ticket.
2. Update the new runtime to use B: new secret mount or token provider. Perform a rolling deployment or reliable reload mechanism so each pod switches to B.
3. Run canary checks, health/readiness, and controlled test calls. Metrics confirm the authentication error rate with the payment provider has not increased; verify all pods are using B via **version metadata**, without logging the key value.
4. Only after all consumers have switched, revoke A. Monitor for late errors from a job, worker, or cronjob still using the old key.
5. Record rotation audit logs and shorten lifetimes of similar tokens/certs/credentials if needed.

If the provider does not allow two credentials simultaneously, you need a cutover/downtime-risk plan, rollback plan, or an officially supported transition mechanism; never assume you can always keep key A for rollback. For DB passwords, implementation depends on the database, connection pool, and whether two accounts/credentials can coexist. For JWT **signing keys**, rotation design typically publishes the new public key to JWKS, begins signing with the new private key, keeps the old public key long enough to validate unexpired tokens, and only then removes it; public keys are not secrets, but private signing keys must be protected.

### 7.2. When the Secret Manager or Mount Fails

Distinguish scenarios:

| Failure | Safe behavior | Mistake to avoid |
|---|---|---|
| Required secret missing at startup | **Fail fast**, pod stays not ready | Starting with an empty key or unauthorized old fallback secret |
| Secret manager temporarily unreachable | May use a **still-valid** cached credential per TTL/lease policy; alert | Disabling TLS verification or using a default admin credential |
| Secret expired/revoked | Stop calling downstream with the invalid secret, refresh or fail | Retrying continuously with the same broken key, causing a failure cascade |
| New secret does not work | Pause rollout, investigate version and provider auth | Printing the secret value to debug |
| Secret leaked | Emergency revoke/rotate, assess accessed logs/artifacts/data | Deleting the config line and treating it as resolved |
| Lost secret read permission | Become not ready / stop taking traffic needing the secret, alert on RBAC | Widening read permissions across the whole namespace/secret store |

**Fail closed** means not bypassing authentication or picking a default key when a secret fails. However, "fail closed" must align with business needs: a read-only public catalog endpoint may stay operational if the payment key fails, whereas a payment creation endpoint must reject requests cleanly. Separate readiness/degraded modes according to actual serving capability; do not let a simplistic health check claim all routes are healthy when a required payment component is down.

### 7.3. Do Not Assume Rotation Is Automatic

A change in a mounted secret file does not mean the following objects have picked up the new value:

- Spring `@ConfigurationProperties`/`@Value` beans created at startup.
- `RestClient` interceptors holding an old credential instance.
- JDBC connection pools with open connections or cached auth credentials.
- TLS `SSLContext`, client certificates, or HTTP connection pools holding established sessions.
- Scheduled jobs, separate workers, or queue consumers not rolling-restarted alongside the web deployment.

You need safe **version observability**: you may log non-sensitive version codes, non-sensitive version identifier hashes from the secret manager, or rotation timestamps (per policy), but never log raw secrets or direct hashes of weak passwords susceptible to offline brute-forcing. For TLS/JWT, verify key IDs/certificate serials cleanly without printing private keys.

## 8. How Does Misconfiguration Affect the HTTP Contract?

In a REST API, configuration errors can surface as HTTP status codes seen by clients. Distinguish **client credential errors** from **the service's own credential/config errors**. Never pass raw upstream errors or secret versions out to users.

| Scenario | Typically appropriate HTTP outcome | Key rule |
|---|---|---|
| Client sends no JWT or JWT has wrong signature/issuer/audience/expiry | `401 Unauthorized` + Bearer challenge | Do not relax the validator just to "make the API work" |
| Valid JWT but insufficient scope or order ownership | `403 Forbidden` (or 404 per policy) | CORS config does not replace authorization |
| Malformed JSON or invalid field | `400 Bad Request`/`422 Unprocessable Content` per contract | Do not confuse with secret/config failure |
| Payment dependency returns `401` because **`orders-api`'s API key** was revoked | Upstream/dependency error, typically mapped to `502` or `503` per policy | **Do not** forward as 401 making the client think their token is wrong; alert ops |
| Secret manager unreachable and no valid credential available | Service temporarily unable to serve some operations: typically `503 Service Unavailable` | Fail closed, never send requests with an empty key |
| Outbound request to payment times out | `504 Gateway Timeout` if the API acts as a gateway and the contract specifies it | Maintain timeout budget, idempotency; do not blindly retry payment POST |
| Rate limit exceeded | `429 Too Many Requests` | API quota is a separate policy; secret error is not 429 |
| Required secret missing at pod startup | Not ready / receives no requests | Do not serve 500 responses to traffic when startup is invalid |
| CORS origin not allowlisted | Browser blocks reading cross-origin response | Do not grant resource permissions just by adding an origin to the allowlist |

Example when a payment key configuration is revoked, if the API is still handling requests and proactively returns a temporary error:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
X-Correlation-ID: 5d70ee7d-df62-4ca7-a2cb-8b1e61cb6c20

{
  "type": "https://api.example.com/problems/dependency-unavailable",
  "title": "Dependency temporarily unavailable",
  "status": 503,
  "detail": "The operation cannot be completed right now"
}
```

The response **must not** contain "Payment key v3 rejected by host 10.0.2.9", raw upstream bodies, secret values, stack traces, or DB account names. Internal logs may record `errorCode=PAYMENT_CREDENTIAL_REJECTED`, `deploymentRevision`, and a **non-sensitive secret version reference** for operators to investigate. `Retry-After` should only appear when the system has grounds to predict recovery time; avoid creating a retry storm on a configuration failure that could persist.

### 8.1. Connection to Idempotency and Side-Effecting Operations

If `POST /v1/payments` times out right after upstream has committed, rotating the secret or rolling back the app and retrying **does not prove** the transaction was not recorded. The API should require/support `Idempotency-Key`, store the request fingerprint and outcome scoped by tenant/caller, and provide a payment status lookup or reconciliation resource. An idempotency key is not a secret, yet it must not be used as authorization proof or allow others to query transactions.

When a new JWT issuer/JWKS configuration is rolled out, JWT validation must still rely on trusted issuer/audience/algorithm/key sets. Suddenly changing the issuer does not mean every request should return 500; tokens invalid under the new policy normally return 401, while cutover issues must be handled via a migration/compatibility plan rather than letting the system accept any issuer.

### 8.2. OpenAPI and Environments

OpenAPI describes the **stable API contract** such as `paths`, methods, statuses, schemas, and auth schemes; environments may differ in server base URLs. Never embed real API keys, passwords, Bearer tokens, or internal JDBC URLs into the spec or `examples`.

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
servers:
  - url: https://api.example.com
paths:
  /v1/orders:
    post:
      security:
        - bearerAuth: []
      responses:
        "201":
          description: Order created
        "401":
          description: Invalid or missing access token
        "403":
          description: Insufficient permission
        "503":
          description: A required dependency is unavailable
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
```

Simplified spec example to illustrate security/config, not a substitute for a complete OpenAPI spec. You can maintain a spec with environment-specific `servers` or a normalized runtime-generated server URL; never turn an arbitrary client-spoofed `Host`/`X-Forwarded-Host` into public links. If processing forwarded headers behind a reverse proxy, trust only configured proxies.

## 9. CI/CD: Build Once, Validate Config, Then Promote

A config or secret change **is a risky operational change**, not "review-exempt" simply because code did not change. A sound pipeline:

```mermaid
flowchart TD
    A[Source + reviewed config] --> B[CI: tests + secret scan + SCA]
    B --> C[Build immutable image]
    C --> D[Sign/store digest + SBOM]
    D --> E[Deploy staging with staging identity]
    E --> F[Smoke + security + contract tests]
    F --> G[Approve production config/secret references]
    G --> H[Canary / rolling production]
    H --> I{SLO and security gates pass?}
    I -->|Yes| J[Promote and audit]
    I -->|No| K[Stop rollout / rollback safely]
```

### 9.1. Before Deploy

- **Secret scanning** across code, Git history, test artifacts, and CI output; never print all environment variables to debug pipelines. Have a revocation workflow when a leaked key is detected.
- **Static/dep scanning and SBOM:** evaluate exploitable dependencies, provenance, and image signing as supported by the platform. Pin image digests to prevent tag mutation after review.
- **Config schema validation:** every required property has a valid value and type; production has no `localhost`, `*.invalid`, unencrypted HTTP (except approved exceptions), demo issuers, wildcard CORS, or auth-bypass flags.
- **Manifest/policy validation:** namespaces, service accounts, RBAC, mounts, network policies, TLS, health probes, resource limits. CI does not need read access to production secret values to validate that **secret references exist and permissions are approved**.
- **Migrations:** DB schema is compatible with both old and new versions during rolling deployments; do not make code rollbacks depend on schema elements that were immediately dropped.

### 9.2. Safe Rollout

1. Deploy to staging using the **exact same image digest** bound for production, but with isolated staging secrets and data.
2. Run smoke tests: health/readiness, public/non-public `GET` per auth contract, `401` on invalid token, `403` on missing scope, `201/Location` if creating test resources, CORS preflight from allowed and disallowed origins.
3. For payments, test only sandbox flows or test transactions with reconciliation; do not execute unnecessary real charges just to verify a rollout.
4. Canary a slice of production traffic; monitor `5xx`, unusual `401/403`, p95/p99 latency, payment provider auth failures, secret fetch failures, connection pools, and readiness flaps. Keep a pre-rollout baseline to distinguish new regressions.
5. Promote step by step, keeping release revision, config revision, and secret reference version in the audit trail. If rolling back, **never restore a revoked secret or compromised key** just because the older version runs more easily.

A production rollout may require deploying app and secrets in order: provision secret B accepted by the provider → update secret reference, roll out pods → verify → revoke A. Reversing the order or forgetting background workers can cause outages. Rotation and rollback procedures should be rehearsed regularly.

## 10. Readiness, Liveness, and Config Drift

**Liveness** answers whether the application should be restarted; **readiness** answers whether this instance should receive traffic yet. If configuration is invalid, the app should fail startup; if a dependency is temporarily slow, do not automatically kill/restart every pod because liveness depends on the DB or secret manager, creating a restart storm.

Minimal Spring Boot Actuator example:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
  endpoints:
    web:
      exposure:
        include: health,info
```

In Kubernetes, probes can call `/actuator/health/liveness` and `/actuator/health/readiness` when configured appropriately. Actuator access authorization, `management.server.port`/management network management, and `show-details` must be reviewed; **never expose `/actuator/env`, `/actuator/configprops`, `/actuator/heapdump`, or debug endpoints to the Internet**. Even when the framework provides sanitization, do not rely solely on display masking.

Readiness should represent actual ability to serve traffic: required configs present, server ready, pools appropriately initialized, critical endpoints operational per policy. However, making readiness depend on every upstream can remove all pods from the load balancer when a single dependency has issues; select dependency checks intentionally and separate degraded states by business function. A payment key failure might make `POST /v1/payments` temporarily unavailable while `GET /v1/catalog` remains healthy; monolithic architectures may need deliberate readiness decisions or workload separation to reduce blast radius.

### 10.1. Config Drift

Config drift occurs when two replicas running the same code version have different property/secret references, or when staging and production diverge on an unrecorded attribute. Drift can cause issues like "only 1/3 of requests return 401" because one pod uses an old JWT issuer.

Record **config revisions/hashes of non-sensitive data and reference/version IDs** after review, never logging secret values. Compare revisions across replicas and alert on divergence. If a fingerprint is needed to detect differing secrets, use metadata/versions provided by the secret manager rather than hashing passwords directly and printing hashes to logs; hashes of weak secrets still aid offline attacks.

Changing env/config sources typically requires a **rollout restart**. Do not assume updating a ConfigMap, Secret, or flag system automatically updates every bean, client, pool, and job in real time. If dynamic config is needed, consistently define source, TTL, atomicity, audit, validation, and rollback; avoid uncontrolled hot-reloading of security properties like issuers, algorithms, or CORS.

## 11. Testing Configuration and Secrets Across Layers

Running unit tests on `OrderService` alone will not catch missing properties, `Duration` binding errors, wildcard CORS in production, or a pod lacking permission to read a mounted file. Test from **schema/config classes** up to the **HTTP API and deployment environment**.

### 11.1. Unit/Application Context Tests: Misconfiguration Must Fail Fast

With Spring Boot Test, `ApplicationContextRunner` creates a lightweight context, passes test properties, and verifies startup validation:

```java
package com.example.orders.config;

import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.autoconfigure.validation.ValidationAutoConfiguration;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;

class OrdersSettingsTest {
    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties(OrdersSettings.class)
    @Import(ConfigPolicy.class)
    static class Config {}

    private final ApplicationContextRunner runner =
            new ApplicationContextRunner()
                .withConfiguration(AutoConfigurations.of(
                        ValidationAutoConfiguration.class))
                .withUserConfiguration(Config.class)
                .withPropertyValues(
                        "app.payment.base-url=https://payments.test.example",
                        "app.payment.request-timeout=500ms",
                        "app.public-base-url=https://api.test.example",
                        "app.cors.allowed-origins[0]=https://app.test.example");

    @Test
    void bindsAndValidatesConfiguration() {
        runner.run(context -> {
            assertThat(context).hasNotFailed();
            OrdersSettings cfg = context.getBean(OrdersSettings.class);
            assertThat(cfg.payment().requestTimeout().toMillis())
                    .isEqualTo(500);
            assertThat(cfg.cors().allowedOrigins())
                    .containsExactly("https://app.test.example");
        });
    }

    @Test
    void rejectsWrongPaymentScheme() {
        runner.withPropertyValues(
                "app.payment.base-url=ftp://payments.test.example")
            .run(context -> assertThat(context).hasFailed());
    }

    @Test
    void rejectsNegativeTimeout() {
        runner.withPropertyValues(
                "app.payment.request-timeout=-1s")
            .run(context -> assertThat(context).hasFailed());
    }
}
```

This test example assumes `spring-boot-starter-validation` along with test dependencies, and `ConfigPolicy`/`OrdersSettings` as in Section 4. Across different Spring Boot versions, verify test API support for `hasNotFailed()/hasFailed()`; what matters is that **the context genuinely fails** and the error does not print secrets. If test config picks up values from developer/CI machine environments, actively clear unintended overrides or use isolated property names.

Additional tests to include:

- Missing a required field (base URL, timeout, allowed origins, issuer/audience) → context is not ready; do not continue with arbitrary defaults.
- ConfigMap using `APP_PAYMENT_BASE_URL` violating relaxed binding rules for `app.payment.base-url` → test the binder to catch keys not being read properly.
- Timeout set to `abc`, `0ms`, or `-1s`; CORS origin containing a path or userinfo; payment URL pointing to `localhost` in the prod profile.
- Two property sources overriding each other → inspect **sanitized effective values**, without dumping the entire environment.
- `dev` profile forbidden when the deployment target is production per admission/pipeline policy; test `SPRING_PROFILES_ACTIVE=prod` from manifests.

### 11.2. Testing Secrets from Runtime Sources Without Real Secrets

For local/CI, use fake credentials **generated specifically for testing**. You can create a temporary directory containing files named `app.payment.api-key`, `spring.datasource.username`, and `spring.datasource.password`, then configure `spring.config.import=configtree:<temp-dir>/`. Verify:

1. Complete files, proper permissions, and valid fake key format → application context starts successfully.
2. Missing secret file or wrong import path → startup fails; does not run with an empty key.
3. Fake key containing CR/LF when forbidden by contract → fail-fast without printing the key value.
4. File modified **after startup** → test explicitly documents that the bean keeps the old credential until reload/restart, without assuming hot reload.
5. Error/log/trace/HTTP responses do not contain a fake marker string such as `UNIT_TEST_PAYMENT_KEY_DO_NOT_LOG_42`. Tests must capture logs/traces via a controlled harness and assert the marker is absent.

Tests should not require CI to read production secrets. If CI needs a real secret to test partner sandbox integration, use a **narrow-scoped sandbox credential** via an identity/secret store, limit retention, and revoke when no longer needed. Never turn a token copied by a developer from production into a "temporary fixture".

### 11.3. HTTP Contract and Security Tests

To prove security configuration is effective, test endpoints like a real client:

| Scenario | Setup | Expectation |
|---|---|---|
| Valid JWT | Correct issuer/audience/signature/scope for the env | `GET /v1/orders/{id}` returns result per resource permissions |
| JWT from another issuer | Token validly signed by a different issuer | `401`, never accepted due to misconfigured production endpoint |
| JWT lacking scope | Valid token, missing `orders:write` | `403` on `POST /v1/orders` |
| Order of another tenant | Valid token, correct general scope | Blocked by service (403 or 404 per contract) |
| Staging origin in production | `Origin: https://staging-app.example.com` | Not granted production ACAO; preflight denied |
| Production origin | `Origin: https://app.example.com` | Correct CORS, allowed headers/methods accurate |
| Invalid fake provider key | Mock payment returns 401 for **backend credential** | API does not return 401 "invalid client token"; classifies as dependency error |
| Secret provider temporarily down | No valid credential available | Fail closed; secret-dependent operations return 503/not ready per policy |
| Error response | Invalid token, validation error, dependency down | Proper Problem JSON/status, contains no secret values |
| Cache/headers | Personal data and `Location` after POST | Appropriate `Cache-Control`; environment-specific public URI, no private host leaked |

`MockMvc` can verify methods/statuses/headers/JSON and Security filters, but `spring-security-test`'s `jwt()` creates a mock Authentication; **it does not prove a real JWT has valid issuer, audience, and signature**. To test JWT config, use integration tests with a test issuer/JWKS server and real signed tokens or a test identity provider. Also test the app behind a gateway/TLS since forwarded headers, CORS, `Location`, and auth errors can be altered by proxies.

An illustrative MockMvc fragment:

```java
// This test requires Spring Security Test and the real filter chain.
mockMvc.perform(get("/v1/orders/ord_42"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
            "WWW-Authenticate", startsWith("Bearer")));

mockMvc.perform(post("/v1/orders")
        .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read")))
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"items\":[{\"sku\":\"SKU-42\",\"quantity\":1}]}"))
    .andExpect(status().isForbidden());
```

The snippet above is a fragment inside a test class importing `MockMvc`/Spring Security matchers; not a standalone Java program. It checks scopes/methods, whereas tenant ownership, secret config, and real JWT verification belong in separate tests. Do not disable `SecurityFilterChain` or cookie API CSRF policies just so tests can skip auth.

### 11.4. Testing Docker/Kubernetes and Rotation

In an isolated test namespace, create **fake** ConfigMaps/Secrets, run pods, and verify:

- Secret mounts have the right filenames/properties and permissions; workloads cannot see secrets from other namespaces/services.
- Pod is not ready if a required secret is missing, path is wrong, or service account lacks permission; errors do not log secret values.
- After replacing with secret B, perform a **rolling restart** as designed; verify each pod uses B via sandbox behavior or version metadata, not by printing secrets.
- When A is revoked, no web pod, cronjob, or queue worker continues calling with A; audits and alerts fire if any consumer remains.
- Image rollback works with current schema/config and **still-valid** secrets; never restore keys revoked due to leakage.
- Client `401/403`, `503` when dependencies are unavailable, and CORS/header/cache policies remain consistent through ingress.
- Secret outages, DB auth failures, and startup delays do not trigger restart storms or allow unready pods to receive traffic.

Kubernetes tests should avoid destructive actions on real clusters; use a test environment with isolated data and credentials. **Never run `kubectl get secret -o yaml` for debugging and paste the output into a ticket.** Observing secret reference names/versions and mount status from authorized deployment/pod metadata is sufficient for most verification steps.

## 12. Observability and Runbooks for Config/Secret Incidents

Metrics, logs, and audits must pinpoint the **failing parameter or stage** without exposing values. Examples of signals:

| Signal | Recommended labels | What to avoid |
|---|---|---|
| `config.validation.failure.total` | service, environment, bounded reason code | Printing entire config objects in metrics |
| `secret.fetch.failure.total` | provider type, failure category, service | Using arbitrary secret paths/tokens/usernames as labels |
| `secret.rotation.lag.seconds` | credential class, environment | Exposing raw secrets or hashes of weak passwords |
| `http.client.requests` | dependency alias, status class | Logging full Authorization/query URIs containing credentials |
| `http.server.requests` | method, route template, status | Unbounded metric labels with order ID, tenant ID, request ID |
| `deployment.config.revision` | reviewed revision ID | Exposing JSON configs containing sensitive details |
| `readiness.flaps.total` | deployment, reason code | Automatically restarting all pods when an upstream is slow |

A log entry can retain `errorCode=SECRET_NOT_AVAILABLE`, service, config revision, and trace/correlation ID to locate events. For errors returned to clients, use titles/details that do not expose internal dependencies or secret store paths. Trace/span attributes also count as telemetry; never attach `apiKey`, `Authorization`, tokens, passwords, or JDBC URLs with credentials.

### 12.1. Incident: After Rollout 1/3 of Requests Return 401

Runbook:

1. Determine whether `401` comes from the **API resource server** or upstream payment. If upstream returns 401 due to a service key, do not ask clients to re-authenticate.
2. Compare deployment/config revisions across replicas; check issuer URI, audience, trusted JWKS, and rollout order **using non-sensitive config values**.
3. Check network/TLS to the identity provider, JWKS cache, and key rotation process; never disable JWT signature verification.
4. If only one replica is wrong, halt rollout / drain the faulty instance from traffic; fix config and redeploy the approved revision.
5. Test valid tokens, wrong issuer, wrong audience, and check CORS/error responses before promoting. Document which change resolved the issue.

### 12.2. Incident: Payment Starts Returning Errors After Key Rotation

Runbook:

1. Identify when key version B was issued, mounted, and loaded by each pod/worker; correlate with provider auth error rates and idempotency failures.
2. Verify the workload identity/service account has permission to read secret B, mount path/property matches, and Spring beans/clients actually loaded the new version. **Do not** print values to "compare".
3. Verify the provider granted B the right permissions/scopes and supports A/B overlap.
4. If B is broken, pause rollout; roll back to A **only if A is still valid and not revoked due to compromise**. Otherwise, issue B2 via the replacement process and coordinate cutover.
5. Check background jobs/workers and JDBC/HTTP pools for stale versions; measure recovery and audit outcomes. For payments, reconcile transactions that timed out to avoid retries causing duplicate charges.

### 12.3. Incident: API Key Found in Git or Logs

1. Classify the secret, its scope, and where it may have appeared (Git history, build cache, images, CI logs, log collectors, tickets, chats). Do not re-paste the secret in reports.
2. Revoke/rotate the credential **immediately according to risk severity**, coordinating consumers and providers; do not wait for Git cleanup before revoking.
3. Audit secret usage, anomalous activity, and accessed data; inspect other tokens/credentials that may have been exposed in the same environment.
4. Eliminate the leak source (debug logging, toString, query URLs, secret env dumps, missing RBAC), adjust access/retention and artifact history appropriately.
5. Add regression tests, scanners/policies, and rotation drills; monitor until no calls use the old key.

### 12.4. Quick Diagnosis Without Viewing Secret Values

In a Kubernetes environment with read access to deployment metadata, commands like the following only inspect rollout/pod status **without reading Secret contents**:

```bash
kubectl -n prod rollout status deployment/orders-api
kubectl -n prod get pods -l app=orders-api
kubectl -n prod describe deployment orders-api
```

Do not run commands on real environments without proper authorization and operational procedures. `describe` may show **key/reference names or non-sensitive environment variables**, so still inspect logs/output before sharing; some environments contain annotations/args that hold sensitive data. Never use `kubectl exec ... printenv`, `cat /run/secrets/...`, or Actuator `env` dumps as standard runbook outputs.

## 13. Hands-On Exercises

### Exercise 1 — Classify Values and Design Four-Environment Config

A team has these values:

```text
DATABASE_URL
DATABASE_PASSWORD
PAYMENT_BASE_URL
PAYMENT_API_KEY
JWT_ISSUER_URI
JWT_SIGNING_PRIVATE_KEY
CORS_ALLOWED_ORIGINS
ORDER_LIST_PAGE_SIZE
CHECKOUT_V2_ENABLED
AUTHENTICATION_DISABLED
```

Task: classify into config, secret, public key/trust config, feature flag, and **anti-pattern**; build a dev/test/staging/prod matrix. Explain which values belong in `application.yaml`, which are injected at runtime, which require IAM/RBAC, and the fail-fast validation steps.

*Check hints:* `DATABASE_PASSWORD`, `PAYMENT_API_KEY`, and `JWT_SIGNING_PRIVATE_KEY` are secrets; issuer/CORS/base URL are trusted security configs, never taken from users; `AUTHENTICATION_DISABLED` should never be an allowed production toggle. Single image; never use production credentials in tests.

### Exercise 2 — Catch Spring Relaxed Binding Errors and Startup Validation

An application reads `app.payment.base-url`, `app.payment.request-timeout`, and `app.cors.allowed-origins`. The manifest declares:

```yaml
env:
  - name: APP_PAYMENT_BASE_URL
    value: https://payments.prod.example
  - name: APP_PAYMENT_REQUEST_TIMEOUT
    value: 1500ms
  - name: APP_CORS_ALLOWED_ORIGINS_0
    value: https://app.example.com
```

Task: fix the environment variable names per Spring Boot canonical-to-env rules, write an `ApplicationContextRunner` test verifying binding succeeds, and write tests where `ftp://...` URLs or `-1s` timeouts fail startup. Explain why seeing a variable in `printenv` does not prove it bound properly.

*Check hints:* the matching env var forms are `APP_PAYMENT_BASEURL`, `APP_PAYMENT_REQUESTTIMEOUT`, and `APP_CORS_ALLOWEDORIGINS_0`. Verify actual property sources, profiles, binder, and validation; never dump full env or print secrets in test logs.

### Exercise 3 — Secret Mount and Spring configtree

Design a Kubernetes deployment for `orders-api` requiring DB username/password and a payment API key. Values are generated in a secret manager and synced into a Kubernetes Secret with three keys; Spring Boot uses `configtree:/run/secrets/`.

Task: specify the mount path and filenames so they map to `spring.datasource.username`, `spring.datasource.password`, and `app.payment.api-key`; ensure pods stay not ready when secrets are missing. Provide a CI test with mock files and explain why `base64` is not encryption at rest.

*Check hints:* use Secret volume `items[].path` matching Spring property names; non-optional `spring.config.import` or fail-fast validator; namespace/RBAC, service account, encryption at rest, and secret read auditing. Never embed literal secrets in ConfigMaps or images.

### Exercise 4 — Zero-Downtime API Key Rotation

The payment provider allows keys A and B to be valid simultaneously. The system has three web replicas, two queue workers, and one scheduled job; consumers hold credentials in beans/connection pools from startup.

Task: sequence issuing B, updating secret references, rolling-restarting consumers, verifying the version switch, and revoking A. Identify stop/rollback points if one worker fails to pick up B or the provider rejects B.

*Check hints:* A+B overlap, canary, version metadata instead of logging secrets, and do not forget workers/cronjobs. Only revoke A after all consumers switch and evidence confirms it. If A was leaked or emergency-revoked, never use A as a rollback target.

### Exercise 5 — Distinguish Client 401 from Upstream 401

A client sends `POST /v1/orders` with a valid JWT and proper `orders:write` scope. `orders-api` calls the payment provider using a recently revoked API key; the provider returns `401 Unauthorized`.

Task: choose the HTTP status `orders-api` should return given its gateway role and error contract, design the `application/problem+json` body, and specify logs/metrics/alerts. Explain why a provider's `401` must not automatically become a client `401` and why continuously retrying with the same broken API key risks overload.

*Check hints:* map to a dependency error like `502`/`503` per policy; response must not leak provider hostname or key; internal logs record a controlled error code and secret version reference; stop futile retries and trigger proper rotation/rollback. Never alter the JWT validator to "fix" a provider error.

### Exercise 6 — Credential Leak Audit

A developer put `PAYMENT_API_KEY` in a Docker `ARG` at build time; CI printed the variable under `set -x`; Logback logged `record PaymentProperties(apiKey=...)` into error logs. Someone spotted the secret in the log collector.

Task: identify all leak paths, emergency actions, code/pipeline fixes, recurrence detection mechanisms, and verification checks before closing the incident.

*Check hints:* revoke/rotate immediately, assess image layers, CI logs, log retention, and anomalous access; replace with runtime secret manager, redaction and safe `toString`, secret scanning, and least privilege. Deleting lines from source does not make an exposed credential safe.

### Exercise 7 — End-to-End Test from Startup to HTTP

Build a test suite for `orders-api` with Spring Boot and a mock payment server:

1. Missing `app.payment.api-key` → application context fails.
2. Invalid base URL/negative timeout → context fails.
3. Valid config, wrong JWT issuer → HTTP 401 + Bearer challenge.
4. Valid JWT missing scope → HTTP 403.
5. Mock payment returns 401 for fake backend key → API returns dependency error per contract without leaking key.
6. Mock provider times out → HTTP 504 when API acts as gateway, preserving idempotency.
7. Staging CORS origin is rejected in production.

*Passing criteria:* clear separation across unit/context tests, HTTP integration tests, and gateway smoke tests; all credentials are test fixtures; accurate headers/Problem Details; never test by disabling Security filters or calling production services.

### Exercise 8 — Design Release and Rollback When Changing DB Credentials

Staging passes all tests, yet production has one replica running an old config revision while the DB password was rotated. Design canary, readiness, metric signals, and a rollback plan. Explain when to roll back code, roll back config references, or **never** reuse a revoked secret.

*Check hints:* compare revisions across replicas, confirm the DB accepts the new password and pools refreshed; canary and SLO gates; if the old secret was compromised, roll forward with a new credential rather than rolling back to the old secret. All changes must be audited and re-tested.

## 14. Production Readiness Checklist for REST APIs

| Area | Check question |
|---|---|
| Build | Is the exact same immutable image digest promoted across environments? Are provenance/SBOM/scanning in place? |
| Config contract | Do critical properties have names, types, descriptions, safe defaults, validation, and owners? |
| Precedence | Have effective values been checked after binding, profiles, and overrides? No accidental CLI/host env overrides? |
| Environment | Do dev/test/staging/prod isolate DBs, identities, networks, secrets, audits, and data? |
| Secrets | Are plaintext secrets absent from Git/history, images/build args, pipeline logs, tickets, and static web bundles? |
| Identity | Does the secret manager use least-privilege workload identity/RBAC, auditing, and read/write separation? |
| Runtime | Do file mounts/configtree/SDK work; are required secrets non-optional; does startup fail when missing? |
| Security | Is HTTPS/TLS verification enabled, credentials restricted to allowlisted hosts; no SSRF or redirect leaks? |
| JWT/CORS | Are issuer/audience/JWKS and allowed origins accurate per environment; auth/CSRF not disabled? |
| HTTP contract | Are 401/403/502/503/504 distinguished; Problem Details and logs leak no secrets? |
| Rotation | Are owner, versioning, overlap/revocation, and restart/reload plans in place for web + queues + scheduled jobs? |
| Health | Is liveness independent of fragile upstreams; does readiness reflect ability to serve traffic? Is Actuator protected? |
| Deploy | Are canary rollouts, SLO gates, migration compatibility, stop/rollback, and revision audits established? |
| Tests | Do tests cover config binding, fail-fast, missing/expired secrets, JWT/CORS, provider failures, HTTP integration, rotation, and redaction? |
| Monitoring | Are config drift, secret fetch errors, auth failures, SLOs, readiness flaps, and deployment/secret version metadata tracked? |
| Incident | Are runbooks ready for credential leaks, secret manager outages, wrong issuers/DB passwords, and recovery without reusing leaked keys? |

## 15. Further Reading

- **The Twelve-Factor App — Config:** separating configuration that varies across deployments from code and artifacts.
- **Spring Boot Reference — Externalized Configuration, Profiles, Config Data, and Type-safe Configuration Properties:** property sources/precedence, relaxed binding, `configtree:`, `@ConfigurationProperties`, and validation.
- **Spring Security Reference — OAuth 2.0 Resource Server / CORS:** configuring issuer/JWKS, JWT verification, browser CORS, and keeping authentication/authorization independent.
- **Kubernetes Documentation — Secrets, ConfigMaps, RBAC, Service Accounts, and Configure Liveness/Readiness/Startup Probes:** runtime mounts, secret handling, access control, and health checks. Base64 in Secret manifests is not encryption.
- **OWASP Secrets Management Cheat Sheet:** secret lifecycle, least privilege, rotation, auditing, and minimizing credential exposure.
- **OWASP API Security Top 10:** authentication/authorization risks, SSRF, and security misconfigurations in APIs.
- **RFC 9110 — HTTP Semantics:** meanings of `401`, `403`, `429`, `502`, `503`, `504`, `Retry-After`.
- **RFC 9457 — Problem Details for HTTP APIs:** error response structure without leaking infrastructure details.
- **OpenAPI Specification 3.1:** defining `servers`, security schemes, request/response headers, statuses, and media types.

**Key takeaway:** a REST application can share the exact same image across every environment safely when configuration is managed as a validated, audited contract and secrets are issued, scoped, loaded, and rotated via dedicated runtime mechanisms. No single tool replaces trust boundaries: `application.yaml`, Kubernetes Secrets, secret managers, Spring Security, gateways, and CI/CD must work together to protect both the HTTP API and underlying resources. A rollout is complete only when **configurations are right, secrets are valid, replicas run the expected versions, HTTP tests pass, and the system can observe and recover from failures**.
