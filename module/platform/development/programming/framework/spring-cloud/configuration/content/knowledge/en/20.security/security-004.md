# Do Not Use Application, Profile, or Label as Access Control

Spring Cloud Config Server takes `application`, `profile`, and `label` in the URL to look up the right configuration set. These three values are resource selectors—not proof of client identity and not an authorization rule. An authenticated application can still attempt to change the application name in its request to read another service's configuration if Config Server only checks login without checking permissions per resource.

For example, `order-service` is issued credentials to fetch its own configuration. If Config Server only requires HTTP Basic or a valid JWT, that client can try calling `/payroll-service/prod/main`. Without a per-application authorization policy on the server, the request may still be accepted. If the response contains payroll's database passwords, tokens, or internal endpoints, that causes secret leakage across services.

A secure design must separate three steps: authenticating who is calling, identifying which application/profile/label the request wants to read, and checking whether that identity is allowed to read that exact resource combination.

## 1. Application, Profile, and Label Are Only Selectors

Config Client requests configuration through URL segments:

```text
GET /{application}/{profile}/{label}
```

Example:

```text
GET /order-service/prod/release-2026.11
```

Meaning of the three parts:

| Segment | Purpose | Why It Is Not Access Control |
|---|---|---|
| `application` | Selects the application name or configuration group to read | The client can change the name in the URL; the name does not prove the client is that application |
| `profile` | Selects a configuration variant such as `dev`, `test`, `prod` | The client can send any profile without actually running in that environment |
| `label` | Selects a configuration source version, typically a Git branch, tag, or commit | Branch/tag names do not prove the caller is allowed to read that version |

By default, Config Client takes the application from `spring.application.name`, profiles from active profiles, and the label from client configuration. These values can be overridden with `spring.cloud.config.name`, `spring.cloud.config.profile`, and `spring.cloud.config.label`. `spring.cloud.config.name` can also contain a comma-separated list of names to merge multiple property source groups. Operators can also call the HTTP API directly with a different set of values.

Therefore:

- Setting `spring.application.name=order-service` does not prove the request comes from the `order-service` process.
- Sending the `prod` profile does not prove the request comes from a production workload.
- Selecting the `release` label or a commit SHA does not grant permission to read that configuration history.
- Choosing a hard-to-guess application name or placing secrets under a custom label is not a security measure.

Identity must come from an independent authentication mechanism such as per-service credentials, an OAuth2 client identity, mTLS, or platform workload identity. Config Server uses the authenticated identity to validate the selectors in the request.

## 2. A Client Can Call Multiple Endpoint Formats

Config Server does not expose only the JSON Environment endpoint. Common HTTP resource forms include:

```text
/{application}/{profile}[/{label}]
/{application}-{profile}.yml
/{label}/{application}-{profile}.yml
/{application}-{profile}.properties
/{label}/{application}-{profile}.properties
```

For example, all of the following requests can return `order-service` configuration:

```bash
curl -i https://config.example.com/order-service/prod/main
curl -i https://config.example.com/order-service-prod.yml
curl -i https://config.example.com/main/order-service-prod.yml
curl -i https://config.example.com/order-service-prod.properties
```

If a policy only protects `/order-service/**` while leaving file-formatted endpoints open, a client can switch to a `.yml` or `.properties` URL to bypass the rule. Every enabled endpoint format must pass through the same authorization policy. If applications only need the JSON Environment endpoint, deny other formats using a default `denyAll` rule.

## 3. Distinguishing Authentication and Authorization

**Authentication** answers the question: "Who is calling?" Examples:

- Per-service username/password.
- OAuth2 access token with a valid signature and client-identifying claims.
- TLS client certificate verified by Config Server or a gateway.
- Platform-issued workload identity.

**Authorization** answers the question: "What is this identity allowed to read?" Examples:

- `order-service` only reads application `order-service`.
- The payment service can read the `prod` profile, but cannot read `finance-admin` configuration.
- Only the operations team can access release labels or the `/encrypt` and `/decrypt` endpoints.
- The health endpoint only permits load balancer access, which does not imply configuration read permission.

