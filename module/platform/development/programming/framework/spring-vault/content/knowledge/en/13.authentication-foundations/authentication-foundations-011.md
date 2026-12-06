# Distinguishing Application Authentication from End-User Authentication

## 1. Lesson Objectives

In Java systems using **Spring Vault** and **HashiCorp Vault**, two questions often arise at the same time:

- **Who is calling the application's API?** For example, user Alice sends a JWT to access a payments API.
- **Which application is calling Vault?** For example, the `payments-api` service running in Kubernetes needs to read a payment-gateway connection key.

These are **two separate authentication flows**, with different principals, credentials, verification points, and authorization policies. A user's valid login does not automatically grant permission to read secrets in Vault; conversely, an application holding permission to read secrets in Vault does not mean every user of that application is allowed to execute every feature.

After this lesson, you will be able to:

1. Distinguish *authentication* from *authorization* at both the API layer and Vault.
2. Identify **workload/service** identity and **end-user** identity in a request diagram.
3. Explain the roles of JWT/OIDC, Kubernetes ServiceAccounts, AppRole, and Vault tokens.
4. Integrate `VaultTemplate` into server-side flows without ever passing Vault tokens to browsers.
5. Design tests proving that both authentication and authorization layers operate independently.

**SPRING_VAULT module context:** Java applications access secrets via `VaultTemplate`, authenticating by workload and Vault policies; this lesson sets the foundation for subsequent topics on KV secrets, token/lease lifecycles, Transit encryption, PKI, error handling, and integration testing.

## 2. Four Concepts to Keep Separate

| Concept | Question | Example |
| --- | --- | --- |
| End-user authentication | Who is using this feature? | OIDC provider issues a JWT to Alice |
| End-user authorization | Which features may Alice call, and whose resources may she touch? | Alice has scope `payments:read` and belongs to the right tenant |
| Application/workload authentication | Which service process is requesting the secret? | Pod uses Kubernetes ServiceAccount `payments-api` to log in to Vault |
| Application authorization in Vault | Which Vault APIs/paths may that workload call? | Vault ACL permits only `read` on `secret/data/apps/payments` |

**Authentication** verifies the caller's identity. **Authorization** decides which actions are allowed based on identity and policy. In Vault, successful authentication typically yields a **Vault token** with attached policies; every subsequent call sends that token so Vault can evaluate capabilities on the specific API path.

Do not confuse:

- **User JWT:** issued by an identity provider for calling the application's API; the API verifies signature, issuer, expiry, and applicable claims.
- **Workload credential:** such as a Kubernetes ServiceAccount JWT or AppRole credentials; proves process identity when logging in to Vault.
- **Vault token:** credential issued by Vault (or pre-issued), used by Spring Vault for Vault requests; it carries policies, a lifetime, and can be revoked.
- **Vault lease:** lifecycle mechanism for many dynamic secrets, separate from token lifetime; renewing or revoking dynamic secrets must follow the corresponding lease mechanism.

Both a user JWT and a Kubernetes JWT may be strings in JWT format, yet their **purpose, issuer, audience, verification point, and derived permissions are completely different**. Never treat the two tokens as interchangeable merely because they share a format.

## 3. Architecture: Two Trust Layers, Two Independent Decisions

Suppose `payments-api` serves an endpoint to check payment configuration status. The application needs to read a secret from Vault KV v2 to verify payment-gateway connectivity. The end user neither needs nor must ever see this secret.

~~~mermaid
sequenceDiagram
    actor U as End User
    participant IdP as OIDC Identity Provider
    participant API as Spring Boot payments-api
    participant Auth as Spring Security
    participant V as Vault
    U->>IdP: Log in
    IdP-->>U: Access token JWT for API
    U->>API: GET /api/payments/status + Bearer JWT
    API->>Auth: Authenticate JWT and check scope/permissions
    alt Missing, invalid, or under-privileged JWT
        Auth-->>U: HTTP 401 or 403 from API
    else Valid JWT and application permissions
        Auth-->>API: Allow controller execution
        Note over API,V: VaultTemplate uses the workload's identity
        API->>V: Log in to Vault (if Vault token needs issuance/replacement)
        V-->>API: Vault token with ACL policies
        API->>V: GET KV v2 with service's Vault token
        alt Vault ACL permits
            V-->>API: Secret for server process
            API-->>U: HTTP 200, exposing only API-permitted data
        else Vault ACL denies
            V-->>API: HTTP 403 from Vault
            API-->>U: Service dependency error per API contract
        end
    end
~~~

The diagram highlights two checkpoints:

1. **Client -> application boundary:** Spring Security (or equivalent security layer) validates the user's token and business permissions. Rejected requests never reach the Vault-reading code.
2. **Application -> Vault boundary:** Spring Vault sends a Vault token representing the **workload**, and Vault checks that token against its policies and the target API path. Vault does not automatically know who Alice is just because Alice triggered the HTTP request.

Passing the first boundary **does not guarantee** passing the second. Conversely, Vault allowing `payments-api` to read a secret **never justifies** skipping authorization checks in Spring Security.

## 4. Direct Comparison of the Two Authentication Flows

| Criterion | Application-to-Vault authentication | End-user-to-API authentication |
| --- | --- | --- |
| Principal | Service, Pod, job, host, CI workload | Person using web/mobile/CLI |
| Entry point | Vault auth method | API gateway, backend, Spring Security |
| Initial credential | Kubernetes ServiceAccount JWT, AppRole, cloud IAM, or other method | OIDC/OAuth 2.0 access token, session, or user-facing auth mechanism |
| Verifier | Vault and the trusted system configured for the auth method | API or IdP/authorization server per application model |
| Operational credential | Vault-managed Vault token | API Bearer access token, session cookie, etc. |
| Checked permissions | Vault ACL policies on `secret/data/...`, `transit/...`, `pki/...` | Scopes, roles, data ownership, tenant, business rules |
| Lifecycle | Vault token TTL, renewal/revocation, and secret leases where present | Expiry, refresh, logout/revocation per identity provider |
| Goal | Enable the workload to use granted Vault resources | Enable the user to perform authorized application actions |

A system may also use OIDC/JWT **for Vault to authenticate human users directly**, such as staff accessing the Vault UI or CLI. That is a human-oriented Vault auth flow, distinct from the JWT an application receives to protect its own API. Configure roles, audiences, issuers, claim mappings, and policies explicitly on each side; never treat them as the same login session.

## 5. How Does a Workload Log In to Vault?

To avoid storing an overly long-lived Vault token in source code, an application typically acquires a Vault token through an auth method suited to its runtime environment.

### 5.1. Kubernetes Authentication

A common pattern:

1. The `payments-api` Pod runs under a dedicated ServiceAccount, such as `payments-api` in namespace `production`.
2. The workload presents its ServiceAccount JWT to Vault's Kubernetes auth method.
3. Vault verifies the JWT per configuration and checks the Vault role's bindings: ServiceAccount name, namespace, and any configured constraints.
4. Vault returns a Vault token carrying policy `payments-secret-read`.
5. Spring Vault uses that token when reading KV v2; token lifecycle must be managed appropriately.

Example command configuring a **Vault role** (assuming an administrator has already enabled and properly configured the Kubernetes auth method, including cluster/reviewer settings):

~~~bash
vault write auth/kubernetes/role/payments-api \
  bound_service_account_names="payments-api" \
  bound_service_account_namespaces="production" \
  policies="payments-secret-read" \
  ttl="1h"
~~~

This command creates an **authentication role**: it binds Kubernetes identity to a Vault policy; by itself it does not create the ServiceAccount or configure Vault-to-Kubernetes connectivity. In real deployments, prefer a dedicated workload identity per service, verify audience, and apply bindings matching your Vault/Kubernetes versions.

### 5.2. AppRole Authentication

In suitable host or automation environments, a workload can use **AppRole** with `role_id` and `secret_id` to log in at `auth/approle/login`. Distribute these values over a secure channel, limit use counts/TTL where appropriate, and never commit `secret_id` to Git.

### 5.3. Static Tokens in a Lab Setting

In a simple practice exercise, you can mint a short-lived Vault token and pass it via an environment variable to the Java process to clearly demonstrate both authentication layers. This is a **simulation technique**, not a production workload-token design. In production, select the appropriate auth method, session/renewal handling, and rotation; integrate via Spring Vault or corresponding Spring Cloud Vault support.

## 6. Authorizing the Workload Itself in Vault

The lab assumes a KV v2 mount named `secret/`, with a secret at key `apps/payments`. When the Vault API reads KV v2 **contents**, the actual path is:

~~~text
/v1/secret/data/apps/payments
~~~

An ACL policy allowing the workload to read only that path:

~~~hcl
path "secret/data/apps/payments" {
  capabilities = ["read"]
}
~~~

This rule has three implications:

- The service can only read the secret contents at `apps/payments`; this policy grants neither `create` nor `update`.
- The ACL path includes KV v2's **`data/`** segment. Writing only `secret/apps/payments` is wrong for the KV v2 data API.
- `read` on `secret/data/apps/payments` does not grant `list` on `secret/metadata/...`, nor permission to call Transit encryption or PKI.