Spring Cloud Config 5.1.0 explicitly states that by default any authenticated user can request configuration for any `{application}`. To isolate secrets between services, you must add a custom policy in `SecurityFilterChain` or `RequestMatcher`.

A single HTTP Basic account shared across all Config Clients only confirms that the caller knows the same password. It does not tell Config Server which client is calling. When per-service authorization is needed, issue separate identities and map each identity to its allowed application scope.

## 4. Enabling Authentication on Config Server

### HTTP Basic Authentication

Add Spring Security, for example via `spring-boot-starter-security`. Spring Boot's default configuration creates a user named `user` with a random password at startup. Never rely on this random password for production operations; use explicitly managed credentials rotated per policy.

Simple configuration example:

```yaml
spring:
  security:
    user:
      name: configserver
      password: ${CONFIG_SERVER_PASSWORD}
```

Config Client supplies credentials from the deployment environment's secure store:

```yaml
spring:
  cloud:
    config:
      uri: https://config.example.com
      username: ${CONFIG_SERVER_USER}
      password: ${CONFIG_SERVER_PASSWORD}
```

HTTP Basic is suitable for small environments or when each client has its own account. If all services share one account, Config Server cannot differentiate per-service permissions from that username alone.

### OAuth2 Resource Server and JWT

When many clients need independent identities, Config Server can be protected with OAuth2 Bearer Tokens. Add the dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

Configure the authorization server issuer:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://idp.example.com/issuer
```

Spring Security Resource Server checks the signature and token attributes against the issuer/JWK configuration. In production, also verify audience, scopes/roles, and client-identifying claims per your identity provider contract. A valid token issued for a different API should not automatically be accepted to read configuration.

Config Client can obtain tokens using an OAuth2 client registration with the `client_credentials` grant. In current Spring Cloud Config versions, enable OAuth2 on Config Client and provide the registration ID:

```yaml
spring:
  cloud:
    config:
      uri: https://config.example.com
      oauth2:
        enabled: true
        client-registration-id: config-client

  security:
    oauth2:
      client:
        registration:
          config-client:
            client-id: ${CONFIG_CLIENT_ID}
            client-secret: ${CONFIG_CLIENT_SECRET}
            authorization-grant-type: client_credentials
        provider:
          config-client:
            token-uri: https://idp.example.com/oauth/token
```

The client needs `spring-boot-starter-security-oauth2-client` on the classpath for Config Client to use the built-in OAuth2 bearer-token interceptor. With older versions or custom token mechanisms, a custom `RestTemplate`/HTTP interceptor may be needed. Never store the client secret in Git; supply it from a secret manager or workload identity.

## 5. Per-Application Authorization with Spring Security

A foundational policy compares the application in the URL against the authenticated identity. The following example illustrates the `/{application}/...` Environment endpoint with OAuth2 JWT:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authorization.AuthorizationDecision;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class ConfigServerSecurityConfig {

    @Bean
    SecurityFilterChain configServerSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers("/{application}/**").access((authentication, context) -> {
                    String requestedApplication =
                            context.getVariables().get("application");
                    String clientIdentity = authentication.get().getName();

                    return new AuthorizationDecision(
                            clientIdentity.equals(requestedApplication));
                })
                // Only allow explicitly declared routes.
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
```

This example follows the principle in the Spring Cloud Config documentation: the application path must match the authenticated identity. It only permits routes shaped like `/{application}/...`; file endpoints such as `/{application}-{profile}.yml` are denied by `denyAll`. If the system requires file endpoints, you must add matchers and check the corresponding application for each URL format.

In the JWT example, `Authentication.getName()` must return a stable client identifier, such as `order-service`. By default, a JWT principal name is taken from the `sub` claim; if the identity provider uses `client_id` or a custom claim, configure a `JwtAuthenticationConverter` to map that claim to the principal/authority before using it in the policy. Never take the client name from an arbitrary header or from `spring.application.name` in the request, as callers can alter it themselves.

### If YAML/Properties Endpoints Must Be Supported

For a small number of applications, you can use per-service authorities and declare the required routes:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/actuator/health").permitAll()
    .requestMatchers(
        "/orders/**",
        "/orders-*.yml",
        "/orders-*.properties",
        "/{label}/orders-*.yml",
        "/{label}/orders-*.properties"
    ).hasAuthority("SCOPE_config.orders.read")
    .requestMatchers(
        "/payments/**",
        "/payments-*.yml",
        "/payments-*.properties",
        "/{label}/payments-*.yml",
        "/{label}/payments-*.properties"
    ).hasAuthority("SCOPE_config.payments.read")
    .anyRequest().denyAll()
)
```

This snippet illustrates matchers by explicit application name. For large systems, write a centralized `RequestMatcher`/`AuthorizationManager` to parse all supported endpoint shapes, normalize application/profile/label, and look up permissions from an authorization table. Test standard URLs, labeled URLs, YAML URLs, properties URLs, encoded URLs, and invalid path cases.

Do not merely add matchers for common routes and leave `anyRequest().authenticated()`. That approach inadvertently lets every authenticated user access unexamined endpoints.

## 6. Authorizing Both Profile and Label

A service may be allowed to read `dev` configuration but not `prod`, or only allowed to read the currently deployed label. When security requirements demand such restrictions, the policy must check application, profile, and label together:

```text
authorization decision = policy(
    authenticated client identity,
    requested application,
    requested profile(s),
    requested label(s)
)
```

Example permission table:

| Client Identity | Application | Allowed Profiles | Allowed Labels |
|---|---|---|---|
| `order-service` | `order-service` | `dev`, `test`, `prod` | `main`, `release-*` |
| `order-test-runner` | `order-service` | `test` | `test-*` |
| `payment-service` | `payment-service` | `prod` | `release-*` |
| `ops-config-reader` | Managed application list | Per task | Per task |

This is an example policy; actual scopes should follow least privilege. If `spring.cloud.config.name` contains multiple applications, the policy must check every name and reject the entire request if any name falls out of scope. If the profile contains a comma-separated list or labels support multiple values, the policy must check every element and reject if any element is out of scope. If the label is omitted, apply the server's default label and verify that the default is allowed.

A request carrying the `prod` profile is still just a request to read production data. It does not prove the workload is running in production. Likewise, a client must not be able to escalate privileges by changing `spring.cloud.config.profile` or `spring.cloud.config.label`.

## 7. Shared Configuration and Composite Repositories Affect Security Boundaries

Spring Cloud Config always serves the `application` property source as base configuration inherited by every application. When the `order-service` client requests configuration, the response can include both `application.yml` and order-service-specific files.

Therefore:

- Only place truly shared and non-sensitive values in `application.yml`.
- Do not put passwords, tokens, private keys, or single-service data in the base configuration file.
- Do not assume application-level authorization hides a key placed in the shared file; the base file is returned alongside the application's `Environment`.

With a composite repository, Config Server aggregates property sources across backends. Permission to read an application generally lets the client receive the aggregated `Environment` for that application, including matching sources from the composite. Do not use repository ordering or labels as a security boundary between teams.

If two teams must not read each other's configuration at the repository or data level, consider separating Config Server instances by trust zone, with dedicated backends/credentials and network policies. A single shared endpoint can serve many applications; however, when backends hold data with different confidentiality levels, infrastructure-level isolation is usually easier to control and audit than a complex dynamic policy.

## 8. Protecting the Git Backend and Secrets

Config Server typically reads the Git repository using a server-side credential. That credential is not a Config Client credential. Clients should only receive the property sources authorized by the server and must never access Git directly using Config Server's privileges.

Principles:

- Grant Config Server's credential read-only access to only the required repositories.
- Use an SSH deploy key or `spring.cloud.config.server.git.username` and `spring.cloud.config.server.git.password` to supply credentials; avoid embedding username/password in the userinfo portion of the Git URI.
- If the Git URI uses `{application}`, `{profile}`, or `{label}` placeholders to select repositories, restrict request values via an allow-list and prevent arbitrary selectors from targeting other hosts or repositories.
- Store credentials in a secret manager or managed environment variables—never commit them to Git.
- Do not store plaintext secrets in a repository just because the repository is private.
- Use Vault, a cloud secret manager, or KMS for secrets with independent lifecycles; verify access controls at both the backend and Config Server.
- Rotate credentials when personnel, workloads, or access permissions change.

If using Spring Cloud Config's `{cipher}` encryption, protect `/encrypt` and `/decrypt`, the encryption keys, and response read access. Encrypting data in Git does not replace authorization: Config Server can decrypt values before returning configuration to clients. API callers must still be authorized to read the corresponding application.

## 9. Protecting Actuator and Administrative Endpoints

The Config Server API and Actuator can run on the same web server. Spring Cloud Config warns that if Actuator is not on the classpath, an `/actuator/...` request can be interpreted as a Config API `/{application}/{label}` request and accidentally return configuration data.

When health checks are needed:

1. Add `spring-boot-starter-actuator` to Config Server.
2. Expose only the needed endpoints, typically `health` and optionally `info`.
3. Configure a dedicated rule for `/actuator/health`.
4. Do not grant Config API read permissions to identities that only perform health checks.
5. Protect other administrative endpoints such as `env`, `configprops`, `refresh`, `encrypt`, and `decrypt` with separate permissions.

Rule example:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/actuator/health").hasAuthority("SCOPE_config.health")
    .requestMatchers("/encrypt", "/decrypt").hasAuthority("SCOPE_config.crypto.admin")
    .requestMatchers("/actuator/**").hasAuthority("SCOPE_config.ops")
    .requestMatchers("/{application}/**").access(applicationAuthorizationManager)
    .anyRequest().denyAll()
)
```