An application token bound to this policy is permitted to read secrets for **the service process**. Never return the application token or raw secret values in responses, browser JavaScript, mobile apps, or URLs.

## 7. Integrating Spring Security and `VaultTemplate`

The following example uses Spring Boot with Spring Security OAuth2 Resource Server to authenticate the user's JWT, and Spring Vault to read secrets using **the application's** Vault token. Each configuration block has a distinct job.

### 7.1. Spring Security Authenticates the User

Suppose the trusted IdP issues a JWT containing `payments:read` in the `scope` claim. Spring Security maps that scope to authority `SCOPE_payments:read` under default configuration.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/payments/status")
                .hasAuthority("SCOPE_payments:read")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

This example requires the OAuth2 Resource Server dependency and JWT decoder configuration. When using issuer discovery, configure a genuinely trusted issuer; the address below is illustrative only and must be replaced with your active IdP:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://idp.example.test/realms/demo
~~~

In production, also verify the API's expected audience and claim/tenant policies per system requirements. Scope checking is only **one layer**; for personal or multi-tenant resources, the backend must also enforce data ownership rather than inferring access solely from a broad scope.

### 7.2. `VaultTemplate` Uses the Application's Identity

In the lab, configure `VaultTemplate` with the **service's Vault token**, supplied via `VAULT_APP_TOKEN`. This token never comes from the `Authorization` header sent by the user.

~~~java
import java.net.URI;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

@Configuration
public class VaultClientConfig {

    @Bean
    VaultTemplate vaultTemplate() {
        String url = System.getenv().getOrDefault(
                "VAULT_ADDR", "http://127.0.0.1:8200");
        String serviceToken = System.getenv("VAULT_APP_TOKEN");

        if (serviceToken == null || serviceToken.isBlank()) {
            throw new IllegalStateException("VAULT_APP_TOKEN is required");
        }

        VaultEndpoint endpoint = VaultEndpoint.from(URI.create(url));
        return new VaultTemplate(
                endpoint,
                new TokenAuthentication(serviceToken)
        );
    }
}
~~~

`TokenAuthentication` illustrates passing a token for learning purposes. In real deployments, pick the proper workload `ClientAuthentication` and session/token manager to avoid depending on static tokens; keep `VaultTemplate` scoped strictly within the service layer.

### 7.3. Reading the Secret Server-Side and Returning Controlled Data

Suppose KV v2 holds the `gateway_key` field. The service below confirms only whether that field is present, without returning the secret key value:

~~~java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperationsSupport;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class PaymentConfigService {

    private final VaultTemplate vault;

    public PaymentConfigService(VaultTemplate vault) {
        this.vault = vault;
    }

    public boolean isGatewayConfigured() {
        VaultResponse response = vault.opsForKeyValue(
                "secret",
                VaultKeyValueOperationsSupport.KeyValueBackend.KV_2
        ).get("apps/payments");

        if (response == null || response.getData() == null) {
            return false;
        }

        Map<String, Object> data = response.getData();
        Object gatewayKey = data.get("gateway_key");
        return gatewayKey instanceof String
                && !((String) gatewayKey).isBlank();
    }
}
~~~

Controller returning a minimal business response:

~~~java
import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/payments")
public class PaymentStatusController {

    private final PaymentConfigService config;

    public PaymentStatusController(PaymentConfigService config) {
        this.config = config;
    }

    @GetMapping("/status")
    public Map<String, Boolean> status() {
        return Map.of("configured", config.isGatewayConfigured());
    }
}
~~~

Flow on a valid request:

1. `GET /api/payments/status` passes through Spring Security: verifies the **user JWT** and `SCOPE_payments:read` authority.
2. The controller calls `PaymentConfigService`.
3. The service calls `VaultTemplate` with **VAULT_APP_TOKEN** (or an automatically managed workload token in real setups).
4. Vault enforces policy on `secret/data/apps/payments`.
5. The application returns only the `configured` flag; neither the secret nor the Vault token is sent to the user.

These Java snippets illustrate the architecture. Running them for real requires Spring Web, Spring Security, OAuth2 Resource Server, Spring Vault, a valid issuer/JWT, and a Vault server; if the workload lacks permission, Vault will reject the call even though the user logged in cleanly.

## 8. Hands-On Lab with a Vault Dev Server

The commands below target **a dedicated lab Vault dev server**, using Bash and an installed Vault CLI. Never run against production Vault and never use real data.