Only allow public health access if it is an intentional decision and the endpoint exposes no sensitive details. Specific rules must be ordered so administrative matchers are not matched first by broader matchers.

## 10. TLS, Gateways, and Internal Networks

Spring Cloud Config recommends using TLS for Config Server so credentials and configuration values are not transmitted in plaintext. TLS can be configured directly via `server.ssl.*` or terminated at a controlled reverse proxy/gateway.

A defense-in-depth stack can include:

- **Network:** Config Server accepts connections only from required subnets, workloads, or gateways.
- **Transport:** HTTPS/TLS; consider mTLS when workload authentication via client certificates is needed.
- **Identity:** Per-service HTTP Basic or OAuth2 JWT client credentials.
- **Authorization:** Validate application/profile/label against the authenticated identity.
- **Backend:** Git/secret manager with read-only credentials and least-privilege access scope.
- **Audit:** Log identity, application/profile/label, allow/deny decision, and request ID; never log secrets or `Authorization` headers.

An API Gateway can perform part of authentication and authorization, yet Config Server should still enforce its own protection policies. If the gateway forwards identity headers, trust only headers overwritten by the gateway after authentication; never trust values sent directly by the client.

## 11. Version Advisories Show Why Selectors Must Be Controlled

Spring's 2026 security advisories documented several vulnerabilities involving client-controlled selectors or exploiting Config Server responses. This underscores why you must upgrade along the appropriate branch and check both request authorization and library versions.

### CVE-2026-22739 — Profile Substitution, File Access, and SSRF

When Config Server uses the native filesystem backend, a request-substituted profile could allow access to files outside `search-locations`. With source control backends, a profile could be injected into the repository URL and lead to SSRF.

| Branch | Affected Versions | Fix Noted in Advisory |
|---|---|---|
| 5.0.x | 5.0.0–5.0.1 | 5.0.2 (OSS) |
| 4.3.x | 4.3.0–4.3.1 | 4.3.2 (OSS) |
| 4.2.x | 4.2.0–4.2.5 | 4.2.6 (Enterprise Support Only) |
| 4.1.x | Versions up to 4.1.8 | 4.1.9 (Enterprise Support Only) |
| 3.1.x | 3.1.12 and prior | 3.1.13 (Enterprise Support Only) |

### CVE-2026-40981 — Google Secret Manager Cross-Project Access

When using Google Secret Manager as a backend, a client could craft a request causing Config Server to access secrets from an unintended GCP project. Affected ranges include 5.0.0–5.0.2, 4.3.0–4.3.2, 4.2.0–4.2.6, 4.1.0–4.1.9, and 3.1.13 and earlier. Fixes are 5.0.3 OSS, 4.3.3 OSS, 4.2.7, 4.1.10, and 3.1.14 (enterprise support only on older branches). Prior to upgrading, the advisory notes setting `spring.cloud.config.server.gcp-secret-manager.token-mandatory=true` to require clients to send a valid token authorized for the requested project.

### CVE-2026-40982 — Directory Traversal

Specially crafted requests could cause Config Server to serve text or binary files outside the intended scope. Affected ranges include 5.0.0–5.0.2, 4.3.0–4.3.2, 4.2.0–4.2.6, 4.1.0–4.1.9, and 3.1.13 and earlier. Fixes are 5.0.3 OSS, 4.3.3 OSS, 4.2.7, 4.1.10, and 3.1.14 (enterprise support only on older branches).

### CVE-2026-59435 — Credential Exposure in PropertySource Name

An advisory dated 19-11-2026 reported that Config Server included the full backend Git/SVN URI in the property source name. If the URI contained username/password in the userinfo portion, credentials could appear in plaintext in configuration responses.

| Branch | Affected Versions | Fix Noted in Advisory |
|---|---|---|
| 5.0.x | 5.0.0–5.0.6 | 5.0.7 (OSS) |
| 4.3.x | 4.3.0–4.3.5 | 4.3.6 (Enterprise Support Only) |
| 4.0.x–4.2.x | 4.0.0–4.2.9 | 4.2.10 (Enterprise Support Only) |
| 3.1.x | 3.1.0–3.1.15 | 3.1.16 (Enterprise Support Only) |

While upgrading, avoid embedding credentials in Git URIs. Use SSH keys or the Git backend's separate username/password properties. If credentials ever appeared in responses, rotate them immediately even after upgrading.

The tables above summarize information from the cited advisories and do not replace checking your project's current release train and support matrix. Use a Spring Cloud BOM compatible with Spring Boot, inspect your actual dependency tree, and prioritize the latest supported patch release.

## 12. Testing Authorization Rather Than Just Login

A security test suite must verify both allowed and denied cases. Example with two clients `order-service` and `payment-service`:

| Token Identity | Request | Expected Result |
|---|---|---|
| `order-service` | `/order-service/prod/main` | Allowed |
| `order-service` | `/payment-service/prod/main` | Denied `403` |
| `payment-service` | `/payment-service/prod/main` | Allowed |
| `payment-service` | `/order-service/prod/main` | Denied `403` |
| No token | `/order-service/prod/main` | Denied `401` |
| Expired token / wrong issuer | `/order-service/prod/main` | Authentication rejected |
| `order-service` | `/order-service/prod/other-branch` | Per label allow-list; denied if label is not granted |
| `order-service` | `/order-service-prod.yml` | Denied if only Environment endpoint is allowed; if supported, must enforce the same policy |
| Health checker | `/actuator/health` | Allowed only per defined health rules |
| Health checker | `/payment-service/prod/main` | Denied |

Also test these scenarios:

- Empty, nonexistent, or invalid-character application/profile/label values.
- Comma-separated profile lists and label lists.
- URLs with encoded slashes, dots, or encoding variants.
- YAML, properties, label-first, and text/binary file endpoints if enabled.
- Requests to `/encrypt`, `/decrypt`, `/actuator/env`, and administrative endpoints.
- Shared `application.yml` containing sensitive keys; ensure no secrets intended for a single service exist there.
- Clients whose credentials or scopes were revoked and expired tokens.

Negative tests must prove that an authenticated client lacks permission to receive another application's configuration response. A test that only checks `401` on a missing password fails to catch IDOR vulnerabilities caused by swapping `{application}`.

## 13. Common Design Mistakes