### 8.1. Initialize Secret and Policy

Run Vault in the first terminal:

~~~bash
vault server -dev -dev-root-token-id=root
~~~

In a second terminal, use the root token **solely to prepare** lab resources:

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"
export VAULT_TOKEN="root"

# Dev mode normally already mounts KV v2 at secret/.
vault secrets list -detailed

vault kv put -mount=secret apps/payments \
  gateway_key="DUMMY_FOR_LOCAL_LAB"

vault policy write payments-secret-read - <<'HCL'
path "secret/data/apps/payments" {
  capabilities = ["read"]
}
HCL
~~~

If the `secret/` mount does not exist, an admin must enable KV v2 there before running `vault kv put`. If it already exists, confirm it is version 2; do not mount twice at the same path.

### 8.2. Create a Workload Token and an Unprivileged Token

~~~bash
APP_VAULT_TOKEN="$(vault token create \
  -policy=payments-secret-read \
  -ttl=15m \
  -field=token)"

UNPRIVILEGED_TOKEN="$(vault token create \
  -policy=default \
  -ttl=15m \
  -field=token)"
~~~

In this example, `APP_VAULT_TOKEN` simulates the application's Vault-authenticated identity. It is **different** from the user JWT sent to the Spring Boot API. `UNPRIVILEGED_TOKEN` proves that Vault genuinely enforces ACLs.

### 8.3. Verify at the Vault Boundary

~~~bash
# Workload permitted to read: HTTP 200.
curl -sS -o /dev/null -w "app read: %{http_code}\n" \
  -H "X-Vault-Token: $APP_VAULT_TOKEN" \
  "$VAULT_ADDR/v1/secret/data/apps/payments"

# Token without read permission: HTTP 403.
curl -sS -o /dev/null -w "unprivileged read: %{http_code}\n" \
  -H "X-Vault-Token: $UNPRIVILEGED_TOKEN" \
  "$VAULT_ADDR/v1/secret/data/apps/payments"

# App token without write permission: HTTP 403.
curl -sS -o /dev/null -w "app write: %{http_code}\n" \
  -X POST \
  -H "X-Vault-Token: $APP_VAULT_TOKEN" \
  -H "Content-Type: application/json" \
  --data '{"data":{"gateway_key":"SHOULD_NOT_CHANGE"}}' \
  "$VAULT_ADDR/v1/secret/data/apps/payments"
~~~

Expected HTTP codes are **200, 403, 403** in order. Since the last write fails, the secret data and version number remain unchanged. When running the Java application in another terminal, pass the simulated token via environment variables:

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"
export VAULT_APP_TOKEN="$APP_VAULT_TOKEN"
~~~

You need an **independent** test IdP/JWT to test the API side. Never use `APP_VAULT_TOKEN` as a user Bearer JWT.

### 8.4. Verify at the API Boundary

After starting the application with valid JWT configuration, test three scenarios:

~~~bash
# No user JWT: expect 401 from Spring Security.
curl -i http://localhost:8080/api/payments/status

# Valid user JWT without payments:read:
# expect 403 from Spring Security.
curl -i \
  -H "Authorization: Bearer <VALID_JWT_WITHOUT_REQUIRED_SCOPE>" \
  http://localhost:8080/api/payments/status

# Valid user JWT with required scope and other conditions:
# expect 200 when the service's Vault token is also valid.
curl -i \
  -H "Authorization: Bearer <VALID_JWT_WITH_PAYMENTS_READ_SCOPE>" \
  http://localhost:8080/api/payments/status
~~~

The `<...>` strings are placeholders that must be replaced with real test tokens issued by your test environment's **IdP**. This example does not provide fake JWT issuance or disable signature verification; integration tests can use a dedicated test IdP or a controlled test JWT mechanism.

For the endpoint above, requests rejected by Spring Security never enter the controller, so Vault is never read. When a request passes user checks yet the Vault token is revoked, expired, or missing policy, Vault returns an error at the backend layer; the application must handle it as an appropriate service-dependency failure and record it for operations.

## 9. Two-Layer Test Matrix

| Case | User JWT | Service Vault permissions | Expected observable outcome |
| --- | --- | --- | --- |
| A | Missing | Valid service token | API returns **401**; Vault is not called |
| B | Valid, missing `payments:read` | Valid service token | API returns **403**; Vault is not called |
| C | Valid, has `payments:read` | `read` on exact KV path | API returns **200** with safe data |
| D | Valid, has `payments:read` | Service token lacks `read` | Vault denies with **403**; API reports backend error per design |
| E | Valid, has `payments:read` | Service token revoked/expired | Vault denies due to invalid token; API reports backend error per design |
| F | Valid, right scope, wrong tenant/resource | Valid service token | API must deny per business authorization before reading sensitive data |
| G | Valid, sufficient permissions | Vault readable, yet secret/key missing | Handle missing-data state cleanly; do not treat as missing user permissions |

**Note on HTTP codes:** `401`/`403` at the API reflects **API** policy; `403` from Vault reflects **Vault token/policy** evaluation. The backend should not automatically return `403` to the end user simply because the workload account lacked Vault permissions. That is typically a backend config or operational issue requiring separate classification and alerting.

To automate this, write integration tests using valid JWTs from a test IdP, varying scopes, and minting Vault tokens with different policies on dev Vault/Testcontainers; assert how many times `VaultTemplate` is called in cases A/B, and verify status and response bodies for C/D/E. Ensure tests never log `gateway_key`.

## 10. Common Misconceptions

### "The user has a valid JWT, so do they have permission to read Vault?"

**No.** The user's JWT supplies identity proof and claims for the API to evaluate. Vault does not accept that JWT by default. If Vault genuinely needs to authenticate users directly via JWT/OIDC, configure a dedicated Vault auth method, role mapping, and matching policies.

### "The service has a Vault token that can read all secrets—do we still need API authorization?"

**Yes.** Vault ACLs have no idea whether a request inside `payments-api` belongs to Alice, Bob, or which tenant if all requests share one service token. The application must still restrict features and data per user permissions. Narrow the service's Vault policy strictly to needed secrets and avoid broad wildcards.

### "Can we just forward the user's Bearer JWT straight to Vault to skip workload auth?"

**Do not forward blindly.** An API Bearer JWT has an audience and purpose meant for the API; Vault can only verify it if configured with a matching auth method. If per-user auditing and authorization directly inside Vault is required, explicitly design delegated identity/token exchange, claim mapping, Vault policies, lifetimes, and per-request isolation. That is a different architecture, not default `VaultTemplate` behavior.

### "Once Vault login succeeds, does the token never expire?"

**No.** Vault tokens have TTLs, may be renewable depending on type and config, and can be revoked. A `VaultTemplate` using a static token does not automatically ensure replacement. When using dynamic database credentials, PKI certificates, or leased secrets, secret lease lifecycles must also be managed separately.

### "Are a Vault 403 and an API 403 the same?"

Both carry status code **403**, yet they occur at different layers for different reasons. In logs and metrics, record the error source, normalized Vault path, relevant workload/role, and request correlation ID; **never** log tokens, credentials, secret values, or sensitive claims.

## 11. Self-Check Questions and Exercises

1. If Alice lacks `payments:read`, yet `payments-api` holds a Vault token with `read`, at which layer must the system stop the request?
2. If Alice's JWT is valid with the required scope, yet the service's Vault token was revoked, is this Alice's authorization error or an error at the service-Vault boundary?
3. Why does Vault policy `secret/data/apps/payments` not automatically separate permissions between Alice and Bob?
4. When moving runtime from Kubernetes to a CI agent, what needs to change: the user JWT, the workload auth method, or both?
5. When a service expands from KV v2 to Transit/PKI, can it reuse the old KV policy? Why or why not?

**Self-check hints:** (1) Spring Security / business authorization, (2) workload-Vault boundary, (3) the service uses one shared identity unless a dedicated delegation mechanism is built, (4) primarily how the workload authenticates to Vault for the new environment, (5) no, because each engine has its own API paths and capabilities.

## 12. Conclusion and Lab Cleanup

In a Spring Vault architecture, **the user JWT protects API capabilities**, while **the workload's Vault token protects secret operations**. Each boundary has its own authentication point, policies, and credential lifecycle. The Java application uses `VaultTemplate` to read secrets on behalf of users; it remains responsible for deciding what data is safe to expose in API responses.

After testing in your dedicated dev environment, revoke both tokens and clean up the sample policy/secret using the root token:

~~~bash
vault token revoke "$APP_VAULT_TOKEN"
vault token revoke "$UNPRIVILEGED_TOKEN"

vault kv metadata delete -mount=secret apps/payments
vault policy delete payments-secret-read
~~~

The KV v2 metadata delete command permanently removes versioned data for that secret; run it only in a **verified lab environment with the exact path**. You have met the lesson goals when you can pinpoint the source of `401/403` errors, prove the service accesses Vault under its own policy, and confirm tokens/secrets never leak to end users.