| Design | Risk | Fix |
|---|---|---|
| Enabling only HTTP Basic and allowing any user on all routes | Any user knowing an application name can read another app's configuration | Authorize by application and client identity |
| Sharing one username/password across all services | Cannot distinguish clients or revoke permissions individually | Issue dedicated credentials or tokens per workload |
| Trusting client-sent `spring.application.name` | Client swaps its name to request other resources | Compare selector against authenticated principal/claims |
| Using `prod` profile or `secret` label to hide configuration | Client can simply request a different profile/label | Authorization policy verifies application/profile/label |
| Protecting only `/{application}/**` while leaving `.yml` open | Route matcher can be bypassed | Protect all endpoint formats or deny unused routes |
| Placing service-specific secrets in `application.yml` | Every inheriting application can receive that secret | Move secrets to a separate backend or split trust zones |
| Using one composite server across multiple confidentiality tiers | Application response may aggregate unintended sources | Separate Config Servers/backends along security boundaries |
| Relying solely on a gateway or private network | A compromised internal client can read other configurations | Defense-in-depth: TLS, identity, authorization, and network policy |
| Embedding passwords in Git URIs | Can leak in property source names, logs, or responses | SSH keys or separate credential fields; apply security patches |

## 14. Authorization Design Checklist

| Item | Passing Criteria |
|---|---|
| Client identity | Each workload has a separate identity that can be revoked and rotated |
| Authentication | Config Server verifies token signatures, passwords, or client certificates |
| Audience/issuer | JWT matches expected issuer, audience, and lifetime for Config Server |
| Application policy | Identity is mapped to an allowed application list |
| Profile policy | Profiles are checked against environment and role |
| Label policy | Branch/tag/commit falls within an appropriate allow-list |
| Endpoint coverage | JSON, YAML, properties, label-first, encrypt/decrypt, and file endpoints all have rules |
| Shared config | `application.yml` holds only shared values, no service-specific secrets |
| Composite backend | Composite is not used as an authorization boundary between repositories |
| Backend credentials | Config Server has minimal read-only permissions; no credentials embedded in URIs |
| Actuator | Health and admin endpoints have separate rules; Config API is not granted to health checkers |
| Transport/network | HTTPS or mTLS, private routing, gateway/network policies |
| Audit | Log principal, resource selectors, decision, and request ID; never log secrets |
| Version | Config Server/monitor/backend connectors run patched versions and a compatible BOM |
| Negative tests | Client A cannot read Client B's application/profile/label |

## 15. Principles to Remember

- `application`, `profile`, and `label` only select resources; they do not authenticate identity or grant permissions.
- By default, any authenticated user can request configuration for any application unless a custom policy is added.
- Authentication via HTTP Basic, OAuth2/JWT, or mTLS must be paired with per-application authorization and, where needed, per-profile/label authorization.
- Never trust `spring.application.name` or client-supplied headers as identity.
- Protect all Config Server endpoint forms; do not let `.yml`/`.properties` URLs bypass Environment API matchers.
- `application.yml` is base configuration inherited by multiple applications; never store service-specific secrets in it.
- Composite repositories do not create a security boundary between backends.
- Git credentials belong to Config Server; keep them read-only and never embed userinfo in URIs.
- Protect `/actuator/**`, `/encrypt`, and `/decrypt` separately; health checkers do not need configuration read permissions.
- Use TLS, network policies, auditing, and negative tests to verify one client cannot read another client's configuration.
- Monitor security advisories and upgrade Config Server/backend connectors to patched versions.

Application, profile, and label help Config Server select the right data, but permission to read that data must stem from an authenticated identity and policies enforced on every request. Only by combining per-workload identities, authorization across every endpoint format, least-privilege backend credentials, Actuator protection, and negative testing can Config Server distribute configuration centrally while preserving secret boundaries between applications.

## References

- [Spring Cloud Config 5.1 — Security](https://docs.spring.io/spring-cloud-config/reference/server/security.html)
- [Spring Cloud Config — Actuator and Security](https://docs.spring.io/spring-cloud-config/reference/server/actuator-and-security.html)
- [Spring Cloud Config Client — URL selectors and OAuth2 client](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Security Advisory CVE-2026-22739 — Profile substitution, file access and SSRF](https://spring.io/security/cve-2026-22739/)
- [Spring Security Advisory CVE-2026-40981 — Google Secret Manager cross-project access](https://spring.io/security/cve-2026-40981/)
- [Spring Security Advisory CVE-2026-40982 — Directory traversal](https://spring.io/security/cve-2026-40982/)
- [Spring Security Advisory CVE-2026-59435 — Backend Git/SVN credentials in property source names](https://spring.io/security/cve-2026-59435/)
